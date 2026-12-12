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

Work only from the [new protocol](docs/research/phase-iic0.md), [history contract](docs/architecture/calibration.md) and [scoring rules](docs/research/phase-iic0-scoring.md). II-C.0 alone authorizes its separate Mac Pro deployment with hash-matched stock weights and the existing reference host. No stock experiment uses the default checkpoint in the installed Mac serve.sh. Keep each process on a private Unix socket. Preserve the v3 ledger and separate delivery journal. Do not run trained inference or tracing during ordinary regression tests. A new research treatment must have explicit budget, cold-start and history semantics. Do not upload private text or scripts, replace grants with Pi continuations or change a certificate in response to a trained result.
