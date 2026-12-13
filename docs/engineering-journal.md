# Engineering journal

## M0 · 2026-12-12

Started from an empty project directory except for the pre-existing graft cache. Git initialized here. Node 22.23.2, npm 10.9.8, Rust 1.95, Ubuntu 24.04 x86-64. No local inference endpoint explicitly authorized. No global installs or production infrastructure. Cloned upstream tag v1.10.0 (23b38e60d3506a7fefc2b31db65e680f4d7a8350) in ignored .lab. The installed Pi CLI is outside the experiment. Both runtime candidates are pinned locally. Bubblewrap network namespaces available.

Open questions before runtime selection include the difference between queued prompts and completed work, what happens to context injections on restore, tool-round termination, automatic spending on recovery, and how to obtain an authoritative rendering of actual provider input.

M0 probes passed after fixing a wrong assumption about the empty tool list. A throwing provider hook was explicitly tested and failed open. Durable's recovery is real and creates an accounting coordination problem if combined with a second scheduler. Selected the SDK with a separate transport grant. See ADR 001 and qualification/runtime.md.

## M1 · Vertical slice

Cold-start bubblewrap worked on this host with unshared network and a minimal filesystem. The OpenAI fetch transport was intercepted at the serialized body without modifying upstream. The two-agent slice completed 2 turns, suspended, then completed 4 more from another process. Each session ID persisted. Per-agent wire message counts were 2, 5, 3 (journal compaction on the third turn). A 67-event chain verified on initial run. The host Cargo target is outside this checkout so use cargo run or derive the binary location from cargo metadata.

Tool execution stages intents. Effects and receipts commit at a wave boundary in population order, independently of provider completion order. Tools receive a staging acknowledgement. Their actual results arrive on the next tick. SQLite WAL with FULL synchronous and a cooperating writer lock avoids a dependency on PostgreSQL for this one-node instrument. Reassess replay and writer costs under load.

## M2 · Institution

Added profiles and reporting chains, channels and directed group links, attention scoring and explicit mailbox actions. Direction requires a valid manager relationship and uses the same message path. A successful allocation is a Rust transfer between ledgers. Group exploration funds can only become a local researcher's exploration balance. Personal and exploration balances have no outgoing transfer operation. Grants are disjoint and must fit one fund. A residual below the request cap can strand tokens.

The initial institutional fixture ran three logical rounds with four physical slots, one director, two managers and eight researchers. 33 successful turns, 3 transfers, 3 accepted directions, 11 publications, 35 deliveries, 40 attention decisions and 35 exposures. Exact wire positions checked against the dispatch events. A paired manual-attention test had 2 deliveries and 0 exposures. Four policy tests and three black-box tests passed. Fixture token fields are synthetic byte-based counts.

## M3 · Research instrumentation

Scoped memory and artifact authorization checked in Rust. The real SDK exercise added two private workspaces, stored personal memories, compacted, consolidated offline twice (second was a no-op), changed one agent's model and resumed. Six memory exposures, four authorized artifact reads. No cross-agent marker appeared in recorded requests. OTLP projection had twelve spans for six dispatches, nested and stripped of the private markers. No live service test. See architecture/state.md.

## M4 · Branching and recovery

First intervention parsing failed because strict field rejection interacted with a flattened tagged enum. Corrected the representation. Added a copied verified prefix, per-route interventions and prior-dispatch guard. Fixed recovery to retain usage from completed responses. Grouped confirmation of a provider response and its exposures in one transaction. An initial idle-round check could strand a researcher due to wake on the next round. Replaced it with a bounded jump to the next funded agent.

15 release-mode CLI integration tests passed in 26.263 seconds. These include six matched variants, real worker and orchestrator termination, 503, truncated SSE, unknown usage, 88-token reported overrun, worker deadline, cancellation and storage failures injected using aborting SQLite triggers. A failed settlement left a staged call but no journal mutation. Retry charged both attempts and committed one note. verify also replays JSONL, detects a mutated export and reconciles exposure positions and budget events. See architecture/recovery.md.

## M5 · Discovery

Implemented bilinear-101-v1 with a separate deterministic experimental subject that fits field coefficients using only wire-visible observations. Seed 73129 generated 55, 47, 61. H0–H4 and review all completed. A second complete series at seed 9191 passed the independent Python check. The reviewer control recorded one refutation and one verification. A first analysis script assumed all artifacts had a name field, which is absent from the initial manifest. Fixed the analysis and reran in a fresh directory.

The diagonal withholding branch at sequence 80 changed a1's first exact fit from round 2 to round 3 and required an additional own measurement. The second control restored the same evidence ids and first exact round. This is a fixture property only. Tests include an additional reviewer seed and a negative evidence-access control.

## M6 · Scheduling and recovery review

With two physical slots a stalled first request blocked the fourth arrival even after the second request had completed. The regression failed after a four-second controlled stall. Changed a buffered ordered stream to unordered refill with explicit ordering at settlement. The fourth arrival now occurs before the stalled request is released. Added a shared per-wave stop flag for observed overspend. The second single-slot grant was fully refunded in the overrun test.

A ten-run 320-turn concurrency matrix preserved identical per-agent request digests. The larger case ran 512 turns across 64 logical researchers in 27.937 seconds. Explicit checks confirmed separate disposable filesystems, unavailable host loopback, an absent host test file, clean environment and a read-only worker. Branch history copy and the prospective edit now share one transaction. Separated permanent retry failure from operator cancellation. The reviewer memory policy is configurable like other roles. Test controls disable shared memory.

Final qualification preparation added runtime doctor, installed-package checks, input tool-list verification, usage slices, adverse provider tests, validity tests and a reproducible release qualification script. An invalid tool or parameters led to one charged response with no committed action. A six-call batch exceeded a four-call allowance and all staged effects were dropped. A too-large input stopped before dispatch. An idle agent with no tools continued only until its round bound. The example systemd unit was verified statically against a temporary local executable path. No service was installed.

Clean acceptance at db1c035 used git archive, npm ci, a separate Cargo target and scripts/qualify.sh with --bench. All three probes, 9 Rust and 26 CLI tests, the six discovery/control runs, matched branch, 320-turn scaling study and 512-turn load test passed. Python test connections were explicitly closed after a previous run reported ResourceWarnings. No such warnings occurred in the clean run.

