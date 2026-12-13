"""Post hoc verification of selected cases. Never import or evaluate a subject script."""

import argparse
import ast
import json
from pathlib import Path
import re
from panel import WORLDS
from controls import require, cli
from continuity import states
from diagnostics import events, group
from paths import Circuit, pair_count, examine
from witness import truth, trace, support


def load(base, name):
    hist = events(base / "research" / (name + ".sqlite"))
    index = group(hist)

    def ticket(q):
        e = next(
            x for x in hist if x["kind"] == "institution.settled" and x["cause"] == q
        )
        return dict(
            run=name,
            q=q,
            seq=e["seq"],
            event=e["hash"],
            entry=index[q]["provider.dispatch"][0]["entry"],
        )

    return index, ticket


def output(bucket):
    (c,) = bucket["experiment.computed"]
    require(
        c["termination"] == "exited" and c["exit_code"] == 0 and not c["truncated"],
        "invalid computation",
    )
    return c["stdout"]["text"]


def observations(index, through):
    return [
        t["trajectory"]
        for i in range(1, through + 1)
        for t in index["q" + str(i)]["experiment.trajectory"]
    ]


def possibilities(items):
    return pair_count(tuple(sorted({(r["word"], r["bits"]) for r in items})))


def vector(s):
    require(re.fullmatch(r"\([0-7](?:, [0-7]){7}\)", s), "unexpected vector")
    result = tuple(map(int, s[1:-1].split(", ")))
    require(len(set(result)) == 8, "not a bijection")
    return result


def separation(base):
    b, site = load(base, "stock-w660047")
    before = observations(b, 13)
    after = observations(b, 14)
    ring = next(
        [int(v) for v in t["bits"][:8]]
        for t in before
        if t["word"].startswith("TTTTTTT")
    )

    def receipt(source, destination):
        messages = json.loads(b[destination]["provider.dispatch"][0]["body"])[
            "messages"
        ]
        received = json.loads(messages[-1]["content"][0]["text"])["receipts"]
        require(
            any(
                r["ok"]
                and r["tool"] == "compute"
                and r["result"] == b[source]["experiment.computed"][0]
                for r in received
            ),
            "missing exact computation receipt",
        )

    program = output(b["q13"])
    receipt("q13", "q14")
    receipt("q14", "q15")
    candidates = []
    for line in program.splitlines()[1:]:
        a, c = line.removeprefix("A ").split(" B ")
        pair = dict(A=vector(a), B=vector(c), sensor=ring)
        require(
            all(trace(pair, t["word"]) == t["bits"] for t in before),
            "prior inconsistency",
        )
        candidates.append(pair)
    require(
        len(before) == 33
        and len(after) == 34
        and len(candidates) == possibilities(before) == 2
        and possibilities(after) == 1,
        "unexpected ambiguity",
    )
    x, y = candidates
    require(
        x["A"] == y["A"] and [i for i in range(8) if x["B"][i] != y["B"][i]] == [4, 5],
        "rival difference",
    )
    test = after[-1]
    expected = {pair["B"]: trace(pair, test["word"]) for pair in candidates}
    printed = {
        vector(label): value
        for label, value in [r.split(" -> ") for r in output(b["q14"]).splitlines()[:2]]
    }
    require(
        expected == printed and len(set(expected.values())) == 2,
        "instrument does not discriminate",
    )
    (result,) = [pair for pair in candidates if expected[pair["B"]] == test["bits"]]
    submitted = {
        c["content"]["operation"]: c["content"] for c in b["q15"]["discovery.proposed"]
    }
    actual = truth(660047)
    require(
        all(list(result[k]) == actual[k] == submitted[k]["targets"] for k in "AB"),
        "wrong surviving pair",
    )
    require(
        b["q14"]["experiment.trajectory"][0]["artifact"] in submitted["B"]["evidence"],
        "test not cited",
    )
    return dict(
        sites=[site(q) for q in ("q13", "q14", "q15", "q16")],
        prior=len(before),
        candidate_pairs=2,
        b_distinct_sources=[4, 5],
        additional=1,
        operations=len(test["word"]),
        predictions_reproduced=len(printed),
        prospective=False,
        survivors=1,
        submitted_correct=16,
    )


