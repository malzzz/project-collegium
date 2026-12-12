"""Recompute paired throughput from local response bytes and independent host samples."""

import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from statistics import median


def stats(values):
    return dict(low=min(values), median=median(values), high=max(values))


def resources(samples):
    if not samples:
        raise ValueError("no samples")
    return dict(
        samples=len(samples),
        peak_gpu_mib=max(x["gpu_mib"] for x in samples),
        peak_rss_kib=max(x["VmRSS"] for x in samples),
        lifetime_hwm_kib=max(x["VmHWM"] for x in samples),
        peak_busy=max(x["requests_processing"] for x in samples),
        peak_queued=max(x["requests_deferred"] for x in samples),
        full_503=sum(x.get("slot_check") == 503 for x in samples),
    )


def verify_reply(reply):
    text = "".join(
        c["delta"].get("content") or ""
        for l in reply.splitlines()
        if l.startswith("data: {")
        for c in json.loads(l[6:])["choices"]
    )
    if json.loads(text) != list(range(1, 31)):
        raise ValueError("reply differs from fixed answer")


def summary(rows, elapsed, samples):
    data = []
    for row in rows:
        metrics = json.loads(row["metrics"])
        timings = metrics["timings"]
        if (
            row["measured"] != row["prompt"]
            or timings["cache_n"]
            or row["status"] != "ok"
            or hashlib.sha256(row["body"].encode()).hexdigest() != row["digest"]
            or hashlib.sha256(row["reply"].encode()).hexdigest() != metrics["sha256"]
        ):
            raise ValueError("invalid performance control")
        verify_reply(row["reply"])
        data.append(
            dict(
                id=row["id"],
                body_sha256=row["digest"],
                input=row["prompt"],
                output=row["completion"],
                ttft_ms=metrics["ttft_us"] / 1000,
                http_ms=metrics["elapsed_us"] / 1000,
                prompt_ms=timings["prompt_ms"],
                decode_ms=timings["predicted_ms"],
                prompt_tps=timings["prompt_per_second"],
                decode_tps=timings["predicted_per_second"],
            )
        )
    return dict(
        requests=data,
        elapsed_s=elapsed,
        resources=resources(samples),
        prompt_per_s=stats([a["prompt_tps"] for a in data]),
        decode_per_s=stats([a["decode_tps"] for a in data]),
        end_to_end_output_per_s=sum(r["output"] for r in data) / elapsed,
        ttft_ms=stats([a["ttft_ms"] for a in data]),
        latency_ms=stats([a["http_ms"] for a in data]),
    )


def report(base):
    perf = base / "performance"
    raw = base / "verification"
    samples = list(
        map(json.loads, (raw / "performance.samples").read_text().splitlines())
    )
    out = dict(
        export=json.loads((raw / "perf-export.json").read_text()),
        q4_opening=resources(
            list(map(json.loads, (raw / "q4-1.samples").read_text().splitlines()))
        ),
        pairs=[],
    )
    expected = None
    with closing(sqlite3.connect(base / "phase.sqlite")) as phase:
        phase.row_factory = sqlite3.Row
        for slots in (1, 2, 4):
            name = "latency-" + str(slots)
            pair = json.loads((perf / (name + "-comparison.json")).read_text())
            direct = phase.execute(
                "SELECT * FROM entries WHERE source='direct' AND ticket LIKE ? ORDER BY measured",
                [name + "-sample%"],
            ).fetchall()
            with closing(sqlite3.connect(perf / (name + ".sqlite"))) as run:
                events = [
                    (t, k, json.loads(d))
                    for t, k, d in run.execute(
                        "SELECT cause,kind,data FROM event ORDER BY seq"
                    )
                ]
            dispatch = [d for _, k, d in events if k == "provider.dispatch"]
            ids = [d["entry"] for d in dispatch]
            if len(direct) != 4 or len(ids) != 4:
                raise ValueError("missing pairs")
            pi = phase.execute(
                "SELECT * FROM entries WHERE id IN (?,?,?,?) ORDER BY measured", ids
            ).fetchall()
            bodies = {r["body"] for r in direct}
            if (
                bodies != {r["body"] for r in pi}
                or bodies != {r["body"] for r in dispatch}
                or (expected and bodies != expected)
            ):
                raise ValueError("unequal serialized requests")
            expected = bodies

            def cut(a, b, pair=pair):
                return [r for r in samples if pair[a] <= r["at_ms"] < pair[b]]

            ready = {q: d for q, k, d in events if k == "worker.ready"}
            finished = {q: d for q, k, d in events if k == "worker.finished"}
            response = {q: d for q, k, d in events if k == "provider.response"}
            dispatched = {q: d for q, k, d in events if k == "provider.dispatch"}
            other = [
                finished[q]["elapsed_ms"]
                - (
                    d["elapsed_us"]
                    + response[q]["metrics"]["elapsed_us"]
                    + response[q]["dispatch_us"]
                    + dispatched[q]["preflight_us"]
                )
                / 1000
                for q, d in ready.items()
            ]
            out["pairs"].append(
                dict(
                    slots=slots,
                    direct=summary(direct, pair["direct_s"], cut("start_ms", "mid_ms")),
                    pi=summary(pi, pair["pi_s"], cut("mid_ms", "end_ms")),
                    storage=next(d for _, k, d in events if k == "run.profiled"),
                    worker_ready_ms=stats(
                        [r["elapsed_us"] / 1000 for r in ready.values()]
                    ),
                    pi_restore_ms=stats(
                        [r["timings"]["restore_ms"] for r in ready.values()]
                    ),
                    rust_projection_us=stats(
                        [r["reconstruction_us"] for r in ready.values()]
                    ),
                    preflight_ms=stats([r["preflight_us"] / 1000 for r in dispatch]),
                    post_request_residual_ms=stats(other),
                )
            )
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    print(json.dumps(report(parser.parse_args().base), indent=2))
