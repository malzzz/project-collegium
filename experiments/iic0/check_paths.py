"""Deterministic analyst-only checks. Uses PySAT outside the research environments."""

import itertools
import unittest

from diagnostics import recoverable
from hidden_wheel import trace
from paths import Circuit, cycles, explicit_output, pair_count, resolve, truth
from provenance import critical


def records(world, words):
    return tuple((word, trace(world, word)) for word in words)


class Evidence(unittest.TestCase):
    def test_direct_full_and_unobserved(self):
        self.assertEqual(len(list(cycles())), 16)
        data = resolve(())
        self.assertTrue(all(row == tuple(range(8)) for row in data.values()))
        for seed in (211, 812, 10019):
            world = truth(seed)
            words = ["TTTTTTT"] + ["T" * i + op + "TT" for i in range(7) for op in "AB"]
            full = resolve(records(world, words))
            self.assertEqual(
                full, {(op, s): (world[op][s],) for op in "AB" for s in range(8)}
            )

    def test_composition_extends_but_never_changes_original_rule(self):
        world = truth(10037)
        raw = records(world, ["TTTTTTT", "ATT", "ABTT"])
        inputs = {name: {"word": name, "bits": bits} for name, bits in raw}
        self.assertEqual(recoverable(inputs, True), {("A", 0)})
        extra = resolve(raw)
        self.assertEqual(extra["B", world["A"][0]], (world["B"][world["A"][0]],))
        self.assertEqual(sum(len(v) == 1 for v in extra.values()), 2)
        statement = dict(operation="A", state=0, target=world["A"][0], negative=False)
        self.assertEqual(critical(statement, inputs), ["TTTTTTT", "ATT"])
        self.assertEqual(
            critical(statement, dict(inputs, second=inputs["ATT"])), ["TTTTTTT"]
        )

    def test_independent_permutation_oracle(self):
        # Calibration fixes the entire ring. All 8! tables for A can be
        # enumerated without referring to transition matrix B.
        world = truth(49)
        for words in (
            ["TTTTTTT", "ATAAT", "TTAAA", "AAATT"],
            ["TTTTTTT", "TAAATAAATT", "AA", "AAT"],
        ):
            raw = records(world, words)
            expected = [set() for _ in range(8)]
            for perm in itertools.permutations(range(8)):
                device = dict(world, A=perm)
                if all(trace(device, w) == bits for w, bits in raw[1:]):
                    for i, j in enumerate(perm):
                        expected[i].add(j)
            computed = resolve(raw)
            with Circuit(engine="glucose4") as c:
                for word, bits in raw:
                    c.add(word, bits)
                self.assertEqual(computed, c.possibilities())
            for i, possibilities in enumerate(expected):
                self.assertEqual(computed["A", i], tuple(sorted(possibilities)))
                self.assertEqual(len(computed["B", i]), 8)

    def test_candidate_lines_and_bounded_pair_count(self):
        device = truth(123)
        rows = records(
            device, ["TTTTTTT"] + ["T" * i + op + "TT" for op in "AB" for i in range(7)]
        )
        self.assertEqual(pair_count(rows), 1)
        self.assertIsNone(pair_count((), 2))
        printed = (
            "pairs: 1\nA forced: " + str(dict(enumerate(device["A"]))) + "\nB excl: {}"
        )
        self.assertEqual(
            [d["agrees"] for d in explicit_output(printed, rows)], [True] * 3
        )
        self.assertFalse(explicit_output("pairs: 2", rows)[0]["agrees"])
        self.assertFalse(explicit_output("A forced: {}", rows)[0]["agrees"])

    def test_invalid_or_contradictory_observations(self):
        for rows in (
            (("T", "01"), ("TA", "000")),
            (("A", "000"),),
            (("TTTTTTT", "00000000"),),
        ):
            with self.assertRaises(ValueError):
                resolve(rows)


if __name__ == "__main__":
    unittest.main()
