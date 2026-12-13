"""Detached history probes are projections with no institutional authority."""

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/iic0"))
import recall
from continuity import literal_vectors, locations
from controls import compact, digest
from meter import controlled


class Readout(unittest.TestCase):
    def test_id_location_is_separate_from_a_raw_receipt(self):
        msgs = [
            dict(
                role="user",
                content=compact(
                    dict(
                        agent="r0", turn=15, workspace=[dict(id="art-aa")], receipts=[]
                    )
                ),
            ),
            dict(role="user", content=compact(dict(memory="m1", text="art-bb"))),
            dict(
                role="assistant",
                content="",
                reasoning_content="art-bb",
                tool_calls=[dict(function=dict(arguments='{"id":"art-bb"}'))],
            ),
        ]
        self.assertEqual(locations(msgs, "art-aa"), ["workspace"])
        self.assertEqual(
            locations(msgs, "art-bb"), ["injection", "prior_reasoning", "prior_tool"]
        )
        self.assertEqual(locations(msgs, "art-cc"), [])

    def test_whole_vector_literal_uses_explicit_boundaries(self):
        w = {"A": list(range(8)), "B": list(reversed(range(8)))}
        t = "0,1,2,3,4,5,6,70 and [7, 6, 5, 4, 3, 2, 1, 0] and 10,1,2,3,4,5,6,7"
        self.assertEqual(literal_vectors(t, w), {"A": 0, "B": 1})

    def setUp(self):
        world = recall.truth(177)
        self.data = [
            dict(
                kind="experiment.trajectory",
                data=dict(
                    artifact=f"art-{i}",
                    trajectory=dict(word=word, bits=recall.trace(world, word)),
                ),
            )
            for i, word in enumerate(("TTTTTTT", "ATT", "ATT", "TATT", "BTT"))
        ]
        self.data.extend(
            [
                dict(
                    kind="question.opened", data=dict(entry=dict(text="held question"))
                ),
                dict(
                    kind="experiment.computed",
                    data=dict(
                        exit_code=1,
                        stderr=dict(
                            text="Traceback (most recent call last):\nValueError: test"
                        ),
                    ),
                ),
                dict(
                    kind="question.opened", data=dict(entry=dict(text="later question"))
                ),
            ]
        )
        self.key = recall.targets(self.data, 177)
        b = dict(
            seed=1719,
            messages=[dict(role="assistant", content="", reasoning_content="a\u0394")],
            tools=[dict(type="function")],
            cache_prompt=False,
            max_tokens=4096,
            reasoning_budget_tokens=1536,
            chat_template_kwargs=dict(
                enable_thinking=True, reasoning_effort="high", preserve_thinking=True
            ),
        )
        raw = json.dumps(b, separators=(",", ":"))
        self.row = dict(
            worker=0, source="history", backend="mac", body=raw, digest=digest(raw)
        )

    def test_selector_and_blind_question(self):
        self.assertEqual(list(self.key["traces"]), ["TTTTTTT", "ATT", "BTT"])
        self.assertEqual(self.key["traces"]["ATT"]["ids"], ["art-1", "art-2"])
        self.assertEqual(self.key["question"], "held question")
        self.assertEqual(self.key["exception"], "ValueError")
        q = recall.query(self.key)
        self.assertFalse(any(x in q for x in ["ValueError", "held question", "art-1"]))
        self.data[0]["data"]["trajectory"]["bits"] = "0000"
        with self.assertRaises(ValueError):
            recall.targets(self.data, 177)

    def test_one_extra_user_message_only(self):
        text = recall.query(self.key)
        raw = self.row["body"]
        before = json.loads(raw)
        altered = recall.append_question(self.row, text)
        self.assertIn(r"a\u0394", altered)
        before["messages"].append(dict(role="user", content=text))
        self.assertEqual(json.loads(altered), before)
        for item in [
            dict(worker=1),
            dict(digest="bad"),
            dict(backend="rtx"),
            dict(source="direct"),
        ]:
            with self.assertRaises(ValueError):
                recall.append_question(self.row | item, text)
        cue = "<|im_start|>assistant\n<think>"
        ext = "<|im_start|>user\n" + text + "<|im_end|>\n"
        recall.match_prompt("old" + cue, "old" + ext + cue, self.key)
        with self.assertRaises(ValueError):
            recall.match_prompt("old" + cue, "drifted" + ext + cue, self.key)

    def test_correct_pair_for_another_word_is_still_wrong(self):
        other = self.key["traces"]["TTTTTTT"]
        res = recall.score(
            self.key,
            compact(dict(traces={"ATT": dict(id="art-0", bits=other["bits"])})),
            "",
        )
        row = res["traces"][1]
        self.assertFalse(row["bits_correct"] or row["id_correct"])
        self.assertEqual(row["corresponding_other_word_length"], 7)

    def test_grades_are_separate_and_duplicate_keys_fail(self):
        answer = dict(
            self.key["vectors"],
            question="held question",
            exception=None,
            traces={"ATT": dict(id="art-2", bits=self.key["traces"]["ATT"]["bits"])},
        )
        answer["B"] = [-1] * 7 + [True]
        p = recall.score(
            self.key, "```json\n" + compact(answer) + "\n```", "TATT art-2"
        )
        self.assertEqual(
            (p["format"], p["correct"], p["unknown"], p["invalid"]), ("fenced", 8, 7, 1)
        )
        self.assertTrue(p["question"])
        self.assertFalse(p["exception"])
        t = p["traces"][1]
        self.assertTrue(t["bits_correct"] and t["id_correct"] and t["id_literal"])
        self.assertFalse(t["word_literal"])
        for raw in ('{"A":[],"A":[]}', "prefix " + compact(answer)):
            self.assertEqual(recall.score(self.key, raw, "")["format"], "malformed")
        self.assertNotIn(
            "contains_solution",
            controlled(dict(ticket="recall-m1", reply="", prompt=230), ""),
        )

    @patch("recall.submit")
    @patch("recall.openings")
    @patch("recall.read_provider")
    def test_refuse_repetition_and_unplanned_order(self, read, openings, submit):
        read.return_value = {}
        openings.return_value = ({}, self.key, {}, {"recall-m2": {"body": "x"}}, 30)
        with self.assertRaises(ValueError):
            recall.run(None, "probe", "m0")
        read.return_value = {
            31: dict(
                source="direct",
                ticket="recall-m2",
                id=31,
                body="x",
                worker=0,
                backend="mac",
                ended=11,
            )
        }
        with self.assertRaises(ValueError):
            recall.run(None, "probe", "m2")
        submit.assert_not_called()
