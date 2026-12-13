"""Offline E.2 metering, service corroboration and suffix-only telemetry checks."""

from collections import Counter
from contextlib import closing
import gzip
import json
import re
import sqlite3

from swift_panel import (
    PLAN,
    PIN,
    PROFILES,
    ARMS,
    LIMITS,
    WALL,
    MARGIN,
    OCCUPANCY,
    PARENT,
    inherited,
    cohort,
    opening_cost,
    read,
    research_db,
)
from controls import require, cli, digest, compact
from diagnostics import cost, events, wire_calls
from campaign import projection, readback
from inkling_budget import same_sampler, KEYS
from inkling_native import classify, tasks
from meter import parse
from service_audit import server


def replay_grants(ledger, sessions, start, end):
    """Reprice every overlapping grant without relying on final phase totals."""
    spent = Counter()
    by_arm = Counter()
    prior = []
    receipts = []
    for i, r in ledger.items():
        s = sessions[r["session"]]
        stage = r["source"]
        spec = ARMS[stage]
        k = r["backend"]
        profile = PROFILES[k]
        now = r["started"]
        ord_ = by_arm[stage]
        body = json.loads(r["body"])
        require(
            i == PARENT["last_ledger_id"] + len(prior) + 1
            and k == spec["backend"] == s["backend"]
            and s["gpu"] == profile["gpu_index"]
            and r["worker"] == 0
            and start <= s["started"] <= now <= r["ended"] <= s["ended"] <= end
            and (not prior or now >= prior[-1]["started"])
            and now - start + OCCUPANCY + MARGIN <= WALL
            and not r["overrun"],
            "grant identity, worker or timing",
        )
        require(
            ord_ < spec["attempts"]
            and r["ticket"] == f"q{ord_ + (4 if inherited(stage) else 1)}"
            and (ord_ or r["digest"] == spec["sha256"])
            and r["deadline"] == OCCUPANCY
            and r["maximum"] == 8192
            and 0 < r["measured"] <= 122880
            and body["seed"] == spec["seed"]
            and body["chat_template_kwargs"] == dict(reasoning_effort=spec["effort"])
            and not any(k in body for k in ("reasoning_budget_tokens", "stop"))
            and all(
                body[k] == v
                for k, v in profile["server_defaults"].items()
                if k != "n_predict"
            ),
            "arm policy",
        )
        active = [x for x in prior if x["ended"] > now]
        require(
            len(active) < 4
            and all(sessions[x["session"]]["gpu"] != s["gpu"] for x in active),
            "physical concurrency",
        )
        n = 8192
        booked = [len(prior) + 1, r["measured"], n, OCCUPANCY]
        for x in prior:
            known = x["ended"] <= now and x["prompt"] is not None
            out = x["completion"] if known else x["maximum"]
            booked[1] += x["measured"]
            booked[2] += out
            booked[3] += max(1, x["ended"] - x["started"]) if known else x["deadline"]
            if x["source"] == stage:
                n += out
        require(
            n <= spec["output"]
            and all(v <= lim for v, lim in zip(booked, LIMITS, strict=True)),
            "reservation exceeds ceiling",
        )
        receipts.append(
            dict(
                entry=i,
                stage=stage,
                grant=r["ticket"],
                session=r["session"],
                gpu=s["gpu"],
                start_ms=now - start,
                end_ms=r["ended"] - start,
                active=len(active) + 1,
                world_reserved=n,
                input_reserved=booked[1],
                output_reserved=booked[2],
                ms_reserved=booked[3],
            )
        )
        by_arm[stage] += 1
        spent.update(cost(r))
        prior.append(r)
    return receipts, spent, by_arm


