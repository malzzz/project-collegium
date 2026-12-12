# II-B operator guide

## Inspect the completed qualification

The trained series is closed at 132 unique submissions. Use the original ignored data tree on the development workstation. A fresh clone has the generators, fixtures, report and compact summaries. No raw messages, scripts written by the subjects, credentials or model weights are checked in.

```sh
umask 077
export COLLEGIUM_ROOT="$PWD"
TARGET=$(cargo metadata --format-version 1 --no-deps | python3 -c 'import json,sys; print(json.load(sys.stdin)["target_directory"])')
export COLLEGIUM_BIN="$TARGET/release/collegium"
B=$COLLEGIUM_BIN
R=runs/phase-iib
L="$R/phase.sqlite"
"$B" --db "$L" phase-status
"$B" --db "$R/research/q7.sqlite" checkpoints
"$B" --db "$R/research/q8.sqlite" trace m00000001
"$B" --db "$R/research/q9-o3-s1.sqlite" inspect usage
"$B" --db "$R/research/q10-withheld.sqlite" evaluate
python3 experiments/iib/analysis.py "$R/research/q10-control.sqlite"
python3 experiments/iib/analysis.py "$R/research/q10-control.sqlite" --graph > "$R/reader-graph.json"
python3 experiments/iib/verify_series.py "$R" --check docs/qualification/data/phase-iib
```

The last command requires the original private records and re-executes the controlled Q8 computation in its sandbox. It does not call inference or tracing. It checks the full delivery journal against the archived strict readback. The --graphs option accepts a fresh private directory for machine-readable per-institution edge lists. Existing exports on the original workstation are under runs/phase-iib/ordered-graphs. Use the graph digest to check deterministic citation order. The earlier scratch graphs predate the ordering fix.

Every edge carries an event sequence and hash. IDs like q3 or m00000001 are local to the file. Compare branches using the shared event hashes and marker sequence, and retain the graph namespace and branch head on import. Use the message.exposed request digest to locate the precise private model request. A cited artifact and an input to a computation are different relations. A submission denied as a whole is represented as uncommitted.

For live readback use the existing protected project-only CLI configuration from [the tracing guide](../architecture/tracing.md). Only the isolated sidecar loads tracing keys. Use the original journal even on retry. The local tool installed for this series is under .lab/iia/cli. The argument below points at that CLI, never the prior series database.

```sh
python3 scripts/otel/sidecar.py check "$R"/q6/*.sqlite "$R"/research/*.sqlite --phase "$L"
python3 scripts/otel/sidecar.py reconcile "$R"/q6/*.sqlite "$R"/research/*.sqlite \
    --phase "$L" --strict-sessions --cli .lab/iia/cli/node_modules/.bin/langfuse \
    --outbox "$R/delivery.sqlite"
```

The first command is offline. The second queries the authorized self-hosted project and updates receipt states. Only push ingests new observations. The service is not needed for analysis. Never copy the phase ledger into a worker or a new fork. A consistent private backup needs the phase DB, per-experiment databases, delivery journal, definitions, timing receipts, drain receipts and verification directory. Use SQLite's backup interface for active databases. Keep the older II-A ledger closed.

## Offline acceptance

Run on Ubuntu 24.04 amd64 with [the II-A scientific dependencies](../architecture/computation.md), Bubblewrap namespaces, Node 22.19+, npm and Rust 1.95. From the root, with a new destination, run

```sh
scripts/qualify-iib.sh runs/new-offline-check
```

This runs locked builds, Pi probes, all tests, legacy discovery and branch controls, load experiments, both matched seeds, the wheel controls and independent comparison. It also recomputes the service-time simulation, runs the organization and fault matrix, exercises the false-claim intervention and produces local analysis files. Benchmark subjects are deterministic. The timing tests use disposable loopback servers with synthetic usage. Timing, asynchronous order, number of due managerial grants and exposure opportunities can vary.

For a smaller fixture experiment the generator can be used directly.

```sh
mkdir -p runs/demo
PYTHONPATH=experiments/iib python3 - <<'PY' > runs/demo/study.json
from institutions import config
import json
print(json.dumps(config("O4","S3"),indent=2))
PY
"$B" --db runs/demo/study.sqlite create runs/demo/study.json
"$B" --db runs/demo/study.sqlite run --rounds 2
"$B" --db runs/demo/study.sqlite drain
"$B" --db runs/demo/study.sqlite branch runs/demo/repeat.sqlite --sample 2
"$B" --db runs/demo/repeat.sqlite resume
"$B" --db runs/demo/repeat.sqlite verify
python3 experiments/iib/analysis.py runs/demo/repeat.sqlite
```

## Configuration

Definitions with no study key keep the original wave path. The [generator](../../experiments/iib/institutions.py) chooses the roster and other settings. The organization label itself does not rewrite a roster. Replace individual instructions, profiles, group membership, channel, privileges, model keys or schedules explicitly. For example, a fixture can use this study fragment with corresponding IDs and budget in its top-level configuration.

