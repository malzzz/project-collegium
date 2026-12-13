"""No remote connections or private records. Pin the blinded wire and arm policies."""

import hashlib
import json
import sys

from test_cli import ROOT, Harness

sys.path.insert(0, str(ROOT / "experiments/screen"))
from swift_panel import ARMS, LIMITS, PIN, PLAN_PATH, WALL, cohort, fresh, opening_cost
from swift_operator import placement, PROFILES


class SwiftPanel(Harness):
    def test_pinned_pi_openings(self):
        for group in "AK":
            science = set()
            for stage in cohort(group):
                spec = ARMS[stage]
                self.db = self.tmp / (stage + ".sqlite")
                self.config = fresh(stage)
                self.create()
                raw = self.call("preview")[0]["body"]
                body = json.loads(raw)
                self.assertEqual(
                    hashlib.sha256(raw.encode()).hexdigest(), spec["sha256"]
                )
                self.assertNotIn(body["model"], json.dumps(body["messages"]))
                self.assertEqual(body["seed"], spec["seed"])
                self.assertEqual(body["max_tokens"], 8192)
                self.assertFalse(body["cache_prompt"])
                self.assertNotIn("reasoning_budget_tokens", body)
                self.assertEqual(
                    body["chat_template_kwargs"], {"reasoning_effort": "high"}
                )
                if group == "A":
                    self.assertNotIn(str(spec["world"]), raw)
                science.add(json.dumps([body["messages"], body["tools"]]))
            self.assertEqual(len(science), 1)

    def test_unrelated_prefix_or_changed_treatment(self):
        self.create()
        for stage in cohort("H") + cohort("M"):
            out = self.tmp / (stage + ".sqlite")
            self.assertIn(
                "wrong historical cut",
                self.call("branch", out, "--stage", stage, fails=True),
            )
            self.assertFalse(out.exists())
        for field, replacement in [
            ("effort", "max"),
            ("seed", 1719),
            ("top_k", 0),
            ("inkling", False),
        ]:
            spec = fresh("A2")
            spec["models"]["subject"]["llama"][field] = replacement
            p = self.tmp / (field + ".json")
            p.write_text(json.dumps(spec))
            self.call("create", p, db=p.with_suffix(".sqlite"), fails=True)

    def test_clock_and_pair_reservations(self):
        s = self.call("phase-init", "--screen", PLAN_PATH)
        self.assertEqual(s["manifest_sha256"], PIN)
        self.assertEqual(s["limits"], LIMITS)
        self.assertEqual(s["wall_limit_ms"], WALL)
        self.assertEqual(set(s["stages"]), set(ARMS))
        self.assertTrue(opening_cost(s, 4))
        for i, d in enumerate([1, 122880, 8192, 610000]):
            costs = [0] * 4
            costs[i] = LIMITS[i] - 2 * d + 1
            self.assertTrue(opening_cost(dict(s, charged=costs), 1))
            self.assertFalse(opening_cost(dict(s, charged=costs), 2))
        self.assertFalse(opening_cost(dict(s, wall_ms=WALL - 729999), 2))
        self.assertFalse(opening_cost(dict(s, pending=1), 2))
        self.assertFalse(opening_cost(self.call("phase-seal"), 2))

    def test_graph_and_placement_not_layer_count_alone(self):
        log = (
            "peer group 31\noffloaded 49/49 layers to GPU\nK (q8_0) V (q8_0)\n"
            "MTL0_Private model buffer size = 14800.00 MiB\nCPU_Mapped model buffer size = 469.31 MiB\n"
            "sched_reserve: graph (pp bs=128, tg bs=1): nodes = 100, splits = 2 / 2"
        )
        self.assertEqual(placement(log, PROFILES["swift1"], 31)["gpu"], 1)
        for bad in (
            log.replace("31\n", "32\n"),
            log.replace("2 / 2", "90 / 90"),
            log.replace("469.31", "11818.01"),
        ):
            with self.assertRaises(ValueError):
                placement(bad, PROFILES["swift1"], 31)
