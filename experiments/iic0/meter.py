"""Read-only reconstruction of request timing, raw usage, campaign admission and controls."""

import json
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing

from controls import MANIFEST, PROFILES, compact, digest, keys, require
from diagnostics import cost, wire_calls

LIMITS = (1024, 48_000_000, 1_500_000, 86_400_000)
WALL = 43_200_000
STAGES = dict(
    direct=64,
    calibration=192,
    apparatus=120,
    sustained=168,
    history=100,
    community=240,
    reserve=140,
)


def parse(row, *, profiles=PROFILES):
    body = json.loads(row["body"])
    reply = row["reply"]
    info = json.loads(row["metrics"])
    m = profiles[row["backend"]]
    require(
        body["model"] == m["alias"]
        and row["digest"] == digest(row["body"])
        and row["deadline"] == m["deadline_ms"]
        and row["maximum"] == body["max_tokens"]
        and row["worker"] < m["workers"]
        and row["ended"] >= row["started"]
        and not row["overrun"],
        "grant drift",
    )
    if row["ticket"] != "oversize" or row["source"] != "direct":
        require(
            row["measured"] + row["maximum"] <= m["slot_tokens"], "context overflow"
        )
    require(digest(reply) == info["sha256"], "reply checksum")
    if row["prompt"] is None:
        require(row["completion"] is None and row["status"] != "ok", "missing usage")
        return "", None
    if body["stream"]:
        data = [
            line[5:].strip() for line in reply.split("\n") if line.startswith("data:")
        ]
        require(data.pop() == "[DONE]", "unfinished stream")
        parts = [json.loads(x) for x in data]
    else:
        parts = [json.loads(reply)]
    usage = [p["usage"] for p in parts if p.get("usage")]
    require(
        len(usage) == 1 and usage[0] == info["usage"] and row["status"] == "ok",
        "usage mismatch",
    )
    u = usage[0]
    i, o = row["prompt"], row["completion"]
    require(
        i == u["prompt_tokens"] == row["measured"]
        and o == u["completion_tokens"] <= row["maximum"]
        and u["total_tokens"] == i + o,
        "token drift",
    )
    times = info["timings"]
    require(
        times == [p["timings"] for p in parts if p.get("timings")][-1],
        "missing raw timings",
    )
    require(
        times["predicted_n"] == o
        and times["cache_n"] + times["prompt_n"] == i
        and times["cache_n"] == u["prompt_tokens_details"]["cached_tokens"],
        "cache or completion mismatch",
    )
    choices = [choice for p in parts for choice in p["choices"]]
    require(
        [v.get("finish_reason") for v in choices if v.get("finish_reason")]
        == [info["finish"]],
        "finish mismatch",
    )
    deltas = [v["delta" if body["stream"] else "message"] for v in choices]
    visible = "".join(d.get("content") or "" for d in deltas)
    reasoning = "".join(
        d.get("reasoning_content") or d.get("reasoning") or "" for d in deltas
    )
    require(
        len(visible.encode()) == info["visible_bytes"]
        and len(reasoning.encode()) == info["reasoning_bytes"],
        "parsed output drift",
    )
    return visible, reasoning


def controlled(row, text):
    calls, malformed = wire_calls(row["reply"])
    label = row["ticket"]
    report = dict(label=label, malformed=malformed, calls=len(calls))
    if row["prompt"] is None:
        return dict(report, observed=False)
    if label.startswith("depth-"):
        k = int(label.split("-")[1])
        early, middle, late = (v for _, v in keys(k))
        answer = (
            calls[0]["args"]
            if len(calls) == 1 and calls[0]["name"] == "record_values"
            else {}
        )
        report.update(
            early=answer.get("early") == early,
            middle=answer.get("middle") == middle,
            late=answer.get("late") == late,
            structured=set(answer) == {"early", "middle", "late"},
        )
    elif label == "tools":
        report.update(
            two_valid=not malformed
            and [(c["name"], c["args"]) for c in calls]
            == [("alpha", {"label": "violet"}), ("beta", {"label": "cobalt"})]
            and len({c["call"] for c in calls}) == 2
        )
    elif label != "length" and not label.startswith(("recall-", "source-")):
        expected = (
            {"values": [2, 13, 31]}
            if label == "unicode"
            else {"x": pow(43, -1, 127), "product": 43 * pow(43, -1, 127)}
        )
        found = False
        for raw in re.findall(r"\{[^{}]*\}", text):
            try:
                parsed = json.loads(raw)
            except ValueError:
                continue
            if parsed == expected:
                found = True
                break
        try:
            exact = json.loads(text) == expected
        except ValueError:
            exact = False
        report.update(contains_solution=found, json_only=exact)
    return report


