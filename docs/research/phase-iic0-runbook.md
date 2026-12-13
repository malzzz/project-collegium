# Scientific calibration · operator and analyst guide

The [protocol](phase-iic0.md), [scoring rules](phase-iic0-scoring.md), [context and pricing contract](../architecture/calibration.md) and [Mac operator guide](../../deploy/mac/README.md) define the experiment. The II-A, II-B and II-C.0 ledgers are closed. Keep all three sealed. Live operations below describe the historical procedure and require fresh authorization for any future study. Use the corresponding private evidence directories only when authorized. Never substitute a ledger on recovery. This guide separates reproducible fixture acceptance, local analysis and live operations.

## Offline verification

Use the repository's supported Linux amd64 environment with Rust, Node, Python, Bubblewrap and the [computation dependencies](../architecture/computation.md). Build with locked versions. No credentials, model socket or trained research database are necessary. Use a fresh path under ignored runs.

```sh
umask 077
scripts/qualify-iic0.sh runs/new-fixtures
```

This runs the original Pi probes, unit and CLI tests, earlier qualification scripts, clean comparison, synthetic reservation and history tests, new design previews and separate full-path controls. The last controls use an analyst-side Python wheel. The script can install that dependency just in its output directory. For an offline wheel cache set PIP_NO_INDEX=1 and PIP_FIND_LINKS to an absolute path containing the matching python-sat and six wheels. Rust and npm also need their build dependencies cached or available. No subject gets access to the analyst environment.

With the private series and a matching release executable, set up read-only analysis.

```sh
export COLLEGIUM_ROOT="$PWD"
target=$(cargo metadata --no-deps --format-version 1 | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
export COLLEGIUM_BIN="$target/release/collegium"
B="$COLLEGIUM_BIN"
R="$PWD/runs/phase-iic0"
L="$R/phase.sqlite"
"$B" --db "$R/research/field.sqlite" verify
"$B" --db "$R/research/field.sqlite" trace q3
"$B" --db "$R/research/field.sqlite" evaluate
"$B" --db "$R/research/w660041-low.sqlite" inspect usage
```

The trace command can show private material. Keep it local. The registry of original binaries, worker and dependency digests comes from the stored experiment provenance. A later executable must reproduce the earlier grant-view hashes. Never rerun a trained trajectory to replace negative or missing evidence.

The following analysis is local. No endpoints or API keys. The reproduction option deliberately reruns subject programs inside the same bounded synthetic computation sandbox, without model inference. The complete check requires the original delivery receipts, private template captures and readback evidence. For an interim report at an idle boundary, omit --final and run only the first command. Archive directories must be fresh.

```sh
python3 experiments/iic0/campaign.py "$R" --final --reproduce --private "$R/new-audit" --write "$R/new-tables"
python3 experiments/iic0/blocks.py "$R" "$R/new-tables"
python3 experiments/iic0/physical.py "$R" >"$R/new-physical.json"
# Run in the analyst environment used for check_paths.py
python3 experiments/iic0/paths.py "$R" --write "$R/new-paths"
```

Use --check instead of --write with a reference directory to compare exact bytes. blocks.py instead accepts --check after its two positional arguments. The availability assay uses labelled successful script outputs only in the supplemental comparison. No arbitrary program text becomes an approved statement. A reproduction mismatch counts as a finding to investigate. Wall time is from the original attempts. New verification latency is not attributed to subjects.

### File semantics

* trajectories.csv has one row per institution or branch. Cost and event counts refer to the new segment. Final supported and recoverable sets include ancestry. A shared historical prefix is recorded once by the external ledger.
* curves.csv is longitudinal. Each accepted or failed dispatched grant has a position in settlement order. The segment flag is zero for inherited rows. Never sum this table across branches. activity.csv and performance.csv contain unique attempts. A missing event count in an activity row denotes zero occurrences. Unreported token fields must remain unknown.
* edges.csv joins indexed research events to actors, publications, exposures, artifacts, filings and supported facts. Use run name and entry or local ticket, never a local ticket alone. The unabridged per-run graph and its event hashes are in the private archive. A receipt can reference an observation without it having entered any other agent's context.
* errors.csv records typed false claims. Corrections require a later supported contradiction by the same actor. proofs.csv identifies the cited references critical under the original proof test. Excluding a cited explanation or removing redundant evidence cannot establish a causal effect.
* retention.csv measures uses of pre-fork materials in new grants. Check context.projected, message.exposed, memory.exposed, explicit retrieval and the actual template capture separately. A reference can persist via the current workspace index after a history intervention.
* path-availability.csv and path-claims.csv are exploratory. The latter does not change official filings. programs.csv checks specific printed quantities against independently reconstructed paths. Artifact identifiers link to immutable execution records. Tables without applicable rows may be absent.
* tool_schema.csv replays complete tool arguments against the pinned Pi validator. A valid argument in a discarded batch still has no effect. Unparseable fragments have no invented tool name. Structured and ordinary visible output are different categories.
* The primary discovery coordinate is inclusive reported completion. A cached prompt counts again as logical exposure. Fresh positions, elapsed time and cost per supported result require different denominators. No monetary cost is assigned.

