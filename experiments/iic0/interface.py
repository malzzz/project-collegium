"""Prepare or verify the prospective I1 and I2 interface cases. No inference."""

import argparse
import json
import os
import re
from pathlib import Path

from controls import cli, compact, digest, require, save
from diagnostics import events, support, truth
from fork_history import snapshot
from outputs import records
from q6_report import read_provider

CUTS = {
    "i1": (
        "w660047-xhigh",
        323,
        "646d39c77258db60ae14be1d2077302c944d2f3d991e9bf4ae5b813c1509666d",
    ),
    "i2": (
        "w660047-low",
        367,
        "60bad6a1b8b41a392581415838d6eb4a1c2d652d9b206179e8646d06bedf90a8",
    ),
}


def treatment_flags(case):
    treatments = [
        ("control", []),
        ("clarified", ["--clarified"]),
        ("validator", ["--typed-evidence"]),
    ]
    if case == "i2":
        treatments.reverse()
    return {case + "-" + key: opts for key, opts in treatments}


def mixed(base):
    path = base / "research/w660047-low.sqlite"
    hist = events(path)
    state = cli(path, "inspect", "state")
    denied = []
    for e in hist:
        if e["kind"] != "policy.denied" or e["data"]["intent"]["name"] != "discover":
            continue
        args = e["data"]["intent"]["args"]
        op = args["operation"]
        records = [state["artifacts"][k] for k in args["evidence"]]
        raw = [x["content"] for x in records if x["name"] == "trajectory"]
        scripts = [x["content"] for x in records if x["name"] == "computation"]
        destinations, _ = support(raw, op)
        require(
            len(raw) == 9
            and len(scripts) == 1
            and not scripts[0]["job"]["inputs"]
            and args["kind"] == "map"
            and args["targets"] == truth(660047)[op]
            and all(
                ids == (target,)
                for ids, target in zip(destinations, args["targets"], strict=True)
            ),
            "different mixed evidence",
        )
        denied.append(
            dict(
                operation=op,
                true_targets=8,
                raw_sufficient=8,
                trajectories=len(raw),
                unbound_methods=len(scripts),
            )
        )
    require(len(denied) == 2 and not state["claims"], "changed original settlement")
    return dict(head=hist[-1]["hash"], denied=denied, support_credited=0)


def cases(base, case):
    if case == "i2":
        return mixed(base)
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


def prepare(base, case):
    parent_name, cut, head_hash = CUTS[case]
    arms = treatment_flags(case)
    folder = base / "research"
    path = folder / (parent_name + ".sqlite")
    parent = events(path)
    require(
        parent[cut - 1]["hash"] == head_hash and parent[cut - 1]["data"]["quiescent"],
        "wrong parent",
    )
    require(
        all(not (folder / (name + ".sqlite")).exists() for name in arms),
        "existing arms",
    )
    for j, (name, options) in enumerate(arms.items()):
        dst = folder / (name + ".sqlite")
        cli(
            path,
            "branch",
            dst,
            "--at",
            cut,
            "--stage",
            "apparatus",
            "--sample",
            j + 1,
            *options,
        )
        require(events(dst)[:cut] == parent[:cut], "prefix mismatch")
    states = [snapshot(cli(folder / (k + ".sqlite"), "inspect", "state")) for k in arms]
    require(len(set(states)) == 1, "scientific or budget drift")
    proof = dict(
        cases=cases(base, case),
        parent=head_hash,
        sequence=cut,
        scientific=states[0],
        order=list(arms),
    )
    save(folder / f"{case}.cuts", proof)
    return proof


def verify(base, case):
    parent_name, cut, head_hash = CUTS[case]
    arms = treatment_flags(case)
    folder = base / "research"
    proof = json.loads((folder / f"{case}.cuts").read_text())
    require(cases(base, case) == proof["cases"], "changed original case")
    parent = events(folder / (parent_name + ".sqlite"))
    rows = read_provider(base)
    matched = set()
    schema = {}
    results = {}
    prior = 0
    for name in arms:
        path = folder / (name + ".sqlite")
        h = events(path)
        require(
            h[:cut] == parent[:cut] and h[cut]["data"]["parent_head"] == head_hash,
            "different prefix",
        )
        arm = h[cut:]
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
        and results[case + "-control"]["request"]
        == results[case + "-validator"]["request"]
        and schema[case + "-clarified"] != schema[case + "-control"],
        "interface was not the only serialized difference",
    )
    return dict(
        originals=proof["cases"],
        head=head_hash,
        common_ancestor_grants=sum(
            e["kind"] == "provider.dispatch" for e in parent[:cut]
        ),
        first_request_without_discover=next(iter(matched)),
        arms=results,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("action", choices=("cases", "prepare", "verify"))
    p.add_argument("--case", choices=CUTS, default="i1")
    args = p.parse_args()
    os.umask(0o077)
    print(
        json.dumps(
            dict(cases=cases, prepare=prepare, verify=verify)[args.action](
                args.base.resolve(), args.case
            ),
            indent=2,
        )
    )
