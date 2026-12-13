"""Independent offline reconstruction and small content-free II-C.0 exports.

All paths are local. Use --check on a closed evidence tree. Physical placement
and recorded outcomes are never inferred from an agent's journal.
"""

import argparse
import csv
import io
import json
import math
import os
import sqlite3
import sys
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from statistics import median

from continuity import literal_vectors
from controls import LEDGER, MANIFEST, ROOT, cli, compact, digest, require, save
from diagnostics import evaluate, events, intervals, truth
from meter import parse, provider_summary, read, validate_limits
from provenance import linkage
from reconstruct import check_history, templates
from service import bands, usage

sys.path.append(str(ROOT / "scripts/otel"))
import outputs
import projection
import social
import submission
import tool_audit
from analysis import reconstruct
from verify_series import hash_chain


def quantiles(values):
    data = sorted(x for x in values if x is not None)
    if not data:
        return dict(n=0)
    return dict(
        n=len(data),
        min=data[0],
        median=median(data),
        p95=data[math.ceil(0.95 * len(data)) - 1],
        max=data[-1],
    )


def counters(path, rows):
    """Compare each generating interval to the deployment counter differences."""
    delta = Counter()
    for w, start in path["before"].items():
        end = path["after"][w]
        for key in (
            "tokens_predicted_total",
            "prompt_tokens_cached_total",
            "prompt_tokens_total",
        ):
            delta[key] += end[key] - start[key]
    lo, hi = path["previous"][0], path["current"][0]
    selection = [rows[i] for i in range(lo + 1, hi + 1)]
    cached = sum(
        json.loads(r["metrics"])["timings"]["cache_n"]
        for r in selection
        if r["prompt"] is not None
    )
    return dict(
        origin=path.get("origin", "operator"),
        start=lo + 1,
        end=hi,
        active_ms=path["active_ms"],
        elapsed_ms=path["wall_ms"],
        verify_ms=path["verify_ms"],
        bytes=path["db_bytes"],
        output_delta=delta["tokens_predicted_total"]
        - sum(r["completion"] or 0 for r in selection),
        cached_delta=delta["prompt_tokens_cached_total"] - cached,
        fresh_delta=delta["prompt_tokens_total"]
        + cached
        - sum(r["prompt"] or 0 for r in selection),
    )


def audit_spans(spans, expected, rows):
    count = 0
    for s in spans:
        key = s["traceId"], s["spanId"]
        fingerprint = digest(compact(s))
        require(
            expected.setdefault(key, fingerprint) == fingerprint,
            "projection mismatch across cut",
        )
        a = {x["key"]: x["value"]["stringValue"] for x in s["attributes"]}
        require(
            a["langfuse.environment"] == "collegium-ii-c0"
            and "langfuse.observation.input" not in a
            and "langfuse.observation.output" not in a,
            "content release",
        )
        if a["langfuse.observation.type"] == "generation":
            r = rows[int(a["langfuse.observation.metadata.entry"])]
            usage = json.loads(a.get("langfuse.observation.usage_details", "{}"))
            require(
                a["langfuse.observation.metadata.backend"] == r["backend"]
                and usage.get("input") == r["prompt"]
                and usage.get("output") == r["completion"],
                "wrong telemetry attribution",
            )
        count += 1
    return count


def readback(base, expected, totals):
    with closing(
        sqlite3.connect((base / "delivery.sqlite").as_uri() + "?mode=ro", uri=True)
    ) as db:
        receipts = list(
            db.execute("select trace,span,status,fingerprint,attempts from ack")
        )
    require(
        len(receipts) == len(expected)
        and all(
            expected.get((t, s)) == h and status == "verified" and tries >= 1
            for t, s, status, h, tries in receipts
        ),
        "incomplete outbox",
    )
    result = json.loads((base / "verification" / "strict.json").read_text())
    require(
        result["observation_digest"] == digest(compact(sorted(expected)))
        and len(expected) == result["expected"] == result["seen"]
        and not any(
            result[k] for k in ("missing", "unexpected", "duplicates", "mismatch")
        )
        and result["generations"] == totals["count"]
        and result["observed_usage"] == result["local_usage"] == totals["observed"][1:],
        "live readback mismatch",
    )
    return dict(result, delivery_attempts=sum(x[-1] for x in receipts))


def table(records):
    if not records:
        return ""
    fields = dict.fromkeys(k for item in records for k in item)
    f = io.StringIO()
    out = csv.DictWriter(f, fieldnames=list(fields), lineterminator="\n")
    out.writeheader()
    for r in records:
        out.writerow({k: int(v) if isinstance(v, bool) else v for k, v in r.items()})
    return f.getvalue()


