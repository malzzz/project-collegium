"""The terminal reason classification is an event, never a token estimate."""

import importlib.util
import json
import sys
import unittest

from test_cli import ROOT

sys.path.insert(0, str(ROOT / "experiments/iic0"))
from closures import align
from precision import FIELDS, display, residual

module = importlib.util.spec_from_file_location(
    "mac_log", ROOT / "deploy/mac/reasoning.py"
)
mac_log = importlib.util.module_from_spec(module)
module.loader.exec_module(mac_log)

slot_spec = importlib.util.spec_from_file_location(
    "slots", ROOT / "deploy/mac/slot_counts.py"
)
slots = importlib.util.module_from_spec(slot_spec)
slot_spec.loader.exec_module(slots)


class Markers(unittest.TestCase):
    def test_integer_slot_reports_are_isolated(self):
        head = "123.14.22.456 I slot print_timing: id  0 | task 1234 | "
        log = [
            head + "prompt eval time =  4.25 ms / 125 tokens (more)",
            "unrelated private contents",
            head + "  eval time = 6.26 ms / 4 tokens",
            head + "  total time = 10.51 ms / 129 tokens",
        ]
        self.assertEqual(
            slots.extract(log), {"1234": dict(fresh=125, output=4, sum=129)}
        )
        with self.assertRaises(ValueError):
            slots.extract(log + log)

    def test_display_rounding_not_used_to_invent_usage(self):
        self.assertEqual(display(859432), 859432)
        self.assertEqual(display(1234567), 1234570)
        self.assertEqual(display(11284581), 11284600)
        start = dict.fromkeys(FIELDS.values(), 400)
        end = dict.fromkeys(FIELDS.values(), 410)
        self.assertEqual(residual(start, end, dict(fresh=9))["fresh"], 1)
        for val in (11284600, 410.1, 399):
            with self.assertRaises(ValueError):
                residual(start, dict(end, prompt_tokens_total=val), {})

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
