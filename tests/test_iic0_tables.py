"""The numeric evidence checker is independent of the Rust and SDK runtimes."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/iic0"))
from verify_tables import origin, unique


class Consistency(unittest.TestCase):
    def test_prefix_does_not_create_a_grant(self):
        parent = dict(run="p", entry="1", segment="1", logical="78", output="30")
        copy = dict(parent, run="child", segment="0")
        continuation = dict(copy, entry="2", segment="1", logical="158", output="66")
        rows, ignored = origin([copy, continuation, parent])
        self.assertEqual((len(rows), ignored), (2, 1))
        with self.assertRaises(ValueError):
            origin([parent, dict(copy, logical="79"), continuation])
        with self.assertRaises(ValueError):
            origin([parent, dict(copy, segment="1")])
        with self.assertRaises(ValueError):
            origin([parent, dict(copy, run="p")])
        with self.assertRaises(ValueError):
            unique([continuation, continuation])