def curves(summary, history):
    for r in history:
        if not r["dispatched"]:
            continue
        c = r["cumulative"]
        yield dict(
            run=summary["name"],
            entry=r["entry"],
            segment=int(r["new"]),
            actor=r["actor"],
            turn=r["turn"],
            attempt=r["attempt"],
            accepted=r["success"],
            wall_ms=r["ms"],
            logical=c["logical"],
            fresh=c.get("fresh"),
            cached=c.get("cached"),
            output=c["output"],
            reported_input=c["reported_input"],
            charged_output=c["output_charged"],
            unknown_so_far=c["unknown"],
            occupancy_ms=c["occupancy_ms"],
            supported=r["supported"],
            recoverable=r["recoverable"],
            exclusions=r["exclusions"],
            unresolved_false=r["unresolved_false"],
            actor_supported=r["actor_supported"],
            actor_recoverable=r["actor_recoverable"],
            actor_unfiled=r["unfiled"],
            context=r["cost"]["logical"],
            fresh_input=r["cost"].get("fresh"),
            generated=None if r["cost"]["unknown"] else r["cost"]["output"],
            history=r["history"],
            retained=r["retained"],
            worker=r["worker"],
        )


def effect_row(summary, config, metrics):
    t = summary["condition"]
    m = config["models"]["stock"]
    c = summary["segment"]
    f = summary["resource"]
    keys = (
        "action_intents committed denied discarded malformed failed truncated retry recovered "
        "file_attempts filings denied_filings programs programs_ok tagged_correct tagged_false "
        "new_result repeated_supported unsupported_true false false_refuted_by_citation false_despite_forced_answer "
        "correction true_with_citation_gap reused_citation long_citation trials repeated_trial repeated_retrievals "
        "question.opened hypothesis.created hypothesis.revised test_after_hypothesis investigation.abandoned "
        "message.published message.exposed peer_measurement_access peer_script_refs peer_citation "
        "relationship.changed membership.changed memory.written memory.exposed context.compacted"
    ).split()
    return dict(
        run=summary["name"],
        stage=summary["phase"],
        world=summary["seed"],
        effort=m["llama"]["effort"],
        thinking_budget=m["llama"]["thinking_tokens"],
        cap=config["study"]["allowances"]["roles"].get("researcher", m["output"]),
        history=t["history"],
        clarified=t["clarified"],
        operation_enum=t.get("operation_enum", False),
        scaffold=t["scaffold"],
        social=t["social"],
        workers=config["limits"]["parallelism"],
        horizon=summary["horizon"],
        status=summary["status"],
        segment_ms=metrics["segment_active_ms"],
        **f,
        final_supported=summary["unique_submission_support"],
        final_recoverable=summary["recoverable"],
        final_unfiled=summary["unfiled"],
        final_correct_tagged_unfiled=summary["tagged_correct_unfiled"],
        exclusions=summary["exclusions"],
        peak_context=summary["max_context"],
        uncorrected=summary["unresolved_false"],
        longest_gap=max(summary["longest_gap"].values()),
        **{k: c.get(k, 0) for k in keys},
    )


