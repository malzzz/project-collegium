"""Bounded operator CLI for individual real-model experiments. Never imported as a test."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
import design


def invoke(db, *args):
    return json.loads(
        subprocess.check_output(
            [os.environ["COLLEGIUM_BIN"], "--db", db, *args], cwd=design.ROOT
        )
    )


def execute(db, ledger, rounds=None):
    started = time.monotonic()
    result = invoke(
        db,
        "run",
        "--phase",
        ledger,
        "--allow-loopback",
        *(["--rounds", str(rounds)] if rounds is not None else []),
    )
    elapsed = time.monotonic() - started
    verified = invoke(db, "verify")
    if result != verified["summary"]:
        raise RuntimeError("post-run projection mismatch")
    record = dict(
        result=result,
        elapsed_s=elapsed,
        head=verified["hash"],
        phase=invoke(ledger, "phase-status"),
    )
    with db.with_suffix(".timing").open("a") as f:
        print(json.dumps(record), file=f)
    return record


def create(base, name, cfg):
    base.mkdir(parents=True, exist_ok=True)
    path = base / (name + ".json")
    with path.open("x") as out:
        json.dump(cfg, out, indent=2, ensure_ascii=False)
    db = base / (name + ".sqlite")
    invoke(db, "create", path)
    return db


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("name")
    p.add_argument("--live", action="store_true", required=True)
    p.add_argument("--ledger", type=Path, required=True)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--rounds", type=int)
    args = p.parse_args()
    os.umask(0o077)
    base = args.base.resolve()
    if not args.name.replace("-", "").isalnum():
        p.error("invalid experiment name")
    if args.resume:
        db = base / (args.name + ".sqlite")
    else:
        db = create(base, args.name, design.designs()[args.name])
    print(json.dumps(execute(db, args.ledger.resolve(), args.rounds), indent=2))
