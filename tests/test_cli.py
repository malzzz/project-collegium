"""Black box qualification against the compiled CLI and real Pi worker."""
import json
import os
import pathlib
import sqlite3
from contextlib import closing
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TARGET = json.loads(subprocess.check_output(
    ["cargo", "metadata", "--format-version=1", "--no-deps"], cwd=ROOT))["target_directory"]
BIN = pathlib.Path(os.getenv("COLLEGIUM_BIN", pathlib.Path(TARGET, "debug", "collegium")))


class Harness(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.db = self.tmp / "run.sqlite"
        self.config = json.loads((ROOT / "configs/slice.json").read_text())

    def call(self, *args, db=None, fails=False):
        proc = subprocess.run([BIN, "--db", db or self.db, *args], cwd=ROOT, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
        if fails:
            self.assertNotEqual(proc.returncode, 0)
            return proc.stderr
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def create(self):
        path = self.tmp / "config.json"
        path.write_text(json.dumps(self.config))
        return self.call("create", path)

    def events(self, kind=None, db=None):
        data = subprocess.check_output([BIN, "--db", db or self.db, "export"], cwd=ROOT)
        return [e for e in map(json.loads, data.splitlines()) if kind is None or e["kind"] == kind]

class Lab(Harness):
    def test_lifecycle_and_context(self):
        self.create()
        self.assertEqual(self.call("start", "--rounds", "1")["status"], "suspended")
        first = self.call("inspect", "agents")
        self.assertNotEqual(first["ada"]["entries"][0]["id"], first["ben"]["entries"][0]["id"])
        result = self.call("resume")
        self.assertEqual((result["status"], result["turns"]), ("limit", 6))
        self.assertIn("terminal", self.call("run", fails=True))
        agents = self.call("inspect", "agents")
        for name in agents:
            self.assertEqual(first[name]["entries"][0], agents[name]["entries"][0])
            self.assertEqual(len(agents[name]["journal"]), 3)
        events = self.events()
        self.assertEqual(self.call("verify")["verified"], len(events))
        export = self.tmp / "events.jsonl"
        export.write_text("".join(json.dumps(e)+"\n" for e in events))
        self.assertEqual(self.call("verify", "--input", export)["summary"], result)
        events[0]["actor"] = "tampered"
        export.write_text("".join(json.dumps(e)+"\n" for e in events))
        self.assertIn("broken event chain", self.call("verify", "--input", export, fails=True))
        self.assertEqual(len(self.events("context.compacted")), 2)
        self.assertEqual(sum(e["data"]["spent"] for e in self.events("budget.consumed")), result["spent"])
        self.assertEqual(len(self.events("provider.dispatch")), 6)
        for e in self.events("provider.dispatch"):
            wire = json.loads(e["data"]["body"])
            self.assertEqual([x["function"]["name"] for x in wire["tools"]], ["journal"])
            self.assertNotIn("Look at y" if e["actor"] == "ada" else "Look at x", str(wire))
        with closing(sqlite3.connect(self.db)) as con, con:
            for sql in ["UPDATE event SET data='{}'", "DELETE FROM event"]:
                with self.assertRaises(sqlite3.IntegrityError):
                    con.execute(sql)

    def test_delivery_is_not_exposure(self):
        c = json.loads((ROOT / "configs/institution.json").read_text())
        c["population"] = [m for m in c["population"] if m["id"] in ("a1", "a2")]
        for m in c["population"]:
            del m["reports_to"]
        c["communication"]["attention"] = "manual"
        c["limits"]["rounds"] = 2
        self.config = c
        self.create()
        self.assertEqual(self.call("run")["turns"], 4)
        self.assertEqual(len(self.events("message.delivered")), 2)
        self.assertEqual(self.events("message.exposed"), [])
        self.assertEqual(len(self.events("attention.decision")), 2)
        for e in self.events("provider.dispatch"):
            # Each agent retains its own previous tool call in history. No mail
            # injection appears even when the metadata lists a mailbox handle.
            wire = json.loads(e["data"]["body"])
            self.assertFalse(any(m["role"] == "user" and isinstance(m["content"], str)
                                 and '"mail"' in m["content"] for m in wire["messages"]))
        self.assertEqual(len(self.events("attempt.failed")), 0)

    def test_institution(self):
        self.config = json.loads((ROOT / "configs/institution.json").read_text())
        self.create()
        result = self.call("run")
        self.assertEqual((result["agents"], result["turns"]), (11, 33))
        self.assertEqual(len(self.events("budget.transferred")), 3)
        self.assertEqual(len(self.events("objective.assigned")), 3)
        self.assertEqual(len(self.events("message.delivered")), 35)
        requests = {e["cause"]: e for e in self.events("provider.dispatch")}
        self.assertEqual(self.call("verify")["summary"], result)
        chain = self.call("trace", "m00000001")
        for kind in ("message.published", "message.delivered", "message.exposed", "agent.response"):
            self.assertIn(kind, [e["kind"] for e in chain])
        exposures = self.events("message.exposed")
        self.assertEqual(len(exposures), 35)
        for e in exposures:
            req = requests[e["cause"]]
            self.assertEqual(e["actor"], req["actor"])
            messages = json.loads(req["data"]["body"])["messages"]
            self.assertEqual(messages[e["data"]["position"]]["content"], e["data"]["rendered"])
        usage = self.call("inspect", "usage")
        self.assertEqual(result["spent"], sum(usage["by_role"].values()))
        self.assertEqual(usage["by_source"], {"fixture_estimate":result["spent"]})
        self.assertGreater(usage["overlapping_debits"]["communication"], 0)
        self.assertEqual(usage["overlapping_debits"]["management"],
                         usage["by_role"]["director"] + usage["by_role"]["manager"])
        funds = {e["data"]["fund"] for e in self.events("budget.consumed")}
        self.assertEqual(funds, {"regular", "exploration", "personal"})
        self.assertFalse(self.events("attempt.failed"))

    def test_memory_model_and_workspace(self):
        c = self.config
        c["profiles"]["lab"]["tools"] += ["remember", "archive", "retrieve"]
        c["models"]["alternative"] = dict(c["models"]["fixture"], id="alternative")
        c["memory"].update(scopes=["personal"], context=2, consolidate=True)
        self.create()
        self.assertEqual(self.call("start", "--rounds", "2")["turns"], 4)
        self.assertEqual(self.call("consolidate")["consolidated"], 2)
        self.assertEqual(self.call("consolidate")["consolidated"], 0)
        self.call("assign", "ben", "alternative")
        self.assertEqual(self.call("resume")["turns"], 6)
        self.assertEqual(len(self.events("memory.exposed")), 6)
        self.assertEqual(len(self.events("artifact.created")), 2)
        self.assertEqual(len(self.events("artifact.retrieved")), 4)
        last = {}
        for e in self.events("provider.dispatch"):
            last[e["actor"]] = json.loads(e["data"]["body"])
            self.assertNotIn("private-ben" if e["actor"] == "ada" else "private-ada", e["data"]["body"])
        self.assertEqual(last["ben"]["model"], "alternative")
        self.assertEqual(last["ada"]["model"], "fixture")
        payload = self.call("export", "--otlp")
        spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]
        self.assertEqual(len(spans), 12)
        self.assertNotIn("private-", str(payload))
        self.assertNotIn("unpublished", str(payload))
        for parent, child in zip(spans[::2], spans[1::2]):
            self.assertEqual(child["parentSpanId"], parent["spanId"])
            self.assertEqual(child["traceId"], parent["traceId"])
            self.assertEqual(len(child["traceId"]), 32)

    def test_doctor_and_zero_tool_idle(self):
        result = self.call("doctor")
        self.assertTrue(result["sandbox"]["session"])
        self.assertIn("journal", result["sandbox"]["tools"])
        self.assertNotIn("bash", result["sandbox"]["tools"])
        self.assertFalse(self.db.exists())
        self.config["profiles"]["lab"]["tools"] = []
        self.config["limits"].update(rounds=2, requests=2, parallelism=1)
        self.config["population"] = self.config["population"][:1]
        self.create()
        result = self.call("run")
        self.assertEqual((result["status"], result["turns"]), ("limit", 2))
        self.assertFalse(self.events("tool.executed"))
        self.assertEqual([e["data"]["response"]["text"] for e in self.events("agent.response")],
                         ["Idle", "Idle"])

    def test_cannot_replace_run_or_mutate_terminal_model(self):
        self.create()
        self.call("create", self.tmp / "config.json", fails=True)
        self.call("run")
        self.call("signal", "cancel", "ada", fails=True)
        self.call("assign", "ada", "fixture", fails=True)
        self.assertEqual(self.call("verify")["summary"]["turns"], 6)
