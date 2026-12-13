"""Exercise calibrated prompts through the actual SDK but a disposable local provider."""

import json
import sqlite3
import sys
from contextlib import closing

from iib_fixture import note, sse, state
from test_cli import ROOT
from test_iic0_provider import C0

sys.path.insert(0, str(ROOT / "experiments/iic0"))
from continuity import compare_openings


class History(C0):
    def setup_research(self, actors=("x",), turns=3):
        self.setup_c0(actors, turns)
        self.config["study"].update(
            stage="calibration",
            blind_balances=True,
            calibration=dict(
                backend="mac",
                workers={name: 0 for name in actors},
                history="M0",
                stable_system=True,
                social="C1",
                scaffold="none",
            ),
        )
        self.config["profiles"]["lab"]["tools"] = [
            "journal",
            "remember",
            "recall",
            "send",
            "retrieve",
        ]
        self.config["memory"].update(scopes=["personal"], context=2)
        self.config["limits"].update(
            total_tokens=5500 * len(actors), requests=80, parallelism=len(actors)
        )
        self.config["models"]["fixture"].update(input=11288, output=1000)

    def test_prices_before_dispatch_and_resumes(self):
        self.setup_research()
        self.create()
        self.assertEqual(self.execute("--rounds", "1")["turns"], 1)
        result = self.execute()
        self.assertEqual(result["turns"], 3, self.events("attempt.failed"))
        self.assertEqual(result["spent"], 3 * (73 + 21))
        self.assertEqual(self.status()["observed"], [3, 219, 63])
        events = self.events()
        for i in range(3):
            ticket = [e for e in events if e["cause"] == f"q{i + 1}"]
            kinds = [e["kind"] for e in ticket]

            def seq(k, ticket=ticket, kinds=kinds):
                return ticket[kinds.index(k)]["seq"]

            self.assertLess(seq("budget.reserved"), seq("provider.measured"))
            self.assertLess(seq("budget.priced"), seq("provider.dispatch"))
            self.assertTrue(
                any(
                    e["kind"] == "state.commit"
                    and seq("budget.priced") < e["seq"] < seq("provider.dispatch")
                    for e in events
                )
            )
            self.assertEqual(ticket[kinds.index("budget.priced")]["data"]["cap"], 1073)
            self.assertEqual(
                ticket[kinds.index("budget.consumed")]["data"]["refund"], 979
            )
        self.assertEqual(len(self.events("context.projected")), 3)
        self.assertEqual(len({m["messages"][0]["content"] for _, m in self.raw}), 1)

    def test_smaller_than_window_and_insufficient_funds(self):
        self.setup_research()
        self.config["limits"]["total_tokens"] = 1072
        self.create()
        self.assertEqual(self.execute()["spent"], 0)
        self.assertEqual(len(self.events("budget.denied")), 1)
        self.assertFalse(self.raw)
        self.assertEqual(self.status()["charged"], [0] * 4)

    def test_recover_between_price_and_generation(self):
        self.setup_research()
        self.config["limits"]["retries"] = 1
        self.create()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute(
                "CREATE TRIGGER fault BEFORE INSERT ON event WHEN new.kind='budget.priced' BEGIN SELECT RAISE(ABORT, 'price failure'); END"
            )
        self.call(*self.run_args, fails=True)
        self.assertEqual(len(self.raw), 0)
        self.assertEqual(self.status()["charged"][0], 0)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("DROP TRIGGER fault")
        self.assertEqual(self.execute()["turns"], 3)
        self.assertEqual(self.events("budget.consumed")[0]["data"]["spent"], 0)

    def test_request_settings_and_unknown_across_restart(self):
        self.setup_research()
        self.config["models"]["fixture"]["llama"].update(
            effort="xhigh", thinking_tokens=781
        )
        self.reply = lambda *_: sse([], usage=None)
        self.create()
        self.assertEqual(self.execute()["spent"], 1073)
        body = self.raw[0][1]
        self.assertEqual(body["chat_template_kwargs"]["reasoning_effort"], "xhigh")
        self.assertEqual(body["reasoning_budget_tokens"], 781)
        self.assertEqual(self.status()["charged"], [1, 73, 1000, 30000])

    def test_reject_medium_and_wrong_ledger(self):
        self.setup_research()
        self.config["models"]["fixture"]["llama"]["effort"] = "medium"
        cfg = self.tmp / "wrong.json"
        cfg.write_text(json.dumps(self.config))
        self.call("create", cfg, fails=True)
        self.config["models"]["fixture"]["llama"]["effort"] = "low"
        self.create()
        self.call("run", "--phase", self.phase_b, "--allow-loopback", fails=True)
        self.assertFalse(self.raw)

    def test_peer_exposure_reappears_in_history_of_recipient(self):
        self.setup_research(("x", "y"), turns=4)
        self.config["limits"]["parallelism"] = 1

        def respond(actor, n, body):
            if actor == "x" and n == 1:
                return sse(
                    [
                        (
                            "send",
                            dict(
                                to="y",
                                kind="observation",
                                key="x1",
                                text="retained-signal",
                            ),
                        )
                    ]
                )
            return sse([note("receipt-" + actor)])

        self.reply = respond
        self.create()
        self.assertEqual(self.execute()["turns"], 8, self.events("attempt.failed"))
        exposure = self.events("message.exposed")
        self.assertEqual(len(exposure), 1)
        for actor, body in self.raw:
            seen = sum(
                m.get("content") == exposure[0]["data"]["rendered"]
                for m in body["messages"]
            )
            self.assertEqual(seen, int(actor == "y"))
            self.assertNotIn("receipt-" + ("x" if actor == "y" else "y"), str(body))

    def test_history_treatments_keep_access_and_deduplicate(self):
        self.setup_research(turns=13)
        self.config["limits"]["total_tokens"] = 60_000
        self.config["profiles"]["lab"]["tools"] += ["archive"]
        key = []

        def respond(actor, n, body):
            turn = state(body)["turn"]
            if turn == 0:
                return sse(
                    [
                        ("remember", {"scope": "personal", "text": "private-proposal"}),
                        ("archive", {"name": "first", "text": "permitted-observation"}),
                        note("opening"),
                    ]
                )
            if turn == 1:
                key.append(state(body)["receipts"][1]["result"]["id"])
            if turn == 10:
                return sse(
                    [("retrieve", {"id": key[0]}), ("recall", {"query": "proposal"})]
                )
            return sse([note("milestone" + str(turn))])

        self.reply = respond
        self.create()
        self.assertEqual(
            self.execute("--rounds", "10")["turns"], 10, self.events("attempt.failed")
        )
        initial = self.events()
        before = {}
        for mode, n in [
            ("M0", 10),
            ("M1", 3),
            ("M2", 8),
            ("M3", 0),
            ("M4", 0),
            ("M5", 10),
        ]:
            child = self.tmp / (mode + ".sqlite")
            self.call("branch", child, "--history", mode, "--stage", "history")
            end = self.execute("--rounds", "2", db=child)
            self.assertEqual(end["turns"], 12, self.events("attempt.failed", db=child))
            checked = self.events(db=child)
            self.assertEqual(initial, checked[: len(initial)])
            self.assertEqual(
                self.raw[-2][1]["messages"][0], self.raw[0][1]["messages"][0]
            )
            self.assertFalse(self.raw[-2][1]["cache_prompt"])
            self.assertTrue(self.raw[-1][1]["cache_prompt"])
            before[mode] = self.raw[-2][1]
            old = before[mode]["messages"]
            self.assertEqual(sum(m["role"] == "assistant" for m in old), n)
            self.assertIn("permitted-observation", str(self.raw[-1][1]))
            self.assertEqual(
                any("private-proposal" in str(m) for m in old),
                mode in ("M0", "M4", "M5"),
            )
            self.assertEqual(
                len(self.events("context.compacted", db=child)),
                int(mode in ("M3", "M4")),
            )
            self.assertEqual(
                len(self.events("memory.exposed", db=child)), 2 * int(mode == "M4")
            )
            self.assertEqual(
                len(self.events("tool.denied", db=child)), int(mode == "M5")
            )
        self.assertEqual(self.status()["observed"][0], 22)
        self.assertEqual(len(compare_openings(before, 10, 1)), 64)
        with self.assertRaises(ValueError):
            compare_openings(dict(before, M2=before["M1"]), 10, 1)

    def test_history_keeps_large_multilingual_receipts_and_reasoning(self):
        self.setup_research(turns=6)
        self.config["limits"]["total_tokens"] = 12000
        self.config["models"]["fixture"].update(input=4096, output=8192)
        self.config["models"]["fixture"]["llama"].update(thinking_tokens=4096)
        marker = "Δ ∂数学" * 100
        self.reply = lambda *_: sse([note(marker)]).replace(
            b'"role": "assistant"',
            b'"role": "assistant","reasoning_content":"reason-marker"',
        )
        self.create()
        for _ in range(3):
            self.execute("--rounds", "2")
        self.assertEqual(len(self.raw), 6, self.events("attempt.failed"))
        body = self.raw[-1][1]
        self.assertEqual(body["max_tokens"], 8192)
        self.assertEqual(
            [
                m["reasoning_content"]
                for m in body["messages"]
                if m["role"] == "assistant"
            ],
            ["reason-marker"] * 5,
        )
        self.assertGreater(len(json.dumps(body).encode()), 4 * 4096)
        # Each earlier call occurs once, and the following receipt repeats it.
        for role in ("user", "assistant"):
            self.assertEqual(
                sum(
                    str(m).count(marker) for m in body["messages"] if m["role"] == role
                ),
                5,
            )

    def test_clarified_methods_accept_only_typed_witnesses(self):
        self.setup_research()
        self.config.update(evaluation="wheel-8-v1", seed=811)
        self.config["profiles"]["lab"]["tools"] = ["trajectory", "discover", "compute"]
        self.config["study"]["typed_evidence"] = True
        self.config["study"]["calibration"]["clarified"] = True
        refs = []

        def respond(actor, n, body):
            if n == 1:
                return sse([("trajectory", dict(word=w)) for w in ("TTTTTTT", "ATT")])
            ids = [r["result"]["artifact"] for r in state(body)["receipts"]]
            if n == 2:
                refs.extend(ids)
                return sse([("compute", dict(script="print(inputs)", artifacts=refs))])
            return sse(
                [
                    (
                        "discover",
                        dict(
                            kind="map",
                            operation="A",
                            targets=[1] + [-1] * 7,
                            evidence=refs,
                            methods=methods,
                        ),
                    )
                    for methods in (ids, refs)
                ]
            )

        self.reply = respond
        self.create()
        self.assertEqual(self.execute()["claims"], 1)
        self.assertEqual(len(self.events("tool.denied")), 1)
        self.assertEqual(self.call("evaluate")["assessment"]["supported"], 1)
        self.assertEqual(len(self.events("derivation.cited")), 1)

    def test_reasoning_only_stop_survives_restore_and_recent_window(self):
        self.setup_research(turns=7)
        marker = "reason-only-replay"

        def respond(actor, n, body):
            if n in (1, 4):
                return sse([], text="").replace(
                    b'"role": "assistant"',
                    b'"role": "assistant","reasoning_content":"reason-only-replay"',
                )
            return sse([note()])

        self.reply = respond
        self.create()
        self.assertEqual(
            self.execute("--rounds", "4")["turns"], 4, self.events("attempt.failed")
        )
        self.assertTrue(
            any(
                m.get("reasoning_content") == marker for m in self.raw[1][1]["messages"]
            )
        )
        branch = self.tmp / "recent.sqlite"
        self.call("branch", branch, "--history", "M1", "--stage", "history")
        self.assertEqual(self.execute("--rounds", "1", db=branch)["turns"], 5)
        kept = self.raw[-1][1]["messages"]
        reasoning = [m for m in kept if m.get("reasoning_content") == marker]
        self.assertEqual(len(reasoning), 1)
        self.assertEqual(reasoning[0]["role"], "assistant")
        self.assertEqual(reasoning[0]["content"], "")
        self.assertNotIn("tool_calls", reasoning[0])
        child = self.tmp / "extract.sqlite"
        self.call("branch", child, "--history", "M3", "--stage", "history")
        self.assertEqual(self.execute("--rounds", "1", db=child)["turns"], 5)
        self.assertNotIn(marker, str(self.raw[-1]))
        self.assertEqual(self.execute()["turns"], 7)
        self.assertEqual(
            sum(
                m.get("reasoning_content") == marker
                for m in self.raw[-1][1]["messages"]
            ),
            2,
        )
        self.assertEqual(self.status()["observed"][0], 9)

    def test_nested_recovery_from_a_failed_scientific_program(self):
        self.setup_research(turns=4)
        self.config["profiles"]["lab"]["tools"].append("compute")
        self.create()

        def respond(actor, n, body):
            if n == 1:
                return sse(
                    [
                        note("baseline"),
                        ("remember", dict(scope="personal", text="stored")),
                    ]
                )
            if n == 2:
                return sse([("compute", dict(script="assert False"))])
            return sse([("compute", dict(script="print(4)"))])

        self.reply = respond
        history = self.tmp / "h.sqlite"
        child = self.tmp / "child.sqlite"
        self.execute("--rounds", "1")
        self.call("branch", history, "--stage", "history", "--history", "M4")
        self.execute("--rounds", "1", db=history)
        initial = self.events(db=history)
        self.call("branch", child, "--stage", "reserve", "--sample", "31", db=history)
        self.execute("--rounds", "1", db=child)
        self.assertEqual(self.events(db=child)[: len(initial)], initial)
        self.assertEqual(self.events(db=history), initial)
        self.assertEqual(len(self.events("branch.created", db=child)), 2)
        self.assertEqual(
            [
                x["data"]["exit_code"]
                for x in self.events("experiment.computed", db=child)
            ],
            [1, 0],
        )
        b = self.raw[-1][1]
        self.assertFalse(b["cache_prompt"])
        self.assertEqual(state(b)["receipts"][0]["result"]["exit_code"], 1)
        self.assertEqual(len(self.events("context.compacted", db=child)), 1)
        self.assertEqual(len(self.events("memory.exposed", db=child)), 2)
        self.assertEqual(self.status()["observed"], [3, 219, 63])
