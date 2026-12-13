"""Independent offline replay of pre-admission commitments for the whole v4 panel."""

from collections import Counter, defaultdict
from contextlib import closing
import json
import sqlite3

from panel import PROFILES, TRIALS, PIN, ENVIRONMENT, MANIFEST
from controls import require, compact, digest, cli
from evidence import data, audit_render, history, initial
from diagnostics import cost
from campaign import projection, readback, hash_chain

LIMITS = (360, 12000000, 800000, 21600000)
WALL = 10800000
STAGES = dict.fromkeys(TRIALS, 18) | {"direct": 2, "check": 4}


def validate(rows, sessions, start, end):
    """At each dispatch: price all outstanding calls at their full reservations."""
    prior = []
    peak = 0
    counts = Counter()
    maximum = [0] * 4
    for idx, r in rows.items():
        k, a = r["backend"], r["source"]
        m = PROFILES[k]
        now = r["started"]
        session = sessions[r["session"]]
        require(
            idx == len(prior) + 1
            and r["worker"] == 0
            and session["gpu"] == m["gpu_index"]
            and session["backend"] == k
            and start
            <= session["started"]
            <= now
            <= r["ended"]
            <= session["ended"]
            <= end,
            "session boundary",
        )
        require(
            r["deadline"] == m["deadline_ms"] <= 240000
            and now - start + r["deadline"] + 30000 <= WALL,
            "time admission",
        )
        require(
            0 < r["maximum"] <= 4096
            and r["measured"] + r["maximum"] <= m["slot_tokens"]
            and (a not in TRIALS or r["maximum"] == 4096),
            "window or output authorization",
        )
        counts[k, a] += 1
        require(counts[k, a] <= STAGES.get(a, 0), "extra study attempt")
        pending = [p for p in prior if p["ended"] > now]
        peak = max(peak, len(pending) + 1)
        require(
            peak <= 4
            and all(
                p["backend"] != k
                and PROFILES[p["backend"]]["gpu_index"] != m["gpu_index"]
                for p in pending
            ),
            "slot overlap",
        )
        inputs, outputs, ms = r["measured"], r["maximum"], r["deadline"]
        local = world = outputs
        occupied = ms
        for old in prior:
            known = old["ended"] <= now and old["completion"] is not None
            o = old["completion"] if known else old["maximum"]
            t = max(1, old["ended"] - old["started"]) if known else old["deadline"]
            inputs += old["measured"]
            outputs += o
            ms += t
            if old["backend"] == k:
                local += o
                occupied += t
                if old["source"] == a:
                    world += o
        booked = (idx, inputs, outputs, ms)
        maximum = list(map(max, maximum, booked))
        require(
            all(x <= y for x, y in zip(booked, LIMITS, strict=True)),
            "cumulative reservation",
        )
        require(
            local <= 135000
            and occupied <= 3600000
            and (a not in TRIALS or world <= 40000),
            "model or trajectory reservation",
        )
        prior.append(r)
    return dict(peak=peak, maximum_booked=maximum)


def project(spans, expected, seen, rows):
    for s in spans:
        key = s["traceId"], s["spanId"]
        require(key not in expected, "duplicate observation")
        expected[key] = digest(compact(s))
        fields = {a["key"]: a["value"]["stringValue"] for a in s["attributes"]}
        require(
            fields["langfuse.environment"] == ENVIRONMENT
            and "langfuse.observation.input" not in fields
            and "langfuse.observation.output" not in fields,
            "private content risk",
        )
        if fields["langfuse.observation.type"] == "generation":
            prefix = "langfuse.observation.metadata."
            idx = int(fields[prefix + "entry"])
            require(idx not in seen, "duplicate generation")
            seen.add(idx)
            r = rows[idx]
            m = PROFILES[r["backend"]]
            usage = json.loads(fields.get("langfuse.observation.usage_details", "{}"))
            require(
                fields[prefix + "backend"] == r["backend"]
                and fields[prefix + "weights_revision"] == m["weights_revision"]
                and fields[prefix + "quant"] == m["quant"]
                and fields["langfuse.observation.model.name"] == m["alias"]
                and usage.get("input") == r["prompt"]
                and usage.get("output") == r["completion"],
                "trace grant drift",
            )


