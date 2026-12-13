# Reading the Swift Inkling evidence

The [registered plan](../../../research/swift-inkling.md) fixes the two fresh device pairs and the [serving manifest](../../../../deploy/mac/screen/swift-inkling.json) binds each opening. K0–K3 are compatibility checks. A0 and A1 share one new device. A3 and A2 share the other. H0–H3 start after the same three successful stock turns. M0 and M1 are the optional maximum-effort Swift openings. The M prefix here identifies a two-arm effort test. All subjects retain full eligible history.

Each numeric entry is a new v6 ledger ID. An entry joins the request and response hashes, task, settlement, receipt, and grader output. Use the arm and sequence together for an event. IDs 4–6 on inherited histories refer only to original IQ4_NL ledger grants. New IDs begin at 25. A task ID is local to a resident. A repeated reference to a parent is never another inference.

## Evidence map

| Files | Interpretation |
| --- | --- |
| fresh.csv, history.csv, maximum.csv | One row per independent fresh investigation or dependent continuation. Durations in ms. `output` includes failures and excludes the original prefix. `full_with_prefix` includes the 4,987 historical tokens on inherited arms. |
| cohorts.csv, contrasts.csv | Totals by experiment and checkpoint plus Swift minus stock by pair. Costs to complete coverage use only arms reaching it. The two historical seeds share one selected prefix. |
| attempts.csv, milestones.csv, landmarks.csv | Per-grant clocks, counts, Pi outcomes, receipt exposures, scientific checks and cumulative coordinates. A blank means missing, unavailable or unreached. Turn cutoffs use the matching success. Token cutoffs use the last settlement within the budget only when the trajectory reached the cutoff. The prefix has sufficient evidence at zero new cost. |
| effort.csv | Paired Swift openings at each seed, with literal candidate tables in the submitted script, printed path matches and internal round-trip expressions. These are exploratory checks of the observed syntax. |
| checks.csv, service.csv, hardware.csv, tensors.csv | Authoritative two-call checks, integer service joins, placement and header inventory. Spans include alignment. PP and TG denote prompt and generation graph splits. Host RSS is sampled per process. Minimum free memory is across the four devices. |
| native.json | Sampled token ID sequence hashes, marker offsets, block interiors and EOS or limit. One-based positions. Repeated windows are overlapping sequences of 64 IDs inside reasoning blocks, counted within one generation. The same sequence appearing n times contributes n − 1 repetitions. No text or raw IDs except registered boundaries and the terminal marker. |
| renders.csv, matched.csv | Re-render and token digests for the serialized inputs. Compare alias changes or the explicit effort change offline only. Later attempts are paired by ordinal, including failures. Compare workspace ID sets separately from order, and body equality separately from rendered equality. |
| tool_schema.csv, submissions.csv | Independent schema replay and citation checks. A denial or discarded batch never supplies a valid submission. |
| measurements.csv, proofs.csv, statements.csv | Batch sizes and cumulative ordered word digests, evidence critical under individual artifact removal and per-statement certificate checks. Full-path support uses the cited subset here. `complete_path` in attempts uses all available traces. |
| computations.csv, later_tests.csv | Execution, first receipt exposure, independent sandbox reproduction and later trials of consequences of a previously filed pair of tables. An implied consequence is distinct from an explicit sensor prediction. |
| gaps.csv, retention.csv | Intervals without new evidence or filing and references back to the inherited record. |
| prior_proof.csv, prior_openings.csv, job_matches.csv | Original-test support from the inherited subset of cited paths, comparison to previously released sampled sequence hashes, and matches to earlier program input hashes. The same global number can denote different entries in different ledgers. |
| copied_readings.csv | The matched multiset counts exact bit strings in program literals against the original 16 readings. The older variable-specific detector only binds a reading to a coordinate when the source format permits that check. Zero detections by that narrower rule need not imply an omission. |
| accounting.json, reservations.csv, boundary.json | Original cut, immutable digests, clocks, session overlap, replay of live reservations, aggregate bill, timeout replay and strict trace readback. |

