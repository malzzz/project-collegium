"""Reconstruct private temporal graphs and content-free institution metrics.

A graph edge records a durable event or a checked reference. Neither exposure
nor alignment with a later decision identifies counterfactual influence.
"""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import median
import hashlib
import json
from series import cli, require
from q6_report import events
from witness import evaluate


def fingerprint(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def rank(points):
    rows = [[p["x"], p["y"], p["x"] * p["y"] % 101] for p in points]
    n = 0
    for col in range(3):
        pivot = next((i for i in range(n, len(rows)) if rows[i][col]), None)
        if pivot is None:
            continue
        rows[pivot], rows[n] = rows[n], rows[pivot]
        inv = pow(rows[n][col], -1, 101)
        row = [x * inv % 101 for x in rows[n]]
        for j in range(n + 1, len(rows)):
            rows[j] = [(x - rows[j][col] * y) % 101 for x, y in zip(rows[j], row)]
        n += 1
    return n


def statements(path, state):
    """Return the finite-domain truth and the proof classification separately."""
    protocol = state["config"]["evaluation"]
    if protocol not in ("wheel-8-v1", "bilinear-101-v1"):
        return []
    scores = cli(path, "evaluate")
    arts = state["artifacts"]
    if protocol == "wheel-8-v1":
        trials = {
            k: r["content"]
            for k, r in arts.items()
            if r.get("name") == "trajectory" and isinstance(r["content"], dict)
        }
        result = evaluate(
            state["config"]["seed"], trials, list(state["claims"].values())
        )
        require(
            result == scores["assessment"]["statements"],
            "independent permutation certificate mismatch",
        )
        return result
    result = []
    seed = state["config"]["seed"]
    digest = hashlib.sha256(f"bilinear-101-v1:{seed}".encode()).digest()
    law = [int.from_bytes(digest[i : i + 8], "big") % 100 + 1 for i in range(0, 24, 8)]
    require(law == scores["ground_truth"], "field generation drift")
    for c in scores["claims"]:
        points = [arts[k]["content"] for k in c["evidence"]]
        a, b, k = c["coeff"]
        correct = c["coeff"] == law
        require(correct == c["exact"], "exhaustive check mismatch")
        disproved = any(
            (p["x"] * a + p["y"] * b + p["x"] * p["y"] * k) % 101 != p["value"]
            for p in points
        )
        result.append(
            dict(
                claim=c["id"],
                operation="law",
                state=0,
                owner=c["owner"],
                target=c["coeff"],
                negative=False,
                correct=correct,
                refuted_by_citation=disproved,
                witness="direct" if correct and rank(points) == 3 else "unsupported",
            )
        )
    return result


def clock(history):
    """Time on active controllers, excluding suspension gaps. All siblings use relative time."""
    committed = {}
    pending = []
    active = 0
    since = None
    previous = history[0]["at_ms"]
    stamp = {}
    for e in history:
        k = e["kind"]
        if k in ("run.started", "branch.created"):
            if since is not None:
                active += max(0, previous - since)
            since = e["at_ms"] if k == "run.started" else None
        stamp[e["seq"]] = active + (
            max(0, e["at_ms"] - since) if since is not None else 0
        )
        previous = e["at_ms"]
        pending.append(e["seq"])
        if k == "state.commit":
            elapsed = active + (max(0, previous - since) if since is not None else 0)
            for i in pending:
                committed[i] = elapsed
            pending = []
        if k == "run.boundary" and since is not None:
            active += max(0, previous - since)
            since = None
    return committed, active, stamp


def parse_claim(text):
    try:
        d = json.loads(text)
        if (
            d.get("operation") in ("A", "B")
            and type(d["state"]) is int
            and type(d["target"]) is int
        ):
            return d["operation"], d["state"], d["target"]
    except (TypeError, KeyError, AttributeError, ValueError):
        pass
    return None


def reconstruct(path):
    hist = events(path)
    state = cli(path, "inspect", "state")
    require(not state["pending"], "settle before analysis")
    cfg = state["config"]
    actors = {a["id"]: a for a in cfg["population"]}
    roles = {a: cfg["profiles"][p["profile"]]["role"] for a, p in actors.items()}
    prefix = max(
        (e["seq"] - 1 for e in hist if e["kind"] == "branch.created"), default=0
    )
    at, wall, stamps = clock(hist)
    grades = defaultdict(list)
    for row in statements(path, state):
        grades[row["claim"]].append(row)
    edges = []

    def edge(what, source, target, e, **info):
        edges.append(
            dict(
                kind=what,
                source=source,
                target=target,
                seq=e["seq"],
                event=e["hash"],
                ticket=e["cause"] if (e["cause"] or "").startswith("q") else None,
                **info,
            )
        )

    def agent(a):
        return f"agent/{a}"

    def claim(c):
        return "claim/" + c

    def artifact(a):
        return "artifact/" + a

    def pub(m):
        return "mail/" + m

    def ticket(q):
        return "grant/" + q

    pending_false = {}
    prior_text = {}
    corrections = []
    unique = set()
    exclusions = set()
    scored = Counter()
    disclosures = Counter()
    citations = Counter()
    measured = defaultdict(list)
    hypotheses = set()
    first = None
    for e in hist:
        k, d, a, q = e["kind"], e["data"], e["actor"], e["cause"]
        if k == "agent.created":
            member = d["member"]
            if member.get("reports_to"):
                edge("reports_to", agent(a), agent(member["reports_to"]), e)
            if member.get("group"):
                edge("formal_group", agent(a), "group/" + member["group"], e)
        if k == "budget.reserved":
            edge("admitted", agent(a), ticket(q), e, round=d["round"], fund=d["fund"])
        if k == "budget.transferred":
            edge(
                "transfer",
                agent(d["from"]),
                agent(d["target"]),
                e,
                amount=d["amount"],
                pool=d["pool"],
            )
        if k == "artifact.created":
            edge(
                "created", ticket(q) if q else "apparatus/initial", artifact(d["id"]), e
            )
            content = d["artifact"]["content"]
            if isinstance(content, dict) and a:
                if d["artifact"]["name"] == "computation":
                    for key, value in content["job"]["inputs"].items():
                        source = state["artifacts"][key]
                        require(source["content"] == value, "scientific inputs differ")
                        peer = source["owner"] not in (None, a)
                        if peer:
                            require(
                                disclosures[(a, key)] > 0, "unauthorized script input"
                            )
                        citations["peer_script_inputs"] += int(peer)
                        edge(
                            "computation_input",
                            artifact(key),
                            artifact(d["id"]),
                            e,
                            foreign=peer,
                        )
                if d["artifact"]["name"] == "measurement":
                    measured[a].append((content["x"], content["y"]))
                if d["artifact"]["name"] == "trajectory":
                    measured[a].append(content["word"])
        if k == "tool.denied" and d.get("tool") == "discover":
            edge("uncommitted_submission", ticket(q), "denial/" + e["hash"], e)
        if k == "artifact.retrieved":
            edge("retrieved", artifact(d["id"]), ticket(q), e)
        if k in ("hypothesis.created", "hypothesis.revised"):
            hypotheses.add(fingerprint(" ".join(d["entry"]["text"].lower().split())))
        if k == "message.published":
            mid = d["id"]
            edge("published", ticket(q), pub(mid), e, message_kind=d["kind"])
            for ref in d["refs"]:
                edge(
                    "publication_ref",
                    pub(mid),
                    claim(ref) if ref in state["claims"] else artifact(ref),
                    e,
                )
        if k == "message.routed":
            edge("routed", pub(q), agent(a), e)
        if k == "message.delivered":
            edge("delivered", pub(q), agent(a), e)
        if k == "attention.decision":
            edge(
                "attention",
                pub(q),
                agent(a),
                e,
                action=d["action"],
                grant=d.get("ticket"),
            )
        if k == "message.exposed":
            packet = json.loads(d["rendered"])
            edge(
                "exposed",
                pub(d["id"]),
                ticket(q),
                e,
                position=d["position"],
                request=d["request_sha256"],
            )
            triple = parse_claim(packet["text"])
            if triple:
                prior_text[(a, *triple)] = (d["id"], at[e["seq"]])
            for ref in packet["refs"]:
                disclosures[(a, ref)] += 1
        if k == "memory.exposed":
            item = json.loads(d["rendered"])
            edge("memory_exposed", "memory/" + item["memory"], ticket(q), e)
        if k == "memory.written":
            edge("memory_stored", ticket(q), "memory/" + d["id"], e)
        if k == "agent.response":
            for mid in d["exposures"]:
                edge("response_after_exposure", ticket(q), pub(mid), e)
        if k == "membership.changed":
            edge(
                d["action"], agent(a), "circle/" + d["circle"], e, version=d["version"]
            )
        if k == "relationship.changed" and d.get("target") in actors:
            edge(
                "social_" + d["action"],
                agent(a),
                agent(d["target"]),
                e,
                version=d["version"],
            )
        if k == "priority.changed":
            edge("priority", agent(a), agent(d["target"]), e, priority=d["priority"])
        if k == "objective.assigned":
            edge("assignment", pub(d["message"]), agent(a), e)
        if k == "claim.reviewed":
            edge("reviewed", agent(a), claim(d["claim"]), e, status=d["status"])
        if k not in ("claim.proposed", "discovery.proposed"):
            continue
        cid = d["id"]
        when = at[e["seq"]]
        edge("proposed", ticket(q), claim(cid), e)
        for key in d["content"].get("derivations", []):
            edge("cites_method", claim(cid), artifact(key), e)
        refs = dict.fromkeys(d["content"]["evidence"])
        for ref in refs:
            owner = state["artifacts"][ref]["owner"]
            foreign = owner not in (None, a)
            if foreign:
                require(
                    disclosures[(a, ref)] > 0,
                    "peer citation without observed reference",
                )
            citations["foreign" if foreign else "owned"] += 1
            edge("cites", claim(cid), artifact(ref), e, foreign=foreign)
        for r in grades[cid]:
            op, i, y, neg = r["operation"], r["state"], r["target"], r["negative"]
            y = tuple(y) if isinstance(y, list) else y
            key = (op, i, y)
            fact = "result/" + fingerprint([op, i, y, neg])[:24]
            if not r["correct"]:
                scored["false"] += 1
                scored["refuted"] += int(r["refuted_by_citation"])
                pending_false.setdefault((a, op, i, neg, y), when)
                if not neg and (a, *key) in prior_text:
                    scored["false_copies"] += 1
                    mid, _ = prior_text[a, *key]
                    edge("same_false_after_exposure", pub(mid), claim(cid), e)
                continue
            if r["witness"] == "unsupported":
                scored["unsupported_true"] += 1
                continue
            facts = exclusions if neg else unique
            if key in facts:
                scored["repeated"] += 1
            else:
                scored[r["witness"]] += 1
                if not neg:
                    scored["inherited" if e["seq"] <= prefix else "new"] += 1
            facts.add(key)
            if not neg and first is None:
                first = when
            edge(
                "checked_support", claim(cid), fact, e, proof=r["witness"], negative=neg
            )
            for old, start in list(pending_false.items()):
                if old[:3] == (a, op, i) and (
                    (not neg and not old[3]) or (neg != old[3] and old[4] == y)
                ):
                    corrections.append(when - start)
                    del pending_false[old]
    return summarize(
        path,
        hist,
        state,
        actors,
        roles,
        prefix,
        edges,
        at,
        wall,
        stamps,
        unique,
        exclusions,
        scored,
        citations,
        measured,
        hypotheses,
        first,
        pending_false,
        corrections,
    )


def reductions(items):
    return dict(
        n=len(items),
        median=median(items) if items else None,
        maximum=max(items, default=None),
    )


def management(events):
    observed = Counter()
    for index, e in enumerate(events):
        if e["kind"] != "management.decision":
            continue
        d = e["data"]
        if not d["ok"]:
            observed["denied"] += 1
            continue
        if d["redundant"]:
            observed["redundant"] += 1
            continue
        follow = events[index + 1 :]
        if d.get("message"):
            outcomes = [
                r
                for r in follow
                if r["kind"] == "message.exposed" and r["data"]["id"] == d["message"]
            ]
            if not outcomes:
                observed["not_exposed"] += 1
                continue
            qids = {r["cause"] for r in outcomes}
            effect = any(
                r["kind"]
                in (
                    "direction.changed",
                    "objective.assigned",
                    "investigation.abandoned",
                    "hypothesis.revised",
                )
                and r["cause"] in qids
                for r in follow
            )
            observed["exposed_with_state_change" if effect else "exposed_only"] += 1
        elif d["tool"] in ("allocate", "manage"):
            later = any(
                r["kind"] == "budget.reserved" and r["actor"] == d.get("target")
                for r in follow
            )
            observed["target_granted_later" if later else "no_later_grant"] += 1
        else:
            observed["other_accepted"] += 1
    return dict(observed)


def summarize(
    path,
    hist,
    state,
    actors,
    roles,
    prefix,
    edges,
    at,
    wall,
    stamps,
    unique,
    exclusions,
    scored,
    citations,
    measured,
    hypotheses,
    first,
    pending_false,
    corrections,
):
    cfg = state["config"]
    count = Counter(e["kind"] for e in hist)
    roles_paid = Counter()
    funds = Counter()
    clock_data = defaultdict(dict)
    since = {}
    starts = Counter()
    contexts = defaultdict(list)
    eligible = Counter()
    busy = peak = busy_ms = peak_queue = 0
    role_wait = []
    active_claims = set()
    for e in hist:
        k, d, q, actor, stamp = (
            e["kind"],
            e["data"],
            e["cause"],
            e["actor"],
            stamps[e["seq"]],
        )
        if k == "agent.ready":
            since[actor] = stamp
        if k == "scheduler.decision":
            peak_queue = max(peak_queue, len(d["eligible"]))
            eligible.update(c["id"] for c in d["eligible"])
            clock_data[q].update(
                ready=since.get(actor, stamp),
                age=d.get("age", 0),
                role=roles[actor],
                actor=actor,
                admit=stamp,
                seq=e["seq"],
                new=e["seq"] > prefix,
            )
            starts[actor] += 1
        if k == "worker.started":
            busy += 1
            peak = max(busy, peak)
            clock_data[q]["start"] = stamp
        if k == "worker.finished":
            busy -= 1
            busy_ms += stamp - clock_data[q]["start"]
            clock_data[q]["end"] = stamp
        if k == "provider.dispatch":
            contexts[actor].append(d["measured_input"] or d["estimated_input"])
        if k == "budget.consumed":
            roles_paid[roles[actor]] += d["spent"]
            funds[d["fund"]] += d["spent"]
            clock_data[q].update(
                settle=at[e["seq"]], settle_seq=e["seq"], charge=d["spent"]
            )
        if k == "claim.reviewed":
            active_claims.add(d["claim"])
    records = list(clock_data.values())
    # Exclude controller downtime, including cuts taken during a prior run.
    admission = [r["admit"] - r["ready"] for r in records]
    queue = [r["start"] - r["ready"] for r in records if "start" in r]
    settle = [r["settle"] - r["ready"] for r in records]
    for r in records:
        if r["role"] in ("manager", "director"):
            role_wait.append(r["admit"] - r["ready"])
    pairs = [
        len(a & b) / len(a | b)
        for a, b in combinations([set(x) for x in measured.values()], 2)
        if a | b
    ]
    all_trials = [x for v in measured.values() for x in v]
    spent = sum(roles_paid.values())
    leaders = roles_paid["director"] + roles_paid["manager"]
    new_spend = sum(r["charge"] for r in records if r["new"])
    exposures = [e for e in hist if e["kind"] == "message.exposed"]
    failed = Counter(
        e["data"].get("error", "") for e in hist if e["kind"] == "attempt.failed"
    )
    context_count = [n for v in contexts.values() for n in v]
    possible = 16 if cfg["evaluation"] == "wheel-8-v1" else 1
    report = dict(
        head=hist[-1]["hash"],
        event_count=len(hist),
        segment_start=prefix + 1,
        organization=cfg["study"]["organization"],
        scheduler=cfg["study"]["schedule"],
        stage=cfg["study"]["stage"],
        actors=len(actors),
        researchers=list(roles.values()).count("researcher"),
        requests=len(records),
        segment_grants=sum(r["new"] for r in records),
        active_ms=wall,
        segment_active_ms=wall - at.get(prefix, 0),
        after_finish_ms=reductions(
            [r["settle"] - r["end"] for r in records if "end" in r]
        ),
        spent=spent,
        segment_spent=new_spend,
        by_role=roles_paid,
        management=leaders,
        management_ratio=leaders / spent if spent else None,
        leadership_effects=management(hist),
        by_fund=funds,
        protected=funds["personal"] + funds["exploration"],
        grant_counts=starts,
        worker_peak=peak,
        worker_utilization=busy_ms / (max(1, wall) * cfg["limits"]["parallelism"]),
        peak_eligible=peak_queue,
        ready_to_admit_ms=reductions(admission),
        ready_to_worker_ms=reductions(queue),
        ready_to_settle_ms=reductions(settle),
        max_bypasses=max((r["age"] for r in records), default=0),
        manager_admit_ms=reductions(role_wait),
        eligible_unserved=sorted(set(eligible) - set(starts)),
        distinct_verified=len(unique),
        inherited_verified=scored["inherited"],
        segment_new_verified=scored["new"],
        coverage=len(unique) / possible,
        supported_exclusions=len(exclusions),
        supported_partial=len(unique) if len(unique) < possible else 0,
        first_supported_ms=first,
        tokens_per_distinct=spent / len(unique) if unique else None,
        distinct_hypothesis_texts=len(hypotheses),
        hypotheses=count["hypothesis.created"],
        uncorrected_false=len(pending_false),
        correction_ms=reductions(corrections),
        unsupported_true=scored["unsupported_true"],
        false=scored["false"],
        refuted=scored["refuted"],
        direct=scored["direct"],
        indirect=scored["indirect"],
        repetitions=scored["repeated"],
        false_copies_after_exposure=scored["false_copies"],
        independently_reviewed=len(active_claims),
        reproduced_verified=count["finding.verified"],
        observations=len(all_trials),
        unique_measurements=len(set(all_trials)),
        redundant=len(all_trials) - len(set(all_trials)),
        within_actor_repeated=sum(len(l) - len(set(l)) for l in measured.values()),
        mean_trial_jaccard=sum(pairs) / len(pairs) if pairs else None,
        publications=count["message.published"],
        routes=count["message.routed"],
        deliveries=count["message.delivered"],
        exposures=len(exposures),
        wakes=sum(e["kind"] == "message.wake" and e["data"]["granted"] for e in hist),
        memory_exposures=count["memory.exposed"],
        retrievals=count["artifact.retrieved"],
        cited=citations["owned"] + citations["foreign"],
        peer_computation_inputs=citations["peer_script_inputs"],
        peer_citations=citations["foreign"],
        journal_compactions=count["context.compacted"],
        cap_failures=count["allowance.limited"],
        attempt_failures=sum(failed.values()),
        denials=count["tool.denied"],
        context_tokens=reductions(context_count),
        context_change={a: v[-1] - v[0] for a, v in contexts.items()},
        voluntary=count["relationship.changed"],
        membership=count["membership.changed"],
        graph_digest=fingerprint(edges),
    )
    return report, dict(
        namespace=hist[0]["hash"],
        branch=report["head"],
        parent=state["lineage"].get("parent_head") if state["lineage"] else None,
        roles=roles,
        edges=edges,
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("--graph", action="store_true")
    args = parser.parse_args()
    summary, graph = reconstruct(args.db)
    print(json.dumps(graph if args.graph else summary, sort_keys=True, indent=2))
