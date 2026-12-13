"""Screening analyses use neither credentials nor live/private evidence."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from test_cli import ROOT

sys.path.insert(0, str(ROOT / "experiments/screen"))
import account
from panel import PIN, PROFILES
from operator_run import missing_pair, verified_turns
from controls import save
from score import tagged, landmarks
from release import contrasts


class PanelAnalysis(unittest.TestCase):
    def test_boundaries_and_censored_trajectories(self):
        points = [
            dict(
                entry=n + 1,
                turn=t,
                accepted=ok,
                output=o,
                unknown_so_far=0,
                supported=z,
                recoverable=8,
                full_path=16,
                logical=1000,
                fresh=600,
                cached=400,
                occupancy_ms=1000,
                wall_ms=1200,
            )
            for n, (t, ok, o, z) in enumerate(
                [
                    (1, True, 1000, 0),
                    (2, True, 4500, 0),
                    (2, False, 5200, 0),
                    (3, True, 7300, 8),
                    (4, True, 10000, 16),
                ]
            )
        ]
        grid = {(p["axis"], p["boundary"]): p for p in landmarks("trial", points)}
        self.assertEqual(grid["turn", 3]["entry"], 4)
        self.assertEqual(grid["output", 5000]["entry"], 2)
        self.assertEqual(grid["output", 5000]["supported"], 0)
        self.assertEqual(grid["output", 10000]["supported"], 16)
        self.assertIsNone(grid["turn", 6]["supported"])
        self.assertIsNone(grid["output", 20000]["entry"])
        # Missing usage invalidates later output positions, not the successful-turn clock.
        points[-1]["unknown_so_far"] = 1
        self.assertFalse(
            [p for p in landmarks("trial", points) if p["boundary"] == 10000][0][
                "reached"
            ]
        )

    def test_exploratory_printed_permutation(self):
        actual = {"A": list(range(8)), "B": list(reversed(range(8)))}
        good, bad = tagged(
            "A [0, 1, 2, 3, 4, 5, 6, 7] perm True\nB [7,6,5,4,2,3,1,0] perm True",
            actual,
        )
        self.assertEqual((len(good), len(bad)), (14, 2))
        self.assertEqual(tagged("[0,1,2,3,4,5,6,7]", actual), (set(), set()))
        self.assertFalse(tagged("AA [0,1,2,3,4,5,6,7] perm True", actual)[0])

    def test_replay_reserves_unsettled_cross_model_usage(self):
        def fake(key, started, session):
            return dict(
                backend=key,
                started=started,
                session=session,
                source="w660041",
                deadline=240000,
                measured=100,
                worker=0,
                maximum=4096,
                completion=2,
                ended=started + 100,
            )

        rows = {1: fake("stock", 1000, 1), 2: fake("swift", 1050, 2)}
        sessions = {
            i: dict(
                backend=r["backend"],
                gpu=PROFILES[r["backend"]]["gpu_index"],
                started=800,
                ended=3000,
            )
            for i, r in rows.items()
        }
        peak = account.validate(rows, sessions, 0, 4000)
        self.assertEqual(peak, dict(peak=2, maximum_booked=[2, 200, 8192, 480000]))
        rows[2]["started"] = 1110
        rows[2]["ended"] = 1210
        rows[1]["completion"] = None
        self.assertEqual(
            account.validate(rows, sessions, 0, 4000)["maximum_booked"],
            [2, 200, 8192, 480000],
        )
        rows[2]["source"] = "w123"
        with self.assertRaises(ValueError):
            account.validate(rows, sessions, 0, 4000)

    def test_no_comparison_without_scientific_exposure(self):
        d = dict(
            world=660047,
            panel="primary",
            model="stock",
            turns=16,
            science_observed=True,
            supported=16,
        )
        pair = next(
            contrasts(
                [
                    d,
                    dict(
                        d, model="inkling", turns=0, science_observed=False, supported=0
                    ),
                ]
            )
        )
        self.assertFalse(pair["observed"])
        self.assertIsNone(pair["delta_supported"])

    @patch("operator_run.cli", return_value={"verified": 1})
    @patch("operator_run.data")
    def test_only_unstarted_match_is_available_after_verified_loss(self, ledger, cli):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "controls").mkdir()
            (root / "research").mkdir()
            save(root / "controls/inkling.pass", dict(pin=PIN))
            previous = root / "research/inkling-w660047.sqlite"
            previous.touch()
            save(previous.with_suffix(".timing"), dict(verification={"verified": 1}))
            ledger.return_value = {1: dict(source="w660047", status="lost", ended=None)}
            with self.assertRaises(ValueError):
                missing_pair(root, "inkling")
            ledger.return_value[1]["ended"] = 250000
            self.assertEqual(missing_pair(root, "inkling"), 660041)
            (root / "research/inkling-w660041.sqlite").touch()
            with self.assertRaises(ValueError):
                missing_pair(root, "inkling")

    @patch("operator_run.cli")
    def test_missing_operator_summary_keeps_censoring_explicit(self, verify):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "case.sqlite"
            self.assertIsNone(verified_turns(db))
            db.touch()
            verify.return_value = dict(
                hash="h", summary=dict(pending=0, status="series_limit", turns=0)
            )
            self.assertEqual(verified_turns(db), 0)
            verify.return_value["summary"].update(turns=16, status="limit")
            self.assertIsNone(verified_turns(db))
            save(db.with_suffix(".audit"), dict(head="h", turns=16))
            self.assertEqual(verified_turns(db), 16)
            verify.return_value["hash"] = "drift"
            with self.assertRaises(ValueError):
                verified_turns(db)
