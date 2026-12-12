# Running and auditing Phase II-A

## Existing evidence

The original model qualification is **closed**. The designated deployment remains available as a manually started user unit. The repository contains small counters, hashes and declarative generators, with private SQLite histories and raw samples retained outside Git. On the development checkout use

```sh
umask 077
export COLLEGIUM_ROOT="$PWD"
TARGET=$(cargo metadata --format-version=1 --no-deps | python3 -c 'import json,sys; print(json.load(sys.stdin)["target_directory"])')
export COLLEGIUM_BIN="$TARGET/release/collegium"
B=$COLLEGIUM_BIN
R=runs/phase-iia
L="$R/phase.sqlite"
"$B" --db "$L" phase-status
"$B" --db "$R/research/q4.sqlite" inspect usage
"$B" --db "$R/research/q4.sqlite" evaluate
"$B" --db "$R/research/q3.sqlite" trace m00000002
"$B" --db "$R/research/q5-withheld.sqlite" trace q5
python3 experiments/live/evidence.py "$R" --check docs/qualification/data/phase-iia
python3 experiments/live/waves.py "$R/research/q4.sqlite"
```

The evidence command independently verifies raw provider streams, event digests, controls, scientific scores, reservation high-water marks, phase IDs and the delivery journal against the saved strict API readback. It re-executes the recorded inverse and wheel scripts in isolation. It needs the private data tree and the same science runtime. No deployment or credentials are needed. See [the results](../qualification/phase-iia.md). For a checkout without raw data, use `scripts/qualify-iia.sh runs/new-check` for a fresh local fixture acceptance. That script builds from lock files, exercises the real SDK, runs the complete Phase I script and matched-grant extensions, and checks the reference fields. It makes no model or tracing calls.

To check the authorized self-hosted observations, use the project-specific CLI setup from [tracing](../architecture/tracing.md). The shell glob below includes the Q3 parent and every child. Quote each directory and leave only the glob unquoted.

```sh
python3 scripts/otel/sidecar.py reconcile "$R"/q0/{pi,kernel}.sqlite "$R"/performance/latency-{1,2,4}.sqlite \
  "$R"/research/*.sqlite --phase "$L" --direct --strict-sessions \
  --cli .lab/lf/node_modules/.bin/langfuse --outbox "$R/delivery.sqlite"
```

Check needs neither credential file nor CLI. Push is a distinct live operation. For each original capture the exporter was run in order on direct tests, Q0, Q1–Q4, forks, performance and the pilot. The controlled acknowledgement test used --lose-first-ack only on the first direct batch, followed by another push and readback before research export. One follow invocation used seven two-second cycles while Q4 was active. The final strict readback used all databases together. Retain the same delivery journal. Avoid replaying private data to any new destination.

## Reproduction protocol for a separately authorized series

The following steps incur model work. Do not run them against the completed series. They are provided to reproduce the procedure under a new explicit budget. The runtime never selects a server from an agent prompt. Build the checkout first. Review [the deployment](../../deploy/qwen4/README.md), open the private forward and set COLLEGIUM_SOCKET in the operator terminal. Check health, free capacity, the manifest and service hashes. Use the environment variables B, COLLEGIUM_BIN and COLLEGIUM_ROOT from above. Each series has exactly one phase ledger. Preserve it across all CLI processes.

```sh
R=runs/authorized-series
mkdir -m700 "$R"
L="$R/phase.sqlite"
"$B" --db "$L" phase-init deploy/qwen4/manifest.json
python3 experiments/live/q0.py "$R/q0"
"$B" --db "$L" provider-probe "$R/q0/initial.json" --allow-loopback > "$R/q0/initial-result.json"
"$B" --db "$L" phase-status
```

Inspect the four controls before proceeding. Expect a correct non-streaming response, a reasoning channel, schema-constrained JSON and two independent call IDs. The model can fail even a simple arithmetic check. Stop on count drift, unexpected server behavior or usage excess. The corpus batch has an intentional oversize rejection and an interrupted stream. The input count and render endpoints do not generate completions.

