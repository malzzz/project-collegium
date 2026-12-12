"""Offline, actual Pi execution for all organizational conditions."""

from argparse import ArgumentParser
from pathlib import Path
import json
import time
from institutions import config
from series import cli, require, write
from q6_report import events
from witness import evaluate


def trial(directory, cfg):
    spec = directory / (cfg["name"] + ".json")
    write(spec, cfg)
    db = spec.with_suffix(".sqlite")
    require(
        not any(m.get("loopback_port") for m in cfg["models"].values()), "fixtures only"
    )
    cli(db, "create", spec)
    start = time.monotonic()
    result = cli(db, "run")
    duration = time.monotonic() - start
    state = cli(db, "inspect", "state")
    grade = cli(db, "evaluate")["assessment"]
    history = events(db)
    records = {
        k: v["content"]
        for k, v in state["artifacts"].items()
        if v.get("name") == "trajectory"
    }
    independent = evaluate(cfg["seed"], records, list(state["claims"].values()))
    require(independent == grade["statements"], "independent score mismatch")
    require(
        grade["supported"] == 16 and not result["failed_agents"], "incomplete fixture"
    )
    views = [e for e in history if e["kind"] == "message.exposed"]
    org = cfg["study"]["organization"]
    roster = {p["id"]: p for p in cfg["population"]}
    cross = 0
    for view in views:
        m = state["messages"][view["data"]["id"]]
        source, target = roster[m["sender"]], roster[view["actor"]]
        if org == "O2":
            require(
                source.get("reports_to") == target["id"]
                or target.get("reports_to") == source["id"],
                "central routing",
            )
        if (
            source["profile"] == target["profile"] == "scholar"
            and source["group"] != target["group"]
        ):
            cross += 1
            if org == "O4":
                require(
                    m["to"] == "exchange" and source["group"] == "east",
                    "cross-group routing",
                )
    if org == "O0":
        require(
            not views and not state["messages"], "isolated participants communicated"
        )
    if org == "O3":
        require(not cross, "local leakage")
    if org == "O4" and cfg["study"]["schedule"] == "S0":
        require(cross > 0, "exchange missing")
    usage = cli(db, "inspect", "usage")
    return dict(
        name=cfg["name"],
        schedule=cfg["study"]["schedule"],
        organization=org,
        actors=len(roster),
        researchers=sum(v["profile"] == "scholar" for v in roster.values()),
        elapsed_s=round(duration, 3),
        tokens=usage["spent"],
        management=usage["overlapping_debits"]["management"],
        funds=usage["by_fund"],
        attempts=result["requests"],
        head=history[-1]["hash"],
        events=len(history),
        exposures=len(views),
        cross=cross,
        support=grade["supported"],
        exclusions=grade["exclusions"],
        repeats=sum(r["duplicate"] for r in independent),
    )


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("directory", type=Path)
    opts = parser.parse_args()
    opts.directory.mkdir(parents=True)
    rows = []
    plans = [
        config(org, policy)
        for policy in ("S0", "S1")
        for org in ("O0", "O1", "O2", "O3", "O4")
    ]
    plans.extend([config("O1", "S1", True), config("O3", "S2"), config("O3", "S3")])
    for cfg in plans:
        row = trial(opts.directory.resolve(), cfg)
        rows.append(row)
        print(row["name"], row["attempts"], row["support"], row["cross"], flush=True)
        (opts.directory / "summary.json").write_text(json.dumps(rows, indent=2))
