"""Rebuild the matched allowance comparison from committed grants and original SSE."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing
from q6 import CASES
from series import cli, require


def wire_calls(reply):
    fragments = {}
    for line in reply.splitlines():
        if not line.startswith("data: {"):
            continue
        for c in json.loads(line[6:])["choices"]:
            for tool in c["delta"].get("tool_calls", []):
                record = fragments.setdefault(tool["index"], ["", "", ""])
                record[0] = tool.get("id") or record[0]
                f = tool["function"]
                record[1] += f.get("name", "")
                record[2] += f.get("arguments", "")
    calls = []
    invalid = 0
    for cid, name, raw in fragments.values():
        try:
            args = json.loads(raw)
        except json.JSONDecodeError:
            invalid += 1
            continue
        if not cid or not name or not isinstance(args, dict):
            invalid += 1
        else:
            calls.append(dict(call=cid, name=name, args=args))
    return calls, invalid


def events(path):
    verified = cli(path, "verify")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = [
            {**dict(row), "data": json.loads(row["data"])}
            for row in db.execute("SELECT * FROM event ORDER BY seq")
        ]
    require(
        len(rows) == verified["verified"] and rows[-1]["hash"] == verified["hash"],
        "verification drift",
    )
    return rows


def read_provider(base):
    with closing(
        sqlite3.connect(
            (base / "phase.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        db.row_factory = sqlite3.Row
        return {
            r["id"]: dict(r) for r in db.execute("SELECT * FROM entries ORDER BY id")
        }


def compare(base):
    parent = events(base / "q6/prefix.sqlite")
    phase = read_provider(base)
    bodies = {}
    output = []
    for name, (cap, mode) in CASES.items():
        db = base / "q6" / (name + ".sqlite")
        if not db.exists() or not db.with_suffix(".timing").is_file():
            continue
        history = events(db)
        require(history[: len(parent)] == parent, "different author history")
        segment = history[len(parent) :]
        scores = cli(db, "evaluate")
        by_id = {r["id"]: r for r in scores["claims"]}
        rows = []
        seen = set()
        effects = set()
        for e in segment:
            if e["kind"] != "provider.dispatch":
                continue
            d = e["data"]
            q = e["cause"]
            actor = e["actor"]
            row = phase[d["entry"]]
            require(
                row["body"] == d["body"]
                and row["source"] == "Q6"
                and row["ticket"] == q,
                "cross-store mismatch",
            )
            raw = json.loads(row["body"])
            allowed = raw.pop("max_tokens")
            normalized = hashlib.sha256(
                json.dumps(raw, sort_keys=True, ensure_ascii=False).encode()
            ).hexdigest()
            if actor not in seen:
                require(allowed == cap, "assignment drift")
                require(
                    bodies.setdefault(actor, normalized) == normalized,
                    "non-allowance payload variation",
                )
            trail = [a for a in segment if a["cause"] == q]
            metrics = json.loads(row["metrics"])
            calls, malformed = wire_calls(row["reply"])
            committed = [a["data"] for a in trail if a["kind"] == "tool.executed"]
            staged = [a["data"] for a in trail if a["kind"] == "tool.staged"]
            failed = any(a["kind"] == "attempt.failed" for a in trail)
            if failed:
                require(not committed, "salvage detected")
            else:
                require(calls == staged and malformed == 0, "staging mismatch")
            count = 0
            # Observable progress proxies only. Text volume never counts as evidence.
            for a in trail:
                k, v = a["kind"], a["data"]
                if k == "experiment.measured":
                    m = v["measurement"]
                    effect = ("probe", m["x"], m["y"])
                elif k == "budget.transferred":
                    effect = (k, v["from"], v["target"])
                elif k == "message.published" and v["kind"] == "objective":
                    effect = ("direction", v["to"])
                elif k == "claim.reviewed":
                    effect = ("verification", v["claim"])
                elif k == "claim.proposed" and by_id[v["id"]]["exact"]:
                    effect = ("exact", tuple(v["content"]["coeff"]))
                else:
                    continue
                if effect not in effects:
                    count += 1
                    effects.add(effect)
            rows.append(
                dict(
                    actor=actor,
                    ticket=q,
                    entry=row["id"],
                    retry=actor in seen,
                    allowance=allowed,
                    input=row["prompt"],
                    output=row["completion"],
                    context_free=12288 - row["measured"] - allowed,
                    elapsed_ms=round(metrics["elapsed_us"] / 1000, 1),
                    finish=metrics["finish"],
                    failed=failed,
                    reasoning_bytes=metrics["reasoning_bytes"],
                    visible_bytes=metrics["visible_bytes"],
                    complete_calls=len(calls),
                    malformed=malformed,
                    committed=len(committed),
                    denials=sum(a["kind"] == "tool.denied" for a in trail),
                    discarded=(len(calls) + malformed) if failed else 0,
                    effects=count,
                )
            )
            seen.add(actor)
        if not rows:
            continue
        require(len(seen) == 3, "missing treatment role")
        effects_count = len(effects)
        tokens = sum(r["output"] for r in rows)
        summary = dict(
            name=name,
            mode=mode,
            attempts=len(rows),
            length=sum(r["finish"] == "length" for r in rows),
            failed=sum(r["failed"] for r in rows),
            successful_retries=sum(r["retry"] and not r["failed"] for r in rows),
            malformed=sum(r["malformed"] for r in rows),
            discarded=sum(r["discarded"] for r in rows),
            committed=sum(r["committed"] for r in rows),
            effects=effects_count,
            output=tokens,
            input=sum(r["input"] for r in rows),
            output_per_effect=round(tokens / effects_count, 2)
            if effects_count
            else None,
            reviewed=scores["verified"] + scores["refuted"],
            verified=scores["verified"],
            wall_s=round(
                sum(
                    json.loads(line)["elapsed"]
                    for line in db.with_suffix(".timing").read_text().splitlines()
                ),
                3,
            ),
            observations=rows,
        )
        output.append(summary)
    return dict(
        parent_head=parent[-1]["hash"], serialized_minus_max=bodies, conditions=output
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    print(json.dumps(compare(p.parse_args().base), indent=2))
