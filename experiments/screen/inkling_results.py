"""Reconstruct II-C.0-E.1 from protected evidence. Offline and content-minimal."""

import argparse
import ast
from collections import Counter, defaultdict
from os.path import commonprefix
import csv
import gzip
import json
from pathlib import Path
import re
import sqlite3
from contextlib import closing

from inkling_budget import (
    OLD,
    PLAN,
    PARENT,
    PROFILE,
    PIN,
    ARMS,
    DURATION,
    rows,
    audit_arm,
    original,
    cli,
    events,
    require,
    compact,
    digest,
    load,
    affordable,
)
from inkling_native import tasks, classify, agreement
from campaign import hash_chain, outputs, projection, readback, table
from diagnostics import evaluate, group, cost, wire_calls, truth
from history_audit import content
from meter import parse
from service_audit import server
from witness import trace

DATA = Path(__file__).resolve().parents[2] / "docs/qualification/data"
LIMITS = [14, 2_000_000, 80_000, 4_500_000]


def json_file(path):
    return json.loads(path.read_text())


def historical_lookup(base):
    state = cli(base / "exact.sqlite", "inspect", "state")
    raw = next(
        v["content"]["bits"] for v in state["artifacts"].values() if v["ticket"] == "q1"
    )
    key = next(k for k, v in state["artifacts"].items() if v["ticket"] == "q2")
    record = state["artifacts"][key]["content"]
    triples = [
        re.findall(r"\d+", line) for line in record["stdout"]["text"].splitlines()[:8]
    ]
    require(
        len(triples) == 8
        and all(
            len(t) == 5
            and int(t[0]) == i == int(t[-1])
            and "".join(t[1:4]) == (raw[:8] * 2)[i : i + 3]
            for i, t in enumerate(triples)
        ),
        "prior sensor lookup differs",
    )
    replay = cli(base / "exact.sqlite", "reproduce", key)
    return dict(
        artifact=key,
        sequence=54,
        prior_measurement=27,
        exposed_at=71,
        correct_lookup_triples=len(triples),
        environment_matched=replay["environment_matched"],
        outputs_matched=replay["outputs_matched"],
    )


def compare_program(text, script, error, device, raw):
    """Ancillary literal check for the program's operation-labelled dictionaries.

    The main endpoint never reads stdout. Never run researcher code here.
    """
    result = {}
    for line in text.splitlines():
        m = re.fullmatch(
            r"([AB]) = (\{[0-7:, ]{46,64}\}) perm(?:utation)?\? (True|False)", line
        )
        if m:
            data = ast.literal_eval(m[2])
            require(
                set(data) == set(range(8)) and m[1] not in result,
                "ambiguous program table",
            )
            result[m[1]] = [data[i] for i in range(8)]
    literals = {}
    try:
        for node in ast.parse(script).body:
            if (
                isinstance(node, ast.Assign)
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in {"A_bits", "B_bits", "s"}
            ):
                literals[node.targets[0].id] = ast.literal_eval(node.value)
    except (ValueError, SyntaxError):
        literals = {}
    checks = []
    for op in "AB":
        d = literals.get(op + "_bits")
        if type(d) is dict and set(d) == set(range(8)):
            checks.extend(raw.get("T" * i + op + "TT") == d[i] for i in range(8))
    cause = re.findall(
        r"^(KeyError|AssertionError|IndexError|TypeError|ValueError|SyntaxError)\b",
        error,
        re.M,
    )
    return dict(
        sensor_copy=literals["s"] == list(map(int, raw["TTTTTTTT"][:8]))
        if "s" in literals
        else None,
        measurement_literals=len(checks),
        exact_copies=sum(checks),
        converts_bits=bool(re.search(r"\[int\(c\) for c in bits\]", script)),
        string_lookup_error=bool(
            re.search(r"KeyError: \('[01]', '[01]', '[01]'\)", error)
        ),
        error_type=cause[-1] if cause else None,
        labelled_dictionary_cells=8 * len(result),
        dictionary_correct=sum(
            v == device[op][i]
            for op, array in result.items()
            for i, v in enumerate(array)
        ),
        matching_permutations=sum(
            sorted(array) == list(range(8)) for array in result.values()
        ),
    )


