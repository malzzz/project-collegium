"""Fault injection uses owned subprocesses, disposable SQLite files and loopback."""
import json
import os
from pathlib import Path
import signal
import sqlite3
from contextlib import closing
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from test_cli import BIN, Harness


class Branches(Harness):
    def test_interventions(self):
        self.config["limits"].update(messages=4, per_sender=2, compact_every=0)
        self.config["profiles"]["lab"]["tools"].append("send")
        for m in self.config["population"]:
            m["group"] = "lab"
        self.config["communication"].update(channel="group", attention="fifo", width=2)
        self.create()
        self.call("run", "--rounds", "1")
        base = self.call("inspect", "state")
        at = self.call("checkpoints")[-1]
        prefix = self.events()
        target = dict(message="m00000001", recipient="ben")
        plans = {
            "control": [], "withhold": [dict(action="withhold")],
            "mask": [dict(action="mask")], "delay": [dict(action="delay", rounds=1)],
            "replace": [dict(action="replace", text="Report contradiction")],
            "summary": [dict(action="summarize", text="Short version"), dict(action="mask")],
        }
        for sample, (name, changes) in enumerate(plans.items()):
            dest = self.tmp / (name + ".sqlite")
            args = [x for change in changes for x in ("--edit", json.dumps(dict(target, **change)))]
            child = self.call("branch", dest, "--at", str(at["sequence"]), "--sample", str(sample), *args)
            self.assertEqual(child["lineage"]["parent_head"], at["hash"])
            self.assertEqual(self.events(db=dest)[:len(prefix)], prefix)
            start = self.call("inspect", "state", db=dest)
            for k in ("agents", "artifacts", "memories", "claims", "config", "pending", "requests"):
                self.assertEqual(start[k], base[k])
            self.assertEqual(self.call("resume", "--rounds", "1", db=dest)["turns"], 4)
            messages = [json.loads(e["data"]["rendered"]) for e in self.events("message.exposed", dest)
                        if e["actor"] == "ben"]
            if name in ("withhold", "delay"):
                self.assertFalse(messages)
            else:
                self.assertEqual(messages[0]["sender"], "anonymous" if name in ("mask", "summary") else "ada")
                expected = {"replace": "Report contradiction", "summary": "Short version"}.get(name, "The sum may need a mixed term.")
                self.assertEqual(messages[0]["text"], expected)
                note = self.call("inspect", "agent", "ben", db=dest)["journal"][-1]
                self.assertIn(expected, note["entry"]["text"])
            if name == "delay":
                self.call("resume", db=dest)
                self.assertEqual(len(self.events("message.exposed", dest)), 2)
            if name == "control":
                self.call("branch", self.tmp / "late.sqlite", "--edit",
                          json.dumps(dict(target, action="withhold")), fails=True, db=dest)
                self.assertFalse((self.tmp / "late.sqlite").exists())
        self.assertEqual(self.call("inspect", "state"), base)
        self.assertEqual(self.events(), prefix)
        self.call("branch", self.tmp / "bad.sqlite", "--at", "1", fails=True)


def stream(usage, text="measurement", tools=None):
    chunks = []
    start = {"role": "assistant", "tool_calls": tools} if tools else {"role": "assistant", "content": text}
    for delta, finish in [(start, None), ({}, "tool_calls" if tools else "stop")]:
        value = dict(id="test", model="fixture", created=1, object="chat.completion.chunk",
                     choices=[dict(index=0, delta=delta, finish_reason=finish)])
        if finish and usage:
            value["usage"] = dict(prompt_tokens=usage[0], completion_tokens=usage[1],
                                  total_tokens=sum(usage))
        chunks.append("data: " + json.dumps(value) + "\n\n")
    return ("".join(chunks) + "data: [DONE]\n\n").encode()


