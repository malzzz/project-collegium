"""Selective masking is a detached input intervention. No live providers."""

import ast
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/iic0"))
from recurrence import LINE, LOCATION, features
from source_probe import encode, render_copy


class ProgramView(unittest.TestCase):
    def test_only_one_line_changed_and_original_receipt_preserved(self):
        source = "".join(f"x{i} = {i}\n" for i in range(1, 32))
        data = dict(
            turn=26,
            receipts=[
                dict(
                    tool="retrieve",
                    ok=True,
                    result=dict(
                        id="a1",
                        hash="kept",
                        content=dict(stdout="visible", job=dict(script=source)),
                    ),
                )
            ],
        )
        history = [
            dict(role="system", content="test"),
            dict(role="user", content=[dict(text="Recent personal journal: example")]),
            dict(role="user", content=[dict(text=encode(data))]),
        ]
        b = dict(messages=history, cache_prompt=True)
        raw = encode(b)
        self.assertEqual(
            render_copy(raw, source, "a1", None, 0), encode(dict(b, cache_prompt=False))
        )
        for line in (LINE, LOCATION):
            actual = json.loads(render_copy(raw, source, "a1", line, 3))
            printed = json.loads(actual["messages"][2]["content"][0]["text"])
            job = printed["receipts"][0]["result"]["content"]["job"]
            edited = job["script"].splitlines()
            original = source.splitlines()
            self.assertEqual(
                [
                    j + 1
                    for j, (x, y) in enumerate(zip(edited, original, strict=True))
                    if x != y
                ],
                [line],
            )
            job["script"] = source
            self.assertEqual(printed, data)
        for key, line in (("a1", 1), ("other", LINE)):
            with self.assertRaises(ValueError):
                render_copy(raw, source, key, line, 0)
        self.assertEqual(
            data["receipts"][0]["result"]["content"]["job"]["script"], source
        )

    def test_syntax_has_no_effect_or_success_credit(self):
        example = "{t[x:]+t[(x+1)%n] for x in range(n)}"
        target = ast.parse(example, mode="eval").body
        wrong = features(example, target)
        changed = features(example.replace("x:", "x"), target)
        self.assertEqual((wrong["exact_expression"], wrong["full_slice"]), (1, 1))
        self.assertEqual((changed["exact_expression"], changed["single_index"]), (0, 1))
        self.assertFalse(features("for", target)["syntax"])
        self.assertEqual(
            features("raise AssertionError", target)["exact_expression"], 0
        )
