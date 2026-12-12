"""Prepare matched prospective interventions on a verified cut. Never call inference."""

import argparse
import os
import re
from pathlib import Path

from controls import cli, compact, digest, require, save
from diagnostics import events

# A fixed nonmonotone order. A cold first prompt is required on every arm.
ORDER = ("M2", "M0", "M4", "M1", "M3", "M5")


def snapshot(state):
    """Hash scientific state independent of the declared context treatment."""
    return digest(
        compact(
            dict(
                artifacts=state["artifacts"],
                claims=state["claims"],
                memory=state["memories"],
                messages=state["messages"],
                governance=state.get("governance"),
                agents={
                    a: {k: v for k, v in agent.items() if k != "extraction_at"}
                    for a, agent in state["agents"].items()
                },
                limits=state["config"]["limits"],
                membership=state["config"]["population"],
                profiles=state["config"]["profiles"],
                model=state["config"]["models"],
                requests=state["requests"],
                round=state["round"],
            )
        )
    )


def prepare(base, parent, prefix):
    require(all(re.fullmatch("[a-z0-9-]+", x) for x in (parent, prefix)), "bad names")
    folder = base / "research"
    path = folder / (parent + ".sqlite")
    original = events(path)
    s = cli(path, "inspect", "state")
    require(
        s["status"] == "suspended"
        and len(s["agents"]) == 1
        and not s["pending"]
        and s["config"]["study"]["calibration"]["history"] == "M0"
        and s["config"]["study"]["organization"] == "O0",
        "requires suspended full solo history",
    )
    actor = next(iter(s["agents"].values()))
    require(
        12 <= actor["turns"] < s["config"]["limits"]["rounds"],
        "insufficient prefix or horizon",
    )
    cut = original[-1]
    require(
        cut["kind"] == "state.commit" and cut["data"]["quiescent"],
        "invalid historical cut",
    )
    proof = dict(
        parent=parent,
        sequence=cut["seq"],
        head=cut["hash"],
        digest=cut["data"]["digest"],
        turns=actor["turns"],
        input_before_cut=actor["last_input"],
        memory_records=len(s["memories"]),
        scientific_state=snapshot(s),
        order=[],
    )
    targets = [
        (k, folder / (f"{prefix}-{k.lower()}.sqlite"))
        for k in ORDER
        if k != "M4" or s["memories"]
    ]
    require(
        all(not p.exists() for k, p in targets)
        and not (folder / (prefix + ".cuts")).exists(),
        "use fresh destinations",
    )
    for j, (mode, target) in enumerate(targets):
        cli(
            path,
            "branch",
            target,
            "--at",
            cut["seq"],
            "--history",
            mode,
            "--stage",
            "history",
            "--sample",
            j + 1,
        )
        clone = events(target)
        new = cli(target, "inspect", "state")
        require(
            clone[: len(original)] == original
            and snapshot(new) == proof["scientific_state"]
            and new["config"]["study"]["calibration"]["history"] == mode,
            "non-matching branch",
        )
        proof["order"].append(target.stem)
    require(events(path) == original, "parent mutation")
    save(folder / (prefix + ".cuts"), proof)
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("parent")
    parser.add_argument("prefix")
    args = parser.parse_args()
    os.umask(0o077)
    print(compact(prepare(args.base.resolve(), args.parent, args.prefix)))
