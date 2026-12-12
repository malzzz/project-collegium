"""Black box qualification against the compiled CLI and real Pi worker."""
import json
import os
import pathlib
import sqlite3
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TARGET = json.loads(subprocess.check_output(
    ["cargo", "metadata", "--format-version=1", "--no-deps"], cwd=ROOT))["target_directory"]
BIN = pathlib.Path(os.getenv("COLLEGIUM_BIN", pathlib.Path(TARGET, "debug", "collegium")))


class Lab(unittest.TestCase):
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
        self.assertEqual(len(self.events("context.compacted")), 2)
        self.assertEqual(sum(e["data"]["spent"] for e in self.events("budget.consumed")), result["spent"])
        self.assertEqual(len(self.events("provider.dispatch")), 6)
        for e in self.events("provider.dispatch"):
            wire = json.loads(e["data"]["body"])
            self.assertEqual([x["function"]["name"] for x in wire["tools"]], ["journal"])
            self.assertNotIn("Look at y" if e["actor"] == "ada" else "Look at x", str(wire))
        with sqlite3.connect(self.db) as con:
            for sql in ["UPDATE event SET data='{}'", "DELETE FROM event"]:
                with self.assertRaises(sqlite3.IntegrityError):
                    con.execute(sql)
