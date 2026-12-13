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
