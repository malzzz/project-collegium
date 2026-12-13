# Inkling 2 Mini • Is 4,096 enough to file the result?

**Both primary cold continuations filed all 16 transitions.** The 4,096-token control needed 5,756 new completion tokens over three successful turns. The 8,192-token treatment needed 6,346 over four. No primary response used more than 2,509. **At the second seed**, the short opening ended inside reasoning and the longer one reached a complete tool call. A separate Pi timeout prevented that call from reaching the sandbox.

[Predeclared design](../research/inkling-budget.md) · [Model and opening hashes](../../deploy/mac/screen/inkling-budget.json) · [Attempt records](data/inkling-budget/attempts.csv) · [Native blocks](data/inkling-budget/native.json) · [All tables](data/inkling-budget/README.md)

![Cumulative supported transitions for the original trajectory and matched continuations](data/inkling-budget/discovery.svg)

## What was known at the cut

The original [IQ4_NL follow-up](inkling-iq4.md) used the screening sampler. The [recommended-sampler pair](inkling-recommended.md) remains a separate experiment. We copied the original 660047 database, verified all 187 events, and forked at quiescent state commit **141**, immediately after settlement 140. The [boundary record](data/inkling-budget/boundary.json) pins both the prefix and state hashes. It records three successes, 14,589 logical input tokens and **4,987 historical completion tokens**. There were no failures yet, no pending grant, no filing and no personal notebook or memory record.

| Evidence | Committed event | First appeared in a serialized model request |
| --- | ---: | --- |
| Sensor cycle from eight ticks | 27 | Turn 2, event 44 |
| Computed lookup for all eight cyclic triples | 54 | Turn 3, event 71 |
| Sixteen transition measurements | 93–138 | Opening after the cut, event 160 in each branch |

The turn-two program reproduced and its eight printed triple-to-state associations matched the measured cycle. The last 16 receipts were pending at the cut. The original permutation certificate identified 16 entries from the 17 distinct paths and full-path enumeration admitted exactly one pair of maps. Neither fact was given to the researcher. The score was zero.

## What changed

Same ggml-org IQ4_NL file, pinned ToshLLM executable, Vega II GPU 3, 131,072 positions, Q8_0 keys and values, one slot, no speculative drafts. Native high effort rendered as 0.9, with no separate Qwen thinking budget, added stop string or forced closure. Temperature 1, top-p 0.95, top-k 20, min-p and presence penalty zero, repeat penalty 1. The active slot exposed the binary32 representation of top-p. The controller checked every effective seed and cap.

The complete historical prefix, Pi state, wallet, artifact access, objectives and 16 pending receipts were preserved. The new input ceiling of 122,880 and the 600-second worker timeout were common to all arms. Remaining balances were hidden. Each call received a separate 610-second reservation. Each primary had four new opportunities, at most five calls, one retry per failed opportunity, a full-cap reservation inside 32,768 additional output tokens and at most one opportunity after a complete filing.

The [actual openings](data/inkling-budget/openings.json) matched byte for byte within each seed pair after replacing only the max_tokens value. All matched the exact 10,682 token IDs of historical entry 7, including three prior reasoning fields, 18 tool calls, their staging acknowledgements and the authoritative receipts. The original call reused 8,064 cached positions. Its retry reused 8,305 and advanced the logical round, changing the render despite equal length. All new openings were cold. This compares caps under cold admission. It cannot identify a cache effect.

## From sufficient evidence to publication

| Milestone | B0 · 4,096 | B1 · 8,192 |
| --- | ---: | ---: |
| First computation, failed | 2,500 | 2,500 |
| Correct reconstruction | 3,247 | 3,178 |
| All 16 directly supported | 5,756 | 6,346 |
| Including the historical investment | 10,743 | 11,333 |
| Additional output through the horizon | 6,641 | 6,346 |
| Summed provider seconds through the horizon | 363.963 | 349.032 |
| Branch wall seconds through the horizon | 369.049 | 353.904 |

Costs are cumulative inclusive completion tokens after the cut except where labeled. The endpoint for efficiency is the first supported filing. That took 317.205 provider seconds in B0 and 349.032 in B1. B0 then spent 885 more tokens on four novel two-operation experiments. Their receipts arrived at the horizon and never reached another inference.

