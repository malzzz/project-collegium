"""Run deterministic latency and disruption cases through actual isolated Pi."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
import json
import os
import sys
import time

from series import require, write

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from iib_fixture import Study, note, sse


def subject(base, kind, policy):
    case = Study()
    case.setUp()
    try:
        slow = "chief" if kind == "manager" else "a"
        managed = kind == "manager"
        long = kind == "long"
        ids = ["chief" if managed else "a", "b", "c", "d"] + (
            ["e", "f", "g", "h"] if long else []
        )
        slots = 4 if long else 2
        turns = 8 if long else 3
        case.setup_study(ids, slots, policy, turns)
        c = case.config
        c["limits"].update(
            total_tokens=950000,
            compact_every=3 if long else 0,
            requests=len(ids) * turns,
        )
        c["allocation"].update(personal=8900, explore_every=3)
        c["profiles"]["lab"]["tools"] += ["send", "compute"]
        c["study"]["rules"] = dict(
            total_routes=54, fanout=4, wake_on=["negative"], wakes_per_agent=2
        )
        if managed:
            c["study"]["organization"] = "O2"
            c["profiles"]["manager"] = dict(c["profiles"]["lab"], role="manager")
            c["population"][0]["profile"] = "manager"
            for member in c["population"][1:]:
                member["reports_to"] = "chief"

        def reply(actor, n, body):
            if kind in ("slow", "manager") and actor == slow:
                time.sleep(1.75)
            if kind == "failed" and actor == "a" and n == 1:
                return 503
            if kind == "compute" and actor == "a" and n == 1:
                return sse(
                    [("compute", dict(script="import time; time.sleep(1.4); print(5)"))]
                )
            if kind == "burst":
                return sse(
                    [
                        (
                            "send",
                            dict(
                                key=f"p{n}-{i}",
                                to="all",
                                mode="steer",
                                kind="negative",
                                priority=i,
                                text="Synthetic counterexample",
                            ),
                        )
                        for i in range(2)
                    ]
                )
            return sse([note("personal-" + actor)])

        case.reply = reply
        case.create()
        start = time.monotonic()
        result = case.execute()
        elapsed = time.monotonic() - start
        require(not case.overlap, "duplicate active actor")
        history = case.events()
        require(
            result["failed_agents"] == (["a"] if kind == "failed" else []),
            "unexpected failure",
        )
        require(
            all(
                case.counts[k] == (1 if kind == "failed" and k == "a" else turns)
                for k in ids
            ),
            "starvation or unbounded wake",
        )
        if kind == "burst":
            require(
                sum(e["kind"] == "message.routed" for e in history) == 54,
                "fanout overflow",
            )
        if long:
            for actor, body in case.raw:
                require(
                    not any(
                        "personal-" + other in str(body)
                        for other in ids
                        if other != actor
                    ),
                    "private context drift",
                )
        if kind == "compute":
            require(
                next(e for e in history if e["kind"] == "experiment.computed")["data"][
                    "termination"
                ]
                == "exited",
                "kernel failure",
            )
        data = timing(history, slots)
        if kind in ("slow", "manager"):
            require(
                data["early_peer_second"] == (policy != "S0"), "barrier order drift"
            )
        return dict(
            kind=kind,
            schedule=policy,
            slots=slots,
            logical=len(ids),
            attempts=result["requests"],
            turns=result["turns"],
            seconds=round(elapsed, 3),
            turns_per_s=round(result["turns"] / elapsed, 3),
            events=len(history),
            bytes=case.db.stat().st_size,
            failed=result["failed_agents"],
            publications=result["messages"],
            **data,
        )
    finally:
        case.doCleanups()


def timing(history, slots):
    by = defaultdict(dict)
    active = peak = 0
    busy = 0
    unpaid = []
    since = {}
    maxqueue = 0
    stats = Counter()
    for e in history:
        now, actor, q, k, d = (
            e[key] for key in ("at_ms", "actor", "cause", "kind", "data")
        )
        if k == "agent.ready":
            since[actor] = now
        if k == "scheduler.decision":
            by[q].update(
                ready=since.get(actor, now),
                actor=actor,
                age=d.get("age", 0),
                turn=d["turn"],
            )
            maxqueue = max(maxqueue, len(d["eligible"]))
        if k == "worker.started":
            active += 1
            peak = max(active, peak)
            by[q]["start"] = now
        if k == "worker.finished":
            active -= 1
            busy += now - by[q]["start"]
            by[q]["end"] = now
        if k == "budget.consumed":
            unpaid.append(q)
            if d["fund"] != "regular":
                stats["protected"] += 1
        if k == "state.commit":
            for settled in unpaid:
                by[settled]["settle"] = now
            unpaid.clear()
        if k == "message.routed":
            stats["routes"] += 1
        if k == "message.exposed":
            stats["exposures"] += 1
    require(active == 0 and peak <= slots, "slot limit")
    v = list(by.values())
    wait = [r["start"] - r["ready"] for r in v]
    total = max(r["settle"] for r in v) - min(r["ready"] for r in v)
    slow = next(r for r in v if r["actor"] in ("a", "chief") and r["turn"] == 0)
    return dict(
        peak=peak,
        peak_eligible=maxqueue,
        utilization=round(busy / (slots * total), 4),
        median_wait=median(wait),
        max_wait=max(wait),
        max_admission_age=max(r["age"] for r in v),
        median_to_commit=median(r["settle"] - r["ready"] for r in v),
        median_worker_wait=median(r["settle"] - r["end"] for r in v),
        early_peer_second=any(
            r["turn"] == 1 and r["actor"] != slow["actor"] and r["start"] < slow["end"]
            for r in v
        ),
        **stats,
    )


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("base", type=Path)
    args = p.parse_args()
    os.umask(0o077)
    args.base.mkdir(parents=True, exist_ok=False)
    rows = []
    for kind in ("slow", "manager", "failed", "burst", "compute", "long"):
        for s in ["S0", "S1", "S2", "S3"] if kind == "burst" else ["S0", "S1"]:
            r = subject(args.base, kind, s)
            rows.append(r)
            print(kind, s, r["turns"], r["seconds"], r["peak"], flush=True)
            (args.base / "summary.json").write_text(json.dumps(rows, indent=2))
