# Project Collegium

Collegium runs bounded experiments about how artificial research institutions produce knowledge. Each participant has a persistent Pi conversation, journal, workspace and budget. An external Rust process controls what the participant can spend, publish, retrieve and see. A run can be suspended and forked before a communication reaches another participant.

## Stock and Swift Inkling

The [matched comparison](docs/qualification/swift-inkling.md) uses two new wheel devices and a separate checkpoint substitution at a verified historical boundary. Both checkpoints filed every transition on both fresh devices. Swift used fewer turns, with opposite token-cost differences across devices. Most of the full-horizon saving occurred after filing. Run `python3 experiments/screen/verify_swift_inkling.py` for the [offline checks](docs/qualification/data/swift-inkling/README.md).

## Inkling completion allowance

[II-C.0-E.1](docs/qualification/inkling-budget.md) compares cold continuations of one verified investigator. Both primary arms filed all 16 transitions. A second seed exposed a length stop during reasoning and an independent Pi timeout on the longer reply. The campaign is sealed. Run `python3 experiments/screen/verify_inkling_budget.py` for the [compact evidence](docs/qualification/data/inkling-budget/README.md).

## Inkling IQ4_NL sampler comparison

The [recommended sampler](docs/qualification/inkling-recommended.md) reached the same supported scores as the earlier IQ4_NL pair on the two selected devices. Research output rose from 28,555 to 52,426 tokens. Use `python3 experiments/screen/inkling_pair.py --check` to compare the sealed releases offline.

## Inkling IQ4_NL follow-up

The [separate Mac Pro rerun](docs/qualification/inkling-iq4.md) found 40 NVFP4 expert tensors in the earlier file. The IQ4_NL version reached 26.4 decode tokens/s on the receipt checks and filed all 16 transitions on 660041. The other world stopped at the completion limit. This follow-up used the original screen’s sampler. Run `python3 experiments/screen/verify.py --inkling-iq4` to verify its separate compact results.

## Phase II-C.0-E · Local model screening

**All six supplied checkpoints passed a real Pi tool and receipt check.** On the two matched wheel devices, Swift filed every transition with 30,876 reported completion tokens. Stock spent 68,639. The original grading rule supported 23 of stock's 32 correct targets. An independent full-path check established all 32 from their citations. One LeanQwen trajectory stopped on invalid batches and both Inkling investigations hit the wall deadline. The study identifies follow-up cases on two selected devices.

[Comparative report](docs/qualification/model-screening.md) · [Discovery curves](docs/qualification/data/model-screening/discovery.svg) · [Timing](docs/qualification/data/model-screening/timing.svg) · [Tables and checks](docs/qualification/data/model-screening/README.md) · [Deployment manifest](deploy/mac/screen/manifest.json) · [Predeclared design](docs/research/model-screening.md)

The screening ledger is sealed at 172 attempts. Run `python3 experiments/screen/verify.py` to check the compact results offline. Keep the earlier campaigns closed. See [the handoff](HANDOFF.md) for custody, private reproduction and service state.

## Phase II-C.0 · Scientific calibration

**The stock Qwen4 campaign is closed at 639 attempts.** Each of two held-out researchers solved the wheel, then continued to 48 or 64 turns. The long trajectories exposed real prediction and self-correction as well as extended repetition. In a leaderless community one actor tested a peer's entire candidate while 576 possible devices were still consistent with its own measurements. These are descriptive results from a small number of worlds.

* [Read the engineering and scientific report](docs/qualification/phase-iic0.md) or [open the interactive trajectory reader locally](docs/qualification/data/phase-iic0/trajectories.html).
* Follow the [comparison across reasoning settings](docs/qualification/phase-iic0-pilot.md), [sustained investigations](docs/qualification/phase-iic0-sustained.md), [matched history treatments](docs/qualification/phase-iic0-history.md) and [voluntary communities](docs/qualification/phase-iic0-community.md).
* Inspect [the provider findings](docs/qualification/phase-iic0-provider.md), [stock Mac deployment](deploy/mac/README.md), [pricing and history contract](docs/architecture/calibration.md) and [protocol](docs/research/phase-iic0.md).
* [Use the analysis tables](docs/qualification/data/phase-iic0/README.md), [scoring rules](docs/research/phase-iic0-scoring.md) and [private verification guide](docs/research/phase-iic0-runbook.md).

Run `scripts/verify-iic0.sh` for a quick local arithmetic and reader check with Python. Run `scripts/qualify-iic0.sh runs/new-c0-check` in a fresh checkout for complete fixture acceptance, including the earlier phases. Neither requires the trained model, a live telemetry project or campaign databases. Additional private verification uses the sealed evidence and executes only the recorded sandbox programs. The temporary Mac processes have exited. No campaign quota remains open.

## Phase II-B · Institutional dynamics

**Qualified for bounded asynchronous research on the pinned Qwen4 deployment.** An actor can advance independently, commit its receipts, suspend and fork with the rest of its institution. The campaign exercised 132 real requests. The short four-cell wheel pilot produced no supported transition. A separate evidence control demonstrated correct computation from a peer artifact. These runs qualify experimental machinery and do not rank organizations.

* [Read the Phase II-B report](docs/qualification/phase-iib.md), [compact evidence](docs/qualification/data/phase-iib/) and [predeclared protocol](docs/research/phase-iib.md).
* [Inspect an existing run, generate a private communication graph or run offline fixtures](docs/research/phase-iib-runbook.md).
* [Review scheduler and checkpoint semantics](docs/architecture/asynchronous.md), the [Agensh and Gas City comparison](docs/adr/004-coordination.md) and the [causal contract](docs/adr/005-causal-scheduling.md).

