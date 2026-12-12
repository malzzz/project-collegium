import json
from contextlib import closing
import sqlite3
import threading
import subprocess
import time
from test_cli import BIN
from iib_fixture import Study, note, sse, state


class Async(Study):
    def wait_event(self, kind, actor=None, timeout=8):
        until = time.monotonic() + timeout
        with closing(sqlite3.connect(self.db)) as db:
            while time.monotonic() < until:
                result = db.execute(
                    "SELECT seq FROM event WHERE kind=? AND (? IS NULL OR actor=?) ORDER BY seq LIMIT 1",
                    (kind, actor, actor),
                ).fetchone()
                if result:
                    return result[0]
                time.sleep(0.02)
        self.fail(f"missing {kind} {actor}")

    def block_first(self, name, after):
        arrived = threading.Event()

        def reply(actor, n, body):
            if actor == name and n == 1:
                arrived.set()
                self.release.wait(14)
            return after(actor, n, body)

        self.reply = reply
        proc = self.start()
        self.assertTrue(arrived.wait(7))
        return proc

    def test_fast_researcher_advances_and_inflight_is_frozen(self):
        self.setup_study(["slow", "fast"], schedule="S1", turns=3)
        self.config["profiles"]["lab"]["tools"] += [
            "send",
            "attend",
            "recall",
            "search",
            "remember",
        ]
        self.config["communication"]["channel"] = "exchange"
        self.config["memory"].update(scopes=["group"], context=2)
        self.create()

        def reply(actor, n, _):
            if actor == "fast" and n == 1:
                return sse(
                    [
                        (
                            "send",
                            dict(
                                key="send",
                                to="slow",
                                kind="negative",
                                text="PEER_RESULT",
                            ),
                        ),
                        ("remember", dict(scope="group", text="MEMORY_RESULT")),
                        (
                            "send",
                            dict(
                                key="board",
                                to="exchange",
                                kind="observation",
                                text="FUTURE_RESULT",
                            ),
                        ),
                    ]
                )
            if actor == "slow" and n == 1:
                return sse(
                    [
                        ("attend", dict(id="m00000001", action="ignore")),
                        ("recall", dict(query="RESULT")),
                        ("search", dict(query="RESULT")),
                    ]
                )
            return sse([note()])

        proc = self.block_first("slow", reply)
        self.wait_event("institution.settled", "fast")
        until = time.monotonic() + 6
        while self.counts["fast"] < 3 and time.monotonic() < until:
            time.sleep(0.03)
        self.assertEqual(self.counts["fast"], 3)
        self.assertEqual(self.counts["slow"], 1)
        self.assertEqual(self.call("inspect", "agents")["slow"]["turns"], 0)
        self.release.set()
        self.assertEqual(self.join(proc)["turns"], 6)
        self.assertFalse(self.overlap)
        requests = [raw for id, raw in self.raw if id == "slow"]
        self.assertNotIn("PEER_RESULT", str(requests[0]))
        self.assertIn("PEER_RESULT", str(requests[1]))
        self.assertIn("MEMORY_RESULT", str(requests[1]))
        receipts = state(requests[1])["receipts"]
        self.assertFalse(receipts[0]["ok"])
        self.assertEqual(receipts[1]["result"], [])
        self.assertEqual(receipts[2]["result"]["requested"], [])
        events = self.events()
        self.assertEqual(len(self.events("inference.view")), 6)
        for view in self.events("inference.view"):
            cut = events[view["data"]["cut"] - 1]
            self.assertEqual(cut["kind"], "state.commit")
            self.assertLess(cut["seq"], view["seq"])

    def test_manager_cannot_confiscate_reserved_tokens_or_double_spend(self):
        self.setup_study(["a", "m", "b"], schedule="S1", turns=1)
        self.config["study"]["organization"] = "O2"
        self.config["limits"]["total_tokens"] = 30000
        self.config["allocation"].update(managed=True, transfer_limit=5000)
        self.config["profiles"]["leader"] = dict(
            role="manager",
            tools=["allocate", "direct"],
            model="fixture",
            instruction="Coordinate.",
        )
        self.config["population"][1]["profile"] = "leader"
        for i in (0, 2):
            self.config["population"][i]["reports_to"] = "m"
        self.create()
        self.call("signal", "pause", "b")

        def reply(id, n, body):
            if id != "m":
                return sse([note()])
            return sse(
                [
                    ("allocate", {"amount": amount, "from": "a", "target": "b"})
                    for amount in [2000, 700, 700]
                ]
                + [("direct", dict(target="a", text="LATER_OBJECTIVE"))]
            )

        proc = self.block_first("a", reply)
        self.wait_event("institution.settled", "m")
        agents = self.call("inspect", "agents")
        self.assertEqual(agents["a"]["wallet"]["regular"], 400)
        self.assertEqual(agents["b"]["wallet"]["regular"], 10700)
        self.assertEqual(len(self.events("budget.denied")), 2)
        self.assertEqual(self.call("inspect", "pending")[0]["cap"], 8900)
        self.release.set()
        self.join(proc)
        self.assertEqual(len(self.events("budget.transferred")), 1)
        self.assertEqual(self.call("inspect", "budget")["a"]["regular"], 9206)
        self.assertNotIn(
            "LATER_OBJECTIVE", str(next(r for i, r in self.raw if i == "a"))
        )

    def test_controlled_drain_and_standalone_resume(self):
        self.setup_study(["solo"], slots=1, schedule="S2", turns=3)
        self.create()
        proc = self.block_first("solo", lambda *x: sse([note()]))
        self.assertIn(
            "quiescent", self.call("branch", self.tmp / "invalid", fails=True)
        )
        drainer = subprocess.Popen(
            [BIN, "--db", self.db, "drain", "--wait-ms", "9000"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.addCleanup(
            lambda: drainer.poll() is None and (drainer.kill(), drainer.communicate())
        )
        self.wait_event("control.applied")
        self.assertIsNone(drainer.poll())
        self.release.set()
        self.assertEqual(self.join(proc)["status"], "suspended")
        output, err = drainer.communicate(timeout=10)
        self.assertEqual(drainer.returncode, 0, err)
        cut = json.loads(output)
        self.assertEqual(self.call("verify")["hash"], cut["hash"])
        self.assertEqual(self.call("inspect", "pending"), [])
        branch = self.tmp / "copy"
        self.call("branch", branch, "--at", str(cut["sequence"]))
        self.assertEqual(self.events(db=branch)[: cut["sequence"]], self.events())
        self.assertEqual(self.execute(db=branch)["turns"], 3)
        self.assertEqual(self.call("inspect")["turns"], 1)

    def test_cancel_during_inference_is_charged_without_effect(self):
        self.setup_study(["a"], 1, "S3", turns=3)
        self.create()
        p = self.block_first("a", lambda *x: sse([note("discard")]))
        self.call("signal", "cancel", "a")
        self.wait_event("control.applied")
        self.release.set()
        r = self.join(p)
        self.assertEqual((r["turns"], r["spent"], r["status"]), (0, 94, "inactive"))
        self.assertFalse(self.events("tool.executed"))

    def test_compute_releases_slot_before_settlement(self):
        self.setup_study(["cpu", "peer"], 1, "S1", turns=1)
        self.config["profiles"]["lab"]["tools"].append("compute")
        self.create()
        self.reply = lambda id, n, b: sse(
            [("compute", dict(script="import time; time.sleep(2); print(7)"))]
            if id == "cpu"
            else [note()]
        )
        r = self.execute()
        self.assertEqual(r["turns"], 2)
        self.assertLess(
            self.events("science.started")[0]["seq"],
            self.events("worker.started")[1]["seq"],
        )
        self.assertLess(
            self.events("institution.settled")[0]["seq"],
            self.events("science.finished")[0]["seq"],
        )
        self.assertEqual(self.events("institution.settled")[0]["actor"], "peer")
        self.assertEqual(
            self.events("experiment.computed")[0]["data"]["stdout"]["text"].strip(), "7"
        )

    def test_first_settlement_survives_later_storage_failure(self):
        self.setup_study(["a", "b"], 1, "S1", turns=1)
        self.config["limits"]["retries"] = 1
        self.create()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("""CREATE TRIGGER lose_second BEFORE INSERT ON event
              WHEN NEW.kind='institution.settled' AND NEW.actor='b'
              BEGIN SELECT RAISE(ABORT,'fault after staged tool'); END""")
        self.call(*self.run_args, fails=True)
        self.assertEqual([t["actor"] for t in self.call("inspect", "pending")], ["b"])
        self.assertEqual(len(self.events("tool.executed")), 1)
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("DROP TRIGGER lose_second")
        r = self.execute()
        self.assertEqual((r["spent"], r["turns"]), (282, 2))
        self.assertEqual(dict(self.counts), dict(a=1, b=2))
        self.assertEqual(len(self.events("tool.executed")), 2)

    def test_owner_loss_after_peer_commit_reconciles_only_pending(self):
        self.setup_study(["lost", "peer"], 2, "S1", turns=1)
        self.config["limits"]["retries"] = 1
        self.create()
        proc = self.block_first("lost", lambda *args: sse([note()]))
        self.wait_event("institution.settled", "peer")
        proc.kill()
        proc.communicate()
        self.release.set()
        self.assertEqual(
            [e["actor"] for e in self.call("inspect", "pending")], ["lost"]
        )
        self.assertEqual(self.call("verify")["summary"]["turns"], 1)
        with closing(sqlite3.connect(self.ledger)) as db:
            db.execute("UPDATE entries SET started=started-76000 WHERE ended IS NULL")
            db.commit()
        self.assertEqual(
            self.call("phase-recover", "--allow-loopback", db=self.ledger)["closed"], 1
        )
        result = self.execute()
        self.assertEqual(result["spent"], 8900 + 2 * 94)
        self.assertEqual(self.counts["peer"], 1)
        self.assertEqual(self.counts["lost"], 2)
        self.assertEqual(len(self.events("run.recovered")), 1)
        self.assertEqual(len(self.events("tool.executed")), 2)

    def test_dead_participant_and_no_credit_reactivation(self):
        self.setup_study(["fault", "ok"], 2, "S1", turns=3)
        self.reply = lambda id, n, b: 503 if id == "fault" else sse([note()])
        self.create()
        r = self.execute()
        self.assertEqual(r["failed_agents"], ["fault"])
        self.assertEqual(self.counts["ok"], 3)
        self.assertEqual(r["spent"], 8900 + 3 * 94)

    def test_commit_failure_at_cut_leaves_no_effect_or_dispatch(self):
        self.setup_study(["a"], 1, "S1", turns=1)
        self.config["limits"]["retries"] = 1
        self.create()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("""CREATE TRIGGER fail_cut BEFORE INSERT ON event WHEN NEW.kind='inference.view'
                   BEGIN SELECT RAISE(ABORT,'cut'); END""")
        self.call(*self.run_args, fails=True)
        self.assertEqual(self.call("verify")["summary"]["pending"], 1)
        self.assertFalse(self.raw)
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("DROP TRIGGER fail_cut")
        self.assertEqual(self.execute()["spent"], 94)
        self.assertEqual(self.events("budget.consumed")[0]["data"]["refund"], 8900)

    def test_scientific_timeout_and_exception_are_recorded(self):
        self.setup_study(["a"], 1, "S1", turns=1)
        self.config["profiles"]["lab"]["tools"].append("compute")
        self.reply = lambda *x: sse(
            [
                ("compute", dict(script="import time; time.sleep(12)")),
                ("compute", dict(script="raise RuntimeError('controlled')")),
            ]
        )
        self.create()
        self.assertEqual(self.execute()["turns"], 1)
        self.assertEqual(
            [r["data"]["termination"] for r in self.events("experiment.computed")],
            ["timeout", "failed"],
        )

    def test_drain_during_computation_and_side_effect_rollback(self):
        self.setup_study(["a"], 1, "S1", turns=2)
        self.config["profiles"]["lab"]["tools"].append("compute")
        self.reply = lambda *x: sse(
            [("compute", dict(script="import time; time.sleep(1); print(9)"))]
        )
        self.create()
        p = self.start()
        self.wait_event("science.started")
        self.assertIn("quiescent", self.call("branch", self.tmp / "unsafe", fails=True))
        receipt = self.call("drain")
        self.assertEqual(self.join(p)["turns"], 1)
        self.assertEqual(self.call("verify")["hash"], receipt["hash"])
        self.assertEqual(len(self.events("experiment.computed")), 1)

    def test_stage_full_stops_before_first_dispatch(self):
        self.setup_study(["a", "b"], 2, "S1", turns=2)
        self.config["study"]["stage"] = "Q7"
        self.create()
        with closing(sqlite3.connect(self.ledger)) as db:
            db.executemany(
                """INSERT INTO entries(started,source,ticket,body,digest,measured,maximum,deadline,ended,prompt,completion)
                            VALUES(1,'Q7',?,'{}','test',10,20,75000,2,10,15)""",
                [(i,) for i in range(12)],
            )
            db.commit()
        summary = self.execute()
        self.assertEqual(summary["status"], "series_limit")
        self.assertFalse(self.raw)
        self.assertEqual(self.events("worker.started"), [])
        self.assertEqual(len(self.events("series.exhausted")), 1)

    def test_series_does_not_overcommit_last_completion_positions(self):
        self.setup_study(["a", "b", "c"], 2, "S2", turns=3)
        self.create()
        with closing(sqlite3.connect(self.ledger)) as db:
            db.execute("""INSERT INTO entries(started,source,ticket,body,digest,measured,maximum,deadline,ended,prompt,completion)
                           VALUES(1,'Q6','prior','{}','test',10,127000,75000,2,10,127000)""")
            db.commit()
        self.reply = lambda *args: (time.sleep(0.45), sse([note()]))[1]
        result = self.execute()
        self.assertEqual(result["status"], "series_limit")
        self.assertEqual(len(self.raw), 1)
        self.assertEqual(len(self.events("series.denied")), 1)
        self.assertEqual(result["spent"], 94)
        self.assertEqual(
            self.call("phase-status", db=self.ledger)["charged"][:3], [2, 83, 127021]
        )

    def test_async_transaction_fault_boundaries(self):
        self.setup_study(["a"], 1, "S1", turns=1)
        self.config["limits"]["retries"] = 1
        self.config["profiles"]["lab"]["tools"].append("compute")
        self.reply = lambda *args: sse([("compute", dict(script="print(3)"))])
        for kind in [
            "scheduler.decision",
            "science.started",
            "science.finished",
            "tool.executed",
        ]:
            with self.subTest(kind=kind):
                self.db = self.tmp / (kind + ".sqlite")
                self.create()
                with closing(sqlite3.connect(self.db)) as db:
                    db.execute(f"""CREATE TRIGGER interrupt BEFORE INSERT ON event WHEN NEW.kind='{kind}'
                       BEGIN SELECT RAISE(ABORT,'stage fault'); END""")
                self.call(*self.run_args, fails=True)
                self.assertFalse(self.events("experiment.computed"))
                self.assertEqual(
                    self.call("verify")["summary"]["pending"],
                    int(kind != "scheduler.decision"),
                )
                with closing(sqlite3.connect(self.db)) as db:
                    db.execute("DROP TRIGGER interrupt")
                self.assertEqual(self.execute()["turns"], 1)
                self.assertEqual(len(self.events("experiment.computed")), 1)
                self.assertEqual(
                    len(self.events("budget.consumed")),
                    1 + int(kind != "scheduler.decision"),
                )

    def test_interrupted_checkpoint_stays_queued(self):
        self.setup_study(["a"], 1, "S1", turns=2)
        self.create()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("""CREATE TRIGGER lose_cut BEFORE INSERT ON event WHEN NEW.kind='study.checkpoint'
                        BEGIN SELECT RAISE(ABORT,'checkpoint'); END""")
        self.call("drain", fails=True)
        self.assertEqual(self.call("inspect")["status"], "created")
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("DROP TRIGGER lose_cut")
        self.assertEqual(self.execute()["status"], "suspended")
        self.assertEqual(len(self.events("study.checkpoint")), 1)
        self.assertFalse(self.raw)
        self.assertEqual(self.execute()["turns"], 2)

    def test_slow_manager_cannot_act_on_cancelled_target(self):
        self.setup_study(["manager", "worker"], 1, "S1", turns=1)
        self.config["study"]["organization"] = "O2"
        self.config["profiles"]["leader"] = dict(
            role="manager",
            model="fixture",
            instruction="Coordinate.",
            tools=["allocate", "direct"],
        )
        self.config["population"][0]["profile"] = "leader"
        self.config["population"][1]["reports_to"] = "manager"
        self.config["allocation"].update(managed=True, transfer_limit=3000)
        self.create()

        def reply(*_):
            return sse(
                [
                    ("allocate", dict(target="worker", amount=500)),
                    ("direct", dict(target="worker", text="later")),
                ]
            )

        proc = self.block_first("manager", reply)
        self.call("signal", "cancel", "worker")
        self.wait_event("control.applied")
        self.release.set()
        self.assertEqual(self.join(proc)["turns"], 1)
        self.assertEqual(len(self.events("tool.denied")), 2)
        self.assertFalse(self.events("budget.transferred"))
        self.assertFalse(self.events("message.published"))