def repeat(base):
    b, site = load(base, "stock-w660041")
    old = {r["word"] for r in observations(b, 13)}
    late = [
        item["trajectory"]["word"]
        for q in ["q14", "q15", "q16"]
        for item in b[q]["experiment.trajectory"]
    ]
    require(
        set(late) <= old and len(late) == 26 and len(old) == 23, "non-redundant word"
    )

    def vectors(q):
        return {
            i["args"]["operation"]: i["args"]["targets"]
            for i in b[q]["tool.staged"]
            if i["name"] == "discover"
        }

    require(
        vectors("q13") == vectors("q17")
        and len(b["q13"]["tool.denied"]) == 2
        and len(b["q17"]["discovery.proposed"]) == 2,
        "different answers",
    )
    return dict(
        sites=[site(q) for q in ("q7", "q8", "q12", "q13", "q14", "q15", "q16", "q17")],
        old_words=len(old),
        repeated=len(late),
        identical_resubmitted_vectors=2,
    )


def simultaneous(base):
    b, site = load(base, "swift-w660047")
    batch = b["q10"]
    new = {
        r["trajectory"]["word"]: r["trajectory"]["bits"]
        for r in batch["experiment.trajectory"]
    }
    printed = dict(s.split() for s in output(batch).splitlines())
    require(
        len(new) == 3
        and printed == new
        and not set(new).intersection(r["word"] for r in observations(b, 9))
        and all(trace(truth(660047), k) == v for k, v in new.items()),
        "unexpected script check",
    )
    require(
        [r["name"] for r in batch["tool.staged"]] == ["trajectory"] * 3 + ["compute"],
        "staging order",
    )
    return dict(sites=[site("q9"), site("q10")], same_grant_checks=3, prospective=False)


def citations(base):
    results = []
    for path in sorted((base / "research").glob("*-w*.sqlite")):
        h = events(path)
        index = group(h)
        items = {}
        world = truth(int(path.stem[-6:]))
        for event in h:
            d = event["data"]
            if event["kind"] == "experiment.trajectory":
                items[d["artifact"]] = d["trajectory"]
            if event["kind"] != "discovery.proposed":
                continue

            claim = d["content"]
            refs = [items[i] for i in claim["evidence"]]
            possible = examine(refs, world)
            with Circuit(engine="glucose4") as solver:
                for r in refs:
                    solver.add(r["word"], r["bits"])
                require(
                    solver.possibilities() == possible,
                    "independent SAT engines disagree",
                )
            results.append(
                dict(
                    run=path.stem,
                    entry=index[event["cause"]]["provider.dispatch"][0]["entry"],
                    seq=event["seq"],
                    claim=d["id"],
                    paths=len(refs),
                    agreed=True,
                )
            )
    return results


def rejected_vectors(base):
    """Record literal matches even if a field has no legal interpretation."""
    matches = []
    for path in sorted((base / "research").glob("*-w*.sqlite")):
        seed = int(path.stem[-6:])
        require(seed in WORLDS, "unknown arm")
        actual = truth(seed)
        h = events(path)
        by = group(h)
        traces = {}
        for e in h:
            if e["kind"] == "experiment.trajectory":
                traces[e["data"]["artifact"]] = (e["seq"], e["data"]["trajectory"])
            if (
                e["kind"] != "policy.denied"
                or e["data"]["intent"]["name"] != "discover"
            ):
                continue
            a = e["data"]["intent"]["args"]
            op = a["operation"]
            k = a["kind"]
            bucket = by[e["cause"]]
            cut = bucket["inference.view"][0]["cut"]
            refs = set(a.get("evidence", []))
            raw = [traces[x][1] for x in refs if x in traces and traces[x][0] <= cut]
            # This describes only the power of the submitted raw measurements.
            # Never infer an intended claim kind or override the recorded rejection.
            forced = None
            if op in ("A", "B"):
                candidates, _ = support(raw, op)
                forced = sum(len(x) == 1 for x in candidates)
            matches.append(
                dict(
                    run=path.stem,
                    entry=bucket["provider.dispatch"][0]["entry"],
                    seq=e["seq"],
                    raw_refs=len(raw),
                    unavailable_or_other_refs=len(refs) - len(raw),
                    named_operation_forced_by_raw_subset=forced,
                    legal_operation=op in ("A", "B"),
                    legal_kind=k in ("map", "exclude"),
                    equal_named_vector=op in ("A", "B") and a["targets"] == actual[op],
                    equal_either_vector=a["targets"] in (actual["A"], actual["B"]),
                )
            )
    return matches


