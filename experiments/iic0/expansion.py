"""Adaptive E1 definitions and matched wire audit. No live calls."""

import argparse
import json
from collections import Counter
from pathlib import Path

from controls import LEDGER, compact, digest, require, save
from diagnostics import events
from history_audit import load
from meter import read
from treatments import WORLDS, config, prespecified


def definitions():
    result = {}
    for seed in reversed(WORLDS):
        name = f"e1-{seed}"
        extended = config(name, seed, "high", budget=3072)
        original = prespecified()[f"w{seed}-high"]
        original["name"] = name
        original["models"]["stock"]["llama"]["thinking_tokens"] = 3072
        require(original == extended, "multiple changes in adaptive treatment")
        result[name] = extended
    return result


def verify(base):
    rows = read(base / LEDGER)[0]
    proof = []
    prior = 0
    for name, cfg in definitions().items():
        original = f"w{cfg['seed']}-high"
        require(
            cfg == json.loads((base / "research" / (name + ".json")).read_text()),
            "wrong E1 design",
        )
        seen = set()
        wire = set()
        summary = []
        for n, budget in [(original, 1536), (name, 3072)]:
            log = events(base / "research" / (n + ".sqlite"))
            attempts = [
                rows[e["data"]["entry"]]
                for e in log
                if e["kind"] == "provider.dispatch"
            ]
            first = attempts[0]
            body = json.loads(first["body"])
            require(
                body.pop("reasoning_budget_tokens") == budget
                and body["max_tokens"] == 4096,
                "wrong budget or cap",
            )
            wire.add(digest(compact(body)))
            render = load(base / "renders" / (str(first["id"]) + ".json.gz"))
            seen.add(digest(compact(render["tokens"])))
            if n == name:
                require(first["id"] > prior, "order drift")
                prior = attempts[-1]["id"]
            outcomes = Counter(json.loads(r["metrics"]).get("finish") for r in attempts)
            summary.append(
                dict(
                    name=n,
                    first=first["id"],
                    attempts=len(attempts),
                    length=outcomes["length"],
                    completion=sum(r["completion"] or 0 for r in attempts),
                )
            )
        require(len(seen) == len(wire) == 1, "matched E1 input failed")
        proof.append(
            dict(
                seed=cfg["seed"],
                input=next(iter(seen)),
                normalized_request=next(iter(wire)),
                arms=summary,
            )
        )
    return proof


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("action", choices=("prepare", "verify"))
    a = p.parse_args()
    if a.action == "prepare":
        folder = a.base / "adaptive"
        folder.mkdir(exist_ok=True)
        for name, trial in definitions().items():
            save(folder / (name + ".json"), trial)
            print(name)
    else:
        print(json.dumps(verify(a.base), indent=2))
