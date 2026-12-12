"""Apply matched prospective treatments to the saved Q3 pre-exposure boundary."""

import argparse
import json
import os
from pathlib import Path
from run import execute, invoke

VARIANTS = {"control": None, "withheld": "withhold", "repeat": None, "delayed": "delay"}


def prepare(base):
    parent = base / "q3.sqlite"
    candidates = [e for e in invoke(parent, "checkpoints") if e["round"] == 2]
    if not candidates:
        raise ValueError("Q3 has no round-two boundary")
    cp = candidates[-1]
    messages = invoke(parent, "inspect", "messages")
    ids = [
        m["id"]
        for m in messages.values()
        if m["sender"] == "mixed"
        and m["round"] == 1
        and "axes" in m["routes"]
        and m["refs"]
    ]
    if len(ids) != 1:
        raise ValueError(
            "no unique peer measurement. Inspect exposures before adapting the design"
        )
    target = ids[0]
    parent_head = invoke(parent, "verify")["hash"]
    forks = {}
    for name, action in VARIANTS.items():
        args = []
        if action:
            edit = dict(message=target, recipient="axes", action=action)
            if action == "delay":
                edit["rounds"] = 1
            args = ["--edit", json.dumps(edit)]
        child = base / ("q5-" + name + ".sqlite")
        invoke(
            parent,
            "branch",
            child,
            "--at",
            str(cp["sequence"]),
            "--sample",
            "2" if name == "repeat" else "1",
            *args,
        )
        state = invoke(child, "inspect", "state")
        if (
            state["lineage"]["parent_head"] != cp["hash"]
            or state["lineage"]["base_digest"] != cp["state"]
            or state["messages"][target]["refs"] != messages[target]["refs"]
        ):
            raise RuntimeError("boundary mismatch")
        if any(
            m["sender"] == "mixed" and m["id"] != target and "axes" in m["routes"]
            for m in state["messages"].values()
        ):
            raise RuntimeError("ambiguous second source")
        forks[name] = child
    if invoke(parent, "verify")["hash"] != parent_head:
        raise RuntimeError("parent changed")
    return forks


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    for label, file in prepare(args.base.resolve()).items():
        report = execute(file, args.ledger.resolve())
        print(label, json.dumps(report), flush=True)
        if report["phase"]["overspent_attempts"] or report["phase"]["pending"]:
            raise SystemExit("phase guard tripped")
