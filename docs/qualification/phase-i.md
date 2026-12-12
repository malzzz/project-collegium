# Project Collegium · Phase I engineering report

**2026-12-12 · Qualified for bounded, single-host fixture experiments.** The clean acceptance build used Git revision `db1c035`. The matched-grant analysis was added subsequently and used that same binary. See [build provenance](data/doctor.json) and the [engineering journal](../engineering-journal.md).

The institution ran with upstream Pi AgentSession, a Rust policy and scheduling process, a local append-only research log and isolated per-invocation workers. The most diagnostic demonstration was a matched branch. Removing a peer's diagonal observation led the recipient to run an extra experiment and fit the same rule one round later. The subject was scripted. This result qualifies an intervention mechanism. It provides no estimate of the benefit of any organization or model.

No authorized trained-model endpoint was supplied. All reported model behavior comes from a deterministic fixture, including tests that used a real HTTP server on loopback. No paid inference, production credentials, production databases, external telemetry or new system service were used.

## 1. Foundations and runtime selection

The [Pi investigation](runtime.md) compared the pinned 1.10.0 SDK, headless RPC and experimental Durable against executable controls. The SDK reconstructed an externally stored session, forked at a tool result, applied an extractive compaction, ordered steering before follow-up and accounted for fixture tokens. A marker injected by a context hook reached the HTTP server while remaining absent from persisted entries. A thrown provider hook still let the request through. An empty active tool list disabled the supplied tool and the model loop made an extra request. These last two results determined where spending authority belongs.

RPC accepted a prompt before its later settled event. It worked, with additional extension and process coordination needed for the same controls. Durable persisted a submission to SQLite, recovered after an abrupt process exit inside the model call, took another provider attempt, deduplicated the request ID and forked the result. Its task and conversation handling would be valuable for long-running tools. Its independent recovery scheduler would need coordination with our cross-agent ledger and branch transaction. We selected the SDK and placed the transport gate outside the Pi loop. No upstream edits and no second production runtime were needed. See [ADR 001](../adr/001-runtime.md) for source links, ecosystem review and limitations of the comparison.

## 2. Implemented controls

* **Authority.** A declarative reporting forest, profiles and optional member overrides choose roles, instructions, tools and models. Rust owns grants, transfers, process limits and admission. Manager and director decisions traverse the same SDK pipeline as research. The 11-agent institution exercised three approved transfers and three objective changes. A test also sent an ordinary message with no financial effect. Personal and group exploration resources have separate ledgers.
* **Agency.** Each member has a persistent Pi tree, personal journal, objective, outstanding receipts and logical artifact workspace. Hypotheses, revisions, directions, questions, abandonment, publication and validation are distinct records. Probe and journal actions require no manager approval. The scheduler supports bounded continuation, rest, pause, wake, cancellation, suspension and termination. Idle by itself does not complete an objective.
* **Communication.** Six channel policies provide isolation, reporting paths, group links, open distribution, selective exchange and directed federation. FIFO, priority, lexical relevance and manual attention are interchangeable. A delivered item can stay stored or deferred. An exposed item records exact text, message position, request digest and ticket. Subsequent responses refer to the exposure set. One manual-attention test produced two deliveries and zero exposures. The full institution's 35 exposures were matched to their actual serialized requests.
* **State.** The run stores a hash-linked event chain with semantic events and transaction deltas. The inspection CLI verifies the chain, replays the projected state and reconciles grants, artifact hashes and exposure positions. Model claims and interpretations remain separate from measured observations. Raw JSONL can be rechecked without the database. The optional offline OTLP projection filters payload content. Local shape and redaction tests passed. Live Langfuse ingestion remains untested.
* **Memory.** Individual, group and institution scopes can be disabled or restricted to specific readers and writers. The baseline supports lexical recall, recent-record injection, private extractive consolidation and access-controlled artifact lookup. In the integration run two agents consolidated private notes and resumed after changing one model. No private marker leaked into the other agent's wire body.

See [institutional controls](../architecture/institution.md), [durable state](../architecture/state.md) and [the ownership decision](../adr/002-ownership.md) for the implementation contracts.

## 3. Discovery qualification

The generated device computes a hidden three-term law over a field of 101 elements. Seed 73129 gave coefficients **55, 47, 61**. Researchers could isolate axes, test interaction terms and combine evidence. The Rust evaluator checked every one of 10,201 inputs. A separate Python calculation counted roots of an affine difference at each fixed first coordinate and checked each reported score. The reviewer control independently tested a published partial rule and an exact rule, recording one refutation and one verification. Other proposals remain unreviewed even when the offline grader knows they are exact.

### Six-round series