def account(base, ledger):
    seal = read(base / "seal.json")
    file = base / "phase.sqlite"
    require(
        seal == cli(file, "phase-status")
        and seal["closed"]
        and seal["series"] == PLAN["series"]
        and seal["limits"] == LIMITS
        and seal["manifest_sha256"] == PIN
        and not any(seal[k] for k in ("pending", "active", "overspent_attempts")),
        "invalid campaign closure",
    )
    with closing(sqlite3.connect(file.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        require(
            db.execute("pragma integrity_check").fetchone()[0] == "ok",
            "ledger integrity",
        )
        start = db.execute("select started from origin").fetchone()[0]
        end = db.execute("select ended from closure").fetchone()[0]
        sessions = {s["id"]: s for s in db.execute("select * from sessions")}
    folder = base / "loads/comparison"
    stop = read(folder / "end.json")
    require(
        start <= read(folder / "plan.json")["at"] <= stop["at"] <= end
        and end - start == seal["wall_ms"] <= WALL
        and set(stop["results"]) == set(PROFILES)
        and all(stop["results"].values())
        and not stop["inspection"]
        and not list((base / "transport").glob("*.sock")),
        "release or clock",
    )
    book, charged, counts = replay_grants(ledger, sessions, start, end)
    gates = {}
    for group in "KAHM":
        path = base / "controls" / f"gate-{group}.json"
        if not path.exists():
            break
        gate = read(path)
        gates[group] = gate
        require(
            gate["allow"] == opening_cost(gate["meter"], len(cohort(group)))
            and all(bool(counts[k]) == gate["allow"] for k in cohort(group)),
            "panel gate drift",
        )
        require(
            all(
                r["ended"] <= gate["at"]
                if "KAHM".index(r["source"][0]) < "KAHM".index(group)
                else r["started"] >= gate["at"]
                for r in ledger.values()
            ),
            "stages overlapped",
        )
    for a, v in seal["stages"].items():
        require(v["used"] == counts[a] and v["cap"] == ARMS[a]["attempts"], "arm tally")
    require(
        seal["charged"]
        == [
            len(ledger),
            charged["logical"],
            charged["output_charged"],
            charged["occupancy_ms"],
        ]
        and seal["observed"]
        == [
            len(ledger) - charged["unknown"],
            charged["reported_input"],
            charged["output"],
        ],
        "closure tally",
    )
    return book, dict(
        seal=seal,
        total=dict(charged),
        peak=max(r["active"] for r in book),
        origin_ms=start,
        closure_ms=end,
        checkpoints=read(base / "planned/lock.json"),
        gates={
            k: dict(
                allow=g["allow"], at_ms=g["at"] - start, charged=g["meter"]["charged"]
            )
            for k, g in gates.items()
        },
    )


def service(base, ledger):
    rows, hardware = server(base, ledger, profiles=PROFILES)
    out = {}
    folder = base / "loads/comparison"
    for h in hardware:
        key = h["model"]
        c = read(base / "controls" / (key + ".json"))
        p = c["placement"]
        require(
            p["gpu"] == h["gpu"]
            and p["weight_mib"] == h["weights_mib"]
            and p["cpu_mib"] == h["mapped_mib"]
            and not read(folder / (key + ".final"))["counters"][
                "spec_decode_num_draft_tokens_total"
            ],
            "placement or drafts",
        )
        with gzip.open(folder / (key + ".log.gz"), "rb") as f:
            sampled, stops = tasks(f)
        with gzip.open(folder / (key + ".log.gz"), "rb") as f:
            splits = Counter(
                int(m[1])
                for line in f
                if (
                    m := re.search(
                        rb"sched_graph_realloc: graph reallocation: .*?splits = (\d+)",
                        line,
                    )
                )
            )
        h.update(
            pp_splits=p["graph_splits"][0],
            tg_splits=p["graph_splits"][1],
            peak_reallocation_splits=max(splits, default=None),
            reallocations=sum(splits.values()),
        )
        group = [r for r in rows if r["model"] == key]
        allowed = {s["task"] for s in group}
        require(
            set(sampled) <= allowed and set(stops) <= allowed, "orphan sampled task"
        )
        for item in group:
            i = item["entry"]
            task = item["task"]
            record = ledger[i]
            body = json.loads(record["body"])
            slot = base / "controls" / f"slot-{i}.json"
            item["sampled_slot"] = slot.exists()
            if slot.exists():
                live = read(slot)
                require(
                    live["task"] == task
                    and live["backend"] == key
                    and same_sampler(
                        live["params"], dict({k: body[k] for k in KEYS}, n_predict=8192)
                    ),
                    "slot drift",
                )
            text, _ = parse(record, profiles=PROFILES)
            calls, broken = wire_calls(record["reply"])
            if record["completion"] is None:
                out[i] = dict(
                    entry=i,
                    stage=record["source"],
                    task=task,
                    status="unknown",
                    blocks=[],
                )
                continue
            record_native = classify(
                sampled[task],
                stops[task],
                c["markers"],
                record,
                item["finish"],
                len(calls),
                broken,
                len(text),
            )
            thought = [
                b for b in record_native["blocks"] if b["kind"] == "content_thinking"
            ]
            seq = sampled[task]
            segments = [
                tuple(t for _, t in seq[b["marker"] : b["marker"] + b["interior"]])
                for b in thought
            ]
            out[i] = dict(
                entry=i,
                stage=record["source"],
                task=task,
                thinking_blocks=len(thought),
                duplicate_thinking_blocks=len(segments) - len(set(segments)),
                **record_native,
            )
    return rows, hardware, out


def reconcile(base, ledger, panel, final):
    """Check every projected generation and hash every observation before release."""
    expected = {}
    seen = set()
    for arm in sorted({r["source"] for r in ledger.values()}):
        hist = events(research_db(base, arm))
        for span in projection.project(hist, PLAN, panel=panel):
            key = span["traceId"], span["spanId"]
            require(key not in expected, "duplicate span")
            expected[key] = digest(compact(span))
            fields = {x["key"]: x["value"]["stringValue"] for x in span["attributes"]}
            m = "langfuse.observation.metadata."
            require(
                fields["langfuse.environment"] == PLAN["environment"]
                and not (
                    {"langfuse.observation.input", "langfuse.observation.output"}
                    & set(fields)
                )
                and fields[m + "stage"] == arm
                and fields[m + "backend"] == ARMS[arm]["backend"],
                "telemetry attribution",
            )
            if inherited(arm):
                require(
                    fields[m + "parent_head"] == PARENT["head"]
                    and int(fields.get(m + "seq", 142)) > 141
                    and fields[m + "inherited_alias"] == PROFILES["stock0"]["alias"],
                    "historical telemetry",
                )
            if fields["langfuse.observation.type"] != "generation":
                continue
            i = int(fields[m + "entry"])
            r = ledger[i]
            profile = PROFILES[r["backend"]]
            usage = json.loads(fields.get("langfuse.observation.usage_details", "{}"))
            require(
                i not in seen
                and r["source"] == arm
                and fields[m + "weight_sha256"] == profile["shards"][0]["sha256"]
                and fields[m + "quant"] == "IQ4_NL"
                and fields["langfuse.observation.model.name"] == profile["alias"]
                and fields[m + "native_terminal"] == panel[str(i)]["native_terminal"]
                and (usage.get("input"), usage.get("output"))
                == (r["prompt"], r["completion"]),
                "generation drift",
            )
            seen.add(i)
    require(seen == set(ledger), "missing telemetry")
    if final:
        return readback(
            base,
            expected,
            dict(count=len(ledger), observed=read(base / "seal.json")["observed"]),
        )
    return dict(expected=len(expected), generations=len(ledger))
