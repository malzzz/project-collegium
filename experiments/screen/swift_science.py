"""Scientific scoring by settlement. Neither arithmetic nor acceptance implies filing."""

from collections import Counter
import ast
import json
import math
import re

from swift_panel import ARMS, PROFILES, inherited, prior, research_db, read, history
from campaign import outputs, linkage, hash_chain, reconstruct, submission, tool_audit
from controls import cli, require, digest, compact
from diagnostics import evaluate, group, wire_calls, truth, recoverable
from history_audit import content
from meter import parse
from score import tagged, ratio
from witness import trace
from continuity import literal_vectors

TURNS = (3, 6, 9, 12, 16)
BUDGETS = (5000, 10000, 15000, 20000, 30000, 40000)


def landmarks(stage, points):
    """Plateaux end at the observed endpoint. No projected later credits."""
    for axis, targets in (("turn", TURNS), ("output", BUDGETS)):
        for target in targets:
            valid = [p for p in points if p[axis] is not None]
            reached = bool(valid) and valid[-1][axis] >= target
            selected = None
            if reached:
                if axis == "turn":
                    selected = next(
                        p for p in valid if p["turn"] == target and p["accepted"]
                    )
                else:
                    selected = next(
                        (p for p in reversed(valid) if p["output"] <= target), None
                    )
            columns = "entry turn output acquired complete_path supported thinking logical fresh occupancy_ms wall_ms".split()
            yield dict(
                stage=stage,
                axis=axis,
                target=target,
                reached=reached,
                **{k: selected[k] if selected else None for k in columns},
            )


def measurements(batch, actual, observations):
    """Use each distinct reset word once. Full-path uniqueness is supplementary."""
    import paths

    old = len(observations)
    for item in batch["experiment.trajectory"]:
        v = item["trajectory"]
        require(
            trace(actual, v["word"]) == v["bits"],
            "device disagrees with independent simulation",
        )
        observations[v["word"]] = v
    items = tuple(sorted((w, v["bits"]) for w, v in observations.items()))
    if not items:
        return dict(
            distinct=0,
            novel=0,
            acquired=0,
            complete_path=0,
            pairs=None,
            above_8192=True,
        )
    possible = paths.examine(observations.values(), actual)
    identifiable = recoverable(observations, True)
    full = {k for k, v in possible.items() if len(v) == 1}
    require(identifiable <= full, "certificate discrepancy")
    pairs = 1 if len(full) == 16 else paths.pair_count(items)
    return dict(
        distinct=len(items),
        novel=len(items) - old,
        acquired=len(identifiable),
        complete_path=len(full),
        pairs=pairs,
        above_8192=pairs is None,
    )


def design(hist, steps, tables, name):
    """One row per grant with measurements, including the original batch order.

    A first complete cycle or a first direct triple at a coordinate is one
    descriptive witness. A shorter or overlapping trial can also be useful.
    """
    by = group(hist)
    words = []
    complete = set()
    additions = {}
    for s in steps:
        block = [r["trajectory"]["word"] for r in by[s["q"]]["experiment.trajectory"]]
        if not block:
            continue
        obs = Counter()
        for word in block:
            suffix = word.lstrip("T")
            x = len(word) - len(suffix)
            info = set()
            if x >= 7:
                info.add("cycle")
            if suffix:
                obs["composite"] += int(len(suffix.rstrip("T")) >= 2)
                if suffix[1:3] == "TT":
                    info.add((suffix[0], x % 8))
                    obs["triples"] += 1
            else:
                obs["ticks_only"] += 1
            obs["witness"] += int(bool(info - complete))
            obs["repeats"] += int(word in words)
            complete.update(info)
            words.append(word)
        if not s["new"]:
            continue
        additions[s["entry"]] = obs["witness"]
        tables["measurements"].append(
            dict(
                stage=name,
                entry=s["entry"],
                turn=s["turn"],
                trials=len(block),
                operations=sum(map(len, block)),
                tick_only=obs["ticks_only"],
                composite=obs["composite"],
                direct_triples=obs["triples"],
                first_witnesses=obs["witness"],
                repeated=obs["repeats"],
                ordered_digest=digest(compact(words)),
                distinct=len(set(words)),
                after_identified=s["recoverable"],
            )
        )
    return additions


