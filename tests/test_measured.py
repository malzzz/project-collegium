"""No deployment access. A disposable counted endpoint exercises the exact Pi path."""

import hashlib
import os
import socketserver
import subprocess
from unittest.mock import patch
import json
import sqlite3
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from test_cli import Harness, BIN


def stream(mode):
    usage = {
        "prompt_tokens": 70,
        "completion_tokens": 31,
        "total_tokens": 101,
        "prompt_tokens_details": {"cached_tokens": 60},
        "completion_tokens_details": {"reasoning_tokens": 16},
    }
    if mode == "mismatch":
        usage.update(prompt_tokens=71, total_tokens=102)
    if mode == "usage-conflict":
        usage["total_tokens"] = 102
    if mode == "unknown-usage":
        usage = None
    values = []

    def add(delta, finish=None):
        v = {
            "id": "test",
            "model": "mock-q",
            "object": "chat.completion.chunk",
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
        }
        if finish:
            v["usage"] = usage
        values.append("data: " + json.dumps(v) + "\n\n")

    add({"role": "assistant", "reasoning_content": "deliberation fixture"})
    for i in range(
        3 if mode == "conflict" else 2 if mode in ("double", "same-id", "mixed") else 1
    ):
        name = (
            "not_a_tool"
            if mode == "bad-name" or (i == 1 and mode == "mixed")
            else "journal"
        )
        raw = {
            "malformed": '{"kind":"note","text":"repair"',
            "missing": '{"kind":"note"}',
            "extra": '{"kind":"note","text":"x","invalid":true}',
        }.get(mode, '{"kind":"note","text":"observed"}')
        if mode == "conflict":
            name = "send"
            raw = json.dumps(
                dict(
                    key="revision",
                    to="exchange",
                    kind="hypothesis",
                    text="original" if i < 2 else "contradiction",
                )
            )
        call_id = "same" if mode == "same-id" else f"call{i}"
        add(
            {
                "tool_calls": [
                    dict(
                        index=i,
                        id=call_id,
                        type="function",
                        function=dict(name=name, arguments=raw[:5]),
                    )
                ]
            }
        )
        add({"tool_calls": [dict(index=i, function=dict(arguments=raw[5:]))]})
    add({}, "length" if mode == "length" else "tool_calls")
    if mode != "cut":
        values.append("data: [DONE]\n\n")
    return "".join(values).encode()


