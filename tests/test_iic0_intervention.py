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
