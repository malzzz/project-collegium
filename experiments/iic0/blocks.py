"""Check primary comparability and describe individual trajectories without pooling grants."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

from campaign import table
from controls import LEDGER, compact, digest, require
from meter import read
from treatments import INDIVIDUAL, LEVELS, WORLDS, prespecified


def eligibility(observed):
    counts = [row["final_supported"] for row in observed]
    full = sum(r["turn6"] == 16 for r in observed)
    return dict(
        positive_worlds=sum(n > 0 for n in counts),
        floor=sum(n > 0 for n in counts) < 2,
        saturated=full >= 2,
        turn6_full=full,
        minimum=min(counts),
        maximum=max(counts),
        median=median(counts),
        median_completion=median(r["output"] for r in observed),
    )


def assess(base, folder):
    rows, _, _ = read(base / LEDGER)
    configs = prespecified()
    with (folder / "curves.csv").open() as f:
        curves = defaultdict(list)
        for row in csv.DictReader(f):
            if row["segment"] == "1":
                curves[row["run"]].append(row)
    by_level = defaultdict(list)
    first = []
    arms = []
    normalized = set()
    for world, effort in INDIVIDUAL:
        name = f"w{world}-{effort}"
        require(
            configs[name]
            == json.loads((base / "research" / (name + ".json")).read_text()),
            "pilot definition drift",
        )
        observations = curves[name]
        first.append(int(observations[0]["entry"]))
        opening = rows[first[-1]]["body"]
        payload = json.loads(opening)
        require(
            payload["chat_template_kwargs"].pop("reasoning_effort") == effort
            and payload["reasoning_budget_tokens"] == 1536
            and payload["max_tokens"] == 4096
            and payload["cache_prompt"] is False,
            "mismatched pilot settings",
        )
        normalized.add(digest(compact(payload)))
        final = observations[-1]
        reached = {int(r["turn"]): r for r in observations if r["accepted"] == "1"}
        record = dict(
            run=name,
            world=world,
            effort=effort,
            completed=int(final["turn"]),
            final_supported=int(final["supported"]),
            output=int(final["output"]),
            attempts=len(observations),
            elapsed=int(final["wall_ms"]),
            peak=max(int(r["context"]) for r in observations),
        )
        for k in (3, 6, 12):
            at = reached.get(k)
            record[f"turn{k}"] = int(at["supported"]) if at else None
            record[f"output{k}"] = int(at["output"]) if at else None
        by_level[effort].append(record)
        arms.append(record)
    require(
        len(normalized) == 1 and first == sorted(first), "order or opening mismatch"
    )
    criteria = {level: eligibility(by_level[level]) for level in LEVELS}
    admissible = [
        name for name, x in criteria.items() if not x["floor"] and not x["saturated"]
    ]
    preferred = sorted(
        admissible,
        key=lambda level: (
            -criteria[level]["minimum"],
            criteria[level]["median_completion"],
        ),
    )
    controls = []
    for name in ("w660041-low", "low316-4096", "low316-2048"):
        payload = json.loads(rows[int(curves[name][0]["entry"])]["body"])
        require(
            payload.pop("max_tokens") == configs[name]["models"]["stock"]["output"],
            "cap mismatch",
        )
        require(
            payload.pop("reasoning_budget_tokens")
            == configs[name]["models"]["stock"]["llama"]["thinking_tokens"],
            "budget mismatch",
        )
        controls.append(digest(compact(payload)))
    require(
        len(set(controls)) == 1, "non-factor difference between low-effort controls"
    )
    return dict(
        criteria=criteria,
        eligible=preferred,
        first_entries=first,
        unit="world by institution",
        opening_without_effort=next(iter(normalized)),
        control_without_budget_cap=controls[0],
        worlds=len(WORLDS),
    ), arms


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("tables", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    summary, data = assess(a.base, a.tables)
    for k, v in [
        ("pilot.json", json.dumps(summary, sort_keys=True, indent=2) + "\n"),
        ("pilot.csv", table(data)),
    ]:
        path = a.tables / k
        if a.check:
            require(path.read_bytes() == v.encode(), "comparison drift")
        else:
            with path.open("x") as out:
                out.write(v)
    print(compact(summary))