def prediction_checks(hist, steps, name, tables):
    """Distinguish a model-implied test from an explicit prospective forecast.

    Freeze each earlier complete pair of filings and the cycle seen before
    that settlement. Only later grants can supply an observation to check.
    """
    by = group(hist)
    sequence = {
        e["cause"]: e["seq"] for e in hist if e["kind"] == "institution.settled"
    }
    prior = set()
    coordinate = set()
    cycle = None
    maps = {}
    filed = {}
    for step in steps:
        q = step["q"]
        bucket = by[q]
        for d in bucket["experiment.trajectory"]:
            word = d["trajectory"]["word"]
            bits = d["trajectory"]["bits"]
            tail = word.lstrip("T")
            x = len(word) - len(tail)
            source = (tail[:1], x % 8) if tail[1:3] == "TT" else None
            if len(filed) == 2 and step["new"]:
                # A consequence of recorded tables, never an extra claim.
                expected = trace(dict(sensor=cycle, **maps), word)
                tables["later_tests"].append(
                    dict(
                        stage=name,
                        entry=step["entry"],
                        settlement=sequence[q],
                        a_filed=filed["A"],
                        b_filed=filed["B"],
                        artifact=d["artifact"],
                        operations=len(word),
                        composite=(word.count("A") + word.count("B") >= 2),
                        exact_repeat=word in prior,
                        new_direct=bool(source and source not in coordinate),
                        matches_filed=expected == bits,
                    )
                )
            prior.add(word)
            if source:
                coordinate.add(source)
            if x >= 7:
                cycle = list(map(int, bits[:8]))
        if not cycle:
            continue
        for d in bucket["discovery.proposed"]:
            claim = d["content"]
            if claim["kind"] == "map" and -1 not in claim["targets"]:
                maps[claim["operation"]] = claim["targets"]
                filed[claim["operation"]] = sequence[q]


def supplemental(text, actual, observed):
    """Exploratory check for labelled maps, attested triple rows and lookup output.

    Treat printed data as bounded literals only. No inference from a bare vector
    or from a program's source code. This never changes scientific support.
    """
    sensor = actual["sensor"] * 2
    triples = [tuple(sensor[i : i + 3]) for i in range(8)]
    lookup = {t: i for i, t in enumerate(triples)}
    strings = {"".join(map(str, t)): i for i, t in enumerate(triples)}
    positive = set()
    wrong = set()
    checks = Counter()
    op = None
    for line in text.splitlines():
        if len(line) > 256:
            continue
        listing = re.fullmatch(
            r"([AB]) is perm: (?:True|False) \[([0-7](?:, *[0-7]){7})\]", line
        )
        if listing:
            label = listing[1]
            for i, digit in enumerate(listing[2].split(",")):
                (positive if actual[label][i] == int(digit) else wrong).add((label, i))
            checks["permutation_vector"] += 1
            continue
        if line in ("A:", "B:"):
            op = line[0]
            continue
        m = re.fullmatch(r"([AB])\s*[:=]?\s*(\{[0-7:, ]{46,64}\})(?: .*)?", line)
        t = re.fullmatch(
            r"(T{0,7})([AB])T{2,} -> \(([0-7]), [0-9]+, '([01]{3})', \(([01]), ([01]), ([01])\), ([0-7]), '([01]{4,65})'\)",
            line,
        )
        try:
            if m:
                table = ast.literal_eval(m[2])
                if (
                    set(table) == set(range(8))
                    and line.count(":") == 8
                    and all(type(x) == int and 0 <= x <= 7 for x in table.values())
                ):
                    for i, v in table.items():
                        (positive if actual[m[1]][i] == v else wrong).add((m[1], i))
                    checks["dictionary"] += 1
            elif t and t[2] == op:
                i, z = int(t[3]), int(t[8])
                word = line.split(" ", 1)[0]
                if (
                    len(t[1]) == i
                    and observed.get(word) == t[9]
                    and t[9][i + 1 : i + 4] == t[4] == "".join(t.groups()[4:7])
                ):
                    checks["trace_rows"] += 1
                    (positive if strings[t[4]] == z == actual[op][i] else wrong).add(
                        (op, i)
                    )
            elif re.fullmatch(r"\[[(0-7, )]+\]", line):
                if ast.literal_eval(line) == triples:
                    checks["cycle_lookup"] += 1
            elif match := re.search(r"(\{[()0-7,: ']+\})$", line):
                data = ast.literal_eval(match[1])
                if data in (lookup, strings):
                    checks["cycle_lookup"] += 1
        except (ValueError, SyntaxError, TypeError):
            continue
    return positive, wrong, checks


