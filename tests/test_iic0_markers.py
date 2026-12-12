"""The terminal reason classification is an event, never a token estimate."""

import importlib.util
import json
import sys
import unittest

from test_cli import ROOT

sys.path.insert(0, str(ROOT / "experiments/iic0"))
from closures import align

module = importlib.util.spec_from_file_location(
    "mac_log", ROOT / "deploy/mac/reasoning.py"
)
mac_log = importlib.util.module_from_spec(module)
module.loader.exec_module(mac_log)


class Markers(unittest.TestCase):
    def test_qualified_single_slot_and_unknowns(self):
        prefix = "14.02.030.000 I "
        log = [
            prefix + v
            for v in [
                "cmn  common_reaso: activated, budget=316 tokens",
                "slot   operator(): id  0 | task 122 | new prompt, n_ctx_slot = 262144, n_keep = 0, task.n_tokens = 7500",
                "model: private text",
                "cmn  common_reaso: budget exhausted, waiting for UTF-8 completion",
                "cmn  common_reaso: UTF-8 complete, now forcing end sequence",
                "cmn  common_reaso: forced sequence complete, done",
                "slot      release: id  0 | task 122 | stop processing: n_tokens = 8110, truncated = 0",
            ]
        ]
        stamps = mac_log.extract(log)
        self.assertNotIn("private", str(stamps))
        body = {
            "chat_template_kwargs": {"reasoning_effort": "low"},
            "reasoning_budget_tokens": 316,
        }
        row = dict(
            worker=0,
            backend="mac",
            source="calibration",
            measured=7500,
            prompt=7500,
            completion=611,
            body=json.dumps(body),
            metrics="{}",
            status="ok",
        )
        item = align({5: row}, {"mac0": stamps})[0]
        self.assertEqual(item["closure"], "forced")
        self.assertTrue(item["utf8_wait"])
        self.assertNotIn("reasoning_tokens", item)
        for wrong in [dict(measured=7499), dict(completion=612), dict(worker=1)]:
            with self.assertRaises(ValueError):
                align({5: {**row, **wrong}}, {"mac0": stamps})
        with self.assertRaises(ValueError):
            align({5: row}, {"mac0": mac_log.extract(log[:-1])})
        row.update(completion=None, prompt=None, status="lost")
        marker = align({5: row}, {"mac0": mac_log.extract(log[:2] + log[-1:])})[0]
        self.assertEqual(marker["closure"], "unobserved")
        self.assertIsNone(marker["reported_completion"])