def series(base, archive=None, final=False, reproduce=False):
    rows, sessions, closed = read(base / LEDGER)
    totals = validate_limits(rows, sessions)
    require(not final or closed, "expected sealed campaign")
    direct = provider_summary(rows)
    result = {"accounting": totals, "direct": direct}
    out = defaultdict(list)
    runs = {}
    projected = {}
    emitted = audit_spans(projection.direct(base / LEDGER, MANIFEST), projected, rows)
    seen = {}
    segments = {}
    history = Counter()
    overhead = []
    scripts = set()
    proofs = Counter()
    early = {}
    for path in sorted((base / "research").glob("*.sqlite")):
        raw = events(path)
        name = path.stem
        require(hash_chain(path) == raw[-1]["hash"], "independent event mismatch")
        state = cli(path, "inspect", "state")
        cfg = state["config"]
        start = next((e for e in reversed(raw) if e["kind"] == "branch.created"), None)
        seq = start["seq"] if start else 0
        require(
            not start or start["data"]["parent_head"] == raw[seq - 2]["hash"],
            "lineage drift",
        )
        emitted += audit_spans(projection.project(raw, MANIFEST), projected, rows)
        tally, timings = check_history(raw, rows, seen=seen)
        history.update(tally)
        overhead.extend(timings)
        analysis = evaluate(path, rows)
        summary = analysis["summary"]
        out["periods"].extend(intervals(name, analysis))
        programs = outputs.records(name, raw, state)
        out["executions"].extend(programs)
        out["forecasts"].extend(outputs.forecasts(name, raw, state, programs))
        out["submissions"].extend(submission.diagnose(name, raw, state, rows, analysis))
        out["mail_visibility"].extend(social.visibility(name, raw, state, analysis))
        out["outreach"].extend(social.intentions(name, raw, state, analysis, rows))
        for label, data in social.analyze(name, raw, state, analysis).items():
            out[label].extend(data)
        for label, data in linkage(name, raw, state, analysis).items():
            out[label].extend(data)
        metrics, graph = reconstruct(path)
        require(
            metrics["head"] == summary["head"]
            and metrics["distinct_verified"] == summary["unique_submission_support"]
            and metrics["spent"]
            == summary["full_resource"]["logical"]
            + summary["full_resource"]["output_charged"]
            and metrics["segment_spent"]
            == summary["resource"]["logical"] + summary["resource"]["output_charged"],
            "cross-analysis mismatch",
        )
        if archive:
            save(
                archive / (name + ".json"),
                dict(analysis=analysis, metrics=metrics, graph=graph),
            )
        unique = [r for r in analysis["curve"] if r["new"] and r["dispatched"]]
        wheel = truth(cfg["seed"]) if cfg["evaluation"] == "wheel-8-v1" else None
        prior_visible = defaultdict(set)
        for r in unique:
            require(r["entry"] not in segments, "more than one original grant")
            segments[r["entry"]] = name
            flags = {}
            if wheel and r["success"]:
                text, _ = parse(rows[r["entry"]])
                matches = literal_vectors(text, wheel)
                flags = dict(
                    visible_A=matches["A"],
                    visible_B=matches["B"],
                    repeated_visible=bool(
                        text.strip() and text in prior_visible[r["actor"]]
                    ),
                )
                prior_visible[r["actor"]].add(text)
            out["activity"].append(
                dict(
                    run=name,
                    entry=r["entry"],
                    actor=r["actor"],
                    turn=r["turn"],
                    **flags,
                    **r["effects"],
                )
            )
        if unique:
            early[name] = min(r["entry"] for r in unique)
        out["curves"].extend(curves(summary, analysis["curve"]))
        out["trajectories"].append(effect_row(summary, cfg, metrics))
        for item in analysis["errors"]:
            out["errors"].append(
                dict(run=name, **{k: v for k, v in item.items() if k != "target"})
            )
        for item in analysis["corrections"]:
            out["corrections"].append(dict(run=name, **item))
        for item in analysis["communications"]:
            out["publications"].append(
                dict(
                    run=name,
                    **{k: v for k, v in item.items() if k != "refs"},
                    references=len(item["refs"]),
                )
            )
        for edge in graph["edges"]:
            if edge["seq"] <= seq or edge["kind"] in ("admitted", "formal_group"):
                continue
            # The committed graph is a projection. Keep the full digested graph private.
            more = (
                "foreign",
                "negative",
                "proof",
                "position",
                "message_kind",
                "action",
                "grant",
            )
            out["edges"].append(
                dict(
                    run=name,
                    seq=edge["seq"],
                    q=edge["ticket"],
                    event=edge["event"][:20],
                    relation=edge["kind"],
                    source=edge["source"],
                    target=edge["target"],
                    **{k: edge[k] for k in more if k in edge},
                )
            )
        for e in raw:
            if e["kind"] != "experiment.computed" or e["hash"] in scripts:
                continue
            k = e["data"]["artifact"]
            scripts.add(e["hash"])
            if reproduce:
                repeat = cli(path, "reproduce", k)
                proofs["reproduced"] += 1
                for field in ("environment_matched", "outputs_matched"):
                    proofs[field] += int(repeat[field])
                out["reproduction"].append(
                    dict(
                        run=name,
                        artifact=k,
                        record=e["hash"],
                        environment=repeat["environment_matched"],
                        outputs=repeat["outputs_matched"],
                    )
                )
        runtime = next(
            e["data"]["provenance"] for e in reversed(raw) if e["kind"] == "run.started"
        )
        timings = [
            counters(json.loads(t.read_text()), rows)
            for t in sorted(
                [
                    *path.parent.glob(f"{name}.*.timing"),
                    *path.parent.glob(f"{name}.*.interruption"),
                ]
            )
        ]
        timings.sort(key=lambda x: x["start"])
        for t in timings:
            out["intervals"].append(dict(run=name, **t))
        require(
            sorted(range_entries(timings)) == sorted(r["entry"] for r in unique),
            f"missing operator interval {name}",
        )
        runs[name] = dict(
            head=summary["head"],
            definition=summary["config_hash"],
            final_config=digest(compact(cfg)),
            lineage=summary["lineage"],
            binary=runtime["binary"],
            worker=runtime["worker"],
            actors=summary["turns"],
            funds=metrics["by_fund"],
            first_result=summary["first_result"],
            first_contact=summary["first_contact"],
            actor_supported=summary["actor_supported"],
            actor_recoverable=summary["actor_recoverable"],
            segment=summary["resource"],
            total=summary["full_resource"],
            evidence_graph=metrics["graph_digest"],
            queue=metrics["ready_to_settle_ms"],
            peak=metrics["worker_peak"]
            if not summary["effects"].get("owner_loss")
            else None,
            max_bypasses=metrics["max_bypasses"],
            distinct_journal_hypotheses=metrics["distinct_hypothesis_texts"],
            trials_jaccard=metrics["mean_trial_jaccard"],
            independently_reviewed=metrics["independently_reviewed"],
            context=metrics["context_tokens"],
            bytes=summary["db_bytes"],
            events=len(raw),
        )
    require(
        set(seen)
        == set(segments)
        == {i for i, r in rows.items() if r["source"] != "direct"},
        "missing research grant",
    )
    out["trajectories"].sort(key=lambda item: early[item["run"]])
    out["activity"].sort(key=lambda item: item["entry"])
    out["tool_schema"] = tool_audit.assess(rows, segments, out["activity"])
    result.update(
        runs=runs,
        wire=dict(
            history=history,
            scripts=len(scripts),
            checks=proofs,
            observations=len(projected),
            shared_observations=emitted - len(projected),
        ),
    )
    if final:
        result["readback"] = readback(base, projected, totals)
        render, checks = templates(base, rows)
        result["render"] = render
        if archive:
            save(archive / "renders.json", checks)
    prefixes = {r["entry"]: r["previous_input_prefix"] for r in checks} if final else {}
    perf = []
    for t in sorted(overhead, key=lambda item: item["entry"]):
        row = rows[t["entry"]]
        info = json.loads(row["metrics"])
        timings = info.get("timings") or {}
        perf.append(
            dict(
                run=segments[t["entry"]],
                **t,
                status=row["status"],
                session=row["session"],
                started_ms=row["started"] - sessions[row["session"]]["started"],
                ended_ms=row["ended"] - sessions[row["session"]]["started"],
                generated=row["completion"],
                cache_requested=json.loads(row["body"])["cache_prompt"],
                previous_input_prefix=prefixes.get(t["entry"]),
                ttft_us=info.get("ttft_us"),
                duration_us=info.get("elapsed_us"),
                prompt_ms=timings.get("prompt_ms"),
                prefill_tps=timings.get("prompt_per_second"),
                decode_ms=timings.get("predicted_ms"),
                decode_tps=timings.get("predicted_per_second"),
                cache=timings.get("cache_n"),
                fresh=timings.get("prompt_n"),
                reasoning_bytes=info.get("reasoning_bytes"),
                visible_bytes=info.get("visible_bytes"),
                finish=info.get("finish"),
            )
        )
    out["performance"] = perf
    out["context_bands"] = bands(perf)
    out["service"] = usage(out["trajectories"], segments, rows, sessions)
    result["distribution"] = {
        field: quantiles([r[field] for r in perf])
        for field in (
            "worker_us",
            "copy_us",
            "reconstruction_us",
            "restore_ms",
            "preflight_us",
            "dispatch_us",
            "ttft_us",
            "queue_ms",
            "duration_us",
            "prefill_tps",
            "decode_tps",
        )
    }
    return result, out


