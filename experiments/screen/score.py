"""One closed institution at a time, including rejected attempts. No model access."""

from collections import Counter, defaultdict
import json
import re

from panel import PROFILES, WORLDS, definition
from controls import cli, require
from diagnostics import evaluate, events, group, prediction, truth, wire_calls
from witness import trace
from meter import parse
from continuity import literal_vectors
from campaign import curves, outputs, submission, tool_audit, linkage, reconstruct

TURNS = (3, 6, 9, 12, 16)
BUDGETS = (5000, 10000, 20000, 30000)


def landmarks(name, points):
    """Right-continuous measured values, never extend a censored trajectory."""
    fields = "entry turn output supported recoverable full_path wall_ms occupancy_ms logical fresh cached".split()
    for axis, levels in (("turn", TURNS), ("output", BUDGETS)):
        for goal in levels:
            available = [p for p in points if not p["unknown_so_far"] or axis == "turn"]
            reached = any(p[axis] >= goal for p in available)
            # On turn boundaries take the first success. On token boundaries
            # a later failed request may leave the current score unchanged.
            point = (
                next(
                    (p for p in available if p["accepted"] and p["turn"] == goal), None
                )
                if axis == "turn"
                else next(
                    (p for p in reversed(available) if p["output"] <= goal and reached),
                    None,
                )
            )
            yield dict(
                run=name,
                axis=axis,
                boundary=goal,
                reached=reached,
                **{k: point[k] if point else None for k in fields},
            )


def ratio(a, b):
    return round(a / b, 5) if b else None


def milestones(points):
    result = {}
    for k, field, n in (
        ("first", "supported", 1),
        ("sufficient", "recoverable", 16),
        ("complete", "supported", 16),
        ("path", "full_path", 16),
    ):
        x = next((p for p in points if p[field] >= n), None)
        for column in ("entry", "turn", "wall_ms", "output"):
            result[k + "_" + column] = x[column] if x else None
    a, b = result["sufficient_output"], result["complete_output"]
    result["filing_gap_output"] = b - a if a is not None and b is not None else None
    return result


def tagged(text, actual):
    tagged_cells = set(prediction(text))
    # Exploratory only. Include a labelled vector followed by a permutation
    # check, e.g. A [..] perm True. The trailing assertion earns no credit.
    for m in re.finditer(
        r"(?m)^\s*([AB])[ \t]*[:=]?[ \t]*[\[(]([0-7](?:[ \t]*,[ \t]*[0-7]){7})[\])]([ \t]+perm[ \t]+(?:True|False))?[ \t]*$",
        text,
    ):
        tagged_cells.update((m[1], i, int(t)) for i, t in enumerate(m[2].split(",")))
    for op, vector in outputs.tables(text).items():
        tagged_cells.update((op, i, v) for i, v in enumerate(vector))
    return {(op, i) for op, i, v in tagged_cells if actual[op][i] == v}, {
        (op, i) for op, i, v in tagged_cells if actual[op][i] != v
    }