def reconcile(base, final=False):
    rows = data(base)
    ledger = base / "phase.sqlite"
    with closing(
        sqlite3.connect(ledger.resolve().as_uri() + "?mode=ro", uri=True)
    ) as db:
        require(
            db.execute("pragma integrity_check").fetchone()[0] == "ok",
            "ledger integrity",
        )
        db.row_factory = sqlite3.Row
        sessions = {
            s["id"]: dict(s) for s in db.execute("select * from sessions order by id")
        }
        origin = db.execute("select started from origin").fetchone()[0]
        sealed = db.execute("select ended from closure").fetchone()
    status = cli(ledger, "phase-status")
    require(
        not status["active"]
        and not status["pending"]
        and not status["overspent_attempts"]
        and status["manifest_sha256"] == PIN
        and (not final or sealed),
        "not quiescent",
    )
    end = sealed[0] if sealed else origin + status["wall_ms"]
    require(end - origin <= WALL, "elapsed ceiling")
    summary = validate(rows, sessions, origin, end)
    bills = defaultdict(Counter)
    expected = {}
    traced = set()
    project(projection.direct(ledger, MANIFEST), expected, traced, rows)
    grants = {}
    appearances = Counter()
    verified = {}
    openings = {}
    preview = json.loads((base / "planned/lock.json").read_text())
    for db in sorted((base / "research").glob("*.sqlite")):
        hist, audit, charges = history(db, rows)
        require(hash_chain(db) == hist[-1]["hash"], "chain drift")
        verified[db.stem] = hist[-1]["hash"]
        project(projection.project(hist, MANIFEST), expected, traced, rows)
        appearances.update(audit)
        if "-w" in db.stem and charges:
            first = rows[charges[0]["entry"]]
            require(
                initial(json.loads(first["body"])) == preview["opening"],
                "unmatched opening",
            )
            openings[first["id"]] = db.stem
        for q in charges:
            i = q["entry"]
            require(i not in grants and q["retry"] in (0, 1), "grant replay")
            grants[i] = dict(run=db.stem, **q)
    require(
        traced == set(rows)
        and set(grants) == {i for i, r in rows.items() if r["source"] != "direct"},
        "untraced or unaudited grants",
    )
    renders = []
    for i, row in rows.items():
        k = row["backend"]
        costs = cost(row)
        for owner in (k, "campaign"):
            bills[owner].update(costs)
        check = audit_render(base, row)
        renders.append(dict(model=k, trial=row["source"], **check))
        if i in openings:
            require(not costs.get("cached"), "warm initial grant")
            openings[i] = dict(
                name=openings[i],
                entry=i,
                tokens=row["measured"],
                render=check["render_sha256"],
                ids=check["token_sha256"],
            )
    c = bills["campaign"]
    charged = [c[x] for x in ("attempts", "logical", "output_charged", "occupancy_ms")]
    observed = [len(rows) - c["unknown"], c["reported_input"], c["output"]]
    require(
        status["charged"] == charged
        and status["observed"] == observed
        and status["limits"] == list(LIMITS),
        "bill disagreement",
    )
    summary.update(
        started=origin,
        elapsed_ms=end - origin if sealed else None,
        closed=bool(sealed),
        charged=charged,
        observed=observed,
        limits=LIMITS,
        bills=dict(bills),
        histories=verified,
        checks=appearances,
        expected_spans=len(expected),
        openings=list(openings.values()),
        runtime=preview,
    )
    if final:
        summary["readback"] = readback(
            base, expected, dict(count=len(rows), observed=observed)
        )
    return summary, renders, list(grants.values())
