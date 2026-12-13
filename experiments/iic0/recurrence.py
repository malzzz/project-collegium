"""Forensic check of M4 and a prospective unprompted recovery. No inference."""

import argparse
import ast
import json
import os
from pathlib import Path

from controls import cli, digest, require
from diagnostics import events, group, truth, wire_calls
from fork_history import snapshot
from history_audit import content, load, verify
from q6_report import read_provider

HEAD = "99f0aa2235c1c37704368ec5e4f86d5aee495b96f412e5c4384dae58dc2f1546"
CUT = 1070
SOURCE = 357
LINE = 27
LOCATION = 7


def retained(base):
    path = base / "research/memo-m4.sqlite"
    hist = events(path)
    require(
        len(hist) == CUT and hist[-1]["hash"] == HEAD and hist[-1]["data"]["quiescent"],
        "moved M4 endpoint",
    )
    return path, hist


def assignment(program, line):
    (match,) = [e for e in ast.parse(program).body if e.lineno == line]
    require(isinstance(match, ast.Assign), "different source statement")
    return match.value


def features(program, target):
    """Narrow syntax indicators. Never run proposed code outside the kernel."""
    try:
        tree = ast.parse(program)
        compile(tree, "<syntax check>", "exec")
    except (ValueError, TypeError, SyntaxError, RecursionError, OverflowError):
        return dict(syntax=False)
    counts = dict(full_slice=0, single_index=0)
    target_count = 0
    for n in ast.walk(tree):
        if not isinstance(n, (ast.SetComp, ast.ListComp, ast.GeneratorExp)):
            continue
        if ast.dump(n) == ast.dump(target):
            target_count += 1
        if len(n.generators) != 1 or not isinstance(n.generators[0].target, ast.Name):
            continue
        v = n.generators[0].target.id
        # Same syntactic family as the observed concatenation. Other
        # implementations are left unclassified, never called incorrect.
        if not any(isinstance(o, ast.Mod) for o in ast.walk(n.elt)):
            continue
        for item in ast.walk(n.elt):
            if not isinstance(item, ast.Subscript):
                continue
            s = item.slice
            if (
                isinstance(s, ast.Slice)
                and isinstance(s.lower, ast.Name)
                and s.lower.id == v
                and s.upper is None
                and s.step is None
            ):
                counts["full_slice"] += 1
            if isinstance(s, ast.Name) and s.id == v:
                counts["single_index"] += 1
    return dict(syntax=True, exact_expression=target_count, **counts)


def anchor(base):
    path, hist = retained(base)
    by = group(hist)
    archive = cli(path, "inspect", "state")["artifacts"]
    earlier = by["q8"]["experiment.computed"][0]
    last = by["q30"]["experiment.computed"][0]
    k = earlier["artifact"]
    job = archive[k]["content"]["job"]
    (receipt,) = [v for v in by["q26"]["artifact.retrieved"] if v["id"] == k]
    require(
        receipt["content"] == archive[k]["content"]
        and receipt["hash"] == archive[k]["hash"],
        "retrieval mismatch",
    )
    program = job["script"]
    target = assignment(program, LINE)
    (slice_node,) = [
        n
        for n in ast.walk(target)
        if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice)
    ]
    expression = ast.get_source_segment(program, slice_node)
    new = archive[last["artifact"]]["content"]["job"]["script"]
    require(
        features(program, target)["full_slice"] == 1
        and features(new, target)["exact_expression"] == 1,
        "changed computation",
    )
    return hist, k, program, target, expression


