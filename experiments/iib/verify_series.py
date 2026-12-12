"""Offline audit for the completed II-B series. Reads only its original private data."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

from analysis import reconstruct
from pilots import Q9, VARIANTS, organizational
from q6_report import events, read_provider, compare, wire_calls
from series import PIN, ROOT, cli, require, MANIFEST

sys.path.append(str(ROOT / "scripts/otel"))
import projection


def sha(data):
    return hashlib.sha256(data.encode()).hexdigest()


def connect(file):
    db = sqlite3.connect(file.resolve().as_uri() + "?mode=ro", uri=True)
    require(
        db.execute("pragma integrity_check").fetchone()[0] == "ok", "SQLite integrity"
    )
    return closing(db)


def hash_chain(path):
    previous = ""
    with connect(path) as db:
        for n, row in enumerate(db.execute("SELECT * FROM event ORDER BY seq"), 1):
            # The data column already carries the exact serialized number encoding.
            encoded = (
                projection.compact(list(row[:5]))[:-1]
                + ","
                + row[5]
                + ","
                + projection.compact(previous)
                + "]"
            )
            require(
                row[0] == n and previous == row[6] and sha(encoded) == row[7],
                f"hash mismatch {path.name} event {n}",
            )
            previous = row[7]
    return previous


def verify_wire(row, dispatch, trail):
    q = dispatch["cause"]
    v = dispatch["data"]
    require(
        row["ticket"] == q
        and row["source"] == trail["inference.view"][0]["stage"]
        and row["digest"] == v["sha256"]
        and sha(row["body"]) == row["digest"]
        and row["body"] == v["body"],
        "wire identity drift",
    )
    body = json.loads(v["body"])
    require(
        body["model"] == MANIFEST["alias"]
        and body["stream"]
        and body["stream_options"]["include_usage"]
        and body["max_tokens"] == row["maximum"] == v["output_cap"]
        and body["seed"] == 1719
        and body["temperature"] == 1
        and body["top_p"] == 0.95
        and body["top_k"] == 20
        and body["reasoning_budget_tokens"] == 316
        and body["chat_template_kwargs"]
        == {
            "enable_thinking": True,
            "preserve_thinking": True,
            "reasoning_effort": "low",
        },
        "serving treatment mismatch",
    )
    reply = row["reply"]
    lines = [
        line[5:].strip() for line in reply.splitlines() if line.startswith("data:")
    ]
    require(lines.pop() == "[DONE]", "truncated HTTP stream")
    frames = [json.loads(line) for line in lines]
    reports = [f["usage"] for f in frames if f.get("usage")]
    require(len(reports) == 1 and row["status"] == "ok", "missing usage")
    u = reports[0]
    i, o = row["prompt"], row["completion"]
    require(
        i
        == row["measured"]
        == v["measured_input"]
        == u["prompt_tokens"]
        <= v["input_cap"]
        and o == u["completion_tokens"] <= row["maximum"]
        and i + o == u["total_tokens"]
        and i + row["maximum"] <= 12288,
        "measurement mismatch",
    )
    info = json.loads(row["metrics"])
    response = trail["provider.response"][0]
    require(
        response["metrics"] == info
        and info["sha256"] == sha(reply) == response["sha256"]
        and info["usage"] == u
        and response["usage"] == [i, o],
        "provider response drift",
    )
    cap = trail["budget.reserved"][0]["cap"]
    debit = trail["budget.consumed"][0]
    require(
        cap == v["input_cap"] + v["output_cap"]
        and debit["usage"] == [i, o]
        and debit["spent"] == i + o
        and debit["refund"] == cap - (i + o)
        and debit["overshoot"] == 0,
        "fund mismatch",
    )
    calls, malformed = wire_calls(reply)
    require(len({a["call"] for a in calls}) == len(calls), "duplicate call")
    if trail["attempt.failed"]:
        require(
            not trail["tool.staged"]
            and not trail["tool.executed"]
            and not trail["agent.response"]
            and info["finish"] == "length",
            "unexpected partial settlement",
        )
    else:
        require(
            not malformed
            and calls == trail["tool.staged"]
            and len(calls) == len(trail["tool.executed"]) + len(trail["tool.denied"]),
            "tool mismatch",
        )
        normal = trail["agent.response"][0]["response"]["usage"]
        require(
            normal["input"] + normal["cacheRead"] + normal["cacheWrite"] == i
            and normal["output"] == o,
            "normalized usage mismatch",
        )
    for exposure in trail["message.exposed"] + trail["memory.exposed"]:
        require(
            body["messages"][exposure["position"]]["content"] == exposure["rendered"]
            and exposure["request_sha256"] == v["sha256"],
            "unaudited exposure",
        )
    return dict(
        prompt=i,
        output=o,
        cached=u["prompt_tokens_details"]["cached_tokens"],
        reserved=cap,
        refund=debit["refund"],
        reported=i + o,
        committed=len(trail["tool.executed"]),
        denied=len(trail["tool.denied"]),
        malformed=malformed,
        exposures=len(trail["message.exposed"]),
        length=int(info["finish"] == "length"),
        discarded=(len(calls) + malformed) if trail["attempt.failed"] else 0,
        reasoning_bytes=info["reasoning_bytes"],
        visible_bytes=info["visible_bytes"],
        reasoning_reported=int(
            "reasoning_tokens" in (u.get("completion_tokens_details") or {})
        ),
    )


def limits(rows, status):
    active = set()
    peak = 0
    charges = [0, 0, 0, 0]
    maxima = charges.copy()
    counts = Counter()
    timeline = []
    for i, row in rows.items():
        require(
            row["ended"] is not None and row["started"] < row["ended"],
            "missing completion",
        )
        timeline.extend([(row["started"], 1, i), (row["ended"], 0, i)])
    for at, start, i in sorted(timeline):
        r = rows[i]
        if start:
            active.add(i)
            counts[r["source"]] += 1
            require(
                counts[r["source"]] <= status["stages"][r["source"]]["cap"],
                "stage overflow",
            )
            charges = [
                x + y
                for x, y in zip(
                    charges, [1, r["measured"], r["maximum"], r["deadline"]]
                )
            ]
            maxima = [max(a, b) for a, b in zip(maxima, charges)]
            require(
                all(a <= b for a, b in zip(charges, status["limits"])),
                "cumulative overflow with live partners",
            )
        else:
            active.remove(i)
            charges[2] -= r["maximum"] - r["completion"]
            charges[3] -= r["deadline"] - (at - r["started"])
        peak = max(peak, len(active))
    require(
        not active
        and peak <= 4
        and charges == status["charged"]
        and all(counts[k] == s["used"] for k, s in status["stages"].items()),
        "series discrepancy",
    )
    return dict(
        peak_http=peak,
        peak_booked=maxima,
        debited=charges,
        elapsed_envelope_ms=max(timeline)[0] - min(timeline)[0],
    )


def counter_delta(base):
    def counters(label):
        items = (base / "verification" / (label + ".metrics")).read_text().splitlines()
        return {s.split()[0]: float(s.split()[1]) for s in items}

    first, last = counters("start"), counters("end")
    return {
        k: int(last["llamacpp:" + k] - first["llamacpp:" + k])
        for k in (
            "prompt_tokens_total",
            "prompt_tokens_cached_total",
            "tokens_predicted_total",
        )
    }


def intervention(base):
    original = events(base / "research/q8.sqlite")
    cut = json.loads((base / "research/q8.drain").read_text())
    prefix = original[: cut["sequence"]]
    require(
        cut["hash"] == prefix[-1]["hash"]
        and not any(e["kind"] == "message.exposed" for e in prefix),
        "late cut",
    )
    out = []
    parent_dispatch = {e["hash"] for e in prefix if e["kind"] == "provider.dispatch"}
    for label in ("parent", *VARIANTS):
        name = "q8" if label == "parent" else "q10-" + label
        path = base / "research" / (name + ".sqlite")
        hist = events(path)
        require(hist[: len(prefix)] == prefix, "different initial conditions")
        suffix = hist[len(prefix) :]
        state = cli(path, "inspect", "state")
        msg = state["messages"]["m00000001"]
        if label != "parent":
            require(
                state["lineage"]["parent_head"] == cut["hash"]
                and state["lineage"]["base_digest"] == cut["state"],
                "lineage mismatch",
            )
        require(
            len(state["messages"]) == 1
            and not state["memories"]
            and len([x for x in state["agents"]]) == 2,
            "unaccounted alternate channels",
        )
        actor = [e for e in suffix if e["actor"] == "reader"]
        fields = {
            e["actor"]: e["data"]["sha256"]
            for e in suffix
            if e["kind"] == "provider.dispatch" and e["cause"] in ("q3", "q4")
        }
        exposure = [e["cause"] for e in actor if e["kind"] == "message.exposed"]
        seen = any(
            e["kind"] == "artifact.retrieved" and e["data"]["id"] in msg["refs"]
            for e in actor
        )
        recipient_keys = [
            entry["data"]["body"]
            for entry in actor
            if entry["kind"] == "provider.dispatch"
        ]
        if label == "withheld":
            require(
                not exposure
                and not seen
                and all(
                    mid not in raw for mid in msg["refs"] for raw in recipient_keys
                ),
                "peer reference leaked",
            )
        results = statements_for(path)
        records = state["artifacts"].values()
        out.append(
            dict(
                arm=label,
                exposure_tickets=exposure,
                peer_retrieved=seen,
                peer_cited=any(
                    set(msg["refs"]) & set(c["content"]["evidence"])
                    for c in state["claims"].values()
                ),
                own_words=[
                    r["content"]["word"]
                    for r in records
                    if r["owner"] == "reader" and r["name"] == "trajectory"
                ],
                computations=sum(r["name"] == "computation" for r in records),
                statements=results,
                first_field=fields["field"],
                first_reader=fields["reader"],
                additional=sum(e["kind"] == "provider.dispatch" for e in suffix),
            )
        )
    require(len(set(r["first_field"] for r in out[1:])) == 1, "sender drift")
    first = [r["first_reader"] for r in out[1:]]
    require(
        first[0] == first[2] != first[1] == first[3], "unexpected receipt difference"
    )
    return dict(cut=cut, prefix_calls=len(parent_dispatch), outcomes=out)


def statements_for(db):
    return cli(db, "evaluate")["assessment"]["statements"]


def diagnostic(base):
    source = base / "research/q8-compute.sqlite"
    child = base / "research/d1.sqlite"
    old, new = events(source), events(child)
    require(
        old[:130] == new[:130] and new[130]["kind"] == "branch.created",
        "diagnostic prefix",
    )

    def final(hist):
        return next(
            e["data"]
            for e in hist
            if e["kind"] == "provider.dispatch" and e["seq"] > 130
        )

    require(final(old)["body"] == final(new)["body"], "grant body mismatch")
    denied = next(
        e["data"]["intent"]["args"] for e in old if e["kind"] == "policy.denied"
    )
    require(not cli(source, "inspect", "claims"), "original policy altered")
    artifacts = cli(source, "inspect", "artifacts")
    script = next(k for k, v in artifacts.items() if v["name"] == "computation")
    replay = cli(source, "reproduce", script)
    record = replay["result"]
    inputs = record["job"]["inputs"]
    raw = {k for k in denied["evidence"] if artifacts[k]["name"] == "trajectory"}
    require(
        raw == set(inputs)
        and script in denied["evidence"]
        and all(inputs[k] == artifacts[k]["content"] for k in inputs)
        and {artifacts[k]["owner"] for k in inputs} == {"field", "reader"},
        "wrong supplemental references",
    )
    observed = {v["word"]: v["bits"] for v in inputs.values()}
    index = (observed["TTTTTTT"] * 2).index(observed["ATT"][1:])
    require(
        index == denied["targets"][0]
        and record["stdout"]["text"].strip().endswith(str(index))
        and replay["outputs_matched"]
        and replay["environment_matched"],
        "different inverse",
    )
    return dict(
        reproduced=True,
        computation=script,
        original_evidence_count=len(denied["evidence"]),
        authorizations=sorted(artifacts[k]["owner"] for k in inputs),
        original_denial_retained=True,
        computed_index=index,
        body_sha256=final(new)["sha256"],
        diagnostic_entries=statements_for(child),
        typed_references_used=any(e["kind"] == "derivation.cited" for e in new),
    )


def series(base):
    status = cli(base / "phase.sqlite", "phase-status")
    require(
        status["series"] == "II-B"
        and status["manifest_sha256"] == PIN
        and status == json.loads((base / "verification/final-status.json").read_text()),
        "changed ledger",
    )
    with connect(base / "phase.sqlite") as db:
        require(
            json.loads(db.execute("SELECT manifest FROM deployment").fetchone()[0])
            == MANIFEST,
            "deployment identity",
        )
    rows = read_provider(base)
    times = limits(rows, status)
    report = Counter()
    seen = {}
    observed_spans = {}
    projected = 0
    by_stage = defaultdict(Counter)
    metrics = {}
    runtime = {}
    raw_count = 0
    graphs = {}
    for sub in ("q6", "research"):
        for db in sorted((base / sub).glob("*.sqlite")):
            require(
                hash_chain(db) == cli(db, "verify")["hash"], "independent chain check"
            )
            raw = events(db)
            summary, graph = reconstruct(db)
            if sub == "research":
                metrics[db.stem] = summary
                graphs[db.stem] = graph
            segment = raw[summary["segment_start"] - 1 :]
            env = next(
                e["data"]["provenance"] for e in segment if e["kind"] == "run.started"
            )
            runtime[db.stem] = dict(
                binary=env["binary"],
                worker=env["worker"],
                head=summary["head"],
                config_sha256=next(
                    (
                        e["data"]["config_hash"]
                        for e in reversed(raw)
                        if "config_hash" in e["data"]
                    ),
                    None,
                ),
            )
            trail = defaultdict(lambda: defaultdict(list))
            for e in raw:
                trail[e["cause"]][e["kind"]].append(e["data"])
            for e in raw:
                if e["kind"] != "provider.dispatch":
                    continue
                raw_count += 1
                entry = e["data"]["entry"]
                if entry in seen:
                    require(e["hash"] == seen[entry], "duplicate series identity")
                    continue
                seen[entry] = e["hash"]
                row = rows[entry]
                facts = verify_wire(row, e, trail[e["cause"]])
                report.update(facts)
                by_stage[row["source"]].update(facts)
                by_stage[row["source"]].update(
                    attempts=1, elapsed_ms=row["ended"] - row["started"]
                )
            for s in projection.project(raw, MANIFEST):
                oid = (s["traceId"], s["spanId"])
                value = projection.digest(projection.compact(s), 64)
                require(
                    observed_spans.setdefault(oid, value) == value,
                    "copied observation changed",
                )
                projected += 1
    require(
        sorted(rows) == sorted(seen) == list(range(1, len(rows) + 1)),
        "missing provider attempt",
    )
    with connect(base / "delivery.sqlite") as db:
        receipts = list(
            db.execute(
                "SELECT trace,span,status,fingerprint,attempts FROM ack ORDER BY trace,span"
            )
        )
    require(
        all(r[2] == "verified" and r[4] == 1 for r in receipts),
        "unconfirmed or re-posted trace",
    )
    require(
        observed_spans == {tuple(r[:2]): r[3] for r in receipts},
        "outbox differs from projection",
    )
    readback = json.loads((base / "verification/strict.json").read_text())
    require(
        projection.digest(projection.compact(sorted(observed_spans)), 64)
        == readback["observation_digest"]
        and len(observed_spans)
        == len(receipts)
        == readback["seen"]
        == readback["expected"]
        and not any(
            readback[k] for k in ("duplicates", "missing", "mismatch", "unexpected")
        )
        and readback["generations"] == len(rows)
        and readback["observed_usage"] == status["observed"][1:],
        "unexpected backend observations",
    )
    counters = counter_delta(base)
    require(
        report["prompt"]
        == counters["prompt_tokens_cached_total"] + counters["prompt_tokens_total"]
        and report["cached"] == counters["prompt_tokens_cached_total"]
        and report["output"] == counters["tokens_predicted_total"],
        "server totals differ from raw responses",
    )
    for name in Q9:
        require(
            json.loads((base / "research" / ("q9-" + name + ".json")).read_text())
            == organizational(name),
            "organizational config drift",
        )
    result = dict(
        accounting=dict(
            **times,
            totals=report,
            stages=by_stage,
            server_delta=counters,
            raw_dispatch_records=raw_count,
            unique_attempts=len(seen),
            raw_projected=projected,
            unique_spans=len(observed_spans),
            observations_digest=readback["observation_digest"],
            dispatch_set_sha256=sha(projection.compact(sorted(seen.items()))),
        ),
        trajectories=metrics,
        provenance=runtime,
        intervention=intervention(base),
        diagnostic=diagnostic(base),
        q6=compare(base),
    )
    return result, graphs


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    output = p.add_mutually_exclusive_group(required=True)
    output.add_argument("--check", type=Path)
    output.add_argument("--write", type=Path)
    p.add_argument("--graphs", type=Path)
    args = p.parse_args()
    result, graphs = series(args.base.resolve())
    for name, data in result.items():
        path = (args.write or args.check) / (name + ".json")
        if args.write:
            path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
        else:
            require(json.loads(path.read_text()) == data, "summary drift " + name)
    if args.graphs:
        args.graphs.mkdir(mode=0o700, parents=True, exist_ok=False)
        for name, data in graphs.items():
            (args.graphs / (name + ".json")).write_text(json.dumps(data, indent=2))
    print(json.dumps(result["accounting"], indent=2))
