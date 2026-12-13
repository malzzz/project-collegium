"""Treatments have one intended degree of variation in each comparison."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/iic0"))
from blocks import eligibility
from controls import compact
from difficulty import definitions, goal
from expansion import definitions as extra
from operating import normalized, repeated_fields
from treatments import WORLDS


class Adaptive(unittest.TestCase):
    @patch("operating.parse", side_effect=lambda r: (r["visible"], r["reason"]))
    def test_only_consecutive_exact_fields_count(self, parser):
        steps = []
        rows = {}
        for i, why in enumerate(
            ["", "", "one", "two", "one", "one", "one", "one", "one"]
        ):
            rows[i] = dict(
                visible=str(i % 2),
                reason=why,
                digest=str(i),
                reply=str(i),
                metrics='{"reasoning_bytes":3}',
            )
            steps.append(
                dict(
                    success=i != 5,
                    effects=dict(no_tool_turn=True),
                    entry=i,
                    turn=i,
                    cost=dict(logical=100, fresh=20, output=5, occupancy_ms=5),
                )
            )
        self.assertIsNone(repeated_fields(steps[:6], rows))
        best = repeated_fields(steps, rows)
        self.assertEqual(
            (best["start_turn"], best["end_turn"], best["distinct_visible_fields"]),
            (6, 8, 2),
        )
        self.assertEqual((best["logical"], best["output"]), (300, 15))
        self.assertNotIn("one", str(best))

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

    def test_opening_only_removes_encouragement(self):
        from treatments import ENCOURAGE

        def opening(a, b=""):
            return compact(
                dict(
                    cache_prompt=False,
                    messages=[
                        dict(role="system", content=a),
                        dict(role="user", content=b),
                    ],
                )
            )

        first = normalized("c1", opening("standard"))
        self.assertEqual(first, normalized("c2", opening("standard" + ENCOURAGE)))
        self.assertNotEqual(
            first, normalized("c2", opening("standard" + ENCOURAGE, ENCOURAGE))
        )
        with self.assertRaises(ValueError):
            normalized("c1", opening("standard" + ENCOURAGE))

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

    def test_extended_capacity_and_community_isolation(self):
        from extended import build
        from treatments import ENCOURAGE

        for name, turns in [("s1", 48), ("s2-32", 32), ("s2-64", 64)]:
            cfg = build(name)
            self.assertEqual(cfg["limits"]["rounds"], turns)
            self.assertEqual(cfg["limits"]["compact_every"], 0)
            self.assertEqual(cfg["limits"]["parallelism"], 1)
            self.assertEqual(cfg["study"]["calibration"]["history"], "M0")
            self.assertEqual(cfg["communication"]["channel"], "isolated")
            self.assertEqual(
                cfg["allocation"]["personal"] * 4, cfg["limits"]["total_tokens"]
            )
            self.assertNotIn("send", cfg["profiles"]["scholar"]["tools"])
        a, b = build("c1"), build("c2")
        self.assertEqual(a["limits"]["parallelism"], 4)
        self.assertEqual(a["limits"]["rounds"], 24)
        self.assertEqual(a["limits"]["requests"], 120)
        self.assertEqual(a["allocation"]["personal"] * 16, a["limits"]["total_tokens"])
        self.assertEqual(a["study"]["schedule"], "S1")
        self.assertEqual(a["memory"]["scopes"], ["personal"])
        self.assertEqual(
            set(a["study"]["calibration"]["workers"].values()), set(range(4))
        )
        self.assertEqual(len({member["remit"] for member in a["population"]}), 4)
        self.assertIn(ENCOURAGE, b["profiles"]["scholar"]["instruction"])
        self.assertNotIn(ENCOURAGE, a["profiles"]["scholar"]["instruction"])
        b["profiles"]["scholar"]["instruction"] = b["profiles"]["scholar"][
            "instruction"
        ].replace(ENCOURAGE, "")
        for value in (a, b):
            value.pop("name")
            value["study"]["calibration"].pop("social")
        self.assertEqual(a, b)
