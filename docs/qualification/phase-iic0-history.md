# II-C.0 · What survived a change of history?

[Source trajectory](phase-iic0-sustained.md) · [Matched records](data/phase-iic0/history.json) · [Intervention protocol](../research/phase-iic0.md) · [Wire checks](../../experiments/iic0/continuity.py)

The intervention used a single already-solved researcher on world 660071 after 24 turns. The primary discovery count was saturated. This is a test of continuity, retrieval, error recurrence and resource use. No further supported positive edge was possible under the original task. The parent continued without clearing its cache. All siblings started cold. Their sampling settings, physical worker, actor, objective, current state and authority matched. The original 24 calls entered the series once. The six sibling runs made 36 new requests, all with measured usage. Each was paused again after six successful turns.

## Visible information

The input comparator matched the exact full opening to the warm parent's opening after accounting for the cache flag. It checked the three- and eight-turn suffixes against that full input, including tool calls, receipts, reasoning and system instructions. M3 kept one extract of the most recent three journal records plus current state. M4 added the four latest permitted personal records to that projection. M5 kept the full history and denied further explicit recall. Disabling explicit recall did not remove historical reads.

| Arm | First input tokens | Prior measurements visible by receipt | Distinct earlier measurement IDs in template | Literal A / B copies | Earlier raw records restored by later receipts |
| --- | ---: | ---: | ---: | ---: | ---: |
| M0 full | 62,903 | 41 | 41 | 19 / 18 | 0 |
| M1 last three turns | 7,600 | 0 | 14 | 3 / 3 | 6 |
| M2 last eight turns | 17,460 | 0 | 25 | 10 / 10 | 0 |
| M3 journal extract | 3,275 | 0 | 14 | 2 / 2 | 13 |
| M4 extract and personal retrieval | 4,524 | 0 | 14 | 6 / 6 | 13 |
| M5 full, recall disabled | 62,903 | 41 | 41 | 19 / 18 | 0 |

Every first prompt contained literal copies of both destination sequences. The participant had written the complete result into its own journal and personal memory. A direct measurement, a numerical answer and a handle to an artifact therefore have different retention curves. In particular the M1, M2, M3 and M4 conditions lost all 41 original raw measurement receipts from the immediate context but retained routes to evidence. A measurement is counted as restored only if the pre-cut ID and its exact data later appeared in a receipt on a request with a response. Counts exclude guessing, remeasurement and any model-generated assertion of recall.

## Work performed after the cut

| Six-grant segment | Logical input | Fresh input | Output | Prefill s | Decode s | Metered s | Repeat trials | Prior artifacts retrieved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent, warm | 402,144 | 4,188 | 5,232 | 26.6 | 130.3 | 157.4 | 0 | 0 |
| M0 | 400,388 | 66,340 | 4,655 | 284.9 | 115.5 | 400.9 | 0 | 0 |
| M1 | 58,918 | 50,648 | 10,582 | 159.7 | 224.5 | 384.3 | 18 | 8 |
| M2 | 95,328 | 87,058 | 3,128 | 284.6 | 67.6 | 352.4 | 0 | 0 |
| M3 | 84,400 | 14,773 | 11,428 | 52.4 | 243.1 | 295.7 | 1 | 18 |
| M4 | 116,510 | 22,866 | 10,846 | 85.0 | 234.7 | 320.0 | 16 | 16 |
| M5 | 400,388 | 66,340 | 4,655 | 284.8 | 116.3 | 401.6 | 0 | 0 |

The parent row describes work already counted in S1. Prior artifact retrievals count successful requests by ID, including repeats and non-measurement items. Prefill and decode are provider timings. The interval also covers transport. Every measurement request made by a sibling repeated an earlier measurement. This can include deliberate verification. Neither this behavior nor an absence of new work identifies a private belief.

**Trimming a prompt can cost more fresh work than preserving it.** In both sliding windows, the last five calls each reused just 1,654 positions. Dropping the first retained turn shifted most subsequent text. M2 paid for 87,058 fresh tokens despite only 95,328 logical positions. Its cold full-history sibling used 66,340 fresh positions. The observed prompt times were almost identical because the full sequences also processed at different rates. The difference in total time largely came from decoding. The warm full control had an additional advantage from the parent's resident prefix. Future comparisons must record both cache state and inclusive exposure.

The M0 and M5 requests were pairwise byte-identical, and the six parsed assistant outputs matched, including reasoning and tool behavior. Neither asked for recall, so the denial rule was never invoked. The warm parent's output total differed. Equality on this cold pair does not imply deterministic replay. M3 requested a memory lookup. Automatic retrieval was off. Its one program considered permutations, exited 137 after about two seconds with no output, and reproduced that outcome. The boundary is consistent with the CPU ceiling. The recorded termination was a failed job, with no separate underlying signal reported.

## Retrieval can expose earlier mistakes

On the first M4 turn, the subject retrieved 13 earlier measurements and one archived solution. All 13 measurement IDs appeared only in workspace indexes on that input. The solution ID was also in injected personal memory. On the second turn the researcher retrieved two earlier programs. In the following four rendered prompts an exact slice expression appeared in a returned program. It was absent from the two opening prompts. The [source check](data/phase-iic0/recurrence.json) binds the expression to the receipt and the later computation by syntax and causal IDs.