1. **Entries 25 and 29.** Identical first 2,500 sampled IDs including the terminal token. The native thinking block closed at position 1,697. Text and one complete tool block followed. Each program copied all 16 measurements and the sensor cycle correctly but indexed an integer-keyed table with a tuple of strings. Both raised KeyError at event 170. The tools succeeded in running the programs. Neither program reconstructed the tables.
2. **Entries 26 and 30.** The actual error receipts entered at event 194. Both revised programs converted the bits to integers, exited successfully and printed two correct labelled dictionaries at event 204. We parsed the explicit dictionaries separately because the earlier vector reader did not recognize the trailing permutation checks. All 16 outputs matched independently generated truth. This supplementary check confers no filing credit.
3. **B0 entry 27.** The computation receipt entered at event 228. The two submissions at 235 and 238 used nine distinct historical citations each. Assessments 236 and 239 and settlement 241 recorded all 16 direct witnesses. The control then took its single post-filing opportunity.
4. **B1 entries 31 and 32.** After receiving the computation at 228, Inkling measured AA and BB. The new readings entered at 263. Both submissions at 270 and 273 cited only the original measurements. Assessments 271 and 274 and settlement 276 recorded full support on the last opportunity. The extra readings were unnecessary for these proofs. Whether they helped the researcher decide to file is unknown.

Each filing used the original cycle and eight relevant paths. Rust, the independent Python permutation checker and the supplementary full-path solver agreed. Neither primary submitted an unsupported true guess, a false assertion, an exclusion or a duplicate. [Program receipts](data/inkling-budget/computations.csv) and [filings](data/inkling-budget/filings.csv) identify the evidence.

### Why the later outcomes can differ

The first failed computations differed only in recorded execution time, 377 versus 316 ms. The [artifact key](../../crates/collegium/src/memory.rs) includes the content digest, so the key and its position in the workspace list changed. The index listed the result seventh versus fifth. Provider-generated call IDs also differed. After accounting for these IDs, order and max_tokens, the two second requests matched. The actual renders shared 13,458 of 14,373 initial positions. The next generations diverged at position four. No inputs were normalized for inference. The observed 590-token filing gap cannot be attributed to a binding completion limit.

## A completion limit and a second failure at seed 1721

The gate admitted both one-request diagnostics, expanded first. **All 4,096 sampled IDs of the short response are an exact prefix of the long response.** Neither diagnostic committed a tool or made a discovery.

| Observation | B0-R · entry 34 | B1-R · entry 33 |
| --- | ---: | ---: |
| Inclusive completion | 4,096 | 6,151 |
| Last thinking delimiter | Absent | 5,243 |
| Positions inside the thinking block | 4,094 | 5,240 |
| Reasoning / visible bytes | 6,850 / 0 | 9,064 / 141 |
| Native stop | Output limit | EOS |
| API finish | length | tool_calls |
| Complete parsed calls / staged / committed | 0 / 0 / 0 | 1 / 0 / 0 |
| Provider seconds | 224.881 | 315.122 |

The short sample contained a message header and opening thinking marker, then 4,094 positions without a closing marker. The extra allowance let Inkling finish naturally, produce a text block and close one JSON computation block at position 6,150. EOS followed. A static check of the captured 1,589-byte program found the correct sensor cycle and all 16 readings copied exactly. **The program was never executed.** No inference about its output or a future filing is justified. Pi failed before staging at event 164. Both attempts were charged in full at reported usage. The one-request stopping rule precluded retries.

The primary and repeat findings answer different questions. At seed 1719 a short response could produce the first action and later supported publication. At seed 1721 the lower cap prevented a complete first response, and raising it exposed a separate interface failure. This is evidence of sample-dependent sensitivity at one state. Neither short historical failure had native sampled-ID logs. Their raw streams contained reasoning, no visible answer and no tool call, but we cannot establish their exact block boundaries retroactively.

### How termination was measured

The pinned server's common/parsers/inkling.cpp identifies typed message blocks. We enabled its existing debug log level 5 on both treatments. We joined each task to a live slot snapshot and validated every sampled position and remaining budget against the provider totals. The [block table](data/inkling-budget/native.json) counts interior positions between tokenized native markers, excluding headers, delimiters and EOS. These counts come from sampled IDs. The provider did not report reasoning usage separately. Text lengths reflect parser output. Nothing was retokenized to estimate costs. We found no incomplete tool syntax, policy denial or visible-answer cutoff in the ten calls.

An exploratory repetition check found 115 previously seen 64-token windows among 5,177 overlapping windows in the long repeat's thinking block. Just one window repeated among 4,031 in the short repeat. This measures literal duplication only. Neither semantic fixation nor an inability to stop follows from those counts.

### Pi received a complete response too late

Entry 33 ended at the model after 6,151 tokens with one parsed call, an explicit tool_calls finish, usage and the stream terminator. The broker counted the response and preserved it. Pi reported `Stream ended without finish_reason`. There was no tool.staged event, no sandbox job and no computation receipt. Processing failed before institutional policy evaluation. This is a failure of the agent interface.

The research worker buffers the whole SSE response in Rust before its local fetch resolves. Pi 1.10.0 used a default 300-second HTTP idle timeout as its provider request timeout. The OpenAI 7.59.0 client could mark that fetch aborted while the Rust owner was still waiting within its authorized 600 seconds. With 49.8 seconds of prefill and 265.2 seconds of decoding, the buffered reply arrived after the inner timer expired. No timer was changed during generation.

