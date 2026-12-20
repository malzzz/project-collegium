# Project Collegium

Collegium is an experimental instrument for studying how artificial research institutions produce knowledge. Each participant has a persistent Pi conversation, journal, workspace, and budget. An external Rust controller decides what the participant can spend, publish, retrieve, and see. Runs can be suspended, resumed, and forked before a communication reaches another participant.

The repository contains the controller, isolated Pi worker, synthetic research environments, durable event ledger, counterfactual controls, compact experimental evidence, and qualification reports. Trained-model campaigns use synthetic subjects and explicitly authorized local endpoints. The default `main` branch contains the Phase I deterministic-fixture release; cumulative Phase II code and reports are on [`phase-ii-c0-swift-inkling`](https://github.com/malzzz/project-collegium/tree/phase-ii-c0-swift-inkling).

## Research map

| Stage | What the evidence establishes | Reports |
| --- | --- | --- |
| **Phase I — instrument baseline** | The real Pi SDK can run under external grants with transactional budgets, durable state, isolated workers, verified exposure records, and matched communication interventions. All subjects are deterministic fixtures. | [Engineering report](docs/qualification/phase-i.md), [performance](docs/qualification/performance.md), [protocol](docs/research/discovery.md) |
| **Phase II-A — measured inference** | A bounded Qwen4 institution produced two independently verified submissions of the same synthetic law. Withholding or delaying a peer observation changed the recipient's evidence source. The series closed after 109 generation attempts; it does not rank institutions. | [Phase II-A report](https://github.com/malzzz/project-collegium/blob/phase-ii-c0-swift-inkling/docs/qualification/phase-iia.md) |
| **Phase II-B — asynchronous dynamics** | One actor advanced and committed while another remained in its first inference. The controller drained, forked, and resumed the institution. Four short wheel pilots produced zero supported transitions; a separate control established computation from a peer artifact. The series closed after 132 attempts. | [Phase II-B report](https://github.com/malzzz/project-collegium/blob/phase-ii-c0-swift-inkling/docs/qualification/phase-iib.md) |
| **Phase II-C.0 — calibration** | Two stock-Qwen4 researchers solved the synthetic wheel and then exhibited prediction, self-correction, prolonged repetition, and different filing delays. Community and history studies expose communication and retrieval mechanisms on a small number of worlds. The campaign closed after 639 attempts. | [Calibration](https://github.com/malzzz/project-collegium/blob/phase-ii-c0-swift-inkling/docs/qualification/phase-iic0.md), [sustained research](https://github.com/malzzz/project-collegium/blob/phase-ii-c0-swift-inkling/docs/qualification/phase-iic0-sustained.md), [communities](https://github.com/malzzz/project-collegium/blob/phase-ii-c0-swift-inkling/docs/qualification/phase-iic0-community.md), [history controls](https://github.com/malzzz/project-collegium/blob/phase-ii-c0-swift-inkling/docs/qualification/phase-iic0-history.md) |
| **Phase II-C.0-E and follow-ups** | Six checkpoints passed real Pi tool and receipt checks. Later matched studies examined quantization, samplers, completion limits, and Stock versus Swift Inkling. These small, selected panels are follow-up measurements, not general model rankings. | [Model screen](https://github.com/malzzz/project-collegium/blob/phase-ii-c0-swift-inkling/docs/qualification/model-screening.md), [completion allowance](https://github.com/malzzz/project-collegium/blob/phase-ii-c0-swift-inkling/docs/qualification/inkling-budget.md), [Swift/Inkling comparison](https://github.com/malzzz/project-collegium/blob/phase-ii-c0-swift-inkling/docs/qualification/swift-inkling.md) |

In the final Swift/Inkling panel, both checkpoints filed all 16 transitions on two fresh devices. Swift filed in fewer turns; its completion-token cost was lower on one device and higher on the other. Aggregate output through filing was 4.8% lower, while 93.2% of the full-horizon saving occurred after filing. Two worlds cannot establish a general efficiency advantage.

Intermediate `phase-ii-*` branches preserve the individual campaign states. Forks and branches within an experiment are dependent continuations, not independent replicates.

## How the instrument works

1. Rust reserves a bounded grant transactionally before dispatching a model request.
2. An isolated worker reconstructs the participant's Pi session with explicit tools and no ambient provider credentials, shell, generic filesystem access, external extensions, or arbitrary network.
3. A transport gate checks the actual serialized request. A model response produces staged intents rather than direct effects on the institution.
4. Rust settles accepted intents in roster order and atomically commits receipts, charges, exposures, Pi entries, and the state delta.
5. Immutable events, stable causal IDs, and replay checks support inspection, recovery, and counterfactual branches.

The budget invariant is:

```text
unassigned + current balances + pending grants + debits
  = initial treasury + observed excess
```

A completed CLI command is not itself evidence of scientific completion. Review domain status, failed agents, overrun, evidence support, and independently graded claims.

Read [the runtime decision](docs/adr/001-runtime.md), [atomic boundary decision](docs/adr/002-ownership.md), [institution architecture](docs/architecture/institution.md), [durable state](docs/architecture/state.md), and [recovery contract](docs/architecture/recovery.md).

## Run the Phase I institution

The default-branch quick start uses a deterministic fixture through the real Pi SDK. It needs no trained model, API key, PostgreSQL, Redis, container daemon, or observability service.

Use Ubuntu 24.04 x86-64 with working Bubblewrap user, mount, and network namespaces, Node 22.19+, npm, a C build toolchain, Rust 1.95, and Python 3.10+. Use a permission-restricted checkout on a local filesystem. Project databases and full exports can contain private research notes.

```sh
umask 077
npm ci --ignore-scripts --no-audit --no-fund
npm run build
cargo build --release --locked
TARGET=$(cargo metadata --format-version 1 --no-deps | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
BIN="$TARGET/release/collegium"
"$BIN" doctor
"$BIN" --db runs/college.sqlite create configs/institution.json
"$BIN" --db runs/college.sqlite start --rounds 1
"$BIN" --db runs/college.sqlite inspect agent a1
"$BIN" --db runs/college.sqlite inspect messages
"$BIN" --db runs/college.sqlite inspect usage
"$BIN" --db runs/college.sqlite resume
"$BIN" --db runs/college.sqlite verify
```

The example admits one director, two managers, and four researchers per group with four physical slots. The supplied fixture should reach its limit after 33 turns with three transfers. Use a fresh database path for a new experiment and never attach multiple writers to one database.

## Reproduce a discovery and change one cause

The Phase I synthetic domain is a bilinear function over the finite field with 101 elements. Researchers must acquire enough measurements to identify its coefficients; an independent grader checks all 10,201 input pairs.

```sh
python3 experiments/design.py runs/specs
"$BIN" --db runs/discovery.sqlite create runs/specs/H4.json
"$BIN" --db runs/discovery.sqlite run
"$BIN" --db runs/discovery.sqlite inspect claims
"$BIN" --db runs/discovery.sqlite evaluate
"$BIN" --db runs/discovery.sqlite export >runs/discovery.jsonl
"$BIN" verify --input runs/discovery.jsonl
python3 experiments/counterfactual.py "$BIN" runs/diagonal
```

The final command forks two controls and one withheld-message treatment from a common committed state. It checks that the target researcher used a peer's diagonal measurement in the controls and needed another measurement under withholding. This validates the intervention mechanism; it does not estimate a general effect of collaboration.

To equalize aggregate request opportunities across H0–H4, run:

```sh
python3 experiments/matched.py "$BIN" runs/matched
```

This separate control uses 88 grants per condition and distinguishes repeated fits from distinct solutions. See [the scientific protocol](docs/research/discovery.md) for the round-count tradeoff.

## Operator reference

| Intent | Command after `"$BIN" --db FILE` |
| --- | --- |
| Validate and create exclusively | `create SPEC.json` |
| Start or resume for at most N additional logical rounds | `run --rounds N` |
| Request a run boundary from another terminal | `signal suspend` or `signal stop` |
| Control one identity | `signal pause ID`, `signal wake ID`, `signal cancel ID` |
| Inspect committed state | `inspect`, `inspect agent ID`, `inspect config`, `inspect pending` |
| Separate current balances from historical charges | `inspect budget`, `inspect usage` |
| Inspect research contents | `inspect messages`, `inspect artifacts`, `inspect claims`, `inspect memories` |
| Follow a publication or ticket | `trace m00000002` or `trace q3` |
| Change an inactive experiment | `assign ID MODEL_KEY` or `consolidate` |
| List boundaries and copy a prefix | `checkpoints`, `branch NEW.sqlite --at SEQ --sample 1` |
| Verify, grade, or export locally | `verify`, `evaluate`, `export`, `export --otlp` |

Control requests are durable and applied at a wave boundary. A temporary rest or idle response never declares a scientific objective complete.

## Verification

Run the fast local checks from the repository root:

```sh
npm ci --ignore-scripts --no-audit --no-fund
PI_OFFLINE=1 npm run probe
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked
cargo build --release --locked
python3 -W always::ResourceWarning -m unittest discover -s tests -v
```

For complete Phase I acceptance, including H0–H4, reviewer controls, matched branches, and optional load profiles:

```sh
scripts/qualify.sh runs/acceptance --bench
```

The destination must be fresh. The clean-release qualification recorded 9 Rust tests and 26 CLI integration tests alongside the SDK, RPC, and Durable probes. The test server is disposable and loopback-only. Trained-model inference and live telemetry are separately authorized and are not part of ordinary tests.

## Data handling

SQLite databases, event exports, serialized requests, journals, and full research artifacts can contain private notes. Keep them local and permission-restricted. `export --otlp` has a narrower projection, but even pseudonymous actor hashes and model metadata should be reviewed before sharing. Compact evidence under `docs/qualification/data/` is the intended public result format.

## Repository guide

- [Engineering handoff and checks](HANDOFF.md)
- [Engineering journal](docs/engineering-journal.md) and [roadmap](ROADMAP.md)
- [Pi runtime investigation](docs/qualification/runtime.md) and [performance evidence](docs/qualification/performance.md)
- [Phase I engineering report](docs/qualification/phase-i.md) and [compact evidence](docs/qualification/data/)
- [Single-node deployment example](deploy/README.md)
- `crates/collegium/`: Rust controller, ledger, policies, scheduler, recovery, and grading
- `packages/`: isolated Pi worker and scientific helpers
- `experiments/`: deterministic discovery, counterfactual, matched-grant, and benchmark drivers
- `tests/`: Python integration and recovery tests
