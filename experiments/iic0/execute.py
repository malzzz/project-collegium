"""Explicit operator entry point. One invocation consumes only the named treatment."""

import argparse
import json
import os
import re
import time
from contextlib import closing
from pathlib import Path

from controls import LEDGER, Inspect, child_env, cli, require, save, status
from treatments import prespecified


def invoke(base, name, definition, turns):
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
    require(
        info["status"] in ("created", "suspended") and info["pending"] == 0,
        "resume only clean cuts",
    )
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
    p.add_argument("--rounds", type=int)
    p.add_argument("--authorize-local-generation", action="store_true", required=True)
    args = p.parse_args()
    os.umask(0o077)
    definition = None
    if not args.resume:
        definition = (
            json.loads(args.definition.read_text())
            if args.definition
            else prespecified()[args.name]
        )
    invoke(args.base.resolve(), args.name, definition, args.rounds)


if __name__ == "__main__":
    main()