def annotated(text, observed, actual):
    """Second observed row format. Score printed destinations and audit warnings separately."""
    totals = Counter()
    good = set()
    bad = set()
    for line in text.splitlines():
        m = re.fullmatch(
            r"([AB])\(([0-7])\): word=([ABT]{1,64}) bits=([01]{4,65}) triple=\(([01]), ([01]), ([01])\) -> ([0-7])",
            line,
        )
        if m:
            op, i, w, b = m[1], int(m[2]), m[3], m[4]
            t = "".join(m.groups()[4:7])
            z = int(m[8])
            if (
                w == "T" * i + op + "TT"
                and observed.get(w) == b
                and b[i + 1 : i + 4] == t
            ):
                totals["rows"] += 1
                target = (actual["sensor"] * 2)[z : z + 3]
                (
                    good
                    if z == actual[op][i] and t == "".join(map(str, target))
                    else bad
                ).add((op, i))
        if "mismatch" in line.lower():
            w = re.search(r"word ([ABT]{1,64})$", line)
            digits = re.findall(r"\d+", line)
            if w and w[1] in observed and len(digits) == 3 and len(digits[0]) == 1:
                i = int(digits[0])
                if 0 < i <= len(w[1]) - len(w[1].lstrip("T")):
                    totals["prefix_warnings"] += 1
                    if (
                        digits[1]
                        == digits[2]
                        == observed[w[1]][i]
                        == str(actual["sensor"][i % 8])
                    ):
                        totals["equal_warnings"] += 1
    return good, bad, totals


def cycles(text, actual):
    """Check an auxiliary printed cycle decomposition and order, independently."""
    counts = Counter()
    for op in "AB":
        records = re.findall(
            r"^" + op + r" cycles?: (\[[(0-7, )]{1,100}\])$", text, re.M
        )
        orders = re.findall(r"^" + op + r" order: ([0-9]{1,4})$", text, re.M)
        if len(records) != 1:
            continue
        counts["cycle_lists"] += 1
        try:
            groups = ast.literal_eval(records[0])
            if not all(isinstance(g, tuple) and len(g) > 0 for g in groups):
                continue
            if sorted(j for g in groups for j in g) != list(range(8)):
                continue
            if not all(
                actual[op][j] == g[(i + 1) % len(g)]
                for g in groups
                for i, j in enumerate(g)
            ):
                continue
            counts["valid_cycles"] += 1
            counts["valid_orders"] += int(
                len(orders) == 1 and math.lcm(*map(len, groups)) == int(orders[0])
            )
        except (ValueError, SyntaxError, TypeError):
            continue
    return {k: counts[k] for k in ("cycle_lists", "valid_cycles", "valid_orders")}


def opening_method(script, stdout, actual, observed):
    """Exploratory source classification on committed Swift opening programs only.

    A permutation check, a codec round trip and an observed path are different
    tests. Count only explicit literal data and the two observed print forms.
    """
    tree = ast.parse(script)
    literals = set()
    verified = set()
    roundtrips = set()
    for op in "AB":
        literal = ast.dump(ast.parse(str(actual[op]), mode="eval").body)
        check = ast.dump(
            ast.parse(f"triple_to_state[triple({op}[x])] == {op}[x]", mode="eval").body
        )
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Assign)
                and any(isinstance(v, ast.Name) and v.id == op for v in node.targets)
                and ast.dump(node.value) == literal
            ):
                literals.add(op)
            if isinstance(node, ast.Compare) and ast.dump(node) == check:
                roundtrips.add(op)
    for line in stdout.splitlines():
        if (
            not line.startswith(("A ", "B "))
            or "triple=" not in line
            or "-> state" not in line
        ):
            continue
        nums = re.findall(r"\d+", line)
        if len(nums) != 6 or any(len(s) != 1 or int(s) > 7 for s in nums):
            continue
        op = line[0]
        x = int(nums[0])
        bits = observed.get("T" * x + op + "TT", "")
        if (
            bits
            and bits[-3:] == "".join(nums[1:4])
            and int(nums[4]) == int(nums[5]) == actual[op][x]
        ):
            verified.add((op, x))
    return dict(
        correct_literal_tables=len(literals),
        matching_printed_probe_rows=len(verified),
        roundtrip_expressions=len(roundtrips),
    )


