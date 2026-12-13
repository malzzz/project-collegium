"""Replay the interface failure classes with synthetic data and the isolated Pi worker."""

from iib_fixture import note, sse
from test_iic0_provider import C0


class Boundaries(C0):
    def test_invalid_empty_measurement_and_oversize_retry_stay_atomic(self):
        self.setup_c0(turns=2)
        self.config.update(evaluation="wheel-8-v1", seed=811)
        self.config["profiles"]["lab"]["tools"] = ["journal", "trajectory"]
        self.config["study"].update(
            stage="calibration",
            blind_balances=True,
            calibration=dict(
                backend="mac",
                workers={"x": 0},
                history="M0",
                stable_system=True,
                social="C1",
                scaffold="none",
            ),
        )
        self.config["limits"].update(retries=1, tools_per_request=16, requests=4)
        self.config["models"]["fixture"].update(input=8192, output=4096)

        def measure(word):
            return ("trajectory", dict(word=word))

        batches = [
            [measure(""), note("disallowed partial batch")],
            [measure("T")],
            [note("no partial settlement")] + [measure("AT")] * 16,
            [measure("BT")] * 20,
        ]
        self.reply = lambda actor, attempt, body: sse(batches[attempt - 1])
        self.create()
        result = self.execute()
        self.assertEqual((result["turns"], result["requests"]), (1, 4))
        self.assertEqual(len(self.raw), 4)
        self.assertEqual(len(self.events("experiment.trajectory")), 1)
        self.assertFalse(self.events("note.recorded"))
        failed = self.events("attempt.failed")
        self.assertEqual([r["data"]["staged_discarded"] for r in failed], [1, 16, 16])
        self.assertIn("ungranted request", failed[0]["data"]["error"])
        for f in failed[1:]:
            self.assertIn("tool grant exceeded", f["data"]["error"])
        self.assertEqual(self.status()["charged"][:3], [4, 292, 84])

    def test_each_screening_profile_refuses_one_over_window_before_transport(self):
        import os
        import sys
        from unittest.mock import patch
        from test_cli import ROOT

        sys.path.insert(0, str(ROOT / "experiments/screen"))
        from panel import PROFILES, DEPLOY, definition

        ledger = self.tmp / "screen.sqlite"
        self.call("phase-init", DEPLOY / "manifest.json", "--screen", db=ledger)
        # Never inherit a real socket, even if a regression lets the request pass.
        with patch.dict(
            os.environ, {"COLLEGIUM_SOCKET": str(self.tmp / "absent.sock")}
        ):
            for key in PROFILES:
                self.db = self.tmp / f"{key}.sqlite"
                self.config = definition(key, 660041)
                self.config["models"]["subject"]["input"] += 1
                self.create()
                error = self.call(
                    "run", "--phase", ledger, "--allow-loopback", fails=True
                )
                self.assertIn("model does not match pinned deployment", error)
                self.assertFalse(self.events("provider.dispatch"))
        self.assertEqual(self.call("phase-status", db=ledger)["charged"], [0] * 4)
