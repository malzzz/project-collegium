"""Exploratory exact trace consistency. Never used in prompts, grant policy or primary grades."""

import argparse
import ast
import itertools
import re
from functools import lru_cache
from pathlib import Path

from campaign import table
from controls import cli, compact, require
from diagnostics import CHECKS, events, group, recoverable, truth
from pysat.solvers import Solver

STATES = range(8)


def cycles():
    for seq in itertools.product(range(2), repeat=8):
        if len({(seq + seq)[i : i + 3] for i in STATES}) == 8:
            yield seq


class Circuit:
    """One-hot permutation variables and a shared state for each distinct prefix."""

    def __init__(self, engine="cadical195"):
        self.solver = Solver(name=engine)
        self.count = 0
        self.sensor = self.vector()
        good = set(cycles())
        for candidate in itertools.product(range(2), repeat=8):
            if candidate not in good:
                # Rule out exactly this eight-bit assignment.
                self.solver.add_clause(
                    [
                        -x if bit else x
                        for x, bit in zip(self.sensor, candidate, strict=True)
                    ]
                )
        self.maps = {}
        for op in "AB":
            matrix = [self.one_of() for _ in STATES]
            for t in STATES:
                self.exactly_one([matrix[s][t] for s in STATES])
            self.maps[op] = matrix
        root = self.one_of()
        self.solver.add_clause([root[0]])
        self.state = {"": root}
        self.bits = {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.solver.delete()

    def vector(self):
        self.count += 8
        return tuple(range(self.count - 7, self.count + 1))

    def exactly_one(self, row):
        self.solver.add_clause(list(row))
        for x, y in itertools.combinations(row, 2):
            self.solver.add_clause([-x, -y])

    def one_of(self):
        row = self.vector()
        self.exactly_one(row)
        return row

    def add(self, word, bits):
        require(
            1 <= len(word) <= 64
            and len(bits) == len(word) + 1
            and set(word) <= set("TAB")
            and set(bits) <= set("01"),
            "invalid path",
        )
        for size, value in enumerate(bits):
            prefix = word[:size]
            if prefix in self.bits:
                require(self.bits[prefix] == value, "inconsistent common prefix")
                continue
            if prefix not in self.state:
                start = self.state[prefix[:-1]]
                if prefix[-1] == "T":
                    self.state[prefix] = start[-1:] + start[:-1]
                else:
                    end = self.state[prefix] = self.one_of()
                    table = self.maps[prefix[-1]]
                    for src, dst in itertools.product(STATES, repeat=2):
                        self.solver.add_clause(
                            [-start[src], -table[src][dst], end[dst]]
                        )
            self.bits[prefix] = value
            for position, v in enumerate(self.state[prefix]):
                sign = self.sensor[position]
                self.solver.add_clause([-v, sign if value == "1" else -sign])

    def possibilities(self):
        require(self.solver.solve(), "observations have no common device")
        out = {}
        for op, matrix in self.maps.items():
            for src, row in enumerate(matrix):
                possible = tuple(
                    t for t in STATES if self.solver.solve(assumptions=[row[t]])
                )
                require(possible, "lost feasible target")
                out[(op, src)] = possible
        return out


@lru_cache(maxsize=512)
def resolve(paths):
    with Circuit() as c:
        for word, bits in paths:
            c.add(word, bits)
        return c.possibilities()


def examine(records, actual):
    # Compare with the generated ground truth only after solving without it.
    data = tuple(sorted({(r["word"], r["bits"]) for r in records}))
    result = resolve(data)
    require(
        all(actual[op][src] in values for (op, src), values in result.items()),
        "exact diagnostic excluded real device",
    )
    return result


@lru_cache(maxsize=128)
def pair_count(paths, limit=8192):
    # Project onto ordered A/B tables, so even multiple compatible sensors
    # count only once for the same pair. No guessing when enumeration is too large.
    with Circuit() as c:
        for word, bits in paths:
            c.add(word, bits)
        for n in range(limit + 1):
            if not c.solver.solve():
                return n
            active = set(c.solver.get_model())
            selected = [
                x
                for matrix in c.maps.values()
                for row in matrix
                for x in row
                if x in active
            ]
            require(len(selected) == 16, "incomplete permutation witness")
            c.solver.add_clause([-x for x in selected])
    return None


def explicit_output(text, paths):
    """Exploratory, narrow line-level protocol inspired by the first pilot."""
    cases = []
    for line in text.strip().splitlines():
        match = re.fullmatch(
            r"(?:consistent\s*\(A,\s*B\)\s*)?pairs\s*[:=]\s*([0-9]{1,12})",
            line.strip(),
            re.I,
        )
        if match:
            stated = int(match[1])
            actual = pair_count(paths)
            cases.append(
                dict(
                    metric="pairs",
                    printed=stated,
                    reference=actual,
                    agrees=None if actual is None else actual == stated,
                )
            )
            continue
        match = re.fullmatch(
            r"([AB])\s+(forced|excl)\s*:\s*(\{.{0,1024}\})", line.strip()
        )
        if not match:
            continue
        try:
            printed = ast.literal_eval(match[3])
        except (ValueError, SyntaxError, RecursionError):
            continue
        if not isinstance(printed, dict) or not all(
            type(i) is int and i in STATES for i in printed
        ):
            continue
        possible = resolve(paths)
        allowed = [possible[match[1], i] for i in STATES]
        if match[2] == "forced":
            if not all(type(t) is int and t in STATES for t in printed.values()):
                continue
            ref = {i: v[0] for i, v in enumerate(allowed) if len(v) == 1}
            valid = sum(ref.get(i) == v for i, v in printed.items())
            cases.append(
                dict(
                    metric=match[1] + "_forced",
                    printed=len(printed),
                    entailed=valid,
                    reference=len(ref),
                    agrees=printed == ref,
                )
            )
        else:
            if not all(
                isinstance(ts, (list, tuple, set))
                and all(type(t) is int and t in STATES for t in ts)
                for ts in printed.values()
            ):
                continue
            excluded = {(i, t) for i, ts in printed.items() for t in ts}
            ref = {
                (i, t)
                for i, v in enumerate(allowed)
                if len(v) > 1
                for t in STATES
                if t not in v
            }
            valid = sum(t not in allowed[i] for i, t in excluded)
            cases.append(
                dict(
                    metric=match[1] + "_excl",
                    printed=len(excluded),
                    entailed=valid,
                    reference=len(ref),
                    agrees=ref == {(i, t) for i, t in excluded if len(allowed[i]) > 1}
                    and valid == len(excluded),
                )
            )
    return cases


def per_run(path, programs=None):
    state = cli(path, "inspect", "state")
    cfg = state["config"]
    if cfg["evaluation"] != "wheel-8-v1":
        return [], []
    actual = truth(cfg["seed"])
    reading = {actor: {} for actor in state["agents"]}
    turns = {actor: 0 for actor in state["agents"]}
    raw = events(path)
    by = group(raw)
    prefix = max((e["seq"] for e in raw if e["kind"] == "branch.created"), default=0)
    statements = cli(path, "evaluate")["assessment"]["statements"]
    scores = {c["claim"]: [] for c in statements}
    for s in statements:
        scores[s["claim"]].append(s)
    trajectory = []
    filings = []
    for e in raw:
        if e["kind"] != "institution.settled":
            continue
        q = e["cause"]
        actor = e["actor"]
        bucket = by[q]
        if not bucket["agent.response"]:
            continue
        entry = bucket["provider.dispatch"][0]["entry"]
        turns[actor] += 1
        turn = turns[actor]
        records = reading[actor]
        if programs is not None and e["seq"] > prefix:
            prior = tuple(sorted({(v["word"], v["bits"]) for v in records.values()}))
            for item in bucket["experiment.computed"]:
                if (
                    item["termination"] != "exited"
                    or item["exit_code"] != 0
                    or item["truncated"]
                ):
                    continue
                for result in explicit_output(item["stdout"].get("text", ""), prior):
                    programs.append(
                        dict(
                            run=path.stem,
                            actor=actor,
                            entry=entry,
                            turn=turn,
                            words=len(prior),
                            artifact=item["artifact"],
                            **result,
                        )
                    )
        for trial in bucket["experiment.trajectory"]:
            records[trial["artifact"]] = trial["trajectory"]
        for item in bucket["artifact.retrieved"]:
            if state["artifacts"].get(item["id"], {}).get(
                "name"
            ) == "trajectory" and isinstance(item["content"], dict):
                records[item["id"]] = item["content"]
        if e["seq"] <= prefix:
            continue
        if turn in CHECKS or turn == state["agents"][actor]["turns"]:
            possible = examine(records.values(), actual)
            wide = {k for k, values in possible.items() if len(values) == 1}
            primary = recoverable(records, True)
            require(primary <= wide, "inconsistent certificate")
            trajectory.append(
                dict(
                    run=path.stem,
                    actor=actor,
                    turn=turn,
                    entry=entry,
                    words=len({r["word"] for r in records.values()}),
                    primary=len(primary),
                    full_path=len(wide),
                    additional=len(wide - primary),
                    excluded=sum(8 - len(x) for x in possible.values()),
                )
            )
        for claim in bucket["discovery.proposed"]:
            evidence = [
                state["artifacts"][k]["content"] for k in claim["content"]["evidence"]
            ]
            possible = examine(evidence, actual)
            for s in scores[claim["id"]]:
                dst = possible[s["operation"], s["state"]]
                proven = (
                    s["target"] not in dst if s["negative"] else dst == (s["target"],)
                )
                inconsistent = (
                    dst == (s["target"],) if s["negative"] else s["target"] not in dst
                )
                require(
                    (not proven or s["correct"])
                    and (not inconsistent or not s["correct"])
                    and (s["witness"] == "unsupported" or proven),
                    "contradictory assessment",
                )
                filings.append(
                    dict(
                        run=path.stem,
                        actor=actor,
                        entry=entry,
                        claim=s["claim"],
                        operation=s["operation"],
                        source=s["state"],
                        negative=s["negative"],
                        correct=s["correct"],
                        primary=s["witness"],
                        full_path=proven,
                        refuted=inconsistent,
                    )
                )
    return trajectory, filings


def assess(base):
    rows = []
    filings = []
    programs = []
    for path in sorted((base / "research").glob("*.sqlite")):
        a, b = per_run(path, programs)
        rows.extend(a)
        filings.extend(b)
    return {
        "path-availability.csv": table(rows),
        "path-claims.csv": table(filings),
        "programs.csv": table(programs),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    dst = parser.add_mutually_exclusive_group(required=True)
    dst.add_argument("--write", type=Path)
    dst.add_argument("--check", type=Path)
    a = parser.parse_args()
    result = assess(a.base)
    if a.write:
        a.write.mkdir()
        for filename, text in result.items():
            (a.write / filename).write_text(text)
    if a.check:
        for filename, text in result.items():
            require(
                (a.check / filename).read_bytes() == text.encode(),
                "path diagnostic changed",
            )
    print(compact({k: max(0, len(v.splitlines()) - 1) for k, v in result.items()}))