def outputs_and_trials(db, hist, state, result, rows, tables, reproduce):
    import paths

    name = db.stem
    jobs = outputs.records(name, hist, state)
    tables["forecasts"].extend(outputs.forecasts(name, hist, state, jobs))
    tables["submissions"].extend(submission.diagnose(name, hist, state, rows, result))
    for k, v in linkage(name, hist, state, result).items():
        tables[k].extend(v)
    for k in ("errors", "corrections"):
        tables[k].extend(
            dict(run=name, **{f: v for f, v in e.items() if f != "target"})
            for e in result[k]
        )
    _, filings = paths.per_run(db, tables["calculations"])
    tables["statements"].extend(filings)
    if inherited(name):
        # Regrade only the listed pre-cut witnesses. No additional artifact may enter.
        source = {
            e["data"]["artifact"]: e["data"]["trajectory"]
            for e in hist
            if e["kind"] == "experiment.trajectory" and e["seq"] <= 141
        }
        for e in hist:
            if e["kind"] != "discovery.proposed" or e["seq"] <= 141:
                continue
            d = e["data"]
            cited = d["content"]["evidence"]
            traces = [source[k] for k in cited if k in source]
            subset = submission.labels(
                d["content"], truth(state["config"]["seed"]), traces
            )
            tables["prior_proof"].append(
                dict(
                    stage=name,
                    event=e["seq"],
                    claim=d["id"],
                    new_refs=len(cited) - len(traces),
                    prior_refs=len(traces),
                    prior_support=subset["sufficient_subset"],
                )
            )
    actual = truth(state["config"]["seed"])
    cells = set()
    correct_by_entry = {}
    for job in jobs:
        key = job["artifact"]
        record = state["artifacts"][key]["content"]
        event = next(
            e
            for e in hist
            if e["kind"] == "experiment.computed" and e["data"]["artifact"] == key
        )
        errors = re.findall(
            r"^([A-Za-z]+Error)\b", record["stderr"].get("text", ""), re.M
        )
        err = errors[-1] if errors else None
        if err and err not in {
            "IndexError",
            "KeyError",
            "NameError",
            "TypeError",
            "AssertionError",
            "SyntaxError",
            "ImportError",
            "ValueError",
            "AttributeError",
            "ModuleNotFoundError",
            "MemoryError",
            "OverflowError",
            "IndentationError",
            "RuntimeError",
            "ZeroDivisionError",
        }:
            err = "other"
        pos, wrong = (
            tagged(record["stdout"].get("text", ""), actual)
            if job["success"]
            else (set(), set())
        )
        observed = {
            e["data"]["trajectory"]["word"]: e["data"]["trajectory"]["bits"]
            for e in hist
            if e["kind"] == "experiment.trajectory"
            and e["seq"] < event["seq"]
            and e["cause"] != event["cause"]
        }
        additional, mistakes, checked = supplemental(
            record["stdout"].get("text", "") if job["success"] else "", actual, observed
        )
        g, b, audit = annotated(
            record["stdout"].get("text", "") if job["success"] else "", observed, actual
        )
        additional.update(g)
        mistakes.update(b)
        cells.update(pos | additional)
        if len(pos | additional) == 16 and not (wrong | mistakes):
            correct_by_entry[job["entry"]] = True
        if inherited(name):
            from inkling_results import compare_program

            check = compare_program(
                record["stdout"].get("text", ""),
                record["job"]["script"],
                record["stderr"].get("text", ""),
                actual,
                observed,
            )
            targets = Counter(
                observed["T" * i + op + "TT"] for i in range(8) for op in "AB"
            )
            try:
                tree = ast.parse(record["job"]["script"])
                literals = Counter(
                    n.value
                    for n in ast.walk(tree)
                    if isinstance(n, ast.Constant)
                    and type(n.value) == str
                    and re.fullmatch("[01]{4,}", n.value)
                )
                same_strings = sum((targets & literals).values())
            except (ValueError, SyntaxError, RecursionError):
                same_strings = None
            if job["turn"] == 4 and ARMS[name]["backend"].startswith("swift"):
                tables["effort"].append(
                    dict(
                        stage=name,
                        entry=job["entry"],
                        seed=ARMS[name]["seed"],
                        effort=ARMS[name]["effort"],
                        output=rows[job["entry"]]["completion"],
                        exit_code=record["exit_code"],
                        bits_in_script=same_strings,
                        checked_correct=len(pos | additional),
                        **opening_method(
                            record["job"]["script"],
                            record["stdout"].get("text", "") if job["success"] else "",
                            actual,
                            observed,
                        ),
                    )
                )
            tables["copied_readings"].append(
                dict(
                    stage=name,
                    entry=job["entry"],
                    artifact=key,
                    matching_bitstrings=same_strings,
                    **{
                        k: check[k]
                        for k in (
                            "sensor_copy",
                            "measurement_literals",
                            "exact_copies",
                            "converts_bits",
                            "string_lookup_error",
                        )
                    },
                )
            )
        repeat = cli(db, "reproduce", key) if reproduce else {}
        tables["computations"].append(
            dict(
                **job,
                event=event["seq"],
                error=err,
                termination=record["termination"],
                exit_code=record["exit_code"],
                elapsed_ms=record["elapsed_ms"],
                source_hash=record["input_sha256"],
                script_hash=digest(record["job"]["script"]),
                result_without_clock=digest(
                    compact({k: v for k, v in record.items() if k != "elapsed_ms"})
                ),
                correct_labelled=len(pos),
                incorrect_labelled=len(wrong),
                **cycles(
                    record["stdout"].get("text", "") if job["success"] else "", actual
                ),
                lookup_tables=checked["cycle_lookup"],
                decoded_rows=checked["trace_rows"] + audit["rows"],
                tick_prefix_warnings=audit["prefix_warnings"],
                warnings_despite_equal_bits=audit["equal_warnings"],
                printed_dicts=checked["dictionary"],
                permutation_vectors=checked["permutation_vector"],
                checked_correct=len(pos | additional),
                checked_wrong=len(wrong | mistakes),
                environment_matched=repeat.get("environment_matched"),
                outputs_matched=repeat.get("outputs_matched"),
            )
        )
    return cells, correct_by_entry, filings