A common six-round limit with different populations cannot equalize the maximum possible number of calls. Added a second control with 88 equal-sized grant opportunities per condition, including leaders, and ran it at seeds 73129 and 9191 on the clean binary. All conditions completed all grants. The fixture repeated exact fits after extractive compaction. Expanded scoring to distinguish unique coefficient vectors, solvers and repeated submissions. The first series was re-scored from the verified SQLite files. The second used the expanded scoring directly. Kept 20 local SQLite backups in ignored runs/phase-i and checked their SQLite integrity and event heads against the compact results.

## Phase II-A · M0

Started phase-ii-a from 5644b74 after reviewing the handoff, ADRs, protocol, tests and execution path. The operator designated mallory-dev-1 and the collegium project. Ubuntu 24.04.5, Threadripper PRO 3975WX, 251 GiB RAM, idle 24,576 MiB RTX 3090, driver 580.196.07, toolkit 12.8.93. All existing model units inactive. Using a new unprivileged prefix and existing lingering user service manager. No changes to those units. The supplied credentials returned one matching project and Langfuse health version 4.95.0 via isolated CLI 1.4.0. No research spans sent yet.

Selected upstream llama.cpp and stock Unsloth UD-Q4_K_M for qualification. See ADR 003 for the predeclared ceilings. Began a pinned CUDA build and checked downloads into the designated model store. No real inference so far.

## Phase II-A · M1

Both GGUF shards verified. Upstream CUDA build succeeded without edits. The first load used auto-fit and a loopback listener. The listener warned about default CORS. Verified a clean stop and GPU memory falling from 23,030 to 33 MiB. Replaced both ends with SSH-forwarded Unix sockets in private directories. Disabled permissive CORS. Verbose startup showed 42/42 offloaded layers and GPU model, KV, indexer and recurrent buffers of 21657.78, 510, 127.50 and 252.38 MiB. Switched to explicit full offload, normal logging, rechecked health after restart. MTP tensors were present and unused. Four 12,288-token slots. See deploy/qwen4.

The first four HTTP controls spent 438 prompt and 367 completion tokens. The returned inverse 30 fails 37*x mod 101 = 1. Correct is 71. JSON sorting and both requested probe calls passed. The second batch had an early disconnect and a deliberate 20,404-token context rejection (HTTP 400), both conservatively charged. The code question hit its cap, and a synthetic tool receipt elicited another tool call instead of the requested value. The 10,227-token repeated request reported 10,223 cached tokens. All ten usable reports matched preflight.

## Phase II-A · M2

One measured SDK researcher made two real grants through the private forward. It requested probes (3,5) and (7,8) on the first turn. The second process received both staged tool messages, previous reasoning_content and a new user receipt containing the committed observations. It journaled the correct sum 38. Both input counts matched, 2,316 total tokens. Pi thinkingLevel remains off to suppress generic effort mapping. The provider hook explicitly sets Qwen template kwargs and budget. Rendering with no kwargs opens thinking by default. Off closes the tag and low changes the effort instruction.

Keep one request per ticket. Added a shared direct and research meter, strict stream and raw-argument checks, per-component mismatch stops, replay checks and a separate explicitly authorized qualification path. All 26 Phase I CLI tests passed with the measured profile available. Nine new controlled HTTP tests passed. These include interrupted usage, unexpected call IDs, malformed and mixed batches, non-atomic storage loss simulated with an outstanding entry, provider drift and refusal. Phase accounting conservatively retains a deadline for unknown usage. Separate phase and run transactions deliberately favor overcharging uncertainty.

## Phase II-A · M3

Added opt-in computation with a separate Bubblewrap filesystem, syscall filter, external resource caps, authorized inputs and replayable artifacts. Tests denied host paths, process creation, network, writes and non-owner inputs. CPU, memory, timeout and output limits triggered. A rollback injected after computation left only the staged request and a recoverable charge. The first access test incorrectly assumed archive was enabled and returned an artifact field. Changed the test to grant archive and use its actual id receipt.

The Q0 inverse control used two measured grants. Qwen wrote Python with pow on the supplied pair and printed 37 101 71 1. The next grant recorded that output with the correct artifact reference. The reproduce command matched the environment and both streams. This is an independent computing control, not a retry of the earlier unaided response. Keep the staged receipt boundary. No native continuation was needed.

## Phase II-A · M4

Read the Langfuse v4 native OTLP migration and property mapping. Added a separate content-minimal HTTPS exporter, with bounded follow cycles, a durable delivery journal, recovery by observation readback and no credential inheritance by the institution. Live Q0 used the operator-approved collegium project. Lost the first 12 acknowledgements deliberately, then attempted another push. All 12 uncertain entries were skipped. Readback matched 12 generations and the two failed attempts with zero duplicate IDs. Added the two real Pi sessions and retrieved all 91 expected observations in 28 traces. All 16 generations and observed 25,503 input and 1,007 completion tokens reconciled. No inferred nonzero costs or unexpected inputs or outputs. Aggregate provider metrics show 25,552 prompts including cache hits and 1,010 decoded tokens, consistent with work on the cancelled stream. Do not assign a fabricated provider usage to that attempt.

## Phase II-A · M5

Q1 returned the exact triple and cited all five measurements. The concluding journal called axes alone sufficient, which is false. It did not journal a formal hypothesis or call rest. Q2 suspended after three grants. The fourth input was compacted from history to four messages including a personal memory. It tested (7,13), logged the correct prediction 18 and did not submit another claim. Q3 received two publications. The recipient retrieved a peer record and cited it with both owned measurements in an exact claim.

The eight-agent Q4 opened four real slots and a slot availability check returned 503 under load. Invalid source regular on the director's first request was denied. Subsequent valid transfers succeeded. Protected funds were consumed. Two groups proposed the same law and the examiner used review on each. The broker verified both exhaustively. Output caps stopped b2, westlead and a2. An exhausted publication quota rejected two manager actions. Operator stopped after the fourth wave with 31 charged attempts, three failed agents and 28 completed turns. The original fifth wave was unnecessary. The sidecar operated independently, including a seven-cycle capture while Q4 ran.

