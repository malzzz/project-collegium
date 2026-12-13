"""Prepare and compare the single E2 matched-boundary diagnostic. No inference."""

import argparse
import json
import os
from pathlib import Path

from controls import cli, compact, digest, require, save
from diagnostics import events, wire_calls
from history_audit import load
from q6_report import read_provider

CUT = 275
HEAD = "3d53ba724e44f6c3ba0a1c3c52e8b842617786b713ec49a80f87b1cc1d8417f5"
ARMS = (4096, 8192)


def run(base, prepare):
    folder = base / "research"
    parent = folder / "e1-660041.sqlite"
    original = events(parent)
    require(
        original[CUT - 1]["hash"] == HEAD and original[CUT - 1]["data"]["quiescent"],
        "changed E1 parent",
    )
    require(
        len([e for e in original[CUT:] if e["kind"] == "allowance.limited"]) == 2,
        "no matching failure pair",
    )
    rows = {} if prepare else read_provider(base)
    info = []
    digests = set()
    matched = set()
    for cap in ARMS:
        name = f"e2-{cap}"
        path = folder / (name + ".sqlite")
        policy = folder / (name + ".allowance")
        if prepare:
            save(policy, dict(recovery="retry", roles=dict(researcher=cap)))
            cli(
                parent,
                "branch",
                path,
                "--at",
                CUT,
                "--stage",
                "reserve",
                "--allowances",
                policy,
                "--sample",
                cap,
            )
        h = events(path)
        require(
            h[:CUT] == original[:CUT] and h[CUT]["data"]["parent_head"] == HEAD,
            "cap prefix mismatch",
        )
        if prepare:
            continue
        suffix = h[CUT:]
        grants = [
            rows[e["data"]["entry"]] for e in suffix if e["kind"] == "provider.dispatch"
        ]
        require(
            1 <= len(grants) <= 2
            and all(g["maximum"] == cap and g["source"] == "reserve" for g in grants),
            "cap grant mismatch",
        )
        first = grants[0]
        b = json.loads(first["body"])
        require(
            b.pop("max_tokens") == cap
            and b["reasoning_budget_tokens"] == 3072
            and b["cache_prompt"] is False,
            "different treatment",
        )
        digests.add(digest(compact(b)))
        actual = load(base / "renders" / f"{first['id']}.json.gz")
        matched.add(digest(compact(actual["tokens"])))
        calls = [wire_calls(g["reply"]) for g in grants]
        info.append(
            dict(
                cap=cap,
                entries=[g["id"] for g in grants],
                output=sum(g["completion"] for g in grants),
                finishes=[json.loads(g["metrics"])["finish"] for g in grants],
                complete=sum(len(c) for c, _ in calls),
                malformed=sum(k for _, k in calls),
                valid_turns=sum(e["kind"] == "agent.response" for e in suffix),
                committed=sum(e["kind"] == "tool.executed" for e in suffix),
                denied=sum(e["kind"] == "tool.denied" for e in suffix),
                filings=sum(e["kind"] == "discovery.proposed" for e in suffix),
                computation_status=[
                    e["data"]["termination"]
                    for e in suffix
                    if e["kind"] == "experiment.computed"
                ],
            )
        )
    if prepare:
        return dict(parent=HEAD, arms=ARMS)
    require(len(digests) == len(matched) == 1, "unmatched cap inputs")
    return dict(
        parent=HEAD,
        input_ids=next(iter(matched)),
        normalized=next(iter(digests)),
        arms=info,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("action", choices=("prepare", "verify"))
    args = p.parse_args()
    os.umask(0o077)
    print(json.dumps(run(args.base.resolve(), args.action == "prepare"), indent=2))