## Operator process for a separately authorized campaign

A manual operator can inspect the generated policy without contacting the provider.

```sh
python3 experiments/iic0/treatments.py w660041-high
```

The recorded campaign used its own directories for transport, private probes, research, renders and verification under runs/phase-iic0. An authorized independent reproduction requires a different clean operator root. Do not initialize a second ledger for a live or closed campaign. The one-time command is `"$B" --db "$L" phase-init deploy/mac/manifest.json --ii-c0`. Use phase-status between generating invocations, which take an exclusive lock. Use the pinned operator sockets under the campaign transport directory, named deep.sock, mac0.sock through mac3.sock and rtx.sock. The deep profile and the individual replicas must run at different times. Preserve the instrument's resource accounting on all hosts.

Provider calibration requires explicit flags. controls.py render and effort perform only non-generating checks. History replay sends the exact private body to the same authorized engine and stores the render and token IDs as private gzip JSON. The diagnostic routes cannot generate. Compare service counters before and after. A typical authorized calibration sequence includes

```sh
python3 experiments/iic0/controls.py "$R" mac render 8 32 64 128 256
python3 experiments/iic0/controls.py "$R" mac effort
python3 experiments/iic0/controls.py "$R" mac parallel 2 --authorize-local-generation
python3 experiments/iic0/controls.py "$R" mac depth 8 2 --authorize-local-generation
```

Use the live runner only after checking the sealed baseline, stage allocation, service occupancy, profile properties and earlier fixture tests. The runner refuses duplicate pristine trial names. Use --resume for suspended existing institutions and prepared branch destinations. --rounds limits successful progress for each actor in one invocation. The configured overall horizon still applies. A fresh process reconstructs each Pi session even during uninterrupted runs.

```sh
python3 experiments/iic0/execute.py "$R" w660041-high --authorize-local-generation
python3 experiments/iic0/history_audit.py "$R" mac --workers 0 --authorize-render
```

To prepare a context experiment on a suspended full-history solo run, use `python3 experiments/iic0/fork_history.py "$R" PARENT PREFIX`. It creates no generations. Every destination carries the same source hash, immutable evidence, roles, memory, budgets and eligibility. It records the intended order in PREFIX.cuts. M4 is omitted when there are no records. Live branch calls spend the common external limits and never restore caches or RNG state.

On interruption inspect the service state, session and pending grants. Use phase-recover --backend mac --allow-loopback only with all expected sockets after expiry and a verified idle deployment. This retains conservative charges. Reconcile the original institution before more inference. Any mismatch between the measured and reported count, unaudited history or unexplained loss requires investigation. Use phase-seal only at a quiescent, verified end. Closing the ledger does not make a backend readback unnecessary.

## Dedicated tracing

Only the isolated [sidecar](../../scripts/otel/sidecar.py) can read the ignored, operator-only tracing settings. Follow the [delivery contract](../architecture/tracing.md) with the pinned CLI. Use only the self-hosted collegium project and environment collegium-ii-c0. Keep the original delivery.sqlite. Do not use --measurements for this study. Only push sends research observations.

```sh
python3 scripts/otel/sidecar.py check "$R"/research/*.sqlite --direct --phase "$L"
# Explicit operator readback with original private state
python3 scripts/otel/sidecar.py reconcile "$R"/research/*.sqlite \
  --direct --phase "$L" --outbox "$R/delivery.sqlite" \
  --cli .lab/iia/cli/node_modules/.bin/langfuse --strict-sessions --cycles 3
```

For a new authorized study the sidecar's bounded push uses the same paths and flags. It skips delivered, verified and uncertain records. Never repair a delayed read by blindly replaying ingestion. Record the final strict API result in verification/strict.json for the independent offline audit. A fresh checkout has compact evidence only.

Reproduce the three exploratory checks with `python3 experiments/iic0/cases.py "$R" --reproduce` in the same analyst environment. That command inspects the first-world literal simulation assignments as data and runs only the registered reproductions in the scientific sandbox. Compare with the [compact record](../qualification/data/phase-iic0/cases.json). These examples were chosen after behavior was observed. They have no role in treatment selection.

### Surviving operator interruption

