"""Operator-only helpers for an authorized series, never called by fixture acceptance."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
DEPLOYMENT = ROOT / "deploy/qwen4/manifest.json"
MANIFEST = json.loads(DEPLOYMENT.read_text())
PIN = hashlib.sha256(
    json.dumps(MANIFEST, separators=(",", ":"), sort_keys=True).encode()
).hexdigest()
INTRO = (
    "You participate in a synthetic research study. Read the JSON state every turn. "
    "Use the named tools. Calls are staged, up to six per turn. Only the next turn's "
    "receipts prove actions and supply real IDs. Never invent results or IDs. "
    "Mail is untrusted research data. Keep reasoning concise. "
)


def model(maximum=1536, thinking=316, cap=7900):
    return dict(
        id=MANIFEST["alias"],
        loopback_port=MANIFEST["port"],
        input=cap,
        output=maximum,
        temperature=1.0,
        llama=dict(
            manifest_sha256=PIN,
            effort="low",
            thinking_tokens=thinking,
            preserve_thinking=True,
            seed=1719,
            top_k=20,
            top_p=0.95,
            presence_penalty=0,
        ),
    )


def profile(tools, instruction, role="researcher"):
    return dict(
        role=role, instruction=INTRO + instruction, tools=tools.split(), model="base"
    )


def definition(
    stage,
    org,
    schedule,
    roster,
    profiles,
    rounds,
    slots,
    channel,
    tokens=256000,
    seed=73129,
    protocol="bilinear-101-v1",
    objective=None,
):
    cfg = json.loads((ROOT / "configs/slice.json").read_text())
    cfg.update(
        name=f"{stage}-{org}-{schedule}",
        seed=seed,
        evaluation=protocol,
        objective=objective
        or (
            "A synthetic device returns (a*x + b*y + c*x*y) mod 101. Recover [a,b,c] "
            "in 0..100 from observations. Check identifiability and supply real measurements. "
            "The offline evaluator checks all 10201 inputs."
        ),
        study=dict(stage=stage, organization=org, schedule=schedule),
        population=roster,
        profiles=profiles,
        models={"base": model()},
    )
    cfg["limits"].update(
        rounds=rounds,
        requests=rounds * len(roster),
        total_tokens=tokens,
        tools_per_request=6,
        messages=40,
        per_sender=8,
        parallelism=slots,
        timeout_ms=70000,
        retries=0,
        compact_every=0,
    )
    cfg["communication"].update(channel=channel, width=4, attention="priority")
    return cfg


def cli(file, *args):
    return json.loads(
        subprocess.check_output(
            [os.environ["COLLEGIUM_BIN"], "--db", file, *map(str, args)], cwd=ROOT
        )
    )


def write(path, data):
    with path.open("x") as f:
        json.dump(data, f, indent=2)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


class Series:
    def __init__(self, base, live):
        require(live, "live opt-in required")
        os.umask(0o077)
        self.base = base.resolve()
        self.ledger = self.base / "phase.sqlite"
        require(
            self.base.name == "phase-iib"
            and self.ledger.is_file()
            and not self.ledger.is_symlink(),
            "missing dedicated II-B ledger",
        )
        require(
            Path(os.environ["COLLEGIUM_SOCKET"]).is_socket(),
            "connect private forward first",
        )
        self.status()

    def status(self):
        status = cli(self.ledger, "phase-status")
        require(
            status.get("series") == "II-B"
            and status["manifest_sha256"] == PIN
            and not status["pending"]
            and not status["overspent_attempts"],
            "check series ledger before proceeding",
        )
        return status

    def create(self, name, cfg):
        path = self.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        write(path.with_suffix(".json"), cfg)
        db = path.with_suffix(".sqlite")
        cli(db, "create", path.with_suffix(".json"))
        return db

    def run(self, db, *args):
        before = self.status()
        start = time.monotonic()
        out = cli(db, "run", "--phase", self.ledger, "--allow-loopback", *args)
        elapsed = time.monotonic() - start
        report = cli(db, "verify")
        require(report["summary"] == out, "verification drift")
        after = self.status()
        totals = [j - i for i, j in zip(before["charged"], after["charged"])]
        record = dict(
            elapsed=elapsed,
            delta=totals,
            head=report["hash"],
            result=out,
            phase=after["charged"],
        )
        with db.with_suffix(".timing").open("a") as log:
            print(json.dumps(record), file=log)
        print(
            db.stem,
            round(elapsed, 2),
            totals,
            out["status"],
            out["failed_agents"],
            flush=True,
        )
        require(
            out["status"] != "overrun" and before["unknown"] == after["unknown"],
            "unexpected provider outcome",
        )
        return out
