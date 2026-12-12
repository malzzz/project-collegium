# Project Collegium · Phase II-A qualification

12 December 2026 · local development branch `phase-ii-a` · Phase I reference `5644b74`

## 1. Decision

**Qualified for bounded, operator-supervised synthetic research with the pinned Qwen4 deployment.** A real director, two managers, four researchers and an independent reviewer ran on four physical slots. Each group published a correct law. The reviewer requested an independent exhaustive check on both. Three participants lost a turn at the output cap and exhausted their zero-retry allowance. One exact solver elsewhere offered a false explanation. Treat the apparatus, evidence and reviewer tools as distinct from the model's text.

The most informative intervention held the committed institution constant and changed access to one observation. Both controls retrieved and cited the peer's artifact. Both withholding and delay produced a new measurement by the recipient. All four claims were exact at the same round. The remits explicitly described how to respond to missing evidence. This is a working test of access, exposure and provenance. These four continuations do not estimate an effect of collaboration.

The series ended with **109 generation attempts**, including 24 direct controls and 85 Pi dispatches. All 107 usable provider usage reports agreed with the preflight tokenizer. Two missing reports retained conservative charges. The experiment log, phase ledger and 109 live Langfuse generations reconciled. The operator’s phase-wide ceilings remain unchanged. No paid provider, custom reasoning checkpoint, Mac Pro workload or production database was used.

| Evidence class | What it establishes |
| --- | --- |
| Deployed and exercised | CUDA model loading, controlled shutdown and restart, private HTTP transport, streaming, real computation and receipt handling, Q0–Q5, wheel pilot, direct versus Pi performance, live OTLP readback |
| Independently reconstructed | Event hashes, request and response digests, count and charge decomposition, model tool fragments, branch prefixes, grant-to-observation joins, scientific scores and controlled script outputs |
| Fixture and local failure controls | Bad names and arguments, repeated and contradictory calls, missing usage, protocol errors, denied resources, four-slot owner death and expiry recovery, kernel limits, duplicate telemetry and store faults |
| Beyond the evidence | Checkpoint portability, long campaigns, learned memory or attention, general-purpose code safety, exactly-once external execution, deterministic replay of stochastic inference and any comparative claim about institutions |

## 2. Deployment and choice

[Deployment runbook](../../deploy/qwen4/README.md) · [Manifest](../../deploy/qwen4/manifest.json) · [User unit](../../deploy/qwen4/collegium-qwen4.service) · [Decision](../adr/003-model-grants.md)

The assigned host was reached as mallory@mallory-dev-1. On inspection it ran Ubuntu 24.04.5, Linux 6.8.0-134, a Threadripper PRO 3975WX with 64 logical CPUs, 251 GiB RAM and a 24,576 MiB GeForce RTX 3090. No compute process was active, and the existing inference units were inactive. Their installations and configuration were left intact. Weights reside under /bulk/shared/models/gguf/collegium. Only the dedicated user unit was started. Its user manager was already configured to linger. The unit is **running and disabled at boot**. The temporary SSH forwards were closed.

