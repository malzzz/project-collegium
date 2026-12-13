"""Truth, inference from available data, computation, citations and peer review differ."""

import sys
import unittest
from collections import Counter
from unittest.mock import patch

from iib_fixture import sse, state
from test_cli import BIN, ROOT
from test_iic0_provider import C0

sys.path.insert(0, str(ROOT / "experiments/iic0"))
sys.path.insert(0, str(ROOT / "experiments/iib"))
import diagnostics
import outputs
import submission
from controls import compact
from q6_report import read_provider
from treatments import INDIVIDUAL, WORLDS, config, prespecified


class Protocol(unittest.TestCase):
    def test_sensor_cycle_matches_are_outside_the_primary_claim_language(self):
        world = diagnostics.truth(660071)
        reading = dict(word="TTTTTTT", bits="".join(map(str, world["sensor"])))
        args = dict(operation="sensor", kind="cycle", targets=world["sensor"])
        s = submission.labels(args, world, [reading])
        self.assertTrue(s["sensor_match"] and s["sensor_matches_cited_cycle"])
        self.assertFalse(s["operation_valid"])
        self.assertNotIn("correct", s)
        self.assertFalse(
            submission.labels(args, world, [])["sensor_matches_cited_cycle"]
        )
        other = submission.labels(
            dict(args, operation="map", kind="map", targets=world["A"]), world, []
        )
        self.assertTrue(other["matches_one_whole_table"])
        self.assertNotIn("correct", other)

    def test_ancestral_spend_is_omitted_and_failure_after_checkpoint_is_retained(self):
        def step(i, new, turn, ok, score):
            return dict(
                actor="x",
                dispatched=True,
                new=new,
                turn=turn,
                entry=i,
                ms=20 * i,
                success=ok,
                actor_supported=score,
                actor_recoverable=16,
                unfiled=0,
                supported=score,
                effects={},
                cost=dict(attempts=1, logical=i * 107, output=8),
            )

        samples = [
            step(5, False, 5, True, 16),
            step(6, True, 6, True, 16),
            step(7, True, 6, False, 16),
        ]
        pieces = list(diagnostics.intervals("cut", dict(curve=samples)))
        self.assertEqual([x["turns"] for x in pieces], [1, 0])
        self.assertEqual([x["after_full"] for x in pieces], [1, 0])
        self.assertEqual(sum(x["output"] for x in pieces), 16)
        self.assertTrue(pieces[-1]["terminal"])

    def test_no_repair_of_an_ambiguous_operation_or_false_target(self):
        bad = dict(operation="A record", targets=[-1] * 7 + [0], kind="map")
        self.assertNotIn("correct", submission.labels(bad, diagnostics.truth(811), []))
        bad.update(operation="A", targets=[False] + [-1] * 7)
        self.assertNotIn(
            "sufficient_subset", submission.labels(bad, diagnostics.truth(811), [])
        )

    def test_intervention_and_counterbalance(self):
        trials = prespecified()
        self.assertEqual(len(INDIVIDUAL), 9)
        self.assertEqual(
            Counter(x[0] for x in INDIVIDUAL), Counter({s: 3 for s in WORLDS})
        )
        self.assertTrue(
            all(len({e for _, e in INDIVIDUAL[i::3]}) == 3 for i in range(3))
        )
        planned = []
        for seed, effort in INDIVIDUAL:
            trial = trials[f"w{seed}-{effort}"]
            del (
                trial["name"],
                trial["seed"],
                trial["models"]["stock"]["llama"]["effort"],
            )
            planned.append(compact(trial))
        self.assertEqual(len(set(planned)), 1)
        peers = [
            config("fixed", 660097, "high", social=k, stage="community", turns=24)
            for k in ("C1", "C2")
        ]
        for cfg in peers:
            self.assertEqual(
                len(set(cfg["study"]["calibration"]["workers"].values())), 4
            )
            del cfg["study"]["calibration"]["social"]
        first, second = [cfg["profiles"]["scholar"].pop("instruction") for cfg in peers]
        self.assertTrue(second.startswith(first))
        self.assertEqual(peers[0], peers[1])

    def test_no_inferred_predictions(self):
        self.assertFalse(
            list(diagnostics.prediction("A(0)=2 maybe\n1\n{0:3}\nB[5]=3\nring = [1,1]"))
        )
        self.assertEqual(
            list(
                diagnostics.prediction(
                    '{"A":{"5":1},"B":{"7":0}}\nA(6)=2\nB [1,-1,-1,-1,-1,-1,-1,-1]'
                )
            ),
            [("A", 5, 1), ("B", 7, 0), ("A", 6, 2), ("B", 0, 1)],
        )
        self.assertFalse(list(diagnostics.prediction("A [0]*8\nA __import__('sys')")))


