"""Summarize measured request intervals, context growth and cache behavior offline.

Intervals come from the meter. They include network time and exclude controller
preparation. Unknown outcomes stay out of measured occupancy. They keep their
full charges in the separate accounting table.
"""

from collections import Counter, defaultdict
from statistics import median

from controls import require


def occupancy(session, items, capacity):
    """Integrate simultaneous metered requests over a half-open active interval."""
    edges = Counter()
    for r in items:
        require(
            session["started"] <= r["started"] <= r["ended"] <= session["ended"],
            "bad interval",
        )
        if r["prompt"] is None:
            continue
        edges[r["started"]] += 1
        edges[r["ended"]] -= 1
    busy = Counter()
    start = session["started"]
    current = 0
    for now, change in sorted(edges.items()):
        busy[current] += now - start
        current += change
        require(0 <= current <= capacity, "missing slot")
        start = now
    busy[0] += session["ended"] - start
    require(
        current == 0 and sum(busy.values()) == session["ended"] - session["started"],
        "missing time",
    )
    return busy


def usage(conditions, segments, rows, sessions):
    by = defaultdict(lambda: defaultdict(list))
    for key, r in rows.items():
        if key in segments:
            by[segments[key]][r["session"]].append(r)
    used = set()
    totals = []
    for t in conditions:
        name = t["run"]
        cap = t["workers"]
        busy = Counter()
        for i, items in by[name].items():
            require(i not in used, "session spans multiple treatments")
            used.add(i)
            busy.update(occupancy(sessions[i], items, cap))
        duration = sum(busy.values())
        occupied = sum(k * v for k, v in busy.items())
        require(duration > 0 and occupied <= cap * duration, "active time mismatch")
        totals.append(
            dict(
                run=name,
                slots=cap,
                sessions=len(by[name]),
                active_ms=duration,
                no_observed_request_ms=busy[0],
                **{f"at_{k}_ms": busy[k] for k in range(1, 5)},
                measured_slot_ms=occupied,
                share=round(occupied / (cap * duration), 6),
                observed_output_per_active_s=round(1000 * t["output"] / duration, 4),
                measured_cache_share=round(t.get("cached", 0) / t["reported_input"], 6)
                if t["reported_input"]
                else None,
                unobserved=t["unknown"],
            )
        )
    return totals


def bands(perf):
    by = defaultdict(list)
    for row in perf:
        if row["cache"] is None:
            continue
        high = next(k for k in [8, 16, 32, 64, 128, 256] if row["measured"] <= k * 1024)
        by[(high, row["cache_requested"])].append(row)
    results = []
    for (k, requested), items in sorted(by.items()):
        summary = {}
        for col in (
            "worker_us",
            "reconstruction_us",
            "copy_us",
            "restore_ms",
            "preflight_us",
            "dispatch_us",
            "queue_ms",
            "ttft_us",
            "duration_us",
            "grant_ms",
            "measured",
            "cache",
            "fresh",
            "prefill_tps",
            "decode_tps",
            "prompt_ms",
            "decode_ms",
            "generated",
        ):
            nums = [t[col] for t in items if t[col] is not None]
            summary[col + "_median"] = round(median(nums), 3) if nums else None
        results.append(
            dict(
                upper_input_tokens=k * 1024,
                cache_requested=requested,
                attempts=len(items),
                trajectories=len({i["run"] for i in items}),
                cached_calls=sum(i["cache"] > 0 for i in items),
                **{
                    c: sum(i[c] for i in items)
                    for c in ("measured", "fresh", "cache", "generated")
                },
                **summary,
            )
        )
    return results


def common(a, b):
    for i, (x, y) in enumerate(zip(a, b, strict=False)):
        if x != y:
            return i
    return min(len(a), len(b))