def bills(base, ledger):
    seal = json_file(base / "seal.json")
    require(
        seal == cli(base / "phase.sqlite", "phase-status")
        and seal["closed"]
        and seal["limits"] == LIMITS
        and seal["manifest_sha256"] == PIN
        and not any(seal[k] for k in ("pending", "active", "overspent_attempts")),
        "bad closure",
    )
    with closing(
        sqlite3.connect((base / "phase.sqlite").as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.row_factory = sqlite3.Row
        require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "integrity")
        start = db.execute("select started from origin").fetchone()[0]
        end = db.execute("select ended from closure").fetchone()[0]
        sessions = {r["id"]: r for r in db.execute("select * from sessions")}
    require(end - start == seal["wall_ms"] <= 4_500_000, "clock overrun")
    total = Counter()
    attempts = Counter()
    output = Counter()
    previous = start
    for j, (i, r) in enumerate(ledger.items(), 1):
        arm = r["source"]
        s = sessions[r["session"]]
        spec = PLAN["openings"][arm]
        require(
            i == 24 + j
            and r["backend"] == s["backend"] == "inkling"
            and r["worker"] == 0
            and s["gpu"] == 3
            and start <= s["started"] <= r["started"] <= r["ended"] <= s["ended"] <= end
            and previous <= r["started"]
            and r["started"] - start + DURATION + 30000 <= 4_500_000,
            "concurrency, timing or lineage",
        )
        require(
            r["ticket"] == "q" + str(4 + attempts[arm])
            and r["maximum"] == spec["maximum"]
            and output[arm] + r["maximum"] <= 32768
            and r["deadline"] == DURATION,
            "local reservation",
        )
        attempts[arm] += 1
        require(attempts[arm] <= (1 if arm.endswith("-R") else 5), "attempt bound")
        reserved = (
            j,
            total["logical"] + r["measured"],
            total["output_charged"] + r["maximum"],
            total["occupancy_ms"] + r["deadline"],
        )
        require(
            all(0 <= a <= b for a, b in zip(reserved, LIMITS, strict=True)),
            "campaign ceiling",
        )
        previous = r["ended"]
        charge = cost(r)
        total.update(charge)
        output[arm] += charge["output_charged"]
    require(
        seal["charged"]
        == [
            len(ledger),
            total["logical"],
            total["output_charged"],
            total["occupancy_ms"],
        ]
        and seal["observed"]
        == [len(ledger) - total["unknown"], total["reported_input"], total["output"]],
        "ledger disagreement",
    )
    return dict(
        seal=seal, total=dict(total), origin_ms=start, closure_ms=end, peak_active=1
    )


def programs(db, hist, state, old):
    """Corroborate the recorded computation, receipt, and literal output separately."""
    actual = truth(660047)
    raw = {
        v["content"]["word"]: v["content"]["bits"]
        for v in old["artifacts"].values()
        if v["name"] == "trajectory"
    }
    jobs = outputs.records(db.stem, hist, state)
    for job in jobs:
        key = job["artifact"]
        body = state["artifacts"][key]["content"]
        e = next(
            e
            for e in hist
            if e["kind"] == "experiment.computed" and e["data"]["artifact"] == key
        )
        repeat = cli(db, "reproduce", key)
        job.update(
            sequence=e["seq"],
            execution_ms=body["elapsed_ms"],
            payload_without_clock=digest(
                compact({k: v for k, v in body.items() if k != "elapsed_ms"})
            ),
            source_hash=body["input_sha256"],
            environment_matched=repeat["environment_matched"],
            outputs_matched=repeat["outputs_matched"],
            **compare_program(
                body["stdout"].get("text", ""),
                body["job"]["script"],
                body["stderr"].get("text", ""),
                actual,
                raw,
            ),
        )
    return jobs


def trajectory(base, parent, key, ledger, raw_tokens, stops, service, labels):
    import paths

    db = base / "research" / (key + ".sqlite")
    hist = events(db)
    require(
        hash_chain(db) == hist[-1]["hash"]
        and hist[:141] == events(base / "source.sqlite")[:141],
        "history changed",
    )
    state = cli(db, "inspect", "state")
    old = cli(base / "exact.sqlite", "inspect", "state")
    require(state["lineage"] == old["lineage"], "wrong branch")
    audit_arm(base, parent, key)
    by = group(hist)
    analysis = evaluate(db, {**rows(parent, parent=True), **ledger})
    statement = cli(db, "evaluate")["assessment"]
    require(
        analysis["summary"]["unique_submission_support"] == statement["supported"],
        "filing drift",
    )
    jobs = programs(db, hist, state, old)
    _, cert = paths.per_run(db)
    possible = paths.examine(
        [
            v["content"]
            for v in state["artifacts"].values()
            if v["name"] == "trajectory"
        ],
        truth(660047),
    )
    for a in state["artifacts"].values():
        if a["name"] == "trajectory":
            t = a["content"]
            require(trace(truth(660047), t["word"]) == t["bits"], "wrong measurement")
    prior = set(old["artifacts"])
    filings = []
    for e in hist[141:]:
        if e["kind"] != "discovery.proposed":
            continue
        claim = e["data"]
        refs = claim["content"]["evidence"]
        checks = [ob for ob in cert if ob["claim"] == claim["id"]]
        assessed = next(
            t
            for t in hist
            if t["kind"] == "discovery.assessed" and t["data"]["claim"] == claim["id"]
        )
        filings.append(
            dict(
                arm=key,
                entry=by[e["cause"]]["provider.dispatch"][0]["entry"],
                proposed=e["seq"],
                assessed=assessed["seq"],
                operation=claim["content"]["operation"],
                references=len(refs),
                historical_refs=len(set(refs) & prior),
                full_path_positive=sum(
                    c["full_path"] and not c["negative"] for c in checks
                ),
                **assessed["data"],
            )
        )
    charges = Counter()
    endpoints = []
    blocks = []
    moments = defaultdict(dict)
    branch = hist[141]["hash"]
    for e in hist[141:]:
        moments[e["cause"]][e["kind"]] = e["seq"]
    measured_words = {
        a["content"]["word"]
        for a in old["artifacts"].values()
        if a["name"] == "trajectory"
    }
    for point in analysis["curve"]:
        if not point["new"] or not point["dispatched"]:
            continue
        i = point["entry"]
        row = ledger[i]
        q = row["ticket"]
        api = json.loads(row["metrics"])
        charges.update(cost(row))
        svc = service[i]
        require(
            svc["task"] == json_file(base / "controls" / f"slot-{i}.json")["task"],
            "slot/task identity",
        )
        samples = raw_tokens[svc["task"]]
        end = stops[svc["task"]]
        calls, broken = wire_calls(row["reply"])
        native = classify(
            samples,
            end,
            labels,
            row,
            api["finish"],
            len(calls),
            broken,
            api["visible_bytes"],
        )
        blocks.append(dict(arm=key, entry=i, task=svc["task"], **native))
        request = json.loads(row["body"])
        receipts = json.loads(content(request["messages"][-1]))["receipts"]
        success = point["success"]
        bucket = by[q]
        actions = point["effects"]
        require(
            row["source"] == key
            and point["actor"] == "r0"
            and (not success or len(calls) <= 16)
            and (success or not bucket["tool.executed"]),
            "invalid action settlement",
        )
        attempt = point["attempt"] - 3
        missed = actions.get("discarded", 0)
        words = {item["trajectory"]["word"] for item in bucket["experiment.trajectory"]}
        distinct = len(words - measured_words)
        measured_words.update(words)
        endpoints.append(
            dict(
                arm=key,
                entry=i,
                ticket=q,
                seed=request["seed"],
                attempt=attempt,
                accepted=success,
                turn=point["turn"] - 3,
                retry=bucket["budget.reserved"][0]["retry"],
                dispatch=moments[q]["provider.dispatch"],
                settled=moments[q]["institution.settled"],
                input=row["prompt"],
                fresh=svc["fresh"],
                cached=svc["cached"],
                receipts=len(receipts),
                retained=point["retained"],
                cap=row["maximum"],
                request_sha256=row["digest"],
                reserved=row["measured"] + row["maximum"],
                refund=bucket["budget.consumed"][0]["refund"],
                cached_requested=request["cache_prompt"],
                output=row["completion"],
                cumulative_new=charges["output"],
                with_prefix=charges["output"] + 4987,
                occupied_ms=svc["elapsed_ms"],
                cumulative_ms=charges["occupancy_ms"],
                finish=svc["finish"],
                reasoning_bytes=svc["reasoning_bytes"],
                visible_bytes=svc["visible_bytes"],
                native=native["status"],
                end_thinking=native["last_reasoning_end"],
                thinking_interior=native["thinking_interior"],
                parsed_calls=len(calls),
                malformed=broken,
                staged=len(bucket["tool.staged"]),
                committed=len(bucket["tool.executed"]),
                denied=len(bucket["tool.denied"]),
                discarded=missed,
                failed_event=moments[q].get("attempt.failed"),
                pi_missing_finish=any(
                    "Stream ended without finish_reason" in f["error"]
                    for f in bucket["attempt.failed"]
                ),
                worker_ms=bucket["worker.finished"][0]["elapsed_ms"],
                measurements=len(bucket["experiment.trajectory"]),
                distinct_new_measurements=distinct,
                computations=len(bucket["experiment.computed"]),
                completed_jobs=sum(j["success"] for j in jobs if j["entry"] == i),
                filings=len(bucket["discovery.proposed"]),
                supported=point["supported"],
                identifiable=point["recoverable"],
                exclusions=point["exclusions"],
                failed_spend=0 if success else row["completion"],
                prefill_tps=round(svc["prefill_tps"], 3),
                decode_tps=round(svc["decode_tps"], 3),
            )
        )
    require(
        len(endpoints) == sum(r["source"] == key for r in ledger.values()),
        "missing suffix",
    )
    require(
        charges["output_charged"] <= 32768
        and sum(e["accepted"] for e in endpoints) <= (1 if key.endswith("-R") else 4),
        "trajectory overspend",
    )
    for j, e in enumerate(endpoints):
        require(
            e["attempt"] == j + 1
            and e["retained"] == 3 + e["turn"] - int(e["accepted"]),
            "history count",
        )
        require(
            e["retry"] == int(j > 0 and not endpoints[j - 1]["accepted"]),
            "unexpected retry",
        )
        if e["retry"] and not e["accepted"]:
            require(j + 1 == len(endpoints), "attempt after failed retry")
        if e["supported"] == 16:
            require(
                sum(y["accepted"] for y in endpoints[j + 1 :]) <= 1,
                "prolonged post-discovery work",
            )

    def milestone(n):
        return next(
            (e["cumulative_new"] for e in endpoints if e["supported"] >= n), None
        )

    summary = dict(
        arm=key,
        branch=branch,
        head=hist[-1]["hash"],
        status=state["status"],
        stop=(
            "opening_only"
            if key.endswith("-R")
            else "horizon"
            if endpoints[-1]["turn"] == 4
            else "post_filing"
            if milestone(16) is not None
            and endpoints[-1]["accepted"]
            and endpoints[-1]["cumulative_new"] > milestone(16)
            else "retry_exhausted"
            if not endpoints[-1]["accepted"] and endpoints[-1]["retry"]
            else "attempt_limit"
            if len(endpoints) == 5
            else state["status"]
        ),
        supported=statement["supported"],
        exclusions=statement["exclusions"],
        identifiable=endpoints[-1]["identifiable"],
        all_paths_identifiable=sum(len(options) == 1 for options in possible.values()),
        cited_paths=len(
            {
                (v["operation"], v["source"])
                for v in cert
                if v["full_path"] and not v["negative"]
            }
        ),
        calls=len(endpoints),
        turns=endpoints[-1]["turn"],
        first_output=milestone(1),
        complete_output=milestone(16),
        output=charges["output"],
        output_with_prefix=charges["output"] + 4987,
        failed_output=sum(e["failed_spend"] for e in endpoints),
        logical=charges["logical"],
        fresh=charges["fresh"],
        cached=charges["cached"],
        occupancy_ms=charges["occupancy_ms"],
        wall_ms=hist[-1]["at_ms"]
        - next(e["at_ms"] for e in hist[141:] if e["kind"] == "run.started"),
        lengths=sum(e["finish"] == "length" for e in endpoints),
        accepted_actions=sum(e["committed"] for e in endpoints),
    )
    return summary, endpoints, blocks, jobs, filings


def panel(arms):
    out = []
    for folder, cohort in [
        ("model-screening", "screen"),
        ("inkling-iq4", "IQ4_NL follow-up"),
        ("inkling-recommended", "recommended sampler"),
    ]:
        with (DATA / folder / "worlds.csv").open() as f:
            for r in csv.DictReader(f):
                if r["world"] != "660047":
                    continue
                observable = int(r["science_observed"])
                out.append(
                    dict(
                        cohort=cohort,
                        model=r["model"],
                        new_successes=r["turns"],
                        endpoint=r["status"],
                        supported=int(r["supported"]) if observable else None,
                        identifiable=int(r["identifiable"]) if observable else None,
                        all_paths_identifiable=int(r["full_path"])
                        if observable
                        else None,
                        cited_paths=int(r["cited_paths"]) if observable else None,
                        first_supported_output=r["first_output"],
                        complete_supported_output=r["complete_output"],
                        reported_output=r["reported_output"],
                        charged_output=r["charged_output"],
                        historical_output=0,
                    )
                )
    for arm in arms:

        def total(x):
            return x + 4987 if x is not None else None

        out.append(
            dict(
                cohort="dependent repeat"
                if arm["arm"].endswith("-R")
                else "dependent primary",
                model=arm["arm"],
                new_successes=arm["turns"],
                endpoint=arm["status"],
                supported=arm["supported"],
                identifiable=arm["identifiable"],
                all_paths_identifiable=arm["all_paths_identifiable"],
                cited_paths=arm["cited_paths"],
                first_supported_output=total(arm["first_output"]),
                complete_supported_output=total(arm["complete_output"]),
                reported_output=arm["output_with_prefix"],
                charged_output=arm["output"],
                historical_output=4987,
            )
        )
    return out


def spans(base, ledger, final):
    expected = {}
    grants = set()
    for db in sorted((base / "research").glob("*.sqlite")):
        if not any(r["source"] == db.stem for r in ledger.values()):
            continue
        for s in projection.project(events(db), PLAN):
            identity = s["traceId"], s["spanId"]
            require(identity not in expected, "duplicate telemetry key")
            expected[identity] = digest(compact(s))
            a = {v["key"]: v["value"]["stringValue"] for v in s["attributes"]}
            prefix = "langfuse.observation.metadata."
            require(
                a["langfuse.environment"] == PLAN["environment"]
                and a[prefix + "stage"] == db.stem
                and a[prefix + "parent_head"] == PARENT["head"]
                and int(a.get(prefix + "seq", 142)) > 141
                and "langfuse.observation.input" not in a
                and "langfuse.observation.output" not in a,
                "unsuitable observation",
            )
            if a["langfuse.observation.type"] == "generation":
                i = int(a[prefix + "entry"])
                r = ledger[i]
                info = json.loads(r["metrics"])
                require(
                    i not in grants
                    and r["source"] == db.stem
                    and a[prefix + "quant"] == "IQ4_NL"
                    and a[prefix + "weights_revision"] == PROFILE["weights_revision"]
                    and int(a[prefix + "allowance"]) == r["maximum"]
                    and a[prefix + "finish"] == info["finish"]
                    and a[prefix + "ticket"] == r["ticket"],
                    "wrong generation",
                )
                usage = json.loads(a["langfuse.observation.usage_details"])
                require(
                    (usage["input"], usage["output"]) == (r["prompt"], r["completion"]),
                    "unreconciled trace",
                )
                grants.add(i)
    require(grants == set(ledger), "untraced grants")
    if final:
        return readback(
            base,
            expected,
            dict(count=len(ledger), observed=json_file(base / "seal.json")["observed"]),
        )
    return dict(expected=len(expected), generations=len(grants))


def native_reference():
    findings = []
    for condition in ("model-screening", "inkling-iq4", "inkling-recommended"):
        with (DATA / condition / "service.csv").open() as f:
            measurements = [
                r
                for r in csv.DictReader(f)
                if r["stage"].startswith("w")
                and (condition != "model-screening" or r["model"] != "inkling")
            ]
        for cohort in ("w660047", "both"):
            cases = [
                r for r in measurements if cohort == "both" or r["stage"] == cohort
            ]
            qwen = condition == "model-screening"
            require(
                all(r["requested"] == ("1536" if qwen else "") for r in cases),
                "baseline treatment changed",
            )
            findings.append(
                dict(
                    condition=condition,
                    cohort=cohort,
                    requests=len(cases),
                    thinking_allowance=1536 if qwen else None,
                    forced=sum(int(r["forced"]) for r in cases) if qwen else None,
                    natural=sum(int(r["natural"]) for r in cases) if qwen else None,
                    length=sum(r["finish"] == "length" for r in cases),
                    maximum_observed=max(int(r["completion"]) for r in cases),
                )
            )
    return findings


def receipt_drift(ledger):
    """Post-hoc diagnosis only. Never rewrite a model's actual input or state."""
    views = []
    positions = []
    for arm in ("B0", "B1"):
        r = next(
            r for r in ledger.values() if r["source"] == arm and r["ticket"] == "q5"
        )
        wire = json.loads(r["body"])
        user = json.loads(content(wire["messages"][-1]))
        receipt = user["receipts"][0]
        artifact = receipt["result"]["artifact"]
        positions.append(
            next(i + 1 for i, v in enumerate(user["workspace"]) if v["id"] == artifact)
        )
        require(
            wire["messages"][-3]["tool_calls"][0]["id"]
            == receipt["call"]
            == wire["messages"][-2]["tool_call_id"],
            "call identity",
        )
        user["workspace"].sort(key=lambda v: "NEW" if v["id"] == artifact else v["id"])
        wire["messages"][-1]["content"] = user
        wire.pop("max_tokens")
        views.append(
            compact(wire).replace(receipt["call"], "CALL").replace(artifact, "NEW")
        )
    return dict(
        arms=["B0", "B1"],
        ticket="q5",
        new_artifact_position=positions,
        same_after_normalizing_new_ids_order_and_cap=views[0] == views[1],
    )


def matched(base, ledger, service, samples, parent):
    # A generated tool identifier or elapsed time in an artifact hash can
    # change a later render even given an identical first generated sequence.
    items = []
    for left, right in (("B0", "B1"), ("B0-R", "B1-R")):
        arms = [[r for r in ledger.values() if r["source"] == k] for k in (left, right)]
        for x, y in zip(*arms):
            i, j = x["id"], y["id"]
            a = load(base / "renders" / f"{i}.json.gz")
            b = load(base / "renders" / f"{j}.json.gz")
            task1 = samples[service[i]["task"]]
            task2 = samples[service[j]["task"]]
            normalized = x["body"].replace('"max_tokens":4096', '"max_tokens":8192')
            same = normalized == y["body"]
            raw = [json.loads(v["body"]) for v in (x, y)]

            def ids(r):
                return {a["id"] for m in r["messages"] for a in m.get("tool_calls", [])}

            def scrub(wire, request):
                for v in ids(request):
                    wire = wire.replace(v, "CALL")
                return re.sub(r"art-[0-9a-f]{24}", "ARTIFACT", wire)

            items.append(
                dict(
                    arms=[left, right],
                    entries=[i, j],
                    ticket=x["ticket"],
                    equal_wire_except_cap=same,
                    equal_except_cap_and_ids=scrub(normalized, raw[0])
                    == scrub(y["body"], raw[1]),
                    equal_tool_ids=ids(raw[0]) == ids(raw[1]),
                    equal_render=a["prompt"] == b["prompt"],
                    prompt_tokens=[len(a["tokens"]), len(b["tokens"])],
                    input_common_prefix=len(commonprefix([a["tokens"], b["tokens"]])),
                    generated_common_prefix=agreement(task1, task2),
                    lengths=[len(task1), len(task2)],
                    identical_output_ids=[p[1] for p in task1] == [p[1] for p in task2],
                )
            )
    old = rows(parent, parent=True)
    previous = []
    for i in (7, 8):
        raw = json.loads(old[i]["body"])
        v, t = parse(old[i], profiles=OLD["profiles"])
        calls, bad = wire_calls(old[i]["reply"])
        r = load(parent / "renders" / f"{i}.json.gz")
        previous.append(
            dict(
                entry=i,
                round=json.loads(content(raw["messages"][-1]))["round"],
                output=old[i]["completion"],
                logical=old[i]["prompt"],
                token_sha256=digest(compact(r["tokens"])),
                cached=cost(old[i])["cached"],
                finish=json.loads(old[i]["metrics"])["finish"],
                visible_bytes=len(v.encode()),
                reasoning_bytes=len(t.encode()),
                parsed=len(calls),
                broken=bad,
                native_boundary_observed=False,
            )
        )
    # The unstaged call is evidence about the interface only. Check the literal
    # inputs without executing, repairing, accepting or inferring its output.
    repeated = None
    if any(r["source"] == "B1-R" for r in ledger.values()):
        r = next(r for r in ledger.values() if r["source"] == "B1-R")
        calls, broken = wire_calls(r["reply"])
        require(
            not broken and len(calls) == 1 and calls[0]["name"] == "compute",
            "unmatched native call",
        )
        src = calls[0]["args"]["script"]
        state = cli(base / "exact.sqlite", "inspect", "state")
        raw = {
            v["content"]["word"]: v["content"]["bits"]
            for v in state["artifacts"].values()
            if v["name"] == "trajectory"
        }
        literals = compare_program("", src, "", truth(660047), raw)
        repeated = dict(
            entry=r["id"],
            script_bytes=len(src.encode()),
            exact_copies=literals["exact_copies"],
            sensor_copy=literals["sensor_copy"],
            executed=False,
        )
    return dict(
        uncommitted_computation=repeated,
        paired_attempts=items,
        second_request=receipt_drift(ledger),
        historical_failures=previous,
        reference_termination=native_reference(),
    )


def build(base, parent, final):
    require(
        original(base, parent) == json_file(base / "boundary.json"),
        "historical cut changed",
    )
    ledger = rows(base)
    accounting = bills(base, ledger)
    hardware = base / "loads/budget"
    require(
        json_file(hardware / "end.json")["results"] == {"inkling": True},
        "unfinished load",
    )
    svc, h = server(base, ledger, profiles=PLAN["profiles"])
    service = {s["entry"]: s for s in svc}
    with gzip.open(hardware / "inkling.log.gz", "rb") as f:
        samples, stops = tasks(f)
    require(
        set(samples) == set(stops) == {s["task"] for s in svc}, "missing server task"
    )
    preflight = json_file(base / "controls/preflight.json")
    labels = preflight["markers"]
    used = list(dict.fromkeys(r["source"] for r in ledger.values()))
    gate = json_file(base / "controls/gate.json")
    require(
        used == list(ARMS if gate["allow"] else ARMS[:2])
        and (not gate["allow"] or affordable(gate["meter"])),
        "order or matched-pair gate",
    )
    totals = []
    attempts = []
    native = []
    jobs = []
    claims = []
    requested = {}
    for k in used:
        arm, points, blocks, work, filings = trajectory(
            base, parent, k, ledger, samples, stops, service, labels
        )
        totals.append(arm)
        attempts.extend(points)
        native.extend(blocks)
        jobs.extend(work)
        claims.extend(filings)
        i = points[0]["entry"]
        render = load(base / "renders" / f"{i}.json.gz")
        parent_render = load(parent / "renders/7.json.gz")
        require(
            render["prompt"] == parent_render["prompt"]
            and render["tokens"] == parent_render["tokens"]
            and ledger[i]["body"] == (base / "planned" / k).read_text(),
            "opening drift",
        )
        requested[k] = ledger[i]
    pairs = []
    for a, b in [("B0", "B1"), ("B0-R", "B1-R")]:
        if a not in used:
            continue
        x, y = requested[a], requested[b]
        require(
            x["body"].replace('"max_tokens":4096', '"max_tokens":8192') == y["body"]
            and dict(json.loads(x["body"]), max_tokens=8192) == json.loads(y["body"]),
            "unequal opening",
        )
        left = samples[service[x["id"]]["task"]]
        right = samples[service[y["id"]]["task"]]
        pairs.append(
            dict(
                arms=[a, b],
                only_wire_change="max_tokens",
                equal_render=True,
                equal_tokens=True,
                cache_n=[service[r["id"]]["cached"] for r in (x, y)],
                generated_common_prefix=agreement(left, right),
                identical_output_ids=[t for _, t in left] == [t for _, t in right],
            )
        )
    lock = json_file(base / "planned/lock.json")
    request_audit = []
    for i, r in ledger.items():
        wire = json.loads(r["body"])
        slot = json_file(base / "controls" / f"slot-{i}.json")
        require(
            not any(
                k in wire
                for k in ("stop", "reasoning_budget_tokens", "reasoning_effort")
            )
            and wire["chat_template_kwargs"] == {"reasoning_effort": "high"},
            "foreign generation control",
        )
        rendered = load(base / "renders" / f"{i}.json.gz")
        require("Thinking effort level: 0.9" in rendered["prompt"], "effort drift")
        request_audit.append(
            dict(
                entry=i,
                slot=slot["task"],
                active=slot["params"],
                wire={
                    k: wire[k]
                    for k in (
                        "max_tokens",
                        "temperature",
                        "seed",
                        "top_k",
                        "top_p",
                        "min_p",
                        "presence_penalty",
                        "repeat_penalty",
                        "cache_prompt",
                        "chat_template_kwargs",
                    )
                },
                render_sha256=digest(rendered["prompt"]),
                tokens_sha256=digest(compact(rendered["tokens"])),
            )
        )
    accounting.update(
        runtime=lock,
        identity=json_file(base / "controls/identity.json"),
        deployment=h,
        trace=spans(base, ledger, final),
        optional_gate=gate,
        speculative_drafts=json_file(hardware / "inkling.final")["counters"][
            "spec_decode_num_drafts_total"
        ],
    )
    result = {
        "boundary.json": dict(
            json_file(base / "boundary.json"), prior_lookup=historical_lookup(base)
        ),
        "openings.json": dict(
            preflight=preflight, pairs=pairs, checked_requests=request_audit
        ),
        "contrasts.json": matched(base, ledger, service, samples, parent),
        "native.json": native,
        "accounting.json": accounting,
        "arms.csv": table(totals),
        "attempts.csv": table(attempts),
        "comparison.csv": table(panel(totals)),
        "computations.csv": table(jobs),
        "filings.csv": table(claims),
        "service.csv": table(svc),
    }
    if final:
        result["sdk-replay.json"] = replay_evidence(base, ledger, lock)
    return result


def replay_evidence(base, ledger, lock):
    row = ledger[33]
    require(
        row["source"] == "B1-R" and row["ended"] - row["started"] == 315122,
        "replay anchor",
    )
    cases = {}
    for label, timeout, delay, accepted in (
        ("instant", None, 0, True),
        ("archived-315", None, 315122, False),
        ("repair-short", 100, 500, False),
        ("repair-long", 3000, 500, True),
        ("repair-315", 600000, 315122, True),
    ):
        case = json_file(base.parent / (label + ".json"))
        case.setdefault("provider_timeout_ms", None)
        require(
            case["provider_timeout_ms"] == timeout
            and case["requested_ms"] == delay
            and case["wait_ms"] >= delay
            and case["request_sha256"] == row["digest"]
            and case["reply_sha256"] == digest(row["reply"])
            and case["exact_call"] == accepted
            and case["proposed"] == int(accepted)
            and case["missing_finish"] != accepted
            and case["exit"] == int(not accepted)
            and (case["worker_sha256"] == lock["worker"]) == (timeout is None),
            "SDK replay evidence",
        )
        cases[label] = case
    require(len({r["worker_sha256"] for r in cases.values()}) == 2, "unexpected worker")
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("parent", type=Path)
    opt = parser.add_mutually_exclusive_group(required=True)
    opt.add_argument("--check", type=Path)
    opt.add_argument("--write", type=Path)
    parser.add_argument("--preflight-only", action="store_true")
    arg = parser.parse_args()
    result = build(arg.base.resolve(), arg.parent.resolve(), not arg.preflight_only)
    dest = arg.write or arg.check
    if arg.write:
        dest.mkdir(exist_ok=False)
    for name, values in result.items():
        raw = (
            values
            if name.endswith(".csv")
            else json.dumps(values, indent=2, sort_keys=True) + "\n"
        )
        path = dest / name
        if arg.write:
            path.write_text(raw)
        else:
            require(path.read_text() == raw, "changed " + name)
    print(
        "Verified",
        len(result),
        "files and",
        result["accounting.json"]["trace"]["generations"],
        "new generations.",
    )
