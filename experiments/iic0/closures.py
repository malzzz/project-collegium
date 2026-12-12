"""Join ordered, one-slot closure markers to broker attempts. No token inference."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from campaign import table
from controls import LEDGER, PROFILES, require
from meter import read


def align(rows, streams, partial=False):
    results = []
    queues = defaultdict(list)
    for i, r in rows.items():
        if r["backend"] == "rtx":
            continue
        device = "deep" if r["backend"] == "deep" else f"mac{r['worker']}"
        queues[device].append(i)
    require(set(queues) == set(streams), "missing or extra device")
    for device, grants in queues.items():
        marks = streams[device]
        if partial:
            require(len(marks) <= len(grants), "unmatched generation")
            grants = grants[: len(marks)]
        require(len(marks) == len(grants), "missing slot log")
        last = last_end = -1
        for i, m in zip(grants, marks, strict=True):
            row = rows[i]
            payload = json.loads(row["body"])
            require(
                PROFILES[row["backend"]]["slots"] == 1
                and m["slot"] == PROFILES[row["backend"]]["slot_tokens"]
                and row["measured"] == m["prompt"]
                and m["requested"] == payload["reasoning_budget_tokens"]
                and m["keep"] == 0
                and m["truncated"] == 0
                and m["task"] > last
                and m["end_us"] >= m["start_us"] >= last_end,
                "placement or slot marker mismatch",
            )
            last = m["task"]
            last_end = m["end_us"]
            if row["prompt"] is not None:
                require(
                    m["n_tokens"] == row["prompt"] + row["completion"] - 1
                    and not m.get("cancelled"),
                    "unexpected release position",
                )
            flags = m["markers"]
            if not m["requested"]:
                end = "disabled"
            elif "restarted" in flags:
                end = "multiple"
            elif "forced" in flags:
                end = "forced"
            elif "natural" in flags:
                end = "natural"
            elif "exhausted" in flags or "deferred_utf8" in flags:
                end = "incomplete_force"
            else:
                end = "unobserved"
            metrics = json.loads(row["metrics"])
            results.append(
                dict(
                    entry=i,
                    stage=row["source"],
                    device=device,
                    task=m["task"],
                    prompt=row["measured"],
                    requested=m["requested"],
                    effort=payload["chat_template_kwargs"]["reasoning_effort"],
                    closure=end,
                    utf8_wait="deferred_utf8" in flags,
                    service_interval_us=m["end_us"] - m["start_us"],
                    cancelled=bool(m.get("cancelled")),
                    status=row["status"],
                    finish=metrics.get("finish"),
                    reported_completion=row["completion"],
                    reasoning_bytes=metrics.get("reasoning_bytes"),
                )
            )
    return sorted(results, key=lambda r: r["entry"])


def check(base, partial=False):
    rows = read(base / LEDGER)[0]
    root = base / "private"
    streams = {
        k: v
        for key in ("mac", "deep")
        for k, v in json.loads((root / (key + "-closures.json")).read_text()).items()
    }
    return align(rows, streams, partial)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    results = check(args.base.resolve())
    if args.check:
        require(
            table(results).encode() == args.output.read_bytes(), "closure summary drift"
        )
    else:
        with args.output.open("x") as f:
            f.write(table(results))
    print(dict(Counter(r["closure"] for r in results)))
