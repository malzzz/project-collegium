"""Offline service-time sensitivity, with a compact timing-only fixture for reproduction."""

import argparse
import heapq
import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "docs/qualification/data/phase-iib"


def extract(path):
    # Closed SQLite artifact. No discovery of the old campaign ledger or writes to its directory.
    if path.name != "q4.sqlite" or path.with_name(path.name + "-wal").exists():
        raise ValueError("expected sealed Q4 institutional database")
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        head = conn.execute(
            "SELECT hash FROM event ORDER BY seq DESC LIMIT 1"
        ).fetchone()[0]
        known = json.loads(
            (ROOT / "docs/qualification/data/phase-iia/experiments.json").read_text()
        )
        if known["q4"]["head"] != head:
            raise ValueError("wrong institution")
        roles = dict(
            conn.execute(
                "select actor,json_extract(data,'$.role') from event where kind='agent.created'"
            )
        )
        entries = conn.execute("""select a.actor,json_extract(a.data,'$.round'),json_extract(b.data,'$.elapsed_ms'),
            json_extract(c.data,'$.usage[1]'),json_extract(c.data,'$.metrics.timings.predicted_ms')
            from event a join event b on a.cause=b.cause and b.kind='worker.finished'
            join event c on a.cause=c.cause and c.kind='provider.response'
            where a.kind='budget.reserved' order by a.seq""")
        return dict(
            head=head,
            jobs=[
                dict(actor=a, role=roles[a], wave=w, duration=t, output=o, decode_ms=d)
                for a, w, t, o, d in entries
            ],
        )
    finally:
        conn.close()


def simulate(jobs, barrier, slots=4, shape="observed", tool_ms=0):
    """Per-actor FIFO, fixed service times, and no invented downstream behavior."""
    timeline = []
    ranks = {a: i for i, a in enumerate(dict.fromkeys(j["actor"] for j in jobs))}

    def service(j):
        factor = 1
        if shape == "trim":
            factor = min(1, 400 / max(1, j["output"]))
        if shape == "long_tail" and j["output"] >= 600:
            factor = 2
        return max(1, round(j["duration"] + j["decode_ms"] * (factor - 1)))

    free = [0] * slots
    start = 0
    # Synchronous roster batches or one list-scheduling pass over each actor's local queue.
    for batch in sorted({j["wave"] for j in jobs}) if barrier else [None]:
        queues = defaultdict(list)
        for j in jobs:
            if batch is None or j["wave"] == batch:
                queues[j["actor"]].append(j)
        ready = [(start, ranks[a], a) for a in queues]
        heapq.heapify(ready)
        group = []
        while ready:
            since, rank, actor = heapq.heappop(ready)
            j = queues[actor].pop(0)
            begin = max(since, heapq.heappop(free))
            end = begin + service(j)
            heapq.heappush(free, end)
            extra = tool_ms if j["role"] == "researcher" else 0
            group.append(
                dict(
                    role=j["role"],
                    ready=since,
                    begin=begin,
                    end=end,
                    settled=end + extra,
                )
            )
            if queues[actor]:
                heapq.heappush(ready, (end + extra, rank, actor))
        if barrier:
            start = max(g["end"] for g in group) + sum(
                g["settled"] - g["end"] for g in group
            )
            for g in group:
                g["settled"] = start
            free = [start] * slots
        timeline.extend(group)
    span = max(g["settled"] for g in timeline)
    busy = sum(g["end"] - g["begin"] for g in timeline)

    def median_diff(left, right, items):
        times = [g[left] - g[right] for g in items]
        return median(times) if times else None

    leaders = [g for g in timeline if g["role"] in ("manager", "director")]
    return dict(
        policy="S0" if barrier else "FIFO",
        distribution=shape,
        tool_ms=tool_ms,
        slots=slots,
        span_ms=span,
        utilization=round(busy / (slots * span), 5),
        queue_ms=median_diff("begin", "ready", timeline),
        ready_to_settle_ms=median_diff("settled", "ready", timeline),
        finish_to_settle_ms=median_diff("settled", "end", timeline),
        leader_queue_ms=median_diff("begin", "ready", leaders),
        leader_finish_to_settle_ms=median_diff("settled", "end", leaders),
    )


def report(data):
    return dict(
        source=data["head"],
        attempts=len(data["jobs"]),
        units="milliseconds",
        scenarios=[
            simulate(data["jobs"], sync, slots, shape, tool)
            for slots in [1, 2, 4]
            for shape, tool in [
                ("observed", 0),
                ("trim", 0),
                ("long_tail", 0),
                ("observed", 500),
            ]
            for sync in [True, False]
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--extract", type=Path)
    args = parser.parse_args()
    fixture = DATA / "q4-service.json"
    if args.extract:
        data = extract(args.extract)
        with fixture.open("x") as f:
            json.dump(data, f, indent=2)
    print(json.dumps(report(json.loads(fixture.read_text())), indent=2))