def stop_reason(stage, summary, points):
    spec = ARMS[stage]
    if points[-1]["turn"] == dict(A=16, H=4, K=2, M=1)[stage[0]]:
        return "horizon"
    if summary["status"] == "failed":
        return "failure"
    if len(points) >= spec["attempts"]:
        return "attempt_limit"
    if points[-1]["charged_output"] + 8192 > spec["output"]:
        return "completion_purse"
    if (
        stage.startswith("H")
        and len(points) > 1
        and points[-1]["accepted"]
        and points[-2]["supported"] == 16
    ):
        return "post_filing_opportunity"
    return summary["status"]


def milestone(points, predicate, baseline=False):
    if baseline:
        return dict(
            turn=0,
            entry=None,
            output=0,
            thinking=0,
            logical=0,
            occupancy_ms=0,
            wall_ms=0,
        )
    row = next((r for r in points if predicate(r)), {})
    return {
        k: row.get(k)
        for k in "turn entry output thinking logical occupancy_ms wall_ms".split()
    }


def summarize(stage, points, summary, cells, notes, filings, tables):
    spec = ARMS[stage]
    backend = spec["backend"]
    end = points[-1]
    counts = Counter(summary["segment"])
    jobs = [r for r in tables["computations"] if r["run"] == stage]
    tests = [r for r in tables["forecasts"] if r["run"] == stage and r["tested"]]
    milestones = {}
    for k, check in (
        ("action", lambda r: r["measurements"] or r["jobs"] or r["supported"]),
        ("sufficient", lambda r: r["acquired"] == 16),
        ("path", lambda r: r["complete_path"] == 16),
        ("program", lambda r: r["correct_program"]),
        ("first", lambda r: r["supported"] > 0),
        ("full", lambda r: r["supported"] == 16),
    ):
        m = milestone(points, check, inherited(stage) and k in ("sufficient", "path"))
        milestones[k] = m
        tables["milestones"].append(dict(stage=stage, endpoint=k, **m))
    known = {
        (f["operation"], f["source"])
        for f in filings
        if not f["negative"] and f["correct"]
    }
    broad = {
        (f["operation"], f["source"])
        for f in filings
        if not f["negative"] and f["full_path"]
    }
    direct = {
        (f["operation"], f["source"])
        for f in filings
        if not f["negative"] and f["primary"] == "direct"
    }
    after = [p for p in points if p["after"]]
    sufficient = milestones["sufficient"]
    full = milestones["full"]

    def gap(k):
        return (
            full[k] - sufficient[k]
            if full[k] is not None and sufficient[k] is not None
            else None
        )

    def total(key, seq=points):
        return sum(p[key] or 0 for p in seq)

    def share(k, d):
        return ratio(k, d) if k is not None else None

    def at_coverage(k):
        return (
            sum(p[k] for p in points if p["entry"] <= full["entry"])
            if full["entry"]
            else None
        )

    require(
        end["supported"] <= end["acquired"] and end["supported"] <= len(broad),
        "claim greater than evidence",
    )
    schema = Counter(a["check"] for a in tables["tool_schema"] if a["run"] == stage)
    return dict(
        stage=stage,
        model=backend[:-1],
        device=spec["world"],
        seed=spec["seed"],
        effort=spec["effort"],
        gpu=PROFILES[backend]["gpu_index"],
        history="stock" if inherited(stage) else "fresh",
        status=summary["status"],
        stop=stop_reason(stage, summary, points),
        turns=end["turn"],
        calls=len(points),
        prior_output=4987 if inherited(stage) else 0,
        prior_measurements=17 if inherited(stage) else 0,
        measured=total("measurements"),
        new_words=total("novel"),
        repeated=counts["repeated_trial"],
        identifiable=end["acquired"],
        full_path=end["complete_path"],
        pairs=end["pairs"],
        supported=end["supported"],
        direct=len(direct),
        indirect=end["supported"] - len(direct),
        broad_support=len(broad),
        unsupported_true=counts["unsupported_true"],
        false=counts["false"],
        corrected=summary["corrections"],
        unresolved=summary["unresolved_false"],
        exclusions=end["excluded"],
        duplicate_claims=counts["repeated_supported"],
        unfiled=end["unfiled"],
        program_unfiled=len(cells - known),
        note_unfiled=len(notes - known),
        jobs=len(jobs),
        jobs_ok=sum(j["success"] for j in jobs),
        jobs_failed=sum(not j["success"] for j in jobs),
        programs_correct=total("correct_program"),
        schema_valid=schema["valid"],
        invalid_or_broken=sum(schema.values()) - schema["valid"],
        file_attempts=counts["file_attempts"],
        filed=counts["filings"],
        denied_filings=counts["denied_filings"],
        committed=total("committed"),
        denied=total("denied"),
        discarded=total("discarded"),
        failed=counts["failed"],
        length=counts["truncated"],
        failed_output=total("failed_charge"),
        retries=counts["retry"],
        recovered=counts["recovered"],
        no_tool=counts["no_tool_turn"],
        rest=counts["agent.resting"],
        completion_language=total("completion_language"),
        repeated_visible=total("repeated_visible"),
        output=end["output"],
        charged_output=end["charged_output"],
        logical=end["logical"],
        fresh=end["fresh"],
        cached=end["cached"],
        cache_share=share(end["cached"], end["logical"]),
        thinking=end["thinking"],
        thinking_per_turn=share(end["thinking"], end["turn"]),
        occupancy_ms=end["occupancy_ms"],
        wall_ms=end["wall_ms"],
        max_context=max(p["context"] for p in points),
        context_growth=end["context"] - points[0]["context"],
        unique_per_1k=ratio(1000 * total("novel"), end["output"]),
        first_witnesses=total("first_witnesses"),
        witnesses_per_1k=ratio(1000 * total("first_witnesses"), end["output"]),
        full_witnesses_per_1k=ratio(
            1000 * at_coverage("first_witnesses"), full["output"]
        )
        if full["output"]
        else None,
        full_output_per_action=share(full["output"], at_coverage("committed")),
        first_thinking=milestones["action"]["thinking"],
        sufficient_thinking=sufficient["thinking"],
        sufficient_ms=sufficient["wall_ms"],
        full_ms=full["wall_ms"],
        full_context=next(
            (p["context"] for p in points if p["entry"] == full["entry"]), None
        ),
        unclosed=sum(p["terminal"] == "open_reasoning" for p in points),
        repeated_thought=total("repeated_thought"),
        multi_block=sum((p["blocks"] or 0) > 1 for p in points),
        after_repeated_text=total("repeated_visible", after),
        repeats_64=total("repeated_windows_64"),
        windows_64=total("interior_windows_64"),
        sufficient_output=sufficient["output"],
        first_output=milestones["first"]["output"],
        full_output=full["output"],
        full_with_prefix=full["output"] + (4987 if inherited(stage) else 0)
        if full["output"] is not None
        else None,
        full_thinking=full["thinking"],
        full_logical=full["logical"],
        full_occupancy_ms=full["occupancy_ms"],
        gap_output=gap("output"),
        gap_thinking=gap("thinking"),
        gap_ms=gap("wall_ms"),
        measured_to_full=at_coverage("measurements"),
        committed_to_full=at_coverage("committed"),
        after_output=total("generated", after),
        after_turns=total("accepted", after),
        after_novel=total("novel", after),
        after_repeated=total("repeat", after),
        after_jobs=total("jobs", after),
        after_no_tools=total("no_tool", after),
        after_duplicates=total("duplicate", after),
        after_rest=total("rest", after),
        tested_forecasts=len({r["trial"] for r in tests}),
        accurate_forecasts=len({r["trial"] for r in tests if r["exact"]}),
        head=summary["head"],
    )