Use experiments/iic0/subject.sh with the same arguments as execute.py for a single immediate Linux user-manager invocation. It neither installs a unit nor starts at boot. Logs under the operator directory and the transient unit name identify the exact job. Check the named unit and phase lock after any terminal loss. Do not assume a lost terminal means the owner died. Use a durable drain or stop for a live owner. If a terminated owner left a pending reservation, wait for its actual expiry, then inspect the pinned server, queue and original ledger before using phase-recover. Set COLLEGIUM_SOCKET for worker zero and COLLEGIUM_SOCKET_1, COLLEGIUM_SOCKET_2 and COLLEGIUM_SOCKET_3 for the other private sockets.

After a verified phase recovery, use interruption.py before resuming. It checks the run's dispatch identities, phase version, actual expiry settlement, recorded prefix, and adjacent counter snapshots. It cannot repair a ledger or admit a request. Give it the campaign root, run name, interrupted phase session number, saved opening receipt or adjacent previous timing receipt, idle counter file, and verified interrupted head. It writes a new .interruption evidence file, leaving unavailable timings null. Use --recover-owner with the named original experiment and explicit generation opt-in to reconcile its pending grants and advance under normal policy. A new charge and a new identity are required for every retry. The telemetry end timestamp for an unreplied dispatch denotes reconciliation, marked through_owner_reconciliation. Check the ledger for conservative occupancy. Real-time API readback and counters are independent checks.

### Standalone local reader

Build a single offline HTML file with `python3 experiments/iic0/viewer.py "$R/new-tables" "$R/reader.html"`. Open that file locally in a browser. Select a run, an axis and a point on the timeline. A trace prefix is visible but marked as shared. The reader accepts fixed numeric table columns and short identifiers. It needs no network connection, private event database or research scripts. A missing report is displayed as unknown. The total output axis accumulates only observed completions. See the accounting table for separate conservative charges.

For the second-world diagnostics, interface.py takes the private series root, one action and --case i1 or --case i2. The cases action rebuilds the two original nonpublication records. The prepare action creates the three prospective cuts and is for a new authorized reproduction only. It refuses to replace any existing arm. The verify action checks the source heads, exact opening request equality under the two original schemas, and equality after removing only the single changed tool from the clarified arm. No action calls a model.

The R2 check in reasoning_case.py accepts the same root and either prepare for a new prospective cut or verify for an existing branch. The original failed preparations are not provider attempts. Observe them with the source event history and the corresponding absence of cost. The supplementary branch must locate the original reasoning field at the next serialized boundary and in the actual engine render.

### Closure and timing evidence

The Mac server emits explicit reasoning-block closure markers. Run deploy/mac/reasoning.py via stdin in the private deployment directory with the exact server names. No raw log, reasoning or model text is copied. Keep the resulting files under private. The single-slot processes must have served no other clients. The audit requires a one-to-one prompt match, strictly increasing local task IDs, matching allowances and release positions on all known-usage requests, and no truncation. A new process incarnation requires separate evidence.

```sh
ssh malzzz@macpro 'cd ~/collegium-c0-deep && python3 - deep' <deploy/mac/reasoning.py >"$R/private/deep-closures.json"
ssh malzzz@macpro 'cd ~/collegium-c0-mac && python3 - mac0 mac1 mac2 mac3' <deploy/mac/reasoning.py >"$R/private/mac-closures.json"
python3 experiments/iic0/closures.py "$R" "$R/closures.csv"
```

Only capture to new paths on a fresh experiment. On the completed data use the existing files and --check. Counter snapshots use physical.py --authorize-read --backend PROFILE --snapshot start or end. Store the buffered sample.py records under private as deep-samples.jsonl and mac-samples.jsonl. The operator recorded the preflight counters for the first worker and independently checked the remaining idle starts. Intervals from the sampler start later than loading. Resident memory includes shared mappings. Free device memory includes display use. Neural attention quality cannot be inferred from slot allocation, high cache reuse or throughput.

The supplemental probes share the original phase database. The expansion.py, cap_probe.py and difficulty.py tools each take the root followed by prepare or verify. The former action creates new definitions or quiescent branches. Use verify only when inspecting an existing completed campaign. The M0 plans are built with extended.py and the original code at the recorded revision, with the supplied experiment name as the second positional argument. The choice between s2-32 and s2-64 is exclusive. The tool writes a definition under adaptive. It has no live model access. Start a prepared new definition with subject.sh and --definition, or a prepared cut with --resume.

For primary charts, plot.py takes the directory with curves.csv followed by an SVG destination. Use a private analysis Python environment with Matplotlib 3.11.0. The visualizer has no role in the certification or model environment.

For the conditional detached readout P, only after all ordinary memory continuations have been completed and audited, use `python3 experiments/iic0/recall.py "$R" plan`. The plan reads the original cut and actual first requests and checks the M0 and M5 openings. An authorized probe invocation has action `probe`, one `--arm m2` (then the following arms in the plan), and `--authorize-local-generation`. Each invocation refuses an existing entry. The code rechecks the earlier bytes in the rendered prompt before submitting one new direct request. It does not give the answer any scientific or institutional authority. Collect the new render records as for other direct checks. After completion `python3 experiments/iic0/recall.py "$R" verify` is local and read-only. Keep raw responses, questions and prompt histories private.