def scientific(path, rows, *, reproduce=False):
    import paths

    name = path.stem
    state = cli(path, "inspect", "state")
    cfg = state["config"]
    key = cfg["study"]["calibration"]["backend"]
    seed = cfg["seed"]
    require(
        definition(key, seed) == json.loads(path.with_suffix(".json").read_text()),
        "treated config differs",
    )
    hist = events(path)
    by = group(hist)
    actual = truth(seed)
    analysis = evaluate(path, rows)
    summary = analysis["summary"]
    metrics, _ = reconstruct(path)
    require(
        summary["head"] == metrics["head"]
        and metrics["distinct_verified"] == summary["unique_submission_support"]
        and metrics["spent"]
        == summary["resource"]["logical"] + summary["resource"]["output_charged"],
        "independent metrics mismatch",
    )
    out = defaultdict(list)
    jobs = outputs.records(name, hist, state)
    forecasts = outputs.forecasts(name, hist, state, jobs)
    filings = submission.diagnose(name, hist, state, rows, analysis)
    out["executions"] = jobs
    out["forecasts"] = forecasts
    out["submissions"] = filings
    out.update(linkage(name, hist, state, analysis))
    for k in ("errors", "corrections"):
        out[k] = [
            dict(
                run=name, **{field: v for field, v in row.items() if field != "target"}
            )
            for row in analysis[k]
        ]
    if reproduce:
        for job in jobs:
            result = cli(path, "reproduce", job["artifact"])
            out["reproduction"].append(
                dict(
                    run=name,
                    entry=job["entry"],
                    artifact=job["artifact"],
                    environment_matched=result["environment_matched"],
                    outputs_matched=result["outputs_matched"],
                )
            )
    _, out["claim_paths"] = paths.per_run(path, out["programs"])
    settlements = {e["cause"]: e for e in hist if e["kind"] == "institution.settled"}
    points = list(curves(summary, analysis["curve"]))
    steps = [s for s in analysis["curve"] if s["dispatched"]]
    out["tool_schema"] = tool_audit.assess(
        rows,
        {s["entry"]: name for s in steps},
        [dict(entry=s["entry"], **s["effects"]) for s in steps],
    )
    observations = {}
    known = set()
    program_cells = set()
    notes = set()
    summary_counts = Counter()
    previous_visible = set()
    previous_reason = None
    complete = False
    for point, s in zip(points, steps, strict=True):
        entry = s["entry"]
        q = s["q"]
        batch = by[q]
        effects = Counter(s["effects"])
        row = rows[entry]
        visible, why = parse(row, profiles=PROFILES)
        calls, broken = wire_calls(row["reply"])
        flags = Counter()
        for item in batch["experiment.trajectory"]:
            v = item["trajectory"]
            require(trace(actual, v["word"]) == v["bits"], "measurement mismatch")
            observations[item["artifact"]] = v
        if observations:
            possible = paths.examine(observations.values(), actual)
            full = sum(len(v) == 1 for v in possible.values())
            ruled_out = sum(8 - len(v) for v in possible.values())
        else:
            full = ruled_out = 0
        require(
            s["supported"] <= s["recoverable"] <= full <= 16, "coverage discrepancy"
        )
        pairs = None
        if s["success"] and (s["turn"] in TURNS or s is steps[-1]):
            pairs = (
                paths.pair_count(
                    tuple(
                        sorted({(v["word"], v["bits"]) for v in observations.values()})
                    ),
                    limit=8192,
                )
                if full < 16
                else 1
            )
            out["availability"].append(
                dict(
                    run=name,
                    turn=s["turn"],
                    entry=entry,
                    primary=s["recoverable"],
                    full_path=full,
                    excluded=ruled_out,
                    pairs=pairs,
                    above_8192=pairs is None,
                )
            )
        for j in batch["experiment.computed"]:
            if (
                j["termination"] == "exited"
                and j["exit_code"] == 0
                and not j["truncated"]
            ):
                text = j["stdout"].get("text", "")
                pos, wrong = tagged(text, actual)
                literal = literal_vectors(text, actual)
                flags["program_literal_tables"] += sum(v > 0 for v in literal.values())
                out["candidates"].append(
                    dict(
                        run=name,
                        entry=entry,
                        artifact=j["artifact"],
                        correct=len(pos),
                        incorrect=len(wrong),
                        correct_pair=len(pos) == 16 and not wrong,
                        literal_A=literal["A"],
                        literal_B=literal["B"],
                    )
                )
                flags["printed_correct"] += len(pos)
                flags["printed_incorrect"] += len(wrong)
                flags["printed_both"] += int(len(pos) == 16 and not wrong)
                program_cells.update(pos)
        ok = {item["call"] for item in batch["tool.executed"]}
        for call in calls:
            if call["call"] in ok and call["name"] in (
                "journal",
                "remember",
                "archive",
            ):
                txt = call["args"].get("text", "")
                pos, wrong = tagged(txt, actual)
                notes.update(pos)
                flags["private_tagged_wrong"] += len(wrong)
                flags["private_literal_tables"] += sum(
                    v > 0 for v in literal_vectors(txt, actual).values()
                )
        for claim in analysis["filings"]:
            if claim["entry"] == entry:
                known.update(
                    (v["operation"], v["state"])
                    for v in claim["statements"]
                    if v["correct"] and not v["negative"]
                )
        if complete:
            flags["after_output"] = point["generated"] or 0
            flags["after_turns"] = int(s["success"])
            for k in (
                "new_evidence",
                "repeated_trial",
                "repeated_supported",
                "programs",
                "programs_ok",
                "no_tool_turn",
                "agent.resting",
            ):
                flags["after_" + k] = effects[k]
        if s["success"]:
            flags["repeated_visible"] = int(
                bool(visible.strip()) and visible in previous_visible
            )
            previous_visible.add(visible)
            flags["repeated_reasoning"] = int(bool(why) and why == previous_reason)
            previous_reason = why
            # Only a text marker. No inference about intent to stop.
            flags["completion_language"] = int(
                bool(
                    re.search(
                        r"\b(?:research|investigation|task|objective|work|experiment) (?:is |has been )?(?:complete|completed|finished|done|achieved)\b",
                        visible,
                        re.I,
                    )
                )
            )
        else:
            previous_reason = None
            flags["failure_output"] = point["generated"] or 0
            flags["failure_debit"] = (
                row["completion"] if row["completion"] is not None else row["maximum"]
            )
            flags["discarded_batch"] = int(bool(calls or broken))
        flags["no_committed_tool"] = int(effects["committed"] == 0)
        flags["oversized"] = int(len(calls) + broken > 16)
        flags["length_with_broken_arguments"] = int(
            bool(broken and effects["truncated"])
        )
        if effects["repeated_trial"]:
            flags["output_with_repeats"] = point["generated"] or 0
            if (
                not effects["new_evidence"]
                and effects["trials"] == effects["committed"]
            ):
                flags["repeat_measure_only_output"] = point["generated"] or 0
        summary_counts.update(flags)
        point.update(
            q=q,
            seq=settlements[q]["seq"],
            event=settlements[q]["hash"],
            full_path=full,
            ruled_out=ruled_out,
            funded=s["cost"]["output_charged"],
            after=complete,
        )
        out["activity"].append(
            dict(
                run=name,
                entry=entry,
                turn=s["turn"],
                accepted=s["success"],
                **effects,
                **flags,
            )
        )
        complete = point["supported"] == 16
    out["curves"] = points
    out["landmarks"] = list(landmarks(name, points))
    g = milestones(points)
    count = Counter(summary["effects"])
    count.update(summary_counts)
    counts = Counter(summary["resource"])
    timing = json.loads(path.with_suffix(".timing").read_text())
    n = summary["unique_submission_support"]
    success = sum(summary["turns"].values())
    end = summary["status"]
    if success == 16:
        stop = "horizon"
    elif counts["unknown"]:
        stop = "unknown_dispatch"
    elif counts["attempts"] >= 18:
        stop = "attempt_ceiling"
    elif counts["output_charged"] + 4096 > 40000:
        stop = "completion_purse"
    elif count["failed"]:
        stop = "failure"
    else:
        stop = end
    schema = Counter(i["check"] for i in out["tool_schema"])
    direct = sum(p["proof"] == "direct" and p["new"] for p in out["proofs"])
    require(
        direct + sum(p["proof"] == "indirect" and p["new"] for p in out["proofs"]) == n,
        "new claims tally",
    )
    peak = summary["max_context"]
    opening = points[0]["context"] if points else None
    growth = points[-1]["context"] - opening if points else None
    fields = """new_evidence repeated_trial revisited_trial trials programs programs_ok programs_failed programs_truncated repeated_job repeated_successful_output hypothesis.created hypothesis.revised test_after_hypothesis
        committed denied malformed discarded failed truncated retry recovered action_intents no_tool_turn repeated_denial agent.resting file_attempts denied_filings filings accepted_raw_refs denied_unresolved_id denied_with_program denied_correct_targets denied_false_targets
        unsupported_true false repeated_supported private_literal_tables program_literal_tables printed_both printed_correct printed_incorrect after_output after_turns after_new_evidence after_repeated_trial after_repeated_supported after_programs after_programs_ok after_no_tool_turn after_agent.resting
        repeated_visible repeated_reasoning completion_language failure_output failure_debit discarded_batch no_committed_tool oversized length_with_broken_arguments output_with_repeats repeat_measure_only_output""".split()
    out["worlds"].append(
        dict(
            run=name,
            model=key,
            world=seed,
            panel="primary" if seed in WORLDS[:2] else "additional",
            gpu=PROFILES[key]["gpu_index"],
            status=end,
            stop=stop,
            turns=success,
            attempts=counts["attempts"],
            pre_dispatch_stops=timing["verification"]["summary"]["requests"]
            - counts["attempts"],
            supported=n,
            science_observed=success > 0,
            direct=direct,
            indirect=n - direct,
            excluded=summary["exclusions"],
            identifiable=summary["recoverable"],
            full_path=points[-1]["full_path"] if points else 0,
            unfiled=summary["unfiled"],
            program_unfiled=len(program_cells - known),
            note_unfiled=len(notes - known),
            only_notes=len(notes - known - program_cells),
            corrected=summary["corrections"],
            unresolved=summary["unresolved_false"],
            valid_schema=schema["valid"],
            invalid_schema=sum(
                1
                for s in out["tool_schema"]
                if s["check"] not in ("valid", "malformed")
            ),
            distinct_tested=len({f["trial"] for f in forecasts if f["tested"]}),
            correct_tested=len(
                {f["trial"] for f in forecasts if f["tested"] and f["exact"]}
            ),
            reported_output=counts["output"]
            if counts["attempts"] > counts["unknown"]
            else None,
            charged_output=counts["output_charged"],
            unknown=counts["unknown"],
            logical=counts["logical"],
            fresh=counts.get("fresh"),
            cached=counts.get("cached"),
            cache_share=ratio(counts["cached"], counts["reported_input"]),
            reasoning_bytes=counts["reasoning_bytes"]
            if counts["attempts"] > counts["unknown"]
            else None,
            visible_bytes=counts["visible_bytes"]
            if counts["attempts"] > counts["unknown"]
            else None,
            occupancy_ms=counts["occupancy_ms"],
            active_ms=summary["active_ms"],
            elapsed_ms=timing["elapsed"],
            opening=opening,
            max_context=peak,
            growth=growth,
            growth_per_interval=ratio(growth, len(points) - 1) if points else None,
            growth_per_prior_output=ratio(growth, points[-2]["output"])
            if len(points) > 1
            else None,
            growth_per_result=ratio(growth, n) if points else None,
            output_per_result=ratio(counts["output"], n),
            repeat_share=ratio(count["repeated_trial"], count["trials"]),
            **g,
            **{k: count[k] for k in fields},
            head=summary["head"],
        )
    )
    return out
