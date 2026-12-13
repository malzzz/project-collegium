"""Diagnose parsed wheel calls without ever turning rejected work into credit."""

import json
from collections import defaultdict

from controls import require
from diagnostics import group, support, truth, wire_calls


def labels(args, world, trajectories):
    op, kind = args.get("operation"), args.get("kind")
    valid_op = op in ("A", "B")
    valid_kind = kind in ("map", "exclude")
    vector = args.get("targets")
    numeric = (
        isinstance(vector, list)
        and len(vector) == 8
        and all(type(v) is int and -1 <= v < 8 for v in vector)
    )
    info = dict(
        operation_valid=valid_op,
        kind_valid=valid_kind,
        operation_bytes=len(op.encode()) if isinstance(op, str) else None,
        vector_valid=numeric,
    )
    # Post-hoc content matches on values outside the accepted claim language.
    # Neither a vector match nor a sensor measurement is a filed operation.
    if numeric and not valid_op:
        info["matches_one_whole_table"] = vector in (world["A"], world["B"])
    if (
        numeric
        and isinstance(op, str)
        and op.lower() == "sensor"
        and kind in ("map", "cycle")
        and set(vector) <= {0, 1}
    ):
        info["sensor_match"] = vector == world["sensor"]
        info["sensor_matches_cited_cycle"] = any(
            t["word"].startswith("TTTTTTT")
            and "".join(map(str, vector)) == t["bits"][:8]
            for t in trajectories
        )
    if not (valid_op and valid_kind and numeric):
        return info
    active = [(i, v) for i, v in enumerate(vector) if v >= 0]
    exclusion = kind == "exclude"
    correct = [(i, v) for i, v in active if (world[op][i] == v) != exclusion]
    candidates, _ = support(trajectories, op)
    supported = sum(
        v not in candidates[i] if exclusion else candidates[i] == (v,)
        for i, v in correct
    )
    return dict(
        **info,
        operation=op,
        negative=exclusion,
        assertions=len(active),
        correct=len(correct),
        false=len(active) - len(correct),
        sufficient_subset=supported,
    )


def diagnose(name, hist, state, rows, analysis):
    # Never decide that a string *looks* like A or like a valid artifact.
    if state["config"]["evaluation"] != "wheel-8-v1":
        return []
    world = truth(state["config"]["seed"])
    by = group(hist)
    made = {}
    seen = defaultdict(set)
    scored = {x["claim"]: x["statements"] for x in analysis["filings"]}
    steps = {r["q"]: r for r in analysis["curve"] if r["dispatched"] and r["new"]}
    output = []

    def refs(args, key):
        a = args.get(key)
        return [r for r in a if isinstance(r, str)] if isinstance(a, list) else []

    for e in hist:
        actor, k, q, d = e["actor"], e["kind"], e["cause"], e["data"]
        if k == "artifact.created":
            made.setdefault(d["id"], e["seq"])
        if k == "message.exposed":
            seen[actor].update(json.loads(d["rendered"])["refs"])
        if k != "institution.settled" or q not in steps:
            continue
        step = steps[q]
        bucket = by[q]
        cut = bucket["inference.view"][0]["cut"]
        receipts = {
            r["call"]: r
            for key in ("tool.executed", "tool.denied")
            for r in bucket[key]
        }
        for position, c in enumerate(wire_calls(rows[step["entry"]]["reply"])[0]):
            if c["name"] != "discover":
                continue
            args = c["args"]
            ids = set(refs(args, "evidence"))
            methods = set(refs(args, "methods"))
            items = {
                k: state["artifacts"][k]
                for k in ids | methods
                if k in made
                and made[k] <= cut
                and (state["artifacts"][k]["owner"] == actor or k in seen[actor])
            }
            traces = [
                v["content"]
                for k, v in items.items()
                if k in ids
                and v["name"] == "trajectory"
                and isinstance(v["content"], dict)
            ]
            programs = [
                v["content"]
                for v in items.values()
                if v["name"] == "computation" and isinstance(v["content"], dict)
            ]
            fields = labels(args, world, traces)
            receipt = receipts.get(c["call"])
            require(bool(receipt) == step["success"], "missing filing receipt")
            result = (
                "discarded" if not receipt else ("filed" if receipt["ok"] else "denied")
            )
            claim = None
            if result == "filed":
                claim = receipt["result"]["claim"]
                grade = scored[claim]
                require(
                    fields["correct"] == sum(x["correct"] for x in grade)
                    and fields["sufficient_subset"]
                    == sum(
                        x["correct"] and x["witness"] != "unsupported" for x in grade
                    )
                    and len(grade) == fields["assertions"],
                    "submission inconsistency",
                )
            output.append(
                dict(
                    run=name,
                    entry=step["entry"],
                    actor=actor,
                    position=position,
                    intended_turn=bucket["inference.view"][0]["turn"] + 1,
                    settlement=result,
                    claim=claim,
                    raw_refs=len(traces),
                    computation_refs=len(programs),
                    unbound_computations=sum(not p["job"]["inputs"] for p in programs),
                    unresolved_refs=len(ids | methods) - len(items),
                    method_field=len(methods),
                    **fields,
                )
            )
    return output
