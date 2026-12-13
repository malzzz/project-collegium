"""A quiescent fork must not alter accounts, private evidence or tool authority."""

import sys
from unittest.mock import patch

from iib_fixture import sse
from test_cli import BIN, ROOT
from test_iic0_provider import C0

sys.path.insert(0, str(ROOT / "experiments/iic0"))
from fork_history import ORDER, prepare, snapshot


class Interventions(C0):
    @patch.dict("os.environ", COLLEGIUM_BIN=str(BIN))
    def test_no_inference_to_prepare_all_projections(self):
        self.setup_c0(turns=15)
        self.config["study"].update(
            stage="sustained",
            organization="O0",
            blind_balances=True,
            calibration=dict(
                backend="mac", workers={"x": 0}, social="C0", scaffold="method"
            ),
        )
        self.config["communication"]["channel"] = "isolated"
        self.config["profiles"]["lab"]["tools"] = ["remember", "journal"]
        self.config["memory"].update(scopes=["personal"], context=2)
        self.db = self.tmp / "research" / "parent.sqlite"
        self.db.parent.mkdir()
        self.create()
        self.reply = lambda *_: sse(
            [("remember", dict(scope="personal", text="local"))]
        )
        self.execute("--rounds", "12")
        a = self.status()
        trial = prepare(self.tmp, "parent", "memo")
        self.assertEqual(trial["order"], ["memo-" + k.lower() for k in ORDER])
        self.assertEqual(self.status(), a)
        for child in trial["order"]:
            before = self.call(
                "inspect", "state", db=self.db.parent / (child + ".sqlite")
            )
            self.assertEqual(snapshot(before), trial["scientific_state"])
        with self.assertRaises(ValueError):
            prepare(self.tmp, "parent", "memo")

    def test_original_and_typed_schema_on_same_historical_cut(self):
        self.setup_c0(turns=3)
        self.config.update(evaluation="wheel-8-v1", seed=811)
        self.config["study"].update(
            stage="calibration",
            organization="O0",
            blind_balances=True,
            calibration=dict(
                backend="mac",
                workers={"x": 0},
                social="C0",
                scaffold="none",
                stable_system=True,
            ),
        )
        self.config["communication"]["channel"] = "isolated"
        self.config["profiles"]["lab"]["tools"] = ["trajectory", "discover"]
        self.reply = lambda *_: sse([("trajectory", {"word": "ATT"})])
        self.create()
        self.execute()
        stop = next(
            e["seq"]
            for e in self.events("state.commit")
            if e["data"]["quiescent"] and e["data"]["round"] == 1
        )
        requests = []
        import execute

        for n, options in enumerate(([], ["--clarified"], ["--typed-evidence"])):
            branch = self.tmp / f"schema{n}.sqlite"
            self.call(
                "branch", branch, "--at", str(stop), "--stage", "apparatus", *options
            )
            with patch.dict("os.environ", COLLEGIUM_BIN=str(BIN)):
                self.assertEqual(
                    execute.recovered_prefix(branch, self.ledger),
                    self.call("verify", db=branch)["hash"],
                )
            self.execute("--rounds", "1", db=branch)
            requests.append(self.raw[-1][1])
        self.assertEqual(requests[0], requests[2])
        tools = [x.pop("tools") for x in requests]
        self.assertEqual(requests[0], requests[1])
        for i, item in enumerate(tools[1]):
            f = item["function"]
            if f["name"] == "discover":
                self.assertIn("methods", f["parameters"]["properties"])
                self.assertNotIn(
                    "methods", tools[0][i]["function"]["parameters"]["properties"]
                )
            else:
                self.assertEqual(item, tools[0][i])

    def test_operation_enum_isolated_and_bad_batch_still_atomic(self):
        self.setup_c0(turns=1)
        self.config.update(evaluation="wheel-8-v1", seed=811)
        self.config["study"].update(
            stage="apparatus",
            organization="O0",
            blind_balances=True,
            calibration=dict(
                backend="mac",
                workers={"x": 0},
                social="C0",
                scaffold="none",
                stable_system=True,
            ),
        )
        self.config["communication"]["channel"] = "isolated"
        self.config["profiles"]["lab"]["tools"] = ["trajectory", "discover"]
        self.create()
        self.call("branch", self.tmp / "bad.sqlite", "--operation-enum", fails=True)

        def answer(*_):
            return sse(
                [
                    ("trajectory", dict(word="TTTTTTT")),
                    (
                        "discover",
                        dict(
                            operation="A sources 0 through 2",
                            kind="map",
                            targets=[-1] * 7 + [0],
                            evidence=["unknown"],
                        ),
                    ),
                ]
            )

        self.reply = answer
        for n, extra in enumerate([[], ["--operation-enum"]]):
            db = self.tmp / f"arm-{n}.sqlite"
            self.call("branch", db, "--clarified", *extra)
            self.execute(db=db)
            self.assertEqual(len(self.events("experiment.trajectory", db=db)), 1 - n)
            self.assertEqual(len(self.events("attempt.failed", db=db)), n)
            self.assertEqual(len(self.events("discovery.proposed", db=db)), 0)
        self.assertEqual(len(self.raw), 2)
        control, typed = [b for _, b in self.raw]
        fn = next(
            t["function"] for t in typed["tools"] if t["function"]["name"] == "discover"
        )
        self.assertEqual(
            fn["parameters"]["properties"]["operation"].pop("enum"), ["A", "B"]
        )
        self.assertEqual(control, typed)
        self.assertEqual(self.status()["observed"], [2, 146, 42])
