"""Exploratory checks chosen after D. Verify computation, receipt and filing separately."""

import argparse
import json
import re
from pathlib import Path

from cases import exercise, receipt
from controls import require
from diagnostics import events, group, truth
from paths import cycles


def analyze(base):
    table = {}
    world = truth(660067)
    for name, n in (
        ("both-method", 1),
        ("three-method", 4),
        ("three-procedure", 3),
        ("three-hint", 6),
    ):
        path = base / "research" / f"d-{name}.sqlite"
        h = events(path)
        b = group(h)
        current = b[f"q{n}"]
        following = b[f"q{n + 1}"]
        ref, proof = exercise(path, f"q{n}", current)
        output = proof["stdout"]["text"]
        require(not proof["truncated"], "partial program output")
        (record,) = [t for t in current["tool.executed"] if t["tool"] == "compute"]
        require(
            record in receipt(following["provider.dispatch"][0]["body"])
            and following["agent.response"],
            "original receipt was not in a completed request",
        )
        ref.update(
            received=following["provider.dispatch"][0]["entry"],
            head=h[-1]["hash"],
            attempts=sum(e["kind"] == "provider.dispatch" for e in h),
            claims=sum(e["kind"] == "discovery.proposed" for e in h),
        )
        table[name] = ref
        if name == "both-method":
            observed = output.strip().splitlines()
            possible = {"".join(map(str, row)) for row in cycles()}
            require(
                len(observed) == 17
                and observed[0] == "16"
                and set(observed[1:]) == possible
                and all(
                    set(e["data"]["trajectory"]["word"]) == {"T"}
                    for e in h
                    if e["kind"] == "experiment.trajectory"
                ),
                "different sensor result or measurements",
            )
            ref["all_possible_sensor_cycles"] = len(possible)
            ref["unknown_operations_observed"] = 0
            continue
        pattern = {
            "three-method": r"^A([012]) \[([0-7])\]$",
            "three-procedure": r"^(T{0,2})ATT .* ([0-7])$",
            "three-hint": r"^A([012]) offset ([0-7]) ",
        }[name]
        pairs = re.findall(pattern, output, re.M)
        predicted = {
            len(i) if name == "three-procedure" else int(i): int(y) for i, y in pairs
        }
        require(
            len(pairs) == 3 and predicted == dict(enumerate(world["A"][:3])),
            "unexpected sensor offsets",
        )
        ref["explicit_correct_offsets"] = 3
        if name == "three-procedure":
            bad = following["policy.denied"][0]["intent"]["args"]
            denial = following["tool.denied"][0]
            fixed = b["q5"]["discovery.proposed"][0]["content"]
            require(
                denial in receipt(b["q5"]["provider.dispatch"][0]["body"])
                and bad["operation"] not in ("A", "B")
                and fixed["operation"] == "A"
                and bad["targets"] == fixed["targets"] == world["A"][:3] + [-1] * 5
                and set(bad["evidence"]) == set(fixed["evidence"]),
                "different denied operation or evidence",
            )
            ref["same_targets_and_references_after_denial"] = True
    return table


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--reproduce", action="store_true", required=True)
    print(json.dumps(analyze(p.parse_args().base.resolve()), sort_keys=True, indent=2))
