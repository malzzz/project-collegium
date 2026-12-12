import json
from iib_fixture import Study, note, sse


class Allowance(Study):
    def test_cap_branches_preserve_bodies_and_never_salvage(self):
        self.setup_study(["a"], 1, turns=1)
        self.config["limits"]["retries"] = 1
        self.config["study"]["blind_balances"] = True
        self.create()
        controls = []
        for policy in ("fixed", "retry", "expand"):
            config = self.tmp / (policy + ".json")
            config.write_text(json.dumps(dict(recovery=policy, maximum=4096)))
            db = self.tmp / (policy + ".sqlite")
            self.call("branch", db, "--allowances", config)
            self.raw.clear()
            self.reply = lambda *args: (
                sse([note("bad"), ("journal", '{"text":')], "length", (73, 1000))
                if len(self.raw) == 1
                else sse([note("good")])
            )
            result = self.execute(db=db)
            controls.append(self.raw[0][1])
            self.assertEqual(
                [r[1]["max_tokens"] for r in self.raw],
                {"fixed": [1000], "retry": [1000, 1000], "expand": [1000, 4096]}[
                    policy
                ],
            )
            self.assertEqual(result["spent"], 1073 + 94 * (policy != "fixed"))
            self.assertEqual(
                len(self.events("tool.staged", db=db)), int(policy != "fixed")
            )
            self.assertEqual(len(self.events("allowance.limited", db=db)), 1)
            self.assertNotIn("bad", str(self.call("inspect", "agent", "a", db=db)))
        self.assertEqual(controls, [controls[0]] * 3)
        self.assertEqual(
            self.call("phase-status", db=self.ledger)["charged"][:3], [5, 365, 3042]
        )
        self.assertFalse(self.events("provider.dispatch"))

    def test_adaptive_and_individual(self):
        self.setup_study(["a", "b"])
        self.config["profiles"]["lab"]["tools"].append("allowance")
        self.config["study"]["allowances"] = dict(
            roles=dict(researcher=1512),
            agents=dict(a=2000),
            recommendations=True,
            maximum=4096,
        )
        self.reply = lambda actor, n, body: sse(
            [
                (
                    "allowance",
                    dict(tokens=3200 if actor == "a" else 4500, reason="long proof"),
                )
            ]
            if n == 1
            else [note()]
        )
        self.create()
        self.execute()
        self.assertEqual(len(self.events("allowance.recommended")), 1)
        self.assertEqual(len(self.events("tool.denied")), 1)
        self.assertEqual(
            [d["max_tokens"] for i, d in self.raw if i == "a"], [2000, 3200]
        )
        self.assertEqual(
            [d["max_tokens"] for i, d in self.raw if i == "b"], [1512, 1512]
        )

    def test_phase_and_context_separation(self):
        self.setup_study(["a"], 1)
        self.config["study"]["allowances"] = dict(roles=dict(researcher=4096))
        self.config["models"]["fixture"]["input"] = 9000
        p = self.tmp / "spec"
        p.write_text(json.dumps(self.config))
        self.assertIn("overflow", self.call("create", p, fails=True))
        self.config["models"]["fixture"]["input"] = 7900
        self.create()
        other = self.tmp / "other.sqlite"
        self.call("phase-init", self.manifest, db=other)
        self.assertIn(
            "series mismatch",
            self.call("run", "--phase", other, "--allow-loopback", fails=True),
        )
        self.assertFalse(self.raw)

    def test_no_increase_without_affordable_grant(self):
        self.setup_study(["a"], 1)
        self.config["limits"].update(total_tokens=10000, retries=1)
        self.config["study"]["allowances"] = dict(recovery="expand", maximum=4096)
        self.reply = lambda *x: sse([note()], "length", (73, 1000))
        self.create()
        self.assertEqual(self.execute()["status"], "exhausted")
        self.assertEqual(len(self.raw), 1)
        self.assertTrue(self.events("budget.exhausted"))