def evidence(base, reproduce=False):
    hist, key, source, target, expr = anchor(base)
    by = group(hist)
    rows = read_provider(base)
    ids = []
    for turn in range(25, 31):
        (dispatch,) = by["q" + str(turn)]["provider.dispatch"]
        r = rows[dispatch["entry"]]
        saved = load(base / "renders" / f"{r['id']}.json.gz")
        verify(r, saved)
        match = int(turn >= 27)
        require(
            saved["prompt"].count(expr) == r["body"].count(expr) == match,
            "unexpected additional path",
        )
        if match:
            (m,) = [m for m in json.loads(r["body"])["messages"] if expr in content(m)]
            state = json.loads(content(m))
            require(
                state["turn"] == 26
                and any(
                    d.get("result", {}).get("id") == key for d in state["receipts"]
                ),
                "not the retrieved artifact",
            )
            ids.append(r["id"])
    last = by["q30"]["experiment.computed"][0]
    earlier = by["q8"]["experiment.computed"][0]
    require(
        ids[-1] == SOURCE
        and earlier["exit_code"] == 0
        and last["termination"] == "failed"
        and last["exit_code"] == 1,
        "original outcome changed",
    )
    ring = "".join(map(str, truth(660071)["sensor"]))
    erroneous = {ring[i:] + ring[(i + 1) % 8] + ring[(i + 2) % 8] for i in range(8)}
    triples = {(ring * 2)[i : i + 3] for i in range(8)}
    trace = last["stderr"]["text"]
    printed = earlier["stdout"]["text"]
    require(
        len(triples) == 8
        and erroneous != triples
        and str(sorted(erroneous)) in printed
        and str(sorted(triples)) in printed
        and "line 6," in trace
        and ast.literal_eval(trace.split("AssertionError: ")[-1]) == erroneous,
        "different assertion",
    )
    # Confirm that the indexed demonstration in the first job uses another ring.
    alt = ast.literal_eval(assignment(source, 30))
    other = "".join(map(str, alt))
    require(
        other != ring and {(other * 2)[i : i + 3] for i in range(8)} == triples,
        "different comparison",
    )
    if reproduce:
        for item in (earlier, last):
            check = cli(base / "research/memo-m4.sqlite", "reproduce", item["artifact"])
            require(
                check["environment_matched"]
                and check["result"]["exit_code"] == item["exit_code"],
                "environment mismatch",
            )
            if item == earlier:
                require(check["outputs_matched"], "original printed data changed")
            else:
                # Python can print an unordered set in a different order.
                err = check["result"]["stderr"]["text"]
                require(
                    "line 6," in err
                    and ast.literal_eval(err.split("AssertionError: ")[-1])
                    == erroneous,
                    "failed assertion did not reproduce",
                )
    return dict(
        head=HEAD,
        old=key,
        old_entry=by["q8"]["provider.dispatch"][0]["entry"],
        retrieved=by["q26"]["provider.dispatch"][0]["entry"],
        visible_in=ids,
        later=last["artifact"],
        expression_sha256=digest(ast.dump(target)),
        incorrect_window_lengths=sorted(map(len, erroneous)),
        valid_windows=len(triples),
        alternate_example_uses_another_ring=True,
        reproduced_semantically=reproduce,
    )


def recovery(base, prepare):
    db, hist = retained(base)
    dest = base / "research/r3.sqlite"
    if prepare:
        require(not dest.exists(), "existing recovery")
        cli(db, "branch", dest, "--stage", "reserve", "--sample", 31)
    clone = events(dest)
    require(
        clone[:CUT] == hist and clone[CUT]["data"]["parent_head"] == HEAD,
        "nested branch drift",
    )
    if prepare:
        original = cli(db, "inspect", "state")
        child = cli(dest, "inspect", "state")
        require(
            snapshot(original) == snapshot(child)
            and original["config"]["study"]["calibration"]
            == child["config"]["study"]["calibration"],
            "recovery state drift",
        )
        return dict(parent=HEAD, state=snapshot(original))
    rows = read_provider(base)
    tail = clone[CUT:]
    grants = [
        rows[e["data"]["entry"]] for e in tail if e["kind"] == "provider.dispatch"
    ]
    require(
        1 <= len(grants) <= 6
        and all(g["source"] == "reserve" for g in grants)
        and sum(e["kind"] == "agent.response" for e in tail) <= 3,
        "recovery bounds",
    )
    b = json.loads(grants[0]["body"])
    latest = next(
        json.loads(content(m))
        for m in reversed(b["messages"])
        if m["role"] == "user" and isinstance(m["content"], list)
    )
    check = group(hist)["q30"]["experiment.computed"][0]
    require(
        not b["cache_prompt"]
        and latest["turn"] == 30
        and any(item["result"] == check for item in latest["receipts"] if item["ok"]),
        "failure receipt missing",
    )
    _, _, _, target, _ = anchor(base)
    jobs = []
    for g in grants:
        calls, _ = wire_calls(g["reply"])
        for c in calls:
            if c["name"] == "compute":
                jobs.append(
                    dict(entry=g["id"], **features(c["args"].get("script"), target))
                )
    return dict(
        parent=HEAD,
        head=clone[-1]["hash"],
        entries=[g["id"] for g in grants],
        failure_in_first_request=True,
        proposals=jobs,
        executed=[
            dict(
                artifact=e["data"]["artifact"],
                code=e["data"]["exit_code"],
                status=e["data"]["termination"],
            )
            for e in tail
            if e["kind"] == "experiment.computed"
        ],
    )


