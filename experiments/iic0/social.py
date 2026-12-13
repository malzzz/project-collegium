"""Describe voluntary opportunities without claiming that exposure caused an effect."""

import json
from collections import Counter, defaultdict

from controls import require
from diagnostics import clock


def analyze(name, hist, w, analysis):
    if len(w["agents"]) == 1:
        return {}
    participants = {a: Counter() for a in w["agents"]}
    msgs = w["messages"]
    artifacts = w["artifacts"]
    pair = defaultdict(Counter)
    at, _, _ = clock(hist)
    exposed = defaultdict(set)
    referenced = defaultdict(set)
    records = []
    trial_sets = defaultdict(set)
    horizon = w["config"]["limits"]["rounds"]
    turns = {r["q"]: r for r in analysis["curve"] if r["dispatched"]}

    def use(e, key, kind):
        a = e["actor"]
        item = artifacts.get(key, w["claims"].get(key))
        owner = item["owner"]
        if owner is None or owner == a:
            return
        access = exposed[a, key]
        require(access, "peer record without disclosed ID")
        role = participants[a]
        role["peer_" + kind] += 1
        pair[owner, a]["peer_" + kind] += 1
        referenced[a, kind].add(key)
        records.append(
            dict(
                run=name,
                actor=a,
                author=owner,
                kind=kind,
                entry=turns[e["cause"]]["entry"],
                record=key,
                possible_routes=" ".join(sorted(access)),
                route_count=len(access),
            )
        )

    for e in hist:
        actor = e["actor"]
        if actor not in participants:
            continue
        d, k, q = e["data"], e["kind"], e["cause"]
        actor_data = participants[actor]
        if k == "experiment.trajectory":
            word = d["trajectory"]["word"]
            phase = "early" if turns[q]["turn"] <= horizon // 2 else "late"
            first = word.lstrip("T")[:1] or "calibration"
            actor_data[phase + "_" + first] += 1
            trial_sets[actor].add(word)
        elif k == "message.published":
            actor_data["publications"] += 1
            msg = d["kind"]
            actor_data["sent_" + msg] += 1
            actor_data["with_references"] += int(bool(d["refs"]))
            target = d["to"]
            route = (
                target
                if target in ("group", "all", "exchange")
                else ("circle" if target.startswith("circle:") else "direct")
            )
            actor_data["via_" + route] += 1
            if actor_data["publications"] == 1:
                actor_data["first_ms"] = at[e["seq"]]
                actor_data["first_turn"] = turns[q]["turn"]
        elif k in ("message.routed", "message.delivered", "message.exposed"):
            m = msgs[d["id"] if k == "message.exposed" else q]
            kind = k.split(".")[1]
            pair[m["sender"], actor][kind] += 1
            actor_data[kind] += 1
            if k == "message.exposed":
                for ref in json.loads(d["rendered"])["refs"]:
                    exposed[actor, ref].add(m["id"])
        elif k == "artifact.retrieved":
            use(e, d["id"], "retrieve")
        elif k == "experiment.computed":
            for key in artifacts[d["artifact"]]["content"]["job"]["inputs"]:
                use(e, key, "script")
        elif k == "discovery.proposed":
            for key in dict.fromkeys(d["content"]["evidence"]):
                use(e, key, "citation")
        elif k == "relationship.changed":
            actor_data["social_" + d["action"]] += 1
        elif k == "exchange.retrieved":
            actor_data["searches"] += 1
        elif k == "institution.settled" and q in turns:
            t = turns[q]
            actor_data.update(
                {
                    key: t["cost"].get(key, 0)
                    for key in ("output", "logical", "fresh", "attempts")
                }
            )
            actor_data["successful_turns"] += int(t["success"])
            for tool in ("send", "relate", "search", "attend"):
                for suffix in ("attempts", "discarded", "denied"):
                    metric = tool + "_" + suffix
                    actor_data[metric] += t["effects"].get(metric, 0)
            actor_data["own_supported"] = t["actor_supported"]
            actor_data["recoverable"] = t["actor_recoverable"]
    members = []
    for a, m in participants.items():
        m.update(
            distinct_words=len(trial_sets[a]),
            distinct_peer_retrieved=len(referenced[a, "retrieve"]),
            distinct_peer_cited=len(referenced[a, "citation"]),
            distinct_peer_script_inputs=len(referenced[a, "script"]),
        )
        members.append(dict(run=name, actor=a, **m))
    pairs = []
    for actor in participants:
        for recipient in participants:
            if actor == recipient:
                continue
            sets = trial_sets[actor], trial_sets[recipient]
            pairs.append(
                dict(
                    run=name,
                    source=actor,
                    recipient=recipient,
                    shared_words=len(sets[0] & sets[1]),
                    union_words=len(sets[0] | sets[1]),
                    **pair[actor, recipient],
                )
            )
    return dict(members=members, pairs=pairs, peer_use=records)


