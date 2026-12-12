# Handoff

## Phase II-A in progress

Development is local on phase-ii-a. Read ADR 003 and the journal before any inference. Preserve the shared qualification ledger in ignored runs/phase-iia. Never restart budget counters at a branch. Only the designated RTX 3090 and the isolated collegium tracing project are authorized. Keep .env outside sandbox mounts, Git, logs and exports.

## Phase I state

Phase I baseline on main at 5644b74. M0–M6 implemented. The release code in db1c035 was rebuilt from git archive with new local dependency and target directories. The clean script passed SDK, RPC and Durable probes, Clippy, formatting, 9 Rust tests, 26 CLI integration tests, H0–H4, the reviewer control, a matched withholding experiment and two load profiles. All subjects were fixtures. Compact evidence belongs under docs/qualification/data. Generated private SQLite files stay ignored.

Read [the journal](docs/engineering-journal.md), [architecture](docs/architecture/institution.md), [recovery contract](docs/architecture/recovery.md) and [roadmap](ROADMAP.md). The CLI uses one local database per run. Maintain the same Pi version for controlled comparisons. The host Cargo target directory may be outside the checkout.

## Checks

```sh
npm ci --ignore-scripts --no-audit --no-fund
PI_OFFLINE=1 npm run probe
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked
cargo build --release --locked
TARGET=$(cargo metadata --format-version 1 --no-deps | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
export COLLEGIUM_BIN="$TARGET/release/collegium"
"$COLLEGIUM_BIN" doctor
python3 -W always::ResourceWarning -m unittest discover -s tests -v
```

For end-to-end checks use `scripts/qualify.sh runs/fresh --bench` with a fresh directory. Definitions are materialized by experiments/design.py. Resume with the run command on the original database. Inspect status and failed_agents. Never attach multiple writers to a database or assume that a completed CLI command means scientific completion.

## Phase I boundaries

No endpoint for trained-model inference was authorized. The optional loopback transport was tested against an owned HTTP fixture. Keep the provider gate, sandbox and credential-free defaults intact. No Langfuse service or systemd unit was activated. Model, memory, CLEF and production deployment work remains separately scoped.

## Local evidence

On the original workstation, ignored runs/phase-i contains 20 verified databases under discovery, branch, matched and matched-9191. For example use `"$COLLEGIUM_BIN" --db runs/phase-i/branch/withheld.sqlite trace m00000002`. These files are optional and are excluded from Git. For the additional equal-grant series use `python3 experiments/matched.py "$COLLEGIUM_BIN" runs/new-matched`. It is separate from the six-round acceptance script. See [the engineering report](docs/qualification/phase-i.md).

## II-A operator notes

The deployed user unit and private socket are described in [deploy/qwen4](deploy/qwen4/README.md). The original qualification ledger is runs/phase-iia/phase.sqlite. Inspect with `collegium --db runs/phase-iia/phase.sqlite phase-status`. Preserve this file across direct tests, runs and branches. A live invocation needs the configured socket, --phase and --allow-loopback. No implicit inference in design generators. Initial Q0 data are local to runs/phase-iia/q0.
