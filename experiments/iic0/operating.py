"""Held-out trajectories, starting requests and per-actor descriptive milestones."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from controls import compact, digest, require
from diagnostics import evaluate, events, group
from extended import build
from history_audit import load, verify
from meter import parse
from q6_report import read_provider
from treatments import ENCOURAGE


def repeated_fields(steps, rows):
    """Longest identical nonempty reasoning field on consecutive no-tool replies.

    Compare decoded fields locally. Do not export the text or any hashes of it.
    A failed request or a tool turn breaks the sequence.
    """
    previous = None
    span = []
    best = []
    for s in steps:
        if not s["success"] or not s["effects"].get("no_tool_turn"):
            previous = None
            span = []
            continue
        row = rows[s["entry"]]
        text, why = parse(row)
        if not why or why != previous:
            span = []
        previous = why
        if not why:
            continue
        span.append((s, text, row))
        if len(span) > len(best):
            best = span.copy()
    if len(best) < 2:
        return None
    return dict(
        attempts=len(best),
        start_turn=best[0][0]["turn"],
        end_turn=best[-1][0]["turn"],
        distinct_serialized_inputs=len({row["digest"] for _, _, row in best}),
        distinct_replies=len({row["reply"] for _, _, row in best}),
        distinct_visible_fields=len({text for _, text, _ in best}),
        repeated_field_bytes=json.loads(best[0][2]["metrics"])["reasoning_bytes"],
        logical=sum(s["cost"]["logical"] for s, _, _ in best),
        fresh=sum(s["cost"]["fresh"] for s, _, _ in best),
        output=sum(s["cost"]["output"] for s, _, _ in best),
        metered_ms=sum(s["cost"]["occupancy_ms"] for s, _, _ in best),
    )


def summarize(steps, buckets):
    resource = Counter()
    after = Counter()
    costs = Counter()
    moments = {}
    for s in steps:
        consumed = buckets[s["q"]]["budget.consumed"][0]
        resource.update(s["cost"])
        costs[consumed["fund"]] += consumed["spent"]
        if "full" in moments:
            after.update(s["effects"])
            after.update(s["cost"])
        for key, hit in (
            ("initial_evidence", s["actor_recoverable"] > 0),
            ("sufficient", s["actor_recoverable"] == 16),
            ("first_support", s["actor_supported"] > 0),
            ("full", s["actor_supported"] == 16),
            ("first_contact", s["effects"].get("message.published")),
        ):
            if hit and key not in moments:
                moments[key] = dict(
                    entry=s["entry"],
                    turn=s["turn"],
                    ms=s["ms"],
                    attempts=resource["attempts"],
                    logical=resource["logical"],
                    output=resource["output"],
                    fresh=resource["fresh"],
                )
    require(
        sum(costs.values()) == resource["logical"] + resource["output_charged"],
        "purse drift",
    )
    last = steps[-1]
    return dict(
        milestones=moments,
        turns=last["turn"],
        results=last["actor_supported"],
        identifiable=last["actor_recoverable"],
        costs=costs,
        attempts=len(steps),
        output=resource["output"],
        logical=resource["logical"],
        charged_output=resource["output_charged"],
        unknown=resource["unknown"],
        peak_prompt=max(s["cost"]["logical"] for s in steps),
        after_full={
            k: after[k]
            for k in (
                "attempts",
                "no_tool_turn",
                "output",
                "logical",
                "fresh",
                "trials",
                "repeated_trial",
                "programs",
                "programs_ok",
                "repeated_job",
                "repeated_successful_output",
                "filings",
                "new_evidence",
                "repeated_supported",
                "denied",
                "discarded",
                "memory.written",
                "agent.resting",
                "message.published",
            )
        }
        if "full" in moments
        else None,
    )


def normalized(name, body):
    opening = json.loads(body)
    system = opening["messages"][0]
    require(
        system["role"] == "system" and not opening["cache_prompt"],
        "initial request drift",
    )
    require(
        system["content"].count(ENCOURAGE) == int(name == "c2"),
        "wrong social condition",
    )
    system["content"] = system["content"].replace(ENCOURAGE, "")
    return digest(compact(opening))


def report(base):
    rows = read_provider(base)
    results = {}
    matched = {}
    latest = 0
    for name in ("s1", "s2-32", "s2-64", "c1", "c2"):
        db = base / "research" / (name + ".sqlite")
        if not db.exists():
            continue
        declared = build(name)
        require(
            declared == json.loads(db.with_suffix(".json").read_text()),
            "operating policy drift",
        )
        hist = events(db)
        ledger = group(hist)
        series = evaluate(db, rows)
        by_actor = defaultdict(list)
        for s in series["curve"]:
            if s["dispatched"]:
                by_actor[s["actor"]].append(s)
        opening = {}
        actors = {}
        for person in declared["population"]:
            actor = person["id"]
            steps = by_actor[actor]
            info = summarize(steps, ledger)
            info["repeated_reasoning_field"] = repeated_fields(steps, rows)
            require(
                all(
                    s["worker"] == declared["study"]["calibration"]["workers"][actor]
                    and s["history"] == "M0"
                    for s in steps
                ),
                "agent placement drift",
            )
            first = rows[steps[0]["entry"]]
            require(
                first["id"] > latest and str(declared["seed"]) not in first["body"],
                "order or seed mismatch",
            )
            archive = load(base / "renders" / f"{first['id']}.json.gz")
            verify(first, archive)
            identity = normalized(name, first["body"])
            condition = (name[0], actor)
            require(
                matched.setdefault(condition, identity) == identity, "unmatched opening"
            )
            opening[actor] = dict(
                entry=first["id"],
                sha256=first["digest"],
                matched=identity,
                token_ids=digest(compact(archive["tokens"])),
                cache=json.loads(first["metrics"])["timings"]["cache_n"],
            )
            actors[actor] = info
        latest = max(s["entry"] for steps in by_actor.values() for s in steps)
        b = series["summary"]
        require(
            sum(v["output"] for v in actors.values()) == b["resource"]["output"],
            "actor total drift",
        )
        results[name] = dict(
            world=declared["seed"],
            config=b["config_hash"],
            head=b["head"],
            first=opening,
            actors=actors,
            support=b["unique_submission_support"],
            contact=b["first_contact"],
            status=b["status"],
        )
    require(not {"s2-32", "s2-64"} <= results.keys(), "two secondary horizons")
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    print(json.dumps(report(p.parse_args().base.resolve()), sort_keys=True, indent=2))