```sh
"$B" --db "$L" provider-probe "$R/q0/corpus.json" --allow-loopback > "$R/q0/corpus-result.json"
python3 experiments/live/run.py "$R/q0" pi --live --ledger "$L" --rounds 1
python3 experiments/live/run.py "$R/q0" pi --live --ledger "$L" --resume
python3 experiments/live/run.py "$R/q0" kernel --live --ledger "$L"
```

Complete the live trace and controlled failure checks before escalating. Inspect every run summary and authorized receipts, including the failed_agents field, before entering the next stage. Definitions are stored beside the databases. The exact Q1–Q3 run commands were

```sh
python3 experiments/live/run.py "$R/research" q1 --live --ledger "$L" --rounds 2
python3 experiments/live/run.py "$R/research" q1 --live --ledger "$L" --resume
python3 experiments/live/run.py "$R/research" q2 --live --ledger "$L" --rounds 3
python3 experiments/live/run.py "$R/research" q2 --live --ledger "$L" --resume
python3 experiments/live/run.py "$R/research" q3 --live --ledger "$L" --rounds 2
python3 experiments/live/run.py "$R/research" q3 --live --ledger "$L" --resume
```

Run Q4 to independent verification or the hard horizon. During the original exercise the first four rounds sufficed. After opening one round, run two, then one. Read the actual evaluator before applying the stop. The following commands describe that trajectory. The last --rounds 0 settles the operator command without new inference.

```sh
python3 experiments/live/run.py "$R/research" q4 --live --ledger "$L" --rounds 1
python3 experiments/live/run.py "$R/research" q4 --live --ledger "$L" --resume --rounds 2
python3 experiments/live/run.py "$R/research" q4 --live --ledger "$L" --resume --rounds 1
"$B" --db "$R/research/q4.sqlite" evaluate
"$B" --db "$R/research/q4.sqlite" signal stop
python3 experiments/live/run.py "$R/research" q4 --live --ledger "$L" --resume --rounds 0
python3 experiments/live/branch.py "$R/research" --live --ledger "$L"
```

The branch procedure requires a unique pre-exposure peer message in Q3. It prepares the four siblings before dispatching any of them. If the trained run did something different, retain the negative result. Do not represent a newly selected message as the original intervention.

For resource measurements, start the host sampler in a separate terminal shortly before Q4 or the paired benchmark. The script is read from stdin. Use the same private local directory in both terminals.

```sh
mkdir -p "$R/verification"
ssh -T -o BatchMode=yes mallory@mallory-dev-1 '/usr/bin/python3 - 38' \
  <experiments/live/resources.py >"$R/verification/q4-1.samples"
# Run the following invocation just before the performance series
ssh -T -o BatchMode=yes mallory@mallory-dev-1 '/usr/bin/python3 - 145' \
  <experiments/live/resources.py >"$R/verification/performance.samples"
```

The sampler runs for a fixed duration. Confirm that host clocks are synchronized. The performance driver generates the direct requests from an offline first-wave preview and checks byte equality after the Pi run. The pilot follows the two-seed fixture wheel controls.

```sh
python3 experiments/live/performance.py "$R/performance" --live --ledger "$L" --slots 1
python3 experiments/live/performance.py "$R/performance" --live --ledger "$L" --slots 2 4
python3 experiments/hidden_wheel.py "$B" "$R/wheel-controls"
python3 experiments/live/run.py "$R/research" wheel --live --ledger "$L"
"$B" --db "$L" phase-status
curl -fsS --unix-socket "$COLLEGIUM_SOCKET" http://localhost/metrics >"$R/verification/final.metrics"
python3 experiments/live/render.py "$R" --authorize-render >"$R/verification/render.json"
```

The render replay is opt-in. It sends the stored private inputs back only to the authorized server, checks the template and tokenizer, and confirms unchanged generation counters. Close the SSH forward afterwards. The offline evidence verifier is specific to the archived qualification, including its deliberate faults, event order, files, timestamped exporter measurements and original outcomes. A new series may diverge. Preserve it in a different directory. Never overwrite the archived evidence to force a match.
