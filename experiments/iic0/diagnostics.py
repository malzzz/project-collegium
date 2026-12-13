"""Stage-specific evaluation. No model calls and no disclosure of private text.

The certificate exactly matches the II-B rules. Recoverability is evaluated over
available raw measurements separately from the evidence actually attached.
"""

import ast
import json
import re
import sys
from collections import Counter, defaultdict

from controls import ROOT, cli, require

sys.path.append(str(ROOT / "experiments/iib"))
from analysis import clock, rank, statements
from q6_report import events, wire_calls
from witness import support, truth

CHECKS = (3, 6, 12, 24, 32, 48, 64)
MEASURE = ("experiment.measured", "experiment.trajectory")
TRIAL = ("claim.proposed", "discovery.proposed")


def prediction(text):
    """Narrow, auditable print protocol. No interpretation of free-form reasoning.

    Accept standalone A(i)=j lines, tagged arrays, or mapping literals with keys
    A/B and a vector or source-to-destination map. Conflicting rows remain separate.
    """

    def pairs(op, value):
        if op not in ("A", "B"):
            return
        if isinstance(value, (list, tuple)) and len(value) == 8:
            rows = enumerate(value)
        elif isinstance(value, dict):
            rows = value.items()
        else:
            return
        for s, t in rows:
            if isinstance(s, str) and re.fullmatch("[0-7]", s):
                s = int(s)
            if type(s) is int and type(t) is int and 0 <= s <= 7 and 0 <= t <= 7:
                yield op, s, t

    for line in text.splitlines():
        line = line.strip()
        m = re.fullmatch(r"([AB])\s*\(([0-7])\)\s*(?:=|->|→)\s*([0-7])", line)
        if m:
            yield m[1], int(m[2]), int(m[3])
            continue
        tag = re.fullmatch(r"([AB])\s*[:=]?\s*([\[{].*[\]}])", line)
        raw = tag[2] if tag else line
        if len(raw) > 2048 or not raw.startswith(("{", "[")):
            continue
        try:
            # Scalar lists and maps are data only. Never import or run a script.
            try:
                parsed = json.loads(raw)
            except ValueError:
                parsed = ast.literal_eval(raw)
        except (ValueError, SyntaxError, TypeError, RecursionError):
            continue
        if tag:
            yield from pairs(tag[1], parsed)
        elif isinstance(parsed, dict):
            for op, array in parsed.items():
                yield from pairs(op, array)


def recoverable(observations, wheel):
    if not wheel:
        return {("law", 0)} if rank(list(observations.values())) == 3 else set()
    result = set()
    for op in "AB":
        possibilities, _ = support(list(observations.values()), op)
        result.update(
            (op, i) for i, options in enumerate(possibilities) if len(options) == 1
        )
    return result


def matches(record, pending):
    """A supported contradiction by this same actor closes an earlier wrong assertion."""
    if (record["owner"], record["operation"], record["state"]) != pending[:3]:
        return False
    neg = record["negative"]
    y = record["target"]
    if isinstance(y, list):
        y = tuple(y)
    return (not neg and not pending[3]) or (neg != pending[3] and pending[4] == y)


def inspect_claims(records, which, diagnostic, claim, turn, elapsed, available):
    for s in records:
        op = s["operation"]
        y = s["target"]
        if isinstance(y, list):
            y = tuple(y)
        neg = s["negative"]
        unit = (op, s["state"])
        key = s["owner"], *unit, neg, y
        ok = s["correct"]
        support_mode = s["witness"]
        if not ok:
            which["false"] += 1
            which["false_refuted_by_citation"] += int(s["refuted_by_citation"])
            which["false_despite_forced_answer"] += int(unit in available)
            diagnostic.errors.append(
                dict(
                    actor=key[0],
                    claim=claim,
                    turn=turn,
                    time_ms=elapsed,
                    operation=op,
                    state=s["state"],
                    negative=neg,
                    target=y,
                    refuted=s["refuted_by_citation"],
                    forced_prior=unit in available,
                )
            )
            diagnostic.pending.setdefault(key, (turn, elapsed, claim))
        else:
            which["true"] += 1
            if support_mode == "unsupported":
                which["unsupported_true"] += 1
                which["true_with_citation_gap"] += int(unit in available)
                continue
            facts = diagnostic.negatives if neg else diagnostic.facts
            fact = (*unit, y)
            new = fact not in facts
            which["supported"] += 1
            which["distinct_exclusions" if neg else "distinct_positive"] += int(new)
            which["repeated_supported"] += int(not new)
            which[support_mode] += 1
            facts.add(fact)
            if not neg:
                diagnostic.by_actor[key[0]].add(unit)
            for k, (start, time, prior) in list(diagnostic.pending.items()):
                if matches(s, k) and turn > start:
                    diagnostic.corrections.append(
                        dict(
                            actor=key[0],
                            from_claim=prior,
                            to_claim=claim,
                            operation=k[1],
                            state=k[2],
                            from_negative=k[3],
                            to_negative=neg,
                            turns=turn - start,
                            ms=elapsed - time,
                        )
                    )
                    del diagnostic.pending[k]


