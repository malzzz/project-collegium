"""Prepare or inspect the prospective R2 recovery. No generation."""

import argparse
import json
import os
from pathlib import Path

from controls import LEDGER, cli, compact, digest, require, save
from diagnostics import events
from history_audit import load
from meter import parse, read

CUT = 198
HEAD = "f2a2fd0316c3767aec32121db87787599a2f8d756cea27cef1b873e9ab7d3611"


def inspect(base, prepare):
    folder = base / "research"
    path = folder / "w660061-xhigh.sqlite"
    branch = folder / "r2.sqlite"
    parent = events(path)
    require(
        parent[CUT - 1]["data"]["quiescent"] and parent[CUT - 1]["hash"] == HEAD,
        "wrong reasoning cut",
    )
    errors = [e["data"]["error"] for e in parent[CUT:] if e["kind"] == "attempt.failed"]
    require(
        errors == ["assistant history drift at turn 6"] * 2
        and not any(e["kind"] == "provider.dispatch" for e in parent[CUT:]),
        "changed preparation failures",
    )
    if prepare:
        cli(path, "branch", branch, "--at", CUT, "--stage", "reserve", "--sample", 1)
        require(events(branch)[:CUT] == parent[:CUT], "wrong parent")
        result = dict(
            prefix=HEAD,
            sequence=CUT,
            source_head=parent[-1]["hash"],
            failed_preparations=2,
        )
        save(folder / "r2.cuts", result)
        return result
    h = events(branch)
    require(h[:CUT] == parent[:CUT], "prefix drift")
    suffix = h[CUT:]
    grants = [e["data"]["entry"] for e in suffix if e["kind"] == "provider.dispatch"]
    rows, _, _ = read(base / LEDGER)
    original = rows[144]
    visible, why = parse(original)
    require(
        not visible
        and why.strip()
        and json.loads(original["metrics"])["finish"] == "stop",
        "wrong omission",
    )
    first = rows[grants[0]]
    body = json.loads(first["body"])
    prior = body["messages"][-2]
    rendered = load(base / "renders" / (str(grants[0]) + ".json.gz"))["prompt"]
    require(
        first["source"] == "reserve"
        and first["ticket"] == "q7"
        and prior == dict(role="assistant", content="", reasoning_content=why)
        and why.strip() in rendered,
        "reason-only recovery not visible",
    )
    return dict(
        parent=parent[-1]["hash"],
        prefix=HEAD,
        sixth=144,
        reasoning_bytes=len(why.encode()),
        old_blocked=2,
        old_additional_charges=sum(
            e["data"]["spent"] for e in parent[CUT:] if e["kind"] == "budget.consumed"
        ),
        recovered_worker=next(
            e["data"]["provenance"]["worker"]
            for e in suffix
            if e["kind"] == "run.started"
        ),
        new=grants[0],
        suffix_calls=len(grants),
        retained=True,
        render=digest(rendered),
        status=cli(branch, "inspect")["status"],
        final_turns=cli(branch, "inspect")["turns"],
        total_supported=cli(branch, "evaluate")["assessment"]["supported"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("action", choices=("prepare", "verify"))
    a = p.parse_args()
    os.umask(0o077)
    print(compact(inspect(a.base.resolve(), a.action == "prepare")))
