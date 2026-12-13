import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/iic0"))
from service import common, occupancy, usage


class ServiceTime(unittest.TestCase):
    def test_session_boundaries_and_missing_occupancy(self):
        sessions = {1: dict(started=0, ended=20), 2: dict(started=25, ended=50)}

        def request(i, b, e, n):
            return dict(session=i, started=b, ended=e, prompt=n)

        rows = {
            1: request(1, 1, 10, 31),
            2: request(1, 6, 19, 32),
            3: request(1, 10, 15, 15),
            4: request(2, 26, 50, None),
        }
        with self.assertRaises(ValueError):
            occupancy(sessions[1], list(rows.values())[:3], 1)
        condition = dict(
            run="t", workers=2, output=18, reported_input=78, cached=39, unknown=1
        )
        t = usage([condition], dict.fromkeys(rows, "t"), rows, sessions)[0]
        self.assertEqual(t["active_ms"], 45)
        self.assertEqual(t["at_2_ms"], 9)
        self.assertEqual(t["at_1_ms"], 9)
        self.assertEqual(t["measured_slot_ms"], 27)
        self.assertEqual(t["share"], 0.3)
        self.assertEqual(t["no_observed_request_ms"], 27)
        self.assertEqual(t["measured_cache_share"], 0.5)
        self.assertEqual(t["observed_output_per_active_s"], 400.0)

    def test_exact_input_overlap_ignores_possible_generated_token_reuse(self):
        self.assertEqual(common([1, 2], [1, 2, 3]), 2)
        self.assertEqual(common([2, 1, 3], [2, 0, 3]), 1)
        self.assertEqual(common([2, 1, 3], []), 0)
