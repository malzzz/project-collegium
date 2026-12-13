# Handoff

## Current state

Phase II-C.0 is in progress locally from published II-B at `271cd8d`. See [the new protocol](docs/research/phase-iic0.md). Separate Mac Pro stock inference and RTX controls are authorized for this campaign only. Use fresh runs/phase-iic0 ledgers.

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

## II-C.0 investigation in progress

The new campaign lives under runs/phase-iic0 only. The old series are sealed. See [the calibration contract](docs/architecture/calibration.md) and [the scoring rules](docs/research/phase-iic0-scoring.md). SSH for the Mac is malzzz@macpro. The installed engine directory is /Users/malzzz/macpro-llama/v1.1.1-tosh. Use the separate [stock launcher](deploy/mac/serve.sh) and [manifest](deploy/mac/manifest.json). The layer-split process in ~/collegium-c0-deep has been stopped. The four replicas in ~/collegium-c0-mac run under dedicated SSH sessions during qualification. Keep the SSH operator and both ends of the private socket outside Pi and scientific workers. Preserve the earlier RTX user unit.


Direct controls used 54 attempts including one intentionally interrupted stream and one context refusal. All 52 reports matched admission. The field trajectory, entries 55–59, demonstrated a repaired citation. Subsequent wheel trials use the stable_system version at ef410da. Keep the generator in experiments/iic0/treatments.py separate from experiments/design.py. See the [operator guide](docs/research/phase-iic0-runbook.md). The full-path assay is an optional analyst diagnostic and never replaces the original grades.

At the first world, the two higher efforts filed all 16 transitions. Low filed none but its printed candidate counts were independently correct. This does not establish a ranking. See the [case checks](docs/qualification/data/phase-iic0/cases.json). During first-world xhigh execution one operator loss interrupted grant 94. The full charge remained and that pending slot was released only after the deadline and idle checks. The verified recovery and R1 sensitivity branch both filed 16 edges with a common history through sequence 300. The telemetry deduplication check counted only 102 unique generations through R1. Use the [operator guide](docs/research/phase-iic0-runbook.md), including its transient systemd launcher, for any authorized continuation.

The primary pilot and both low-316 controls are complete. Retain [the provider measurements](docs/qualification/phase-iic0-provider.md) and [the pilot comparison](docs/qualification/phase-iic0-pilot.md). Entry 193 onwards uses the adapter with explicit handling for reasoning-only stops at 7de43ff. No ledger adjustment accompanied that change. For the original technical stop on 660061 xhigh keep the missing turn-twelve endpoint distinct from R2. E1, E2, I1 and I2 are supplementary. D is complete. S1, S2, matched history and social controls use the exact definitions in [extended.py](experiments/iic0/extended.py). Preserve the operational worker build, blind scoring and live-readback journal. See [the design](docs/research/phase-iic0.md) for prospective gates.

Through D, 291 attempts and 7,133 acknowledged observations reconcile. The original sustained subject was verified at turn 24 and forked into the six prospective memory treatments before resuming. The pre-treatment state, event head and branch order are in runs/phase-iic0/research/memo.cuts. Only a member with the real base and all prior meters may continue that history. Do not start another copy. The main subjects still use the 7de43ff adapter. The optional I3 build at 4dffece has a different executable and worker and passed the earlier acceptance. Its enum should only be active for the two declared arms.


The two held-out subjects have reached 48 and 64 turns. See [the sustained findings](docs/qualification/phase-iic0-sustained.md), [the matched cut and readouts](docs/qualification/phase-iic0-history.md) and [the first community](docs/qualification/phase-iic0-community.md). At entry 540 live readback matched 13,173 observations. During the ongoing C2 community keep the four original single-slot services and same delivery journal. All subsequent generation is conditional on the gates in the protocol. Use the dedicated 4dffece build only for I3. R3 and K use the main worker again and leave the six-turn M4 observation unchanged. The script for late engineering acceptance is scripts/qualify-iic0.sh. The numeric and private checks for the completed evidence are in scripts/verify-iic0.sh.