class Results:
    def __init__(self):
        self.facts = set()
        self.negatives = set()
        self.by_actor = defaultdict(set)
        self.errors = []
        self.corrections = []
        self.pending = {}


def longest(values):
    streak = maximum = 0
    for valid in values:
        streak = streak + 1 if valid else 0
        maximum = max(maximum, streak)
    return maximum


def group(hist):
    by = defaultdict(lambda: defaultdict(list))
    for e in hist:
        by[e["cause"]][e["kind"]].append(e["data"])
    return by


def grading(path, hist, state):
    by = defaultdict(list)
    for row in statements(path, state):
        by[row["claim"]].append(row)
    for e in hist:
        if e["kind"] != "discovery.assessed":
            continue
        d = e["data"]
        rows = by[d["claim"]]
        tally = Counter()
        for x in rows:
            if not x["correct"]:
                tally["false_claims"] += 1
            elif x["witness"] == "unsupported":
                tally["unsupported_true"] += 1
            elif x["duplicate"]:
                tally["repeated"] += 1
            else:
                tally[x["witness"]] += 1
                tally["excluded" if x["negative"] else "supported"] += 1
            tally["refuted"] += int(x["refuted_by_citation"])
        require(
            all(tally[k] == v for k, v in d.items() if k != "claim"),
            "recorded assessment mismatch",
        )
    return by


def record_trial(d):
    if "trajectory" in d:
        return d["trajectory"]["word"], d["trajectory"]
    point = d["measurement"]
    return f"{point['x']},{point['y']}", point


def cost(row):
    m = json.loads(row["metrics"])
    usage = m.get("usage") or {}
    cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
    observed = row["prompt"] is not None
    totals = dict(
        attempts=1,
        logical=row["measured"],
        output=row["completion"] or 0,
        reported_input=row["prompt"] or 0,
        output_charged=row["completion"] if observed else row["maximum"],
        occupancy_ms=max(1, row["ended"] - row["started"])
        if observed
        else row["deadline"],
        cache_unknown=int(not observed or cached is None),
        unknown=int(not observed),
        reasoning_bytes=m.get("reasoning_bytes", 0),
        visible_bytes=m.get("visible_bytes", 0),
    )
    if observed and cached is not None:
        totals.update(cached=cached, fresh=row["prompt"] - cached)
    return totals


def rejected_filings(bucket, state, world):
    """Classify numeric targets in denied intents without crediting any."""
    result = Counter()
    for denial in bucket["policy.denied"]:
        intent = denial["intent"]
        name = intent["name"]
        if name not in ("discover", "claim"):
            continue
        args = intent["args"]
        refs = args.get("evidence", [])
        kinds = [state["artifacts"].get(key, {}).get("name") for key in refs]
        result["denied_with_program"] += int("computation" in kinds)
        result["denied_unresolved_id"] += int(None in kinds)
        if name == "claim":
            valid = [args.get("coeff") == world] if isinstance(world, list) else []
        elif (
            args.get("operation") in ("A", "B")
            and args.get("kind") in ("map", "exclude")
            and isinstance(world, dict)
        ):
            table = world[args["operation"]]
            valid = [
                (table[i] == y) != (args["kind"] == "exclude")
                for i, y in enumerate(args["targets"])
                if 0 <= y <= 7
            ]
        else:
            valid = []
        result["denied_correct_targets"] += sum(valid)
        result["denied_false_targets"] += len(valid) - sum(valid)
    return result


