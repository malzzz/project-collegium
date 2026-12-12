"""Offline independent checks over private qualification data. Never contacts a service."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from statistics import median
import subprocess
import sys
import q0
import design
from performance import config as calibration
from performance_report import report as performance

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "experiments"))
import hidden_wheel


def require(condition, what):
    if not condition:
        raise ValueError(what)


def canonical(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(raw):
    return hashlib.sha256(raw.encode() if isinstance(raw, str) else raw).hexdigest()


def cli(path, *args):
    return json.loads(
        subprocess.check_output([os.environ["COLLEGIUM_BIN"], "--db", path, *args])
    )


def database(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    require(
        db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "database integrity"
    )
    return closing(db)


def chain(path):
    previous = ""
    events = []
    with database(path) as db:
        for row in db.execute("SELECT * FROM event ORDER BY seq"):
            # Use the original JSON encoding of data, including Rust floats.
            raw = (
                canonical(list(row[:5]))[:-1]
                + ","
                + row["data"]
                + ","
                + canonical(previous)
                + "]"
            )
            require(
                row["previous"] == previous
                and digest(raw) == row["hash"]
                and row["seq"] == len(events) + 1,
                f"independent hash check {path.stem} {row['seq']}",
            )
            previous = row["hash"]
            events.append({**dict(row), "data": json.loads(row["data"])})
    check = cli(path, "verify")
    require(
        check["hash"] == previous and check["verified"] == len(events),
        "broker verifier disagrees",
    )
    return events, check


def provider_rows(base):
    """Parse the original SSE independently. Do not take normalized usage on trust."""
    with database(base / "phase.sqlite") as db:
        manifest = db.execute("SELECT manifest FROM deployment").fetchone()[0]
        require(
            digest(manifest) == design.DIGEST
            and json.loads(manifest) == design.MANIFEST,
            "manifest drift",
        )
        rows = {
            r["id"]: dict(r) for r in db.execute("SELECT * FROM entries ORDER BY id")
        }
    specs = {x["label"]: x for x in q0.initial() + q0.corpus()}
    summary = []
    concurrency = []
    budget = [0] * 4
    for i, r in rows.items():
        require(r["ended"] and r["ended"] >= r["started"], f"missing end {i}")
        body = json.loads(r["body"])
        meta = json.loads(r["metrics"])
        r["info"] = meta
        require(
            digest(r["body"]) == r["digest"] and digest(r["reply"]) == meta["sha256"],
            f"wire hash mismatch {i}",
        )
        require(
            body["model"] == design.MANIFEST["alias"]
            and body["max_tokens"] == r["maximum"],
            "wrong grant",
        )
        budget[0] += 1
        require(
            all(
                n <= c
                for n, c in zip(
                    [
                        budget[0],
                        budget[1] + r["measured"],
                        budget[2] + r["maximum"],
                        budget[3] + r["deadline"],
                    ],
                    [128, 2_000_000, 64_000, 10_800_000],
                )
            ),
            "phase limit",
        )
        concurrency.extend([(r["started"], 1), (r["ended"], -1)])
        duration = r["ended"] - r["started"]
        usage = None
        content = ""
        tools = {}
        if r["status"] == "ok":
            if body["stream"]:
                lines = [
                    l[5:].strip()
                    for l in r["reply"].splitlines()
                    if l.startswith("data:")
                ]
                require(lines.pop() == "[DONE]", "truncated stream")
                frames = list(map(json.loads, lines))
                for f in frames:
                    for c in f["choices"]:
                        delta = c["delta"]
                        content += delta.get("content") or ""
                        for tool in delta.get("tool_calls", []):
                            record = tools.setdefault(tool["index"], ["", "", ""])
                            record[0] = tool.get("id") or record[0]
                            record[1] += tool["function"].get("name", "")
                            record[2] += tool["function"].get("arguments", "")
            else:
                frames = [json.loads(r["reply"])]
                content = frames[0]["choices"][0]["message"]["content"]
            reports = [f["usage"] for f in frames if f.get("usage")]
            require(len(reports) == 1 and reports[0] == meta["usage"], f"bad usage {i}")
            usage = reports[0]
            p, o = usage["prompt_tokens"], usage["completion_tokens"]
            require(
                (p, o, p + o) == (r["prompt"], r["completion"], usage["total_tokens"]),
                "inclusive totals",
            )
            require(
                p == r["measured"]
                and o <= r["maximum"]
                and p + r["maximum"] <= design.MANIFEST["slot_tokens"],
                "provider drift",
            )
            calls = []
            truncated = 0
            for call, name, arguments in tools.values():
                try:
                    args = json.loads(arguments)
                except json.JSONDecodeError:
                    require(
                        meta["finish"] == "length",
                        "malformed tools without length stop",
                    )
                    truncated += 1
                    continue
                require(call and name and isinstance(args, dict), "invalid tool call")
                calls.append(dict(call=call, name=name, args=args))
            require(len({x[0] for x in tools.values()}) == len(tools), "repeated id")
            r["calls"] = calls
            r["truncated"] = truncated
            if r["ticket"] == "parallel-tools":
                require(
                    [(x["args"]["x"], x["args"]["y"]) for x in r["calls"]]
                    == [(3, 5), (7, 8)],
                    "parallel control",
                )
            if r["ticket"] == "structured":
                require(json.loads(content) == {"sorted": [-2, 1, 3, 4]}, "JSON sort")
            if r["ticket"] == "ordinary":
                require(int(content) == 63, "arithmetic control")
            if r["ticket"] == "reasoning":
                require(
                    "30" in content and (30 * 37) % 101 != 1,
                    "unexpected unaided response",
                )
        else:
            require(
                r["ticket"] in ("disconnect", "context-rejection")
                and r["prompt"] is None
                and r["completion"] is None,
                "unexpected failure",
            )
        if r["ticket"] in specs:
            require(r["body"] == specs[r["ticket"]]["body"], "corpus drift")
            summary.append(
                dict(
                    label=r["ticket"],
                    entry=i,
                    estimated=meta["estimated"],
                    tokenized=r["measured"],
                    output_cap=r["maximum"],
                    status=meta["http"],
                    finish=meta["finish"],
                    reported=None if not usage else [r["prompt"], r["completion"]],
                    cached=None
                    if not usage
                    else usage["prompt_tokens_details"]["cached_tokens"],
                    reasoning_bytes=meta["reasoning_bytes"],
                    visible_bytes=meta["visible_bytes"],
                    tool_calls=len(tools),
                    ttft_us=meta["ttft_us"],
                    total_us=meta["elapsed_us"],
                )
            )
        budget[1] += r["measured"]
        budget[2] += r["maximum"] if not usage else r["completion"]
        budget[3] += r["deadline"] if not usage else max(1, duration)
    active = peak = 0
    for _, delta in sorted(concurrency):
        active += delta
        peak = max(active, peak)
    require(active == 0 and peak <= 4, "too many simultaneous requests")
    status = cli(base / "phase.sqlite", "phase-status")
    require(
        budget == status["charged"]
        and not status["pending"]
        and not status["overspent_attempts"],
        "accounting mismatch",
    )
    return rows, summary, status, peak


def bilinear(state, result):
    seed = state["config"]["seed"]
    h = hashlib.sha256(f"bilinear-101-v1:{seed}".encode()).digest()
    truth = [int.from_bytes(h[i : i + 8], "big") % 100 + 1 for i in [0, 8, 16]]
    require(truth == result["ground_truth"], "apparatus generation drift")
    terms = Counter()
    for artifact in state["artifacts"].values():
        if artifact.get("name") == "measurement":
            obs = artifact["content"]
            x, y = obs["x"], obs["y"]
            require(
                obs["value"] == (truth[0] * x + truth[1] * y + truth[2] * x * y) % 101,
                "incorrect measurement",
            )
            terms[(artifact["owner"], x, y)] += 1
    scores = []
    for c in result["claims"]:
        a, b, k = [x - y for x, y in zip(truth, c["coeff"], strict=True)]
        # At each x the error is affine in y. Nonzero slope has one root.
        hits = sum(
            1 if (b + k * x) % 101 else (101 if not a * x % 101 else 0)
            for x in range(101)
        )
        require(
            hits == c["matching_inputs"] and c["exact"] == (hits == 10201),
            "grade mismatch",
        )
        refs = [state["artifacts"][i] for i in c["evidence"]]
        peers = [r for r in refs if r["owner"] != c["owner"]]
        for review in state["claims"][c["id"]]["reviews"]:
            proof = state["artifacts"][review["artifact"]]["content"]
            require(
                proof["matches"] == hits
                and proof["grid"] == 10201
                and review["reviewer"] != c["owner"]
                and (review["status"] == "verified") == c["exact"],
                "review mismatch",
            )
        scores.append(
            dict(
                owner=c["owner"],
                round=c["round"],
                coeff=c["coeff"],
                matching_inputs=hits,
                review=c["review"],
                evidence=len(refs),
                peer_measurements=len(peers),
            )
        )
    return dict(
        scores=scores,
        distinct_exact=len(
            {tuple(c["coeff"]) for c in scores if c["matching_inputs"] == 10201}
        ),
        repeated_exact=sum(c["matching_inputs"] == 10201 for c in scores)
        - int(any(c["matching_inputs"] == 10201 for c in scores)),
        measurements=sum(terms.values()),
        repeat_same_actor=sum(v - 1 for v in terms.values()),
    )


def stats(series):
    return (
        dict(n=len(series), min=min(series), median=median(series), max=max(series))
        if series
        else None
    )


def study(base, path, rows, unique, original, designs):
    name = path.stem
    events, head = chain(path)
    state = cli(path, "inspect", "state")
    cfg = state["config"]
    label = "q3" if name.startswith("q5-") else name
    spec = (
        calibration(int(label[-1])) if label.startswith("latency-") else designs[label]
    )
    require(
        json.loads(path.with_name(label + ".json").read_text()) == spec,
        "design drift " + name,
    )
    require(
        cfg["models"] == spec["models"] and cfg["limits"] == spec["limits"],
        "runtime settings drift",
    )
    if name.startswith("q5-"):
        parent = state["lineage"]
        history = original[: parent["sequence"]]
        require(
            events[: len(history)] == history
            and parent["parent_head"] == history[-1]["hash"]
            and parent["base_digest"] == history[-1]["data"]["digest"],
            "unmatched boundary",
        )
        require(
            not any(e["kind"] == "message.exposed" for e in history),
            "late intervention",
        )
        segment = events[len(history) :]
    else:
        segment = events
    grouped = defaultdict(dict)
    counts = Counter()
    role = Counter()
    fund = Counter()
    tools = Counter()
    records = []
    failures = []
    reserved = refund = 0
    input_count = output_count = cache = 0
    delays = []
    rounds = []
    generation = []
    transfers = []
    times = []
    for event in segment:
        grouped[event["cause"]].setdefault(event["kind"], []).append(event["data"])
    for event in segment:
        k, d, q = event["kind"], event["data"], event["cause"]
        counts[k] += 1
        if k == "run.started":
            times.append([event["at_ms"]])
        if k == "run.boundary":
            times[-1].append(event["at_ms"])
        if k == "budget.transferred":
            transfers.append(d)
        if k == "tool.executed":
            tools[d["tool"]] += 1
        if k in ("message.exposed", "memory.exposed"):
            post = grouped[q]["provider.dispatch"][0]
            sent = json.loads(post["body"])
            require(
                post["sha256"] == d["request_sha256"]
                and sent["messages"][d["position"]]["content"] == d["rendered"],
                "unmatched exposure",
            )
            if k == "message.exposed":
                require(
                    json.loads(d["rendered"])["mail"] == d["id"], "wrong message id"
                )
        if k != "budget.consumed":
            continue
        trail = grouped[q]
        grant = trail["budget.reserved"][0]
        sent = trail["provider.dispatch"][0]
        response = trail["provider.response"][0]
        entry = sent["entry"]
        require(entry not in unique, "duplicate attempt across branch histories")
        unique.add(entry)
        row = rows[entry]
        require(
            row["source"] == "institution"
            and row["ticket"] == q
            and row["body"] == sent["body"]
            and row["digest"] == sent["sha256"]
            and row["measured"] == sent["measured_input"]
            and row["info"] == response["metrics"]
            and row["info"]["sha256"] == response["sha256"],
            "mismatched provider provenance",
        )
        require(
            d["usage"] == response["usage"] == [row["prompt"], row["completion"]]
            and d["spent"] == sum(d["usage"])
            and grant["cap"] == d["spent"] + d["refund"],
            "charge mismatch",
        )
        input_count += row["prompt"]
        output_count += row["completion"]
        cache += row["info"]["usage"]["prompt_tokens_details"]["cached_tokens"]
        reserved += grant["cap"]
        refund += d["refund"]
        member = next(p for p in cfg["population"] if p["id"] == event["actor"])
        role[cfg["profiles"][member["profile"]]["role"]] += d["spent"]
        fund[d["fund"]] += d["spent"]
        if "attempt.failed" in trail:
            require(
                not (
                    {"agent.response", "tool.executed", "tool.staged", "tool.denied"}
                    & trail.keys()
                ),
                "effect on interrupted turn",
            )
            require(
                row["info"]["finish"] == "length" and row["truncated"] > 0,
                "unexpected interruption",
            )
            failures.append(
                dict(
                    entry=entry,
                    actor=event["actor"],
                    complete_calls_discarded=len(row["calls"]),
                    malformed_calls=row["truncated"],
                    spent=d["spent"],
                )
            )
        else:
            normalized = trail["agent.response"][0]["response"]["usage"]
            require(
                normalized["input"] + normalized["cacheRead"] + normalized["cacheWrite"]
                == row["prompt"]
                and normalized["cacheRead"]
                == row["info"]["usage"]["prompt_tokens_details"]["cached_tokens"]
                and normalized["output"] == row["completion"]
                and normalized["totalTokens"] == d["spent"],
                "Pi usage does not reconcile",
            )
            row["pi"] = normalized
            require(
                row["calls"] == trail.get("tool.staged", []),
                "Pi arguments differ from SSE",
            )
            require(
                len(row["calls"])
                == len(trail.get("tool.executed", []))
                + len(trail.get("tool.denied", [])),
                "missing tool outcome",
            )
        times_for_agent = trail["worker.ready"][0]
        if times_for_agent["timings"]["entries"]:
            delays.append(times_for_agent["timings"]["restore_ms"])
        records.append(entry)
        rounds.append(grant["round"])
        generation.append(row["info"]["elapsed_us"])
    require(
        sum(role.values()) == reserved - refund == input_count + output_count,
        "budget decomposition",
    )
    require(all(len(a) == 2 for a in times), "unterminated run")
    require(
        sum(t["wallet"]["spent"] for t in state["agents"].values())
        == head["summary"]["spent"],
        "wallet drift",
    )
    usage = cli(path, "inspect", "usage")
    require(not usage["outstanding"], "pending reservations")
    report = dict(
        head=head["hash"],
        events=head["verified"],
        new_events=len(segment),
        experiment=events[0]["hash"],
        config_sha256=events[0]["data"]["config_hash"],
        protocol=cfg["evaluation"],
        seed=cfg["seed"],
        slots=cfg["limits"]["parallelism"],
        agents=len(cfg["population"]),
        binary=state["provenance"]["binary"],
        worker=state["provenance"]["worker"],
        status=state["status"],
        attempts=len(records),
        entries=sorted(records),
        reported_input=input_count,
        reported_output=output_count,
        cached_input=cache,
        reserved=reserved,
        refunded=refund,
        charged=reserved - refund,
        by_role=dict(role),
        by_fund=dict(fund),
        failures=failures,
        tools=dict(tools),
        transfers=transfers,
        controller_wall_ms=sum(b - a for a, b in times),
        sum_http_us=sum(generation),
        resumed_pi_restore_ms=stats(delays),
        activity={
            k: counts[k]
            for k in (
                "hypothesis.created",
                "direction.changed",
                "objective.assigned",
                "budget.denied",
                "message.published",
                "message.delivered",
                "message.exposed",
                "memory.exposed",
                "context.compacted",
                "tool.denied",
                "finding.verified",
            )
        },
    )
    if cfg["evaluation"] == "bilinear-101-v1":
        report["grade"] = bilinear(state, cli(path, "evaluate"))
    if cfg["evaluation"] == hidden_wheel.VERSION:
        report["grade"] = hidden_wheel.verify(state, cli(path, "evaluate"))
    if name.startswith("q5-") or name == "q3":
        peer = state["messages"]["m00000002"]["refs"][0]
        exposure = [
            dict(ticket=e["cause"], position=e["data"]["position"])
            for e in segment
            if e["kind"] == "message.exposed" and e["data"]["id"] == "m00000002"
        ]
        own = [
            d["data"]["artifact"]
            for d in events
            if d["actor"] == "axes" and d["kind"] == "experiment.measured"
        ]
        claims = list(state["claims"].values())
        body_hash = lambda ticket: grouped[ticket]["provider.dispatch"][0]["sha256"]
        ctrl = name in ("q3", "q5-control", "q5-repeat")
        required = ["q5"] if ctrl else ["q7"] if name == "q5-delayed" else []
        require(
            [e["ticket"] for e in exposure] == required
            and len(own) == (2 if ctrl else 3),
            "intervention drift",
        )
        require(
            len(claims) == 1 and (peer in claims[0]["content"]["evidence"]) == ctrl,
            "artifact substitution drift",
        )
        report["intervention"] = dict(
            exposure=exposure,
            own_probes=len(own),
            cited_peer=ctrl,
            recipient_sha256=body_hash("q5"),
            sender_sha256=body_hash("q6"),
        )
        if name != "q3":
            report["intervention"].update(
                {
                    k: state["lineage"][k]
                    for k in ("parent_head", "sequence", "base_digest", "sample")
                }
            )
    if name == "q2":
        require(
            counts["context.compacted"] == 1
            and len(times) == 2
            and counts["memory.exposed"] > 0,
            "missing persistent context evidence",
        )
        report["history_sizes"] = [
            len(json.loads(rows[i]["body"])["messages"]) for i in sorted(records)
        ]
    if name in ("kernel", "wheel"):
        reproduction = []
        for k, v in state["artifacts"].items():
            if v.get("name") != "computation":
                continue
            replay = cli(path, "reproduce", k)
            require(
                replay["environment_matched"] and replay["outputs_matched"],
                "failed to reproduce job",
            )
            if name == "kernel":
                a, b, inv, mod = map(int, replay["result"]["stdout"]["text"].split())
                require(
                    (a, b) == (37, 101) and (a * inv) % b == mod == 1, "bad inverse"
                )
            reproduction.append(
                dict(
                    artifact=k,
                    sha256=v["hash"],
                    input_sha256=v["content"]["input_sha256"],
                    termination=replay["result"]["termination"],
                    matched=True,
                )
            )
        report["reproduction"] = reproduction
    return report


def admission(rows):
    # Replay chronological reservations. At each start conservatively debit all
    # pending work (including concurrent partners) before applying any release.
    history = []
    for r in rows.values():
        history.append((r["started"], 1, r["id"]))
        history.append((r["ended"], 0, r["id"]))
    live = {}
    booked = [0] * 4
    peak = [0] * 4
    for t, start, i in sorted(history):
        r = rows[i]
        if start:
            live[i] = r
            increments = [1, r["measured"], r["maximum"], r["deadline"]]
            booked = [a + b for a, b in zip(booked, increments)]
            peak = [max(a, b) for a, b in zip(peak, booked)]
            require(
                len(live) <= 4
                and all(
                    a <= b for a, b in zip(booked, [128, 2_000_000, 64_000, 10_800_000])
                ),
                "insufficient aggregate capacity for concurrent jobs",
            )
        else:
            del live[i]
            if r["completion"] is not None:
                booked[2] -= r["maximum"] - r["completion"]
                booked[3] -= r["deadline"] - max(1, t - r["started"])
    return peak, booked


def summarize(base):
    rows, initial, status, peak = provider_rows(base)
    high_water, charged = admission(rows)
    require(charged == status["charged"], "concurrency reconciliation")
    templates = design.designs()
    original = chain(base / "research/q3.sqlite")[0]
    unique = set()
    runs = {}
    for folder in ("q0", "research", "performance"):
        for path in sorted((base / folder).glob("*.sqlite")):
            runs[path.stem] = study(base, path, rows, unique, original, templates)
    direct = {i for i, r in rows.items() if r["source"] == "direct"}
    require(
        unique | direct == set(rows) and not unique & direct, "unattributed entries"
    )
    forks = [
        runs["q5-" + k]["intervention"]
        for k in ("control", "withheld", "repeat", "delayed")
    ]
    for k in ("sender_sha256", "parent_head", "sequence", "base_digest"):
        require(len({f[k] for f in forks}) == 1, f"unmatched {k}")
    hashes = [f["recipient_sha256"] for f in forks]
    require(
        hashes[0] == hashes[2] != hashes[1] == hashes[3],
        "unexpected first post-intervention request",
    )
    lf = json.loads((base / "verification/strict.json").read_text().splitlines()[-1])
    with database(base / "delivery.sqlite") as db:
        receipts = db.execute(
            "SELECT trace,span,status,attempts FROM ack ORDER BY trace,span"
        ).fetchall()
    require(
        all(r["status"] == "verified" and r["attempts"] == 1 for r in receipts),
        "unconfirmed acknowledgements",
    )
    require(
        len(receipts) == lf["seen"] == lf["expected"]
        and digest(canonical([list(r[:2]) for r in receipts]))
        == lf["observation_digest"],
        "authenticated readback id set differs",
    )
    measured = [r for r in rows.values() if r["prompt"] is not None]
    usage = [sum(r[k] for r in measured) for k in ["prompt", "completion"]]
    require(
        usage == status["observed"][1:] == lf["local_usage"] == lf["observed_usage"]
        and lf["generations"] == len(rows),
        "Langfuse usage drift",
    )
    require(
        not any(lf[k] for k in ("duplicates", "mismatch", "missing", "unexpected")),
        "unreconciled telemetry",
    )
    counters = {
        k.split(":")[-1]: int(n)
        for k, n in (
            line.split()
            for line in (base / "verification/final.metrics").read_text().splitlines()
            if line
        )
        if k
        in (
            "llamacpp:prompt_tokens_total",
            "llamacpp:prompt_tokens_cached_total",
            "llamacpp:tokens_predicted_total",
        )
    }
    total = counters["prompt_tokens_total"] + counters["prompt_tokens_cached_total"]
    extras = [total - usage[0], counters["tokens_predicted_total"] - usage[1]]
    direct_ms = sum(
        json.loads((base / "q0" / (k + "-result.json")).read_text())["batch_us"] / 1000
        for k in ("initial", "corpus")
    )
    latency = performance(base)
    direct_ms += sum(t["direct"]["elapsed_s"] * 1000 for t in latency["pairs"])
    times = [r["controller_wall_ms"] for r in runs.values()]
    err = [(len(r["body"].encode()) + 3) // 4 - r["prompt"] for r in measured]
    estimates = dict(
        byte_estimate_minus_tokens=stats(err),
        under=sum(x < 0 for x in err),
        over=sum(x > 0 for x in err),
    )
    accounting = dict(
        ledger=status,
        peak_reserved=high_water,
        max_concurrent=peak,
        observed_cached=sum(
            r["info"]["usage"]["prompt_tokens_details"]["cached_tokens"]
            for r in measured
        ),
        summed_attempt_ms=sum(r["ended"] - r["started"] for r in rows.values()),
        summed_controller_ms=sum(times),
        direct_batches_ms=direct_ms,
        service_counters=counters,
        unattributed_difference=extras,
        preflight_discrepancies=sum(r["measured"] != r["prompt"] for r in measured),
        pi_normalized=dict(
            responses=sum("pi" in r for r in measured),
            **{
                k: sum(r["pi"][k] for r in measured if "pi" in r)
                for k in ("input", "cacheRead", "cacheWrite", "output", "totalTokens")
            },
        ),
        prompt_estimates=estimates,
        phase_output_reserved=sum(r["maximum"] for r in rows.values()),
        phase_output_released=sum(r["maximum"] - r["completion"] for r in measured),
        reasoning_bytes_present=sum(r["info"]["reasoning_bytes"] > 0 for r in measured),
        observed_reasoning_token_counts=sum(
            "reasoning_tokens"
            in (r["info"]["usage"].get("completion_tokens_details") or {})
            for r in measured
        ),
        sse_bytes=stats(
            [r["info"]["bytes"] for r in measured if r["source"] == "institution"]
        ),
        generation_duration_ms=stats(
            [r["info"]["timings"]["predicted_ms"] for r in measured]
        ),
        direct_attempts=len(direct),
        pi_attempts=len(unique),
        direct_usage=[
            sum(r[k] for r in measured if r["source"] == "direct")
            for k in ("prompt", "completion")
        ],
        institution_usage=[
            sum(r[k] for r in measured if r["source"] == "institution")
            for k in ("prompt", "completion")
        ],
        distinct_phase_digests=digest(
            canonical(
                [[r["id"], r["digest"], r["info"]["sha256"]] for r in rows.values()]
            )
        ),
    )
    return {
        "accounting": accounting,
        "provider": initial,
        "experiments": runs,
        "performance": latency,
        "langfuse": lf,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", type=Path)
    mode.add_argument("--check", type=Path)
    args = parser.parse_args()
    result = summarize(args.base.resolve())
    for k, v in result.items():
        path = (args.write or args.check) / (k + ".json")
        if args.write:
            args.write.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(v, indent=2, sort_keys=True) + "\n")
        else:
            require(json.loads(path.read_text()) == v, k + " evidence drift")
    print(json.dumps(result["accounting"], indent=2))
