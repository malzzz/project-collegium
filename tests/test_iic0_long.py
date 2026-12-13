"""A sustained, completely synthetic rehearsal. Never load any operator endpoints."""

import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from iib_fixture import state
from test_cli import BIN, ROOT, Harness

sys.path.insert(0, str(ROOT / "experiments/iic0"))
import campaign
import meter
import reconstruct
from controls import compact, digest
from diagnostics import evaluate
from treatments import config


class Long(Harness):
    @patch.dict(os.environ, COLLEGIUM_BIN=str(BIN))
    def test_sustained_history_branch_and_independent_reconstruction(self):
        requests = []

        # Each fake completion has consistent counters, but the text-size
        # routine below is deliberately not a real tokenizer.
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def write(self, data):
                encoded = data if isinstance(data, bytes) else compact(data).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(encoded)))
                self.send_header(
                    "Content-Type",
                    "text/event-stream"
                    if isinstance(data, bytes)
                    else "application/json",
                )
                self.end_headers()
                self.wfile.write(encoded)

            def do_GET(self):
                if self.path != "/props":
                    return self.send_error(404)
                self.write(
                    dict(
                        model_alias="synthetic",
                        total_slots=1,
                        build_info="b1-abcdef0",
                        chat_template="test",
                        default_generation_settings=dict(n_ctx=262144),
                    )
                )

            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                count = (len(raw) + 3) // 4
                if self.path == "/v1/chat/completions/input_tokens":
                    return self.write(dict(input_tokens=count))
                if self.path != "/v1/chat/completions":
                    return self.send_error(404)
                body = json.loads(raw)
                t = state(body)["turn"]
                requests.append((t, count))
                note = ("old-study-" + str(t) + " # ") + "Δ字 " * 185
                action = dict(
                    type="function",
                    index=0,
                    id="call_" + str(t),
                    function=dict(
                        name="journal", arguments=compact(dict(kind="note", text=note))
                    ),
                )
                prev = (
                    min(count - 1, requests[-2][1])
                    if len(requests) > 1 and body["cache_prompt"]
                    else 0
                )
                chunks = [
                    dict(
                        choices=[
                            dict(
                                index=0,
                                delta=dict(
                                    role="assistant",
                                    reasoning_content="retained reasoning " + str(t),
                                ),
                            )
                        ]
                    ),
                    dict(choices=[dict(index=0, delta=dict(tool_calls=[action]))]),
                    dict(
                        choices=[dict(index=0, delta={}, finish_reason="tool_calls")],
                        timings=dict(
                            predicted_n=250, prompt_n=count - prev, cache_n=prev
                        ),
                        usage=dict(
                            prompt_tokens=count,
                            completion_tokens=250,
                            total_tokens=count + 250,
                            prompt_tokens_details=dict(cached_tokens=prev),
                        ),
                    ),
                ]
                self.write(
                    (
                        "".join(
                            "data: "
                            + compact(
                                dict(
                                    id="message",
                                    object="chat.completion.chunk",
                                    model="synthetic",
                                    **c,
                                )
                            )
                            + "\n\n"
                            for c in chunks
                        )
                        + "data: [DONE]\n\n"
                    ).encode()
                )

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(
            target=lambda: server.serve_forever(poll_interval=0.02), daemon=True
        ).start()
        m = dict(
            alias="synthetic",
            port=server.server_port,
            transport="loopback",
            engine_revision="abcdef0" * 6,
            weights_revision="b" * 40,
            slot_tokens=262144,
            workers=1,
            slots=1,
            deadline_ms=900000,
            template_sha256=digest("test"),
        )
        manifest = dict(series="II-C.0", profiles=dict(mac=m))
        f = self.tmp / "profiles.json"
        f.write_text(compact(manifest))
        ledger = self.tmp / "phase.sqlite"
        pin = self.call("phase-init", f, "--ii-c0", db=ledger)["manifest_sha256"]
        self.config = config("fixture", 811, "high", stage="sustained", turns=32)
        model = self.config["models"]["stock"]
        model.update(id="synthetic", loopback_port=server.server_port)
        model["llama"]["manifest_sha256"] = pin
        folder = self.tmp / "research"
        folder.mkdir()
        self.db = folder / "base.sqlite"
        self.create()
        run = ["run", "--phase", ledger, "--allow-loopback"]
        self.call(*run, "--rounds", "24")
        checkpoint = self.call("verify")["hash"]
        short = folder / "recent.sqlite"
        self.call("branch", short, "--history", "M1", "--stage", "history")
        self.assertEqual(self.call(*run)["turns"], 32)
        self.assertEqual(self.call(*run, "--rounds", "3", db=short)["turns"], 27)
        self.assertGreater(requests[31][1], 16384)
        self.assertLess(requests[32][1] * 3, requests[31][1])
        with (
            patch.dict(meter.MANIFEST, manifest, clear=True),
            patch.dict(meter.PROFILES, manifest["profiles"], clear=True),
        ):
            rows, sessions, closure = meter.read(ledger)
            self.assertIsNone(closure)
            self.assertEqual(meter.validate_limits(rows, sessions)["count"], 35)
            seen = {}
            for db in (self.db, short):
                history = self.events(db=db)
                self.assertIn(checkpoint, [e["hash"] for e in history])
                summary, charges = reconstruct.check_history(history, rows, seen=seen)
                self.assertEqual(summary["dispatches"], len(charges))
                result = evaluate(db, rows)
                self.assertEqual(
                    result["summary"]["resource"]["attempts"],
                    32 if db == self.db else 3,
                )
            self.assertEqual(len(seen), 35)
            self.assertEqual(summary["omitted_turns"], 66)
            for j, name, lo, hi in [
                (0, "base", 0, 24),
                (1, "base", 24, 32),
                (2, "recent", 32, 35),
            ]:
                counters = dict(
                    tokens_predicted_total=0,
                    prompt_tokens_cached_total=0,
                    prompt_tokens_total=0,
                )
                fresh = [
                    json.loads(rows[i]["metrics"])["timings"]
                    for i in range(lo + 1, hi + 1)
                ]
                after = dict(
                    tokens_predicted_total=sum(t["predicted_n"] for t in fresh),
                    prompt_tokens_cached_total=sum(t["cache_n"] for t in fresh),
                    prompt_tokens_total=sum(t["prompt_n"] for t in fresh),
                )
                (folder / f"{name}.{j}.timing").write_text(
                    compact(
                        dict(
                            before={"0": counters},
                            after={"0": after},
                            previous=[lo],
                            current=[hi],
                            active_ms=2,
                            wall_ms=3,
                            verify_ms=1,
                            db_bytes=123,
                        )
                    )
                )
            result, tables = campaign.series(self.tmp)
            self.assertEqual(result["accounting"]["count"], 35)
            self.assertEqual(len(tables["curves"]), 59)
            self.assertEqual(len(tables["performance"]), 35)
            self.assertGreater(result["wire"]["shared_observations"], 0)
            self.assertTrue(
                all(
                    r["output_delta"] == r["cached_delta"] == r["fresh_delta"] == 0
                    for r in tables["intervals"]
                )
            )
            self.assertNotIn("old-study-", str(tables))
            bad = dict(rows[1], prompt=rows[1]["prompt"] + 1)
            with self.assertRaises(ValueError):
                meter.parse(bad)
            first = self.events()
            dispatch = next(e for e in first if e["kind"] == "provider.dispatch")
            dispatch["data"]["sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                reconstruct.check_history(first, rows)
            allowance = self.tmp / "cap.json"
            allowance.write_text(
                compact(dict(recovery="retry", roles=dict(researcher=8192)))
            )
            enlarged = self.tmp / "expanded.sqlite"
            cut = next(e["seq"] for e in first if e["hash"] == checkpoint)
            self.call(
                "branch",
                enlarged,
                "--at",
                str(cut),
                "--allowances",
                allowance,
                "--stage",
                "reserve",
            )
            self.assertEqual(self.call(*run, "--rounds", "1", db=enlarged)["turns"], 25)
            h = self.events(db=enlarged)
            rows, _, _ = meter.read(ledger)
            _, charges = reconstruct.check_history(h, rows)
            self.assertEqual(charges[-1]["reserved"], charges[-1]["measured"] + 8192)
            self.assertEqual(charges[-2]["reserved"], charges[-2]["measured"] + 4096)
            # A changed configuration must invalidate the independent replay.
            treatment = next(e for e in h if e["kind"] == "treatment.changed")
            treatment["data"]["study"]["allowances"]["roles"]["researcher"] = 2048
            with self.assertRaisesRegex(ValueError, "allowance policy"):
                reconstruct.check_history(h, rows)