The exporter omits empty categories. It writes additional tables if there are errors, corrections, literal forecasts or explicit compatible-count calculations. Raw prompts, research notes, generated scripts, arbitrary errors, device outputs, full sampled positions, server logs and the analyst's private records stay outside Git.

## Scoring rules

The unchanged [original certificate and independent full-path solver](../../../research/phase-iic0-scoring.md) grade claims separately from evidence acquisition. A direct witness uses the first unknown operation after a known tick prefix and at least two following ticks. The observed sensor cycle must be available. Indirect support also uses bijectivity. More than 8,192 compatible ordered permutation pairs is reported as a lower bound. One compatible pair never earns filing credit.

Exploratory counters describe the experimental method. A first witness is a measurement that first supplies either the cycle or a direct triple at a particular operation and source. A trial supplying both counts once. This deliberately leaves out useful partial constraints and does not assert causal importance. Exact repeats compare entire reset words. A new word can test an old coordinate. The later-test check derives predictions from a full prior filing and an earlier measured sensor cycle, then compares only subsequent measurements. It never treats matching an already available reading as testing an unseen prediction.

The stock output formats warranted an additional literal reader after inspection. It accepts operation-labelled complete dictionaries even with a trailing check. The structured trace-row check requires the printed operation label, tick prefix, word, original sensor bits, extracted triple, numeric triple and decoded destination to agree. The lookup check compares the eight printed triples or dictionary to the independently generated cycle. For H2 a second decoded-row format supplies explicit word, bits, printed triple and destination. A separate counter validates warnings against previously observed bits and the cycle. The visible type-mismatch marker requires an ordered mention of mismatch, string, int and artifact. That narrow exploratory marker does not score comprehension. The cycle check requires all eight states exactly once, correct successive destinations including wraparound, and a printed order equal to the least common multiple of cycle lengths. The M0 vector check handles a permutation flag before a literal array. The separate opening-method reader counts correct assignments to A and B in the submitted program and the specific printed measurement rows or round-trip expressions. It does not infer a method from a missing match. The mathematical output checks use successful untruncated stdout only. `correct_labelled` retains the narrower earlier reader. `checked_correct` includes the additional recognizers. These diagnostics never change a statement, retroactively credit a failed program or measure comprehension. Printed data alone cannot establish a researcher's intent.

## Offline verification

From the repository root run `python3 experiments/screen/verify_swift_inkling.py`. The verifier needs only the standard library. It reconstructs the spend and the reservations outstanding at each dispatch, check totals, sampling positions, supported sets, observer cutoffs and readback arithmetic. Use `python3 experiments/screen/swift_figure.py` with Matplotlib to redraw the SVGs. Neither command uses an endpoint.

Protected reconstruction requires the existing Linux sandbox, locked dependencies, solver, original local evidence, operator executable, v6 deployment records and outbox. It verifies stored responses, independently regrades statements, re-executes only committed bounded programs, regenerates the redacted span fingerprints and compares with the verified acknowledgement journal. No inference or external delivery occurs.

```sh
umask 077
export COLLEGIUM_ROOT="$PWD"
export COLLEGIUM_BIN="$PWD/runs/swift-inkling/collegium"
export PYTHONPATH="$PWD/experiments/screen:$PWD/experiments/iic0:$PWD/scripts/otel:$PWD/runs/screen/analyst"
python3 experiments/screen/swift_results.py \
  runs/swift-inkling/series runs/iq4/work/runs/screen \
  --check docs/qualification/data/swift-inkling
```

Use the checkout's normal screening manifest for older phases. The isolated 847bdc2 live archive under runs/swift-inkling/work used a private copy of the Swift profile in place of the operator's manifest.json. The six aliases from the earlier model screen remain unchanged in the repository.
