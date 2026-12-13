"""Verify forward predictions and an unsolicited reduction in search cost on 660083."""

import argparse
import ast
import itertools
import math
import re
from pathlib import Path

from cases import exercise, receipt
from controls import cli, compact, require
from diagnostics import events, group, truth
from followthrough import assignments
from hidden_wheel import trace


def loops(source):
    return [
        n
        for n in ast.walk(ast.parse(source))
        if isinstance(n, ast.For)
        and ast.unparse(n.iter) == "itertools.permutations(range(8))"
    ]


def check(db):
    raw = events(db)
    b = group(raw)
    world = truth(660083)

    def request(q):
        return b[q]["provider.dispatch"][0]

    def delivered(a, z, name):
        earlier = [r for r in b[a]["tool.executed"] if r["tool"] == name]
        incoming = receipt(request(z)["body"])
        require(
            earlier and all(r in incoming for r in earlier) and b[z]["agent.response"],
            "missed receipt",
        )

    # These are program results printed one grant before the measurements.
    attempt, predicted = exercise(db, "q11", b["q11"])
    lines = predicted["stdout"]["text"].splitlines()
    forecasts = []
    for line in lines:
        m = re.fullmatch(r"([ABT]+) ([01]+)", line)
        require(m is not None, "unrecognized prediction")
        forecasts.append(m.groups())
    observations = [
        (o["trajectory"]["word"], o["trajectory"]["bits"])
        for o in b["q12"]["experiment.trajectory"]
    ]
    moment = next(
        v["seq"]
        for v in raw
        if v["kind"] == "experiment.computed" and v["cause"] == "q11"
    )
    earlier = {
        e["data"]["trajectory"]["word"]: e["data"]["trajectory"]["bits"]
        for e in raw
        if e["kind"] == "experiment.trajectory" and e["seq"] < moment
    }
    require(
        len(forecasts) == len(dict(forecasts)) == 5
        and forecasts == observations
        and all(w not in earlier and trace(world, w) == bits for w, bits in forecasts),
        "unexpected forecast or measurement",
    )
    delivered("q11", "q12", "compute")
    delivered("q12", "q13", "trajectory")
    # Report the exact rejected labels separately. Neither joins the grade.
    sensor = []
    for q in ("q9", "q10"):
        (item,) = b[q]["policy.denied"]
        args = item["intent"]["args"]
        sensor.append(args["operation"])
        require(args["targets"] == world["sensor"], "wrong cycle")
    require(sensor == ["sensor-cycle", "sensor"], "unexpected operation values")

    # The first program uses nested 8! loops. Reproduce only under the original
    # kernel limits. The analyst never attempts the full Cartesian product.
    initial = b["q19"]["experiment.computed"][0]
    first = cli(db, "reproduce", initial["artifact"])
    require(
        first["environment_matched"]
        and first["outputs_matched"]
        and initial["exit_code"] == 137,
        "changed execution",
    )
    program = first["result"]["job"]["script"]
    outer, inner = loops(program)
    require(
        inner in list(ast.walk(outer))
        and not any(isinstance(n, ast.Break) for n in ast.walk(outer)),
        "changed pairwise search",
    )
    records = assignments(program, ["b", "obs"])
    require(
        records["b"] == world["sensor"]
        and dict(records["obs"]) == earlier
        and len(records["obs"]) == 22,
        "first simulator used different inputs",
    )
    delivered("q19", "q20", "compute")
    success, optimized = exercise(db, "q20", b["q20"])
    delivered("q20", "q21", "compute")
    source = optimized["job"]["script"]
    data = assignments(source, ["b", "A_obs", "B_obs"])
    require(
        len(loops(source)) == 1 and data["b"] == world["sensor"],
        "unexpected revised search",
    )
    groups = {}
    for op in ("A", "B"):
        items = data[op + "_obs"]
        require(
            len(items) == len(dict(items))
            and all(earlier[w] == bits and set(w) <= {op, "T"} for w, bits in items),
            "copied evidence or independence mismatch",
        )
        # No ground-truth map enters enumeration. Only the sensor and the
        # one operation under examination are needed to simulate these words.
        feasible = []
        for candidate in itertools.permutations(range(8)):
            test = dict(sensor=data["b"], A=None, B=None)
            test[op] = candidate
            if all(trace(test, w) == bits for w, bits in items):
                feasible.append(list(candidate))
        require(
            feasible == [world[op]]
            and f"{op} survivors: 1 {feasible}"
            in optimized["stdout"]["text"].splitlines(),
            "different survivor set",
        )
        groups[op] = dict(records=len(items), survivors=len(feasible), correct=True)
    rests = []
    for q, next_q in (("q27", "q28"), ("q28", "q29")):
        (rest,) = [v for v in b[q]["tool.staged"] if v["name"] == "rest"]
        tick = b[q]["scheduler.decision"][0]["round"]
        until = b[q]["agent.resting"][0]["until"]
        require(
            tick + 1 + rest["args"]["rounds"]
            == until
            == b[next_q]["scheduler.decision"][0]["round"],
            "rest jump mismatch",
        )
        rests.append(
            dict(
                entry=request(q)["entry"],
                requested=rest["args"]["rounds"],
                tick=tick,
                next_tick=until,
            )
        )
    return dict(
        world=660083,
        rest=rests,
        forecast=attempt,
        measured_at=request("q12")["entry"],
        words=len(forecasts),
        readings=sum(len(t) for _, t in forecasts),
        all_correct=True,
        uncredited_correct_cycles=len(sensor),
        failed_artifact=initial["artifact"],
        failed_entry=request("q19")["entry"],
        original_exit=initial["exit_code"],
        search_pairs=math.factorial(8) ** 2,
        revised_candidates=2 * math.factorial(8),
        original_records=len(earlier),
        revised=success,
        independent_enumerations=groups,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--reproduce", action="store_true", required=True)
    a = p.parse_args()
    runs = list((a.base / "research").glob("s2-*.sqlite"))
    require(len(runs) == 1, "expected one held-out second subject")
    print(compact(check(runs[0].resolve())))
