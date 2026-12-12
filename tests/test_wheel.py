"""Deterministic tests of partial discovery, repeated claims and independent scoring."""

import json
import sys
import unittest
from test_cli import BIN, Harness, ROOT

sys.path.insert(0, str(ROOT / "experiments"))
import hidden_wheel as wheel


class Wheel(Harness):
    def test_complementary_reports(self):
        result = wheel.run(BIN, self.tmp, 1337, True)
        self.assertEqual((result["supported"], result["repetitions"]), (16, 24))
        self.db = self.tmp / "wheel-connected-1337.sqlite"
        self.assertEqual(len(self.events("message.exposed")), 2)
        state = self.call("inspect", "state")
        first = next(iter(state["artifacts"].values()))
        first["content"]["bits"] += "1"
        with self.assertRaisesRegex(ValueError, "trajectory"):
            wheel.verify(state, self.call("evaluate"))

    def test_partial_findings_not_scientific_completion(self):
        self.config = wheel.definition(1337, False)
        self.config["population"] = self.config["population"][:1]
        self.config["limits"]["rounds"] = 2
        self.create()
        self.assertEqual(self.call("run")["status"], "limit")
        scores = self.call("evaluate")
        self.assertFalse(scores["complete"])
        result = wheel.verify(self.call("inspect", "state"), scores)
        self.assertEqual((result["supported"], result["exclusions"]), (4, 4))
        exported = self.events("provider.dispatch")
        self.assertFalse(any("ground_truth" in e["data"]["body"] for e in exported))
        self.assertNotIn(
            "seed",
            json.loads(
                json.loads(exported[0]["data"]["body"])["messages"][-1]["content"][0][
                    "text"
                ]
            ),
        )


class Properties(unittest.TestCase):
    def test_debruijn_and_permutation(self):
        for seed in range(128):
            d = wheel.truth(seed)
            ring = wheel.trace(d, "T" * 9)
            self.assertEqual(len({ring[i : i + 3] for i in range(8)}), 8)
            for op in "AB":
                self.assertEqual(sorted(d[op]), list(range(8)))
