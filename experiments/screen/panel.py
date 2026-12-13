"""Locked as-served treatments. Generating this panel performs no inference."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/iic0"))
from controls import compact, digest, require
from treatments import config

DEPLOY = ROOT / "deploy/mac/screen"
MANIFEST = json.loads((DEPLOY / "manifest.json").read_text())
PROFILES = MANIFEST["profiles"]
PIN = digest(compact(MANIFEST))
WORLDS = (660041, 660047, 660101)
TRIALS = [f"w{s}" for s in WORLDS]
ENVIRONMENT = "collegium-ii-c0-model-screening"


def order(key):
    return WORLDS[:2] if PROFILES[key]["first_world"] == WORLDS[0] else WORLDS[1::-1]


def definition(key, world=None, *, repair=False, registered=None):
    """Isolate the two-grant check from the common unscaffolded scientific task."""
    check = world is None
    if registered is not None:
        p = registered["profiles"][key]
        require(
            registered["series"] == "II-C.0-E.2"
            and not repair
            and (check or world == p["first_world"]),
            "unknown panel trial",
        )
    else:
        p = PROFILES[key]
        require(check or (world in WORLDS and not repair), "unknown trial")
    seed = 811 if check else world
    stage = "check" if check else f"w{world}"
    name = f"{key}-{stage}" + ("-repair" if repair else "")
    d = config(
        name, seed, "high", turns=2 if check else 16, task="field" if check else "both"
    )
    study = d["study"]
    study["stage"] = stage
    study["calibration"].update(backend=key, stable_system=True)
    m = d["models"].pop("stock")
    d["models"]["subject"] = m
    profile = d["profiles"]["scholar"]
    profile["model"] = "subject"
    m.update(id=p["alias"], input=p["slot_tokens"] - 4096, loopback_port=p["port"])
    m["llama"]["manifest_sha256"] = PIN
    if key == "inkling" or registered is not None:
        m["llama"].update(
            inkling=True,
            thinking_tokens=0,
            top_k=p["server_defaults"]["top_k"],
            top_p=p["server_defaults"]["top_p"],
        )
    d["limits"].update(timeout_ms=p["deadline_ms"] - 5000, requests=2 if check else 18)
    if check:
        d["limits"].update(retries=0)
        d["objective"] = (
            "Check the synthetic instrument and copy one authoritative result."
        )
        d["population"][0]["remit"] = "Do the two receipt checks in order."
        profile.update(
            tools=["probe", "journal"],
            instruction=(
                "You are checking a synthetic instrument. Read the JSON state. Make exactly one tool call each turn. "
                "On turn 0 use probe with x=13 and y=7. Stop after that call. "
                "Only the next turn's receipts give the actual value. On turn 1 use journal with kind note "
                "and text containing just the decimal value of the measurement in the receipt. Do not repeat the probe."
            ),
        )
        if repair:
            profile["instruction"] += (
                " The number to copy is at receipts[0].result.measurement.value. Use the tool indicated by the numeric turn."
            )
    return d


def optional(status, by_model, finished):
    n = len(by_model)
    groups = len({PROFILES[k]["group"] for k in by_model})
    return (
        n >= 2
        and "stock" in by_model
        and not status["pending"]
        and not status["active"]
        and not status["overspent_attempts"]
        and not status["unknown"]
        and not status["closed"]
        and all(finished.get((m, s)) == 16 for m in by_model for s in WORLDS[:2])
        and all(
            limit - spent >= cost * n
            for limit, spent, cost in zip(
                status["limits"],
                status["charged"],
                [18, 800000, 40000, 1350000],
                strict=True,
            )
        )
        and status["wall_limit_ms"] - status["wall_ms"] >= 1600000 * groups
        and all(v["output"] <= 95000 and v["ms"] <= 2250000 for v in by_model.values())
    )


if __name__ == "__main__":
    print(
        json.dumps(
            {
                d["name"]: d
                for k in PROFILES
                for w in (None, *WORLDS)
                for d in [definition(k, w)]
            },
            indent=2,
        )
    )
