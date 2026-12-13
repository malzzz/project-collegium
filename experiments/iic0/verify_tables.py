"""Standalone arithmetic cross-check of the shareable projection. Standard library only.

This test has no event-store, Langfuse, service, package or model access. It
cannot certify whether the private evidence supports a particular claim.
"""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


def check(valid, name):
    if not valid:
        raise ValueError("inconsistent " + name)


def load(folder, table):
    with (folder / (table + ".csv")).open(newline="") as f:
        return list(csv.DictReader(f))


def unique(rows, key="entry"):
    result = {r[key]: r for r in rows}
    check(len(result) == len(rows), key)
    return result


def origin(curve):
    first = unique([r for r in curve if r["segment"] == "1"])
    copies = 0
    for r in curve:
        if r["segment"] == "1":
            continue
        check(r["segment"] == "0", "segment flag")
        old = first[r["entry"]]
        check(
            r["run"] != old["run"]
            and all(v == old[k] for k, v in r.items() if k not in {"segment", "run"}),
            "shared-prefix grant",
        )
        copies += 1
    return first, copies


def verify(folder):
    def meta(key):
        return json.loads((folder / (key + ".json")).read_text())

    def table(key):
        return load(folder, key)

    curve = table("curves")
    calls, copies = origin(curve)
    performance = unique(table("performance"))
    check(
        calls.keys() == performance.keys() == unique(table("activity")).keys(),
        "attempt set",
    )
    conditions = unique(table("trajectories"), "run")
    track = defaultdict(Counter)
    by_stage = defaultdict(Counter)
    at = defaultdict(Counter)
    periods = defaultdict(Counter)
    memberships = defaultdict(set)
    for p in table("proofs"):
        check(p["proof"] in ("direct", "indirect"), "proof class")
        memberships[p["entry"]].add((p["operation"], p["source"]))
    dimensions = (
        "attempts",
        "logical",
        "output",
        "output_charged",
        "fresh",
        "cached",
        "reported_input",
        "occupancy_ms",
        "unknown",
    )
    for r in curve:
        k = r["entry"]
        run = r["run"]
        perf = performance[k]
        p = track[run]
        delta = Counter(
            attempts=1,
            logical=int(r["context"]),
            output=int(r["generated"] or 0),
            fresh=int(r["fresh_input"] or 0),
            cached=int(perf["cache"] or 0),
            reported_input=int(r["context"]) if r["generated"] else 0,
            unknown=int(not r["generated"]),
            output_charged=int(r["charged_output"]) - p["output_charged"],
            occupancy_ms=int(r["occupancy_ms"]) - p["occupancy_ms"],
        )
        check(
            delta["fresh"] + delta["cached"] == delta["reported_input"]
            and delta["output_charged"] >= delta["output"]
            and delta["occupancy_ms"] > 0,
            "token split",
        )
        check(
            int(perf["measured"]) == delta["logical"]
            and perf["generated"] == r["generated"]
            and delta["logical"] + delta["output_charged"]
            == int(perf["debit"])
            == int(perf["reserved"]) - int(perf["release"]),
            "debit, quote or release",
        )
        check(
            delta["output_charged"]
            == (int(perf["hold"]) - 1 if delta["unknown"] else delta["output"]),
            "completion charge",
        )
        previous = p["supported"]
        p.update(delta)
        check(
            all(
                int(r[key] or 0) == p[key]
                for key in ("logical", "output", "reported_input", "cached", "fresh")
            )
            and int(r["unknown_so_far"]) == p["unknown"],
            "cumulative curve",
        )
        p["supported"] = int(r["supported"])
        check(previous <= p["supported"] <= 16, "discovery monotonicity")
        if r["segment"] == "1":
            check(perf["run"] == run, "grant owner")
            at[run].update(delta)
            by_stage[perf["stage"]].update(delta)
    for row in table("periods"):
        periods[row["run"]].update(
            {k: int(row[k]) for k in ("attempts", "logical", "output", "fresh")}
        )
    credited = defaultdict(set)
    for r in curve:
        credited[r["run"]].update(memberships[r["entry"]])
        check(len(credited[r["run"]]) == int(r["supported"]), "distinct proof count")
    check(at.keys() == periods.keys() == conditions.keys(), "condition set")
    for name, t in conditions.items():
        check(
            all(int(t.get(k) or 0) == at[name][k] for k in dimensions),
            "condition spend",
        )
        check(
            all(value == at[name][k] for k, value in periods[name].items()),
            "period spend",
        )
        check(int(t["final_supported"]) == track[name]["supported"], "endpoint")
    direct = meta("direct")
    ids = list(map(int, calls)) + [x["entry"] for x in direct]
    check(sorted(ids) == list(range(1, len(ids) + 1)), "generation identities")
    for r in direct:
        by_stage["direct"].update({k: r.get(k, 0) for k in dimensions})
    a = meta("accounting")
    check(a["by_stage"].keys() == by_stage.keys(), "stage names")
    for stage, c in by_stage.items():
        check(
            all(c[k] == a["by_stage"][stage].get(k, 0) for k in dimensions),
            "stage totals",
        )
    total = sum(by_stage.values(), Counter())
    check(
        [total[k] for k in ("attempts", "logical", "output_charged", "occupancy_ms")]
        == a["charged"]
        and [len(ids) - total["unknown"], total["reported_input"], total["output"]]
        == a["observed"],
        "series totals",
    )
    receipt = meta("readback")
    check(
        receipt["generations"] == len(ids)
        and receipt["observed_usage"] == a["observed"][1:]
        and receipt["seen"] == meta("wire")["observations"]
        and not any(
            receipt[k] for k in ("unexpected", "duplicates", "missing", "mismatch")
        ),
        "telemetry totals",
    )
    return dict(
        runs=len(conditions),
        unique=len(ids),
        inherited_grant_rows=copies,
        totals=dict(total),
        traces=receipt["traces"],
        observations=receipt["seen"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tables", type=Path)
    print(json.dumps(verify(p.parse_args().tables), indent=2, sort_keys=True))
