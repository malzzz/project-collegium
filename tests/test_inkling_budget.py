"""No private databases, credentials or inference. The live cut check runs separately."""

import json
import sys
from test_cli import ROOT, Harness
from test_telemetry import projection, sidecar

sys.path.insert(0, str(ROOT / "experiments/screen"))
from inkling_budget import OLD, PLAN, PLAN_PATH, PIN, affordable, PROFILE, PARENT


class Budget(Harness):
    def test_registered_manifest_and_denials(self):
        self.assertEqual(
            PROFILE,
            dict(OLD["profiles"]["inkling"], deadline_ms=610000, log_verbosity=5),
        )
        s = self.call("phase-init", "--screen", PLAN_PATH)
        self.assertEqual(s["manifest_sha256"], PIN)
        self.assertEqual(s["limits"], [14, 2000000, 80000, 4500000])
        self.assertEqual(s["wall_limit_ms"], 4500000)
        self.assertTrue(affordable(s))
        for k in ("pending", "unknown", "closed", "active", "overspent_attempts"):
            self.assertFalse(affordable(dict(s, **{k: 1})))
        for d, delta in enumerate((2, 21364, 12288, 1220000)):
            used = [0] * 4
            used[d] = s["limits"][d] - delta + 1
            self.assertFalse(affordable(dict(s, charged=used)))
        self.assertFalse(affordable(dict(s, wall_ms=3200000)))
        self.assertTrue(self.call("phase-seal")["closed"])
        self.call("phase-init", "--screen", PLAN_PATH, fails=True)

    def test_unrelated_cut_cannot_migrate(self):
        self.create()
        for arm in PLAN["openings"]:
            branch = self.tmp / (arm + ".sqlite")
            self.assertIn(
                "wrong historical cut",
                self.call("branch", branch, "--stage", arm, fails=True),
            )
            self.assertFalse(branch.exists())

    def test_projection_keeps_only_the_budget_suffix(self):
        def event(i, k, data):
            return dict(seq=i, hash=f"{i:064x}", at_ms=i, kind=k, data=data)

        hist = [event(i, "note.recorded", dict(text="PRIVATE")) for i in range(1, 142)]
        hist[0] = event(1, "experiment.created", dict(config_hash="c" * 64))
        hist[-1]["hash"] = PARENT["head"]
        study = dict(stage="w660047", calibration=dict(backend="inkling", history="M0"))
        cfg = dict(study=study, limits=dict(rounds=16, parallelism=1))
        hist[4] = event(5, "state.commit", dict(patch=[dict(value=dict(config=cfg))]))
        hist += [
            event(
                142,
                "branch.created",
                dict(
                    parent_head=PARENT["head"],
                    sequence=141,
                    sample=0,
                    base_digest=PARENT["state"],
                    edits=[],
                ),
            ),
            event(143, "treatment.changed", dict(study=dict(study, stage="B1"))),
            event(144, "state.commit", {}),
        ]
        spans = list(projection.project(hist, PLAN))
        self.assertEqual(len(spans), 3)
        self.assertNotIn("PRIVATE", json.dumps(spans))
        for span in spans:
            fields = sidecar.values(span)
            self.assertEqual(fields["langfuse.environment"], "collegium-inkling-budget")
            self.assertEqual(fields["langfuse.observation.metadata.stage"], "B1")
            self.assertEqual(
                fields["langfuse.observation.metadata.parent_head"], PARENT["head"]
            )
            self.assertNotEqual(fields["langfuse.session.id"], hist[0]["hash"][:32])
        with self.assertRaises(ValueError):
            list(projection.project(hist, PLAN, True))
        hist[140]["hash"] = "0" * 64
        with self.assertRaises(ValueError):
            list(projection.project(hist, PLAN))

    def test_buffered_sse_respects_explicit_provider_timer(self):
        from inkling_replay import replay
        from panel import definition
        from history_audit import content
        from iib_fixture import sse, note

        self.config = definition("inkling")
        self.create()
        wire = self.call("preview")[0]["body"]
        model = self.config["models"]["subject"]
        model["llama"]["disable_cache"] = True
        profile = self.config["profiles"]["scholar"]
        job = dict(
            entries=[],
            model=model,
            prompt=content(json.loads(wire)["messages"][-1]),
            instruction=profile["instruction"],
            tools=profile["tools"],
            injections=[],
            projection=dict(
                history="M0",
                start=0,
                past=[],
                clarified=False,
                stable_system=True,
                blind_model=True,
            ),
        )
        reply = sse([note()]).decode()
        early = replay(ROOT, job, wire, reply, 400, 100)
        late = replay(ROOT, job, wire, reply, 400, 4000)
        self.assertEqual(early["reply_sha256"], late["reply_sha256"])
        self.assertEqual(
            (early["exit"], early["missing_finish"], early["proposed"]), (1, True, 0)
        )
        self.assertEqual(
            (late["exit"], late["exact_call"], late["proposed"]), (0, True, 1)
        )
        self.assertEqual(self.call("verify")["summary"]["requests"], 0)
