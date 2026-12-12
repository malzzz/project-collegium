"""Record missing operator evidence from a verified interval. No ledger changes.

Use only after the broker has closed expired reservations and before resuming.
Wall duration of the interrupted client and per-request timing remain unknown.
"""

import argparse
import json
import os
import re
from pathlib import Path

from controls import LEDGER, compact, digest, require, save
from execute import recovered_prefix
from meter import read, validate_limits


def record(base, name, session, prior, post, checkpoint):
    require(re.fullmatch("[a-z0-9-]+", name), "unexpected name")
    db = base / "research" / (name + ".sqlite")
    head = recovered_prefix(db, base / LEDGER)
    require(head == checkpoint, "owner progressed")
    rows, sessions, sealed = read(base / LEDGER)
    require(
        not sealed and session == max(sessions) and sessions[session]["ended"],
        "wrong interval",
    )
    selected = [r for r in rows.values() if r["session"] == session]
    require(
        selected and all(r["source"] != "direct" for r in selected),
        "no research grants",
    )
    valid = validate_limits(rows, sessions)
    prior_data = json.loads(prior.read_text())
    baseline = (
        prior_data.get("before") if prior.suffix == ".opening" else prior_data["after"]
    )
    charged = (
        prior_data["previous"] if prior.suffix == ".opening" else prior_data["current"]
    )
    require(charged[0] + 1 == selected[0]["id"], "nonadjacent prior counters")
    workers = sorted({str(r["worker"]) for r in selected})
    after = json.loads(post.read_text())
    require(
        all(
            after[w]["requests_deferred"] == after[w]["requests_processing"] == 0
            for w in workers
        ),
        "non-idle snapshot",
    )
    missing = [r["id"] for r in selected if r["status"] == "lost"]
    receipt = dict(
        origin="reconstructed_from_opening"
        if prior.suffix == ".opening"
        else "adjacent_counter_snapshots",
        recovery_head=head,
        session=session,
        unknown=missing,
        prior_sha256=digest(prior.read_bytes()),
        post_sha256=digest(post.read_bytes()),
        before={k: baseline[k] for k in workers},
        after={k: after[k] for k in workers},
        previous=charged,
        current=valid["charged"],
        wall_ms=None,
        verify_ms=None,
        db_bytes=None,
        active_ms=sessions[session]["ended"] - sessions[session]["started"],
    )
    save(base / "research" / f"{name}.{session}.interruption", receipt)
    return receipt


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("name")
    p.add_argument("session", type=int)
    p.add_argument("prior", type=Path)
    p.add_argument("post", type=Path)
    p.add_argument("checkpoint")
    a = p.parse_args()
    os.umask(0o077)
    result = record(a.base.resolve(), a.name, a.session, a.prior, a.post, a.checkpoint)
    print(compact({k: v for k, v in result.items() if k not in ("before", "after")}))
