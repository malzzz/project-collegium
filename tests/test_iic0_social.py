"""A synthetic positive control for asymmetric disclosure and use under S1."""

import json
import os
import sys
from unittest.mock import patch

from iib_fixture import note, sse, state
from test_cli import BIN, ROOT
from test_iic0_provider import C0

sys.path.insert(0, str(ROOT / "experiments/iic0"))
import social
from diagnostics import evaluate, events
from provenance import linkage
from q6_report import read_provider


class Community(C0):
    @patch.dict(os.environ, COLLEGIUM_BIN=str(BIN))
    def test_four_cold_workers_exposure_and_critical_citation(self):
        actors = ("a", "b", "c", "d")
        self.setup_c0(actors, turns=4)
        self.config.update(evaluation="wheel-8-v1", seed=811)
        self.config["study"].update(
            stage="community",
            blind_balances=True,
            calibration=dict(
                backend="mac",
                workers={name: 0 for name in actors},
                history="M0",
                social="C1",
                scaffold="none",
                stable_system=True,
            ),
        )
        self.config["communication"].update(channel="open")
        self.config["profiles"]["lab"]["tools"] = [
            "trajectory",
            "discover",
            "send",
            "retrieve",
            "journal",
        ]
        self.create()
        cal = {}
        peer = {}

        def respond(actor, n, body):
            if n == 1:
                return sse(
                    [("trajectory", dict(word="ATT" if actor == "a" else "TTTTTTT"))]
                )
            if n == 2:
                k = state(body)["receipts"][0]["result"]["artifact"]
                if actor == "a":
                    return sse(
                        [
                            (
                                "send",
                                dict(
                                    to="all",
                                    kind="observation",
                                    key="p",
                                    text="See the reset trace",
                                    refs=[k],
                                ),
                            ),
                            (
                                "send",
                                dict(
                                    to="east",
                                    kind="observation",
                                    key="g",
                                    text="private label",
                                ),
                            ),
                            (
                                "send",
                                dict(
                                    to="all",
                                    kind="observation",
                                    key="q",
                                    text="private ref",
                                    refs=["c0"],
                                ),
                            ),
                        ]
                    )
                cal[actor] = k
                return sse([note()])
            if actor != "a":
                data = [
                    json.loads(m["content"])
                    for m in body["messages"]
                    if m["role"] == "user"
                    and isinstance(m["content"], str)
                    and '"mail"' in m["content"]
                ]
                if data:
                    peer[actor] = data[0]["refs"][0]
                if n == 3 and actor in peer:
                    return sse(
                        [
                            ("retrieve", dict(id=peer[actor])),
                            (
                                "discover",
                                dict(
                                    operation="A",
                                    kind="map",
                                    targets=[1] + [-1] * 7,
                                    evidence=[cal[actor], peer[actor]],
                                ),
                            ),
                        ]
                    )
            return sse([note()])

        self.reply = respond
        self.execute("--rounds", "2")
        self.execute()
        self.assertEqual(set(peer), set(actors[1:]))
        self.ledger.rename(self.tmp / "phase.sqlite")
        outcome = evaluate(self.db, read_provider(self.tmp))
        self.assertEqual(outcome["summary"]["unique_submission_support"], 1)
        hist = events(self.db)
        w = self.call("inspect", "state")
        graph = social.analyze("four", hist, w, outcome)
        detail = linkage("four", hist, w, outcome)
        self.assertEqual(len(detail["proofs"]), 3)
        self.assertTrue(
            all(
                x["peer_set_required"] and x["mixed_authorship"]
                for x in detail["proofs"]
            )
        )
        self.assertEqual(len(graph["members"]), 4)
        intents = social.intentions("four", hist, w, outcome, read_provider(self.tmp))
        self.assertEqual(
            [a["outcome"] for a in intents], ["accepted", "denied", "denied"]
        )
        self.assertEqual(intents[1]["route"], "named_group")
        self.assertEqual(intents[2]["reason"], "frozen_reference")
        self.assertEqual(intents[2]["refs_matching_prior_call"], 1)
        self.assertNotIn("private", str(intents))
        self.assertEqual(sum(x["send_attempts"] for x in graph["members"]), 3)
        self.assertEqual(
            sum(x["send_denied"] + x["send_discarded"] for x in graph["members"]), 2
        )
        self.assertEqual(sum(x.get("exposed", 0) for x in graph["pairs"]), 3)
        self.assertEqual(sum(x.get("peer_citation", 0) for x in graph["pairs"]), 3)
        self.assertEqual(len(graph["peer_use"]), 6)
        routes = social.visibility("four", hist, w, outcome)
        self.assertEqual(len(routes), 3)
        for r in routes:
            self.assertEqual(
                (r["first_turn"], r["exposures"], r["responses_after_selection"]),
                (3, 1, 1),
            )
            self.assertEqual((r["packets"], r["requests"]), (2, 2))
        self.assertNotIn("See the", str(routes))
        self.assertNotIn("See the", str(graph))
