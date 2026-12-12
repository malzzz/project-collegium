"""Equal numbers and sizes of request reservations for H0 through H4."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import time

from design import SEED, condition
from qualify import check, require

NAMES = ("H0", "H1", "H2", "H3", "H4")


def definitions(seed, jobs):
    configs = [condition(name, seed, jobs) for name in NAMES]
    grants = math.lcm(*(len(c["population"]) for c in configs))
    caps = {m["input"] + m["output"] for c in configs for m in c["models"].values()}
    require(len(caps) == 1, "unequal model caps")
    cap = caps.pop()
    for cfg in configs:
        cfg["limits"].update(requests=grants, rounds=grants // len(cfg["population"]),
                             total_tokens=grants*cap, compact_every=6, retries=0)
    return configs


def distinct(scores):
    exact = [x for x in scores["claims"] if x["exact"]]
    rules = {tuple(x["coeff"]) for x in exact}
    solvers = {x["owner"] for x in exact}
    require(solvers == set(scores["solved_by"]), "solver count mismatch")
    return dict(distinct_exact_rules=len(rules), distinct_solvers=len(solvers),
                repeated_exact_submissions=len(exact)-len({(x["owner"], tuple(x["coeff"])) for x in exact}))


def trial(binary, directory, cfg):
    name = cfg["name"]
    spec = directory / f"{name}.json"
    spec.write_text(json.dumps(cfg, indent=2) + "\n")
    cli = [binary, "--db", directory / f"{name}.sqlite"]

    def invoke(*args):
        return json.loads(subprocess.check_output(cli + list(args), timeout=600))

    invoke("create", spec)
    start = time.perf_counter()
    result = invoke("run")
    elapsed = time.perf_counter() - start
    events = [json.loads(line) for line in subprocess.check_output(cli + ["export"]).splitlines()]
    require(result == invoke("verify")["summary"], "replay mismatch")
    scores = invoke("evaluate")
    row = check(cfg, result, scores, events)
    row.update(distinct(scores))
    usage = invoke("inspect", "usage")
    reserved = sum(e["data"]["cap"] for e in events if e["kind"] == "budget.reserved")
    require(reserved == cfg["limits"]["total_tokens"], "unequal reservations")
    require(result["requests"] == cfg["limits"]["requests"], "incomplete grant schedule")
    require(not usage["outstanding"] and usage["spent"] == result["spent"], "unreconciled spend")
    require(usage["overlapping_debits"]["management"] == row["management"], "manager charge mismatch")
    row.update(aggregate_reserved=reserved, wall_s=round(elapsed, 3),
               compactions=sum(e["kind"] == "context.compacted" for e in events))
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--parallelism", type=int, default=4)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=False)
    summary = dict(seed=args.seed, parallelism=args.parallelism, provider="deterministic-fixture",
                   binary=hashlib.sha256(args.binary.read_bytes()).hexdigest(), runs=[])
    for c in definitions(args.seed, args.parallelism):
        result = trial(args.binary.resolve(), args.directory, c)
        summary["runs"].append(result)
        print(json.dumps(result), flush=True)
        (args.directory / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