class Measured(Harness):
    def setUp(self):
        super().setUp()
        self.modes = []
        self.measured = []
        self.sent = []
        self.context = 1000
        self.ledger = self.tmp / "phase.sqlite"
        self.count = 70
        self.release = threading.Event()
        self.arrived = threading.Event()
        self.addCleanup(self.release.set)
        self.busy = False
        self.deferred = 0
        owner = self

        class Service(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, d):
                body = d if isinstance(d, bytes) else json.dumps(d).encode()
                self.send_response(200)
                self.send_header(
                    "Content-Type",
                    "text/event-stream" if isinstance(d, bytes) else "application/json",
                )
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/slots":
                    self.reply([dict(is_processing=owner.busy)] * 4)
                elif self.path == "/metrics":
                    self.reply(
                        f"llamacpp:requests_processing 0\nllamacpp:requests_deferred {owner.deferred}\n".encode()
                    )
                elif self.path == "/props":
                    self.reply(
                        dict(
                            model_alias="mock-q",
                            total_slots=4,
                            chat_template="pinned",
                            default_generation_settings={"n_ctx": owner.context},
                            build_info="b1-abcdef0",
                        )
                    )
                else:
                    self.send_error(404)

            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                if self.path == "/v1/chat/completions/input_tokens":
                    owner.measured.append(raw)
                    self.reply({"input_tokens": owner.count})
                elif self.path == "/v1/chat/completions":
                    owner.sent.append(raw)
                    mode = owner.modes.pop(0)
                    if mode == "hang":
                        if len(owner.sent) == 4:
                            owner.arrived.set()
                        owner.release.wait(15)
                        return
                    if mode == "busy":
                        self.send_error(503)
                    else:
                        self.reply(stream(mode))
                else:
                    self.send_error(404)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), Service)
        self.srv = srv
        self.handler = Service
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(
            target=lambda: srv.serve_forever(poll_interval=0.04), daemon=True
        ).start()
        manifest = self.tmp / "manifest"
        manifest.write_text(
            json.dumps(
                dict(
                    alias="mock-q",
                    port=srv.server_port,
                    slot_tokens=1000,
                    engine_revision="abcdef01234567",
                    weights_revision="098765432100",
                    transport="loopback",
                    template_sha256=hashlib.sha256(b"pinned").hexdigest(),
                )
            )
        )
        digest = self.call("phase-init", manifest, db=self.ledger)["manifest_sha256"]
        self.config["models"]["fixture"].update(
            id="mock-q",
            input=80,
            output=200,
            temperature=1,
            loopback_port=srv.server_port,
            llama=dict(
                effort="low",
                thinking_tokens=100,
                seed=123,
                preserve_thinking=True,
                manifest_sha256=digest,
                top_k=20,
                top_p=0.95,
                presence_penalty=0,
            ),
        )
        self.config["population"] = self.config["population"][:1]
        self.config["limits"].update(rounds=1, retries=0)

    def execute(self, *modes):
        self.modes.extend(modes)
        self.create()
        result = self.call("run", "--phase", self.ledger, "--allow-loopback")
        self.assertEqual(self.call("verify")["summary"], result)
        self.assertEqual(len(self.sent), len(modes))
        return result

    def test_bytes_do_not_control_measured_admission(self):
        self.assertEqual(self.execute("double")["turns"], 1)
        self.assertEqual(self.measured, self.sent)
        self.assertGreater(len(self.sent[0]) / 4, 80)
        self.assertEqual(len(self.events("tool.executed")), 2)
        self.assertEqual(self.events("budget.consumed")[0]["data"]["spent"], 101)
        self.assertEqual(self.events("budget.consumed")[0]["data"]["refund"], 179)
        metrics = self.events("provider.response")[0]["data"]["metrics"]
        self.assertGreater(metrics["reasoning_bytes"], 0)
        self.assertEqual(
            metrics["usage"]["completion_tokens_details"]["reasoning_tokens"], 16
        )
        self.assertEqual(
            json.loads(self.sent[0])["chat_template_kwargs"]["reasoning_effort"], "low"
        )
        self.assertEqual(
            self.call("phase-status", db=self.ledger)["charged"][:3], [1, 70, 31]
        )

    def test_preview_is_a_private_no_dispatch_control(self):
        self.create()
        head = self.call("verify")
        payload = self.call("preview")
        self.assertEqual(self.call("verify"), head)
        self.assertFalse(self.sent or self.measured)
        self.modes.append("ok")
        self.call("run", "--phase", self.ledger, "--allow-loopback")
        self.assertEqual(payload[0]["body"].encode(), self.sent[0])
        self.call("preview", fails=True)

    def test_requires_pin_and_explicit_authority(self):
        self.create()
        self.assertIn("--phase", self.call("run", "--allow-loopback", fails=True))
        self.context += 1
        self.assertIn(
            "mismatch",
            self.call("run", "--allow-loopback", "--phase", self.ledger, fails=True),
        )
        self.assertFalse(self.sent)

    def test_admission_refused_before_generation(self):
        self.count = 81
        self.assertEqual(self.execute()["spent"], 0)
        self.assertFalse(self.events("provider.dispatch"))
        self.assertEqual(self.call("phase-status", db=self.ledger)["charged"], [0] * 4)

    def test_usage_discrepancy_stops_following_wave(self):
        self.config["limits"]["rounds"] = 2
        self.assertEqual(self.execute("mismatch")["status"], "overrun")
        self.assertFalse(self.events("tool.executed"))
        self.assertEqual(
            self.call("phase-status", db=self.ledger)["overspent_attempts"], 1
        )

    def test_charge_failed_attempts_before_new_grant(self):
        self.config["limits"]["retries"] = 2
        r = self.execute("busy", "cut", "ok")
        self.assertEqual(r["spent"], 280 * 2 + 101)
        s = self.call("phase-status", db=self.ledger)
        self.assertEqual(s["charged"][:3], [3, 210, 431])
        self.assertEqual(s["unknown"], 2)
        self.assertEqual(len(self.events("tool.executed")), 1)
        self.assertEqual(len(self.events("provider.failed")), 2)

    def test_inconsistent_or_missing_usage(self):
        self.config["limits"]["retries"] = 1
        self.assertEqual(self.execute("unknown-usage", "usage-conflict")["spent"], 560)
        self.assertFalse(self.events("tool.executed"))

    def test_invalid_tool_batches_are_atomic(self):
        cases = [
            "malformed",
            "missing",
            "bad-name",
            "same-id",
            "mixed",
            "length",
            "extra",
        ]
        self.config["limits"].update(retries=len(cases) - 1, requests=len(cases))
        self.assertEqual(self.execute(*cases)["spent"], len(cases) * 101)
        self.assertFalse(self.events("tool.executed"))

    def test_repeated_and_conflicting_submissions(self):
        self.config["profiles"]["lab"]["tools"].append("send")
        self.config["communication"].update(channel="exchange")
        self.config["limits"].update(messages=4, per_sender=4)
        self.assertEqual(self.execute("conflict")["messages"], 1)
        self.assertEqual(len(self.events("message.duplicate")), 1)
        self.assertIn("conflict", self.events("tool.denied")[0]["data"]["error"])

    def test_private_socket_has_no_tcp_fallback(self):
        manifest = self.tmp / "manifest"
        manifest.write_text(
            json.dumps({**json.loads(manifest.read_text()), "transport": "ssh-unix"})
        )
        self.ledger = self.tmp / "unix.sqlite"
        self.config["models"]["fixture"]["llama"]["manifest_sha256"] = self.call(
            "phase-init", manifest, db=self.ledger
        )["manifest_sha256"]
        sock = self.tmp / "inference.sock"
        with socketserver.UnixStreamServer(str(sock), self.handler) as server:
            self.create()
            self.modes.append("ok")
            threading.Thread(
                target=lambda: server.serve_forever(poll_interval=0.04), daemon=True
            ).start()
            try:
                with patch.dict(os.environ, COLLEGIUM_SOCKET=str(sock)):
                    sock.chmod(0o666)
                    self.call(
                        "run", "--allow-loopback", "--phase", self.ledger, fails=True
                    )
                    self.assertFalse(self.sent or self.measured)
                    sock.chmod(0o600)
                    self.srv.shutdown()
                    self.srv.server_close()
                    r = self.call("run", "--allow-loopback", "--phase", self.ledger)
                    self.assertEqual(r["turns"], 1)
                    self.assertEqual(self.measured, self.sent)
            finally:
                server.shutdown()

    def test_all_slots_orphaned_and_recovered_without_refund(self):
        self.config["population"] = [
            dict(id=f"p{i}", profile="lab", remit="Run measured test.")
            for i in range(4)
        ]
        self.config["limits"].update(parallelism=4, retries=1, requests=8)
        self.modes = ["hang"] * 4 + ["ok"] * 4
        self.create()
        args = ["run", "--allow-loopback", "--phase", self.ledger]
        with subprocess.Popen(
            [BIN, "--db", self.db, *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as child:
            try:
                self.assertTrue(self.arrived.wait(10))
                self.assertIn(
                    "writer busy",
                    self.call(
                        "phase-recover", "--allow-loopback", db=self.ledger, fails=True
                    ),
                )
            finally:
                child.kill()
                child.communicate()
                self.release.set()
        self.assertIn("pending phase slots", self.call(*args, fails=True))
        self.assertEqual(len(self.sent), 4)
        before = self.call("phase-status", db=self.ledger)
        self.assertEqual(before["pending"], 4)
        self.assertEqual(before["charged"], [4, 280, 800, 300000])

        def recover(fails=True):
            return self.call(
                "phase-recover", "--allow-loopback", db=self.ledger, fails=fails
            )

        self.assertIn("not expired", recover())
        # Advance the fixture's abandoned reservations beyond their hard deadline.
        with closing(sqlite3.connect(self.ledger)) as db:
            db.execute("UPDATE entries SET started=started-76000 WHERE ended IS NULL")
            db.commit()
        self.busy = True
        self.assertIn("busy", recover())
        self.busy = False
        self.deferred = 1
        self.assertIn("queue", recover())
        self.deferred = 0
        closed = recover(False)
        self.assertEqual(closed["closed"], 4)
        self.assertEqual(closed["ledger"]["charged"], before["charged"])
        self.assertEqual(closed["ledger"]["unknown"], 4)
        self.assertEqual(recover(False)["closed"], 0)
        self.assertEqual(self.call(*args)["spent"], 4 * (280 + 101))
        self.assertEqual(len(self.sent), 8)
        self.assertEqual(len(self.events("tool.executed")), 4)
        self.assertEqual(
            self.call("phase-status", db=self.ledger)["observed"], [4, 280, 124]
        )
        self.assertEqual(self.call("verify")["summary"]["turns"], 4)

    def test_unavailable_server(self):
        self.create()
        self.srv.shutdown()
        self.srv.server_close()
        self.call("run", "--phase", self.ledger, "--allow-loopback", fails=True)
        self.assertFalse(self.events("provider.dispatch"))
        self.assertEqual(self.call("inspect")["status"], "created")

    def test_phase_limit_applies_to_next_institution(self):
        # Inject exhausted operator budget before deployment. No generation should occur.
        with closing(sqlite3.connect(self.ledger)) as db:
            db.execute("""INSERT INTO entries(started,source,ticket,body,digest,measured,maximum,deadline)
                         VALUES(1,'direct','lost','{}','test',1,64000,75000)""")
            db.commit()
        self.assertEqual(self.execute()["spent"], 0)
        self.assertIn(
            "phase admission", self.events("attempt.failed")[0]["data"]["error"]
        )
        self.assertEqual(self.call("phase-status", db=self.ledger)["pending"], 1)