Each run had a 480,000-unit ceiling. Input and output are synthetic token estimates. The management column is a subset of total consumption. An exposure counts one recipient and one model request. The first exact fit uses zero-based round numbering.

| Design | Agents | Calls | Input | Output | Management | Exposures | First exact | Wall s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| H0 · individual | 1 | 6 | 13,982 | 428 | 0 | 0 | 3 | 3.29 |
| H1 · isolated | 8 | 48 | 111,720 | 3,424 | 0 | 0 | 3 | 7.34 |
| H2 · reporting edges | 11 | 66 | 179,405 | 7,458 | 57,110 | 57 | 3 | 10.85 |
| H3 · group links | 11 | 66 | 188,936 | 7,033 | 53,425 | 99 | 2 | 10.81 |
| H4 · selective federation | 11 | 66 | 204,670 | 8,009 | 55,046 | 115 | 2 | 10.85 |
| Open reviewer control | 12 | 72 | 240,488 | 7,990 | 65,219 | 278 | 2 | 10.98 |

All 324 calls completed. H4 recorded eight exchange searches and 16 exposures beyond the H3 count. The configured cross-group retrieval direction was east to west. The test checked the recipient side of the retrieved routes. The [clean run counters](data/discovery.json) include event heads and storage sizes. A development series with seed 9191 also passed the independent checker.

### Equal aggregate grant control

The initial six-round schedule leaves smaller populations with fewer opportunities. A second series fixed both grant count and size. Each condition completed 88 reservations of 17,920 units, totaling 1,576,960. The horizon varied to fit. There were no retries. Management paid from the same treasury.

| Design | Rounds | Actual estimated debit | Management | Compactions | Exact submissions | Distinct solvers |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| H0 | 88 | 270,033 | 0 | 14 | 15 | 1 |
| H1 | 11 | 212,008 | 0 | 8 | 16 | 8 |
| H2 | 8 | 225,825 | 68,166 | 11 | 8 | 8 |
| H3 | 8 | 235,137 | 64,033 | 11 | 8 | 8 |
| H4 | 8 | 252,991 | 65,885 | 11 | 8 | 8 |

Every condition recovered one distinct exact law. H0 submitted 14 repeated exact fits and H1 submitted eight. Extractive compaction can drop the numerical history the fixture uses to decide whether it has already fitted a model. Counting claims alone would reward repetition. Retain this negative result as a regression target for memory research. See [matched counters](data/matched.json) and [the design](../research/discovery.md).

The scientific interpretation is intentionally narrow. Equal grants do not equalize consumed tokens or time. The fixture's decisions depend on the available channel, agent outcomes within a run are correlated, and two synthetic seeds provide no meaningful estimate of organizational quality. There is no ablation isolating management from population size in the H1 to H2 comparison.

## 4. Counterfactual intervention

At round 2, event **84**, researchers a1 and a3 had a common pre-intervention history. Agent a1 had measured both axes. Agent a3 had published the diagonal measurement as m00000002. A control, a withholding branch and a second control copied the identical verified prefix. The operator changed only a1's incoming route for that publication in the treatment. The active control queue starts fresh on each branch.

| Branch | Diagonal exposed | Own measurements by a1 | First exact round |
| --- | --- | ---: | ---: |
| Control | Yes | 3 | 2 |
| Withheld | No | 4 | 3 |
| Repeated control | Yes | 3 | 2 |

The repeated control cited the same three artifact identifiers. The withheld trajectory substituted a new own measurement. The parent was unchanged. The [branch record](data/branch.json) contains state and event hashes. Separate integration tests checked delayed delivery, sender-field masking, replacement, supplied summary and refusal to edit previously exposed mail.

Only committed state is restored exactly. The deterministic control reproduced the measured trajectory, while IDs and timing of fresh executions can differ. No stochastic provider RNG, server cache, live process, or external side-effect state was restored. Withholding one route does not block alternate channels. See [recovery and branching](../architecture/recovery.md).

## 5. Reliability and adverse evidence

The clean archive passed the three upstream runtime probes, **9 Rust tests and 26 black-box CLI integration tests**. The latter took 52.925 s. Formatting and Clippy with warnings denied passed. The black-box tests launch the compiled Rust program and the actual isolated TypeScript Pi worker. The clean qualification command was `scripts/qualify.sh runs/acceptance --bench`. See [test sources](../../tests/), [Rust policy tests](../../crates/collegium/src/tests.rs) and the [runtime probes](../../packages/pi/probe.ts).