At Q3 boundary 78 forked two controls, withholding and one-round delay. Controls retrieved the peer artifact and cited it. The other two recipients probed the diagonal themselves and cited their own measurement. In the delayed run the agent also asked for retrieval alongside submission. That receipt cannot have informed the same-turn claim. The two controls differed in generation length and in the sender's decision to probe or rest. All four fits were exact.

Live trace readback flagged one discrepancy. The numeric string 3086.0 ms was returned as integer 3086. Compare these two timing fields by exact decimal value. The regression still rejects a 0.001 ms change. All 363 Q3 plus branch observations then matched, with only one copy of the shared prefix.

## II-A performance control

Added a render-only first-wave preview and private serialized-body matching for paired direct and institutional trials. The benchmark uses four payloads at each concurrency, with cache_prompt disabled. All six batches used the same four body digests. The answers parsed as the required array in all 24 attempts. Two-slot batches were slower than one slot on this corpus. Four slots completed the batches fastest but had the highest median first-token delay. Completion token counts varied at four slots despite fixed sampling settings. A process-level worker startup cost near half a second is material for short calls. Keep isolation and full-stream validation for this phase. Readback matched 168 performance and direct observations. Counters reached 106 submissions. See docs/qualification/data/phase-iia/performance.json.

## Phase II-A · M6

Added wheel-8-v1, a resettable finite-state system with two unknown permutations and a one-bit sensor. Ground truth is never placed on the model wire. The deterministic decoder and independent Python reconstruction agreed for both controls at seeds 811 and 10019. Each run supported 16 distinct edges and eight exclusions. The connected control generated 24 repeated supported statements versus eight in isolation.

The three-grant real pilot used seed 51283. It calibrated and measured three words. The script ran and replayed successfully, but used the wrong source positions for two traces. The model submitted only A(0)=0. This is a single witnessed edge, not a solved device. Stopped trained-model work with 109 submissions, 107 usable reports, 267,910 reported input and 33,039 completion tokens. Cumulative provider counters differ by 49 prompt and three generated tokens. Conservative phase charges are 288,363 and 33,141. Readback matched all 1,588 expected observations. Closed the temporary SSH forward. The dedicated service remains healthy, running and disabled at boot. Restricted the operator-supplied ignored .env from 0664 to 0600.

## Phase II-A · M7 verification pass

A clean git archive of 13b7677 ran the Phase I script with --bench, a debug build, both matched controls and both wheel seeds. It passed three upstream probes, 16 Rust and 47 CLI tests. Compared scientific and accounting counters to the archived Phase I data, including all ten concurrency wire digests and the 512-turn profile. Added a wrapper to repeat the whole comparison. Later regression additions will require a fresh archive.

The independent verifier initially tried to decode truncated Q4 tool arguments as complete JSON. Raw data showed one partial call in each of entries 58, 60 and 64. Earlier complete calls in those batches numbered zero, two and two. All three attempts were charged and no effects committed. Another verifier assumption read tools at budget.consumed before the transaction's later semantic events. Fixed it to group the complete history by ticket before checking. Staged calls now match the original streamed JSON for every completed Pi turn. Its normalized input excludes cache reads. Adding them back reconciles all 82 accepted turns.

Re-rendered 109 requests over the same private socket with apply-template and tokenize only. Generation counters stayed unchanged. All preflight lengths matched. All 36 message and four memory injections appeared verbatim. Low and high set different effort instructions. Default matched high, off preclosed the thought region. Stopped the forward again. Strict v4 readback with full related sessions found no unexpected observations and also matched model parameters, completion-start timestamps and start and end times. Structured detail opt-in is restricted to bounded synthetic fields. No raw detail exported.

## M7 recovery review

Identified that an interrupted full wave could permanently occupy all four series slots even after the crashed client's server work had ended. Added phase-recover. It verifies the deployment and waits for an operator invocation with exclusive ownership, expired deadlines, idle slots and empty queue. Slot release preserves the debit and unknown-usage record. A regression killed the Rust broker while four measured fixture requests were open, injected expired start times and tested the busy, queued, premature and successful paths. A new wave consumed four independent grants and committed four actions. The original and repeated recovery receipts reconciled. No new trained inference.

## Final clean acceptance

Built 36e6bf98f5012903b94d7d47e11d18d102cdfa8e from git archive under a new directory with an independent Cargo target. scripts/qualify-iia.sh ran locked npm and Rust setup, upstream SDK/RPC/Durable probes, formatting, Clippy, debug and release builds, 16 Rust and 52 CLI/integration tests. Matched both Phase I equal-grant seeds plus discovery, reviewer, branching, load and every concurrent wire digest. All four wheel controls agreed. The 512-turn load took 23.542 seconds and verified 5,533 events. The clean executable reproduced the original live evidence checks and the sidecar's offline count of 1,588 unique observations, 276 copied prefix spans. Default tests made no trained-model or live telemetry calls. Added an offline timing calculation for the recorded Q4 wave barriers. See docs/qualification/phase-iia.md.

## Phase II-B · M0

Branched locally from b97a720, verified against origin/phase-ii-a. The previous handoff predates that push. The designated user service is healthy, idle and unchanged. Verified binary and service hashes, engine checkout, template, driver, context, slot count and cumulative counters. The pinned server selects explicit n_predict over its 1536 default at server-context.cpp:2103. Verify larger caps empirically. No new inference yet.

Reviewed Agensh f7b6569, paper 2609.26781 and Gas City 16499eb. See ADR 004. Committed visibility and stale-intent design in ADR 005 before runtime work. Projected Q4 timings with immutable access to its separate event file. Four-slot fixed-work simulation suggests modest makespan savings but significant shifts in queue delays. See the Phase II-B protocol and machine-readable scenarios. The II-A campaign ledger remains closed.

## II-B M1 · Admission controls

Added a separate versioned ledger initialized via phase-init --ii-b. A study requires this ledger and an II-A profile cannot bind to it. Independent stage, aggregate, token, occupancy and outstanding-slot checks precede inference. The original series defaults remain unchanged. The measured ceiling for an opted-in study is 4,096 and the context must cover the maximum. Added fixed, ordinary retry and length-specific expansion policies plus a bounded one-turn recommendation. A recommendation still requires an affordable purse and a fresh ticket.