class Faults(Harness):
    def setUp(self):
        super().setUp()
        self.config["population"] = self.config["population"][:1]
        self.config["limits"].update(rounds=1, requests=2)

    def endpoint(self, modes):
        self.arrived = threading.Event()
        self.release = threading.Event()
        self.four = threading.Event()
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                owner.requests.append((self.path, self.headers, raw))
                mode = modes.pop(0) if modes else "unexpected"
                if len(owner.requests)==4:
                    owner.four.set()
                if mode == "stall-first":
                    prompt = json.loads(json.loads(raw)["messages"][1]["content"][0]["text"])
                    mode = "block" if prompt["agent"] == "ada" else "ok"
                if mode == "block":
                    owner.arrived.set()
                    owner.release.wait(15)
                if mode in ("error", "unexpected"):
                    self.send_error(503)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                usage = {"missing": None, "overrun": (6500, 100)}.get(mode, (22, 4))
                calls = None
                if mode in ("unknown", "invalid", "many"):
                    calls = []
                    for i in range(6 if mode == "many" else 1):
                        args = {} if mode == "invalid" else {"kind": "note", "text": "proposal"}
                        name = "unavailable" if mode == "unknown" else "journal"
                        calls.append(dict(index=i, id=f"c{i}", type="function",
                                          function=dict(name=name, arguments=json.dumps(args))))
                data = stream(usage, tools=calls)
                try:
                    self.wfile.write(data[:40] if mode == "cut" else data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *args):
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.addCleanup(self.release.set)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.config["models"]["fixture"]["loopback_port"] = srv.server_port
        self.create()
        self.assertIn("--allow-loopback", self.call("run", fails=True))
        self.assertEqual(len(self.requests), 0)

    def live(self):
        proc = subprocess.Popen([BIN, "--db", self.db, "run", "--allow-loopback"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: proc.poll() is None and (proc.kill(), proc.communicate()))
        self.assertTrue(self.arrived.wait(10))
        return proc

    def test_orchestrator_kill_and_writer_exclusion(self):
        self.endpoint(["block", "ok"])
        proc = self.live()
        self.assertIn("writer busy", self.call("resume", "--allow-loopback", fails=True))
        self.call("branch", self.tmp / "unsafe.sqlite", fails=True)
        proc.kill()
        proc.communicate(timeout=10)
        self.release.set()
        self.assertEqual(self.call("inspect")["pending"], 1)
        self.assertEqual(self.call("inspect","usage")["outstanding"],{"q1":6512})
        result = self.call("resume", "--allow-loopback")
        self.assertEqual((result["requests"], result["turns"], result["spent"]), (2, 1, 6512 + 26))
        self.assertEqual(len(self.events("run.recovered")), 1)
        usage=self.call("inspect","usage")
        self.assertEqual(usage["overlapping_debits"]["retry"],26)
        self.assertEqual(usage["overlapping_debits"]["failed"],6512)
        self.assertEqual(len(self.requests), 2)

    def test_worker_kill(self):
        self.endpoint(["block", "ok"])
        proc = self.live()
        pid = self.events("worker.started")[0]["data"]["pid"]
        # Ensure this PID is the owned bubblewrap child before injecting loss.
        children = Path(f"/proc/{proc.pid}/task/{proc.pid}/children").read_text().split()
        self.assertIn(str(pid), children)
        os.kill(pid, signal.SIGKILL)
        self.release.set()
        out, err = proc.communicate(timeout=20)
        self.assertEqual(proc.returncode, 0, err)
        self.assertEqual(json.loads(out)["turns"], 1)
        self.assertEqual(len(self.events("attempt.failed")), 1)
        self.assertEqual(len(self.requests), 2)

    def test_provider_error_and_cut_stream(self):
        self.endpoint(["error", "cut"])
        result = self.call("run", "--allow-loopback")
        self.assertEqual((result["requests"], result["turns"]), (2, 0))
        self.assertEqual(result["spent"], 6512 * 2)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["failed_agents"], ["ada"])
        self.assertEqual(len(self.requests), 2)
        for path, headers, raw in self.requests:
            self.assertEqual(path, "/v1/chat/completions")
            self.assertNotIn("Authorization", headers)
            self.assertEqual(json.loads(raw)["max_tokens"], 512)
        self.assertEqual(len(self.events("attempt.failed")), 2)

    def test_missing_usage(self):
        self.endpoint(["missing"])
        self.assertEqual(self.call("run", "--allow-loopback")["spent"], 6512)
        self.assertEqual(self.events("budget.consumed")[0]["data"]["source"], "reserved_upper_estimate")

    def test_overshoot(self):
        self.config["limits"]["rounds"] = 2
        self.endpoint(["overrun"])
        self.assertEqual(self.call("run", "--allow-loopback")["status"], "overrun")
        self.assertEqual(self.call("inspect", "budget")["ada"]["overshoot"], 88)
        self.assertEqual(len(self.requests), 1)

    def test_lost_settlement_after_tool(self):
        self.create()
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute("""CREATE TRIGGER inject BEFORE INSERT ON event WHEN NEW.kind='tool.executed'
                           BEGIN SELECT RAISE(ABORT,'injected failed settlement'); END""")
        self.assertIn("injected failed settlement", self.call("run", fails=True))
        self.assertEqual(len(self.events("tool.staged")), 1)
        self.assertEqual(len(self.events("tool.executed")), 0)
        self.assertFalse(self.call("inspect", "agent", "ada")["journal"])
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute("DROP TRIGGER inject")
        self.assertEqual(self.call("resume")["turns"], 1)
        self.assertEqual(len(self.call("inspect", "agent", "ada")["journal"]), 1)
        self.assertEqual(len(self.events("tool.executed")), 1)
        charges = self.events("budget.consumed")
        self.assertEqual(charges[0]["data"]["usage"], charges[1]["data"]["usage"])
        self.assertEqual(self.events("attempt.failed")[0]["data"]["staged_discarded"], 1)

    def test_timeout(self):
        self.config["limits"].update(timeout_ms=10, retries=0)
        self.create()
        result = self.call("run")
        self.assertEqual(result["turns"], 0)
        self.assertIn("deadline", self.events("attempt.failed")[0]["data"]["error"])

    def test_storage_fails_before_dispatch(self):
        self.create()
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute("""CREATE TRIGGER inject BEFORE INSERT ON event WHEN NEW.kind='provider.dispatch'
                          BEGIN SELECT RAISE(ABORT,'offline'); END""")
        self.assertIn("storage failure", self.call("run", fails=True))
        self.assertFalse(self.events("provider.dispatch"))
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute("DROP TRIGGER inject")
        self.call("resume")
        self.assertEqual(self.events("budget.consumed")[0]["data"]["spent"], 0)
        self.assertEqual(len(self.events("provider.dispatch")), 1)

    def test_operator_controls_and_exhaustion(self):
        self.config["limits"].update(rounds=4, requests=4)
        self.create()
        self.call("signal", "pause", "ada")
        self.assertEqual(self.call("run")["status"], "suspended")
        self.assertEqual(self.call("inspect")["requests"], 0)
        self.call("signal", "wake", "ada")
        self.assertEqual(self.call("resume", "--rounds", "1")["turns"], 1)
        self.call("signal", "cancel", "ada")
        self.assertEqual(self.call("resume")["status"], "inactive")
        self.assertEqual(len(self.events("control.applied")), 3)
        self.db = self.tmp / "empty.sqlite"
        self.config["limits"]["total_tokens"] = 6511
        self.create()
        self.assertEqual(self.call("run")["status"], "exhausted")
        self.assertEqual(len(self.events("budget.exhausted")), 1)
        self.assertFalse(self.events("worker.started"))

    def test_suspend_while_inference_active(self):
        self.config["limits"].update(rounds=4, requests=4)
        self.endpoint(["block", "ok"])
        proc = self.live()
        self.call("signal", "suspend")
        self.release.set()
        out, err = proc.communicate(timeout=20)
        self.assertEqual(proc.returncode, 0, err)
        self.assertEqual(json.loads(out)["status"], "suspended")
        self.assertEqual(len(self.requests), 1)
        self.call("signal", "stop")
        self.assertEqual(self.call("resume", "--allow-loopback")["status"], "stopped")
        self.assertEqual(len(self.requests), 1)

    def test_slow_first_request_leaves_other_slot_available(self):
        self.config["population"] = [dict(self.config["population"][0], id=agent)
                                     for agent in ("ada", "bee", "cy", "dee")]
        self.config["limits"].update(requests=4, parallelism=2)
        self.endpoint(["stall-first"]*4)
        proc = self.live()
        fourth_arrived = self.four.wait(4)
        self.release.set()
        out, err = proc.communicate(timeout=20)
        self.assertEqual(proc.returncode, 0, err)
        self.assertTrue(fourth_arrived, "slow first slot blocked unrelated dispatches")
        self.assertEqual(json.loads(out)["turns"], 4)
        self.assertEqual([e["actor"] for e in self.events("agent.response")],
                         ["ada", "bee", "cy", "dee"])

    def test_reported_overrun_revokes_unsent_reservations(self):
        self.config["population"] += [dict(self.config["population"][0], id="second")]
        self.config["limits"]["parallelism"] = 1
        self.endpoint(["overrun"])
        result = self.call("run", "--allow-loopback")
        self.assertEqual(result["status"], "overrun")
        self.assertEqual(len(self.requests), 1)
        charges = self.events("budget.consumed")
        self.assertEqual(charges[1]["data"]["spent"], 0)
        self.assertEqual(charges[1]["data"]["refund"], 6512)
        self.assertEqual(result["spent"], 6600)
        self.assertEqual(self.call("verify")["summary"], result)

    def invalid_batch(self, mode):
        self.config["limits"].update(retries=0)
        self.endpoint([mode])
        result = self.call("run", "--allow-loopback")
        self.assertEqual((result["status"], result["spent"]), ("failed", 26))
        self.assertEqual(len(self.requests), 1)
        self.assertFalse(self.events("tool.executed"))
        self.assertFalse(self.call("inspect", "agent", "ada")["journal"])
        self.assertEqual(len(self.events("attempt.failed")), 1)

    def test_tool_validation_cannot_spend_twice(self):
        self.invalid_batch("invalid")

    def test_unknown_tool_cannot_spend_twice(self):
        self.invalid_batch("unknown")

    def test_oversized_batch_discards_staged_tools(self):
        self.invalid_batch("many")
        self.assertEqual(len(self.events("tool.staged")), 4)

    def test_request_guard_refuses_oversized_context(self):
        self.config["limits"].update(retries=0)
        self.config["models"]["fixture"]["input"] = 1
        self.endpoint(["unexpected"])
        result = self.call("run", "--allow-loopback")
        self.assertFalse(self.requests)
        self.assertEqual(result["spent"], 0)
        self.assertIn("outside grant", self.events("attempt.failed")[0]["data"]["error"])
