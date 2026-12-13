"""A selected pre-exposure, match, certificate gap and later evidence acquisition.

All data remain private. No grading rule or permission is changed. This case
does not identify what the recipient would have done without the message.
"""

import argparse
import json
import re
from pathlib import Path

from cases import exercise, receipt
from continuity import literal_vectors
from controls import cli, compact, require
from diagnostics import events, group, statements, truth
from followthrough import assignments
from hidden_wheel import trace
from history_audit import load, verify
from paths import pair_count, resolve
from q6_report import read_provider


def resolve_own(words):
    readings = tuple(sorted(words.items()))
    return dict(
        distinct_words=len(words),
        pairs=pair_count(readings),
        forced=sum(len(v) == 1 for v in resolve(readings).values()),
    )


def examine(base):
    db = base / "research/c1.sqlite"
    raw = events(db)
    state = cli(db, "inspect", "state")
    actor = "r2"
    require(state["config"]["seed"] == 660097, "wrong community")
    world = truth(660097)
    grade = statements(db, state)
    rows = read_provider(base)
    by = group(raw)
    acts = [
        e["cause"]
        for e in raw
        if e["kind"] == "institution.settled" and e["actor"] == actor
    ]
    require(
        len(acts) == 24 and all(by[t]["agent.response"] for t in acts),
        "attempt alignment drift",
    )

    def at(turn):
        return by[acts[turn - 1]]

    def request(turn):
        return at(turn)["provider.dispatch"][0]

    require(
        not any(at(t)["artifact.retrieved"] for t in range(1, 25)),
        "additional evidence route",
    )
    own = {}
    contacts = []
    prior = {}
    for t in range(1, 25):
        block = at(t)
        request_id = request(t)["entry"]
        packets = block["message.exposed"]
        if t <= 14:
            body = json.loads(request(t)["body"])
            without = [
                m
                for m in body["messages"]
                if m["role"] != "user" or not isinstance(m["content"], str)
            ]
            require(
                not any(literal_vectors(compact(without), world).values()),
                "visible earlier complete vector",
            )
        if packets:
            rendered = load(base / "renders" / f"{request_id}.json.gz")
            verify(rows[request_id], rendered)
            for packet in packets:
                msg = state["messages"][packet["id"]]
                require(
                    packet["rendered"] in rendered["prompt"],
                    "missing rendered exposure",
                )
                copies = literal_vectors(msg["text"], world)
                contacts.append(
                    dict(
                        turn=t,
                        entry=request_id,
                        author=msg["sender"],
                        message=packet["id"],
                        complete_vectors=sum(bool(n) for n in copies.values()),
                        attachments=len(msg["refs"]),
                    )
                )
        if t in (14, 15, 16, 19, 21):
            prior[t] = dict(own)
        for v in block["experiment.trajectory"]:
            r = v["trajectory"]
            require(trace(world, r["word"]) == r["bits"], "bad trace")
            own[r["word"]] = r["bits"]
    require(
        [c["turn"] for c in contacts] == [14, 15, 21]
        and all(c["complete_vectors"] == 2 for c in contacts),
        "different peer information",
    )
    require(
        prior[14] == prior[15] == prior[16] == prior[19], "new evidence before filing"
    )
    before = resolve_own(prior[14])
    after = resolve_own(prior[21])
    require(
        (before["pairs"], before["forced"], after["pairs"], after["forced"])
        == (576, 6, 1, 16),
        "changed identification",
    )
    # Parse fixed data literals from two independently re-executed programs.
    first, job = exercise(db, acts[13], at(14))
    args = assignments(job["job"]["script"], ["f", "A", "B", "obs"])
    obs = args.pop("obs")
    candidate = dict(sensor=args["f"], A=args["A"], B=args["B"])
    require(
        candidate == world
        and len(obs) == 18
        and all(prior[14].get(k) == v for k, v in obs)
        and job["stdout"]["text"].splitlines()
        == [f"{k} {v} {trace(candidate, k)} True" for k, v in obs],
        "changed comparison",
    )
    require(
        any(
            r.get("result", {}).get("artifact") == first["artifact"]
            for r in receipt(request(15)["body"])
        ),
        "comparison result unavailable",
    )
    later, j = exercise(db, acts[17], at(18))
    predictions = dict(re.findall(r"(?m)^([ABT]+) ([01]+)$", j["stdout"]["text"]))
    require(
        len(predictions) == 16
        and all(trace(candidate, k) == v for k, v in predictions.items())
        and any(
            r.get("result", {}).get("artifact") == later["artifact"]
            for r in receipt(request(19)["body"])
        ),
        "prediction drift",
    )
    new = set(prior[21]) - set(prior[19])
    require(len(new) == len(at(19)["experiment.trajectory"]) == 10, "different recheck")
    filings = []
    for turn in (15, 16, 21):
        for c in at(turn)["discovery.proposed"]:
            refs = c["content"]["evidence"]
            scores = [x for x in grade if x["claim"] == c["id"]]
            require(
                all(state["artifacts"][k]["owner"] == actor for k in refs)
                and len(scores) == 8
                and all(r["correct"] and not r["negative"] for r in scores),
                "different submitted result",
            )
            filings.append(
                dict(
                    turn=turn,
                    entry=request(turn)["entry"],
                    claim=c["id"],
                    correct=len(scores),
                    supported=sum(x["witness"] != "unsupported" for x in scores),
                    own_raw=len(refs),
                )
            )
    require([c["supported"] for c in filings] == [3, 3, 8, 8], "changed support")
    # A late recheck can be wrong even after the original evidence forced a
    # unique answer. Check the failed program without treating it as a claim.
    (failed,) = at(24)["experiment.computed"]
    replay = cli(db, "reproduce", failed["artifact"])
    require(
        replay["environment_matched"]
        and replay["outputs_matched"]
        and failed["exit_code"] == 1
        and "AssertionError" in failed["stderr"]["text"],
        "terminal job changed",
    )
    job = assignments(
        replay["result"]["job"]["script"], ["f", "A", "B", "probes", "observed", "trip"]
    )
    require(
        job["f"] == world["sensor"]
        and all(job[k] == world[k] for k in ("A", "B"))
        and len(job["observed"]) == 16
        and all(own.get(k) == v for k, v in job["observed"].items()),
        "terminal evidence mismatch",
    )
    mismatch = []
    for word, bits in job["observed"].items():
        source, op = job["probes"][word]
        selected = job["trip"][tuple(map(int, bits[-3:]))]
        if selected != world[op][source]:
            mismatch.append((word, source, op, selected))
    require(
        mismatch == [("T" * 8 + "BTT", 7, "B", world["B"][0])]
        and [
            g["witness"]
            for g in grade
            if g["claim"] == filings[-1]["claim"] and g["state"] == 7
        ]
        == ["indirect"],
        "unexpected recheck discrepancy",
    )
    return dict(
        head=raw[-1]["hash"],
        recipient=actor,
        before=before,
        exposures=contacts,
        comparison=first,
        checked_earlier_records=len(obs),
        filed=filings,
        forward_check=later,
        correct_predictions=len(predictions),
        new_words_for_actor=len(new),
        on_predicted_words=len(set(predictions) & new),
        after=after,
        terminal_recheck=dict(
            entry=request(24)["entry"],
            artifact=failed["artifact"],
            exact_reproduction=True,
            expected_source=7,
            observed_ticks=8,
            actual_source=0,
            other_entries_correct=15,
            earlier_proof="indirect",
        ),
        peer_artifact_retrievals=0,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--reproduce", required=True, action="store_true")
    a = p.parse_args()
    print(json.dumps(examine(a.base.resolve()), indent=2, sort_keys=True))