The controlled HTTP tests through Pi rejected both complete and malformed calls in a length-truncated batch. Matched branch bodies agreed, fixed stopped, ordinary stayed at the original cap and expanded required a new reservation. Added a blind-balances option to avoid a treatment difference leaking through wallet fields. Added S0 decision and grant view events on opt-in studies only.

A 24-attempt synthetic Q6 rehearsal drove the real Pi SDK against the disposable measured transport. Initial rehearsal failures involved an integer CLI argument, a stale temporary ledger path and a malformed dummy timing record. Fixed the test harness. It then verified matched role payloads, phase-wide accounting, branch treatment, rejection, expanded recovery and 24 unique projected generations. The dedicated Langfuse destination passed the project guard. The new phase ledger started at zero, separate from all prior files.

## Q6 result and choice

The ebdebe0 clean archive passed all original controls plus the initial new unit and integration tests. The dedicated 24-request fixture rehearsal passed after the test fixes. Only then started Q6, using the clean binary and worker (digests in prelive.json). Q6 used 20 grants including a shared three-grant prefix, 32,156 prompt and 15,896 completion tokens. Langfuse returned all 602 unique observations with matching tokens. Checks use a separate delivery journal and environment collegium-ii-b. Rendered first requests matched after removing max_tokens.

All three small-cap manager attempts ended inside a call. Each lost four attempted actions. At 2,048 and 4,096 the manager completed five calls with 1,534 tokens. Slot metadata confirmed the real 4,096 override. Ordinary and expanded second attempts both generated 807 tokens, committed two journal notes and no transfer. The manager saw changed report state after its peers settled. All reviewers chose six probes instead of a formal review. Zero new reviewed statements. Choose a 2,048 baseline with no implicit retry, preserving explicit adaptive policy. Do not generalize from one matched workload. Fixed the Q6 analysis helper to ignore unfinished treatment files after it encountered a live pending record.

While the regression gate ran, implemented an offline permutation certificate and reference enumerator. Rust subset matching and independent Python controls agree that seven distinct known transitions can identify the eighth. This supplements direct grades only on studies.

## M2 · Independent commits

Introduced S1 FIFO by readiness, S2 bounded mail and managerial priority with oldest-first aging, and S3 alternating protected and general admissions. S0 remains the unmodified treatment default for old definitions. The owner holds one immutable grant view per pending job. Reconstruct each view from its original state.commit and check the input hash, selected injections and grant at verification. Ledger and actor exclusion are checked at every study commit. Computations are prepared on blocking threads with frozen inputs. Only the owner publishes their results. A separate CPU backlog cap holds total pending work to twice the slot count.

Eleven measured-transport async tests passed. A held first researcher could not see newer mail, exchange records or explicit memory on the old grant. A peer advanced three times. Two conflicting transfers attempting to spend reserved or already transferred resources were denied. Cancellation charged the provider without an action. Killing the owner after a peer's settlement preserved that peer and recovered only pending work. Draining waited for CPU work. A race in the drain reader could see the last empty-pending transition before suspension. Changed it to wait for the actual drain acknowledgement and disallowed forks of intermediate draining states.

## M3 · Organizational and social treatment

Added optional directed edges, routing and fanout ceilings, request-only storage, notification-triggered wake quotas, periodic and event/request leader cadence, explicit bounded priorities and advisory actions. Social proposals use ordinary bounded publications and require actual exposure before consent. Versioned circles require reciprocal links and do not change role, purse or authorization. Roster and model choices remain independent. New configuration is opt-in. No extra keys enter legacy wire bodies.

All eight institutional transport tests passed, including the initially unfunded researcher becoming eligible after a transfer, unseen invitation denial and a fork with later membership changes. All thirteen fixture organizational studies completed. Each supported 16 wheel edges. Cross-group exchange produced four cross-group exposures on both O4 runs. Repetition counts differed with timing even for a scripted policy. The false-copy control propagated a wrong assertion only in the exposed script. It is a positive instrumentation test, not evidence about trained epistemic behavior.

## M4 · Provenance, effects and heterogeneous timings

The offline graph reconstructs admission, reporting, peer communication, distinct delivery and exposure, memory, artifact provenance, citations, review, social decisions and graded contributions. A normalized hypothesis-text count measures exact variation, not conceptual diversity. The false-statement metric looks for an exact typed false assertion after a matching exposure. It does not infer a cognitive mechanism. An independent enumerator checks permutation evidence. Discovery assessment counters are also recorded locally and projected as evaluator observations for new studies only. Results are invisible to the model.

The first timing implementation used budget.consumed as the end of settlement. It omitted subsequent synchronous computation. Corrected it to observe the closing state.commit and reran all 14 tests. The slow-researcher case had a smaller median ready-to-settlement under S1 but a longer makespan than S0. All nonfailed identities reached their declared horizons. The 64-turn cases checked cross-actor isolation while compacting and included queue wait, store size and physical utilization. Test-time series, including the controlled server usage values, are synthetic.

## M5 · Q7 and Q8 interim review

Use the 6da87f1 runtime and worker for Q7–Q11. S1 committed short q1 and q3 before slow q2. Drain 91 completed with no outstanding grants. Both resumed and the slower actor's final claim [3,66,36] was exact. Q8 exposed m00000001 after manual examination. Reader retrieved it and repeated ATT. The correct A(0)=6 submission referenced only its own artifacts. The peer replication control did cite the supplied trace but wrongly submitted A(0)=0. The final procedural control gave its Python script the peer ATT and its own seven-tick calibration. The script printed A(0)=6 and reproduced independently. The model added the computation artifact to the two trajectories in its evidence list. The wheel-v1 validator rejected it. Preserve that denial. An alternate opt-in typed field for supporting computations should leave the old treatment intact. Q8 is closed at 18 attempts. The original Q8 remains the predeclared Q10 parent.

Q9 spent 62 grants across four institutions. Neither leaderless institution published to peers. O3 S1 and S0 exposed six and four managerial directions respectively. No supported wheel statements emerged in these short pilots. The protocol retained the original trajectory-only validation throughout all cells. A computation mixed into evidence was denied again. Q10 forked four continuations at the original Q8 drain 75. Both initial reader control bodies matched and both treatments initially matched. The sender bodies were identical. The first control and withheld arm each submitted a false transition. The repeated control and delayed arm submitted none. Langfuse readback matched the family. Q11 ended after nine grants with no volunteered relationship events. Total after Q11 was 131 measured attempts, 326,922 input and 68,785 output.