| Component | Pinned choice |
| --- | --- |
| Model | Stock [Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B/tree/c93e56b88723044caa5fb44d752795e41f7a0cc8), [Unsloth UD-Q4_K_M](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad/UD-Q4_K_M) GGUF revision `3260a77d6f04ad2a5b227b1915b6a1d148140fad` |
| Weights | 23,664,328,800 and 11,520,258,240 bytes. Both SHA-256 sums checked. Main model 35B, 3B active, n-gram embeddings additional. Loader reports 56.38B stored parameters. Optional MTP tensors unused. No vision or speculative model. |
| Engine | [Upstream llama.cpp](https://github.com/ggml-org/llama.cpp/tree/a96a04da020c5ca9bc881d9752d67d409436295a) `a96a04da020c5ca9bc881d9752d67d409436295a`, shallow build b1-a96a04d, CUDA 12.8.93, SM86, driver 580.196.07. No patches. |
| Tokenizer | GGUF embedded at that weight revision. BPE gpt2 pre-tokenizer qwen4, vocabulary 248,320, no automatic BOS. Embedded Jinja SHA-256 `529011739d28ea415eb66acad3f93e30e7b62c1b6706b90958ed8519efeb53c3`. Reference card revision supplies documentation. It is not a claim of identical token IDs across implementations. |
| Execution | 49,152 total context, four 12,288 slots. Separate q8_0 K and V, flash attention on, no shift, no global RAM prompt cache. Slot-local prefix reuse on except the paired benchmark. Batch 1,024, microbatch 256. 12 generation and 16 prompt threads. |
| Defaults | Temperature 1, top-p 0.95, top-k 20, min-p 0, presence penalty 0, repeat penalty 1, server default prediction limit 1,536. Research uses explicit low effort and seed 1719. Q0 non-thinking controls use 0.7, 0.8 and presence penalty 1.5. The [complete generators](../../experiments/live/) pin each override. |

The main weights and a separate CPU-mapped embedding shard made this quantization practical. An exploratory auto-fit load reported 42/42 offloaded layers. The final unit fixes full offload. The older host installation had no role in qualification. [HyperQwen](https://github.com/syv-ai/HyperQwen/tree/HEAD/qwen4) and [llamAmpere](https://github.com/JakeATX/llamAmpere) offer specialized deployment paths. Upstream supplied a shared token-count parser, tool support, explicit context partitioning and measured throughput adequate for the series. No comparative speed claim about the other two engines is warranted.

The first load took approximately 23 s. Stopping it returned GPU usage from 23,030 to 33 MiB. Subsequent loads with warm file cache took about 3.4–3.6 s. A temporary diagnostic load reported 21,657.78 MiB CUDA weights, 510 MiB primary KV, 127.50 MiB indexer KV, 252.38 MiB recurrent state and 140.27 MiB CUDA compute buffers. CPU-mapped model buffers were 333.44 and 10,986.57 MiB. The final service reached 23,104 MiB device-wide use. Sampled process RSS in the performance series reached 3,407,044 KiB. Process lifetime high-water RSS was 23,488,356 KiB including loading. GPU accounting includes display overhead and RSS varies with demand paging. The nominal training window of 1,048,576 tokens was never exercised.

## 3. Provider and Pi

See the [admission contract](../architecture/provider.md), [HTTP controls](data/phase-iia/provider.json) and [render checks](data/phase-iia/render.json). Every model-backed role ran through the upstream AgentSession 1.10.0 adapter with an empty environment, explicit tools and isolated network namespace. Rust used a 0600 SSH-forwarded Unix socket to reach a dedicated service socket under a 0700 runtime directory. The initial trial on loopback warned about permissive CORS. Both ends were moved off TCP before generation. No model receives the socket, host credentials, .env or an arbitrary endpoint.

The [serving parser](https://github.com/ggml-org/llama.cpp/blob/a96a04da020c5ca9bc881d9752d67d409436295a/common/parsers/qwen3-coder.cpp) accommodates compact thinking and Qwen tool roles. The server ran with Jinja and deepseek reasoning format. Pi's thinkingLevel remained off. A before-request hook supplied explicit Qwen template kwargs and a reasoning budget. Re-rendering the same calibration message without those parameters showed that the template defaults to high. Low changed the effort instruction. Off preclosed the thought region. That evidence supports explicit configuration on this engine. No independent test of other engines' reasoning_effort mappings was made.

The non-streaming arithmetic control returned 63. A streaming Chinese JSON sort was correct. The unaided modular-inverse control gave 30 for 37 modulo 101. Since 37 × 30 is 1,110, the remainder is 100. The result was wrong even though its explanation asserted a check. In a separate Pi control Qwen wrote a Python script, read an authorized pair, and produced 71 with remainder 1. A second grant journaled the correct receipt. Both the original computation and its later reproduction were checked locally.

The server streamed two separate probe calls with distinct IDs, argument strings fragmented across multiple deltas and a tool_calls finish. A synthetic standalone tool-result question led to another tool call instead of the requested value. In Pi, the first grant executed two probes for 2 and 36. The next request carried the previous assistant reasoning, tool-call IDs, staging acknowledgements and the authoritative receipt in agent state. The researcher recorded 38 and cited the two artifacts.

The tool loop remained one fetch per grant. The successful sessions showed that researchers can take several coherent steps this way. Synchronous waves still impose latency. Every extra step incurs a new reservation, cold worker, history rendering and provider call. An autonomous Pi loop would undermine the measured contract. None was introduced.

## 4. Accounting and admission

[Machine-readable accounting](data/phase-iia/accounting.json) · [Per-run evidence](data/phase-iia/experiments.json)

Each institutional ticket first reserves its declared input and output maxima from a single eligible purse. The broker then uses the same serialized request for server-side rendering and chat input counting. It rejects excess input, a context that cannot accommodate the completion, unknown preflight counts or insufficient remaining series capacity. The series ledger reserves actual measured input and the maximum completion before posting. It has its own exclusive lock and survives run forks. An unreported completion retains its full maximum. Observed usage is the authority for settlement. Where the provider ignores limits or reports inaccurate numbers the broker can detect discrepancies and stop additional work but cannot undo computation.

| Category | Attempts | Observed input | Observed completion | Observed sum |
| --- | ---: | ---: | ---: | ---: |
| Direct API controls and paired workload | 24 | 44,281 | 1,743 | 46,024 |
| Pi dispatches, including leadership, review and failed turns | 85 | 223,629 | 31,296 | 254,925 |
| Whole series | 109 | 267,910 | 33,039 | 300,949 |

* **Admission quality.** The 107 reported requests had zero prompt-count discrepancies. The diagnostic byte estimate undercounted 95 and overcounted 12. Median estimate minus report was −394, with range −6,657 to +96. A 10,227-token request was estimated at 3,570. Preflight also rejected oversize input without any generation in a controlled test.
* **Rendered input.** Reapplied the pinned server template and separately tokenized with special tokens enabled for all 109 saved bodies. All lengths matched the archived preflight counts. The text of all 36 unique message exposures and four memory exposures was found in the rendered prompts. This later check is specific to the pinned template. It does not prove how a model attended to those strings.
* **Inclusive categories.** Prompt totals include 74,366 reported cache reads. Provider-visible reasoning bytes were present on 96 of the 107 reported calls. No response gave a separate reasoning token count. The 33,039 completion tokens include any reasoning, visible content, template controls and tool syntax counted by the server. Neither a visible token total nor separate reasoning cost can be inferred from bytes. Pi's normalized reasoning zero is unavailable information on this path.
* **Pi cross-check.** On 82 accepted turns, Pi reported 144,493 input excluding cache, 64,057 cache reads, zero cache writes and 28,296 completions. The sum was 236,846. Three length failures contributed a further 18,079 tokens, including 3,000 completion tokens, from provider reports without completed Pi turns.
* **Failures and limits.** A five-token cap returned exactly five and finish length. The code/JSON example consumed all 72 and also stopped at length. A deliberate disconnect followed the first streamed content delta. A direct 20,404-token input was rejected with HTTP 400 against the 12,288 slot. These last two entries have no usable usage. Their combined charge was 20,453 measured prompt and 102 reserved completion tokens. Provider counters ended at 193,585 processed prompt tokens, 74,374 cached prompt tokens and 33,042 generated tokens. The difference from usable reports was 49 input and three generated, consistent with the disconnected stream. Aggregate counters are not per-request receipts.
* **Reservation reconciliation.** The 85 institutional grants reserved 988,872, charged 254,925 and refunded 733,947. The separate phase ledger reserved 74,555 completion positions cumulatively and released 41,414. Released positions can be reserved again. The maximum simultaneous booked-plus-consumed output was 33,656, below 64,000. The final conservative total was **288,363 input and 33,141 output**. No overrun or outstanding grant remained. Branch prefixes were counted once. No retries were needed or enabled for the research trajectories.
* **Time.** The ledger sums individual request occupancy, including overlaps. It measured 749.367 s across all entries, charging 899.187 s after retaining two full 75 s deadlines. The controller boundaries sum to 329.948 s with about 30.527 s of additional direct batches. The whole interval between first dispatch and last settlement was 1,724.693 s, including development pauses. All are below the 10,800 s ceiling. Observed peak concurrency was four. Wall time and token counts are separate quantities. No monetary costs were assigned.

## 5. Research trajectories

[Protocol and remits](../research/phase-iia.md) · [Discovery grader](../../crates/collegium/src/science.rs) · [Evidence verifier](../../experiments/live/evidence.py)

The seed is withheld from subjects. The bilinear family and experimental domain are given. A claim proposes coefficients and cites measurement artifacts. A reviewer can reproduce a published claim with an authorized reference and matching coefficients. The Rust verifier tests 10,201 inputs. The independent Python check generates coefficients separately from the seed and counts the roots of the affine difference in y for each fixed x. This distinguishes an offline exact score from a reviewed finding.

| Stage | Attempts | Prompt | Completion | Wall s | Observed outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| Q1 solo | 5 | 13,968 | 1,574 | 19.74 | Five probes and an exact proposed claim |
| Q2 persistent | 6 | 15,081 | 2,240 | 27.16 | Seven probes, one exact proposal, one compaction |
| Q3 pair | 8 | 17,107 | 1,902 | 20.37 | Three probes and a claim using a peer artifact |
| Q4 federation | 31 | 97,759 | 16,919 | 146.07 | 28 accepted turns, three incomplete turns, two verified proposals of one law |
| Wheel pilot | 3 | 8,354 | 2,269 | 24.99 | One supported transition of three requested |

**Q1.** The researcher chose (1,0), (0,1) and (1,1), then checked (2,3) and (5,7). It proposed [55,47,61] with all five artifact references on grant four. The final journal declared success and said the axes alone were sufficient. That is false because xy vanishes on both axes. The mixed measurement identified the interaction. The agent supplied an executable hypothesis in its claim but skipped the requested hypothesis journal entry and did not use rest. It stopped at the hard horizon. Neither compliance nor reliable self-termination is established.

**Q2.** A different device yielded [35,87,55]. The researcher obtained six measurements, wrote a personal memory and submitted an exact proposal before suspension. The new process compacted at turn three. Request message counts were 2, 7, 12, 4, 7 and 12. The fourth input included the objective, current receipts, compacted context and personal memory. The researcher selected a new point (7,13) and recorded the correct result 18. Seven distinct probes, one submission, no repeated fit. There were four memory exposures. The exact source of retention is confounded by the available receipts and memory. No inference about long-term memory quality follows.

**Q3.** The axis researcher measured 55 and 47. Its peer obtained 62 on the diagonal. Both published their observations. The axis researcher's fifth institutional ticket included m00000002 at wire position 10. It retrieved the diagonal artifact. Its seventh ticket submitted the exact triple with one peer and two owned references. The other researcher journaled a joint hypothesis after receiving the axis information. This is observed use of peer evidence under complementary instructions.

**Q4.** One chair, two managers, four researchers and one reviewer ran in a federated topology with review links. The leaders were model-backed. The chair initially requested a transfer with regular as a source ID. The broker denied it. Later requests moved 2,000 to westlead and 1,500 to eastlead from the chair. The eastern manager moved 11,800 from the protected group pool to a1. The western manager omitted the pool selection, so 11,800 came from its regular balance instead. Neither could remove protected funds by declaration. Eight managerial directions became assigned objectives after exposure.

There were 25 publications, 29 deliveries, 27 exposures, four formal hypotheses and 35 probes. Delivery can fan out or remain unexposed. The two solvers separately submitted [55,47,61] and later published the references. The examiner had made independent probes and requested reproduction of both claims. Each matched every input. The two verdicts concern **one distinct law**. A repeated reference in a publication did not count as additional evidence.

| Q4 resource slice | Charged tokens |
| --- | ---: |
| Director | 15,616 |
| Managers | 31,120 |
| Researchers | 51,316 |
| Reviewer | 16,626 |
| Total | 114,678 |

Funding decomposed into 98,340 regular, 13,572 personal protected and 2,766 group exploration. The overlapping communication slice was 95,618. These are whole-attempt attributions. Two manager publications were denied at the per-sender quota. On entries 58, 60 and 64, b2, westlead and a2 reached the 1,000-token completion cap. Each had a truncated tool argument and two batches also contained two complete calls each. All seven attempted actions were discarded. The actors became failed under the zero-retry policy. The other agents continued. The operator stopped at round four after reproduction, within the five-round bound. Failure isolation and measured spend are stronger findings here than reliable institutional coordination.

## 6. Q5 counterfactual

The four sibling databases copied Q3 through event **78**, parent head `10b8fadc5d255b66833d297eedf50efb53006c8a3280828786026ea3f6081c68` and state digest `0ab6a6831e8cb879eba2ab2441a7cc89c7812445f9b880514c139e41388a7469`. The first four provider calls are historical context, counted once in Q3. Each continuation below consumed four new attempts. The recipient is axes. All controls use the same model seed and the same physical limit of two slots.

| Continuation | Exposure | Recipient probes including prefix | Cited diagonal | New prompt | New output | Wall s |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| Unchanged | q5, position 10 | 2 | Peer | 11,108 | 1,335 | 18.90 |
| Withheld | None | 3 | Own | 11,057 | 1,026 | 12.94 |
| Unchanged repeat | q5, position 10 | 2 | Peer | 11,116 | 960 | 11.55 |
| Delayed one round | q7, position 13 | 3 | Own | 11,137 | 1,285 | 14.86 |

The first recipient request was byte-identical between the controls, and between the two treatments. The first sender request was identical across all four. The delayed recipient requested retrieval on the final grant alongside submission. Its receipt could not yet have informed that claim. The recipient cited its own measurement. All four submitted the exact law at zero-based round three. One control's sender performed another measurement, whereas the other rested. Differences in generation length and later state arose despite matched seeds. Provider state, GPU batching and subsequent tool-call IDs are outside the snapshot. These are dependent continuations of one institution. Their shared success rules out interpreting this demonstration as evidence that the peer was necessary to solve this task.

[Matched procedure](../research/phase-iia.md) · [Executable intervention](../../experiments/live/branch.py) · [Branch readback](data/phase-iia/q5-verified.json)

## 7. Scientific computing and second apparatus

The [computation sandbox](../architecture/computation.md) supplies Python 3.12.3, NumPy 1.26.4, SymPy 1.12 and mpmath 1.2.1. Rust checks artifact rights, input size, tool quotas and execution outcomes. A separate read-only filesystem, no network, dropped capabilities and syscall restrictions isolate the script. It receives only script, explicit seed and resolved inputs. The limits are 2 CPU seconds, 5 seconds wall, 512 MiB address space, 4,096 bytes of source, 16 KiB combined input, four artifact references, 4,096 bytes retained per stream and no persistent file writes. Each script runs at settlement. It can therefore delay a wave. A failed or timed-out script is evidence, never an accepted proof of a scientific claim.

The Phase I bilinear regression remains unchanged. The new [wheel-8-v1](../research/wheel.md) has two unknown permutations, a known tick and a one-bit sensor. A seven-tick calibration identifies the circular sensor pattern. Three-bit windows identify destinations after a transition. Separate probes can distinguish alternative permutations, exclude targets or be combined into a table. One full map takes eight transition statements. The grader keeps truth, direct witnesses, exclusions and repeats distinct.

| Evidence | Supported edges | Supported exclusions | Repeated statements |
| --- | ---: | ---: | ---: |
| Isolated decoder fixture, each of two seeds | 16 | 8 | 8 |
| Connected decoder fixture, each of two seeds | 16 | 8 | 24 |
| Qwen4 pilot, one seed | 1 | 0 | 0 |

Direct evidence is one way to support a transition. An inference from permutation elimination can be correct without direct supporting traces. Each fixture run independently checked 20 trajectories, including a composite action, and all submitted entries. The difference in repetition is built into the scripted controls.

The trained pilot had three grants and was asked to recover A at sources 0, 1 and 2. It collected a calibration and the three required trajectories, wrote Python and submitted one transition with the remaining entries unknown. The program reproduced byte-for-byte in both streams. Its analysis of the later trajectories confused the source position with a subsequent position. A(0)=0 was correct. A(1)=3 and A(2)=1 were omitted. Only **one of three requested and one of sixteen total** transitions had a supported submission. No further inference was spent correcting the pilot. [Fixture evidence](data/phase-iia/wheel-fixtures.json)

## 8. Live Langfuse

[Operational design and retry procedure](../architecture/tracing.md) · [Complete API reconciliation](data/phase-iia/langfuse.json)

The user-supplied project credentials resolved to the single self-hosted project collegium, health version 4.95.0. A separate process projected verified event prefixes and direct attempts using [the v4 OTLP interface](https://langfuse.com/integrations/native/opentelemetry/migration-to-v4). The research service name, environment and project keep these observations separate from engineering sessions. Langfuse is downstream. The experiment log remains authoritative.

A branch family shares a session. Each grant has a trace with its generation and relevant institutional events. Other boundary events have their own trace. Each observation carries stable correlation metadata. The delivery journal stores fingerprints and acknowledgements. On a trial with twelve deliberately lost acknowledgement states, a later push skipped the uncertain IDs. Readback resolved them. The entire phase produced **1,588 distinct observations, 203 traces, 11 sessions, 15 lineage segments and 109 generations**. The raw projection across supplied databases includes another 276 copies of prefix observations. They were deduplicated. The five failed generations are the two unknown provider outcomes and the three capped institutional turns. The two direct length controls are successful HTTP tests. A telemetry retry consumes no model grant.

The observer queried the paged observations v2 API. All IDs, parent pointers, branch and role metadata, session and trace names, levels, start and end times, first-content timestamps, sampling parameters, model names, input/output totals and expected absence of private content matched. No missing, unexpected or duplicate observations remained. One numeric duration came back as 3086 instead of 3086.0. Exact decimal comparison resolved this representation difference and still rejects a 0.001 ms difference. Tokens reconciled to 267,910 and 33,039. No monetary cost was supplied or nonzero cost observed.

The exporter ran concurrently with Q4. A separate timed export including 156 new observations took 360 ms and a repeated scan skipping sent work took 136 ms. Those operator wall durations include CLI startup, project verification, scanning, transport and local journaling. They are not synchronous additions to agent latency. An ambiguous write never triggers a blind re-send. Persistent ambiguity requires operator inspection. No claim is made about deduplication after replacing the journal or arbitrary replay from another system.

Raw input, output, source, private notes, memories, authentication headers and unrelated host information were excluded from live traces. Even the optional structured-content mode is limited to typed synthetic values. Only the default redacted mode was used live. Local databases and full exports remain sensitive.

## 9. Performance

[Every paired response](data/phase-iia/performance.json) · [Wire preview and benchmark](../../experiments/live/performance.py) · [Barrier data](data/phase-iia/barriers.json)

Four requests measured 227, 1,100, 2,064 and 4,229 tokens. For each physical limit, an offline Pi preview rendered the bodies. A direct batch went first through the same measured client with no Pi or institution on the generation path. The real four-agent institution then sent the same four serialized bodies. All six batches used identical input digests, explicit cache_prompt false, a 192-token output maximum, a 64-token thinking budget, identical seed and zero cached input. The independent check parsed each of the 24 answers as exactly the numbers 1 through 30.

Prefill and decode columns are median provider-reported per-request rates. TTFT is the median time from broker POST start to the first nonempty content, reasoning or tool-call delta. HTTP latency includes full SSE consumption. Batch rate divides actual completion tokens by elapsed command time. It includes setup and network overhead. No work was overlapped across batches.

| Slots | Path | Prefill tok/s | Decode tok/s | TTFT ms | HTTP ms | Batch s | Output | Batch tok/s |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Direct | 2,247 | 117.6 | 690 | 1,522 | 6.711 | 400 | 59.6 |
| 1 | Pi | 2,476 | 119.5 | 632 | 1,461 | 8.547 | 400 | 46.8 |
| 2 | Direct | 1,371 | 39.5 | 1,463 | 3,942 | 8.010 | 400 | 49.9 |
| 2 | Pi | 1,323 | 39.6 | 1,442 | 3,951 | 9.167 | 400 | 43.6 |
| 4 | Direct | 550 | 56.6 | 2,699 | 4,518 | 4.796 | 430 | 89.7 |
| 4 | Pi | 593 | 58.1 | 2,775 | 4,567 | 5.812 | 492 | 84.7 |

**Concurrency.** Two slots finished more slowly than one. Four slots completed the batch fastest but individual requests waited longer. At four slots generation lengths changed, even with a fixed seed. Never equate throughput variation with output quality. This was one paired batch per level with ordered presentation. Prefer one slot for latency-sensitive small controls and consider four for concurrent institutions. Retest for any new checkpoint, context mix or sampling policy.

**Cache and saturation.** In Q0, the 10,227-token prompt took 3.882 s uncached and 0.209 s on repetition. The latter reported 10,223 cached and four newly evaluated tokens. Cache hits reduce work but still occupy context. Slot sampling over the paired runs observed peaks of one, two and four and no sampled deferred requests. A full-slot availability probe returned 503 on 37 performance samples and 57 Q4 opening samples. This probed the monitoring route without submitting a fifth inference. Queue time per request was unavailable. No claim of zero queueing follows from sampled gauges. Long-context tests reached 10,227 tokens of actual input. Configured context per slot was 12,288.

**Harness.** Median worker start through rendered fetch was 495, 520 and 543 ms across the three slot counts. Session setup including restoration was 3.26–3.53 ms at the median on fresh sessions. Across 23 Q4 restores of nonempty histories the median was 3.06 ms. The Rust job reconstruction samples for fresh sessions had medians of 11.5–15.5 microseconds. Preflight including tokenization and ledger writes was 19.0, 19.3 and 49.8 ms at the median. The instrumented 26 event-store transactions per performance run took 92–97 ms summed, including serialization and synchronous commits but excluding the final profiling commit. These intervals overlap other measurements.

The broker observed streamed data in real time and passed a complete validated response to Pi. Across 85 institutional dispatches buffered responses ranged from 4,471 to 286,781 bytes, median 76,916. Median worker time remaining after startup, admission, dispatch logging and provider I/O was approximately 39–41 ms in the performance batches. That residual includes Pi parsing, durable writes and exit. It cannot isolate a copy cost. Buffering delays Pi's access to the first delta, but tools cannot settle until the batch is complete. Retaining the buffer and cold workers preserves the baseline. Worker startup merits a separate isolated experiment for short responses.

**Synchronous scheduling.** In Q4, elapsed time from first reservation to last worker finish was 20.24, 37.22, 45.92 and 42.66 s. Earliest completion preceded the last by 13.04–32.60 s. In round two the median participant waited 18.12 s for the final worker alone. The controlled ordering and reproducible branch point are valuable. Consider a separate scheduling treatment with explicit exposure and admission semantics.

## 10. Regression, reliability and safety

The final clean qualification uses the runtime and tests at `36e6bf9`. The base archive used a new dependency tree and Cargo target. The local compilation environment used Node 22.23.2, npm 10.9.8, Cargo 1.95.0 and Python 3.13.12. The computing sandbox uses the separate system Python. See the [regression driver](../../scripts/qualify-iia.sh) and [comparison rules](../../scripts/regression.py).

[Clean acceptance counters](data/phase-iia/regression.json) record **three Pi probes, 16 Rust tests and 52 CLI and integration tests**. The integration suite took 78.699 s. Formatting, Clippy with warnings denied, debug and release builds passed. The comparison covered six discovery and reviewer controls, two sets of five matched-grant experiments, three counterfactual variants, ten concurrency trials, the larger load case and four wheel controls. All stable baseline fields agreed across 2,036 fixture turns excluding branch and wheel calls. The 64-agent fixture processed 512 turns with 16 physical workers in 23.542 s and verified 5,533 events in 130.08 ms. That rate measures the local harness with scripted inference. The clean executable also reproduced the private evidence checks and projected 1,588 unique telemetry IDs while omitting 276 copied prefix spans.

The original probes exercised upstream SDK, RPC and Durable. The automation tests retain distinct checks for wire exposure, symbol and model pinning, repeated claims, interrupted tools, private inputs, code execution limits, policy denials, replay, prefix copying, phase admission, provider errors, destination filtering and telemetry delivery. The scientific control comparison excludes elapsed times, storage sizes, event head hashes and host-dependent peak scheduling. Stable request digests, scientific scores, fixture token spend and communication counts must agree.

| Fault or adverse result | Observed effect |
| --- | --- |
| Invalid name, missing arguments, extra properties, malformed JSON, conflicting tool IDs, mixed or oversized batch | No unauthorized second inference or partially committed batch. A repeated message key with conflicting content generated a denial. |
| Model unavailability, pin mismatch or over-cap preflight | No generation. A counted token denial refunded the unsent grant. |
| Provider 503, cut SSE, conflicting or absent usage | Conservative charge. An eligible retry needed an independent grant. |
| Count mismatch with slack in overall purse | The mismatch still stopped the run. Excess could not be hidden by a short answer. |
| Broker killed during four measured fixture calls | Pending charges and slot reservations survived. Recovery rejected active ownership, unexpired deadlines, busy and queued states. After simulated deadline expiry on the idle fixture it closed the slots, retained all four charges and allowed four new grants. |
| SQLite failure after computation | No script effect or artifact committed. The staged request remained. Recovery charged the lost attempt and executed a separately granted retry. |
| Isolation controls | The Python child could not read host paths, open sockets, create processes or write a workspace. Wall, CPU, memory and output limits triggered. The Pi worker retained the original separate isolation controls. |
| Telemetry refusal or lost acknowledgement | The authoritative experiment was unchanged. The retry bound and duplicate/missing observation detection were exercised. |

The real series ran during development. The [experiment file](data/phase-iia/experiments.json) pins the actual binary and worker digests per run. Q0's first Pi pair preceded the independent raw-argument cross-check. Q1–Q5 used the same runtime and worker throughout. The performance extension added preview and timing. The wheel extension added its own tools. The final expired-slot recovery change was tested against the controlled server. It was not exercised by killing the GPU service or rerunning the research series. Later verification operates on the original records.

This is a private, single-operator instrument. Security assumes the host kernel, SSH accounts, packages, inference service, tracing endpoint, deployment files and local experimenter are trusted. Logical workspace authorization and OS isolation address separate risks. Host metadata and timing channels are not fully isolated. The phase file is operator-controlled and cannot prevent bypass by another local administrator. The application-level log detects inconsistent reconstruction but does not authenticate a rewritten database against an external trust anchor. Recovery favors conservative charges and explicit uncertainty. A phase entry can be stranded by a crash between its reservation and the run dispatch. Neither external effects nor inference are promised exactly once.

## 11. Limits, deviations and next work

* The model was a stock quantization on one 3090. No exhaustive engine contest, bf16 comparison, speculative acceleration or custom checkpoint treatment was warranted. Actual placement, tokenization, parser behavior and the 12,288-token service configuration constrain transfer of these results.
* Four-person research plus leadership and review was sufficient to test the authority model. Management prompts requested allocations. A valid transfer is a harness decision. The data cannot distinguish effective scientific leadership from compliance with these instructions.
* The Pi one-request boundary remained intact. The broker still buffers the complete SSE. A rate or cost improvement from warm or streaming workers is unproven. Runtime performance includes SSH, a shared host and a single ordered sample per concurrency. No inference was spent filling the budget.
* The kernel intentionally offers a small Python, NumPy and SymPy environment without a shell, SciPy, arbitrary storage, package installation or network. Kernel setup failures are fatal. Protection against adversarial native code needs an independent security review.
* The live series used a dedicated external exporter instead of making inference wait for Langfuse. Raw research text stays local even under the typed content option. Acknowledgement recovery was tested via controlled local state loss after delivery. No outage was induced on the shared Langfuse deployment.
* Exact preflight on this corpus is empirical. Lost reports are conservatively charged. Historical replay cannot recreate provider caches, random-number state, uncommitted computations, host scheduling or another operator's actions. Scientific grading cannot validate every sentence of an interpretation.

**Phase II-B.** Prioritize recovery and measurement under longer trajectories. Measure failure versus response allowance with a predeclared cap. Evaluate whether role prompts, transfer source descriptions and a concise evidence format reduce incomplete batches and mistaken authority claims. Compare synchronous waves with one explicitly specified scheduler intervention, treating observation order and grant availability as part of the treatment. Test a cold worker against a process-reuse design only with an isolation reset test. Keep a counterbalanced direct benchmark with a fixed token target and repeat each concurrency. These are follow-up proposals with no inference booked.

**Phase II-C.** Preregister independent institutions, seeds, negative controls, placebo messages and blinded grading. Counterbalance leadership and population. Compare checkpoint variants by changing the model manifest and rerunning the renderer, tokenizer and tool controls. Place Alchemical Rabbit behind scoped retrieval and branchable state. Evaluate CLEF first as a shadow attention scorer over eligible messages. Preserve the external exposure ledger and protected resource policies. No such integration or scientific comparison was attempted here.

Read the [operator procedure](../research/phase-iia-runbook.md) for the exact commands and the [journal](../engineering-journal.md) for changes made in response to failed controls.