def post_check(base):
    """Inspect data literals only. Script execution belongs to the replay sandbox."""
    name = "deckard-w660041"
    b, site = load(base, name)
    observations_by_word = {
        r["trajectory"]["word"]: r["trajectory"]["bits"]
        for r in b["q15"]["experiment.trajectory"]
    }
    require(
        len(observations_by_word) == 16
        and not set(observations_by_word).intersection(
            r["word"] for r in observations(b, 14)
        ),
        "expected fresh checks",
    )
    db = base / "research" / (name + ".sqlite")
    job = b["q16"]["experiment.computed"][0]
    program = cli(db, "inspect", "state")["artifacts"][job["artifact"]]["content"][
        "job"
    ]
    require(not program["inputs"], "unexpected bound artifacts")
    literals = {
        n.targets[0].id: ast.literal_eval(n.value)
        for n in ast.parse(program["script"]).body[:5]
    }
    world = truth(660041)
    for label, table in (("s", "sensor"), ("A", "A"), ("B", "B")):
        require(
            [literals[label][i] for i in range(8)] == world[table], "copied map drift"
        )
    tests = literals["at_obs"] | literals["bt_obs"]
    require(tests.keys() == observations_by_word.keys(), "test omitted a path")
    wrong = []
    for word, (op, x, bit) in tests.items():
        require(
            word == "T" * x + op + "T" and x in range(8) and op in "AB",
            "wrong test path",
        )
        bits = observations_by_word[word]
        require(
            bits == trace(world, word)
            and int(bits[-2]) == literals["s"][literals[op][x]],
            "apparatus mismatch",
        )
        if int(bits[-2]) != bit:
            wrong.append((word, op, x, literals[op][x], int(bits[-2]), bit))
            require(int(bits[-1]) == bit, "unexpected bit")
    lines = output(b["q16"]).splitlines()
    require(
        len(wrong) == 1
        and wrong[0][1:3] == ("A", 7)
        and ast.literal_eval(lines[0].split(": ", 1)[1]) == wrong,
        "unexplained discrepancy",
    )
    cycles = {}
    for op in "AB":
        parts = ast.literal_eval(
            next(
                line for line in lines if line.startswith(op + " cycle structure:")
            ).split(": ", 1)[1]
        )
        require(
            sorted(k for cycle in parts for k in cycle) == list(range(8))
            and all(
                world[op][k] == cycle[(i + 1) % len(cycle)]
                for cycle in parts
                for i, k in enumerate(cycle)
            ),
            "cycle decomposition",
        )
        cycles[op] = sorted(map(len, parts))
    return dict(
        sites=[site("q14"), site("q15"), site("q16")],
        program=job["artifact"],
        fresh=16,
        incorrect_copies=1,
        source=7,
        operation="A",
        matches_last_bit=True,
        cycle_lengths=cycles,
        subsequent_grant=False,
    )


def retrievals(base):
    """Exact availability of a later retrieved trajectory before the tool call."""
    results = []
    for path in sorted((base / "research").glob("*-w*.sqlite")):
        h = events(path)
        by = group(h)
        seen = set()
        for e in h:
            if e["kind"] != "artifact.retrieved":
                continue
            dispatch = by[e["cause"]]["provider.dispatch"][0]
            d = e["data"]
            copies = [
                s["turn"]
                for _, s in states(json.loads(dispatch["body"])["messages"])
                for item in s["receipts"]
                if item["ok"]
                and item["tool"] == "trajectory"
                and item["result"]["artifact"] == d["id"]
                and item["result"]["trajectory"] == d["content"]
            ]
            results.append(
                dict(
                    run=path.stem,
                    entry=dispatch["entry"],
                    seq=e["seq"],
                    artifact=d["id"],
                    prior_retrieval=d["id"] in seen,
                    prior_measurement_in_context=bool(copies),
                )
            )
            seen.add(d["id"])
    return results


def assess(base):
    return dict(
        post_check=post_check(base),
        rivals=separation(base),
        repeats=repeat(base),
        simultaneous=simultaneous(base),
        citations=citations(base),
        denials=rejected_vectors(base),
        retrievals=retrievals(base),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--check", type=Path)
    args = p.parse_args()
    answer = assess(args.base)
    if args.check:
        require(json.loads(args.check.read_text()) == answer, "changed case evidence")
    else:
        print(json.dumps(answer, indent=2))
