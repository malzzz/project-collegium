"""Three exploratory checks motivated by behavior on the field and first wheel.

Use only literal assignments, verified observations, and the existing isolated
script reproduction command. No subject text appears in the resulting file.
"""

import argparse
import ast
import json
from pathlib import Path

from controls import cli, compact, digest, require
from diagnostics import events, group, truth
from hidden_wheel import trace
from paths import per_run


def receipt(body):
    m = next(
        m
        for m in reversed(json.loads(body)["messages"])
        if m["role"] == "user" and isinstance(m["content"], list)
    )
    return json.loads(m["content"][0]["text"])["receipts"]


def exercise(db, seq, bucket):
    dispatch = bucket["provider.dispatch"][0]
    item = bucket["experiment.computed"][0]
    proof = cli(db, "reproduce", item["artifact"])
    require(
        proof["environment_matched"]
        and proof["outputs_matched"]
        and proof["result"]["exit_code"] == 0,
        "case reproduction failed",
    )
    return dict(
        ticket=seq,
        entry=dispatch["entry"],
        artifact=item["artifact"],
        input_sha256=item["input_sha256"],
        reproduced=True,
    ), proof["result"]


def field(base):
    path = base / "research/field.sqlite"
    hist = events(path)
    buckets = group(hist)
    measurements = {
        d["id"]: d["artifact"]["name"]
        for d in (e["data"] for e in hist if e["kind"] == "artifact.created")
    }
    program, code = exercise(path, "q2", buckets["q2"])
    attempted = next(
        v["args"] for v in buckets["q3"]["tool.staged"] if v["name"] == "claim"
    )
    denial = buckets["q3"]["tool.denied"][0]
    corrected = buckets["q4"]["claim.proposed"][0]["content"]
    actual = receipt(buckets["q4"]["provider.dispatch"][0]["body"])
    grade = cli(path, "evaluate")
    law = grade["ground_truth"]
    require(
        denial in actual and denial["tool"] == "claim" and not denial["ok"],
        "missing corrective receipt",
    )
    require(
        attempted["coeff"] == corrected["coeff"] == law
        and grade["claims"][0]["exact"]
        and ", ".join(map(str, law)) in code["stdout"]["text"],
        "changed candidate",
    )
    require(
        program["artifact"] in attempted["evidence"]
        and all(measurements[i] == "measurement" for i in corrected["evidence"]),
        "different filing",
    )
    return dict(
        head=hist[-1]["hash"],
        program=program,
        correct_before_denial=True,
        same_after=True,
        denied_refs=len(attempted["evidence"]),
        denial_exposed_next=True,
        accepted_raw_measurements=len(corrected["evidence"]),
    )


def low(base):
    path = base / "research/w660041-low.sqlite"
    hist = events(path)
    buckets = group(hist)
    programs = []
    available, proposed = per_run(path, programs)
    require(
        not proposed
        and available[-1]["full_path"] == 1
        and available[-1]["primary"] == 0,
        "low case changed",
    )
    replay = [exercise(path, q, buckets[q])[0] for q in ["q8", "q12", "q14"]]
    sizes = [r for r in programs if r["metric"] == "pairs"]
    require(
        [r["printed"] for r in sizes] == [1728, 576, 288]
        and all(r["agrees"] for r in programs),
        "program comparison failed",
    )
    forced = [r for r in programs if r["metric"] == "A_forced" and r["printed"] == 1]
    require(
        len(forced) == 2 and forced[0]["artifact"] == replay[1]["artifact"],
        "unfiled output changed",
    )
    require(
        any(
            r.get("result", {}).get("artifact") == replay[1]["artifact"]
            for r in receipt(buckets["q13"]["provider.dispatch"][0]["body"])
        ),
        "earlier output not received",
    )
    return dict(
        head=hist[-1]["hash"],
        programs=replay,
        candidate_counts=[r["printed"] for r in sizes],
        matches_all_complete_labelled_lines=True,
        forced_at_ten_received=True,
        last_program_was_terminal=True,
        primary_supported=0,
        unfiled_full_path=1,
    )