def intentions(name, hist, w, analysis, ledger):
    """Classify parsed attempts even when a message never reached publication."""
    from diagnostics import group, wire_calls

    if len(w["agents"]) <= 1:
        return []
    members = {m["id"]: m for m in w["config"]["population"]}
    allowed = ("send", "relate", "attend", "search")
    vocab = (
        "observation",
        "hypothesis",
        "negative",
        "contradiction",
        "request",
        "experiment",
        "validation",
        "collaboration",
        "review_request",
        "advertise",
        "recommend",
        "request_review",
        "propose",
        "form",
        "leave",
        "accept",
        "decline",
        "examine",
        "store",
        "defer",
        "ignore",
        "forward",
        "clarify",
    )
    errors = {
        "reference absent at admission": "frozen_reference",
        "no permitted route": "route",
        "reference unavailable": "reference",
        "fanout quota": "fanout",
        "publication quota exhausted": "quota",
        "invalid message kind": "kind",
        "unknown delivery mode": "mode",
        "submission key conflict": "key",
        "mail absent at admission": "mail",
        "proposal absent at admission": "proposal",
    }
    by = group(hist)
    previous = {}
    paid = Counter()
    result = []
    for step in analysis["curve"]:
        if not step["dispatched"]:
            continue
        actor, q = step["actor"], step["q"]
        bucket = by[q]
        row = ledger[step["entry"]]
        prior = previous.get(actor, {})
        if step["new"]:
            calls, _ = wire_calls(row["reply"])
            receipts = {
                d["call"]: d
                for k in ("tool.executed", "tool.denied")
                for d in bucket[k]
            }
            old = None
            for pos, c in enumerate(calls):
                tool = c["name"]
                if tool not in allowed:
                    continue
                args = c["args"]
                dest = args.get("to" if tool == "send" else "target")
                if dest is None:
                    target = None
                elif dest in ("group", "exchange", "all"):
                    target = dest
                elif isinstance(dest, str) and dest in members:
                    target = "self" if dest == actor else "participant"
                elif dest == members[actor].get("group"):
                    target = "named_group"
                elif isinstance(dest, str) and dest.startswith("circle:"):
                    target = "circle"
                else:
                    target = "other"
                value = args.get("kind" if tool == "send" else "action")
                kind = value if value in vocab else None if value is None else "other"
                refs = args.get("refs") if isinstance(args.get("refs"), list) else []
                if old is None:
                    old = {
                        v["id"]
                        for m in json.loads(row["body"])["messages"]
                        for v in m.get("tool_calls", [])
                    }
                ack = receipts.get(c["call"])
                require(bool(ack) == step["success"], "missing social receipt")
                status = (
                    "discarded" if not ack else "accepted" if ack["ok"] else "denied"
                )
                cause = (
                    errors.get(ack["error"], "other") if status == "denied" else None
                )
                message = None
                if status == "accepted" and tool == "send":
                    message = ack["result"]["message"]
                    require(message in w["messages"], "untracked message")
                    if ack["result"].get("duplicate"):
                        status = "duplicate"
                result.append(
                    dict(
                        run=name,
                        actor=actor,
                        entry=step["entry"],
                        position=pos,
                        opportunity=bucket["inference.view"][0]["turn"] + 1,
                        settled_ms=step["ms"],
                        tool=tool,
                        kind=kind,
                        route=target,
                        recipient=dest if target == "participant" else None,
                        prior_actor_output=paid[actor],
                        grant_output=row["completion"],
                        prior_identifiable=prior.get("actor_recoverable", 0),
                        prior_supported=prior.get("actor_supported", 0),
                        outcome=status,
                        reason=cause,
                        message=message,
                        refs=len(refs),
                        refs_matching_prior_call=sum(
                            isinstance(x, str) and x in old for x in refs
                        ),
                    )
                )
        paid[actor] += step["cost"]["output"]
        previous[actor] = step
    return result


def visibility(name, hist, w, analysis):
    """Count exact mail packets repeatedly shown through the full history."""
    from continuity import literal_vectors
    from diagnostics import group, truth

    if len(w["agents"]) <= 1:
        return []
    world = truth(w["config"]["seed"])
    by = group(hist)
    at, _, _ = clock(hist)
    routes = {}
    packets = {}
    for e in hist:
        k, d, a = e["kind"], e["data"], e["actor"]
        if k == "message.routed":
            mid = e["cause"]
            msg = w["messages"][mid]
            v = literal_vectors(msg["text"], world)
            routes[mid, a] = dict(
                run=name,
                message=mid,
                sender=msg["sender"],
                recipient=a,
                kind=msg["kind"],
                routed_ms=at[e["seq"]],
                delivered_ms=None,
                first_entry=None,
                first_turn=None,
                prior_support=None,
                prior_identifiable=None,
                exposures=0,
                packets=0,
                requests=0,
                responses_after_selection=0,
                references=len(msg["refs"]),
                has_A=int(bool(v["A"])),
                has_B=int(bool(v["B"])),
            )
        elif k == "message.delivered":
            routes[e["cause"], a]["delivered_ms"] = at[e["seq"]]
        elif k == "message.exposed":
            packets[a, d["rendered"]] = d["id"]
            routes[d["id"], a]["exposures"] += 1
    previous = {}
    for r in analysis["curve"]:
        if not r["dispatched"]:
            continue
        actor, q = r["actor"], r["q"]
        bucket = by[q]
        if not r["cost"]["unknown"]:
            m = json.loads(bucket["provider.dispatch"][0]["body"])["messages"]
            counted = Counter(
                packets[(actor, t["content"])]
                for t in m
                if t["role"] == "user"
                and isinstance(t["content"], str)
                and (actor, t["content"]) in packets
            )
            for mid, n in counted.items():
                item = routes[mid, actor]
                item["packets"] += n
                item["requests"] += 1
                if not item["first_entry"]:
                    item.update(
                        first_entry=r["entry"],
                        first_turn=bucket["inference.view"][0]["turn"] + 1,
                        prior_support=previous.get(actor, {}).get("actor_supported", 0),
                        prior_identifiable=previous.get(actor, {}).get(
                            "actor_recoverable", 0
                        ),
                    )
            for d in bucket["message.exposed"]:
                require(counted[d["id"]] > 0, "selected message missing from request")
            for response in bucket["agent.response"]:
                for mid in response["exposures"]:
                    routes[mid, actor]["responses_after_selection"] += 1
        previous[actor] = r
    for item in routes.values():
        require(
            item["packets"] >= item["exposures"] >= item["responses_after_selection"],
            "mail appearance mismatch",
        )
    return list(routes.values())
