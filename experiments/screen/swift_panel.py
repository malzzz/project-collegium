"""Locked arm definitions and offline boundary checks for II-C.0-E.2."""

from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3

from panel import DEPLOY, ROOT, definition
from controls import compact, digest, require, save, cli
from inkling_budget import OLD, PARENT, original, rows as prior
from diagnostics import events
from history_audit import verify, load
from reconstruct import check_history

PLAN_PATH = DEPLOY / "swift-inkling.json"
PLAN = json.loads(PLAN_PATH.read_text())
PIN = digest(compact(PLAN))
PROFILES = PLAN["profiles"]
ARMS = PLAN["openings"]
LIMITS = [112, 8_000_000, 320_000, 18_000_000]
WALL = 5_400_000
OCCUPANCY = 610_000
MARGIN = 120_000


def inherited(stage):
    return stage[0] in "HM"


def cohort(prefix):
    return [s for s in ARMS if s.startswith(prefix)]


def opening_cost(s, n):
    """All first grants must fit concurrently. The transaction still decides."""
    return (
        not any(
            s[k]
            for k in ("closed", "pending", "active", "unknown", "overspent_attempts")
        )
        and s["wall_ms"] + OCCUPANCY + MARGIN <= WALL
        and all(
            used + n * d <= cap
            for used, d, cap in zip(
                s["charged"], [1, 122880, 8192, OCCUPANCY], LIMITS, strict=True
            )
        )
    )


def fresh(stage):
    require(not inherited(stage), "stock prefix required")
    arm = ARMS[stage]
    cfg = definition(
        arm["backend"], None if stage.startswith("K") else arm["world"], registered=PLAN
    )
    cfg["name"] = stage
    cfg["study"]["stage"] = stage
    cfg["limits"].update(timeout_ms=600000)
    m = cfg["models"]["subject"]
    m.update(input=122880, output=8192)
    m["llama"].update(manifest_sha256=PIN, seed=arm["seed"])
    return cfg


def read(path):
    return json.loads(path.read_text())


def rows(base, key=None, stage=None):
    uri = (base / "phase.sqlite").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        require(
            db.execute("pragma user_version").fetchone()[0] == 6
            and digest(db.execute("select manifest from deployment").fetchone()[0])
            == PIN,
            "wrong campaign",
        )
        return {
            r["id"]: dict(r)
            for r in db.execute(
                "select * from entries where (? is null or backend=?) and (? is null or source=?) order by id",
                (key, key, stage, stage),
            )
        }


def research_db(base, stage):
    return base / "research" / f"{stage}.sqlite"


def history(base, parent, stage, ledger):
    db = research_db(base, stage)
    cfg = cli(db, "inspect", "config")
    hist = events(db)
    if inherited(stage):
        require(
            cfg == read(db.with_suffix(".json"))
            and hist[:141] == events(base / "exact.sqlite")[:141],
            "inherited prefix drift",
        )
        old = prior(parent, parent=True)
        counts, grants = check_history(
            hist, {**old, **ledger}, manifest=OLD, continuation=(cfg, PLAN)
        )
        require([g["entry"] for g in grants[:3]] == [4, 5, 6], "wrong parent grants")
        grants = grants[3:]
    else:
        require(read(db.with_suffix(".json")) == fresh(stage), "definition drift")
        counts, grants = check_history(hist, ledger, manifest=PLAN)
    require(
        not counts["omitted_turns"]
        and not counts["different_system_from_initial"]
        and [g["entry"] for g in grants] == list(ledger),
        "omitted history or bill",
    )
    for n, (i, r) in enumerate(ledger.items()):
        report = verify(r, load(base / "renders" / f"{i}.json.gz"), profiles=PROFILES)
        require(
            not any(v for k, v in report.items() if k.endswith("_missing")),
            f"render omission {i}",
        )
        if not n:
            require(
                r["body"] == (base / "planned" / stage).read_text()
                and r["digest"] == ARMS[stage]["sha256"],
                "unmatched opening",
            )
            if r["prompt"] is not None:
                require(
                    json.loads(r["metrics"])["timings"]["cache_n"] == 0, "warm opening"
                )
            if inherited(stage) and stage.startswith("H"):
                require(
                    report["token_sha256"] == PARENT["opening_tokens_sha256"],
                    "opening token drift",
                )
    return hist, grants


def lock(base):
    return dict(
        manifest=PIN,
        worker=digest((ROOT / "dist/worker.js").read_bytes()),
        binary=digest(Path(os.environ["COLLEGIUM_BIN"]).read_bytes()),
        original=digest((base / "source.sqlite").read_bytes()),
        heads={k: cli(research_db(base, k), "verify")["hash"] for k in ARMS},
    )


def prepare(base, parent):
    """No access to a provider. Require an exact preview for every prospective opening."""
    base.mkdir(mode=0o700)
    for d in ("research", "controls", "loads", "transport", "planned", "renders"):
        (base / d).mkdir()
    old = parent / "research/inkling-w660047.sqlite"
    require(not Path(str(old) + "-wal").exists(), "unsettled parent")
    src = base / "source.sqlite"
    shutil.copyfile(old, src)
    cli(src, "branch", base / "exact.sqlite", "--at", 141)
    boundary = original(base, parent)
    require(PLAN["parent"] == PARENT, "wrong archived cut")
    save(base / "boundary.json", boundary)
    ref = cli(base / "exact.sqlite", "inspect", "state")
    prefix = events(src)[:141]
    prior_wire = json.loads(prior(parent, parent=True)[7]["body"])
    equivalents = {}
    for stage, arm in ARMS.items():
        db = research_db(base, stage)
        path = db.with_suffix(".json")
        key = arm["backend"]
        if inherited(stage):
            cli(src, "branch", db, "--at", 141, "--stage", stage)
            state = cli(db, "inspect", "state")
            cfg = state.pop("config")
            require(
                state == {k: v for k, v in ref.items() if k != "config"}
                and events(db)[:141] == prefix,
                "branch state drift",
            )
            save(path, cfg)
        else:
            save(path, fresh(stage))
            cli(db, "create", path)
        history(base, parent, stage, {})
        raw = cli(db, "preview")[0]["body"]
        body = json.loads(raw)
        require(
            digest(raw) == arm["sha256"]
            and body["model"] == PROFILES[key]["alias"]
            and not body["cache_prompt"]
            and body["max_tokens"] == 8192
            and body["seed"] == arm["seed"]
            and body["chat_template_kwargs"] == {"reasoning_effort": arm["effort"]}
            and "reasoning_budget_tokens" not in body,
            f"opening mismatch {stage} {digest(raw)}",
        )
        if inherited(stage):
            require(
                body
                == dict(
                    prior_wire,
                    model=body["model"],
                    cache_prompt=False,
                    max_tokens=8192,
                    seed=arm["seed"],
                    chat_template_kwargs=body["chat_template_kwargs"],
                ),
                "historical messages changed",
            )
        elif stage.startswith("A"):
            require(str(arm["world"]) not in raw, "hidden seed disclosed")
        # Compare the actual serialization, changing only the two designated fields offline.
        canonical = raw.replace(body["model"], "SUBJECT").replace(
            '"seed":1721', '"seed":1719'
        )
        require(
            equivalents.setdefault(stage[0], canonical) == canonical,
            "wire inequivalence",
        )
        (base / "planned" / stage).write_text(raw)
    save(base / "planned/lock.json", lock(base))
    print("verified cold opening hashes", len(ARMS), PIN, flush=True)
