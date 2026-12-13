"""Synthetic native token IDs. No model, protected records or network required."""

import sys
import unittest
from test_cli import ROOT

sys.path.insert(0, str(ROOT / "experiments/screen"))
from inkling_native import classify, tasks, agreement
from inkling_budget import same_sampler


class Native(unittest.TestCase):
    labels = dict(
        message_model=[1],
        content_thinking=[2],
        content_text=[3],
        content_invoke_tool_json=[4],
        end_message=[5],
    )

    def result(self, tokens, stop="limit", parsed=0, broken=0, visible=0):
        n = len(tokens)
        cap = n if stop == "limit" else n + 100
        start = b"0.01.006.369 D slot process_toke: id  0 | task 6 | "
        lines = [
            start
            + f"n_gen = {i}, n_remaining = {cap - i}, next token: {t:5} 'x'".encode()
            for i, t in enumerate(tokens, 1)
        ]
        lines.append(start + b"stopped by " + stop.encode())
        generated, reasons = tasks(lines)
        return classify(
            generated[6],
            reasons[6],
            self.labels,
            dict(maximum=cap, completion=n),
            "length" if stop == "limit" else "tool_calls",
            parsed,
            broken,
            visible,
        )

    def test_open_closed_ambiguous_and_unparsable(self):
        r = self.result([1, 2, 42, 46])
        self.assertEqual((r["status"], r["thinking_interior"]), ("open_reasoning", 2))
        head = [1, 2, 42, 5, 1]
        self.assertEqual(
            self.result(head + [3, 67], visible=6)["status"], "open_visible"
        )
        self.assertEqual(self.result(head + [97, 4, 27])["status"], "open_tool")
        self.assertEqual(
            self.result(head + [97, 4, 27, 5, 0], "EOS")["status"],
            "parser_or_format_disagreement",
        )
        r = self.result(head + [97, 4, 27, 5, 0], "EOS", 1)
        self.assertTrue(r["reasoning_closed"])
        self.assertEqual(
            (r["status"], r["last_reasoning_end"], r["closed_calls"]),
            ("closed_tool", 4, 1),
        )
        self.assertEqual(self.result(head + [1])["status"], "ambiguous_markers")
        self.assertEqual(agreement([(1, 10), (0, 20)], [(99, 10), (98, 21)]), 1)

    def test_unreconciled_token_counts_fail(self):
        with self.assertRaises(ValueError):
            tasks(
                [
                    b"0.01.006.369 D slot process_toke: id 0 | task 1 | n_gen = 2, n_remaining = 8, next token:  200010"
                ]
            )
        self.assertTrue(same_sampler(dict(top_p=0.949999988079071), dict(top_p=0.95)))
        self.assertFalse(same_sampler(dict(top_p=1.0), dict(top_p=0.95)))
