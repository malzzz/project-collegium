"""Compare the two sealed Inkling IQ4_NL releases. No inference or provider access."""

import argparse
import csv
import json
from pathlib import Path

from panel import DEPLOY, ROOT, WORLDS
from controls import require
from verify import verify


def rows(folder, name):
    with (folder / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def compare(baseline, recommended):
    runs = [baseline, recommended]
    manifests = [
        json.loads((DEPLOY / (name + ".json")).read_text())
        for name in ("inkling-iq4", "inkling-recommended")
    ]
    for d, m in zip(runs, manifests, strict=True):
        verify(d, manifest=m)
    settings = manifests[0]["profiles"]["inkling"]["server_defaults"]
    require((settings["top_p"], settings["top_k"]) == (0.95, 20), "baseline changed")
    settings.update(top_p=1, top_k=0)
    require(manifests[0] == manifests[1], "non-sampler deployment difference")
    audit = json.loads((recommended / "sampler.json").read_text())
    expected = {k: v for k, v in settings.items() if k != "n_predict"}
    service = rows(recommended, "service")
    research = {int(r["entry"]): r for r in service if r["stage"].startswith("w")}
    slots = audit["live_slots"]
    require(
        audit["approved_sampler"] == audit["active_server_defaults"] == expected
        and audit["serialized_requests_checked"] == len(service)
        and len(slots) == len(research) == audit["live_slots_checked"]
        and {s["entry"] for s in slots} == set(research)
        and not audit["unsampled_entries"],
        "incomplete sampler observations",
    )
    for slot in slots:
        t = research[slot["entry"]]
        require(
            slot["effective"] == dict(expected, seed=1719)
            and slot["maximum"] == settings["n_predict"]
            and slot["task"] == int(t["task"])
            and slot["source"] == t["stage"]
            and slot["measured"] == int(t["measured"]),
            "unexpected active sampler or server task",
        )
    results = []
    for seed in WORLDS[:2]:
        paired = []
        first = []
        for d in runs:
            (world,) = [r for r in rows(d, "worlds") if int(r["world"]) == seed]
            renders = [r for r in rows(d, "renders") if r["trial"] == "w" + str(seed)]
            first.append((renders[0]["render_sha256"], renders[0]["token_sha256"]))
            caps = [
                int(r["entry"])
                for r in rows(d, "service")
                if r["stage"] == "w" + str(seed) and r["finish"] == "length"
            ]
            record = {
                k: int(world[k]) if world[k] else None
                for k in (
                    "turns",
                    "attempts",
                    "trials",
                    "identifiable",
                    "supported",
                    "sufficient_turn",
                    "sufficient_output",
                    "complete_turn",
                    "complete_output",
                    "reported_output",
                    "failure_output",
                    "occupancy_ms",
                    "unknown",
                    "charged_output",
                    "after_output",
                )
            }
            record.update(stop=world["stop"], length_entries=caps)
            paired.append(record)
        require(first[0] == first[1], "render or token ids changed at opening")
        results.append(
            dict(
                world=seed,
                initial_prompt_sha256=first[0][0],
                initial_tokens_sha256=first[0][1],
                screen=paired[0],
                recommended=paired[1],
            )
        )
    return dict(worlds=results)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    data = ROOT / "docs/qualification/data"
    p.add_argument("--screen", type=Path, default=data / "inkling-iq4")
    p.add_argument("--recommended", type=Path, default=data / "inkling-recommended")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    result = compare(a.screen, a.recommended)
    if a.check:
        require(
            json.loads((a.recommended / "comparison.json").read_text()) == result,
            "comparison drift",
        )
        print("Checked both paired devices and identical opening token sequences.")
    else:
        print(json.dumps(result, indent=2))
