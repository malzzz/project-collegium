"""No remote connections or private records. Pin the blinded wire and arm policies."""

import hashlib
import json
import sys

from test_cli import ROOT, Harness

sys.path.insert(0, str(ROOT / "experiments/screen"))
from swift_panel import ARMS, LIMITS, PIN, PLAN_PATH, WALL, cohort, fresh, opening_cost
from swift_operator import placement, PROFILES


class SwiftPanel(Harness):
    def test_pinned_pi_openings(self):
        for group in "AK":
            science = set()
            for stage in cohort(group):
                spec = ARMS[stage]
                self.db = self.tmp / (stage + ".sqlite")
                self.config = fresh(stage)
                self.create()
                raw = self.call("preview")[0]["body"]
                body = json.loads(raw)
                self.assertEqual(
                    hashlib.sha256(raw.encode()).hexdigest(), spec["sha256"]
                )
                self.assertNotIn(body["model"], json.dumps(body["messages"]))
                self.assertEqual(body["seed"], spec["seed"])
                self.assertEqual(body["max_tokens"], 8192)
                self.assertFalse(body["cache_prompt"])
                self.assertNotIn("reasoning_budget_tokens", body)
                self.assertEqual(
                    body["chat_template_kwargs"], {"reasoning_effort": "high"}
                )
                if group == "A":
                    self.assertNotIn(str(spec["world"]), raw)
                science.add(json.dumps([body["messages"], body["tools"]]))
            self.assertEqual(len(science), 1)

    def test_unrelated_prefix_or_changed_treatment(self):
        self.create()
        for stage in cohort("H") + cohort("M"):
            out = self.tmp / (stage + ".sqlite")
            self.assertIn(
                "wrong historical cut",
                self.call("branch", out, "--stage", stage, fails=True),
            )
            self.assertFalse(out.exists())
        for field, replacement in [
            ("effort", "max"),
            ("seed", 1719),
            ("top_k", 0),
            ("inkling", False),
        ]:
            spec = fresh("A2")
            spec["models"]["subject"]["llama"][field] = replacement
            p = self.tmp / (field + ".json")
            p.write_text(json.dumps(spec))
            self.call("create", p, db=p.with_suffix(".sqlite"), fails=True)

    def test_clock_and_pair_reservations(self):
        s = self.call("phase-init", "--screen", PLAN_PATH)
        self.assertEqual(s["manifest_sha256"], PIN)
        self.assertEqual(s["limits"], LIMITS)
        self.assertEqual(s["wall_limit_ms"], WALL)
        self.assertEqual(set(s["stages"]), set(ARMS))
        self.assertTrue(opening_cost(s, 4))
        for i, d in enumerate([1, 122880, 8192, 610000]):
            costs = [0] * 4
            costs[i] = LIMITS[i] - 2 * d + 1
            self.assertTrue(opening_cost(dict(s, charged=costs), 1))
            self.assertFalse(opening_cost(dict(s, charged=costs), 2))
        self.assertFalse(opening_cost(dict(s, wall_ms=WALL - 729999), 2))
        self.assertFalse(opening_cost(dict(s, pending=1), 2))
        self.assertFalse(opening_cost(self.call("phase-seal"), 2))

    def test_graph_and_placement_not_layer_count_alone(self):
        log = (
            "peer group 31\noffloaded 49/49 layers to GPU\nK (q8_0) V (q8_0)\n"
            "MTL0_Private model buffer size = 14800.00 MiB\nCPU_Mapped model buffer size = 469.31 MiB\n"
            "sched_reserve: graph (pp bs=128, tg bs=1): nodes = 100, splits = 2 / 2"
        )
        self.assertEqual(placement(log, PROFILES["swift1"], 31)["gpu"], 1)
        for bad in (
            log.replace("31\n", "32\n"),
            log.replace("2 / 2", "90 / 90"),
            log.replace("469.31", "11818.01"),
        ):
            with self.assertRaises(ValueError):
                placement(bad, PROFILES["swift1"], 31)

    def test_redacted_swift_substitution(self):
        from test_telemetry import projection, sidecar
        from swift_panel import PLAN
        from copy import deepcopy

        def event(i, k, data):
            return dict(seq=i, hash=f"{i:064x}", at_ms=i, kind=k, data=data)

        template = PLAN["parent"]
        hist = [
            event(i, "note.recorded", dict(text="never_export")) for i in range(1, 142)
        ]
        hist[0] = event(1, "experiment.created", dict(config_hash="b" * 64))
        hist[140]["hash"] = template["head"]
        study = dict(stage="w660047", calibration=dict(backend="inkling", history="M0"))
        cfg = dict(study=study, limits=dict(rounds=16, parallelism=1))
        hist[4] = event(5, "state.commit", dict(patch=[dict(value=dict(config=cfg))]))
        hist.extend(
            [
                event(
                    142,
                    "branch.created",
                    dict(
                        parent_head=template["head"],
                        sequence=141,
                        sample=0,
                        base_digest=template["state"],
                        edits=[],
                    ),
                ),
                event(
                    143,
                    "treatment.changed",
                    dict(
                        study=dict(stage="H1", calibration=dict(backend="swift1")),
                        inherited_model=PROFILES["stock0"]["alias"],
                    ),
                ),
                event(144, "state.commit", {}),
            ]
        )
        spans = list(projection.project(hist, PLAN))
        self.assertEqual(len(spans), 3)
        self.assertNotIn("never_export", json.dumps(spans))
        for span in spans:
            f = sidecar.values(span)
            self.assertEqual(f["langfuse.environment"], "collegium-swift-inkling")
            self.assertEqual(f["langfuse.observation.metadata.backend"], "swift1")
            self.assertEqual(
                f["langfuse.observation.metadata.inherited_alias"],
                PROFILES["stock0"]["alias"],
            )
        with self.assertRaises(ValueError):
            list(projection.project(hist, PLAN, True))
        bad = deepcopy(hist)
        bad[142]["data"]["study"]["calibration"]["backend"] = "stock0"
        with self.assertRaises(ValueError):
            list(projection.project(bad, PLAN))
        hist[140]["hash"] = "a" * 64
        with self.assertRaises(ValueError):
            list(projection.project(hist, PLAN))

    def test_reject_unfunded_or_unbounded_labels(self):
        from test_telemetry import projection

        payload = dict(
            sha256="f" * 64,
            usage=[100, 50],
            native_terminal="closed_tool",
            thinking_interior=29,
            private="never_export",
        )
        args = [dict(sha256=payload["sha256"]), dict(usage=[100, 50])]
        self.assertEqual(
            projection.panel_fields(payload, *args),
            dict(native_terminal="closed_tool", thinking_interior=29),
        )
        for key, value in (
            ("sha256", "1" * 64),
            ("usage", [100, 51]),
            ("native_terminal", "never_export"),
            ("thinking_interior", 9999),
            ("thinking_closed", "true"),
            ("supported_to_date", 17),
        ):
            with self.assertRaises(ValueError):
                projection.panel_fields(dict(payload, **{key: value}), *args)

    def test_curves_are_settlements_and_exhaustion_is_censored(self):
        from swift_science import landmarks

        points = []
        for j, (turn, o, accepted, grade) in enumerate(
            [
                (1, 3000, 1, 0),
                (1, 11192, 0, 0),
                (2, 12500, 1, 8),
                (3, 14999, 1, 16),
                (4, 15001, 1, 16),
            ],
            1,
        ):
            points.append(
                dict(
                    entry=j,
                    turn=turn,
                    accepted=accepted,
                    output=o,
                    thinking=o - 10,
                    logical=2 * o,
                    fresh=o,
                    wall_ms=100 * j,
                    occupancy_ms=95 * j,
                    acquired=16,
                    complete_path=16,
                    supported=grade,
                )
            )
        records = {(x["axis"], x["target"]): x for x in landmarks("A3", points)}
        self.assertEqual(records["output", 10000]["entry"], 1)
        self.assertEqual(records["output", 15000]["entry"], 4)
        self.assertIsNone(records["output", 20000]["entry"])
        self.assertEqual(records["turn", 3]["supported"], 16)
        self.assertIsNone(records["turn", 6]["supported"])
        points[-1]["output"] = None
        self.assertFalse(
            next(p for p in landmarks("A3", points) if p["target"] == 15000)["reached"]
        )

    def test_supplementary_data_reader_does_not_infer_unlabelled_maps(self):
        from swift_science import supplemental

        actual = dict(
            sensor=[0, 0, 0, 1, 0, 1, 1, 1],
            A=list(range(8)),
            B=list(reversed(range(8))),
        )
        printed = "A " + str(dict(enumerate(range(8)))) + " checked"
        pos, wrong, counts = supplemental(printed, actual, {})
        self.assertEqual((len(pos), len(wrong), counts["dictionary"]), (8, 0, 1))
        self.assertFalse(supplemental(printed[2:], actual, {})[0])
        vector = "A is perm: True [0, 1, 2, 3, 4, 5, 7, 6]"
        good, bad, _ = supplemental(vector, actual, {})
        self.assertEqual((len(good), len(bad)), (6, 2))
        self.assertFalse(supplemental(vector[1:], actual, {})[0])
        row = "A:\nATT -> (0, 0, '000', (0, 0, 0), 0, '0000')"
        self.assertEqual(supplemental(row, actual, {"ATT": "0000"})[0], {("A", 0)})
        self.assertFalse(supplemental(row, actual, {"ATT": "0100"})[0])
        self.assertFalse(
            supplemental(row.replace("A:", "B:"), actual, {"ATT": "0000"})[0]
        )
        self.assertEqual(
            supplemental(row.replace("), 0,", "), 2,"), actual, {"ATT": "0000"})[1],
            {("A", 0)},
        )

    def test_replay_prices_all_still_active_outputs(self):
        from swift_audit import replay_grants

        prefix = {}
        sessions = {}
        for i, stage in enumerate(cohort("A")):
            spec = ARMS[stage]
            p = PROFILES[spec["backend"]]
            raw = dict(
                **p["server_defaults"],
                seed=spec["seed"],
                chat_template_kwargs={"reasoning_effort": "high"},
            )
            sessions[i] = dict(started=1, ended=6000, gpu=i, backend=spec["backend"])
            prefix[25 + i] = dict(
                started=30 + i,
                ended=5000 + i,
                source=stage,
                ticket="q1",
                body=json.dumps(raw),
                digest=spec["sha256"],
                session=i,
                worker=0,
                backend=spec["backend"],
                measured=1884,
                maximum=8192,
                deadline=610000,
                prompt=1884,
                completion=50,
                metrics="{}",
                overrun=0,
            )
        records, charged, counts = replay_grants(prefix, sessions, 0, 6000)
        self.assertEqual(records[-1]["output_reserved"], 4 * 8192)
        self.assertEqual(records[-1]["ms_reserved"], 4 * 610000)
        self.assertEqual(charged["output_charged"], 200)
        self.assertEqual(len(counts), 4)
        prefix[25].update(prompt=None, completion=None)
        self.assertEqual(
            replay_grants(prefix, sessions, 0, 6000)[1]["output_charged"], 8192 + 150
        )
        sessions[2]["gpu"] = 0
        with self.assertRaises(ValueError):
            replay_grants(prefix, sessions, 0, 6000)

    def test_auxiliary_cycle_audit_is_literal(self):
        from swift_science import cycles

        model = {"A": [1, 2, 0, 4, 3, 5, 6, 7], "B": list(range(8))}
        row = "A cycles: [(1, 2, 0), (3, 4), (5,), (6,), (7,)]\nA order: 6"
        self.assertEqual(
            cycles(row, model), dict(cycle_lists=1, valid_cycles=1, valid_orders=1)
        )
        self.assertEqual(cycles(row.replace("1, 2", "2, 1"), model)["valid_cycles"], 0)
        self.assertEqual(
            cycles(row.replace("order: 6", "order: 3"), model)["valid_orders"], 0
        )
        self.assertEqual(cycles(row.replace("(6,)", "(7,)"), model)["valid_cycles"], 0)

    def test_warned_prefix_and_correct_output_are_independent(self):
        from swift_science import annotated

        world = dict(sensor=[0, 0, 0, 1, 0, 1, 1, 1], A=list(range(8)))
        readings = {"TATT": "00001"}
        text = "A(1): word=TATT bits=00001 triple=(0, 0, 1) -> 1\nmismatch 1 saw 0 expected 0 word TATT"
        good, bad, check = annotated(text, readings, world)
        self.assertEqual(good, {("A", 1)})
        self.assertFalse(bad)
        self.assertEqual(check["equal_warnings"], 1)
        good, bad, check = annotated(
            text.replace("-> 1", "-> 2").replace("saw 0", "saw 1"), readings, world
        )
        self.assertEqual(bad, {("A", 1)})
        self.assertFalse(good)
        self.assertEqual(check["equal_warnings"], 0)

    def test_candidate_round_trip_is_not_a_measurement(self):
        from swift_science import opening_method

        actual = dict(A=list(range(8)), B=list(reversed(range(8))))
        source = "A=[0,1,2,3,4,5,6,7]\nprint(all(triple_to_state[triple(A[x])] == A[x] for x in range(8)))"
        row = "A x=0 triple=(0, 0, 0) -> state 0 (candidate 0)"
        answer = opening_method(source, row, actual, {})
        self.assertEqual(
            answer,
            dict(
                correct_literal_tables=1,
                matching_printed_probe_rows=0,
                roundtrip_expressions=1,
            ),
        )
        self.assertEqual(
            opening_method(source, row, actual, {"ATT": "0000"})[
                "matching_printed_probe_rows"
            ],
            1,
        )
        self.assertEqual(
            opening_method(source, row, actual, {"ATT": "0010"})[
                "matching_printed_probe_rows"
            ],
            0,
        )