The separate D1 decision is documented before changing the validator. One possible diagnostic dispatch after offline tests in a new branch from historical Q8-compute sequence 130. No edits to the source experiment or original intervention arms.

## D1 and closure

The typed-evidence fixture validated the same complete batch in two matched branches. Default policy denied all five candidate lists. The opted-in rule admitted only the one containing raw witnesses and a successful computation over those exact inputs. Script-only evidence, empty inputs, unrelated inputs and failed scripts remained invalid. D1 made one separately metered call from the original q5 settlement (state.commit 130) with byte-identical model input. It produced the correct A(0)=6, supported by the reader calibration and peer ATT. This time it omitted the computation ID. The diagnostic shows a successful peer citation, not a trained-model test of the alternate validation path or a causal effect of that policy.

Closed II-B inference at 132 submissions. All 132 reports usable. The inclusive 331,146 input and 69,142 output counts exactly reconcile to the deployment counter deltas. The separate render replay found every one of 33 unique message injections and reproduced every input count without new generation. The strict Langfuse query matched all 3,224 observations across 282 traces with zero missing, unexpected, mismatched or duplicate IDs. Closed the private forward. No change to the service. II-A inventory and timestamps unchanged. Keep all negative results.

## M6 · Stage closure and injected transaction faults

The series meter already enforced final consumption before any provider POST. Review found that a completely exhausted II-B stage could nevertheless launch workers and repeat unsuccessful preflights. Added an early scheduler check and a series_limit stop on final reservation denial. The actual ledger remains authoritative at the transport because concurrent tickets can race. This change follows trained inference and is fixture-tested. Two competing workers with one remaining affordable completion produced a single provider request and a conservative stop. Additional aborting triggers exercised scheduling, computation start and finish, settlement and drain acknowledgement. Interrupted checkpoint control remained queued and a new owner applied it without dispatching a model.

## Independent audit and final review

Recomputed each event digest, verified the 20 experiment chains, reconstructed the permissioned inputs, compared raw SSE frames and normalized Pi usage, rechecked all 132 unique phase entries at their original reservation times and verified the delivery fingerprints against the API readback. A first D1 clock estimate included time between the historical parent cut and the fork. Explicitly close the inherited controller interval on branch.created and count only active time. The new diagnostic segment took 5.347 seconds. A separate rerun found unstable graph digests from set iteration. Preserve first-occurrence citation order. Rebuilt and checked the public summary and full graph hashes at Python hash seeds 8, 1, 9 and 414. No scientific counts changed.

Review also identified that manager transfers and directions could name a cancelled direct report. Study settlement now checks target and source activity again. A held manager lost both stale intents after cancellation. The ranker is passed into admission and the harness separately checks eligibility, slot availability and funding. S0 consumes a pending one-grant priority at the next reservation without changing roster order. These are post-series controls. No new trained-model work.

## II-B final clean qualification

Qualified archive 606fca8fe5d8021fdb29c2c7f1bcc4fc502462cb with fresh npm dependencies and a separate Cargo target. All three Pi probes, 19 Rust tests and 87 CLI and integration tests passed. Clean historical comparison preserved all checked Phase I scientific and accounting fields for 2,036 non-branch fixture turns plus branch and wheel controls. The larger load took 23.598 s with 5,533 verified events. All 13 organizational runs, the false-assertion intervention and 14 timing/fault cases passed. The clean verifier checked every private research history and all committed summaries, and rebuilt 3,224 unique observation fingerprints while excluding 905 copied prefix observations. The offline operator example drained and branched after two turns. It distinguished eight inherited transitions from eight newly recovered ones. See docs/qualification/phase-iib.md.

## II-C.0 M0 · Baseline and commitments

Created phase-ii-c0 from 271cd8d after checking the published II-B head. Earlier reports, protocols, ADRs and worker, admission, context, scheduler and grading paths reviewed. No archived series files needed. The RTX user unit was healthy, idle, zero restarts. Its template rejects medium. The Mac Pro was idle with four discrete 32 GB devices and 176 GiB RAM. Installed v1.1.1-tosh has upstream base 1579b02 plus the local Metal and model patches. Its serve.sh defaults to Uncensored-AD. Both separate stock UD-Q4_K_M files instead matched the II-A manifest by SHA-256. The earlier long test on a modified checkpoint is unsuitable as calibration evidence.

Recorded ADR 006 and the study plan before generation. Investigate exact reservation, persistence of previously injected information and the provider's handling of prior reasoning before claiming full history. Earlier series remain closed.

## II-C.0 M1 · Before direct generation

The stock instance loaded 42 of 42 layers across four Vegas in 8.96 seconds. One allocated 1,048,576-position slot, 10,880 MiB attention KV plus 2,720 MiB indexer. Mac /props and the reference both report low, high and xhigh with explicit medium rejection. The template digest matches. On the Mac a non-generating sweep at seven depths reached 1,048,321 rendered tokens with a 192-position output cap. The first inspection helper lacked context-manager cleanup. Fixed it to close connections explicitly before the sweep. Rendering counters were unchanged. No scientific or retrieval credit from these checks.

Implemented a new cross-backend ledger, explicit selection, conservative active-interval recovery, variable deadlines, stage and per-worker caps and irreversible campaign closure. Four in-flight fixtures spanned independent placements. All 22 Rust tests and three new direct CLI tests passed. The latter include identity drift, cancelled and malformed reports, an HTTP 503, explicit opt-in and refusal after seal. The II-C.0 institutional path is still disabled at this checkpoint. Only the authorized direct transport may generate.

## II-C.0 · Early controls and measured research

Used the e6f3755 direct executable. The first Mac controls made two valid calls with separate IDs. All eight short render digests and token sequences matched the reference server. The remote metrics connection expired during the second batch. The ledger retained all responses. Reconnected to read independent counters at the boundary (732 input, 4,121 output), then changed the helper to open a fresh connection after long calls. No repeated inference. Exact 8 Ki retrieval on both hosts and 32 and 64 Ki retrieval on the Mac. Native instrumented templates retain a test reasoning field when preservation is enabled and omit it when disabled. The first 20 direct generations reconciled via the dedicated project on the second read. The first read was empty, so readback delay is real.

