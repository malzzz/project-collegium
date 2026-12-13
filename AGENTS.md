# Collegium contributor guide

This is a private scientific instrument. Keep all test subjects synthetic, endpoints opt-in and artifacts local. Never use ambient provider credentials or install global services. The dedicated user unit on the designated RTX 3090 has its own [operator runbook](deploy/qwen4/README.md). Keep worker sandbox failures fatal. Do not grant shell, generic file access, external extensions or arbitrary network to a model.

Read HANDOFF.md and the ADRs. Record consequential changes and negative evidence in docs/engineering-journal.md. Preserve independent communication stages, causal IDs and the ledger invariant. Add regression tests with policy, runtime and recovery changes. Validate with npm ci --ignore-scripts, npm run probe, cargo fmt --check, cargo clippy --all-targets -- -D warnings, cargo test, cargo build and python3 -m unittest discover -s tests. Exclude databases, transcripts and scratch from commits.

## Phase II-A

Keep the permission boundary between fixture tests, live inference and tracing. The qualification campaign ended after 109 attempts. Preserve its ledger, delivery journal and private event databases. Do not continue it, reset quotas on forks, start a replacement series, use other machines or send traces to other destinations without specific authorization. The Mac Pro is outside this deployment. Read [the provider contract](docs/architecture/provider.md) and [the scientific sandbox](docs/architecture/computation.md). Only the isolated sidecar may load project tracing keys. Never mount the repository in a research worker.

For complete local acceptance run scripts/qualify-iia.sh with a fresh destination. It includes the original probes, all Rust and CLI tests, release and debug builds, the Phase I experiments and controls, and independent comparison. Ordinary tests must never make trained-model or live telemetry calls. A change to an experimental design, model, template, serving engine or worker should preserve existing evidence and describe which version was actually exercised. Review all staged files for sensitive data before committing.

## Phase II-B

The separate II-B campaign is closed after 132 attempts. Preserve its phase and delivery ledgers and all source databases. No further inference, telemetry uploads or external push without authorization. Consult [the handoff](HANDOFF.md), [ADR 005](docs/adr/005-causal-scheduling.md) and [the operator guide](docs/research/phase-iib-runbook.md). Keep legacy definitions on their original wave and direct-witness paths. New study changes require frozen-view and grant checks. Add tests for denial, delayed operations, recovery and independent analysis whenever changing an authority boundary.

Use `scripts/qualify-iib.sh runs/fresh-target` for complete local acceptance, with a fresh destination. Tests and fixture controls have no dependency on a private series directory, model service or tracing project. Keep the source revisions for previously recorded runs available. Never recompute live results from a fresh sample to make an assertion pass.

## Phase II-C.0

The series closed after 639 attempts. Its limited authorization for stock Mac inference and live tracing has ended. Keep all earlier database and delivery journals intact. New experiments require their own authorization, manifest, clocks, quota ledger and delivery journal. Use [the protocol](docs/research/phase-iic0.md), [history contract](docs/architecture/calibration.md) and [scoring rules](docs/research/phase-iic0-scoring.md). Keep cold starts, memory access and scientific views explicit. Preserve the distinction between a fully charged interruption, a reported response, successful staging, policy settlement and actual scientific support.

Run `scripts/qualify-iic0.sh runs/fresh-check` for the full offline build and regression gate. Check the compact release with `scripts/verify-iic0.sh`. Use the private [operator procedure](docs/research/phase-iic0-runbook.md) only where the protected evidence exists. Do not release prompts, model or tool text, raw research jobs, credentials, large logs or databases. No release or fixture check needs an inference socket or live Langfuse keys.

## Phase II-C.0-E

The separate screening ledger closed after 172 generation attempts. Its authorization for Mac inference and tracing ended at closure. Do not start a new series, resume a world, reuse the outbox or publish externally without explicit authorization. The [report](docs/qualification/model-screening.md), [ADR 007](docs/adr/007-screening.md), [profiles](deploy/mac/screen/README.md) and [verification guide](docs/qualification/data/model-screening/README.md) distinguish measurements from commitment and filing. Keep stock and alternative checkpoint identities separate. Preserve the initial alias blinding, actual serialized-body pricing, original certificates, timing failures and distinct reported and charged totals.

Run `python3 experiments/screen/verify.py` and `scripts/verify-iic0.sh` for compact checks. The full offline acceptance remains `scripts/qualify-iic0.sh runs/fresh-check` with a new target. The exercise of prior synthetic sandbox jobs needs the protected records and a working kernel. Never expose the source tree, operator manifests, credentials, provider sockets or the analyst solver to a subject.

The [Inkling IQ4_NL follow-up](docs/qualification/inkling-iq4.md) is closed separately after 24 requests. Preserve both versions, the individual journals and the original timeout evidence. Check it with `python3 experiments/screen/verify.py --inkling-iq4`. No permission to rerun or publish follows from the recorded operator procedure.

The separate [recommended Inkling sampler run](docs/qualification/inkling-recommended.md) closed after 27 calls. Use `python3 experiments/screen/inkling_pair.py --check` for offline verification. Preserve its distinct manifest and journal, the earlier matched pair and all cutoff outcomes. Zero top-k is enabled only for explicit Inkling configurations. No further inference or trace delivery is authorized by the completed pair.

## II-C.0-E.1

The [Inkling allowance diagnostic](docs/qualification/inkling-budget.md) is closed at ten calls. Preserve the archived worker, v5 ledger and separate delivery journal. The later timer change was qualified offline. No new inference, live export, execution of rejected code or publication follows from this record. Use `python3 experiments/screen/verify_inkling_budget.py` for compact checks. [Protected reconstruction](docs/qualification/data/inkling-budget/README.md) replays committed synthetic computations and verifies the evidence without contacting a provider.

## II-C.0-E.2

The [Swift Inkling panel](docs/qualification/swift-inkling.md) closed after 89 calls. Keep its v6 ledger, outbox and all earlier series sealed. The [verification guide](docs/qualification/data/swift-inkling/README.md) describes the distinction between historical and new grants. Preserve the stage, prospective alias and per-device semantics. Do not score a program, repeated table or unexposed receipt as a supported filing. Use `python3 experiments/screen/verify_swift_inkling.py` for content-free checks. There is no permission to run further inference or repeat live delivery under this campaign.