| Boundary exercised | Observed behavior |
| --- | --- |
| Worker killed during provider I/O | No incomplete action committed. Bounded retry advanced the agent. |
| Orchestrator killed during inference | Writer exclusion held. In-flight branching failed. Resume charged 6,512 reserved units for the uncertain call and 26 reported on retry. |
| SQLite rejection before dispatch | No provider request. The next process released the unsent reservation. |
| SQLite rejection after staging | The transaction rolled back. A staged journal call had no effect. Resume retained measured usage and committed one note after retry. |
| HTTP 503 and truncated response | Each attempt incurred one conservative charge. Two attempts exhausted the configured retry allowance. |
| Missing usage and reported overrun | Unknown usage debited the reservation. A 6,600-unit report against a 6,512-unit grant recorded 88 excess units. In a single-slot wave the subsequent unsent grant was fully refunded. |
| Tool failure and excessive batch | Unknown and malformed tools could not make a second provider request. A batch above four staged calls committed none. A request over the configured input estimate never reached HTTP. |
| Controls and idle state | Pause, wake, permanent cancellation, active suspension and stop were applied at boundaries. Two idle turns stopped at their explicit limit. Terminal mutations failed. |
| History integrity | Update and delete triggers rejected mutation. Independent export verification rejected a changed field. Six branch variants checked prefix equality, recipient inputs and parent immutability. |
| Scheduling regression | A slow first call initially prevented unrelated dispatches. The corrected implementation filled the other slot while preserving deterministic roster-order settlement. |

These are process-kill, controlled protocol and transaction-failure tests. They do not simulate physical disk loss, power interruption, a networked database partition, hostile kernel behavior or a malicious database owner. No guarantee of exactly-once inference or arbitrary external side effects is made.

## 6. Performance and isolation

The clean 16-researcher benchmark used two rounds and two trials at each concurrency. Throughput ranged from 1.891–1.900 turns/s at one slot to 19.298–19.508 at sixteen. Across all ten runs the actor and ticket keyed request-body digests were identical. A larger case reached 64 logical agents on 16 slots, 512 turns in 23.701 s and 5,533 durable events. A separate verification command took 110.17 ms. An earlier development build was slower. The [performance note](performance.md) gives both series, latency percentiles, limitations and machine-readable evidence. These rates include fresh processes and SQLite. They are not measurements of GPU model speed.

Workers have a new disposable filesystem and PID, mount and network namespaces. The tests confirmed separate files, hidden host test data, no inherited test variable, a read-only adapter and an unreachable host loopback listener. The only durable workspace operations are Rust-authorized tool effects. The operator, broker, Linux kernel, installed runtime libraries and local database remain trusted. The boundary has not been qualified for adversarial arbitrary code, resource-exhaustion resistance or multi-tenant use. The per-process V8 heap setting is not a whole-system resource bound.

The optional provider transport permits only operator-enabled unauthenticated HTTP on 127.0.0.1 at a declared port. It disables redirects, proxy use and implicit retries. A model cannot select a network target. This narrow transport was exercised against owned mock endpoints. The systemd unit passed static verification with the release executable path substituted. It was never installed or launched.

## 7. Scope choices, debt and next work

1. **Single-node storage.** SQLite supplies an atomic institution boundary and self-contained development setup. Replay is in memory and branch copies are linear in history size. No PostgreSQL failover, Redis, distributed locks or multi-host scheduling were implemented. Measure history and writer pressure before introducing them.
2. **Scheduling.** Cold starts protect isolation but impose latency. Complete SSE is buffered before Pi consumes it. Actions are staged and authoritative receipts arrive on the next ticket. Steering, cancellation and managerial decisions take effect at valid boundaries. A slow participant can still delay the end of its wave. Roster order can bias competing requests.
3. **Accounting.** Actual input tokenization can differ from the byte estimate. Observed overruns close further dispatch, but outstanding work and inaccurate or absent provider usage prevent a hard bound on true overspend. Record provider/tokenizer behavior before a trained-model campaign. Grant fragmentation can strand residual funds. A manager may leave an exploration pool idle.
4. **Scientific access.** The local operator can inspect all private material. The export is as sensitive as the database. Identity masking covers the sender field. Alternate routes, copied text and accumulated personal memory can reveal a finding or its source. Offline summaries can erase numerically important details. These mechanisms require explicit experimental controls.
5. **Next experiments.** Use named Qwen4 model keys only after an authorized local server is qualified for tokenization, tool calls, failed requests and sampling provenance. Attach Alchemical Rabbit behind scoped storage and consolidation, with snapshot and access checks. Evaluate CLEF as a shadow attention scorer before allowing selections. Test voluntary Pub Night participation and delayed evidence using blinded, replicated and counterbalanced designs. See the [roadmap](../../ROADMAP.md).

The matched extension also passed on [seed 9191](data/matched-9191.json) with the independent rule **35, 87, 55**. It showed the same repeat-count pattern. This is a property of the scripted control and its history handling. Any claim concerning a trained model or a superior organization remains outside this qualification.