Use `scripts/qualify-iib.sh runs/new-offline-check` from the checkout root for the complete fixture suite, including the original controls. The II-A and II-B live series are closed. Both have separate ledgers and tracing journals.

**Phase II-A is qualified for bounded synthetic research on the pinned Qwen4 deployment.** The eight-agent institution produced two independently verified submissions of one law. Three participants hit their output caps. Withholding a peer measurement changed the recipient's evidence source in a matched branch. Read the [engineering and scientific report](docs/qualification/phase-iia.md) before drawing conclusions. The trained series is closed. The committed counters contain no raw transcripts.

The Phase I quick start below still runs locally on Linux with a deterministic fixture through the actual Pi SDK. It requires no trained model, API key, production database or observability service. Live inference is separately enabled by the operator.

## Phase II-A reading guide

* [Review the measured inference contract](docs/architecture/provider.md) and [recover an interrupted run](docs/architecture/recovery.md).
* [Inspect or stop the dedicated RTX 3090 user unit](deploy/qwen4/README.md) and [review its manifest](deploy/qwen4/manifest.json).
* [Audit local evidence and reproduce the design](docs/research/phase-iia-runbook.md). The [research protocol](docs/research/phase-iia.md) covers Q0–Q5.
* [Inspect bounded Python execution](docs/architecture/computation.md), [wheel-8-v1](docs/research/wheel.md) and [Langfuse tracing](docs/architecture/tracing.md).
* [Check the compact evidence](docs/qualification/data/phase-iia/). Private databases, samples and credentials stay outside Git.

## Run the eleven-agent institution

Use Ubuntu 24.04 x86-64 with working Bubblewrap user, mount and network namespaces, Node 22.19+ on PATH, npm, a C build toolchain, Rust 1.95 or 1.100.1 and Python 3.10+. Use a private checkout with a local filesystem. Project data and full exports can contain private notes.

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

The first round admits one director, two managers and four researchers per group with four physical slots. Managers can request transfers and directions. Observe their effects on later turns. The supplied fixture should reach the limit after 33 turns with three transfers. Use a fresh database path for a new experiment. The CLI reports a JSON domain status, including failed agents and overrun. Check this status as well as the process exit code. A successful command alone is insufficient evidence of successful research.

## Reproduce a discovery and change one cause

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

The last command forks two controls and one withheld-message treatment from a common historical state. It checks that the target researcher used a peer's diagonal measurement in the controls and had to make another measurement under withholding. The claim scorer checks the entire synthetic domain.

To hold the aggregate request opportunities constant across H0–H4, run `python3 experiments/matched.py "$BIN" runs/matched`. This separate control uses 88 grants per condition and counts repeated fits. See the [protocol](docs/research/discovery.md) for the tradeoff in round counts.

## Operator reference

| Intent | Command after `"$BIN" --db FILE` |
| --- | --- |
| Drain an async institution and wait for a verified checkpoint | `drain --wait-ms 120000` |
| Inspect active voluntary state and cadence, when present | `inspect governance` |
| Render a first wave privately with no inference | `preview` on a fresh run |
| Re-execute an existing computation with no state change | `reproduce ARTIFACT_ID` |
| Inspect a shared series ledger in place of an experiment | `phase-status` |
| Validate and create exclusively | `create SPEC.json` |
| Start or resume for at most N additional logical rounds | `run --rounds N` |
| Request a run boundary from another terminal | `signal suspend` or `signal stop` |
| Control one identity | `signal pause ID`, `signal wake ID`, `signal cancel ID` |
| Inspect current committed state | `inspect`, `inspect agent ID`, `inspect config`, `inspect pending` |
| Distinguish current balances from historical charges | `inspect budget`, `inspect usage` |
| Inspect research contents | `inspect messages`, `inspect artifacts`, `inspect claims`, `inspect memories` |
| Follow a publication or ticket | `trace m00000002` or `trace q3` |
| Change an inactive experiment | `assign ID MODEL_KEY` or `consolidate` |
| List state boundaries and copy a prefix | `checkpoints`, `branch NEW.sqlite --at SEQ --sample 1` |
| Verify, grade or export locally | `verify`, `evaluate`, `export`, `export --otlp` |

Control requests are durable and applied at a wave boundary. A temporary rest or idle response never declares a scientific objective complete. See [interventions and recovery](docs/architecture/recovery.md) for edit syntax, interruption semantics and the limits of restoration.

## Qualification

The complete offline Phase II-A regression suite includes the original acceptance, 512-turn load test, matched controls at two seeds and four wheel controls.

```sh
scripts/qualify-iia.sh runs/fresh-acceptance
```

It also needs the Ubuntu 24.04 amd64 scientific runtime including system Python 3.12, NumPy, SymPy, mpmath, libseccomp2, BLAS, LAPACK and util-linux. See [exact environment and limits](docs/architecture/computation.md). The shorter script below runs the original six-round experiments and branch alongside the current unit and integration tests.

```sh
scripts/qualify.sh runs/acceptance --bench
```

This rebuilds local npm dependencies, runs all probes and tests, independently grades H0–H4 and the reviewer control, reproduces the branch and optionally benchmarks concurrency. It requires a fresh destination. Follow [the handoff](HANDOFF.md) for shorter checks. The test server is disposable and loopback-only. Never point the experiments at a service without authorization.

## Reading guide

* [Phase I engineering report](docs/qualification/phase-i.md) and [performance evidence](docs/qualification/performance.md)
* [Pi investigation](docs/qualification/runtime.md) and [runtime decision](docs/adr/001-runtime.md)
* [Institution and experiment controls](docs/architecture/institution.md), [durable state](docs/architecture/state.md) and [scientific protocol](docs/research/discovery.md)
* [Engineering journal](docs/engineering-journal.md), [systemd example](deploy/README.md) and [roadmap](ROADMAP.md)
