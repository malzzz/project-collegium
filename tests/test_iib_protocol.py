"""Rehearse the entire cap intervention with an isolated synthetic provider."""

from unittest.mock import patch
import sys
import json
from test_cli import ROOT, BIN
from iib_fixture import Study, sse, state, note

sys.path.insert(0, str(ROOT / "experiments/iib"))
sys.path.insert(0, str(ROOT / "scripts/otel"))
import q6
import q6_report
import projection
import sidecar


class CapProtocol(Study):
    @patch.dict("os.environ", COLLEGIUM_BIN=str(BIN))
    def test_matched_roles_institution_and_telemetry(self):
        self.setup_study(["a"])
        mock = self.config["models"]["fixture"]
        db = self.tmp / "q6"
        self.ledger.rename(self.tmp / "phase.sqlite")
        self.ledger = self.tmp / "phase.sqlite"
        self.run_args[2] = self.ledger
        test = self

        class Rehearsal:
            def create(self, name, cfg):
                db.mkdir()
                cfg["models"]["base"] = {**mock, "output": 1536}
                test.db = db / "prefix.sqlite"
                test.config = cfg
                test.create()
                return test.db

            def run(self, path, *args):
                return test.execute(*map(str, args), db=path)

        evidence = []

        def reply(actor, n, body):
            prompt = state(body)
            if actor == "author":
                if n == 1:
                    return sse(
                        [("probe", dict(x=x, y=y)) for x, y in [(1, 0), (0, 1), (1, 1)]]
                    )
                if n == 2:
                    evidence.extend(r["result"]["artifact"] for r in prompt["receipts"])
                    return sse(
                        [
                            (
                                "claim",
                                dict(
                                    text="candidate",
                                    coeff=[55, 47, 61],
                                    evidence=evidence,
                                ),
                            )
                        ]
                    )
                return sse(
                    [
                        (
                            "send",
                            dict(
                                key="case",
                                kind="observation",
                                to="all",
                                text="PRIVATE_MARKER",
                                refs=[
                                    prompt["receipts"][0]["result"]["claim"],
                                    *evidence,
                                ],
                            ),
                        )
                    ]
                )
            if body["max_tokens"] == 1000:
                return sse(
                    [note("discard"), ("send", '{"unfinished":')], "length", (73, 1000)
                )
            if actor == "judge":
                return sse(
                    [
                        (
                            "review",
                            dict(
                                text="assessment", claim="c00000001", coeff=[55, 47, 61]
                            ),
                        )
                    ]
                )
            return sse([note("PRIVATE_MARKER")])

        self.reply = reply
        q6.prepare(Rehearsal())
        spans = []
        for name in q6.CASES:
            path = db / (name + ".sqlite")
            self.execute(db=path)
            path.with_suffix(".timing").write_text(json.dumps({"elapsed": 0}))
            spans.extend(projection.project(self.events(db=path)))
        self.assertNotIn("PRIVATE_MARKER", json.dumps(spans))
        selected = {
            sidecar.key(s): sidecar.values(s) for s in spans if s["name"] == "pi.chat"
        }
        self.assertEqual(len(selected), 24)
        self.assertEqual(
            {v["langfuse.environment"] for v in selected.values()}, {"collegium-ii-b"}
        )
        self.assertEqual(
            {v["langfuse.observation.metadata.scheduler"] for v in selected.values()},
            {"S0/1"},
        )
        result = q6_report.compare(self.tmp)
        self.assertEqual([r["verified"] for r in result["conditions"]], [0, 1, 1, 0, 1])
        self.assertEqual(result["conditions"][-1]["successful_retries"], 3)
        self.assertEqual(result["conditions"][0]["discarded"], 6)