Implemented independent placement and a measured reservation in the async owner. A frozen-view hold is increased to measured prompt plus allowed output in a second commit. Provider dispatch waits for this commit. The hash-chain verifier checks initial and repriced reservations, the actual Pi history projection and refund. The protocol rejects changed actor placement, insufficient unprotected balances and unsupported levels. Preserved ephemeral injection strings at accepted turns. Added recent, extractive, scoped and disabled-retrieval interventions on copied states. A clarified schema permits separate method references that still require the same source evidence.

Initial history tests caught Pi repeating empty system tool-registration entries on rehydration. These are folded on the wire. Account for them explicitly while comparing every eligible user state, staging acknowledgement, prior structured action and assistant text and reasoning field. A multilingual test expected one copy per turn. The actual trace correctly includes both the argument and the subsequent receipt. Now assert each channel independently. Tests include rollback before the price commit, a wallet smaller than the model window, all six history policies, prior peer injections, a typed computation and the redacted telemetry across a branch.

## II-C.0 · Scaling check

The v3 phase status aggregate originally scanned all payload overflow pages at each scheduler poll. With 256 synthetic entries of 65,000 request and 280,000 response bytes, median query time was 22.66 ms against a 25 ms control interval. A trial covering index gave 32 microseconds. A second measurement with the final source-first index gave 24.892 ms versus 36 microseconds with identical aggregates. Added the index at v3 invocation start only. No earlier database changes. The Rust test checks the actual query plan. Keep cold workers.

The direct long-slot sequence passed all three structured lookups at 130,817 positions with 65,149 cached positions. A 256 Ki attempt fits the nominal allocation and forecast. The first 20 provider observations matched the server-side Langfuse read, including both intentional length stops. The matched arithmetic controls all contained the correct result but neither server consistently returned bare JSON. These probes do not determine which setting is better for discovery.

## II-C.0 M2 · Diagnostic instrumentation

The d2cb287 clean archive passed the historical controls with 22 Rust and 100 integration tests, 2,036 non-branch fixture turns and all 13 organization and 14 stress cases. The new 32-turn synthetic SDK test restored at turn 24 and examined a further three-grant recent-history fork, 35 unique calls in total. It checked raw body, phase charge, cache subsets, receipt continuity, inherited state and a mutated record. Separate grading fixtures at 811 distinguished correct printed targets, wrong claims, insufficient witnesses, invalid filings, later corrections, repeated trials and repeated support. A focused pass of 17 II-C.0 tests passed after the cache treatment was added.

Formalized the 12-turn unscaffolded blocked pilot in experiments/iic0/design.py. Disallow cross-run cache reuse on the first accepted turn and the first continuation after branching by requesting cache_prompt=false. Keep normal in-trajectory caching. The installed server requires filesystem slot saving to enable its erase action, unnecessary here. The earlier short 3090 /apply-template check returned 500 for medium and matched default to high. Keep per-backend preflight digests separately.

## II-C.0 · Physical comparison and readback

The 256 Ki split sweep reached 90% after 1,042 seconds with decreasing incremental prefill. The 512 Ki generation cost forecast leaves too little headroom for the new single-device controls under the direct planning share. Keep the 512 and 1,024 Ki non-generating cases only. Added the order and stopping basis to the protocol before replica trials. The remaining direct grants are for the bounded private placement, compatibility, cancellation and concurrency tests.

The extended rehearsal now checks the content-free analysis exports across a suspended and resumed 32-turn synthetic conversation and a 24-turn shared prefix with a three-turn suffix. It found 59 longitudinal rows, 35 unique generations and 66 omitted historical turns across the three short windows in that fork. The bench and timetable are synthetic. The real provider checks will compare authenticated operator observations separately.

## II-C.0 · Deep slot outcome and clean suite failure

The deep slot correctly returned all three held-out strings at 261,889 prompt positions. That request reused 130,685 and freshly processed 131,204. Service time 1,382.899 s, 95.081 new prompt tokens/s and 24.151 decode tokens/s. Across the first 22 direct grants, 507,838 inclusive prompt positions and 9,436 completions reconciled exactly. The Mac and reference both return 500 on unsupported medium rendering. All held-out probe bodies re-rendered at the original counts. Stopped the private split process with SIGINT and observed the four devices return to original free memory. Closed the reference forward and left the reference service healthy.

The first full discovery at ad11884 failed loading test_science. The new module named design shadowed the Phase I design in Python's shared import cache. The smaller targeted suite had passed. Renamed only the new file to treatments.py and verified both imports in the same interpreter. Rerun the full gate from a new archive. The change is independent of the broker, worker and prompts.

Single-device worker 0 loaded in 8.86 seconds. It reported a 262,144-position slot, 21,657.69 MiB of private model buffers, 2,720 plus 680 MiB KV, 63 MiB recurrent state and a 915 MiB compute buffer. Both initial controls succeeded. Its 738-token inverse reply decoded at 50.8 tokens/s. The single 8 Ki test overlapped loading the second replica and is recorded with that qualification.

## II-C.0 · Replica controls and field trajectory

A private process on each index 0–3 allocated 262,144 positions. With one, two and four simultaneous inverse requests, aggregate decoded outputs per service second were 48.864, 95.164 and 188.109. All three 8 Ki concurrency settings and all four independent 32 and 64 Ki slots recovered all three strings. At 65,281 positions each reused 32,381 tokens and decoded at 40.7–41.7 tokens/s. End-to-end latencies were 143.0–160.8 s. No assumption that a four-replica deployment gives 1M to any one actor.

Closed direct controls with 54 attempts (52 observed). A 262,169-position over-context request was rejected by the smaller Mac slot with HTTP 400. The intentionally interrupted stream stopped on its first delta. Release and idle queue were observed. Both retained full conservative usage and deadlines. All 54 re-rendered sizes agreed with preflight, all 52 reported sizes matched. The direct generation journal reconciled in the live dedicated project at 54 observations, including the two missing usage reports and three intentional length stops.