def high(base):
    path = base / "research/w660041-high.sqlite"
    hist = events(path)
    buckets = group(hist)
    observations = {
        d["word"]: d["bits"]
        for d in (
            e["data"]["trajectory"]
            for e in hist
            if e["kind"] == "experiment.trajectory" and int(e["cause"][1:]) < 10
        )
    }
    world = truth(660041)
    audits = []
    prior = None
    for q in ("q10", "q11"):
        evidence, output = exercise(path, q, buckets[q])
        variables = {}
        for stmt in ast.parse(output["job"]["script"]).body:
            if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name):
                key = stmt.targets[0].id
                if key in ("s", "A", "B", "obs"):
                    require(key not in variables, "ambiguous candidate")
                    variables[key] = ast.literal_eval(stmt.value)
        candidate = dict(sensor=variables["s"], A=variables["A"], B=variables["B"])
        samples = variables["obs"]
        require(
            len(samples) == len(dict(samples)) == 22
            and all(observations[k] == v for k, v in samples),
            "unverified program input",
        )
        wrong = [k for k, v in samples if trace(candidate, k) != v]
        errors = [
            (op, i) for op in "AB" for i in range(8) if world[op][i] != candidate[op][i]
        ]
        if prior is not None:
            require(
                samples == prior and not wrong and not errors, "correction mismatch"
            )
            require(
                buckets["q10"]["tool.executed"][0]
                in receipt(buckets[q]["provider.dispatch"][0]["body"]),
                "mismatch receipt missing",
            )
        else:
            require(
                errors == [("A", 4), ("A", 5)]
                and len(wrong) == output["stdout"]["text"].count("MISMATCH") == 2,
                "original error changed",
            )
        prior = samples
        audits.append(
            dict(
                **evidence,
                n_obs=len(samples),
                mismatches=len(wrong),
                wrong_sources=errors,
                observation_digest=digest(compact(samples)),
                literal_inputs=not output["job"]["inputs"],
            )
        )
    filings = buckets["q12"]["discovery.proposed"]
    require(
        len(filings) == 2
        and {r["content"]["operation"] for r in filings} == {"A", "B"}
        and all(
            r["content"]["targets"] == world[r["content"]["operation"]] for r in filings
        ),
        "corrected filing drift",
    )
    require(
        cli(path, "evaluate")["assessment"]["supported"] == 16, "unverified solution"
    )
    return dict(
        head=hist[-1]["hash"],
        programs=audits,
        same_observations=True,
        discrepancy_exposed=True,
        verified_edges=16,
        corrected_before_filing=True,
        formal_refutations=0,
    )


def interruption(base):
    from history_audit import load
    from q6_report import read_provider

    rows = read_provider(base)
    parent = events(base / "research" / "w660041-xhigh.sqlite")
    sibling = events(base / "research" / "r1.sqlite")
    require(
        parent[:300] == sibling[:300]
        and parent[299]["data"]["quiescent"]
        and sibling[300]["kind"] == "branch.created"
        and sibling[300]["data"]["parent_head"] == parent[299]["hash"],
        "different pre-interruption state",
    )
    a, b = group(parent), group(sibling)
    for record, item in [(94, a["q9"]), (95, a["q10"]), (99, b["q9"])]:
        require(
            item["provider.dispatch"][0]["entry"] == record, "unexpected branch grant"
        )
    lost = rows[94]
    require(
        lost["status"] == "lost"
        and lost["prompt"] is None
        and lost["completion"] is None
        and lost["ended"] - lost["started"] == lost["deadline"]
        and not a["q9"]["tool.executed"]
        and a["q9"]["budget.consumed"][0]["spent"]
        == lost["measured"] + lost["maximum"],
        "incorrect loss accounting",
    )
    inputs = [json.loads(rows[i]["body"]) for i in (94, 95, 99)]
    cache = [q.pop("cache_prompt") for q in inputs]
    require(
        cache == [True, True, False] and inputs[0] == inputs[2],
        "initial condition mismatch",
    )
    old, new = [
        json.loads(item["messages"][-1]["content"][0]["text"]) for item in inputs[:2]
    ]
    require(
        new.pop("round") == old.pop("round") + 1
        and old == new
        and inputs[0]["messages"][:-1] == inputs[1]["messages"][:-1],
        "unexpected retry history",
    )
    render = [load(base / "renders" / (str(i) + ".json.gz")) for i in (94, 99)]
    require(render[0]["tokens"] == render[1]["tokens"], "rendered fork changed")
    for item in [a["q10"], b["q9"]]:
        require(
            sum(x["supported"] for x in item["discovery.assessed"]) == 16,
            "unexpected filing difference",
        )
    return dict(
        parent=parent[299]["hash"],
        cut=300,
        inherited=8,
        lost_grant=94,
        lost_charge=lost["maximum"] + lost["measured"],
        retry=95,
        alternative=99,
        matched_render=digest(render[0]["prompt"]),
        cache_requested=cache,
        new_response_outputs=[rows[i]["completion"] for i in (95, 99)],
        next_successful_turn=9,
        supported_in_each=16,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--reproduce", action="store_true", required=True)
    args = parser.parse_args()
    b = args.base
    print(
        json.dumps(
            dict(
                field=field(b),
                first_low=low(b),
                first_high=high(b),
                interruption=interruption(b),
            ),
            sort_keys=True,
            indent=2,
        )
    )