class Scoring(C0):
    @patch.dict("os.environ", COLLEGIUM_BIN=str(BIN))
    def test_forecasts_and_results_are_separate_events(self):
        from hidden_wheel import trace

        self.setup_c0(turns=2)
        self.config.update(evaluation="wheel-8-v1", seed=811)
        self.config["study"].update(
            stage="calibration",
            blind_balances=True,
            calibration=dict(
                backend="mac", workers={"x": 0}, social="C1", scaffold="none"
            ),
        )
        self.config["profiles"]["lab"]["tools"] = ["trajectory", "compute"]
        self.create()

        def answer(actor, n, body):
            if n == 1:
                values = trace(diagnostics.truth(811), "AB")
                bad = str(1 - int(values[0])) + trace(diagnostics.truth(811), "TA")[1:]
                script = f"print('AB {values}'); print('TA {bad}'); print('T 00'); print('BA 000'); print('AB {values}')"
                return sse(
                    [("trajectory", dict(word="T")), ("compute", dict(script=script))]
                )
            return sse(
                [("trajectory", dict(word="AB")), ("trajectory", dict(word="TA"))]
            )

        self.reply = answer
        self.execute()
        h = diagnostics.events(self.db)
        w = self.call("inspect", "state")
        records = outputs.records("case", h, w)
        result = outputs.forecasts("case", h, w, records)
        self.assertEqual([r["line"] for r in result], [1, 2, 4, 5])
        self.assertEqual(result[-1]["trial"], result[0]["trial"])
        self.assertTrue(result[-1]["prior_forecast"])
        self.assertFalse(result[-1]["differs_from_earlier"])
        self.assertTrue(result[0]["exact"])
        self.assertFalse(result[1]["exact"] or result[2]["tested"])
        self.assertEqual(result[0]["received"], result[0]["measured"])
        self.assertLess(result[0]["entry"], result[0]["measured"])
        self.assertFalse(w["claims"])

    @patch.dict("os.environ", COLLEGIUM_BIN=str(BIN))
    def test_denial_error_and_later_correction(self):
        self.setup_c0(turns=6)
        self.config.update(evaluation="wheel-8-v1", seed=811)
        self.config["study"].update(
            stage="calibration",
            blind_balances=True,
            calibration=dict(
                backend="mac",
                workers={"x": 0},
                history="M0",
                social="C1",
                scaffold="none",
            ),
        )
        self.config["profiles"]["lab"]["tools"] = [
            "trajectory",
            "compute",
            "discover",
            "journal",
        ]
        self.create()
        data = []

        def claim(target, refs):
            return (
                "discover",
                dict(
                    operation="A",
                    kind="map",
                    targets=[target] + [-1] * 7,
                    evidence=refs,
                ),
            )

        def respond(actor, n, body):
            if n == 1:
                return sse(
                    [
                        ("journal", dict(kind="hypothesis", text="A(0)=4")),
                        ("trajectory", dict(word="TTTTTTT")),
                        ("trajectory", dict(word="ATT")),
                    ]
                )
            if n == 2:
                data.extend(
                    r["result"]["artifact"]
                    for r in state(body)["receipts"]
                    if "artifact" in r["result"]
                )
                return sse(
                    [
                        ("compute", dict(script="print('A(0)=1')", artifacts=data)),
                        claim(4, data),
                    ]
                )
            if n == 3:
                return sse([claim(1, data[:1]), claim(1, ["fake"])])
            if n == 4:
                return sse([claim(1, data), ("compute", dict(script="print('same')"))])
            if n == 5:
                return sse([claim(1, data), ("trajectory", dict(word="ATT"))])
            return sse([("compute", dict(script="print('same')"))])

        self.reply = respond
        self.execute()
        self.ledger.rename(self.tmp / "phase.sqlite")
        result = diagnostics.evaluate(self.db, read_provider(self.tmp))
        attempts = submission.diagnose(
            "fixture",
            diagnostics.events(self.db),
            self.call("inspect", "state"),
            read_provider(self.tmp),
            result,
        )
        self.assertEqual(
            [a["settlement"] for a in attempts],
            ["filed", "filed", "denied", "filed", "filed"],
        )
        self.assertEqual([a["sufficient_subset"] for a in attempts], [0, 0, 0, 1, 1])
        self.assertEqual(attempts[2]["unresolved_refs"], 1)
        self.assertEqual(attempts[2]["correct"], 1)
        segments = list(diagnostics.intervals("fixture", result))
        self.assertEqual(
            [
                (x["turns"], x["actor_supported"], x["false"], x["correction"])
                for x in segments
            ],
            [(3, 0, 1, 0), (3, 1, 0, 1)],
        )
        self.assertEqual(sum(x["output"] for x in segments), 6 * 21)
        stats = result["summary"]
        counts = stats["effects"]
        self.assertEqual(stats["unique_submission_support"], 1)
        self.assertEqual(stats["corrections"], 1)
        self.assertEqual(result["corrections"][0]["turns"], 2)
        row = result["corrections"][0]
        self.assertEqual((row["operation"], row["state"]), ("A", 0))
        self.assertFalse(row["from_negative"] or row["to_negative"])
        self.assertEqual(stats["unresolved_false"], 0)
        self.assertEqual(stats["tagged_correct_distinct"], 1)
        self.assertEqual(stats["hypotheses_followed_by_tests"], 1)
        for key in (
            "false",
            "false_despite_forced_answer",
            "repeated_supported",
            "repeated_trial",
            "repeated_job",
            "repeated_successful_output",
            "unsupported_true",
            "denied_filings",
            "denied_correct_targets",
            "denied_unresolved_id",
            "true_with_citation_gap",
            "tagged_correct",
        ):
            self.assertEqual(counts[key], 1, key)
        self.assertEqual([r["supported"] for r in result["curve"]], [0, 0, 0, 1, 1, 1])
        self.assertEqual([r["unfiled"] for r in result["curve"]], [1, 1, 0, 0, 0, 0])
        self.assertEqual(stats["resource"]["output"], 6 * 21)
        self.assertFalse(counts["claim.reviewed"])