def evaluate(path, ledger):
    """Rows follow durable ticket settlements. No branch suffix can rewrite a prefix."""
    hist = events(path)
    w = cli(path, "inspect", "state")
    require(not w["pending"], "unfinished trajectory")
    cfg = w["config"]
    wheel = cfg["evaluation"] == "wheel-8-v1"
    world = truth(cfg["seed"]) if wheel else cli(path, "evaluate")["ground_truth"]
    cal = cfg["study"]["calibration"]
    actors = sorted(w["agents"])
    by = group(hist)
    entry = {
        e["cause"]: e["data"]["entry"] for e in hist if e["kind"] == "provider.dispatch"
    }
    grades = grading(path, hist, w)
    boundary = max((e["seq"] for e in hist if e["kind"] == "branch.created"), default=0)
    at, active_ms, stamps = clock(hist)
    ready = defaultdict(dict)
    measured = defaultdict(set)
    retrieved = defaultdict(set)
    attempted = defaultdict(Counter)
    usable = defaultdict(set)
    checked = defaultdict(set)
    script_results = set()
    citations = Counter()
    discoveries = Results()
    effort = Counter()
    previous = Counter()
    fresh = Counter()
    used = Counter()
    inherited = Counter()
    resources = Counter()
    outcomes = []
    printed = []
    activities = []
    peer = []
    observations = {}
    prior_jobs = set()
    prior_stdout = set()
    last_visit = {}
    first_contact = None
    first_result = None
    turns = Counter()
    attempts = Counter()
    tested = set()
    prior_hypotheses = defaultdict(set)
    for e in hist:
        if e["kind"] != "institution.settled":
            continue
        actor, q, seq = e["actor"], e["cause"], e["seq"]
        part = seq > boundary
        bucket = by[q]
        if q not in entry:
            require(bucket["attempt.failed"], "unexplained missing dispatch")
            # A lost or denied invocation can be refunded without a generation.
            outcomes.append(
                dict(actor=actor, q=q, new=part, dispatched=False, ms=at[seq])
            )
            continue
        row = ledger[entry[q]]
        attempt_cost = cost(row)
        info = json.loads(row["metrics"])
        debit = bucket["budget.consumed"][0]
        require(
            debit["spent"] == attempt_cost["logical"] + attempt_cost["output_charged"],
            "institutional debit mismatch",
        )
        calls, malformed = wire_calls(row["reply"])
        success = bool(bucket["agent.response"])
        attempts[actor] += 1
        turns[actor] += int(success)
        turn = turns[actor]
        require(
            turn - int(success) == bucket["inference.view"][0]["turn"],
            "invalid turn counter",
        )
        seen = ready[actor]
        prior = recoverable(seen, wheel)
        before = set(discoveries.facts)
        old_actor_facts = discoveries.by_actor[actor].copy()
        d = rejected_filings(bucket, w, world)
        d.update(
            committed=len(bucket["tool.executed"]),
            denied=len(bucket["tool.denied"]),
            action_intents=len(calls) + malformed,
            malformed=malformed,
            failed=int(not success),
            discarded=0 if success else len(calls) + malformed,
            truncated=int(info.get("finish") == "length"),
            retry=int(bucket["budget.reserved"][0]["retry"] > 0),
        )
        d["recovered"] = d["retry"] * int(success)
        d["owner_loss"] = int(row["status"] == "lost")
        d["no_tool_turn"] = int(success and not calls)
        for tool in ("send", "relate", "search", "attend"):
            attempts_for_tool = sum(c["name"] == tool for c in calls)
            d[tool + "_attempts"] = attempts_for_tool
            d[tool + "_discarded"] = attempts_for_tool * int(not success)
            d[tool + "_denied"] = sum(c["tool"] == tool for c in bucket["tool.denied"])
        d["file_attempts"] = sum(c["name"] in ("claim", "discover") for c in calls)
        d["denied_filings"] = sum(
            c["tool"] in ("claim", "discover") for c in bucket["tool.denied"]
        )
        d["citations_attempted"] = sum(
            len(c["args"]["evidence"])
            for c in calls
            if c["name"] in ("discover", "claim")
            and isinstance(c["args"].get("evidence"), list)
        )
        for kind in (
            "question.opened",
            "hypothesis.created",
            "hypothesis.revised",
            "investigation.abandoned",
            "direction.changed",
            "observation.recorded",
            "claim.reviewed",
            "message.published",
            "message.exposed",
            "memory.exposed",
            "memory.written",
            "memory.retrieved",
            "context.compacted",
            "exchange.retrieved",
            "relationship.changed",
            "membership.changed",
            "agent.resting",
        ):
            d[kind] = len(bucket[kind])
        for item in bucket["tool.denied"]:
            key = (item["tool"], item["error"])
            d["repeated_denial"] += int(attempted[actor][key] > 0)
            attempted[actor][key] += 1
        if prior_hypotheses[actor] and any(
            bucket[k] for k in (*MEASURE, "experiment.computed")
        ):
            d["test_after_hypothesis"] = 1
            tested.update(prior_hypotheses[actor])
            prior_hypotheses[actor].clear()
        for item in bucket["hypothesis.created"] + bucket["hypothesis.revised"]:
            prior_hypotheses[actor].add((actor, item["id"]))
        for item in bucket["artifact.retrieved"]:
            k = item["id"]
            d["retrievals"] += 1
            d["repeated_retrievals"] += int(k in retrieved[actor])
            retrieved[actor].add(k)
            if k in w["artifacts"] and w["artifacts"][k]["name"] in (
                "measurement",
                "trajectory",
            ):
                d["peer_measurement_access"] += int(w["artifacts"][k]["owner"] != actor)
                seen[k] = item["content"]
        for kind in MEASURE:
            for item in bucket[kind]:
                k = item["artifact"]
                identity, value = record_trial(item)
                valid_key = (actor, identity)
                d["trials"] += 1
                d["repeated_trial"] += int(identity in measured[actor])
                d["revisited_trial"] += int(
                    valid_key in last_visit and turn - last_visit[valid_key] > 2
                )
                last_visit[valid_key] = turn
                measured[actor].add(identity)
                seen[k] = value
                observations[k] = (actor, turn, entry[q])
        for item in bucket["experiment.computed"]:
            script = item["artifact"]
            artifact = w["artifacts"][script]["content"]
            job = (actor, item["input_sha256"])
            d["repeated_job"] += int(job in prior_jobs)
            prior_jobs.add(job)
            d["programs"] += 1
            ok = (
                artifact["termination"] == "exited"
                and artifact["exit_code"] == 0
                and not artifact["truncated"]
            )
            d["programs_ok"] += int(ok)
            d["programs_failed"] += int(not ok)
            d["explicit_script_inputs"] += int(bool(artifact["job"]["inputs"]))
            d["programs_truncated"] += int(artifact["truncated"])
            if ok and artifact["stdout"].get("text"):
                output = (actor, artifact["stdout"]["text"])
                d["repeated_successful_output"] += int(output in prior_stdout)
                prior_stdout.add(output)
            if not ok:
                stderr = artifact["stderr"].get("text", "")
                kinds = re.findall(
                    r"(?m)^(FileNotFoundError|NameError|ImportError|ModuleNotFoundError|SyntaxError|OSError|ValueError|TypeError|KeyError|IndexError|MemoryError|AssertionError|PermissionError|AttributeError|ZeroDivisionError)(?=:|$)",
                    stderr,
                )
                d["script_" + (kinds[-1] if kinds else "other_failure")] += 1
            for key in artifact["job"]["inputs"]:
                d["script_input_refs"] += 1
                if w["artifacts"][key]["owner"] not in (None, actor):
                    d["peer_script_refs"] += 1
            if not ok or not wheel:
                continue
            for op, s, y in prediction(artifact["stdout"].get("text", "")):
                valid = world[op][s] == y
                d["tagged_correct" if valid else "tagged_false"] += 1
                if valid:
                    script_results.add((actor, op, s))
                printed.append(
                    dict(
                        entry=entry[q],
                        actor=actor,
                        artifact=script,
                        operation=op,
                        state=s,
                        target=y,
                        correct=valid,
                    )
                )
        for kind in TRIAL:
            for claim in bucket[kind]:
                d["filings"] += 1
                cid = claim["id"]
                records = grades[cid]
                all_refs = list(dict.fromkeys(claim["content"]["evidence"]))
                d["accepted_raw_refs"] += len(all_refs)
                for key in all_refs:
                    owner = w["artifacts"][key]["owner"]
                    d["reused_citation"] += int(citations[(actor, key)] > 0)
                    citations[(actor, key)] += 1
                    if owner != actor:
                        d["peer_citation"] += 1
                    elif key in observations:
                        age = turn - observations[key][1]
                        d["long_citation"] += int(age >= 8)
                        d["long_supported_citation"] += int(
                            age >= 8
                            and any(
                                s["correct"] and s["witness"] != "unsupported"
                                for s in records
                            )
                        )
                inspect_claims(records, d, discoveries, cid, turn, at[seq], prior)
                for item in records:
                    if item["correct"] and not item["negative"]:
                        checked[actor].add((item["operation"], item["state"]))
                activities.append(
                    dict(
                        entry=entry[q],
                        actor=actor,
                        claim=cid,
                        evidence=[
                            dict(id=k, entry=observations.get(k, (None, None, None))[2])
                            for k in all_refs
                        ],
                        methods=claim["content"].get("derivations", []),
                        statements=records,
                    )
                )
        current = recoverable(seen, wheel)
        usable[actor].update(current)
        d["newly_recoverable"] = len(current - prior)
        d["new_statement_for_actor"] = len(
            discoveries.by_actor[actor] - old_actor_facts
        )
        if discoveries.facts and first_result is None:
            first_result = dict(
                entry=entry[q],
                time_ms=at[seq],
                turn=turn,
                actor=actor,
                output=effort["output"] + attempt_cost["output"],
            )
        for msg in bucket["message.published"]:
            if first_contact is None:
                first_contact = dict(
                    entry=entry[q],
                    time_ms=at[seq],
                    actor=actor,
                    turn=turn,
                    kind=msg["kind"],
                    prior_actor_output=previous[actor],
                    prior_institution_settled_output=effort["output"],
                    prior_recoverable=len(prior),
                    prior_results=len(old_actor_facts),
                )
            peer.append(
                dict(
                    entry=entry[q],
                    actor=actor,
                    turn=turn,
                    message=msg["id"],
                    kind=msg["kind"],
                    refs=msg["refs"],
                )
            )
        d["new_evidence"] = d["trials"] - d["repeated_trial"]
        d["no_new_trial_or_result"] = int(
            d["new_evidence"]
            == d["new_statement_for_actor"]
            == d["distinct_exclusions"]
            == 0
        )
        d["correction"] = sum(
            x["actor"] == actor
            and any(x["to_claim"] == c["id"] for k in TRIAL for c in bucket[k])
            for x in discoveries.corrections
        )
        d["method_activity"] = int(
            bool(d["programs"] or d["question.opened"] or d["direction.changed"])
        )
        d["alternative_or_revision"] = int(
            bool(
                d["hypothesis.revised"]
                or d["investigation.abandoned"]
                or d["hypothesis.created"] > 1
            )
        )
        d["credited_recheck"] = int(
            bool(d["repeated_supported"] and d["repeated_trial"])
        )
        d["negative_result"] = int(
            bool(
                d["distinct_exclusions"]
                or any(
                    m["kind"] in ("negative", "contradiction")
                    for m in bucket["message.published"]
                )
            )
        )
        d["new_result"] = len(discoveries.facts - before)
        effort.update(attempt_cost)
        previous[actor] += attempt_cost["output"]
        used.update(d)
        if part:
            resources.update(attempt_cost)
            fresh.update(d)
        else:
            inherited.update(d)
        projection = bucket["context.projected"][0]
        outcomes.append(
            dict(
                actor=actor,
                q=q,
                entry=entry[q],
                new=part,
                dispatched=True,
                turn=turn,
                attempt=attempts[actor],
                success=success,
                ms=at[seq],
                grant_ms=debit["elapsed_ms"],
                wait_ms=bucket["scheduler.decision"][0]["wait_ms"],
                history=projection["history"],
                retained=projection["retained"],
                worker=row["worker"],
                cost=attempt_cost,
                cumulative=dict(effort),
                effects=dict(+d),
                supported=len(discoveries.facts),
                exclusions=len(discoveries.negatives),
                recoverable=len(set().union(*usable.values())),
                actor_recoverable=len(usable[actor]),
                actor_supported=len(discoveries.by_actor[actor]),
                unfiled=len(usable[actor] - checked[actor]),
                unresolved_false=len(discoveries.pending),
            )
        )
    records = [r for r in outcomes if r["dispatched"]]
    summary = dict(
        name=path.stem,
        seed=cfg["seed"],
        protocol=cfg["evaluation"],
        condition=cal,
        phase=cfg["study"]["stage"],
        horizon=cfg["limits"]["rounds"],
        config_hash=hist[0]["data"]["config_hash"],
        head=hist[-1]["hash"],
        lineage=w["lineage"],
        status=w["status"],
        turns=dict(turns),
        attempts=dict(attempts),
        effects=dict(used),
        segment=dict(fresh),
        inherited=dict(inherited),
        actor_supported={a: len(discoveries.by_actor[a]) for a in actors},
        actor_recoverable={a: len(usable[a]) for a in actors},
        unique_submission_support=len(discoveries.facts),
        exclusions=len(discoveries.negatives),
        recoverable=len(set().union(*usable.values())),
        unfiled=sum(len(usable[a] - checked[a]) for a in actors),
        tagged_correct_distinct=len(script_results),
        tagged_correct_unfiled=sum(
            (op, i) not in checked[a] for a, op, i in script_results
        ),
        unresolved_false=len(discoveries.pending),
        corrections=len(discoveries.corrections),
        first_contact=first_contact,
        first_result=first_result,
        hypotheses_followed_by_tests=len(tested),
        resource=dict(resources),
        full_resource=dict(effort),
        active_ms=active_ms,
        db_bytes=path.stat().st_size,
        longest_gap={
            a: longest(
                r["effects"].get("no_new_trial_or_result")
                for r in records
                if r["actor"] == a
            )
            for a in actors
        },
        max_context=max((r["cost"]["logical"] for r in records), default=0),
    )
    require(
        sum(turns.values()) == sum(a["turns"] for a in w["agents"].values()),
        "missing settlements",
    )
    return dict(
        summary=summary,
        curve=outcomes,
        errors=discoveries.errors,
        corrections=discoveries.corrections,
        computations=printed,
        filings=activities,
        communications=peer,
    )