def trajectory(base, parent, stage, ledger, native, tables, panel, *, reproduce=True):
    db = research_db(base, stage)
    suffix = {i: r for i, r in ledger.items() if r["source"] == stage}
    branch = inherited(stage)
    science = not stage.startswith("K")
    suite = (
        "history"
        if stage.startswith("H")
        else "maximum"
        if stage.startswith("M")
        else "fresh"
        if science
        else "checks"
    )
    hist, grants = history(base, parent, stage, suffix)
    full = (
        {i: r for i, r in prior(parent, parent=True).items() if i <= 6} | suffix
        if branch
        else suffix
    )
    state = cli(db, "inspect", "state")
    analysis = evaluate(db, full)
    summary = analysis["summary"]
    ref, _ = reconstruct(db)
    charge = summary["full_resource"]
    timing = read(db.with_suffix(".timing"))
    opened = read(db.with_suffix(".opening"))["start"]
    require(
        hash_chain(db)
        == hist[-1]["hash"]
        == summary["head"]
        == ref["head"]
        == timing["verification"]["hash"]
        and ref["spent"] == charge["logical"] + charge["output_charged"]
        and not state["pending"]
        and not state["messages"],
        "institutional audit",
    )
    if branch:
        require(
            state["lineage"]
            == cli(base / "exact.sqlite", "inspect", "state")["lineage"]
            and hist[142]["data"]["inherited_model"] == PROFILES["stock0"]["alias"]
            and hist[142]["data"]["prospective_model"]
            == PROFILES[ARMS[stage]["backend"]]["alias"],
            "checkpoint substitution drift",
        )
    if science:
        require(
            ref["distinct_verified"]
            == summary["unique_submission_support"]
            == cli(db, "evaluate")["assessment"]["supported"],
            "grade drift",
        )
        cells, programs, filings = outputs_and_trials(
            db, hist, state, analysis, full, tables, reproduce
        )
    steps = [s for s in analysis["curve"] if s["dispatched"]]
    new = [s for s in steps if s["new"]]
    if science:
        prediction_checks(hist, steps, stage, tables)
    require([s["entry"] for s in new] == list(suffix), "unmatched suffix")
    tables["tool_schema"].extend(
        tool_audit.assess(
            suffix,
            {i: stage for i in suffix},
            [dict(entry=s["entry"], **s["effects"]) for s in new],
        )
    )
    by = group(hist)
    ids = {(e["kind"], e["cause"]): e["seq"] for e in hist}
    markers = {e["cause"]: e for e in hist if e["kind"] == "institution.settled"}
    actual = truth(ARMS[stage]["world"]) if science else {}
    witnesses = design(hist, steps, tables, stage) if science else {}
    observations = {}
    notes = set()
    visible = set()
    cumulative = Counter()
    points = []
    covered = False
    prior_thought = None
    missing_native = False
    for s in steps:
        q = s["q"]
        batch = by[q]
        if science:
            acquisition = measurements(batch, actual, observations)
            require(
                s["supported"] <= s["recoverable"] == acquisition["acquired"],
                "word coverage changed",
            )
        if not s["new"]:
            continue
        i = s["entry"]
        row = suffix[i]
        mark = native[i]
        raw = json.loads(row["body"])
        metadata = json.loads(row["metrics"])
        body = json.loads(content(raw["messages"][-1]))
        text, thought = parse(row, profiles=PROFILES)
        calls, broken = wire_calls(row["reply"])
        effects = Counter(s["effects"])
        receipt = {t["call"] for t in batch["tool.executed"]}
        for call in calls:
            if (
                science
                and call["name"] in ("journal", "archive", "remember")
                and call["call"] in receipt
            ):
                notes.update(tagged(call["args"].get("text", ""), actual)[0])
        accepted = s["success"]
        turn = s["turn"] - (3 if branch else 0)
        grant = grants[len(points)]
        require(
            grant["entry"] == i
            and 0 <= grant["retry"] <= 1
            and grant["retained"] == s["turn"] - int(accepted)
            and (accepted or not receipt),
            "grant timing or batch violation",
        )
        cumulative.update(s["cost"])
        missing_native |= mark.get("thinking_interior") is None
        cumulative["thinking"] += mark.get("thinking_interior") or 0
        seq = markers[q]["seq"]
        result = dict(
            stage=stage,
            suite=suite,
            entry=i,
            ticket=q,
            attempt=len(points) + 1,
            accepted=accepted,
            turn=turn,
            retry=grant["retry"],
            dispatch=ids["provider.dispatch", q],
            response=ids.get(("agent.response", q)),
            failed_event=ids.get(("attempt.failed", q)),
            settled=seq,
            request_hash=row["digest"],
            settled_hash=markers[q]["hash"],
            first_witnesses=witnesses.get(i, 0),
            reply_hash=digest(row["reply"]),
            retained=grant["retained"],
            receipts=len(body["receipts"]),
            context=row["measured"],
            new_input=s["cost"].get("fresh"),
            generated=row["completion"],
            finish=metadata.get("finish"),
            terminal=mark["status"],
            thought=mark.get("thinking_interior"),
            thought_closed=mark.get("reasoning_closed"),
            blocks=mark.get("thinking_blocks"),
            interior_windows_64=mark.get("interior_windows_64"),
            repeated_windows_64=mark.get("repeated_windows_64"),
            visible_bytes=metadata.get("visible_bytes"),
            explicit_type_mismatch=int(
                bool(
                    re.search(
                        r"(?is)mismatch.{0,100}string.{0,40}int.{0,40}artifact", text
                    )
                )
            ),
            visible_reference_vectors=sum(
                v > 0 for v in literal_vectors(text, actual).values()
            )
            if science
            else None,
            reasoning_bytes=metadata.get("reasoning_bytes"),
            parsed=len(calls),
            broken=broken,
            staged=len(batch["tool.staged"]),
            committed=effects["committed"],
            denied=effects["denied"],
            discarded=effects["discarded"],
            no_tool=effects["no_tool_turn"],
            rest=effects["agent.resting"],
            failed_charge=s["cost"]["output_charged"] if not accepted else 0,
            reserved=grant["reserved"],
            debit=grant["debit"],
            refund=grant["release"],
            measured_ms=row["ended"] - row["started"],
            charged_ms=s["cost"]["occupancy_ms"],
            worker_ms=grant["grant_ms"],
            logical=cumulative["logical"],
            fresh=None if cumulative["cache_unknown"] else cumulative["fresh"],
            cached=None if cumulative["cache_unknown"] else cumulative["cached"],
            output=None if cumulative["unknown"] else cumulative["output"],
            charged_output=cumulative["output_charged"],
            occupancy_ms=cumulative["occupancy_ms"],
            wall_ms=markers[q]["at_ms"] - opened,
            thinking=None if missing_native else cumulative["thinking"],
            repeated_visible=int(accepted and bool(text.strip()) and text in visible),
            repeated_thought=int(
                accepted and bool(thought) and thought == prior_thought
            ),
            completion_language=int(
                accepted
                and bool(
                    re.search(
                        r"\b(?:research|investigation|task|objective|work|experiment) (?:is |has been )?(?:complete|completed|finished|done|achieved)\b",
                        text,
                        re.I,
                    )
                )
            ),
        )
        if accepted:
            visible.add(text)
        prior_thought = thought if accepted else None
        if science:
            result.update(
                **acquisition,
                measurements=effects["trials"],
                repeat=effects["repeated_trial"],
                supported=s["supported"],
                excluded=s["exclusions"],
                duplicate=effects["repeated_supported"],
                unfiled=s["unfiled"],
                after=covered,
                jobs=effects["programs"],
                correct_program=programs.get(i, False),
                correct_unsupported=effects["unsupported_true"],
                false=effects["false"],
                proposals=effects["file_attempts"],
                denied_filings=effects["denied_filings"],
                filed=effects["filings"],
            )
            covered = s["supported"] == 16
        points.append(result)
        panel[str(i)] = dict(
            sha256=row["digest"],
            usage=batch["budget.consumed"][0].get("usage"),
            native_terminal=mark["status"],
            thinking_interior=mark.get("thinking_interior"),
            thinking_blocks=mark.get("thinking_blocks"),
            thinking_closed=int(mark["reasoning_closed"])
            if mark.get("reasoning_closed") is not None
            else None,
            complete_blocks=mark.get("closed_calls"),
            supported_to_date=result.get("supported"),
            identifiable_to_date=result.get("acquired"),
            measurements=effects["trials"],
            denials=effects["denied"],
        )
    require(
        all(cumulative[k] == v for k, v in summary["resource"].items()),
        "suffix bill mismatch",
    )
    require(
        sum(p["accepted"] for p in points) <= dict(K=2, A=16, H=4, M=1)[stage[0]],
        "too many opportunities",
    )
    require(
        not stage.startswith("H")
        or sum(p["after"] and p["accepted"] for p in points) <= 1,
        "overlong history",
    )
    tables["attempts"].extend(points)
    if not science:
        from evidence import receipt

        tables["checks"].append(
            dict(
                stage=stage,
                receipt=receipt(hist),
                calls=len(points),
                output=cumulative["output"],
                head=summary["head"],
            )
        )
        return
    if stage.startswith("A"):
        tables["landmarks"].extend(landmarks(stage, points))
    arm = summarize(stage, points, summary, cells, notes, filings, tables)
    arm.update(elapsed_ms=timing["at"] - opened)
    tables[suite].append(arm)
