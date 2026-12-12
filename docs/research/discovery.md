# Phase I apparatus

## Protocol bilinear-101-v1

The broker hashes the ASCII protocol name, a colon and the unpadded decimal unsigned seed with SHA-256. The first three 8-byte big-endian integers, each reduced modulo 100 and incremented, give a, b, c. Only the broker and offline grader have the seed. At integer pairs in 0 through 100 the probe returns

\[
f(x,y) = ax + by + cxy \pmod {101}.
\]

The candidate family and domain are given. The actual coefficients require observations. A researcher can isolate terms on the axes, compare finite differences, solve linear systems or challenge a candidate at untested points. Partial progress has a machine-checkable meaning in both coefficient space and the number of matching grid points. A fit on the axes alone does not determine c.

The deterministic fixture is a positive control for the instrument. It sees Pi's serialized request, chooses a first point according to its remit, proposes a deliberately incomplete separable null and tries finite-field elimination on available measurements. It issues another probe if that system lacks rank. It has no access to the world or evaluator. Routes, tool calls, permissions and budgets remain subject to normal checks. The stimulus is scripted. It does not test creativity, trained-model behavior, truthfulness or the efficacy of management.

An agent can cite its own measurements or references acquired via exposed messages. A published claim remains proposed until a reviewer with access invokes review. The review tool independently checks all 10,201 pairs, records reproduction examples and distinguishes verified from refuted. The reviewer text is a separate interpretation. The evaluator is available to the experimenter independently of review. Python's check counts roots of an affine difference at each fixed x instead of enumerating y. This provides a separate check of the exhaustive Rust score.

## Conditions

Generate JSON definitions with `python3 experiments/design.py runs/specs`. Each complete file can be passed to create. The experiment's name is absent from model input.

| Design | Population | Channels |
| --- | --- | --- |
| H0 | One researcher | Isolated |
| H1 | Eight researchers | Isolated, physical parallelism configurable |
| H2 | Director, two managers, eight researchers | Direct reporting edges only |
| H3 | Same eleven | Reporting edges and same-group peers |
| H4 | Same eleven | H3 plus east to west and selective exchange lookup |
| review | Same eleven plus independent examiner | Open publication |

All have the same 480,000-token ceiling, six-round horizon, 72-request safety bound and seed by default. Roles pay for their own prompts, including the managers. H2–H4 use identical profiles and roster. The fixture has channel-specific actions, including forwarding under hierarchy and searching under federation. Physical slots bound simultaneous workers. Neither actual spend nor the number of proposals is matched. Agent responses share a device and some share messages. Treat the institution as the experimental unit. These engineering controls cannot establish a rank order of institutions.

## Reproduction

```sh
cargo build --release --locked
TARGET=$(cargo metadata --format-version 1 --no-deps | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
python3 experiments/qualify.py "$TARGET/release/collegium" runs/qualification
python3 experiments/counterfactual.py "$TARGET/release/collegium" runs/diagonal
```

Use fresh output paths. The first script writes each definition, database and a compact summary of counters, timings and event heads. Repeat with --seed 9191 in another directory. The second script uses two researchers, a matched two-round checkpoint, one directional withholding intervention and a repeated control. It checks integrity, state matching, exposure, a changed investigation and independently scored final claims. The sample tag does not seed stochastic inference.

## Matched-grant extension

```sh
python3 experiments/matched.py "$TARGET/release/collegium" runs/matched
```

Six equal rounds give a single researcher fewer request opportunities than a large institution. The extension fixes aggregate reservation capacity instead. The least common multiple of 1, 8 and 11 is 88. The five designs therefore receive 88, 11, 8, 8 and 8 logical rounds respectively, no retries, and 88 total grants of 17,920 tokens each. The ledger must reconcile 1,576,960 reserved units per design, including all leaders. This treatment has different time horizons and numbers of compactions. Actual consumption still varies. Reviewers are excluded from this second series.

Compaction every six turns reveals a measurement hazard. The extractive journal can omit earlier numerical evidence and the scripted policy can fit the same law again. Report the number of distinct exact coefficient vectors and distinct solvers alongside claim counts. Duplicate submissions are part of the trajectory, never additional independent scientific successes.
