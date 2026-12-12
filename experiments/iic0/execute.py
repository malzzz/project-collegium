"""Explicit operator entry point. One invocation consumes only the named treatment."""

import argparse
import json
import os
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from controls import LEDGER, Inspect, child_env, cli, require, save, status
from treatments import prespecified


def recovered_prefix(path, ledger):
    """Do not resume a suspended owner against another campaign or unresolved dispatch."""
    checked = cli(path, "verify")
    require(checked["summary"]["status"] == "running", "no owner loss to recover")
    with (
        closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db,
        closing(
            sqlite3.connect(ledger.resolve().as_uri() + "?mode=ro", uri=True)
        ) as phase,
    ):
        require(
            phase.execute("PRAGMA user_version").fetchone()[0] == 3
            and not phase.execute(
                "SELECT count(*) FROM sessions WHERE ended IS NULL"
            ).fetchone()[0]
            and not phase.execute(
                "SELECT count(*) FROM entries WHERE ended IS NULL"
            ).fetchone()[0],
            "recover the phase first",
        )
        for q, raw in db.execute(
            "SELECT cause,data FROM event WHERE kind='provider.dispatch' ORDER BY seq"
        ):
            d = json.loads(raw)
            row = phase.execute(
                "SELECT ticket,digest,ended FROM entries WHERE id=?", (d["entry"],)
            ).fetchone()
            require(
                row and row[0] == q and row[1] == d["sha256"] and row[2] is not None,
                "wrong recovery ledger",
            )
    return checked["hash"]


def invoke(base, name, definition, turns, recover=False):
    require(re.fullmatch("[a-z0-9-]+", name), "invalid experiment name")
    progress = status(base)
    run = base / "research"
    run.mkdir(exist_ok=True)
    path = run / (name + ".sqlite")
    if definition is not None:
        require(
            not path.exists() and name == definition["name"], "refuse duplicate study"
        )
        save(path.with_suffix(".json"), definition)
        cli(path, "create", path.with_suffix(".json"))
    info = cli(path, "inspect")
    recovery_head = None
    if recover:
        require(definition is None, "cannot recover a new definition")
        recovery_head = recovered_prefix(path, base / LEDGER)
    else:
        # Forking a historical quiescent cut can preserve the parent's
        # "running" label. The new branch has no owner and no pending work.
        require(
            info["status"] in ("created", "suspended", "running")
            and not info["pending"],
            "use explicit recovery for an interrupted run",
        )
        if info["status"] == "running":
            recovered_prefix(path, base / LEDGER)
    cfg = cli(path, "inspect", "config")
    cal = cfg["study"]["calibration"]
    backend = cal["backend"]
    require(
        backend == "mac",
        "institutional research uses private single-device Mac workers",
    )

    def counters():
        result = {}
        for device in sorted(set(cal["workers"].values())):
            with closing(Inspect(base, backend, device)) as c:
                readings = c.counters()
                require(
                    readings["requests_processing"]
                    == readings["requests_deferred"]
                    == 0,
                    "busy device",
                )
                result[device] = readings
        return result

    before = counters()
    # Persist the leading boundary and operator counters even if the owner dies.
    save(
        run / f"{name}.{info['requests']}.{time.time_ns()}.opening",
        dict(
            before=before,
            previous=progress["charged"],
            active_ms_before=progress["wall_ms"],
            from_requests=info["requests"],
            recovery_head=recovery_head,
            turns=turns,
        ),
    )
    opts = [] if turns is None else ["--rounds", turns]
    start = time.monotonic()
    summary = cli(
        path,
        "run",
        "--phase",
        base / LEDGER,
        "--allow-loopback",
        *opts,
        env=child_env(base, backend),
    )
    elapsed = time.monotonic() - start
    end = status(base)
    after = counters()
    start = time.monotonic()
    verification = cli(path, "verify")
    receipt = dict(
        summary=summary,
        recovery_head=recovery_head,
        verification=verification,
        verify_ms=round((time.monotonic() - start) * 1000, 2),
        db_bytes=path.stat().st_size,
        before=before,
        after=after,
        previous=progress["charged"],
        current=end["charged"],
        wall_ms=round(elapsed * 1000),
        turns=turns,
        active_ms=end["wall_ms"] - progress["wall_ms"],
    )
    save(run / f"{name}.{info['requests']}.timing", receipt)
    print(
        json.dumps(
            dict(
                name=name,
                summary=summary,
                charged=end["charged"],
                wall_ms=end["wall_ms"],
                verified=verification["hash"],
            )
        ),
        flush=True,
    )
    require(
        summary == verification["summary"]
        and not end["overspent_attempts"]
        and end["unknown"] == progress["unknown"],
        "usage or audit drift",
    )
    return receipt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("name")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--definition", type=Path)
    group.add_argument("--resume", action="store_true")
    group.add_argument(
        "--recover-owner",
        action="store_true",
        help="Resume a verified interrupted run after phase recovery",
    )
    p.add_argument("--rounds", type=int)
    p.add_argument("--authorize-local-generation", action="store_true", required=True)
    args = p.parse_args()
    os.umask(0o077)
    definition = None
    if not args.resume and not args.recover_owner:
        definition = (
            json.loads(args.definition.read_text())
            if args.definition
            else prespecified()[args.name]
        )
    invoke(args.base.resolve(), args.name, definition, args.rounds, args.recover_owner)


if __name__ == "__main__":
    main()