The five-grant field control used binary 6330e1f8 and worker 026e6952. The first grant produced a hypothesis and 14 measurements spanning the design. A script printed the exact law 70, 22, 46. The third turn’s submission included 11 measurements and one computation, so the measurement-only policy denied a true answer. On the fourth turn the subject repeated the correct answer with all 14 original measurements. No hidden grade was released. The independent field grader and both reproduced scripts agreed. Another eight measurements and a program followed. The final receipts remained unobserved at the horizon. Same instrument, separate counts for rejected correct targets and accepted support. First 59 generations and 271 redacted observations reconciled.

## II-C.0 · System order correction before wheel research

The field control exposed a cause of full prompt reprocessing. Pi renders Object.values of the recorded system sections. A new worker originally rendered preamble, model, cwd. A restored JSON object was sorted as cwd, model, preamble. No content was lost. First and second provider headers differed and second-grant cache hits were zero. Later usage included cache reads. All five field requests retained the original worker and these outcomes stand. Before the first pilot wheel generation, opt into stable_system on all new wheel arms. Reorder the pinned three sections during restoration and reject a changed system header in the Rust transport and independent audit. A first test found a second copy of these sections in the Pi compaction checkpoint. Apply the same restoration to that copy. No database, claim, template, sampling, or Pi source rewrite. Full-history and recent contexts retain every eligible injection in chronological order.

## II-C.0 · Pilot diagnostic decision

The first three turns of w660041-low used composite words. The original support rule takes only the first unknown operation and its tick suffix from a trace. Predeclare a separate post-hoc full-path information diagnostic to test whether this restriction obscures useful evidence. It will be offline, seed-blind at inference of possible transitions, and will never replace the II-B score. The fourth request proposed a 4,344-character Python script where the actual schema allowed 4,096. Pi requested a continuation after validation failed and the broker rejected it. The staged script did not execute. Keep the one bounded retry, without changing the common pilot design.

## II-C.0 · Diagnostic controls

All 104 integration tests plus the earlier gates passed the clean b992883 retry after renaming the Python module. A later system-order fixture included a real compaction, schema restoration and a separate 32-turn history with matched pricing. Only calibration research subsequent to the field control uses the ef410da worker.

The secondary all-path encoding agreed with both solvers and exhaustive enumeration on two restricted worlds. The first 11 words in the initial low trial excluded 37 targets but determined no individual positive edge. Added certificate sensitivity to removing one referenced observation, explicit program failures, and offline argument replay through Pi's pinned validation library. The next oversized script had 4,273 characters. Its three accompanying trajectory calls were structurally valid. None of that batch committed. A retry completed. Distinguish failed executions, invalid scripts, denied citations and legitimate scientific refutation.

## II-C.0 · First completed longitudinal subject

w660041-low finished 12 successful turns in 14 grants after two schema failures. All 74 historical turn occurrences, 249 tool argument occurrences and 37 prior-receipt occurrences matched. Zero system header drift under stable_system. At 20 distinct measurements, the primary certificate still identified zero positive edges. The offline full-path diagnostic identified A(0)=1. No discover action was submitted.

On manual inspection of its program outputs the researcher had printed three precise candidate counts. This led to an exploratory parser for labelled counts, forced entries and exclusions. Reproduced all eight script outcomes independently, including the three failures. The exact compatible permutation-pair counts after 11, 15 and 20 measurements were 1,728, 576 and 288, each matching a successful program. A(0)=1 and 50 exclusions on the other sources matched the last such output. Exclude the seven implied alternatives at the forced source from that figure. One genuine computational result is recoverable here even with zero supported filings. It is a specific finding about its program, not proof of hidden comprehension. Preserve both metrics.

## II-C.0 · First self-correction witness

The high treatment on 660041 acquired enough evidence for 10 transitions by turn six and all 16 by turn nine. Its turn-ten simulator used two incorrect assignments at sources 4 and 5 of A. The script's 22 literal observations matched earlier actual measurements. Two output mismatches appeared in the next provider input. With the same 22 literals, a revised script on turn eleven had both permutations exactly right and no mismatches. The reviewer-free turn twelve filed all 16 transitions with direct witnesses. Checked the two tables, reran both jobs and verified the mismatch receipt. This is a repair before filing, distinct from correcting a formally refuted claim. None of the scripts had access to the grader. Registered these three specific post-hoc case checks in cases.py. No selection of a preferred effort or comparative claim from one world.

## II-C.0 · Real owner loss before settlement

At approximately 22:24 UTC the waiting pilot command ended with status 143 during phase entry 94. No matching local user-manager or kernel OOM message identified the sender. The service logged cancellation of task 82076 and immediate slot release. All four workers then reported idle. Eight accepted turns remained verified. The event chain ended at dispatch sequence 314 with one live grant. The preceding quiescent state was 300. The expiry check correctly rejected a premature operator recovery. No quota correction, database edit or simulated clock advance on the real ledger.

Server counter changes since the preceding completed run, less the eight observed reports, left a difference of 22,734 cache reads, 1,460 fresh positions and 1,906 generated tokens. These are deployment differences only. Keep the reservation of 24,194 logical input, 4,096 maximum completion, one submission and 900 seconds. Preserve unknown usage. The missing timing receipt is separately reconstructed from the adjacent verified counters. Do not assign an invented duration, count or completed response. The v3 active clock conservatively includes downtime through phase recovery. The event-based controller clock excludes the unobserved interval following the last durable dispatch.

Reproduced the interruption on a disposable provider. A SIGTERM before settlement retained the priced grant and rejected premature recovery. True fixture deadline expiry and idle checks closed the reservation without releasing its charge. A new owner recovered, committed two turns and did not include the unknown reply. The same fixture passed in a transient user systemd unit. Future invocations persist opening counters and run as immediate, isolated user-manager jobs with no installed unit, automatic restart or timer. Preserve the original Rust binary and worker. Added the R1 sensitivity protocol before the real recovery. Live readback through the preceding completed study matched 1,020 observations with 85 generations.

## II-C.0 · Researcher timeline

Built a stand-alone, offline grant inspector over whitelisted columns of the compact tables. It distinguishes cumulative evidence sufficiency, supported filings, repeated logical input, fresh prefill, missing usage and shared branches. The numeric projection test rejected a markup-bearing actor name and excluded unapproved columns. Chromium checked the field trajectory at desktop and mobile widths with all five axes. The final bundle will also be checked across the complete series.

## II-C.0 · Owner recovered and R1 checked