```json
{
  "stage": "diagnostic",
  "organization": "O3",
  "schedule": "S2",
  "allowances": {
    "roles": {"manager": 2048, "researcher": 1536},
    "agents": {"r0": 2048},
    "recovery": "expand",
    "maximum": 4096,
    "recommendations": true
  },
  "rules": {
    "cadence": {"chair": "requested", "eastlead": {"periodic": {"every": 6}}, "westlead": "event"},
    "fanout": 4,
    "total_routes": 36,
    "request_only": true,
    "wake_on": ["request", "review_request"],
    "wakes_per_agent": 2,
    "social_actions": 4,
    "social_capacity": 3,
    "circles": 2
  }
}
```

Use at most 8,192 input tokens in a 12,288-position deployment for this 4,096 maximum. The default fixture matrix uses a different cap. An agent override beats a role override, followed by the model default. Set limits.retries to a positive bound for retry or expand. The allowance tool requires both an explicit profile permission and recommendations enabled. A requested increase is conditional on the future grant. Do not confuse the completion maximum with the separately configured thinking budget.

The optional rules.edges field is a list of directed [sender,recipient] pairs. It replaces implicit direct links outside isolation, filtering fanout, social contacts, exchange and shared memory. Channel selection still gates exchange support. Direction and transfer authority remain tied to reporting relationships. Rule defaults do not alter existing experiments. Notification triggers do not authorize exposure. Request-only storage requires an attend or search tool for active retrieval. A request-only recipient can choose to do nothing.

Use relate with action form, then propose with a circle ID after receiving its creation receipt. Accept or decline by exposed invitation message ID. Use send to circle:g1 for an authorized circle, and leave to exit. A recommendation is an informal communication only. A management priority is a bounded preference for the next admission. Protected funding requires positive exploration cadence. Eligible service, resources, researchers' choices and verified outcomes are measured separately.

## How the trained pilots were executed

This is the record of a closed qualification. Repeating it would spend new model grants and would need separate authorization and a fresh, private series directory. The scripts never infer implicitly from ordinary tests. The series driver requires a directory named phase-iib, an existing version-2 ledger, a private socket, the explicit --live flag and the matching manifest. Do not substitute a II-A ledger or the original closed II-B ledger.

For a separately authorized replication, use [the server instructions](../../deploy/qwen4/README.md). The remote user command is `ssh mallory@mallory-dev-1 'systemctl --user start collegium-qwen4'`. Check existing workloads first. Run deploy/qwen4/connect.sh with COLLEGIUM_SOCKET set to a fresh path in a private directory. Export the same socket path in the operator terminal. Health and rendering use the Unix socket exclusively. Close the foreground forward after use. No API key belongs in any worker, prompt or model configuration.

The original series used the following sequence, with review of every stage before escalation. R stands for a fresh authorized series path, L for its phase.sqlite, and B for the intended release binary. Treat the shell block as a protocol reference. No stage is a request to repeat the existing campaign.

```sh
"$B" --db "$L" phase-init deploy/qwen4/manifest.json --ii-b
"$B" --db "$L" phase-status
python3 experiments/iib/q6.py "$R" prepare --live
for arm in small medium large ordinary expanded; do
    python3 experiments/iib/q6.py "$R" "$arm" --live
done
python3 experiments/iib/q6_report.py "$R"
python3 experiments/iib/pilots.py "$R" q7 --live
python3 experiments/iib/pilots.py "$R" q8 --live
```

The replication and computation follow-ups were responses to specific Q8 failures. They used the q8-replication and q8-compute selectors. The organizational cells used o1-s0, o1-s1, o3-s1, o3-s0 in that order. Q10, selected with q10, creates all four branches before running any. It reads the original Q8 drain receipt and verifies a unique publication and intact parent. Q11 uses q11. The prospective D1 script is deliberately tied to a particular historical state and requires its own --live opt-in. A new trajectory can diverge or fail these checks. Do not silently select a new favorable boundary.

Only the operator's explicit `branch CHILD --at SEQ --stage diagnostic --typed-evidence` or an initially opted-in study enables typed supplementary references. An alternative allowance policy can be selected at a quiescent cut using --allowances FILE with a JSON Allowances object. Existing pending increases cannot be silently superseded. The new treatment is recorded in the child after the common prefix. Branch samples label continuations and never alter the server seed.

Review the per-stage ceiling and actual charges via phase-status before each escalation. The private meter has one entry per generation and includes failed attempts. Check all successful and denied actions. A series_limit response is a stopping condition. A stale grant may require [phase recovery](../architecture/recovery.md). Delivery may be captured out of process with the same paths as reconcile and the push action. Batch retry and reconciliation are governed by the existing local delivery journal. Only use the dedicated, approved project. The phase's render-only procedure used `experiments/iib/render_audit.py "$R" --authorize-render` through Python while the model deployment was still connected. The program has no completion endpoint.

## Interpreting metrics

Counts in trajectories.json describe the entire institution at each head except fields prefixed segment_, which isolate the continuation. For population comparisons use the reported active intervals, actual token expenditure and conditions. For campaign spend always deduplicate by the original phase entry and event hash. Do not sum the total-spend column of a family of branches. Corrected statements, true guesses, useful exclusions and repeated citations are separate measures. Use NULL when no ratio or latency can be defined. Interpreting a subject’s explanation still requires a separate check.