def intervals(name, analysis):
    """Disjoint actor-level slices. Reaching a turn never means another replicate.

    Use original settlement order. Each new attempt belongs to exactly one row,
    whether it produced a committed turn or stopped the trajectory. Prefix rows
    establish the starting state only.
    """
    actors = defaultdict(list)
    for r in analysis["curve"]:
        if r["dispatched"]:
            actors[r["actor"]].append(r)
    fields = (
        "new_statement_for_actor new_evidence repeated_trial revisited_trial programs programs_failed "
        "repeated_job repeated_successful_output retrievals repeated_retrievals filings denied_filings repeated_supported "
        "correction false negative_result question.opened investigation.abandoned "
        "agent.resting no_tool_turn memory.written memory.retrieved message.published message.exposed "
        "alternative_or_revision method_activity no_new_trial_or_result denied discarded"
    ).split()
    for actor, rows in actors.items():
        before = defaultdict(int)
        costs = Counter()
        effects = Counter()
        start = None
        for j, r in enumerate(rows):
            if not r["new"]:
                before = r
                continue
            if start is None:
                start = before
            costs.update(r["cost"])
            effects.update(r["effects"])
            if r["success"]:
                effects["turns"] += 1
                if before["actor_supported"] == 16:
                    effects["after_full"] += 1
            if j == len(rows) - 1 or (r["success"] and r["turn"] in CHECKS):
                yield dict(
                    run=name,
                    actor=actor,
                    after_turn=start["turn"],
                    through_turn=r["turn"],
                    turns=effects["turns"],
                    last_entry=r["entry"],
                    terminal=(j == len(rows) - 1),
                    end_ms=r["ms"],
                    attempts=costs["attempts"],
                    output=costs["output"],
                    charged_output=costs["output_charged"],
                    logical=costs["logical"],
                    fresh=costs["fresh"],
                    unknown=costs["unknown"],
                    after_full=effects["after_full"],
                    context=r["cost"]["logical"],
                    actor_supported=r["actor_supported"],
                    actor_identifiable=r["actor_recoverable"],
                    actor_unfiled=r["unfiled"],
                    institution_supported=r["supported"],
                    **{k: effects[k] for k in fields},
                )
                costs.clear()
                effects.clear()
                start = None
            before = r
