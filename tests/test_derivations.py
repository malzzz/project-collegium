import json
from iib_fixture import Study, sse, state


class Derivations(Study):
    def test_typed_requires_raw_inputs_and_success_without_rewriting_baseline(self):
        self.setup_study(["a"], slots=1, schedule="S1", turns=3)
        self.config.update(evaluation="wheel-8-v1", seed=811)
        self.config["profiles"]["lab"]["tools"] = ["trajectory", "compute", "discover"]
        self.create()
        observations = []

        def respond(id, n, body):
            x = state(body)
            if x["turn"] == 0:
                return sse(
                    [
                        ("trajectory", {"word": word})
                        for word in ("TTTTTTT", "ATT", "TATT")
                    ]
                )
            if x["turn"] == 1:
                observations.extend(r["result"]["artifact"] for r in x["receipts"])
                return sse(
                    [
                        ("compute", dict(script=script, artifacts=refs))
                        for script, refs in [
                            ("print(inputs)", observations[:2]),
                            ("raise ValueError()", observations[:2]),
                            ("print(1)", []),
                        ]
                    ]
                )
            ok, failed, empty = [r["result"]["artifact"] for r in x["receipts"]]
            a, b, c = observations
            return sse(
                [
                    (
                        "discover",
                        dict(
                            operation="A",
                            kind="map",
                            targets=[1] + [-1] * 7,
                            evidence=refs,
                        ),
                    )
                    for refs in (
                        [a, b, ok],
                        [a, c, ok],
                        [a, b, failed],
                        [a, b, empty],
                        [ok],
                    )
                ]
            )

        self.reply = respond
        self.execute("--rounds", "2")
        initial = self.call("verify")
        typed = self.tmp / "typed.sqlite"
        self.call("branch", typed, "--typed-evidence")
        self.execute()
        self.assertEqual(self.call("inspect")["claims"], 0)
        self.assertEqual(len(self.events("tool.denied")), 5)
        self.execute(db=typed)
        self.assertEqual(len(self.events("tool.denied", db=typed)), 4)
        self.assertEqual(len(self.events("derivation.cited", db=typed)), 1)
        claims = self.call("inspect", "claims", db=typed)
        self.assertEqual(claims["d00000001"]["content"]["evidence"], observations[:2])
        self.assertEqual(len(claims["d00000001"]["content"]["derivations"]), 1)
        self.assertEqual(self.call("evaluate", db=typed)["assessment"]["supported"], 1)
        self.assertEqual(
            [x["hash"] for x in self.events()[: initial["verified"]]],
            [x["hash"] for x in self.events(db=typed)[: initial["verified"]]],
        )
        self.assertEqual(self.raw[-1][1], self.raw[-2][1])
