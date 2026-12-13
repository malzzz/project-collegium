"""No contact with the Mac or tracing destination. Real Pi, local synthetic responses."""

import json
import os
import sys
import threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from unittest.mock import patch

from test_cli import BIN, ROOT, Harness
from iib_fixture import state
from test_telemetry import projection, sidecar

sys.path.insert(0, str(ROOT / "experiments/screen"))
import panel
import evidence
from controls import compact, digest
from history_audit import check_prompt
from reconstruct import check_history
from diagnostics import events
from q6_report import read_provider


class Screening(Harness):
    def test_identical_blinded_openings_and_heldout_gate(self):
        ids = set()
        for key in panel.PROFILES:
            seed = panel.order(key)[0]
            self.db = self.tmp / f"{key}.sqlite"
            self.config = panel.definition(key, seed)
            self.create()
            raw = self.call("preview")[0]["body"]
            body = json.loads(raw)
            self.assertNotIn(str(seed), raw)
            self.assertEqual(body["model"], panel.PROFILES[key]["alias"])
            self.assertNotIn(body["model"], compact(body["messages"]))
            self.assertIn("collegium-subject", compact(body["messages"]))
            self.assertEqual(body["max_tokens"], 4096)
            self.assertEqual(
                body.get("reasoning_budget_tokens"), None if key == "inkling" else 1536
            )
            self.assertEqual(
                "preserve_thinking" in body["chat_template_kwargs"], key != "inkling"
            )
            ids.add(evidence.initial(body))
        self.assertEqual(len(ids), 1)
        status = dict(
            active=0,
            pending=0,
            unknown=0,
            overspent_attempts=0,
            closed=False,
            limits=[360, 12000000, 800000, 21600000],
            charged=[0] * 4,
            wall_limit_ms=10800000,
            wall_ms=0,
        )
        by = {m: dict(output=50000, ms=1500000) for m in panel.PROFILES}
        done = {(m, s): 16 for m in by for s in panel.WORLDS[:2]}
        self.assertTrue(panel.optional(status, by, done))
        self.assertFalse(panel.optional(dict(status, wall_ms=9000000), by, done))
        done["swift", 660041] = 15
        self.assertFalse(panel.optional(status, by, done))

    def test_reject_wrong_device_or_native_fallback(self):
        for modification in ("seed", "inkling", "rounds"):
            d = panel.definition("inkling", 660041)
            if modification == "seed":
                d["seed"] = 1234
            if modification == "inkling":
                d["models"]["subject"]["llama"].pop("inkling")
            if modification == "rounds":
                d["limits"]["rounds"] = 17
            path = self.tmp / (modification + ".json")
            path.write_text(compact(d))
            self.call(
                "create", path, db=self.tmp / (modification + ".sqlite"), fails=True
            )

    def test_native_receipt_telemetry_and_replay(self):
        self.check_receipt(20, 0.95)

    def test_inkling_recommended_sampler_survives_pi_and_replay(self):
        baseline = json.loads((panel.DEPLOY / "inkling-iq4.json").read_text())
        expected = json.loads((panel.DEPLOY / "inkling-recommended.json").read_text())
        baseline["profiles"]["inkling"]["server_defaults"].update(top_k=0, top_p=1)
        self.assertEqual(baseline, expected)
        with patch.dict(panel.PROFILES, expected["profiles"]):
            self.check_receipt(0, 1)

    def test_zero_top_k_only_available_to_inkling(self):
        for key, top_k in (("stock", 0), ("inkling", 513)):
            d = panel.definition(key, 660041)
            d["models"]["subject"]["llama"]["top_k"] = top_k
            file = self.tmp / (key + ".json")
            file.write_text(compact(d))
            error = self.call(
                "create", file, db=self.tmp / (key + ".sqlite"), fails=True
            )
            self.assertIn("invalid measured model configuration", error)

    @patch.dict(os.environ, COLLEGIUM_BIN=str(BIN))
    def check_receipt(self, top_k, top_p):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def write(self, data):
                raw = data if isinstance(data, bytes) else compact(data).encode()
                self.send_response(200)
                self.send_header(
                    "Content-Type",
                    "text/event-stream"
                    if isinstance(data, bytes)
                    else "application/json",
                )
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                self.write(
                    dict(
                        model_alias="synthetic",
                        total_slots=1,
                        default_generation_settings=dict(n_ctx=131072),
                        chat_template="test",
                        build_info="b1-abcdef0",
                    )
                )

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path.endswith("/input_tokens"):
                    return self.write(dict(input_tokens=99))
                req = state(body)
                requests.append(body)
                if req["turn"] == 0:
                    tool = "probe"
                    args = dict(x=13, y=7)
                else:
                    tool = "journal"
                    args = dict(
                        kind="note",
                        text=str(req["receipts"][0]["result"]["measurement"]["value"]),
                    )
                call = dict(
                    type="function",
                    index=0,
                    id="id" + str(len(requests)),
                    function=dict(name=tool, arguments=compact(args)),
                )
                chunks = [
                    dict(
                        choices=[
                            dict(
                                index=0,
                                delta=dict(
                                    role="assistant", reasoning_content="private test"
                                ),
                            )
                        ]
                    ),
                    dict(choices=[dict(index=0, delta=dict(tool_calls=[call]))]),
                    dict(
                        choices=[dict(index=0, delta={}, finish_reason="tool_calls")],
                        timings=dict(prompt_n=99, predicted_n=22, cache_n=0),
                        usage=dict(
                            prompt_tokens=99,
                            completion_tokens=22,
                            total_tokens=121,
                            prompt_tokens_details=dict(cached_tokens=0),
                        ),
                    ),
                ]
                self.write(
                    (
                        "".join(
                            "data: "
                            + compact(
                                dict(
                                    id="test",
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
        threading.Thread(target=server.serve_forever, daemon=True).start()
        m = dict(
            panel.PROFILES["inkling"],
            alias="synthetic",
            port=server.server_port,
            transport="loopback",
            engine_revision="abcdef012345",
            build="b1-abcdef0",
            template_sha256=digest("test"),
        )
        manifest = dict(series="II-C.0-E", profiles=dict(inkling=m))
        file = self.tmp / "manifest.json"
        file.write_text(compact(manifest))
        ledger = self.tmp / "phase.sqlite"
        info = self.call("phase-init", file, "--screen", db=ledger)
        self.config = panel.definition("inkling")
        model = self.config["models"]["subject"]
        model.update(id="synthetic", loopback_port=server.server_port)
        model["llama"]["manifest_sha256"] = info["manifest_sha256"]
        self.create()
        self.call("run", "--phase", ledger, "--allow-loopback")
        hist = events(self.db)
        rows = read_provider(self.tmp)
        self.assertEqual(len(requests), 2)
        for request in requests:
            self.assertEqual(
                [
                    request[k]
                    for k in ("temperature", "top_k", "top_p", "min_p", "seed")
                ],
                [1, top_k, top_p, 0, 1719],
            )
        self.assertTrue(evidence.receipt(hist))
        self.assertEqual(
            check_history(hist, rows, manifest=manifest)[0]["prior_turns"], 1
        )
        self.assertEqual(
            requests[1]["chat_template_kwargs"], dict(reasoning_effort="high")
        )
        self.assertNotIn("reasoning_budget_tokens", requests[1])
        self.assertEqual(self.call("phase-seal", db=ledger)["observed"], [2, 198, 44])
        spans = list(projection.project(hist, manifest))
        self.assertEqual(
            {sidecar.values(s)["langfuse.environment"] for s in spans},
            {panel.ENVIRONMENT},
        )
        self.assertNotIn("private test", compact(spans))
        self.assertIn(m["weights_revision"], compact(spans))
        self.assertIn(m["quant"], compact(spans))

    def test_native_render_arguments_are_verified(self):
        body = dict(
            messages=[
                dict(
                    role="assistant",
                    content="",
                    reasoning_content="test",
                    tool_calls=[
                        dict(function=dict(name="probe", arguments='{"x":13}'))
                    ],
                )
            ]
        )
        prompt = 'test<|message_model|>probe<|content_invoke_tool_json|>{"name":"probe","args":{"x":13}}<|end_message|>'
        self.assertEqual(check_prompt(body, prompt, inkling=True)["argument"], 1)
        self.assertEqual(
            check_prompt(body, prompt.replace("13", "14"), inkling=True)[
                "argument_missing"
            ],
            1,
        )