After the 22:39:00.854 UTC deadline all workers were idle. Phase recovery released exactly one expired slot and retained the prior charged totals of 94 grants, 1,854,907 input, 99,193 output and 8,008,658 ms. Entry 94 retained its 28,290 institutional tokens. No actions committed. The verified resumed institution still had eight accepted turns and 29 artifacts. Request 95 succeeded with both tables on the ninth successful turn. The completed 12-turn trajectory retained all eligible prior state. A receipt file reports the interrupted timing interval separately. A readback matched all 98 generations and 1,429 observations, including the lost reply.

The run wrapper initially rejected a quiescent historical branch because its label remained running. This happened before opening a service session or generating. Accept a verified, non-pending running prefix with matching ledger. R1 then began at sequence 300, the exact prefix through the eighth turn. Request 99 matched the lost request's 24,194 rendered tokens and request body modulo the cold cache flag. It filed all 16 supported transitions with 2,522 completion tokens and an additional observation. The real retry had 1,945. Both continuations later tried an invalid memory scope named after the protocol. Keep these interface failures. Reconciled 1,524 redacted observations through R1 and verified 272 duplicate prefix observations were not resent. The second clean regression with recovery controls passed 108 CLI, 22 Rust, five post-hoc evidence tests and all legacy script checks.

## II-C.0 · Two routes to nonpublication on 660047

High recovered a working pair of tables in a final controlled computation. A previous printed pair had two incorrect cells. Its last receipt was never exposed. Xhigh spent turns two through eight on retrieval, computation and journal work. It measured all 16 target positions in a single batch on turn nine. The turn-ten execution printed both correct tables and that receipt entered the next call. On turn twelve a private observation contained all 16 correct targets, with no discover action. Neither institution earned a supported finding. The post-hoc output audit recognizes labelled vectors appearing on one line and distinguishes receipt exposure from terminal execution. Preserve this separation. Declared I1 after observing xhigh and before any matched interface generation.

## II-C.0 · I2 added before interface probes

All three primary institutions on 660047 ended with raw evidence sufficient for all 16 transitions and zero accepted filings. Low attempted both correct tables. Each evidence list included nine independent raw trajectory IDs sufficient for that operation, plus one computation with no bound inputs. The original denials remain. Use a second matched interface case from its prior cut at 367. The original and typed-validator arms still share the same public schema. Clarified arms in I1 and I2 will make the nonempty script-input condition explicit. A rehearsal copied six historical prefixes to scratch without dispatch. Four focused controls with a separate worker build passed. The unchanged ef410da worker remains pinned for the nine primary trials and two low-effort reference runs.

## II-C.0 · Trained reasoning-only stop

Entry 144, the sixth accepted turn of w660061-xhigh, had a complete stop, no text or action and 272 bytes of reasoning_content. On two later preparations the Rust gate refused assistant history drift at that turn. Both were refunded before any provider invocation. The pinned Pi OpenAI converter skips assistant messages lacking visible text and tool calls even when a reasoning field is present. Verified by an actual regression against the old worker, which stopped after one turn on the synthetic example. A non-generating Mac render retained a sentinel from an explicitly represented empty assistant with reasoning. A separate worker build restores this one known omission only, subject to the same frozen-history check. Tests retained the exact field across a normal restart and recent window and correctly excluded it behind a compaction cut. Keep the original bounded cohort unchanged. R2 is a separate technical-continuation arm. Do not impute the missing turn-twelve result.

## II-C.0 · Realized reasoning controls

The installed common/reasoning-budget.cpp uses an explicit state machine for closing a reasoning block. Its SHA-256 is edcae2ad5ed0b3268645ee6c12c7fc8359a99a98f63fec0d2418f5e987858a2c. It decrements a requested allowance, can wait for a complete UTF-8 unit and can re-arm on a new block. It also records a natural stop. These categories are evidence about termination. They do not supply a portable separate reasoning-token count. A narrow numeric extractor joined the four dedicated replica logs to actual entries through 158 by process, task order, prompt length, requested allowance and final slot position. Of the first 26 primary high requests, 23 had a forced end sequence. The single-device low count was 25 of 38, including a UTF-8 wait. Generalization is untested. This finding motivated E1. Record scope, predeclared order and resources before additional reasoning experiments.

## II-C.0 · Primary comparison and D controls

Across the nine independent executions blocked by three synthetic devices, none had a supported filing by turn six. Five had enough raw evidence to identify at least ten targets. Four later filed both complete tables. No partial-only positive grade. High reached 16, 0, 16 across 660041, 660047, 660061 and was the only setting with two observed positive worlds. The last xhigh arm was technically censored at six turns. It had enough evidence for 11 transitions at that point. Keep the primary results and distinguish a subsequent recovery continuation. One low subject correctly refiled after a pair of denials. At 660047 the same procedural mistake came too late for a further receipt.

Completed the independent second-world output and error checks. The new prospective scope and scaffolding design is in difficulty.py. Ran fresh non-generating SDK previews of all seven cases against the separately built candidate worker. The opening messages, actions, role, and sampling matched after removing just the declared objective and instruction. No changes to the original ongoing control worker. The full 7de43ff archive passed 112 integration tests, 22 Rust tests, five analyst-side solver checks and all historical controls.

## II-C.0 · Initial evidence freeze

The low effort, 316-thinking controls never stopped on length. Neither filed a result at cap 2,048 or 4,096. The normalized first-body digests matched. All 192 entries through those controls rechecked against the campaign meter. The prospective corrected adapter was then installed for R2 and further studies, SHA-256 acb49fd82a6c4a7e3d092f7276f9eb4e0750617e043026b36f8540e38e5a5894. This is the worker built from 7de43ff. It passed the clean historical suite. R2 retained the prior 272-byte field on the actual provider request and proceeded for six more turns. No filing. Separate R2 costs 135,831 input, 11,418 output and 336.710 s request occupancy. Live reconciliation through R2 matched 4,547 observations on 198 requests and no duplicates.

Added a four-actor controlled test in which three recipients see peer evidence, retrieve it, file with their own calibration and require the supplied trace to support the conclusion. Three supported submissions reduce to one result. Social analysis now records actual routes, first contact, directed evidence use, and whether the complete set of a peer's measurements is required under the submitted proof. No causal attribution.