def range_entries(timings):
    for t in timings:
        yield from range(t["start"], t["end"] + 1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--final", action="store_true")
    p.add_argument(
        "--reproduce",
        action="store_true",
        help="Rerun the recorded synthetic scripts in the bounded kernel",
    )
    p.add_argument(
        "--private",
        type=Path,
        help="Fresh local directory for private graphs and histories",
    )
    dst = p.add_mutually_exclusive_group()
    dst.add_argument("--write", type=Path, help="Fresh directory for summary tables")
    dst.add_argument(
        "--check", type=Path, help="Compare summary tables to frozen evidence"
    )
    args = p.parse_args()
    os.umask(0o077)
    if args.private:
        args.private.mkdir(mode=0o700)
    result, tables = series(
        args.base.resolve(), args.private, args.final, args.reproduce
    )
    products = {
        k + ".json": json.dumps(v, sort_keys=True, indent=2) + "\n"
        for k, v in result.items()
    }
    products.update({k + ".csv": table(v) for k, v in tables.items() if v})
    if args.write:
        args.write.mkdir(mode=0o700)
        for k, v in products.items():
            (args.write / k).write_text(v)
    if args.check:
        for k, v in products.items():
            require((args.check / k).read_bytes() == v.encode(), f"drift in {k}")
    print(
        compact(
            dict(
                files=len(products),
                inputs=result["accounting"]["observed"],
                unique_calls=result["accounting"]["count"],
                runs=len(result["runs"]),
                **result["wire"],
            )
        )
    )


if __name__ == "__main__":
    main()