[Detached response replay](data/inkling-budget/sdk-replay.json) reproduced the problem in isolated Pi workers. We returned the exact saved SSE to the same serialized request. There was no inference, execution of the proposed program or state settlement.

| Worker | Simulated wait | Inner timeout | Result |
| --- | ---: | ---: | --- |
| Original | Immediate | 300 s default | Exact call parsed |
| Original | 315.122 s | 300 s default | Missing finish, zero calls staged |
| Updated | 0.5 s | 0.1 s | Same failure |
| Updated | 0.5 s | 3 s | Exact call parsed |
| Updated | 315.122 s | 600 s | Exact call parsed |

The [prospective repair](../architecture/provider.md#long-buffered-grants) passes the owner's finite deadline to Pi and leaves Rust's hard timeout, atomic settlement, retry count and reservations intact. It was verified offline. We did not rerun a selected arm after the repair or change the original observation.

## Relation to the original panel

[Device 660047 comparison](data/inkling-budget/comparison.csv). Output to first support includes unsuccessful calls and any inherited prefix. All primary Inkling transitions were filed together. Prior IQ4_NL totals are unchanged.

| Condition | Supported / 16 | First supported output | Through endpoint |
| --- | ---: | ---: | ---: |
| Stock Qwen4 | 7 | 32,511 | 34,885 |
| Swift | 16 | 12,370 | 15,664 |
| ThinkingCap | 16 | 10,198 | 12,713 |
| LeanQwen | 0 | Unreached | 7,327 |
| Deckard | 0 | Unreached | 30,537 |
| Inkling original screen | Unobserved | Timeout | Unknown |
| IQ4_NL screening sampler | 0 | Unreached | 13,179 |
| IQ4_NL recommended sampler | 0 | Unreached | 22,821 |
| B0 · dependent continuation | 16 | 10,743 | 11,628 |
| B1 · dependent continuation | 16 | 11,333 | 11,333 |

The original Inkling checkpoint timed out and retained a conservative 4,096 output charge. LeanQwen reached two successful turns. Stock's cited evidence implied all 16 entries under the broader solver. The original certificate still gives seven. Neither cost nor coverage supports a ranking here. The new continuations inherit a selected evidence-rich prefix, have shorter horizons and use Inkling's own tokenizer.

Across [the five Qwen-derived profiles](model-screening.md), 69 of 152 wheel requests logged reasoning-budget exhaustion and 83 a natural end. None reached 4,096 inclusive tokens. On this device alone the counts were 37 and 33. Their 1,536-token reasoning control differs materially from Inkling's native effort setting. The data establish different serving behavior with different controls. They cannot isolate an architectural trait.

## Campaign closure

The isolated [v5 ledger](data/inkling-budget/accounting.json) closed at 10 of 14 generation attempts with 143,883 logical inputs (49,938 fresh and 93,945 cached), 23,234 completions, 1,252.998 summed provider seconds and 1,276.284 elapsed seconds including loading. All ten requests had exact usage, physical concurrency one, no overshoot and no outstanding charge. Failed attempts accounted for 10,247 completion tokens and 540.003 seconds. The historical 4,987 were excluded from the bill. The Mac process and private forward exited. The operator verified the absence of a remaining server and the return of GPU memory.

The [v4 tracing sidecar](../architecture/tracing.md) sent only the new suffixes to the dedicated Collegium project under `collegium-inkling-budget`. The first read saw 32 observations. A second read without resending saw all 303 in 34 traces, four branches and one session. Ten generations, two failures and the input and output totals reconciled exactly. No missing, extra, mismatched or duplicate observations. No prompt, program, answer or private reasoning went into the export.

## Checks and recommendation

The live worker was frozen at 90e26c2. The timer repair is 41c1a4e. The isolated build reproduced the original Pi worker digest before the fix. After the fix, all three Pi probes, strict Clippy, formatting, 28 Rust tests and 163 integration tests passed. The grant, branch, timing, atomic failure, scientific scoring and telemetry checks include offline negative controls. The archived and rebuilt Rust executables reproduced the 12 compact evidence files, including environment and output matches for all four executed suffix computations and the earlier lookup. The prior ledgers, delivery journals and 660047 source database retained their original file digests. See the [verification guide](data/inkling-budget/README.md).

**Retain 4,096 as the control.** The second seed makes 8,192 a useful diagnostic arm for long native reasoning. It gives no estimate of how often that extra capacity buys a supported result. A new authorization should first check a long request through the repaired worker, then pair independently selected worlds and sampling seeds with explicit cold and warm treatments. Isolate model-visible operational identifiers in a separate experiment. Preserve raw identifiers in the audit log. Compare publication probability and output through first support, including failed attempts. Avoid selecting only previously censored cases. There is no evidence here for further cap escalation.
