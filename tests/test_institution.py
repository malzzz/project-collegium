from iib_fixture import Study, note, sse, state


def mail(key, to, kind="observation", **opts):
    return ("send", dict(key=key, to=to, kind=kind, text="RESULT_" + key, **opts))


def social(action, **args):
    return ("relate", dict(action=action, reason="Voluntary study", **args))


class Institutions(Study):
    def leader(self, ids, turns, schedule="S1", slots=1):
        self.setup_study(ids, slots, schedule, turns)
        self.config["profiles"]["lead"] = dict(
            model="fixture",
            role="manager",
            instruction="Lead.",
            tools=["manage", "send", "journal", "allocate", "direct", "attend"],
        )
        self.config["study"].update(organization="O2", rules={})
        for member in self.config["population"]:
            if member["id"] == "m":
                member["profile"] = "lead"
            else:
                member["reports_to"] = "m"
        self.config["profiles"]["lab"]["tools"] += ["send", "attend"]
        self.config["allocation"].update(managed=True, transfer_limit=12000)

    def test_priority_next_grant_only_and_advisory_stop(self):
        self.leader(["m", "a", "b"], 2, "S2")
        self.config["study"]["rules"]["cadence"] = {"m": {"periodic": {"every": 8}}}
        self.reply = lambda id, n, b: sse(
            [
                (
                    "manage",
                    dict(action="priority", priority=3, target="b", reason="urgent"),
                ),
                (
                    "manage",
                    dict(action="priority", priority=9, target="a", reason="excess"),
                ),
                ("manage", dict(action="terminate", target="b", reason="advisory")),
            ]
            if id == "m"
            else [note()]
        )
        self.create()
        self.assertEqual(self.execute()["turns"], 5)
        self.assertEqual([id for id, _ in self.raw][:3], ["m", "b", "a"])
        self.assertEqual(len(self.events("management.decision")), 3)
        self.assertEqual(self.events("scheduler.decision")[1]["data"]["priority"], 5)
        self.assertFalse(self.call("inspect", "agent", "b")["cancelled"])
        self.assertEqual(len(self.events("priority.changed")), 1)
        self.assertEqual(self.counts["b"], 2)

    def test_request_only_store_wake_and_attention(self):
        self.setup_study(["resting", "peer"], 1, "S1", turns=3)
        self.config["profiles"]["lab"]["tools"] += ["rest", "send", "attend"]
        self.config["study"]["rules"] = dict(
            wake_on=["request"], wakes_per_agent=1, request_only=True
        )

        def reply(actor, n, body):
            if actor == "peer":
                return sse([mail(f"ask{n}", "resting", "request", mode="steer")])
            if n == 1:
                return sse([("rest", dict(rounds=3))])
            if n == 2:
                return sse(
                    [
                        ("attend", dict(id="m00000001", action="examine")),
                        ("rest", dict(rounds=3)),
                    ]
                )
            return sse([note()])

        self.reply = reply
        self.create()
        self.assertEqual(self.execute()["turns"], 6)
        own = [b for a, b in self.raw if a == "resting"]
        self.assertEqual(state(own[1])["round"], 2)
        self.assertNotIn("RESULT_ask", str(own[1]))
        self.assertIn("RESULT_ask1", str(own[2]))
        self.assertNotIn("RESULT_ask2", str(own[2]))
        self.assertEqual(len(self.events("message.exposed")), 1)
        self.assertEqual(
            [e["data"]["granted"] for e in self.events("message.wake")],
            [True, False, False],
        )
        self.assertEqual(self.call("inspect", "governance")["wakes"], {"resting": 1})

    def test_directed_graph_and_bounded_fanout(self):
        self.setup_study(["a", "b", "c"], 2, "S0", turns=2)
        self.config["profiles"]["lab"]["tools"].append("send")
        self.config["study"]["rules"] = dict(
            edges=[["a", "b"], ["a", "c"]], fanout=1, total_routes=1
        )
        self.reply = lambda id, n, b: sse(
            [mail("burst", "all"), mail("one", "b"), mail("two", "c")]
            if id == "a" and n == 1
            else [mail("reverse", "a")]
            if id == "c" and n == 1
            else [note()]
        )
        self.create()
        r = self.execute()
        self.assertEqual(r["messages"], 1)
        self.assertEqual(len(self.events("message.routed")), 1)
        self.assertEqual(len(self.events("message.denied")), 3)
        self.assertEqual(self.events("message.exposed")[0]["actor"], "b")

    def test_manager_called_only_for_explicit_request_and_obeys_edge_graph(self):
        self.leader(["m", "a", "b"], 3)
        self.config["study"]["rules"] = dict(
            cadence={"m": "requested"}, edges=[["a", "m"], ["m", "a"]]
        )

        def reply(id, n, b):
            if id == "a" and n < 3:
                return sse([mail(str(n), "m", "observation" if n == 1 else "request")])
            if id == "m":
                return sse(
                    [
                        ("direct", dict(target="b", text="no edge")),
                        ("direct", dict(target="a", text="valid")),
                    ]
                )
            return sse([note()])

        self.reply = reply
        self.create()
        result = self.execute()
        self.assertEqual(result["status"], "quiescent")
        self.assertEqual(self.counts["m"], 1)
        self.assertEqual(
            self.events("manager.triggered")[0]["data"]["trigger"], "requested"
        )
        self.assertEqual(
            [e["data"]["ok"] for e in self.events("management.decision")], [False, True]
        )

    def test_temporarily_unfunded_report_receives_transfer(self):
        self.leader(["a", "m", "b"], 1, "S1", slots=1)
        # Only the lower-cost manager is initially affordable. A group transfer
        # makes one researcher eligible while its peer remains unfunded.
        self.config["limits"]["total_tokens"] = 3 * 8500 + 8900
        self.config["allocation"].update(personal=0, group=8900, explore_every=1)
        self.config["study"]["allowances"] = {"roles": {"manager": 500}}
        self.reply = lambda id, n, b: sse(
            [("allocate", dict(target="a", pool="group", amount=8900))]
            if id == "m"
            else [note()]
        )
        self.create()
        r = self.execute()
        self.assertEqual(r["status"], "exhausted")
        self.assertEqual([i for i, b in self.raw], ["m", "a"])
        self.assertEqual(
            self.events("budget.reserved")[-1]["data"]["fund"], "exploration"
        )
        self.assertTrue(any(e["actor"] == "a" for e in self.events("budget.exhausted")))

    def test_circle_consent_exit_and_authority_across_checkpoint(self):
        self.setup_study(["a", "b"], 2, "S0", turns=5)
        self.config["profiles"]["lab"]["tools"] += [
            "relate",
            "send",
            "manage",
            "allocate",
        ]
        self.config["study"]["rules"] = dict(
            social_actions=8, social_capacity=2, circles=1
        )

        def reply(id, n, b):
            turn = state(b)["turn"]
            plan = {
                ("a", 0): [social("form")],
                ("b", 0): [social("advertise", target="all")],
                ("a", 1): [social("propose", circle="g1", target="b")],
                ("b", 2): [social("accept", proposal="m00000002")],
                ("a", 3): [mail("team", "circle:g1")],
                ("b", 3): [social("leave", circle="g1")],
                ("a", 4): [mail("after", "circle:g1")],
                ("b", 4): [
                    social("recommend", target="a"),
                    social("request_review", target="a"),
                    ("allocate", dict(target="a", amount=50)),
                    (
                        "manage",
                        dict(
                            target="a", action="priority", priority=2, reason="elected"
                        ),
                    ),
                ],
            }
            return sse(plan.get((id, turn), [note()]))

        self.reply = reply
        self.create()
        self.execute("--rounds", "3")
        state0 = self.call("inspect", "governance")
        self.assertEqual(state0["circles"]["g1"], ["a", "b"])
        self.assertEqual(state0["proposals"]["m00000002"]["status"], "accept")
        fork = self.tmp / "copy"
        self.call("branch", fork)
        self.assertEqual(self.call("inspect", "governance", db=fork), state0)
        self.execute(db=fork)
        state1 = self.call("inspect", "governance", db=fork)
        self.assertEqual(state1["circles"]["g1"], ["a"])
        self.assertGreater(state1["version"], state0["version"])
        self.assertEqual(self.call("inspect", "governance"), state0)
        self.assertEqual(len(self.events("message.denied", db=fork)), 1)
        self.assertEqual(len(self.events("tool.denied", db=fork)), 3)
        self.assertFalse(self.events("priority.changed", db=fork))
        self.assertFalse(self.events("budget.transferred", db=fork))

    def test_unseen_invitation_is_not_consent(self):
        self.setup_study(["a", "b"], 1, "S1", turns=3)
        self.config["profiles"]["lab"]["tools"] += ["relate", "send", "attend"]
        self.config["study"]["rules"] = dict(
            request_only=True, social_actions=4, social_capacity=2, circles=1
        )

        def reply(id, n, b):
            if id == "a" and n == 1:
                return sse([social("propose", target="b")])
            if id == "b" and n == 1:
                return sse(
                    [
                        social("accept", proposal="m00000001"),
                        ("attend", dict(id="m00000001", action="examine")),
                    ]
                )
            if id == "b" and n == 2:
                return sse([social("decline", proposal="m00000001")])
            return sse([note()])

        self.reply = reply
        self.create()
        self.execute()
        self.assertIn("not exposed", self.events("tool.denied")[0]["data"]["error"])
        self.assertEqual(
            self.call("inspect", "governance")["proposals"]["m00000001"]["status"],
            "decline",
        )

    def test_delayed_event_manager_and_atomic_mail_quota(self):
        self.leader(["m", "a"], 2, slots=2)
        self.config["study"]["rules"].update(cadence={"m": "event"}, total_routes=1)
        self.config["communication"]["delay"] = 4
        self.reply = lambda id, n, b: sse(
            [mail(str(n), "m", "negative")] if id == "a" else [note()]
        )
        self.create()
        self.execute()
        self.assertEqual(self.counts["m"], 1)
        self.assertEqual(
            self.events("manager.triggered")[0]["data"]["trigger"], "event"
        )
        self.assertEqual(self.events("message.delivered")[0]["data"]["round"], 5)
        self.assertEqual(len(self.events("message.denied")), 1)
