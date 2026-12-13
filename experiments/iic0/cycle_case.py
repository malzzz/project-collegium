"""C2 after observation. Reconstruct measurement indexing and a peer response.

The interpretation of the prose is an analyst observation. Check its numerical
anchors, exposure positions, and later machine-verifiable comparison separately.
"""

import argparse
import json
from pathlib import Path

from cases import exercise, receipt
from continuity import literal_vectors
from controls import require
from diagnostics import clock, events, group, truth
from followthrough import assignments
from hidden_wheel import trace
from history_audit import load, verify
from paths import resolve
from q6_report import read_provider


def check(base):
    db = base / "research/c2.sqlite"
    hist = events(db)
    by = group(hist)
    rows = read_provider(base)
    elapsed, _, _ = clock(hist)
    world = truth(660097)
    cycle = trace(world, "T" * 8)
    pubs = [e for e in hist if e["kind"] == "message.published"]
    first, response = pubs[:2]
    a, z = first["data"], response["data"]
    require(
        (a["sender"], a["to"], a["kind"]) == ("r1", "all", "hypothesis")
        and (z["sender"], z["to"], z["kind"]) == ("r2", "r1", "observation")
        and not a["refs"]
        and not z["refs"],
        "unexpected routes",
    )
    require(
        cycle[0] == cycle[8] != cycle[7]
        and cycle[:8] in a["text"]
        and "8th" in a["text"]
        and cycle in z["text"]
        and "9th" in z["text"]
        and all(literal_vectors(z["text"], world).values()),
        "unexpected message anchors",
    )
    prior = [
        e
        for e in hist[: first["seq"] - 1]
        if e["kind"] == "experiment.trajectory"
        and e["data"]["trajectory"]["word"] == "T" * 8
    ]
    require(
        {e["actor"] for e in prior} == {"r0", "r1", "r2", "r3"}
        and all(e["data"]["trajectory"]["bits"] == cycle for e in prior),
        "missing prior tick evidence",
    )

    def exposure(m, actor):
        e = next(
            e
            for e in hist
            if e["kind"] == "message.exposed"
            and e["actor"] == actor
            and e["data"]["id"] == m["id"]
        )
        packet = e["data"]["rendered"]
        b = by[e["cause"]]
        index = b["provider.dispatch"][0]["entry"]
        r = rows[index]
        template = load(base / "renders" / f"{index}.json.gz")
        verify(r, template)
        require(
            json.loads(packet)["text"] == m["text"]
            and packet in template["prompt"]
            and b["agent.response"],
            "absent effective exposure",
        )
        return dict(
            actor=actor,
            entry=index,
            turn=b["inference.view"][0]["turn"] + 1,
            ticket=e["cause"],
            settled_ms=elapsed[e["seq"]],
        )

    caught = exposure(a, "r2")
    returned = exposure(z, "r1")
    q = returned["ticket"]
    require(
        caught["entry"]
        < by[response["cause"]]["provider.dispatch"][0]["entry"]
        < returned["entry"],
        "exposure order mismatch",
    )
    original = by[first["cause"]]["provider.dispatch"][0]["body"]
    require(
        any(
            r.get("result", {}).get("trajectory", {}).get("bits") == cycle
            for m in json.loads(original)["messages"]
            if m["role"] == "user" and isinstance(m["content"], list)
            for r in json.loads(m["content"][0]["text"])["receipts"]
            if r.get("tool") == "trajectory"
        ),
        "actor lacked earlier receipt",
    )
    earlier = {}
    for e in hist:
        if e["cause"] == q and e["kind"] == "provider.dispatch":
            break
        if e["actor"] != "r1":
            continue
        if e["kind"] == "experiment.trajectory":
            t = e["data"]["trajectory"]
            earlier[t["word"]] = t["bits"]
        if e["kind"] == "provider.dispatch":
            require(
                not any(literal_vectors(e["data"]["body"], world).values()),
                "prior literal answer",
            )
    ref, job = exercise(db, q, by[q])
    p = assignments(job["job"]["script"], ["f", "A", "B", "obs"])
    lines = job["stdout"]["text"].splitlines()
    require(
        dict(sensor=p["f"], A=p["A"], B=p["B"]) == world
        and p["obs"] == earlier
        and len(earlier) == 9
        and all(
            trace(world, k) == v and f"{k} {v} OK" in lines for k, v in earlier.items()
        ),
        "failed later comparison",
    )
    subsequent = next(
        e
        for e in hist
        if e["actor"] == "r1"
        and e["kind"] == "provider.dispatch"
        and e["data"]["entry"] > returned["entry"]
    )
    require(
        any(
            v.get("result", {}).get("artifact") == ref["artifact"]
            for v in receipt(subsequent["data"]["body"])
        ),
        "no receipt after check",
    )
    return dict(
        head=hist[-1]["hash"],
        original=first["cause"],
        original_ms=elapsed[first["seq"]],
        response=response["cause"],
        response_ms=elapsed[response["seq"]],
        publication_gap_ms=elapsed[response["seq"]] - elapsed[first["seq"]],
        prior_tick_observers=sorted({e["actor"] for e in prior}),
        ticks=8,
        readings=len(cycle),
        reset=int(cycle[0]),
        eighth=int(cycle[7]),
        after_eight=int(cycle[8]),
        exposures=[caught, returned],
        prior_sensor_receipt=True,
        earlier_own_words=len(earlier),
        forced_before=sum(
            len(v) == 1 for v in resolve(tuple(sorted(earlier.items()))).values()
        ),
        same_grant_program=ref,
        exact_map_vectors=2,
        measured_checks_passed=len(earlier),
        received_by=subsequent["data"]["entry"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--reproduce", action="store_true", required=True)
    a = p.parse_args()
    print(json.dumps(check(a.base.resolve()), indent=2, sort_keys=True))
