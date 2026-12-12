"""Run H0–H4 and a reviewer control. Verify the Rust grader by a separate count."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import time

from design import CHANNEL, SEED, condition


def truth_for(seed):
    bits = hashlib.sha256(f"bilinear-101-v1:{seed}".encode()).digest()
    return [1 + part % 100 for part in struct.unpack(">QQQ", bits[:24])]


def matching(truth, guess):
    # For fixed x the difference of two candidate laws is affine in y.
    # A nonzero slope has one root in F101. A constant has all roots or none.
    a, b, c = [v - h for v, h in zip(truth, guess, strict=True)]
    return sum(1 if (b + c*x) % 101 else (0 if a*x % 101 else 101) for x in range(101))


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def check(cfg, result, scores, events):
    count = collections.Counter(e["kind"] for e in events)
    name = cfg["name"]
    truth = truth_for(cfg["seed"])
    require(scores["ground_truth"] == truth, "truth mismatch")
    require(result["turns"] == len(cfg["population"]) * cfg["limits"]["rounds"], "lost a turn")
    require(not count["attempt.failed"] and not count["tool.denied"], "unexpected failure")
    require(result["spent"] <= cfg["limits"]["total_tokens"], "budget overrun")
    require(count["provider.dispatch"] == result["requests"] == count["budget.consumed"], "unbilled")
    require(count["claim.proposed"] == len(scores["claims"]) > 0, "missing claims")
    for item in scores["claims"]:
        n = matching(truth, item["coeff"])
        require(n == item["matching_inputs"] and (n == 10201) == item["exact"], item)
        if item["review"] != "proposed":
            require(item["exact"] == (item["review"] == "verified"), item)
    for e in events:
        if e["kind"] == "experiment.measured":
            m = e["data"]["measurement"]
            a, b, c = truth
            require((m["x"] * (a + c*m["y"]) + m["y"]*b) % 101 == m["value"], m)
    roles = {m["id"]: cfg["profiles"][m["profile"]]["role"] for m in cfg["population"]}
    debits = [e for e in events if e["kind"] == "budget.consumed"]
    management = sum(e["data"]["spent"] for e in debits if roles[e["actor"]] in ("director", "manager"))
    require(sum(e["data"]["spent"] for e in debits) == result["spent"], "charge mismatch")
    if name in ("H0", "H1"):
        require(not count["message.exposed"] and not count["message.published"], "unexpected publication")
    if name == "H4":
        exchange = {e["data"]["id"] for e in events
                    if e["kind"] == "message.published" and e["data"]["to"] == "exchange"}
        cross = [(e["data"]["id"], e["actor"]) for e in events
                 if e["kind"] == "message.exposed" and e["data"]["id"] in exchange]
        require(cross and all(actor.startswith("b") for _, actor in cross), "bad cross-group edge")
    if name == "review":
        require(scores["verified"] and scores["refuted"], "expected both review outcomes")
    return dict(result, input=sum(e["data"]["usage"][0] for e in debits),
                output=sum(e["data"]["usage"][1] for e in debits), management=management,
                token_ceiling=cfg["limits"]["total_tokens"], deliveries=count["message.delivered"],
                exposures=count["message.exposed"], searches=count["exchange.retrieved"],
                measured=count["experiment.measured"], transfers=count["budget.transferred"],
                first_exact=scores["first_exact_round"], exact=sum(c["exact"] for c in scores["claims"]),
                verified=scores["verified"], refuted=scores["refuted"],
                events=len(events), head=events[-1]["hash"])


def run(binary, directory, name, seed, jobs):
    cfg = condition(name, seed, jobs)
    spec = directory / f"{name}.json"
    spec.write_text(json.dumps(cfg, indent=2) + "\n")
    db = directory / f"{name}.sqlite"
    cmd = [binary, "--db", db]

    def invoke(*args):
        return json.loads(subprocess.check_output(cmd + list(args), timeout=600))

    invoke("create", spec)
    start = time.monotonic()
    result = invoke("run")
    elapsed = time.monotonic() - start
    verified = invoke("verify")
    require(verified["summary"] == result, "reconstruction mismatch")
    events = [json.loads(line) for line in subprocess.check_output(cmd + ["export"]).splitlines()]
    data = check(cfg, result, invoke("evaluate"), events)
    data.update(wall_s=round(elapsed, 3), bytes=db.stat().st_size)
    return data


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("binary", type=Path)
    ap.add_argument("destination", type=Path)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--parallelism", type=int, default=4)
    args = ap.parse_args()
    args.destination.mkdir(parents=True, exist_ok=False)
    summary = dict(seed=args.seed, parallelism=args.parallelism, provider="deterministic-fixture",
                   binary=hashlib.sha256(args.binary.read_bytes()).hexdigest(), runs=[])
    for name in CHANNEL:
        row = run(args.binary.resolve(), args.destination, name, args.seed, args.parallelism)
        summary["runs"].append(row)
        print(json.dumps(row), flush=True)
        (args.destination / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
