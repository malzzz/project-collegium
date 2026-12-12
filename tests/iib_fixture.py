"""Private loopback transport. No model service, implicit environment or external network."""

from collections import Counter
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import hashlib
import json
import subprocess
import threading
from test_cli import BIN, Harness


def sse(actions, finish=None, usage=(73, 21), text="ok"):
    calls = [
        {
            "id": "c" + str(i),
            "index": i,
            "type": "function",
            "function": {
                "name": k,
                "arguments": v if isinstance(v, str) else json.dumps(v),
            },
        }
        for i, (k, v) in enumerate(actions)
    ]
    delta = {"role": "assistant"}
    if calls:
        delta["tool_calls"] = calls
    else:
        delta["content"] = text
    chunks = []
    for d, stop in [(delta, None), ({}, finish or ("tool_calls" if calls else "stop"))]:
        msg = {
            "id": "local",
            "object": "chat.completion.chunk",
            "model": "synthetic",
            "choices": [{"index": 0, "delta": d, "finish_reason": stop}],
        }
        if stop and usage:
            msg["usage"] = {
                "prompt_tokens": usage[0],
                "completion_tokens": usage[1],
                "total_tokens": sum(usage),
            }
        chunks.append("data: " + json.dumps(msg) + "\n\n")
    return ("".join(chunks) + "data: [DONE]\n\n").encode()


def note(text="research"):
    return ("journal", dict(kind="note", text=text))


def state(raw):
    for msg in reversed(raw["messages"]):
        if msg["role"] == "user" and isinstance(msg["content"], list):
            data = json.loads(msg["content"][0]["text"])
            if "agent" in data:
                return data
    raise ValueError("no state")


class Study(Harness):
    def setup_study(self, ids, slots=2, schedule="S0", turns=2):
        self.raw = []
        self.counts = Counter()
        self.ongoing = Counter()
        self.overlap = False
        self.release = threading.Event()
        owner = self
        self.reply = lambda actor, n, body: sse([note()])

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def send_data(self, value):
                body = value if isinstance(value, bytes) else json.dumps(value).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.send_header(
                    "Content-Type",
                    "text/event-stream"
                    if isinstance(value, bytes)
                    else "application/json",
                )
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def do_GET(self):
                if self.path == "/props":
                    self.send_data(
                        dict(
                            model_alias="synthetic",
                            total_slots=4,
                            chat_template="pi",
                            default_generation_settings=dict(n_ctx=12288),
                            build_info="b1-abcdef0",
                        )
                    )
                elif self.path == "/metrics":
                    self.send_data(
                        b"llamacpp:requests_processing 0\nllamacpp:requests_deferred 0\n"
                    )
                elif self.path == "/slots":
                    self.send_data([{"is_processing": False}] * 4)
                else:
                    self.send_error(404)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/v1/chat/completions/input_tokens":
                    self.send_data(dict(input_tokens=73))
                    return
                if self.path != "/v1/chat/completions":
                    self.send_error(404)
                    return
                actor = state(body)["agent"]
                owner.raw.append((actor, body))
                owner.counts[actor] += 1
                owner.ongoing[actor] += 1
                if owner.ongoing[actor] > 1:
                    owner.overlap = True
                try:
                    value = owner.reply(actor, owner.counts[actor], body)
                finally:
                    owner.ongoing[actor] -= 1
                if isinstance(value, int):
                    self.send_error(value)
                else:
                    self.send_data(value)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(self.release.set)
        threading.Thread(
            target=lambda: server.serve_forever(poll_interval=0.03), daemon=True
        ).start()
        self.manifest = self.tmp / "manifest.json"
        self.manifest.write_text(
            json.dumps(
                dict(
                    alias="synthetic",
                    port=server.server_port,
                    transport="loopback",
                    weights_revision="abcdef01234567",
                    engine_revision="abcdef01234567",
                    slot_tokens=12288,
                    template_sha256=hashlib.sha256(b"pi").hexdigest(),
                )
            )
        )
        self.ledger = self.tmp / "series.sqlite"
        digest = self.call("phase-init", self.manifest, "--ii-b", db=self.ledger)[
            "manifest_sha256"
        ]
        self.config.update(
            population=[
                dict(id=i, profile="lab", group="east", remit="Investigate.")
                for i in ids
            ],
            study=dict(stage="diagnostic", organization="O1", schedule=schedule),
        )
        self.config["models"]["fixture"] = dict(
            id="synthetic",
            input=7900,
            output=1000,
            temperature=1,
            loopback_port=server.server_port,
            llama=dict(
                effort="low",
                thinking_tokens=316,
                preserve_thinking=True,
                top_p=0.95,
                top_k=20,
                presence_penalty=0,
                seed=1719,
                manifest_sha256=digest,
            ),
        )
        self.config["limits"].update(
            rounds=turns,
            requests=64,
            parallelism=slots,
            retries=0,
            total_tokens=500000,
            tools_per_request=8,
            timeout_ms=18000,
            compact_every=0,
            messages=32,
            per_sender=10,
        )
        self.config["communication"].update(channel="group", attention="fifo", width=3)
        self.run_args = ["run", "--phase", self.ledger, "--allow-loopback"]

    def execute(self, *args, db=None):
        summary = self.call(*self.run_args, *args, db=db)
        self.assertEqual(self.call("verify", db=db)["summary"], summary)
        return summary

    def start(self, *args):
        p = subprocess.Popen(
            [BIN, "--db", self.db, *self.run_args, *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.addCleanup(lambda: p.poll() is None and (p.kill(), p.communicate()))
        return p

    def join(self, proc):
        out, err = proc.communicate(timeout=45)
        self.assertEqual(proc.returncode, 0, err)
        self.assertEqual(self.call("verify")["summary"], json.loads(out))
        return json.loads(out)
