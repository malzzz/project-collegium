"""Independent mathematical checks and actual Pi counterfactual execution."""
import sys

from test_cli import BIN, ROOT, Harness

sys.path.insert(0, str(ROOT / "experiments"))
import counterfactual
import design
import qualify


class Discovery(Harness):
    def test_matched_discovery(self):
        evidence = counterfactual.run(BIN, self.tmp / "three", 73129)
        self.assertEqual([r["a1_measurements"] for r in evidence["rows"]], [3, 4, 3])
        self.assertEqual(evidence["rows"][0]["evidence"], evidence["rows"][2]["evidence"])
        self.assertNotEqual(evidence["rows"][0]["evidence"], evidence["rows"][1]["evidence"])

    def test_fresh_rule_and_reviewer(self):
        cfg = design.condition("review", seed=13275)
        # Keep one local group and its reporting chain for a quick independent control.
        cfg["population"] = [m for m in cfg["population"] if m.get("group") != "west"]
        self.config = cfg
        self.create()
        result = self.call("run")
        scores = self.call("evaluate")
        row = qualify.check(cfg, result, scores, self.events())
        self.assertNotEqual(scores["ground_truth"], [55, 47, 61])
        self.assertEqual((row["verified"], row["refuted"]), (1, 1))
        self.assertTrue(all(e["actor"] == "examiner" for e in self.events("claim.reviewed")))
        self.assertEqual(len(self.events("finding.verified")), 1)
        self.assertEqual(self.call("verify")["summary"], result)

    def test_equal_ceiling_and_same_population(self):
        configs = [design.condition(name) for name in design.CHANNEL]
        self.assertEqual(len({cfg["limits"]["total_tokens"] for cfg in configs}), 1)
        for c in configs[3:5]:
            self.assertEqual(c["population"], configs[2]["population"])
            self.assertEqual(c["profiles"], configs[2]["profiles"])
        self.assertEqual(qualify.truth_for(73129), [55, 47, 61])
        self.assertEqual(qualify.matching([55, 47, 61], [55, 47, 0]), 201)
