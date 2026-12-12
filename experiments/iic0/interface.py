"""Prepare or verify the prospective I1 interface cases. No inference."""

import argparse
import json
import os
import re
from pathlib import Path

from controls import cli, compact, digest, require, save
from diagnostics import events, truth
from fork_history import snapshot
from outputs import records
from q6_report import read_provider

ARMS = {
    "i1-control": [],
    "i1-clarified": ["--clarified"],
    "i1-validator": ["--typed-evidence"],
}
PARENT = "w660047-xhigh"
AT = 323
HEAD = "646d39c77258db60ae14be1d2077302c944d2f3d991e9bf4ae5b813c1509666d"


def cases(base):
    root = base / "research"
    items = {}
    for level in ("high", "xhigh"):
        path = root / f"w660047-{level}.sqlite"
        hist = events(path)
        state = cli(path, "inspect", "state")
        execution = records(path.stem, hist, state)
        require(not state["claims"], "case included a filing")
        pair = next(x for x in execution if x["exact_tables"] == 2)
        require(
            pair["turn"] == (12 if level == "high" else 10), "unexpected exact result"
        )
        require(
            (pair["received_entry"] is None) == (level == "high"), "different exposure"
        )
        correct = set()
        world = truth(660047)
        for e in hist:
            if e["kind"] != "observation.recorded":
                continue
            for op, index, value in re.findall(
                r"([AB])\(([0-7])\)\s*=\s*([0-7])", e["data"]["entry"]["text"]
            ):
                if world[op][int(index)] == int(value):
                    correct.add((op, int(index)))
        if level == "xhigh":
            require(len(correct) == 16, "unexpected journal record")
        items[level] = dict(
            head=hist[-1]["hash"],
            printed=pair,
            correct_explicit_observations=len(correct),
            filings=0,
        )
    return items


def prepare(base):
    folder = base / "research"
    path = folder / (PARENT + ".sqlite")
    parent = events(path)
    require(
        parent[AT - 1]["hash"] == HEAD and parent[AT - 1]["data"]["quiescent"],
        "wrong parent",
    )
    require(
        all(not (folder / (name + ".sqlite")).exists() for name in ARMS),
        "existing arms",
    )
    for j, (name, options) in enumerate(ARMS.items()):
        dst = folder / (name + ".sqlite")
        cli(
            path,
            "branch",
            dst,
            "--at",
            AT,
            "--stage",
            "apparatus",
            "--sample",
            j + 1,
            *options,
        )
        require(events(dst)[:AT] == parent[:AT], "prefix mismatch")
    states = [snapshot(cli(folder / (k + ".sqlite"), "inspect", "state")) for k in ARMS]
    require(len(set(states)) == 1, "scientific or budget drift")
    proof = dict(
        cases=cases(base),
        parent=HEAD,
        sequence=AT,
        scientific=states[0],
        order=list(ARMS),
    )
    save(folder / "i1.cuts", proof)
    return proof


def verify(base):
    folder = base / "research"
    proof = json.loads((folder / "i1.cuts").read_text())
    require(cases(base) == proof["cases"], "changed original case")
    parent = events(folder / (PARENT + ".sqlite"))
    rows = read_provider(base)
    matched = set()
    schema = {}
    results = {}
    prior = 0
    for name in ARMS:
        path = folder / (name + ".sqlite")
        h = events(path)
        require(
            h[:AT] == parent[:AT] and h[AT]["data"]["parent_head"] == HEAD,
            "different prefix",
        )
        arm = h[AT:]
        requests = [
            rows[e["data"]["entry"]] for e in arm if e["kind"] == "provider.dispatch"
        ]
        head = requests[0]
        require(
            head["id"] > prior and all(r["source"] == "apparatus" for r in requests),
            "execution order",
        )
        prior = requests[-1]["id"]
        body = json.loads(head["body"])
        require(body["cache_prompt"] is False, "unexpected cache treatment")
        schema[name] = next(
            t for t in body["tools"] if t["function"]["name"] == "discover"
        )
        body["tools"].remove(schema[name])
        matched.add(digest(compact(body)))
        grade = cli(path, "evaluate")["assessment"]
        results[name] = dict(
            entry=head["id"],
            request=head["digest"],
            schema=digest(compact(schema[name])),
            output=sum(r["completion"] or 0 for r in requests),
            logical=sum(r["measured"] for r in requests),
            attempts=len(requests),
            denied=sum(
                e["kind"] == "tool.denied" and e["data"]["tool"] == "discover"
                for e in arm
            ),
            filings=sum(e["kind"] == "discovery.proposed" for e in arm),
            methods=sum(e["kind"] == "derivation.cited" for e in arm),
            correct=sum(s["correct"] for s in grade["statements"]),
            supported=grade["supported"],
        )
    require(
        len(matched) == 1
        and results["i1-control"]["request"] == results["i1-validator"]["request"]
        and schema["i1-clarified"] != schema["i1-control"],
        "interface was not the only serialized difference",
    )
    return dict(
        originals=proof["cases"],
        head=HEAD,
        common_ancestor_grants=10,
        first_request_without_discover=next(iter(matched)),
        arms=results,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("action", choices=("cases", "prepare", "verify"))
    args = p.parse_args()
    os.umask(0o077)
    print(
        json.dumps(
            dict(cases=cases, prepare=prepare, verify=verify)[args.action](
                args.base.resolve()
            ),
            indent=2,
        )
    )
