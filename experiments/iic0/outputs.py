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


def forecasts(name, hist, state, executions):
    """Literal predictions on novel words. Previous receipt is prerequisite.

    A job may print a word and string without testing it. Keep untested rows
    and false predictions. Never award any of these as discoveries.
    """
    if state["config"]["evaluation"] != "wheel-8-v1":
        return []
    from hidden_wheel import trace

    world = truth(state["config"]["seed"])
    by = group(hist)
    observations = defaultdict(list)
    for e in hist:
        if e["kind"] == "experiment.trajectory":
            t = e["data"]["trajectory"]
            if trace(world, t["word"]) != t["bits"]:
                raise ValueError("inconsistent measurement")
            observations[t["word"]].append(e)
    result = []
    previous = defaultdict(set)
    for record in executions:
        if not record["success"] or record["received_entry"] is None:
            continue
        k = record["artifact"]
        actor = record["actor"]
        job = state["artifacts"][k]
        ticket = job["ticket"]
        turn = record["turn"]
        # Exclude any preexisting or simultaneous original observation.
        produced = next(
            e["seq"]
            for e in hist
            if e["kind"] == "institution.settled" and e["cause"] == ticket
        )
        for n, line in enumerate(job["content"]["stdout"]["text"].splitlines(), 1):
            m = re.fullmatch(r"([ABT]{1,64})\s+([01]{1,65})", line.strip())
            if not m:
                continue
            word, bits = m.groups()
            trials = observations[word]
            if trials and trials[0]["seq"] <= produced:
                continue
            later = next((e for e in trials if e["actor"] == actor), None)
            entry = None
            lag = None
            if later:
                bucket = by[later["cause"]]
                entry = bucket["provider.dispatch"][0]["entry"]
                lag = bucket["inference.view"][0]["turn"] + 1 - turn
                if entry < record["received_entry"] or lag < 1:
                    raise ValueError("prediction not exposed in time")
            result.append(
                dict(
                    run=name,
                    actor=actor,
                    entry=record["entry"],
                    program=k,
                    line=n,
                    received=record["received_entry"],
                    tested=entry is not None,
                    measured=entry,
                    trial=later["data"]["artifact"] if later else None,
                    earlier_peer=bool(later and later != trials[0]),
                    prior_forecast=bool(previous[actor, word]),
                    differs_from_earlier=any(v != bits for v in previous[actor, word]),
                    turns_later=lag,
                    operations=len(word),
                    readings=len(bits),
                    exact=trace(world, word) == bits,
                )
            )
            previous[actor, word].add(bits)
    return result
