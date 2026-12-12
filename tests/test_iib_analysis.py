from unittest.mock import patch
import json
import sys

from test_cli import BIN, ROOT, Harness

sys.path.insert(0, str(ROOT / "experiments/iib"))
sys.path.insert(0, str(ROOT / "scripts/otel"))
from analysis import reconstruct, clock
from errors import execute
from q6_report import events
from projection import project


class Evidence(Harness):
    def test_historical_fork_clock_omits_controller_downtime(self):
        history = [
            dict(seq=i + 1, kind=k, at_ms=t)
            for i, (k, t) in enumerate(
                [
                    ("run.started", 10),
                    ("state.commit", 20),
                    ("branch.created", 10000),
                    ("state.commit", 10001),
                    ("run.started", 11000),
                    ("run.boundary", 11025),
                    ("state.commit", 11026),
                ]
            )
        ]
        commits, elapsed, stamp = clock(history)
        self.assertEqual(elapsed, 35)
        self.assertEqual(commits[3], 10)
        self.assertEqual(stamp[5], 10)
        self.assertEqual(commits[7], 35)

    @patch.dict("os.environ", COLLEGIUM_BIN=str(BIN))
    def test_communication_and_subsequent_error_are_separate(self):
        base = self.tmp / "trial"
        execute(base)
        a, graph = reconstruct(base / "exposed.sqlite")
        b, _ = reconstruct(base / "withheld.sqlite")
        self.assertEqual(
            [a["false_copies_after_exposure"], b["false_copies_after_exposure"]], [1, 0]
        )
        self.assertEqual([a["uncorrected_false"], b["uncorrected_false"]], [0, 0])
        self.assertEqual(a["correction_ms"]["n"], 2)
        self.assertEqual(b["correction_ms"]["n"], 1)
        self.assertEqual(a["distinct_verified"], 1)
        self.assertEqual(a["segment_new_verified"], 1)
        kind = {edge["kind"] for edge in graph["edges"]}
        self.assertTrue(
            {
                "published",
                "routed",
                "delivered",
                "attention",
                "exposed",
                "response_after_exposure",
                "created",
                "checked_support",
                "cites",
                "same_false_after_exposure",
            }
            <= kind
        )
        hist = events(base / "exposed.sqlite")
        self.assertEqual(len([e for e in hist if e["kind"] == "discovery.assessed"]), 4)
        spans = list(project(hist))
        self.assertEqual(
            len([s for s in spans if s["name"] == "discovery.assessed"]), 4
        )
        self.assertNotIn("A(0)=", json.dumps(spans))
        self.assertNotIn("A(0)=", json.dumps(graph))
        self.assertEqual(a["spent"], sum(a["by_fund"].values()))
        state = self.call("inspect", "claims", db=base / "exposed.sqlite")
        for key, record in state.items():
            ids = [
                edge["target"].split("/", 1)[1]
                for edge in graph["edges"]
                if edge["kind"] == "cites" and edge["source"] == "claim/" + key
            ]
            self.assertEqual(ids, list(dict.fromkeys(record["content"]["evidence"])))