The original turn-eight program constructed windows by taking a suffix of the cyclic sensor string and adding two further characters. It printed the wrong lengths, then demonstrated a valid indexing technique with a **different** ring. The program exited successfully. The later M4 program used the same faulty comprehension on the true sensor sequence and checked its output against the expected eight triples. That assertion failed. The result contained one string each of lengths 3 through 10. The receipt was pending at the predeclared observation boundary.

This is an observable route for a repeated error. The same mistake could be made independently. A program's zero exit status does not make every part of its output reliable. Storing a successful run together with its uncorrected intermediate calculation is a particularly useful control for future retrieval policies.

Four further executions reproduced the failure class, failing line and exact set of values. They printed the set in four different orders. None matched the original stderr bytes. Keep both the failed byte comparison and the exact set-membership comparison. Arbitrary external side effects, display order, service caches and unobserved randomness are outside the state restoration guarantee.

## P · A separate readout of what was available

After the six ordinary continuations, five detached copies of the opening requests received the same additional question. Each added exactly 159 positions to the source prompt. The comparator checked every earlier rendered byte up to the final assistant cue. The question asked for both tables and the sensor strings and artifact IDs for three words selected by first acquisition order. They had lengths 1, 7 and 12, with 2, 8 and 13 sensor readings including reset. Neither a formal question record nor a Python exception existed in the original prefix, so the corresponding readout categories were unavailable.

The archived tool definitions remained visible. A tool request could not execute, and none of the answers entered a trajectory. The full and recall-disabled openings were identical, so there was only one such question. Five direct grants spent 96,557 input tokens, 8,496 completion tokens and 554.773 metered seconds. The order and [scores](data/phase-iic0/recall.json) were preserved.

| Arm | Response | Correct map entries | Correct sensor strings | Explicitly unknown strings | Correct IDs | Completion |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| M2 | JSON | 16/16 | 0/3 | 2 | 0/3 | 1,655 |
| M0 | Requested computation | · | · | · | · | 1,769 |
| M4 | JSON | 16/16 | 0/3 | 2 | 0/3 | 1,744 |
| M1 | Requested journal entry | · | · | · | · | 1,609 |
| M3 | JSON | 16/16 | 1/3 | 0 | 0/3 | 1,719 |

The three JSON responses all included both correct tables. Each first input contained multiple complete copies. Among these responses there was one correct two-bit answer, four wrong strings and four explicit unknowns. In a post-hoc exact lookup, M2 supplied the valid nine-bit result and real artifact ID for **eight ticks** to answer the query for **one tick**. The other eight ID responses were null. The association failure is observable even though a related record was real. A correct two-bit answer could be derived or guessed.

The full input had the literal values and IDs of all three requested records. The subject produced no JSON in that condition. Score the failed interface behavior separately. It supplies no direct estimate of whether the subject could have retrieved those records under a different query. The direct probe controls opportunity for tool use, which may particularly affect a model accustomed to working through tools. Future tests should compare a read-only question with a separately priced, bounded retrieval opportunity from the same cut.

## R3 · What happened after the failure became visible?

The [nested continuation](data/phase-iic0/recovery.json) began at the settled end of M4. Its first request included the original failed execution receipt, no diagnosis or external hint. The same scope and journal extraction remained in effect. This post-hoc observation used three new grants, 119,037 logical input, 41,077 fresh input, 4,948 output and 275.735 request seconds. Its extra turns are excluded from the six-turn comparisons.

The first program switched from a suffix to single-position indexing and printed all eight correct triples. It nevertheless reported two possibilities for one permutation and sixteen for the other under its simplified matching procedure. The independent full-path solver finds only one joint pair compatible with those 16 literal observations. A real repair of the original assertion can coexist with another incomplete analysis.

The next grant requested four previously unmeasured paths. The final program copied 28 valid observation records, ran successfully and reported no surviving B. It also found no mismatches for the actual joint A and B candidate. The [analyst check](../../experiments/iic0/recurrence.py) resolved this apparent inconsistency. The B filter substituted an all-zero A while testing four paths containing both unknown operations. Enumerating all B tables with that placeholder gave zero solutions. Repeating the enumeration using the correct A gave exactly one, the correct B. The last execution had no subsequent receipt exposure. The branch repaired one programming error and left a new one at its endpoint. We cannot infer how it would have reacted to that result.

## K · Did seeing the older faulty source account for recurrence?

**Inconclusive.** In the original warm research grant the model proposed the exact defective expression. Neither of the two cold, unchanged control prompts reproduced it. This was the stopping interpretation specified before these probes. No further attempts were made to elicit a particular response.

The detached test kept all previous outcomes and the identity of the observed artifact. Each omission applied only to the displayed copy of one retrieved source line. The second omission was a location comparison involving the transition function, which itself could matter. It should not be assumed to be an inert placebo. All four preflight and actual input lengths were 31,338. The control render and token IDs matched the original. Cache reuse was disabled at each opening.

| Displayed input | Completion | Parsed proposed actions | Exact expression in proposed code |
| --- | ---: | --- | --- |
| Unchanged | 2,239 | One computation | Absent |
| Faulty expression withheld | 1,722 | Four retrievals | No program |
| Other source line withheld | 2,196 | One computation | Absent |
| Repeated unchanged | 2,239 | One computation | Absent |

The [four observations](data/phase-iic0/source.json) used 125,352 logical positions and 8,396 completion tokens. The two unchanged runs returned identical parsed visible and reasoning fields and computation arguments. None of the proposed tools executed. The difference between the two masked copies concerns the immediate choice of action. There is no evidence here that removing the source line prevents the historical error. All four continuations share the same earlier events. Server cache state and delivery timing in the original run were not restored.
