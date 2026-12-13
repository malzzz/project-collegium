"""Conditional I3 pairs. No generation here. Investigate only the operation field."""

import argparse
import json
import os
from pathlib import Path

from controls import cli, compact, digest, require, save
from diagnostics import events, wire_calls
from fork_history import snapshot
from interface import CUTS
from q6_report import read_provider

DESIGN = (
    (
        "procedure",
        (
            "d-three-procedure",
            89,
            "423b6a55ea5d6c29d12971cac46426e830cced69244d69ae8013a69223835934",
        ),
        ("free", "enum"),
    ),
    ("mixed", CUTS["i2"], ("enum", "free")),
)


def normalize(arm, text):
    b = json.loads(text)
    require(not b["cache_prompt"], "opening should be cold")
    (desc,) = [t["function"] for t in b["tools"] if t["function"]["name"] == "discover"]
    fields = desc["parameters"]["properties"]
    require("methods" in fields, "requires clarified base")
    labels = fields["operation"].pop("enum", None)
    require(
        labels == (["A", "B"] if arm == "enum" else None), "unexpected operation labels"
    )
    return digest(compact(b))


def run(base, prepare, scratch=None):
    folder = base / "research"
    here = scratch or folder
    rows = {} if prepare else read_provider(base)
    prev = 0
    results = []
    for case, (parent, n, head), order in DESIGN:
        path = folder / (parent + ".sqlite")
        original = events(path)
        require(
            original[n - 1]["hash"] == head and original[n - 1]["data"]["quiescent"],
            "parent drift",
        )
        data = {}
        science = set()
        # Preview is intentionally restricted to fresh studies. For these
        # historical cuts there is already an exact archived opening.
        source = (
            original if case == "procedure" else events(folder / "i2-clarified.sqlite")
        )
        require(source[:n] == original[:n], "wrong reference cut")
        dispatch = next(
            e["data"] for e in source[n:] if e["kind"] == "provider.dispatch"
        )
        original_body = json.loads(dispatch["body"])
        original_body["cache_prompt"] = False
        opening = {normalize("free", compact(original_body))}
        for i, arm in enumerate(order):
            name = f"i3-{case}-{arm}"
            dest = here / (name + ".sqlite")
            if prepare:
                require(not dest.exists(), "duplicate branch")
                cli(
                    path,
                    "branch",
                    dest,
                    "--at",
                    n,
                    "--stage",
                    "apparatus",
                    "--sample",
                    i + 1,
                    "--clarified",
                    *(["--operation-enum"] if arm == "enum" else []),
                )
            hist = events(dest)
            require(
                hist[:n] == original[:n] and hist[n]["data"]["parent_head"] == head,
                "wrong prefix",
            )
            changed = hist[n + 1]
            require(
                changed["kind"] == "treatment.changed"
                and changed["data"]["study"]["calibration"].get("operation_enum", False)
                == (arm == "enum"),
                "missing operation treatment",
            )
            if prepare:
                science.add(snapshot(cli(dest, "inspect", "state")))
                data[name] = dict(change=changed["hash"])
                continue
            tail = hist[n:]
            grants = [
                rows[e["data"]["entry"]]
                for e in tail
                if e["kind"] == "provider.dispatch"
            ]
            require(
                1 <= len(grants) <= 2
                and grants[0]["id"] > prev
                and all(g["source"] == "apparatus" for g in grants),
                "changed order, retry or stage",
            )
            prev = grants[-1]["id"]
            require(
                sum(e["kind"] == "agent.response" for e in tail) <= 1,
                "excess opportunities",
            )
            opening.add(normalize(arm, grants[0]["body"]))
            calls = [wire_calls(g["reply"]) for g in grants]
            operations = [
                c["args"].get("operation")
                for batch, _ in calls
                for c in batch
                if c["name"] == "discover"
            ]
            # Neither prefix has filed a claim. Keep denied intent separate.
            require(
                not any(e["kind"] == "discovery.proposed" for e in hist[:n]),
                "pre-existing filing",
            )
            score = cli(dest, "evaluate")["assessment"]
            data[name] = dict(
                change=changed["hash"],
                request=grants[0]["digest"],
                entries=[g["id"] for g in grants],
                output=sum(g["completion"] or 0 for g in grants),
                input=sum(g["measured"] for g in grants),
                invalid_syntax=sum(k for _, k in calls),
                discover_calls=len(operations),
                invalid_operation=sum(k not in ("A", "B") for k in operations),
                failed=sum(e["kind"] == "attempt.failed" for e in tail),
                denied=sum(
                    e["kind"] == "tool.denied" and e["data"]["tool"] == "discover"
                    for e in tail
                ),
                filings=sum(e["kind"] == "discovery.proposed" for e in tail),
                correct=sum(v["correct"] for v in score["statements"]),
                supported=score["supported"],
            )
        require(len(opening) == 1, "untreated input difference")
        proof = dict(
            case=case, parent=head, sequence=n, normalized=opening.pop(), arms=data
        )
        pred = here / f"i3-{case}.cuts"
        if prepare:
            require(len(science) == 1, "unmatched scientific states")
            proof["scientific"] = science.pop()
            save(pred, proof)
        else:
            prereq = json.loads(pred.read_text())
            require(
                prereq["normalized"] == proof["normalized"]
                and prereq["parent"] == head
                and all(
                    prereq["arms"][k]["change"] == v["change"] for k, v in data.items()
                ),
                "opening did not match the archived control",
            )
            proof["scientific"] = prereq["scientific"]

            def submissions(entries):
                return [
                    c["args"]
                    for i in entries
                    for c in wire_calls(rows[i]["reply"])[0]
                    if c["name"] == "discover"
                ]

            control = data[f"i3-{case}-free"]["entries"]
            if case == "procedure":
                (free,) = submissions(control)
                (typed,) = submissions(data["i3-procedure-enum"]["entries"])
                proof["only_operation_argument_changed"] = (
                    free.pop("operation") != typed.pop("operation") and free == typed
                )
            else:
                prior = [
                    e["data"]["entry"]
                    for e in source[n:]
                    if e["kind"] == "provider.dispatch"
                ]
                proof["same_as_I2_clarified_requests"] = [
                    rows[i]["body"] for i in control
                ] == [rows[i]["body"] for i in prior]
                proof["same_as_I2_discover_arguments"] = submissions(
                    control
                ) == submissions(prior)
        results.append(proof)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("action", choices=["prepare", "verify"])
    args = p.parse_args()
    os.umask(0o077)
    print(json.dumps(run(args.base.resolve(), args.action == "prepare"), indent=2))
