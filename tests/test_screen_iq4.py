"""Local checks of the separate, blinded Inkling precision follow-up."""

import json
import sys
import unittest
from test_cli import ROOT
from test_telemetry import projection, sidecar

sys.path.insert(0, str(ROOT / "experiments/screen"))
from panel import PROFILES, DEPLOY
from verify import verify

IQ = json.loads((DEPLOY / "inkling-iq4.json").read_text())


class InklingIQ4(unittest.TestCase):
    def test_followup_keeps_the_comparison_controls(self):
        self.assertEqual(list(IQ["profiles"]), ["inkling"])
        new = IQ["profiles"]["inkling"]
        old = PROFILES["inkling"]
        self.assertEqual(new["tensor_types"].get("20"), 40)
        self.assertNotIn("40", new["tensor_types"])
        self.assertEqual(old["tensor_types"].get("40"), 40)
        self.assertNotEqual(new["weights_revision"], old["weights_revision"])
        self.assertNotEqual(new["alias"], old["alias"])
        for k in (
            "engine_revision",
            "server_sha256",
            "template_sha256",
            "tokenizer_revision",
            "gpu_index",
            "deadline_ms",
            "server_defaults",
            "slot_tokens",
            "first_world",
            "kv",
            "loop",
            "reasoning",
            "parser",
        ):
            self.assertEqual(new[k], old[k], k)
        with self.assertRaisesRegex(ValueError, "campaign status"):
            verify(ROOT / "docs/qualification/data/model-screening", manifest=IQ)

    def test_iq4_projection_only_permits_exact_quantization(self):
        m = IQ["profiles"]["inkling"]

        def fields(quant):
            span = projection.generation(
                "a" * 32,
                None,
                "sample",
                1,
                2,
                dict(institution="b" * 32, phase=projection.SCREEN),
                {"model": m["alias"]},
                {},
                (12, 6),
                False,
                dict(m, quant=quant),
            )
            return sidecar.values(span)

        key = "langfuse.observation.metadata.quant"
        self.assertEqual(fields("IQ4_NL")[key], "IQ4_NL")
        self.assertNotIn(key, fields("IQ4_NL-private"))
        self.assertNotIn(key, fields("IQ4_NL\nsecret"))

    def test_gguf_layout_counts_expert_spans_without_reading_payloads(self):
        from deploy.mac.screen.headers import layout

        rows = [
            (256, "blk.1.ffn_down_exps.weight", (64, 8), 40),
            (0, "blk.0.ffn_down_exps.weight", (64, 8), 40),
            (512, "token_embd.weight", (16, 16), 8),
        ]
        spans = layout(rows, 768)
        self.assertEqual(len(spans), 2)
        self.assertEqual(spans[0]["count"], 2)
        self.assertEqual(spans[0]["bytes_per_tensor"], 256)
        self.assertEqual(spans[0]["kind"], 40)
        with self.assertRaises(ValueError):
            layout(rows, 511)
