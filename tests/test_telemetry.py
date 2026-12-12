"""No live delivery. Inspect serialized allowlists and fake the transport edge."""

from pathlib import Path
import json
import sqlite3
import sys
from unittest.mock import patch

from test_cli import Harness, ROOT

sys.path.insert(0, str(ROOT / "scripts/otel"))
import projection
import sidecar


class Client:
    destination = "fixture"

    def __init__(self):
        self.sent = []
        self.failures = []
        self.duplicates = False

    def send(self, data):
        if self.failures:
            return self.failures.pop(0)
        self.sent.extend(json.loads(data)["resourceSpans"][0]["scopeSpans"][0]["spans"])
        return "sent"

    def observations(self, session):
        for s in self.sent:
            a = sidecar.values(s)
            if session != a["langfuse.session.id"]:
                continue
            meta = {
                k.split(".")[-1]: v
                for k, v in a.items()
                if k.startswith("langfuse.observation.metadata.")
            }
            record = dict(
                startTime=projection.iso(int(s["startTimeUnixNano"]) // 1_000_000),
                endTime=projection.iso(int(s["endTimeUnixNano"]) // 1_000_000),
                modelParameters=json.loads(
                    a.get("langfuse.observation.model.parameters", "{}")
                ),
                traceId=s["traceId"],
                id=s["spanId"],
                parentObservationId=s.get("parentSpanId"),
                name=s["name"],
                metadata=meta,
                sessionId=session,
                userId=a["langfuse.user.id"],
                traceName=a["langfuse.trace.name"],
                type=a["langfuse.observation.type"].upper(),
                model=a.get("langfuse.observation.model.name"),
                usageDetails=json.loads(
                    a.get("langfuse.observation.usage_details", "{}")
                ),
                level=a["langfuse.observation.level"],
                completionStartTime=a.get("langfuse.observation.completion_start_time"),
            )
            yield record
            if self.duplicates:
                yield record


class Telemetry(Harness):
    def setUp(self):
        super().setUp()
        self.config["objective"] = "Do not expose PRIVATE_SYNTHETIC_STRING"
        self.config["profiles"]["lab"]["instruction"] = "PRIVATE_PROMPT"
        self.config["population"] = self.config["population"][:1]
        self.config["population"][0]["id"] = "PRIVATE_ACTOR"
        self.create()
        self.call("start", "--rounds", "1")
        self.original = self.events()
        self.spans = list(projection.project(self.original))
        self.client = Client()
        self.log = sqlite3.connect(self.tmp / "log.sqlite")
        self.addCleanup(self.log.close)
        self.box = sidecar.Outbox(self.log, self.client)

    def test_omission_and_project_guard(self):
        raw = json.dumps(self.spans)
        for x in [
            "PRIVATE_",
            "Authorization",
            "api_key",
            'prompt":',
            "/home/",
            "journal text",
            "langfuse.observation.input",
        ]:
            self.assertNotIn(x, raw)
        self.assertIn("PRIVATE_", json.dumps(self.original))
        with patch.object(
            sidecar.Langfuse, "read", return_value={"data": [{"name": "other"}]}
        ):
            path = self.tmp / "config"
            path.write_text(
                "LANGFUSE_BASE_URL=https://example.invalid\nLANGFUSE_PUBLIC_KEY=fake\nLANGFUSE_SECRET_KEY=fake\n"
            )
            with self.assertRaisesRegex(ValueError, "wrong Langfuse"):
                sidecar.Langfuse(path, Path(sys.executable))
            path.write_text(path.read_text().replace("https://", "http://"))
            with self.assertRaises(ValueError):
                sidecar.credentials(path)

    def test_reconcile_after_ack_loss_and_restart(self):
        self.box.publish(self.spans, simulate_lost_ack=True)
        self.box = sidecar.Outbox(self.log, self.client)
        self.box.publish(self.spans)
        self.assertEqual(len(self.client.sent), len(self.spans))
        report = self.box.readback(self.spans)
        self.assertEqual(
            (report["missing"], report["duplicates"], report["mismatch"]), (0, 0, 0)
        )
        self.assertGreater(report["observed_usage"][0], 0)
        self.assertEqual(
            self.box.publish(self.spans), {"skipped_verified": len(self.spans)}
        )
        self.client.duplicates = True
        self.assertEqual(self.box.readback(self.spans)["duplicates"], len(self.spans))

    def test_bound_retries_and_recover(self):
        self.client.failures = ["retry"] * 3
        head = self.call("verify")
        self.assertIn("retry", self.box.publish(self.spans))
        self.assertEqual(self.call("verify"), head)
        self.assertFalse(self.client.sent)
        self.assertIn("sent", self.box.publish(self.spans))
        self.assertEqual(self.call("verify"), head)

    def test_branch_reuses_prefix_and_has_parent(self):
        branch = self.tmp / "fork.sqlite"
        self.call("branch", branch)
        self.call("run", db=branch)
        fork = list(projection.project(self.events(db=branch)))
        self.assertTrue(all(s in fork for s in self.spans))
        self.box.publish(self.spans + fork)
        self.assertEqual(len(self.client.sent), len(fork))
        self.assertEqual(self.box.readback(fork)["branches"], 2)
        self.assertIn("langfuse.observation.metadata.parent_head", str(fork))
        self.assertEqual(self.box.readback(fork)["generations"], 3)

    def test_duration_equivalence_is_exact(self):
        s = next(s for s in self.spans if s["name"] == "pi.chat")
        s["attributes"].append(
            projection.attr("langfuse.observation.metadata.predicted_ms", "3086.0")
        )
        self.box.publish([s])
        session = sidecar.values(s)["langfuse.session.id"]
        row = next(self.client.observations(session))
        k = sidecar.key(s)
        row["metadata"]["predicted_ms"] = 3086
        self.assertEqual(sidecar.compare({k: s}, {k: row})["mismatch"], 0)
        row["metadata"]["predicted_ms"] = 3086.001
        self.assertEqual(sidecar.compare({k: s}, {k: row})["mismatch"], 1)

    def test_clock_parameter_and_unknown_span_mismatches(self):
        self.box.publish(self.spans)
        report = self.box.readback(self.spans[:-1], strict=True)
        self.assertEqual(report["unexpected"], 1)
        self.assertEqual(self.box.state(self.spans[0]), "sent")
        s = next(x for x in self.spans if x["name"] == "pi.chat")
        session = sidecar.values(s)["langfuse.session.id"]
        record = next(
            x for x in self.client.observations(session) if x["type"] == "GENERATION"
        )
        record.update(startTime=None, modelParameters={})
        k = sidecar.key(s)
        self.assertEqual(
            sidecar.compare({k: s}, {k: record})["mismatch_fields"],
            {"start": 1, "parameters": 1},
        )

    def test_structured_capture_never_forwards_notes_or_untyped_fields(self):
        def get(kind, data):
            event = dict(kind=kind, data=data, seq=9, hash="1" * 64)
            self.assertEqual(projection.event_fields(event, {}, False)[1], {})
            return projection.event_fields(event, {}, True)[1]

        out = get("claim.proposed", dict(content=dict(text="PRIVATE", coeff=[3, 4, 5])))
        self.assertEqual(
            json.loads(out["langfuse.observation.output"]), {"coeff": [3, 4, 5]}
        )
        self.assertFalse(
            get("claim.proposed", dict(content=dict(coeff=[3, 4, "PRIVATE"])))
        )
        self.assertFalse(
            get(
                "experiment.trajectory",
                dict(trajectory=dict(word="PRIVATE", bits="0100")),
            )
        )
        self.assertEqual(
            len(
                get(
                    "experiment.trajectory",
                    dict(trajectory=dict(word="ATT", bits="0100")),
                )
            ),
            2,
        )
        self.assertFalse(get("note.recorded", dict(text="PRIVATE")))

    def test_measurement_detail_only_exports_numbers(self):
        event = {
            "kind": "experiment.measured",
            "hash": "a" * 64,
            "seq": 1,
            "data": {"measurement": {"x": 3, "y": 4, "value": 2, "private": "PRIVATE"}},
        }
        self.assertFalse(projection.event_fields(event, {}, False)[1])
        details = projection.event_fields(event, {}, True)[1][
            "langfuse.observation.output"
        ]
        self.assertEqual(json.loads(details), dict(x=3, y=4, value=2))