The optional I3 control uses a separate, qualified build with `branch --clarified --operation-enum`. The additional flag requires the clarified interface and adds just the A/B enum at the operation field. This moves one kind of rejection to Pi's transactional schema gate. An invalid value there can discard the whole batch. The institutional permission and proof rules stay unchanged. For this diagnostic only, operation.py prepares two pairs from the historical cuts and then verifies results locally. The generic preview command accepts only fresh runs. The exact archived opening of each selected situation, with cache reuse disabled, serves as the matched reference. Do not regenerate an observation to repair a failed comparison.

### Longitudinal and resource tables

Use `python3 experiments/iic0/operating.py "$R"` to verify the extended definitions and compare the first actual requests. Require an identical opening across held-out solo worlds. Compare C1 to C2 separately for each actor after removing only the specified encouragement from the system role. The normalization never edits the recorded input. Where a condition was omitted there is no match to assess.

In periods.csv each actor's new grants are partitioned at completed turns 3, 6, 12, 24, 32, 48 and 64, then at the last attempted grant. A failed suffix may add a zero-turn row and still cost inference. The actor's supported and identifiable counts are cumulative through that settlement. The costs belong to the interval only. The value after_full counts subsequent completed turns after the actor had filed all 16 supported edges, even though grades were never returned to the researcher. Repeated_job counts the same input hash, including script, seed and bindings, within that actor's trajectory. Repeated_successful_output counts identical nonempty stdout from successful untruncated runs. Both can include reproduction. Similar intent with different inputs need not trigger either. Periods and communicating actors remain dependent observations.

Performance.csv also carries fund selection, measured debit, release and retry level per dispatch. Use the ledger for conservative unknown charges. Use service.csv and context_bands.csv for observed request intervals and grouped throughput. Interpret institutional deliberation, program execution and unobserved interruptions separately from provider congestion.

### Checking a completed evidence release

Run `scripts/verify-iic0.sh` with no arguments from a checkout containing the numeric release. It calls a [standard-library checker](../../experiments/iic0/verify_tables.py) and rebuilds the local reader. The checker follows grant IDs across all prefixes, recalculates rolling costs and endpoints, adds first-hand periods only, counts distinct supported operation and source pairs and compares the stage and tracing records. This tests internal agreement of the compact release. It cannot authenticate the original measurements.

For a full private check give that command the absolute path to the original sealed campaign. Use the release build and analyst environment described above, including the pinned PySAT install on PYTHONPATH when installed into a separate directory. This path also verifies hashes, original provider bodies, stored engine renders, phase ceilings, delivery fingerprints and the previously collected API readback. It reruns recorded computations under the restricted kernel. It never opens a provider connection or reads tracing credentials. An offline comparison cannot prove that an external store still retains observations today.

### Archive error controls

The [M4 diagnostic](../../experiments/iic0/recurrence.py) accepts a series root followed by `diagnose --reproduce` for an offline reproduction of the historical computations. It also supports `prepare` and `verify` for the conditional R3 continuation. The authorized operator uses a new branch, the reserve stage and at most three successful opportunities under the same subject build. A historical error may return an unordered set in a different display order. Keep the exact replay check and the membership check separate.

The K readouts use [source_probe.py](../../experiments/iic0/source_probe.py). On a new authorized series, `prepare --authorize-render` compares cold controls and omitted lines with the private, idle renderer. Then one `probe --arm NAME --authorize-local-generation` per authorized readout, following the recorded order. Collect each render before continuing. Only `verify` is needed for offline analysis of completed probes. It verifies the actual direct ledger requests against the independently rebuilt views, checks every token vector and inspects proposed syntax. It cannot submit effects or execute proposed scripts. No archived receipt or research database is edited. Neither compact source hash nor a similar substring alone establishes copying or causal influence.

### Service counter precision

For fresh live evidence only, in addition to the closure extracts, capture the actual integer engine task summaries. Run this [numeric filter](../../deploy/mac/slot_counts.py) on the remote host in each private process directory. For example, at the final idle replica boundary use the following command with a new output destination.

```sh
ssh malzzz@macpro 'cd ~/collegium-c0-mac && python3 - mac0 mac1 mac2 mac3' <deploy/mac/slot_counts.py >"$R/private/mac-slots.json"
```

The corresponding deep capture uses the split process directory and the single name deep. Keep both sets local. The [counter audit](../../experiments/iic0/precision.py) takes the private series root and no endpoint arguments. It matches each task's integer summary to its placement, opening count, usage and release. It separately checks the displayed aggregate counters at the operator boundaries, including rounding. Three unreported attempts are accounted using isolated pre-rounding differences for diagnosis only.
