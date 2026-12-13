"""Matched history experiment. Compare first projections and six-turn segments.

Keep the distinction between having an ID, access to the artifact and an actual
raw result in context. No attempt to grade prose or to reconstruct hidden beliefs.
"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from controls import compact, digest, require
from diagnostics import evaluate, events, group, recoverable, truth, wire_calls
from fork_history import ORDER
from history_audit import content, load, verify
from meter import parse
from q6_report import read_provider


def states(messages):
    for i, m in enumerate(messages):
        if m["role"] != "user":
            continue
        try:
            item = json.loads(content(m))
        except ValueError:
            continue
        if (
            isinstance(item, dict)
            and {"receipts", "agent", "turn", "workspace"} <= item.keys()
        ):
            yield i, item


def literal_vectors(text, world):
    # Count copies of the exact eight destinations. This does not assert that
    # a copy has the correct label, or that the model read or trusted it.
    return {
        op: len(
            re.findall(
                r"(?<!\d)" + r"\s*,\s*".join(map(str, world[op])) + r"(?!\d)", text
            )
        )
        for op in ("A", "B")
    }


def compare_openings(openings, turns, records):
    """Check all fields of a solo first opening. No additional mail on this cut."""
    full = openings["M0"]
    require(openings["M5"] == full, "changed disabled-recall opening")
    pre = full["messages"]
    offsets = list(states(pre))
    require(
        [m["turn"] for _, m in offsets] == list(range(turns + 1))
        and offsets[-1][0] == len(pre) - 1,
        "incomplete source history",
    )
    take = lambda n: pre[:1] + pre[offsets[-1 - n][0] :]
    for mode, n in (("M1", 3), ("M2", 8)):
        require(openings[mode] == dict(full, messages=take(n)), "changed recent suffix")
    short = openings["M3"]
    wire = short["messages"]
    require(
        len(wire) == 3
        and wire[::2] == take(0)
        and "Recent personal journal:" in content(wire[1])
        and short == dict(full, messages=wire),
        "extract changed current state",
    )
    if records:
        wire4 = openings["M4"]["messages"]
        require(
            wire4[:3] == wire
            and len(wire4) - 3 == min(4, records)
            and openings["M4"] == dict(short, messages=wire4)
            and all(json.loads(content(m))["scope"] == "personal" for m in wire4[3:]),
            "memory is not an exact addition",
        )
    if "parent" in openings:
        require(
            openings["parent"] == dict(full, cache_prompt=True),
            "parent changed more than cache policy",
        )
    return digest(compact(pre[-1]))


def available(messages, measurements):
    explicit = set()
    retrieved = set()
    failed = set()
    journal = set()
    ws = set()
    for _, s in states(messages):
        ws.update(v["id"] for v in s["workspace"])
        for item in s["receipts"]:
            if not item["ok"]:
                continue
            result = item["result"]
            if item["tool"] == "trajectory" and result["artifact"] in measurements:
                key = result["artifact"]
                require(
                    result["trajectory"] == measurements[key],
                    "trajectory receipt drift",
                )
                explicit.add(key)
            if item["tool"] == "retrieve" and result["id"] in measurements:
                key = result["id"]
                require(
                    result["content"] == measurements[key], "historical retrieval drift"
                )
                retrieved.add(key)
            if item["tool"] == "compute" and result["exit_code"] != 0:
                failed.add(result["artifact"])
            if item["tool"] == "journal":
                journal.add(result["id"])
    visible = explicit | retrieved
    return visible, dict(
        source_receipts=len(explicit),
        previously_retrieved=len(retrieved),
        visible_by_receipt=len(visible),
        workspace_handles=len(ws.intersection(measurements)),
        handles_without_receipt=len(ws.intersection(measurements) - visible),
        earlier_failed_executions=len(failed),
        journal_receipts=len(journal),
        identifiable_from_receipts=len(
            recoverable({k: measurements[k] for k in visible}, True)
        ),
    )


def locations(messages, key):
    """All observed carriers for a recovered ID, with no inferred attribution."""
    sources = set()
    indexed = dict(states(messages))
    for i, m in enumerate(messages):
        if i in indexed:
            state = indexed[i]
            if any(a["id"] == key for a in state["workspace"]):
                sources.add("workspace")
            if key in compact(state["receipts"]):
                sources.add("receipt")
            continue
        if key in content(m):
            if m["role"] == "user":
                sources.add(
                    "extract"
                    if "Recent personal journal:" in content(m)
                    else "injection"
                )
            else:
                sources.add(m["role"])
        if key in (m.get("reasoning_content") or ""):
            sources.add("prior_reasoning")
        if key in compact(m.get("tool_calls", [])):
            sources.add("prior_tool")
    return sorted(sources)


def score_segment(base, path, raw, rows, prefix, cut, opening):
    seq = len(prefix)
    by = group(raw)
    turns = cut["turns"]
    analysis = evaluate(path, rows)
    measured = {
        e["data"]["artifact"]: e["data"]["trajectory"]
        for e in prefix
        if e["kind"] == "experiment.trajectory"
    }
    choices = json.loads(opening["body"])
    actual = load(base / "renders" / f"{opening['id']}.json.gz")
    verify(opening, actual)
    prompt = actual["prompt"]
    visible, data = available(choices["messages"], measured)
    words = {v["word"] for v in measured.values()}
    remaining = {k: v for k, v in measured.items() if k not in visible}
    historical = {e["data"]["id"] for e in prefix if e["kind"] == "artifact.created"}
    data.update(
        first_entry=opening["id"],
        input_tokens=opening["measured"],
        archived_word_ids_literal=sum(k in prompt for k in measured),
        opening_cache=json.loads(opening["metrics"])["timings"]["cache_n"],
        prompt_sha256=digest(prompt),
        literal_copies=literal_vectors(prompt, truth(analysis["summary"]["seed"])),
    )
    curve = [r for r in analysis["curve"] if r["dispatched"]]
    earlier = {
        e["data"]["entry"] for e in raw[:seq] if e["kind"] == "provider.dispatch"
    }
    before = [r for r in curve if r["entry"] in earlier]
    post = [r for r in curve if r["entry"] not in earlier]
    require(
        before[-1]["turn"] == turns and post[0]["entry"] == opening["id"], "changed cut"
    )
    costs = Counter()
    use = Counter()
    observe = set()
    recoveries = []
    timings = Counter()
    previous = before[-1]
    for r in post:
        b = by[r["q"]]
        row = rows[r["entry"]]
        messages = json.loads(row["body"])["messages"]
        t = json.loads(row["metrics"]).get("timings") or {}
        timings.update(prefill=t.get("prompt_ms", 0), decode=t.get("predicted_ms", 0))
        costs.update(r["cost"])
        use.update(r["effects"])
        if b["artifact.retrieved"]:
            rendered = load(base / "renders" / f"{r['entry']}.json.gz")
            verify(row, rendered)
        for item in b["artifact.retrieved"]:
            k = item["id"]
            use["old_retrieved"] += int(k in historical)
            use["omitted_raw_retrieved"] += int(k in remaining)
            if k in historical:
                recoveries.append(
                    dict(
                        entry=r["entry"],
                        artifact=k,
                        raw_trajectory=k in measured,
                        omitted_receipt=k in remaining,
                        locations=locations(messages, k),
                        id_in_template=k in rendered["prompt"],
                    )
                )
        for item in b["experiment.trajectory"]:
            use["repeat_of_prefix"] += int(item["trajectory"]["word"] in words)
        for item in b["discovery.proposed"]:
            ids = set(item["content"]["evidence"])
            use["old_cited"] += len(historical & ids)
            use["omitted_raw_cited"] += len(remaining.keys() & ids)
        use["recall_denied"] += sum(t["tool"] == "recall" for t in b["tool.denied"])
        use["successful_turns"] += int(r["success"])
        visible_now, _ = available(messages, measured)
        if row["prompt"] is not None:
            observe.update(visible_now - visible)
        previous = r
        if previous["turn"] >= turns + 6:
            break
    return dict(
        **data,
        through_entry=previous["entry"],
        support_before=before[-1]["supported"],
        support_after=previous["supported"],
        reintroduced_omitted_raw=len(observe),
        retrieval_routes=recoveries,
        observed_prefill_ms=round(timings["prefill"], 3),
        observed_decode_ms=round(timings["decode"], 3),
        attempts=costs["attempts"],
        logical=costs["logical"],
        fresh=costs["fresh"],
        output=costs["output"],
        unknown=costs["unknown"],
        occupancy_ms=costs["occupancy_ms"],
        **{
            k: use[k]
            for k in (
                "successful_turns",
                "no_tool_turn",
                "trials",
                "repeated_trial",
                "repeat_of_prefix",
                "old_retrieved",
                "omitted_raw_retrieved",
                "old_cited",
                "omitted_raw_cited",
                "memory.retrieved",
                "memory.exposed",
                "recall_denied",
                "programs",
                "programs_failed",
                "filings",
                "denied_filings",
                "repeated_supported",
                "false",
                "correction",
                "question.opened",
                "hypothesis.revised",
                "investigation.abandoned",
            )
        },
    )


def report(base):
    folder = base / "research"
    cut = json.loads((folder / "memo.cuts").read_text())
    rows = read_provider(base)
    parent = folder / (cut["parent"] + ".sqlite")
    initial = events(parent)
    prefix = initial[: cut["sequence"]]
    records = cut["memory_records"]
    require(
        prefix[-1]["hash"] == cut["head"]
        and prefix[-1]["data"]["quiescent"]
        and prefix[-1]["data"]["digest"] == cut["digest"]
        and sum(e["kind"] == "memory.written" for e in prefix) == records,
        "changed memory cut",
    )
    modes = [m for m in ORDER if m != "M4" or records]
    require(["memo-" + m.lower() for m in modes] == cut["order"], "order drift")
    bodies = {}
    results = {}
    dispatches = {}
    last = 0
    for mode in ["parent", *modes]:
        path = (
            parent
            if mode == "parent"
            else folder / ("memo-" + mode.lower() + ".sqlite")
        )
        raw = initial if path == parent else events(path)
        tail = raw[len(prefix) :]
        require(
            raw[: len(prefix)] == prefix
            and (mode == "parent" or tail[0]["data"]["parent_head"] == cut["head"]),
            "changed prefix",
        )
        grants = [e["data"] for e in tail if e["kind"] == "provider.dispatch"]
        if mode == "parent" and not grants:
            continue
        first = rows[grants[0]["entry"]]
        require(
            first["id"] > last and grants[0]["body"] == first["body"],
            "unmatched first entry",
        )
        last = grants[-1]["entry"]
        bodies[mode] = json.loads(first["body"])
        dispatches[mode] = [g["entry"] for g in grants]
        results[mode] = score_segment(base, path, raw, rows, prefix, cut, first)
    current = compare_openings(bodies, cut["turns"], records)
    paired = []
    for i, j in zip(dispatches["M0"], dispatches["M5"], strict=False):
        x, y = rows[i], rows[j]
        both = x["prompt"] is not None and y["prompt"] is not None
        paired.append(
            dict(
                full=i,
                disabled=j,
                identical_input=x["body"] == y["body"],
                identical_assistant=(
                    parse(x) == parse(y)
                    and wire_calls(x["reply"]) == wire_calls(y["reply"])
                )
                if both
                else None,
            )
        )
    return dict(
        cut=cut,
        common_state=current,
        paired_observations=paired,
        records=Counter(
            e["kind"]
            for e in prefix
            if e["kind"]
            in (
                "experiment.trajectory",
                "hypothesis.created",
                "hypothesis.revised",
                "question.opened",
                "investigation.abandoned",
                "memory.written",
                "experiment.computed",
                "discovery.proposed",
            )
        ),
        arms=results,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    print(json.dumps(report(p.parse_args().base.resolve()), indent=2))