def mathematical_check(base):
    """Separate repair of the original assertion from later scientific validity."""
    import itertools

    from cases import exercise, receipt
    from followthrough import assignments
    from hidden_wheel import trace
    from paths import pair_count

    db = base / "research/r3.sqlite"
    history = events(db)
    observations = {
        e["data"]["trajectory"]["word"]: e["data"]["trajectory"]["bits"]
        for e in history
        if e["kind"] == "experiment.trajectory"
    }
    steps = group(history)
    first, one = exercise(db, "q31", steps["q31"])
    _, two = exercise(db, "q33", steps["q33"])
    require(
        [e["cause"] for e in history[CUT:] if e["kind"] == "provider.dispatch"]
        == ["q31", "q32", "q33"]
        and any(
            r.get("result", {}).get("artifact") == first["artifact"]
            for r in receipt(steps["q32"]["provider.dispatch"][0]["body"])
        ),
        "different exposure sequence",
    )
    x = assignments(one["job"]["script"], ["b", "probesA", "probesB"])
    y = assignments(two["job"]["script"], ["b", "A", "B", "obs"])
    a = x["probesA"] | x["probesB"]
    both = dict(y["obs"])
    actual = truth(660071)
    require(
        x["b"] == y["b"] == actual["sensor"]
        and y["A"] == actual["A"]
        and y["B"] == actual["B"],
        "wrong copied map",
    )
    first_seen = {
        e["data"]["trajectory"]["word"]
        for e in history[:CUT]
        if e["kind"] == "experiment.trajectory"
    }
    require(
        set(a) <= first_seen and len(set(observations) - first_seen) == 4,
        "changed follow-up evidence",
    )
    for group_ in (a, both):
        require(
            all(observations[k] == v == trace(actual, k) for k, v in group_.items())
            and pair_count(tuple(sorted(group_.items()))) == 1,
            "bad copied data or multiple feasible devices",
        )
    ring = "".join(map(str, x["b"]))
    triples = {(ring + ring)[i : i + 3] for i in range(8)}
    printed = one["stdout"]["text"]
    require(
        len(triples) == 8
        and str(sorted(triples)) in printed
        and "joint permutation solutions: 2" in printed
        and "joint permutation solutions: 16" in printed,
        "unverified first program",
    )
    # The second program substitutes the all-zero map on A even for mixed
    # words. Compare against an analyst check that fixes the actual A.
    test = next(n for n in ast.parse(two["job"]["script"]).body if n.lineno == 29)
    require(
        "bits_of(w, [0] * 8, list(p))" in ast.unparse(test)
        and "if 'B' in w" in ast.unparse(test),
        "changed mixed filter",
    )
    trials = [(w, b) for w, b in both.items() if "B" in w]
    mixed = [(w, b) for w, b in trials if "A" in w]

    def count(fixed):
        results = []
        for p in itertools.permutations(range(8)):
            model = dict(sensor=x["b"], A=fixed, B=p)
            if all(trace(model, w) == v for w, v in trials):
                results.append(list(p))
        return results

    require(
        len(mixed) == 4
        and count([0] * 8) == []
        and count(y["A"]) == [y["B"]]
        and "B solutions (all B obs): 0" in two["stdout"]["text"]
        and "model mismatches: []" in two["stdout"]["text"],
        "unchecked program report",
    )
    return dict(
        original_error_fixed=True,
        first_records=len(a),
        distinct_triples=len(triples),
        reported_candidates=[2, 16],
        terminal_records=len(both),
        mixed_words=len(mixed),
        compatible_full_pairs=[1, 1],
        B_with_placeholder_A=0,
        B_with_correct_A=1,
        true_joint_mismatches=0,
        terminal_output_delivered=False,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("action", choices=("diagnose", "prepare", "verify"))
    p.add_argument("--reproduce", action="store_true")
    a = p.parse_args()
    os.umask(0o077)
    value = (
        evidence(a.base.resolve(), a.reproduce)
        if a.action == "diagnose"
        else recovery(a.base.resolve(), a.action == "prepare")
    )
    if a.action == "verify" and a.reproduce:
        value["recheck"] = mathematical_check(a.base.resolve())
    print(json.dumps(value, sort_keys=True, indent=2))
