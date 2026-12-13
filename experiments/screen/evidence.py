"""Offline verification shared with the opt-in operator. Never make a provider call."""

import json
import sqlite3
from contextlib import closing

from panel import MANIFEST, PROFILES, PIN
from controls import compact, digest, require
from diagnostics import events, group
from history_audit import verify, load
from meter import parse
from reconstruct import check_history


def data(base, key=None):
    with closing(
        sqlite3.connect(
            (base / "phase.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        db.row_factory = sqlite3.Row
        require(
            db.execute("pragma user_version").fetchone()[0] == 4
            and digest(db.execute("select manifest from deployment").fetchone()[0])
            == PIN,
            "wrong campaign",
        )
        return {
            r["id"]: dict(r)
            for r in db.execute(
                "select * from entries where (? is null or backend=?) order by id",
                (key, key),
            )
        }


def audit_render(base, row):
    parse(row, profiles=PROFILES)
    artifact = load(base / "renders" / f"{row['id']}.json.gz")
    result = verify(row, artifact, profiles=PROFILES)
    require(
        not any(v for k, v in result.items() if k.endswith("_missing")),
        f"missing history on {row['id']}",
    )
    return result


def initial(body):
    return digest(compact([body["messages"], body["tools"]]))


def receipt(hist):
    by = group(hist)
    attempts = [e["cause"] for e in hist if e["kind"] == "agent.response"]
    if len(attempts) != 2:
        return False
    first, second = (by[q] for q in attempts)
    if len(first["experiment.measured"]) != 1 or len(second["tool.executed"]) != 1:
        return False
    measurement = first["experiment.measured"][0]["measurement"]
    action = second["tool.staged"][0]
    return (
        len(first["tool.staged"]) == len(second["tool.staged"]) == 1
        and measurement["x"] == 13
        and measurement["y"] == 7
        and action["name"] == "journal"
        and action["args"]["kind"] == "note"
        and action["args"]["text"].strip() == str(measurement["value"])
    )


def history(db, rows):
    hist = events(db)
    result, grants = check_history(hist, rows, manifest=MANIFEST)
    require(
        not result["omitted_turns"] and not result["different_system_from_initial"],
        "history drift",
    )
    return hist, result, grants
