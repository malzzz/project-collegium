"""Stop a fixture only after its priced, independently recorded dispatch."""

import json
import os
import sqlite3
import sys
import threading
import time
from contextlib import closing
from unittest.mock import patch

from iib_fixture import note, sse
from test_cli import BIN, ROOT
from test_iic0_provider import C0

sys.path.insert(0, str(ROOT / "experiments/iic0"))
import execute
import interruption
import meter
from test_telemetry import projection, sidecar


class Loss(C0):
    @patch.dict(os.environ, COLLEGIUM_BIN=str(BIN))
    def test_recover_verified_owner_without_refunding_lost_request(self):
        self.setup_c0(turns=2)
        self.ledger = self.tmp / "phase.sqlite"
        self.db = self.tmp / "research" / "loss.sqlite"
        self.db.parent.mkdir()
        self.backend["deadline_ms"] = 4000
        self.pin()
        self.config["limits"].update(retries=1, timeout_ms=3900)
        self.config["study"].update(
            stage="calibration",
            blind_balances=True,
            calibration=dict(
                backend="mac",
                workers={"x": 0},
                history="M0",
                social="C1",
                scaffold="none",
            ),
        )
        self.create()
        arrived = threading.Event()

        def respond(actor, n, body):
            if n == 1:
                arrived.set()
                self.release.wait(8)
            return sse([note(f"attempt{n}")])

        self.reply = respond
        p = self.start()
        self.assertTrue(arrived.wait(10))
        p.terminate()
        p.communicate(timeout=10)
        self.release.set()
        before = self.status()
        self.assertEqual(before["charged"], [1, 73, 1000, 4000])
        self.assertEqual(before["pending"], 1)
        self.assertEqual(before["active"], 1)
        with self.assertRaises(ValueError):
            execute.recovered_prefix(self.db, self.ledger)
        self.call(*self.run_args, fails=True)
        recover = ["phase-recover", "--backend", "mac", "--allow-loopback"]
        self.assertIn("not expired", self.call(*recover, db=self.ledger, fails=True))
        with closing(sqlite3.connect(self.ledger)) as db:
            deadline = db.execute("select started+deadline from entries").fetchone()[0]
        time.sleep(max(0.01, deadline / 1000 - time.time() + 0.01))
        result = self.call(*recover, db=self.ledger)
        self.assertEqual(result["closed"], 1)
        self.assertEqual(result["ledger"]["charged"], before["charged"])
        with self.assertRaises(ValueError):
            execute.recovered_prefix(self.db, self.phase_b)
        self.assertEqual(
            execute.recovered_prefix(self.db, self.ledger), self.call("verify")["hash"]
        )
        source = json.loads(self.manifest.read_text())
        p1 = self.tmp / "prev.opening"
        p2 = self.tmp / "end"
        counters = {"0": {"requests_deferred": 0, "requests_processing": 0}}
        p1.write_text(json.dumps(dict(previous=[0, 0, 0, 0], before=counters)))
        p2.write_text(json.dumps(counters))
        with (
            patch.dict(meter.MANIFEST, source, clear=True),
            patch.dict(meter.PROFILES, source["profiles"], clear=True),
        ):
            receipt = interruption.record(
                self.tmp, "loss", 1, p1, p2, self.call("verify")["hash"]
            )
            self.assertEqual(receipt["unknown"], [1])
            self.assertIsNone(receipt["wall_ms"])
            self.assertEqual(receipt["current"], before["charged"])
        outcome = self.execute()
        self.assertEqual(outcome["turns"], 2)
        self.assertEqual(outcome["spent"], 1073 + 2 * 94)
        self.assertEqual(self.status()["observed"], [2, 146, 42])
        lost = self.events("attempt.failed")
        self.assertEqual([r["cause"] for r in lost], ["q1"])
        self.assertTrue(lost[0]["data"]["retry"])
        self.assertNotIn("attempt1", json.dumps(self.call("inspect", "agents")))
        self.assertEqual(
            self.events("budget.consumed")[0]["data"]["source"],
            "reserved_upper_estimate",
        )
        self.assertEqual(len(self.events("run.recovered")), 1)
        self.assertEqual(len(self.raw), 3)
        spans = list(projection.project(self.events(), source))
        trace = [sidecar.values(s) for s in spans if s["name"] == "pi.chat"]
        self.assertEqual(len(trace), 3)
        self.assertEqual(trace[0]["langfuse.observation.metadata.lost_reply"], "1")
        self.assertNotIn("langfuse.observation.usage_details", trace[0])
        self.assertNotIn("langfuse.observation.metadata.lost_reply", trace[1])
