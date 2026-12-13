# Tracing live institutions

The v4 exporter is a separate process. Pi and the Rust scheduler never receive tracing credentials. The research log and phase meter are the durable sources. A delivery journal stores the destination digest, trace and span IDs, payload fingerprints, state and attempt counts. Only a verified closed prefix can produce research observations. Active runs can be followed for a bounded number of cycles, or reconciled later. A tracing outage cannot prevent settlement. Use a protected local directory and retain the journal even if connectivity fails.

## Protocol

Use [OTLP/HTTP JSON](https://opentelemetry.io/docs/specs/otlp/) at /api/public/otel/v1/traces with [Langfuse v4 attribute mapping](https://langfuse.com/integrations/native/opentelemetry/migration-to-v4), bearer authorization, project ID and version 4 header. The sidecar reads exactly three settings from the operator's ignored .env, requires HTTPS, bypasses proxies and does not follow ingestion redirects. The CLI is a trusted dependency and receives only PATH and the tracing configuration. The supplied authentication must resolve to exactly one project named collegium. Keep the credential file owner-readable only. The normal engineer's traces have a different destination.

* A session groups one institution and its branch family. Each grant has one trace with an agent root, one generation if dispatched, and bounded child events. Commit-level events without a grant have separate boundary traces. Direct Q0 and replay controls have one generation per trace. A phase entry joins raw provider metrics to either path.
* Session, actor, group and provider request pseudonyms, branch event and parent head, grant and event hashes, tool call digest, message, exposure, artifact and claim identifiers are filterable metadata. Actor corresponds to the first 16 hexadecimal SHA-256 characters of the concatenated first event hash and agent ID. Match roles and pseudonyms through local agent.created events. The branch field identifies the current segment. Parent and parent_head identify its source. Copied prefixes keep identical IDs. A branch's own grants do not share IDs with its peers.
* Each generation contains full reported input and completion in usage_details. Cached and reasoning tokens, if reported, are metadata subsets. Never add them a second time. The charged amount and measured prompt are separate. Missing usage is omitted, not encoded as zero. Local models have no monetary cost field. Readback checks for nonzero inferred charges. Parser-observed reasoning and visible byte counts are not token counts.
* Only numeric counters, enumerated categories, hashed IDs, validated local identifiers and installation metadata are projected. Never forward arbitrary exceptions, API errors, host environment, notes, arguments, reasoning or prompt text. The explicit --measurements option releases numeric x, y and value, typed wheel words and sensor bits and numeric claim vectors. Use only in a project approved for these synthetic contents. Raw research text, scripts and notes have no outbound field. A changed projection is rejected for an existing span. Private text remains in local storage even in this mode.
* Before each bounded POST, mark up to 32 observations uncertain in SQLite. Retry connection failure or HTTP 429 up to three times with short exponential backoff. A refusal stops the cycle. Partial responses, transport loss after connect or interrupted acknowledgement remain uncertain. Repeat push skips these IDs and proceeds with unsent work. Reconcile by querying the paged observations v2 API, checking identity, parent, role, every projected metadata field, trace name, level, timestamps, sampling parameters, usage, costs and absence of private I/O. Do not blindly send ambiguous writes. If an uncertain ID stays absent after inspection, investigate and explicitly repair the journal before further action. A lost or replaced journal voids this protection. No exactly-once backend guarantee is assumed.

## Operation

Run commands in a separate operator terminal. Use one journal per deployment. Pin the CLI separately from the worker packages. Supply a release binary and the original phase ledger and run files. No ordinary test invokes this process against live infrastructure.

```sh
umask 077
npm install --prefix .lab/lf --ignore-scripts --no-audit --no-fund langfuse-cli@1.4.0
export COLLEGIUM_BIN="$BIN"
R=runs/phase-iia
args=("$R"/q0/{pi,kernel}.sqlite --direct --phase "$R/phase.sqlite" --cli .lab/lf/node_modules/.bin/langfuse --outbox "$R/delivery.sqlite")
python3 scripts/otel/sidecar.py check "${args[@]}"
python3 scripts/otel/sidecar.py push "${args[@]}" --cycles 1
python3 scripts/otel/sidecar.py reconcile "${args[@]}" --cycles 3
```

The check action has no network calls. For a live run, include its path, increase --cycles as needed and run independently of the institution. Each cycle scans a verified prefix, waits two seconds after the previous cycle, and caps exports at 256 packets. A full readback is an offline check with up to 100 pages of 100 observations per session. The output reports missing, mismatched and duplicate observations and a digest of returned identifier pairs. Use --strict-sessions with every related branch and direct batch to reject any unexpected observations in these sessions. A subset readback can report other observations without rejecting them. Readback does not audit other projects. A private trace can reveal research activity, timing and structure even without text.

### Swift Inkling

The II-C.0-E.2 sidecar requires the exact registered v6 manifest and a sealed ledger. The measurements option and direct controls are disabled. The analyst first regenerates verification/generations.json under the protected series from the native sampler logs and independently scored events. Only bounded counts, a fixed terminal category, parent identity, validated model metadata and ordinary timing and usage fields reach the dedicated collegium-swift-inkling environment. The sidecar matches the entry, arm, ticket, serialized request digest and usage. Sampled reasoning interiors are metadata. They never change billed completion tokens.

The fresh institutions have distinct sessions. Historical H and M continuations share a new campaign-specific session, carry the parent hash and inherited stock alias and retain distinct branch identifiers. The original 141 events supply identity locally and are never queued again. The active model and deployment digest are those of the prospective arm, even though the root event selected stock. Verification compares all generation IDs, full redacted observation fingerprints, the delivery journal, exact usage and strict session readback.
