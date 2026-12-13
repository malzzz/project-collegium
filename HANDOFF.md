# Project Collegium handoff

## II-C.0-E model screening

New work on `phase-ii-c0-model-screening` starts at published II-C.0 `0fcb812`. See the [predeclared plan](docs/research/model-screening.md). Use only the new protected `runs/screen` tree. Never restart the clock, reset quotas or reuse a prior phase or telemetry ledger. The data collection clock started on 2026-12-13 at 11:50:10 UTC. The absolute model-campaign boundary is 14:50:10 UTC. The sole new ledger is runs/screen/phase.sqlite and the private outbox is runs/screen/delivery.sqlite. Runtime b55dc89 with binary and worker SHA-256 in runs/screen/planned/lock.json. Start with phase-status on that ledger, the existing operator logs, and loads/*/plan.json. A marked cohort directory is never a fresh job. Never send a grant to an endpoint other than its pinned profile. Primary1 began with stock, Swift, ThinkingCap and Inkling. Each passed the direct cutoff and two Pi opportunities. Initial strict Langfuse readback agreed on all 200 compatibility observations. The first cohort terminated, including exclusive recovery of Inkling entry 20 with the full charge. All four initial workers exited. The second cohort (LeanQwen and Deckard) launched from e184083. Their compatibility checks passed. When the second group is fully released, use the guarded pair command for the still-unstarted Inkling 660041. No further live controls, no replacement for 660047. Record the gate denial, release workers and seal the ledger. See the journal for the stopping rule.

## Closed Phase II-C.0

Phase II-C.0 is complete locally on `phase-ii-c0` from published II-B `271cd8d`. This phase was subsequently pushed to its private branch. Start with [the final report](docs/qualification/phase-iic0.md), [evidence index](docs/qualification/data/phase-iic0/README.md), [protocol](docs/research/phase-iic0.md), [operator guide](docs/research/phase-iic0-runbook.md) and [history contract](docs/architecture/calibration.md).

**All trained-model series are closed.** II-C.0 was sealed at 639 generation reservations, zero pending and zero overshoot. The 636 usable reports matched preflight. The dedicated Langfuse project returned 15,961 unique observations with exact reported usage. Preserve the ledger, delivery receipts, private evidence and original hashes. Do not rerun a trained suffix, create a replacement ledger, resend prior observations or start services under the completed campaign.

### Inspect or verify

From the root, open [the reader](docs/qualification/data/phase-iic0/trajectories.html) locally or run `scripts/verify-iic0.sh` with no arguments. For a clean fixture gate on Linux with the [scientific dependencies](docs/architecture/computation.md), choose an unused directory.

```sh
umask 077
scripts/qualify-iic0.sh runs/new-fixtures
# With the private evidence on this workstation only
export PYTHONPATH="$PWD/runs/new-fixtures/analyst"
scripts/verify-iic0.sh "$PWD/runs/phase-iic0"
```

The latter check reruns synthetic scripts and verifies the original delivery journal offline. It requires the original data and working isolation. Do not copy the private tree into a research workspace. On this workstation the new campaign is entirely under runs/phase-iic0. The phase.sqlite file is the cross-host meter. delivery.sqlite is its separate outbox. Under research there are 47 institutional histories including branches, and verification/strict.json holds the final API receipt. Private server counters, effective renders and operator logs live beside them. Receipt 94 has unknown usage and remains fully charged. One replay prints a Python set in unstable order. The byte-level mismatch remains in the compact report. Its semantic failure was independently reproduced.

### Deployment at handoff

There is no active Collegium server or SSH forward on the Mac. The temporary split worker and four replica processes were stopped after idle checks and released GPU memory. Use `ssh malzzz@macpro` for authorized inspection. The patched installation is in /Users/malzzz/macpro-llama/v1.1.1-tosh and the stock shard pair is in /Users/malzzz/models. The installed serve.sh selects a different model by default. For any separately approved deployment follow [the stock launcher and shutdown procedure](deploy/mac/README.md) with fresh private paths. Retain the historical logs in ~/collegium-c0-deep and ~/collegium-c0-mac. The RTX user unit remained healthy and active, with its original startup and service instructions below.

### Research handoff

* [Individual calibration](docs/qualification/phase-iic0-pilot.md) retained the technically censored sixth-turn result and the separate R2 continuation. Do not pool those endpoints.
* [Sustained work](docs/qualification/phase-iic0-sustained.md) reached 48 and 64 opportunities, including novel forward tests and a 31-response stretch with the same reasoning field. Both devices were already covered by ten turns.
* [History comparisons](docs/qualification/phase-iic0-history.md) start from S1 sequence 772. M4's later R3 is a further dependent branch. P and K are detached metered observations. They cannot add results to a researcher's state.
* [Community cases](docs/qualification/phase-iic0-community.md) distinguish voluntary contact, explicit encouragement, unsupported true filings and later corrections. No formal coalition or cross-author evidence citation emerged. C2 includes one terminated participant.
* The [runtime registry](docs/qualification/data/phase-iic0/provenance.json) distinguishes the original 1.95.0 executables, the adapter repair, the isolated I3 schema and the later clean verification build. The principal release checks used the source at d5129fd and the compact evidence at b3c4820. The working tree can rebuild to a different binary digest because the manifest directory is embedded.

## Closed Phase II-B baseline

II-B was published after the original report. [Phase II-B report](docs/qualification/phase-iib.md) · [Protocol](docs/research/phase-iib.md) · [Operator and analysis guide](docs/research/phase-iib-runbook.md) · [Journal](docs/engineering-journal.md) · [Roadmap](ROADMAP.md).

**The II-B model campaign is closed after 132 unique attempts.** All 132 usable reports matched admission and the independent service counter deltas. Inclusive totals are 331,146 input and 69,142 completion tokens. The dedicated Langfuse destination returned 3,224 unique observations and 132 generations across 282 traces. Keep live work closed. The earlier II-A campaign remains closed separately at 109 attempts. Never open or reset that ledger for a new study.

The operator should understand the negative results. The deliberately bounded Q9 wheel cells yielded no supported transitions. Q8 proved actual computational use of a peer artifact, but the original mixed citation was denied. D1 was a single prospective branch. It submitted the correct peer-supported result with only raw trajectories. The relaxed supplementary reference path was demonstrated by fixtures. The social pilot produced no affiliations. Do not report these observations as statistical treatment effects.

## Phase II-B deployment

Use only the designated RTX 3090 on **mallory-dev-1**. Its user service remains running and disabled at boot. The temporary forward is closed. Service control uses the existing account, without sudo.

```sh
ssh mallory@mallory-dev-1
systemctl --user status collegium-qwen4 --no-pager
# If stopped and authorized, after checking GPU occupancy
systemctl --user start collegium-qwen4
curl -fsS --unix-socket "$XDG_RUNTIME_DIR/collegium-qwen4/server.sock" http://localhost/health
```

For an authorized operator session, from the local checkout use a fresh private path and leave the forward in the foreground.

```sh
umask 077
mkdir -p runs/transport
export COLLEGIUM_SOCKET="$PWD/runs/transport/qwen4.sock"
deploy/qwen4/connect.sh
```

Use the same export in the second terminal. Close the forward with Ctrl-C. The [deployment guide](deploy/qwen4/README.md) includes shutdown and reproduction commands. Stock Unsloth UD-Q4_K_M GGUF, pinned llama.cpp, four 12,288-position slots. Weights remain under /bulk/shared/models. No Mac Pro, CLEF or unrelated service work. Credentials remain in the owner-only ignored .env and may only be read by the dedicated tracing sidecar.

## Evidence on the original workstation

* `runs/phase-iib/phase.sqlite` is the sole private II-B calibration and research ledger. Its stage ceilings are in [the protocol](docs/research/phase-iib.md). `runs/phase-iib/delivery.sqlite` holds the corresponding delivery receipts. Do not duplicate uploads with an empty journal.
* `runs/phase-iib/{q6,research}` stores 20 histories. The shared Q6 parent ends at 107. Q7 drained at 91. Q10 copied the original Q8 drain at 75. D1 copied Q8-compute at 130. Use event hashes to deduplicate shared history. Keep the definitions, timing files, drain receipts and verification directory together. Use SQLite backups for live stores.
* `runs/phase-iib/ordered-graphs` contains private ordered research graphs. Use the analysis command in the runbook to regenerate one. Earlier scratch graphs may have different citation ordering. The [compact data directory](docs/qualification/data/phase-iib/) is the Git-safe evidence. Old reference data stay in runs/phase-i and runs/phase-iia.
* The full clean acceptance at `606fca8` passed three upstream probes, 19 Rust tests, 87 CLI and integration tests, historical comparisons, the error control, 13 organizational fixtures and 14 stress cases. Rebuilt telemetry fingerprints and independently verified every live history with the clean executable. The original clean build is in ignored .lab/iib/accept-2. Prior build and model digests are in [provenance](docs/qualification/data/phase-iib/provenance.json). Q6 used ebdebe0, Q7–Q11 used 6da87f1 and D1 used e282fc0. No later reliability changes were exercised with new inference.

## Validation

Linux amd64 with the [scientific dependencies](docs/architecture/computation.md), working Bubblewrap namespaces, Rust 1.95, Node 22.19+, npm and Python 3.10+. The original workstation's Cargo target can be outside the checkout.

```sh
umask 077
scripts/qualify-iib.sh runs/new-check
export COLLEGIUM_ROOT="$PWD"
TARGET=$(cargo metadata --format-version 1 --no-deps | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
export COLLEGIUM_BIN="$TARGET/release/collegium"
"$COLLEGIUM_BIN" doctor
# Only with the private II-B evidence tree
python3 experiments/iib/verify_series.py runs/phase-iib --check docs/qualification/data/phase-iib
```

The evidence verifier reruns the recorded Q8 computation in the sandbox. No model or tracing endpoint is used. The new [causal contract](docs/adr/005-causal-scheduling.md) and [scheduler guide](docs/architecture/asynchronous.md) supplement the original [runtime](docs/adr/001-runtime.md), [ownership](docs/adr/002-ownership.md), [recovery](docs/architecture/recovery.md), [measured admission](docs/architecture/provider.md) and [tracing](docs/architecture/tracing.md) contracts. Keep [Phase I](docs/qualification/phase-i.md) and [Phase II-A](docs/qualification/phase-iia.md) reproducible.
