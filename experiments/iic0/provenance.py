"""Test receipt and citation paths, distinct from any claim about cognitive influence."""

from collections import defaultdict

from diagnostics import group, rank, support


def forced(statement, items):
    """Only called on claims already validated by both graders."""
    if statement["operation"] == "law":
        return rank(items) == 3
    possible, _ = support(items, statement["operation"])
    destinations = possible[statement["state"]]
    return (
        statement["target"] not in destinations
        if statement["negative"]
        else destinations == (statement["target"],)
    )


def critical(statement, items):
    """Remove one *artifact ID* with all duplicate citations. Do not regrade the model."""
    return [
        key
        for key in items
        if not forced(statement, [v for k, v in items.items() if k != key])
    ]


def linkage(name, hist, state, analysis):
    turns = {r["q"]: r for r in analysis["curve"] if r["dispatched"]}
    by = group(hist)
    artifacts = state["artifacts"]
    when = {
        k: turns[a["ticket"]] for k, a in artifacts.items() if a.get("ticket") in turns
    }
    origin = {r["entry"]: r for r in turns.values()}
    negatives = set()
    seen = set()
    wrong_evidence = set()
    linked = []
    gaps = []
    rechecks = []
    last = defaultdict(list)
    for r in turns.values():
        actor = r["actor"]
        # Count only completed opportunities. Lack of a new measurement or
        # supported result is a gap, not a model-level stagnation verdict.
        if not r["success"]:
            continue
        if r["effects"].get("no_new_trial_or_result"):
            last[actor].append(r)
            continue
        if len(last[actor]) >= 3 and r["new"]:
            seq = last[actor]
            gaps.append(
                dict(
                    run=name,
                    actor=actor,
                    start=seq[0]["turn"],
                    end=seq[-1]["turn"],
                    length=len(seq),
                    through_entry=r["entry"],
                    completion=sum(t["cost"]["output"] for t in seq),
                    following_new_trial=r["effects"].get("new_evidence", 0),
                    following_new_actor_result=r["effects"].get(
                        "new_statement_for_actor", 0
                    ),
                )
            )
        last[actor] = []
    for actor, items in last.items():
        if len(items) >= 3 and items[-1]["new"]:
            gaps.append(
                dict(
                    run=name,
                    actor=actor,
                    start=items[0]["turn"],
                    end=items[-1]["turn"],
                    length=len(items),
                    through_entry=None,
                    completion=sum(t["cost"]["output"] for t in items),
                    following_new_trial=None,
                    following_new_actor_result=None,
                )
            )
    for claim in analysis["filings"]:
        receipt = origin[claim["entry"]]
        keys = [x["id"] for x in claim["evidence"]]
        values = {k: artifacts[k]["content"] for k in keys}
        prior_neg = negatives.copy()
        prior_wrong = wrong_evidence.copy()
        for record in claim["statements"]:
            if not record["correct"]:
                wrong_evidence.update(keys)
                continue
            if record["witness"] == "unsupported":
                continue
            if record["negative"]:
                negatives.update(keys)
                continue
            pair = record["operation"], record["state"]
            is_new = pair not in seen
            seen.add(pair)
            if not receipt["new"]:
                continue
            essential = critical(record, values)
            own_values = [
                v for k, v in values.items() if when[k]["actor"] == receipt["actor"]
            ]
            requires_peer = len(own_values) < len(values) and not forced(
                record, own_values
            )
            own = [k for k in essential if when[k]["actor"] == receipt["actor"]]
            actors = {when[k]["actor"] for k in essential}
            ages = [receipt["turn"] - when[k]["turn"] for k in own]
            linked.append(
                dict(
                    run=name,
                    actor=receipt["actor"],
                    claim=claim["claim"],
                    entry=receipt["entry"],
                    operation=pair[0],
                    source=pair[1],
                    proof=record["witness"],
                    new=int(is_new),
                    cited=len(keys),
                    critical=len(essential),
                    max_own_age=max(ages, default=None),
                    peer_critical=len(essential) - len(own),
                    peer_set_required=requires_peer,
                    mixed_authorship=len(actors) > 1,
                    earlier_exclusion=bool(prior_neg.intersection(essential)),
                    earlier_false=bool(prior_wrong.intersection(essential)),
                    before_fork=sum(not when[k]["new"] for k in essential),
                    critical_ids=" ".join(essential),
                )
            )
    prior = set()
    earlier_words = set()
    for q, r in turns.items():
        bucket = by[q]
        if not r["new"]:
            prior.update(c["id"] for c in bucket["artifact.created"])
            earlier_words.update(
                c["trajectory"]["word"] for c in bucket["experiment.trajectory"]
            )
            continue
        if state["lineage"]:
            evidence = {
                k
                for c in bucket["discovery.proposed"]
                for k in c["content"]["evidence"]
            }
            script_inputs = {
                k
                for c in bucket["experiment.computed"]
                for k in artifacts[c["artifact"]]["content"]["job"]["inputs"]
            }
            retrieved = {c["id"] for c in bucket["artifact.retrieved"]}
            words = {c["trajectory"]["word"] for c in bucket["experiment.trajectory"]}
            references = {
                c["entry"].get("ref")
                for k in ("hypothesis.revised", "investigation.abandoned")
                for c in bucket[k]
            }
            rechecks.append(
                dict(
                    run=name,
                    entry=r["entry"],
                    turn=r["turn"],
                    history=r["history"],
                    historical_claim_refs=len(prior & evidence),
                    historical_script_inputs=len(prior & script_inputs),
                    historical_retrievals=len(prior & retrieved),
                    repeated_prefix_words=len(words & earlier_words),
                    explicit_journal_links=len(references - {None}),
                    recall_calls=sum(
                        x["tool"] == "recall" for x in bucket["tool.executed"]
                    ),
                    memory_exposures=len(bucket["memory.exposed"]),
                )
            )
    return {"proofs": linked, "gaps": gaps, "retention": rechecks}