def read(db):
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as cx:
        cx.row_factory = sqlite3.Row
        require(
            cx.execute("PRAGMA user_version").fetchone()[0] == 3
            and cx.execute("PRAGMA integrity_check").fetchone()[0] == "ok",
            "wrong or corrupt phase",
        )
        require(
            cx.execute("SELECT manifest FROM deployment").fetchone()[0]
            == compact(MANIFEST),
            "manifest mismatch",
        )
        rows = {
            r["id"]: dict(r) for r in cx.execute("SELECT * FROM entries ORDER BY id")
        }
        sessions = {
            r["id"]: dict(r) for r in cx.execute("SELECT * FROM sessions ORDER BY id")
        }
        closure = cx.execute("SELECT ended FROM closure").fetchone()
    return rows, sessions, closure[0] if closure else None


def validate_limits(rows, sessions):
    prior = []
    totals = Counter()
    counts = Counter()
    by_stage = defaultdict(Counter)
    peaks = [0] * 4
    simultaneous = 0
    wall_before = {}
    elapsed = 0
    last = 0
    for k, s in sessions.items():
        require(
            s["ended"] and s["ended"] >= s["started"] >= last,
            "campaign overlap or open session",
        )
        last = s["ended"]
        wall_before[k] = elapsed
        elapsed += s["ended"] - s["started"]
    require(elapsed <= WALL, "campaign time")

    def bill(row, at):
        i = row["measured"]
        if row["ended"] <= at and row["prompt"] is not None:
            return i, row["completion"], max(1, row["ended"] - row["started"])
        return i, row["maximum"], row["deadline"]

    for i, r in rows.items():
        s = sessions[r["session"]]
        now = r["started"]
        require(
            i == len(prior) + 1
            and s["backend"] == r["backend"]
            and s["started"] <= now <= r["ended"] <= s["ended"],
            "session mismatch",
        )
        require(
            wall_before[r["session"]] + now - s["started"] + r["deadline"] + 30_000
            <= WALL,
            "wall pre-admission",
        )
        busy = [p for p in prior if p["ended"] > now]
        worker = sum(
            1
            for p in busy
            if p["worker"] == r["worker"] and p["backend"] == r["backend"]
        )
        simultaneous = max(simultaneous, len(busy) + 1)
        require(
            simultaneous <= 4 and worker < PROFILES[r["backend"]]["slots"], "capacity"
        )
        counts[r["source"]] += 1
        require(counts[r["source"]] <= STAGES[r["source"]], "stage cap")
        bookings = [i] + [
            sum(bill(p, now)[j] for p in prior) + r[field]
            for j, field in enumerate(("measured", "maximum", "deadline"))
        ]
        peaks = [max(x, y) for x, y in zip(peaks, bookings, strict=True)]
        require(
            all(x <= y for x, y in zip(bookings, LIMITS, strict=True)), "phase ceiling"
        )
        require(r["ended"] - now <= r["deadline"], "occupancy overrun")
        prior.append(r)
        resources = cost(r)
        totals.update(resources)
        by_stage[r["source"]].update(resources)
    return dict(
        count=len(rows),
        observed=[
            len(rows) - totals["unknown"],
            totals["reported_input"],
            totals["output"],
        ],
        charged=[
            len(rows),
            totals["logical"],
            totals["output_charged"],
            totals["occupancy_ms"],
        ],
        active_ms=elapsed,
        peak_booked=peaks,
        simultaneous=simultaneous,
        totals=totals,
        by_stage=by_stage,
    )


def provider_summary(rows):
    report = []
    for i, row in rows.items():
        visible, _ = parse(row)
        if row["source"] != "direct":
            continue
        info = json.loads(row["metrics"])
        t = info.get("timings") or {}
        args = json.loads(row["body"])
        report.append(
            dict(
                entry=i,
                backend=row["backend"],
                worker=row["worker"],
                http=info["http"],
                request_sha256=row["digest"],
                requested_effort=args["chat_template_kwargs"]["reasoning_effort"],
                thinking_request=args["reasoning_budget_tokens"],
                maximum=args["max_tokens"],
                session=row["session"],
                elapsed_ms=row["ended"] - row["started"],
                ttft_us=info["ttft_us"],
                finish=info["finish"],
                prefill_tps=t.get("prompt_per_second"),
                decode_tps=t.get("predicted_per_second"),
                **cost(row),
                **controlled(row, visible),
            )
        )
    return report
