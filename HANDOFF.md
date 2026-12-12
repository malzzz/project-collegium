# Handoff

## Phase II-B in progress

Local branch phase-ii-b based on published phase-ii-a at b97a720. Read ADRs 004 and 005, docs/research/phase-iib.md and the journal. Only runs/phase-iib may contain the new live campaign ledger and delivery journal. Do not reopen II-A ledger. The private user service is running. No inference in M0. The Phase II-B ledger has been initialized. Q6 is complete at 20 attempts. The remaining work is M2–M6. Do not repeat Q6. The forward is private at .lab/iib/q4.sock, process ID in .lab/iib/forward.pid. The sidecar uses the existing isolated CLI and runs/phase-iib/delivery.sqlite. Use phase-status and preserve all historical admissions. Do not re-initialize.


## Current state

Development is on the local branch `phase-ii-a` based on `main` at `5644b74`. The phase-ii-a branch was pushed after the report. Read [the report](docs/qualification/phase-iia.md), [journal](docs/engineering-journal.md), [ADR 003](docs/adr/003-model-grants.md) and [roadmap](ROADMAP.md). The clean tested source is `36e6bf9`. The trained runs preceded the last slot-recovery fix. Actual worker and binary hashes are attached to [each run](docs/qualification/data/phase-iia/experiments.json).

**Trained inference is closed at 109 attempts.** Do not start another series, continue these runs or regenerate the phase ledger. The user authorized only the assigned RTX 3090 on mallory-dev-1, synthetic subjects, the dedicated collegium Langfuse project and a bounded qualification. The Mac Pro was excluded. The dedicated user unit remains running on a private socket, disabled at boot. Temporary SSH forwards are closed. Inspect, stop and reproduce via [the deployment guide](deploy/qwen4/README.md). This service holds about 23 GiB of GPU memory while idle.

## Original workstation

* `runs/phase-iia/phase.sqlite` holds the private shared ledger, raw requests and replies. `delivery.sqlite` is the separate acknowledgement journal. Both are ignored and owner-only. Never re-export with a fresh journal.
* `runs/phase-iia/q0`, `research`, `performance`, `wheel-controls` and `verification` retain original synthetic data, scripts, responses, event streams, sampler data and readback summaries. The Q3 pre-exposure checkpoint is sequence 78. The four q5 branches are standalone histories. Prefixes are duplicates for analysis.
* `runs/phase-i` retains twenty baseline databases. `.lab/iia/accept-2` is the second isolated clean build and its private results. Reproduction does not require those scratch build files. Preserve raw data if moving the workstation. Use private SQLite backups with consistent run, phase and delivery state.
* The operator-supplied ignored .env was restricted to 0600. Only the opt-in tracing sidecar reads it. No credentials or weights belong in Git. The approved CLI was pinned separately under .lab/iia/cli.

## Validation

Development assumes Ubuntu 24.04 x86-64, working Bubblewrap namespaces, the [system math packages](docs/architecture/computation.md), Node 22.19+, npm, Rust 1.95 and Python 3.10+. Use a private filesystem and fresh destinations.

```sh
umask 077
npm ci --ignore-scripts --no-audit --no-fund
PI_OFFLINE=1 npm run probe
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked
cargo build --locked
cargo build --release --locked
export COLLEGIUM_ROOT="$PWD"
TARGET=$(cargo metadata --format-version 1 --no-deps | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
export COLLEGIUM_BIN="$TARGET/release/collegium"
"$COLLEGIUM_BIN" doctor
python3 -W always::ResourceWarning -m unittest discover -s tests -v
```

For the complete fixture suite, use `scripts/qualify-iia.sh runs/new-acceptance`. The final clean run passed 3 Pi probes, 16 Rust tests, 52 integration tests and all stable Phase I comparison fields. See [the research runbook](docs/research/phase-iia-runbook.md) for private offline evidence verification, separate optional render checks, the original experiment recipes and live trace inspection. The local evidence command reruns the two archived scientific scripts in their restricted environment. It uses no inference.

## Operational boundaries

One writer owns each active institution. Keep the original shared phase ledger on every measured call. See [interruption handling](docs/architecture/recovery.md) and [live tracing](docs/architecture/tracing.md). A phase recovery can close expired reservations only on a verified idle server. It never returns uncertain charges. A process exit or a terminal status alone cannot establish a scientific result. Review failed agents, tool denials, available evidence and independent scores.

The original [Phase I report](docs/qualification/phase-i.md), [architecture](docs/architecture/institution.md), [runtime decision](docs/adr/001-runtime.md) and [bilinear protocol](docs/research/discovery.md) remain the fixture baseline. Do not infer model capability from fixture controls or statistical significance from a single trained institution.

## II-B progress

Q6 complete using the ebdebe0 clean binary. 20 attempts, 602 unique verified live observations. M2–M3 implemented including experiment-level recovery and versioned circles. Use the dedicated credential-free Unix forward and II-B ledger only. The snapshots in runs/phase-iib/q6 are closed, and the fixture matrix and error controls live under runs/phase-iib/{matrix,errors}. Proceed to M4 before additional live pilots. Preserve the original phase-ii-a user unit. See docs/research/phase-iib.md for ceilings.

Q7 and all three Q8 trajectories are complete at 44 aggregate attempts. Q9 is underway under runs/phase-iib/research. Inspect timing receipts and current ledger, do not recreate files. M5 uses the 6da87f1 binary. Recheck /data/cargo-target/release/collegium and dist/worker.js against .lab/iib/runtime copies. Keep version and settings matched through Q10. Do not change the original Q8 parent. See experiments/iib/pilots.py. Strict checks use scripts/otel/sidecar.py with the II-B ledger, not the earlier series. No push authorized.

**II-B INFERENCE CLOSED at 132 attempts including the single diagnostic.** No new trained requests. The SSH forward has been closed. Local evidence is in runs/phase-iib. The final strict readback and render audit are stored in verification. M6 remaining tasks are independent reconstruction, final code review, clean fixture acceptance, documentation and a local commit. Do not reopen the campaign. The II-A ledger is outside scope.
