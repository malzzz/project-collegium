"""Authorized cold-prefix calibration. Never called by ordinary qualification."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import time

from design import design
from run import create, execute, invoke


def config(slots):
    roster = []
    for n, rows in enumerate([0, 90, 180, 380]):
        series = " ".join(
            f"({i},{(i * 43 + n) % 101},{(i * 17 + n) % 101})" for i in range(rows)
        )
        roster.append(
            dict(
                id=f"sample{n}",
                profile="cal",
                remit=f"Series {n}. Synthetic distractors: {series}",
            )
        )
    cfg = design(
        f"latency-{slots}",
        1,
        roster,
        {
            "cal": dict(
                role="researcher",
                model="base",
                tools=[],
                instruction="Read a synthetic qualification prompt. Only return the requested numerical answer, no explanation.",
            )
        },
        slots=slots,
        output=192,
        thinking=64,
    )
    cfg.update(
        objective="Return the integers 1 through 30 inclusive as a JSON array. The series is context only.",
        evaluation="latency-control",
    )
    cfg["models"]["base"]["llama"]["disable_cache"] = True
    return cfg


def bodies(db):
    events = subprocess.check_output(
        [os.environ["COLLEGIUM_BIN"], "--db", db, "export"]
    )
    return {
        e["actor"]: e["data"]["body"]
        for e in map(json.loads, events.splitlines())
        if e["kind"] == "provider.dispatch"
    }


def compare(base, ledger, slots):
    label = f"latency-{slots}"
    db = create(base, label, config(slots))
    cases = invoke(db, "preview")
    expected = {s["label"]: s["body"] for s in cases}
    if len(expected) != 4 or any(
        json.loads(raw)["cache_prompt"] for raw in expected.values()
    ):
        raise RuntimeError("unexpected preview")
    # The direct batch goes first. The disposable preview workers receive no replies.
    spec = base / (label + "-direct.json")
    with spec.open("x") as f:
        json.dump([dict(s, label=label + "-" + s["label"]) for s in cases], f)
    mark = time.monotonic()
    start = time.time_ns() // 1000000
    direct = invoke(
        ledger, "provider-probe", spec, "--allow-loopback", "--slots", str(slots)
    )
    elapsed = time.monotonic() - mark
    (base / (label + "-result.json")).write_text(json.dumps(direct))
    if any(
        r["error"] or r["measured"] != r["usage"]["prompt_tokens"]
        for r in direct["results"]
    ):
        raise RuntimeError("unmatched direct path")
    mid = time.time_ns() // 1000000
    research = execute(db, ledger)
    end = time.time_ns() // 1000000
    check = bodies(db) == expected
    record = dict(
        slots=slots,
        direct_s=elapsed,
        pi_s=research["elapsed_s"],
        same_requests=check,
        start_ms=start,
        mid_ms=mid,
        end_ms=end,
    )
    (base / (label + "-comparison.json")).write_text(json.dumps(record))
    if not check:
        raise RuntimeError("serialized payload drift")
    print(json.dumps(record), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("--live", action="store_true", required=True)
    p.add_argument("--ledger", type=Path, required=True)
    p.add_argument("--slots", type=int, nargs="+", default=[1, 2, 4], choices=[1, 2, 4])
    args = p.parse_args()
    os.umask(0o077)
    for slots in args.slots:
        compare(args.base.resolve(), args.ledger.resolve(), slots)
