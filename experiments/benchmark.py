"""Measure the end-to-end cold worker path, including reservation and SQLite."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import time

from qualify import require
from design import HERE


def trial(binary, directory, agents, rounds, slots, repetition):
    c = json.loads((HERE.parent / "configs/slice.json").read_text())
    c["name"] = "scheduler-bench"
    c["population"] = [dict(c["population"][0], id=f"r{i:03d}") for i in range(agents)]
    c["limits"].update(rounds=rounds, requests=agents*rounds, parallelism=slots, retries=0,
                       total_tokens=agents*rounds*6512, timeout_ms=30000)
    base = directory / f"slots-{slots}-trial-{repetition}"
    spec = base.with_suffix(".json")
    spec.write_text(json.dumps(c))
    db = base.with_suffix(".sqlite")
    cli = [binary, "--db", db]

    def run(*args):
        return json.loads(subprocess.check_output(cli + list(args), timeout=600))

    run("create", spec)
    start = time.perf_counter()
    result = run("run")
    seconds = time.perf_counter() - start
    start = time.perf_counter()
    verify = run("verify")
    verify_ms = 1000*(time.perf_counter() - start)
    require(result["turns"] == agents*rounds and result == verify["summary"], "incomplete benchmark")
    latencies, inputs, peak, active = [], [], 0, 0
    for e in map(json.loads, subprocess.check_output(cli + ["export"]).splitlines()):
        if e["kind"] == "worker.started":
            active += 1
            peak = max(peak, active)
        elif e["kind"] == "worker.finished":
            active -= 1
            latencies.append(e["data"]["elapsed_ms"])
        elif e["kind"] == "provider.dispatch":
            inputs.append((e["actor"], e["cause"], e["data"]["sha256"]))
    require(active == 0 and 0 < peak <= slots and len(latencies) == result["turns"], "invalid lifecycle")
    digest = hashlib.sha256(json.dumps(sorted(inputs)).encode()).hexdigest()
    return dict(trial=repetition, slots=slots, peak=peak, turns=result["turns"], duration_s=round(seconds, 3),
                turns_s=round(result["turns"]/seconds, 3), p50_ms=statistics.median(latencies),
                p95_ms=sorted(latencies)[math.ceil(len(latencies)*.95)-1], verify_ms=round(verify_ms, 2),
                events=verify["verified"], size=db.stat().st_size, inputs=digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--agents", type=int, default=16)
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument("--slots", nargs="+", type=int, default=[1, 2, 4, 8, 16])
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=False)
    rows = []
    for rep in range(args.repetitions):
        for n in args.slots if rep % 2 == 0 else reversed(args.slots):
            row = trial(args.binary.resolve(), args.directory, args.agents, args.rounds, n, rep)
            print(json.dumps(row), flush=True)
            rows.append(row)
            require(row["inputs"] == rows[0]["inputs"], "request drift at matched population")
            summary = dict(agents=args.agents, rounds=args.rounds, fixture=True,
                           binary=hashlib.sha256(args.binary.read_bytes()).hexdigest(), rows=rows)
            (args.directory / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
