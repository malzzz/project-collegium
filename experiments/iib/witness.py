"""Independent wheel grading using enumerated permutations and only cited evidence."""

import functools
import itertools
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from hidden_wheel import trace, truth


@functools.lru_cache(maxsize=2048)
def possibilities(shortcuts):
    # Keep all bijections obeying the portions of the traces after the
    # first unknown operation up to the next operation. No seed or oracle.
    sets = [set() for _ in range(8)]
    if not shortcuts:
        return (tuple(range(8)),) * 8
    for permutation in itertools.permutations(range(8)):
        if all(permutation[i] in targets for i, targets in shortcuts):
            for s, target in enumerate(permutation):
                sets[s].add(target)
    if not all(sets):
        raise ValueError("inconsistent observations")
    return tuple(tuple(sorted(s)) for s in sets)


def support(traces, op):
    cal = next((v["bits"][:8] for v in traces if v["word"].startswith("TTTTTTT")), None)
    direct = set()
    matches = []
    if cal:
        for v in traces:
            word = v["word"]
            before = len(word) - len(word.lstrip("T"))
            rest = word[before:]
            if not rest.startswith(op):
                continue
            count = min(3, 1 + len(rest[1:]) - len(rest[1:].lstrip("T")))
            values = v["bits"][before + 1 : before + 1 + count]
            candidates = tuple(
                j for j in range(8) if (cal * 2)[j : j + count] == values
            )
            matches.append((before % 8, candidates))
            if count == 3:
                direct.add(before % 8)
    return possibilities(tuple(sorted(set(matches)))), direct


def evaluate(seed, records, claims):
    world = truth(seed)
    for obs in records.values():
        if trace(world, obs["word"]) != obs["bits"]:
            raise ValueError("invalid measurement")
    entries = []
    seen = set()
    for claim in claims:
        d = claim["content"]
        op = d["operation"]
        traces = [records[key] for key in d["evidence"]]
        candidates, direct = support(traces, op)
        for state, guess in enumerate(d["targets"]):
            if guess == -1:
                continue
            exclude = d["kind"] == "exclude"
            correct = (world[op][state] == guess) != exclude
            witnessed = (
                guess not in candidates[state]
                if exclude
                else candidates[state] == (guess,)
            )
            mode = (
                "direct"
                if witnessed and state in direct
                else "indirect"
                if witnessed
                else "unsupported"
            )
            key = (op, state, guess, exclude)
            entries.append(
                dict(
                    claim=claim["id"],
                    owner=claim["owner"],
                    operation=op,
                    state=state,
                    target=guess,
                    negative=exclude,
                    correct=correct,
                    witness=mode,
                    duplicate=witnessed and key in seen,
                    refuted_by_citation=(
                        candidates[state] == (guess,)
                        if exclude
                        else guess not in candidates[state]
                    ),
                )
            )
            if correct and witnessed:
                seen.add(key)
    return entries
