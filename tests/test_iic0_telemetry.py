"""Standalone export fixtures with a simulated v4 API and no credentials."""

import json
import sqlite3
from contextlib import closing

from iib_fixture import note, sse
from test_iic0_provider import C0
from test_telemetry import Client, projection, sidecar


class Simulation(Client):
    environment = "collegium-ii-c0"

    def observations(self, session):
        for row in super().observations(session):
            row["environment"] = self.environment
            row["modelParameters"] = {
                k: str(v).lower() if isinstance(v, bool) else v
                for k, v in row["modelParameters"].items()
            }
            yield row


class Trace(C0):
    def test_branches_direct_coverage_dedup_and_content_boundary(self):
        self.setup_c0()
        self.config["study"].update(
            stage="sustained",
            blind_balances=True,
            calibration=dict(
                backend="mac",
                workers={"x": 0},
                history="M0",
                social="C1",
                scaffold="none",
            ),
        )
        self.config["objective"] = "PRIVATE_DIRECTION"
        self.reply = lambda *_: sse([note("PRIVATE_NOTE")])
        self.call(*self.direct(), db=self.ledger)
        self.create()
        self.execute("--rounds", "1")
        child = self.tmp / "cut.sqlite"
        self.call("branch", child, "--stage", "history", "--history", "M1")
        self.execute("--rounds", "1", db=child)
        self.execute("--rounds", "1")
        manifest = json.loads(self.manifest.read_text())
        spans = list(projection.direct(self.ledger, manifest))
        for db in (self.db, child):
            spans.extend(projection.project(self.events(db=db), manifest))
        for banned in (
            "PRIVATE_",
            'role":"user',
            "reasoning_content",
            "api_key",
            "Authorization",
            "observation.input",
            "observation.output",
        ):
            self.assertNotIn(banned, json.dumps(spans))
        self.assertEqual(
            {sidecar.values(s)["langfuse.environment"] for s in spans},
            {"collegium-ii-c0"},
        )
        self.assertTrue(any(s["name"] == "budget.priced" for s in spans))
        info = [sidecar.values(s) for s in spans if s["name"] == "pi.chat"]
        self.assertEqual(
            {s["langfuse.observation.metadata.history"] for s in info}, {"M0", "M1"}
        )
        self.assertTrue(
            all(s["langfuse.observation.metadata.reserved"] == "1073" for s in info)
        )
        with closing(sqlite3.connect(self.tmp / "journal.sqlite")) as db:
            client = Simulation()
            box = sidecar.Outbox(db, client)
            box.publish(spans, simulate_lost_ack=True)
            box.publish(spans)
            report = box.readback(spans, strict=True)
            self.assertEqual(report["generations"], 4)
            self.assertEqual(report["observed_usage"], [292, 84])
            self.assertEqual(
                report["duplicates"] + report["mismatch"] + report["missing"], 0, report
            )
            client.environment = "wrong"
            self.assertGreater(box.readback(spans)["mismatch"], 0)
