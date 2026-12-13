"""Post-hoc S1 method and self-testing audit. Never executed by the subject."""

import argparse
import ast
import json
from pathlib import Path

from cases import exercise, receipt
from controls import require
from diagnostics import events, group, truth
from hidden_wheel import trace


def assignments(source, names):
    data = {}
    for statement in ast.parse(source).body:
        if not isinstance(statement, ast.Assign):
            continue
        for var in statement.targets:
            if isinstance(var, ast.Name) and var.id in names:
                require(var.id not in data, "multiple versions")
                data[var.id] = ast.literal_eval(statement.value)
    require(set(data) == set(names), "missing literal data")
    return data


def inputs(db):
    h = events(db)
    require(h[0]["kind"] == "experiment.created", "not a research history")
    b = group(h)

    def saw(q, item):
        d = b[q]["provider.dispatch"][0]
        require(
            item in receipt(d["body"]) and b[q]["agent.response"],
            "missing delivered result",
        )

    bad = [v["intent"]["args"] for v in b["q9"]["policy.denied"]]
    good = [v["content"] for v in b["q10"]["discovery.proposed"]]
    world = truth(660071)
    require([v["operation"] for v in good] == ["A", "B"], "not the selected repair")
    for d in b["q9"]["tool.denied"]:
        saw("q10", d)
    for a, c in zip(bad, good, strict=True):
        require(
            a["operation"] == a["kind"] == c["kind"] == "map"
            and a["targets"] == c["targets"] == world[c["operation"]]
            and set(a["evidence"]) == set(c["evidence"]),
            "changed filing",
        )
    result = dict(
        corrected_operation_fields=len(bad),
        verified=sum(x["supported"] for x in b["q10"]["discovery.assessed"]),
    )
    # The typed claim language does not support a sensor cycle.
    sensor = []
    items = {
        e["data"]["artifact"]: e["data"]["trajectory"]
        for e in h
        if e["kind"] == "experiment.trajectory"
    }
    for q in ("q11", "q12"):
        (d,) = b[q]["policy.denied"]
        args = d["intent"]["args"]
        obs = items[args["evidence"][0]]
        require(
            args["operation"].lower() == "sensor"
            and args["targets"] == world["sensor"]
            and obs["word"].startswith("TTTTTTT")
            and obs["bits"][:8] == "".join(map(str, world["sensor"])),
            "changed sensor claim",
        )
        sensor.append(dict(ticket=q, reference=args["evidence"][0], accepted=False))
    result["sensor_attempts"] = sensor
    # Check a private memory's literal numeric content, without emitting its text.
    (record,) = b["q12"]["memory.written"]
    require(
        record["scope"] == "personal"
        and all(
            ",".join(map(str, values)) in record["text"].replace(" ", "")
            for values in world.values()
        ),
        "expected literal memory contents",
    )
    result["literal_cycle_and_both_tables_in_personal_memory"] = True

    generation, program = exercise(db, "q13", b["q13"])
    saw("q14", next(x for x in b["q13"]["tool.executed"] if x["tool"] == "compute"))
    planned = ast.literal_eval(program["stdout"]["text"])
    require(
        planned == [v["trajectory"]["word"] for v in b["q14"]["experiment.trajectory"]],
        "generated word mismatch",
    )
    result["word_generation"] = generation
    checks = []
    for acquisition, execution in ((9, 11), (14, 15)):
        q = f"q{execution}"
        ref, out = exercise(db, q, b[q])
        saw(
            f"q{execution + 1}",
            next(x for x in b[q]["tool.executed"] if x["tool"] == "compute"),
        )
        variables = assignments(out["job"]["script"], ["A", "B", "b", "fresh"])
        candidate = dict(
            sensor=variables["b"],
            **{k: [variables[k][i] for i in range(8)] for k in ("A", "B")},
        )
        observations = {
            r["trajectory"]["word"]: r["trajectory"]["bits"]
            for r in b[f"q{acquisition}"]["experiment.trajectory"]
        }
        earlier = {
            e["data"]["trajectory"]["word"]
            for e in h
            if e["kind"] == "experiment.trajectory"
            and int(e["cause"][1:]) < acquisition
        }
        lines = out["stdout"]["text"].splitlines()
        require(
            not out["truncated"]
            and candidate == world
            and observations == dict(variables["fresh"])
            and not earlier.intersection(observations)
            and len(observations) == len(variables["fresh"])
            and all(trace(candidate, w) == bits for w, bits in observations.items())
            and [line.split()[0] for line in lines if line.endswith(" OK")]
            == list(observations),
            "replication mismatch",
        )
        checks.append(
            dict(
                **ref,
                acquired=acquisition,
                novel_words=len(observations),
                max_length=max(map(len, observations)),
                after_both_filings=acquisition > 10,
                exact_prior_copies=len(observations),
                reported_checks_match=True,
            )
        )
    result["checks"] = checks
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--reproduce", action="store_true", required=True)
    print(
        json.dumps(
            inputs(p.parse_args().base / "research/s1.sqlite"), indent=2, sort_keys=True
        )
    )
