"""Treatments have one intended degree of variation in each comparison."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/iic0"))
from blocks import eligibility
from controls import compact
from difficulty import definitions, goal
from expansion import definitions as extra
from treatments import WORLDS


class Adaptive(unittest.TestCase):
    def test_all_worlds_larger_thinking_only(self):
        trials = extra()
        self.assertEqual([a["seed"] for a in trials.values()], list(reversed(WORLDS)))
        for cfg in trials.values():
            model = cfg["models"]["stock"]
            self.assertEqual(
                (model["output"], model["llama"]["thinking_tokens"]), (4096, 3072)
            )

    def test_shared_scope_and_assistance_controls(self):
        scopes = []
        help_levels = []
        for name, d in definitions().items():
            d.pop("name")
            if name.endswith("-method"):
                d.pop("objective")
                scopes.append(compact(d))
                continue
            d["profiles"]["scholar"].pop("instruction")
            d["study"]["calibration"].pop("scaffold")
            help_levels.append(compact(d))
        self.assertEqual((len(scopes), len(help_levels)), (4, 3))
        self.assertEqual(len(set(scopes)), 1)
        self.assertEqual(len(set(help_levels)), 1)
        for task, n in [("one", 1), ("three", 3), ("A", 8), ("both", 16)]:
            self.assertEqual(sum(goal(op, i, task) for op in "AB" for i in range(8)), n)

    def test_selection_rule(self):
        def row(n, early):
            return dict(final_supported=n, turn6=early, output=500)

        zero = row(0, 0)
        early = row(16, 16)
        late = row(16, 0)
        self.assertTrue(eligibility([zero, zero, late])["floor"])
        self.assertTrue(eligibility([zero, early, early])["saturated"])
        chosen = eligibility([late, late, zero])
        self.assertFalse(chosen["floor"] or chosen["saturated"])
