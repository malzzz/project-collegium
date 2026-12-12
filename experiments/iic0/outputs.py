"""Post-hoc literal table and receipt diagnostic, never a grade.

Accept only unambiguous, operation-labelled eight-target numeric vectors.
The two labels can share a line. Never interpret a bare list as a claim.
"""

import json
import re
from collections import defaultdict

from diagnostics import group, truth
from history_audit import content

VECTOR = re.compile(
    r"(?<!\S)([AB])\s*[:=]\s*([\[(])\s*([0-7](?:\s*,\s*[0-7]){7})\s*([\])])(?=$|[ ,.\t])"
)


def tables(stdout):
    observed = defaultdict(set)
    for line in stdout.splitlines():
        for op, left, values, right in VECTOR.findall(line):
            if (left, right) in (("(", ")"), ("[", "]")):
                observed[op].add(tuple(int(s) for s in values.split(",")))
    return {k: next(iter(v)) for k, v in observed.items() if len(v) == 1}


def records(name, hist, state):
    buckets = group(hist)
    prefix = max((e["seq"] for e in hist if e["kind"] == "branch.created"), default=0)
    known = {}
    pending = defaultdict(dict)
    items = []
    cfg = state["config"]
    current = truth(cfg["seed"]) if cfg["evaluation"] == "wheel-8-v1" else {}
    for e in hist:
        q = e["cause"]
        actor = e["actor"]
        d = e["data"]
        if e["kind"] == "provider.dispatch":
            messages = json.loads(d["body"])["messages"]
            user = next(
                m
                for m in reversed(messages)
                if m["role"] == "user" and isinstance(m["content"], list)
            )
            for receipt in json.loads(content(user))["receipts"]:
                if not receipt["ok"] or receipt["tool"] != "compute":
                    continue
                artifact = receipt["result"]["artifact"]
                if artifact not in pending[actor]:
                    continue
                if receipt["result"] != known[artifact]:
                    raise ValueError("changed scientific receipt")
                record = pending[actor][artifact]
                if buckets[q]["provider.response"]:
                    record["received_entry"] = d["entry"]
                    del pending[actor][artifact]
                else:
                    record["uncertain_entry"] = d["entry"]
        if e["kind"] != "experiment.computed" or e["seq"] <= prefix:
            continue
        key = d["artifact"]
        known[key] = d
        ok = d["termination"] == "exited" and d["exit_code"] == 0 and not d["truncated"]
        parsed = tables(d["stdout"].get("text", "")) if ok and current else {}
        correct = sum(
            sum(x == y for x, y in zip(current[op], row, strict=True))
            for op, row in parsed.items()
        )
        turn = buckets[q]["inference.view"][0]["turn"] + 1
        item = dict(
            run=name,
            actor=actor,
            entry=buckets[q]["provider.dispatch"][0]["entry"],
            turn=turn,
            artifact=key,
            success=ok,
            printed_arrays=len(parsed),
            correct_cells=correct,
            incorrect_cells=8 * len(parsed) - correct,
            exact_tables=sum(list(v) == current[k] for k, v in parsed.items()),
            received_entry=None,
            uncertain_entry=None,
        )
        pending[actor][key] = item
        items.append(item)
    return items
