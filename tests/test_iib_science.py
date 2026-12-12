from pathlib import Path
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments/iib"))
import simulate
import witness


class ScientificControls(unittest.TestCase):
    def test_distinguish_indirect_supported_edges_from_true_guesses(self):
        world = witness.truth(811)
        ops = ["TTTTTTT"] + ["T" * i + "ATT" for i in range(7)]
        cal, *samples = [dict(word=w, bits=witness.trace(world, w)) for w in ops]
        known, immediate = witness.support([cal, *samples], "A")
        self.assertNotIn(7, immediate)
        self.assertEqual(known[7], (world["A"][7],))
        partial, _ = witness.support([cal, *samples[:-1]], "A")
        self.assertEqual(len(partial[7]), 2)
        self.assertEqual(len(witness.support(samples, "A")[0][7]), 8)
        other, _ = witness.support([cal, *samples], "B")
        self.assertEqual(len(other[0]), 8)

    def test_short_observation_can_refute_but_not_identify(self):
        world = witness.truth(111)
        records = [dict(word=w, bits=witness.trace(world, w)) for w in ("TTTTTTT", "A")]
        possible, direct = witness.support(records, "A")
        self.assertEqual(len(possible[0]), 4)
        self.assertIn(world["A"][0], possible[0])
        self.assertFalse(direct)

    def test_timing_case_recomputes_exactly(self):
        data = simulate.DATA
        fixture = json.loads((data / "q4-service.json").read_text())
        expected = json.loads((data / "simulation.json").read_text())
        self.assertEqual(simulate.report(fixture), expected)
        self.assertEqual(expected["attempts"], 31)
        for case in expected["scenarios"]:
            self.assertLessEqual(case["utilization"], 1)
            self.assertGreater(case["span_ms"], 0)
