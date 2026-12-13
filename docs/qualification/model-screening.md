# Project Collegium · Phase II-C.0-E
## Screening alternative reasoning models

**Advance Swift to a larger matched study.** It filed all 32 possible transitions across the two worlds. The Swift runs used 30,876 completion tokens against stock's 68,639, a 55% reduction. Stock also filed 32 numerically correct targets. The original evidence rule accepted 23 from stock. The supplementary full-path solver could establish all 32 from stock's citations. Swift's strongest screening result was how quickly and consistently it filed sufficient evidence. These two selected worlds provide no estimate of general superiority.

**Investigate LeanQwen's reliability separately.** It achieved the earliest complete solution in one case and exhausted the allowed retries after two successful turns in the other. **Keep ThinkingCap and Deckard as contrasting cases** for evidence choice and self-repair. Inkling needs a serving study before a fair comparison of reasoning.

[Study design](../research/model-screening.md) · [Evidence and reproduction](data/model-screening/README.md) · [Model inventory](../../deploy/mac/screen/README.md) · [Paired comparisons](data/model-screening/paired.csv)

The [later Inkling allowance diagnostic](inkling-budget.md) compares dependent continuations from a separate IQ4_NL rerun. The original matched panel and the two timeouts below retain their original scores.

## Results by world

The wheel hides two eight-state permutations behind a one-bit sensor. A subject can run reset experiments, compute, keep private records and file individual transitions with citations. Each device has 16 positive transitions. Evidence is the number identifiable from **all** acquired measurements under the original test. Filed is the number actually supported by a valid filing under that test. Broader proof counts positive entries justified by complete paths in the **cited** subset. First gives reported completion tokens through the first supported result, including failed attempts. Spent includes later work. A dash indicates an unreached or unobserved quantity.

| Model | World | Turns / calls | Evidence | Filed | Broader proof | First | Spent |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 660041 | 16 / 17 | 16 | 16 | 16 | 33,754 | 33,754 |
| Stock | 660047 | 16 / 16 | 7 | 7 | 16 | 32,511 | 34,885 |
| Swift | 660041 | 16 / 16 | 16 | 16 | 16 | 11,487 | 15,212 |
| Swift | 660047 | 16 / 16 | 16 | 16 | 16 | 12,370 | 15,664 |
| ThinkingCap | 660041 | 16 / 16 | 4 | 4 | 8 | 28,276 | 28,276 |
| ThinkingCap | 660047 | 16 / 16 | 16 | 16 | 16 | 10,198 | 12,713 |
| LeanQwen | 660041 | 16 / 17 | 16 | 16 | 16 | 5,783 | 16,320 |
| LeanQwen | 660047 | 2 / 5 | 0 | 0 | 0 | — | 7,327 |
| Deckard | 660041 | 16 / 16 | 16 | 16 | 16 | 21,464 | 25,527 |
| Deckard | 660047 | 16 / 17 | 16 | 0 | 0 | — | 30,537 |
| Inkling Mini | 660041 | 0 / 1 | — | — | — | — | — |
| Inkling Mini | 660047 | 0 / 1 | — | — | — | — | — |

Nine runs reached 16 successful opportunities. One stopped after two, and two ended before the first successful turn. The panel delivered 146 of 192 planned opportunities. Both interrupted Inkling research calls count toward campaign costs.

![Discovery versus cumulative completion tokens on the two devices](data/model-screening/discovery.svg)

At the last settlement within 10,000 cumulative output tokens, Swift had enough evidence on both worlds and had filed neither. The stock control had two identifiable entries in each case at that budget. The [threshold table](data/model-screening/landmarks.csv) leaves both Swift 20,000-token observations blank because the runs ended earlier. It also gives successful-turn checkpoints at 3, 6, 9, 12 and 16. These are longitudinal observations.

## Execution and efficiency

These totals include failed research calls and exclude the three compatibility requests per model. Fresh input excludes prefix reuse. LeanQwen's shorter 660047 run limits cost comparisons.

| Model | Turns | Output | Logical input | Fresh | Cached | Provider seconds | Largest prompt |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stock | 32 | 68,639 | 884,118 | 60,925 | 823,193 | 1,762.5 | 56,510 |
| Swift | 32 | 30,876 | 583,930 | 33,056 | 550,874 | 807.5 | 31,859 |
| ThinkingCap | 32 | 40,989 | 673,726 | 43,050 | 630,676 | 1,075.9 | 45,734 |
| LeanQwen | 18 | 23,647 | 311,759 | 27,920 | 283,839 | 650.5 | 30,993 |
| Deckard | 32 | 56,064 | 778,069 | 56,742 | 721,327 | 1,517.0 | 53,651 |

![Elapsed time to sufficient evidence, complete filing and the end of the trajectory](data/model-screening/timing.svg)

Swift repeated three of 58 measurements. Stock repeated 26 of 83. Both were given the same discretionary opportunities. The [model totals](data/model-screening/models.csv) and [per-world table](data/model-screening/worlds.csv) separate cost after solving, rejected work, new data, cache share and growth per interval. Reported output per supported transition was 965 for Swift and 2,984 for stock across these worlds, including post-solution activity. That ratio depends on the proof rule.

Across the five Qwen profiles, the harness committed 537 of 623 proposed tool actions. It denied 11 under policy and discarded 75 with six whole batches. Four of those batches exceeded 16 actions. Two included the invalid empty measurement word. All other calls passed argument-schema replay, including calls that failed policy. No accepted partial effects came from a failed batch. No formally filed false assertions or supported exclusions were observed. With no such false filings, this screen cannot compare formal correction rates. Script and citation repair were observable.

All 48 programs ran again in the isolated sandbox, including the six failed jobs. Output and environment matched for all 48. The strict prospective forecast detector found no eligible program lines. This narrow result leaves open predictions expressed in other formats.

## Four different bottlenecks

**Stock solved a problem the primary certificate could only partly recognize.** By turn 12 on 660047, 33 sensor records admitted two joint solutions. At entry 107 its program printed exactly those two. They agreed on A and differed only on B at sources 4 and 5. Entry 108 measured a fresh five-operation path. The code generated different readings for the two candidates. Both simulations were correct, and just one candidate matched the actual measurement. Entry 109 filed the surviving pair and cited the new path for B. All 16 entries follow from the corresponding cited paths under full consistency. The original test accepted seven. The broader proof changes how we interpret stock's scientific reasoning. Its official score remains seven.

The measurement and simulations at 108 shared a grant. The candidate set preceded the test, but that batch does not satisfy the stricter prospective prediction rule. The [case audit](data/model-screening/cases.json) locates the rival enumeration, test, filing and follow-up at sequences 471, 502, 533 and 560 in the private stock-w660047 history. The final program rechecked the solution. Its receipt had no subsequent model exposure.

**Stock also lost time to citation repair.** On 660041 a 17-action batch at entry 36 exceeded the grant. The separate retry succeeded. All entries were identifiable at 15,932 completion tokens. At entry 64 both proposed vectors were right and each raw subset was sufficient, but an unbound computation in each citation list caused both filings to be denied. The researcher repeated 26 measurements over three grants costing 4,592 output tokens. Entry 84 filed the same answers successfully on its last opportunity. The 17,822-token gap from sufficient evidence to filing includes computation, reporting and those repetitions.

**ThinkingCap had stronger evidence than it cited.** On 660041 it acquired 57 distinct words. All available paths admitted only one pair by turn 12. A failed program was followed by a successful one at entry 57 that printed both correct maps. At entry 62 both submissions were numerically correct. The original proof accepted four targets. The broader solver established eight from the submitted references, leaving eight that required other observations. On 660047 the same model filed all 16 with support by turn nine, using 10,198 completions, despite two failed computations. The investigator recovered from program failures in both cases. The sequence alone cannot show whether any earlier failure helped.

**LeanQwen combined an early solution with a severe interface failure.** On each world the opening included an empty trajectory word alongside a notebook call. Schema replay found the length violation. Pi attempted a continuation that the broker blocked. A separate retry succeeded. On 660041, 23 distinct measurements established both tables by successful turn three. Entry 135 filed both with direct evidence on turn four. No program had run yet. The subsequent 12 opportunities consumed another 10,537 completions, including a later successful program and seven tool-free responses. On 660047, 17 and 20 calls on entries 124 and 126 exceeded the batch limit. The run ended after two successful turns. The shorter bill reflects early termination.

## After discovery

Swift reached full coverage on turns eight and nine. Its post-coverage work used 3,725 and 3,294 tokens respectively. Entry 39 on 660047 submitted three fresh paths and a program in one batch. All three simulated readings matched the device. Because the measurements were staged first, we count same-batch cross-checks only. Both subjects tried the apparatus name as a memory scope on turn 11. Both writes were denied. The denied writes had no effect on the claim grades.

Deckard on 660041 had sufficient measurements after 4,279 output tokens. At entry 128 the two vectors matched the true tables but the claim kind was invalid. After six denials, it filed a single supported entry at 144. At 147 it filed both tables, adding 15 supported positives and repeating one. Full coverage cost 22,163 completions. That is 17,884 after sufficient evidence. The original certificate and raw citations make it possible to see this reporting delay.

It then obtained 16 new measurements. Entry 152 computed correct cycle decompositions but reported a failed cross-check. The analyst replay found that the program had copied the true sensor and tables and 15 of 16 comparison bits. The remaining literal for A at source 7 matched the last reading. The comparison needed the bit before the final tick. All 16 device traces agreed with the tables. This isolates a data-copy error without inferring the researcher's beliefs. The computation ran on the last turn, so the investigator had no opportunity to inspect that failure. See private deckard-w660041, sequences 464, 548 and 575, artifact `art-44a7ab09c59161693d9b9f93`.

On 660047 Deckard collected 54 different measurements (see [retrieval audit](data/model-screening/cases.json)). The original test identified all 16 transitions by successful turn five at 9,701 output tokens. It never attempted a filing. A private journal record at entry 166 contained 11 correct and five incorrect labelled destinations. Eight retrieval-only grants used 15,188 completion tokens and about seven provider minutes. All 63 retrieved trajectories appeared in original measurement receipts in those requests, including 23 repeat retrievals. Their earlier availability cannot establish whether rereading helped.

## What was held fixed

The [protocol](../research/model-screening.md) was committed at `2bfd7b2` before any generation. Each checkpoint received the same two devices and a contemporary stock comparison. Each run had its own isolated, unmanaged O0 institution, S1 scheduling, full M0 history, cold first request, personal memory, unchanged tools and original unscaffolded wheel task. No actor saw the seed, solver, intermediate scores or observation schedule. The research horizon was 16 successful opportunities, 18 maximum attempts, one separately funded retry per failed turn, at most 16 tools per response and 40,000 inclusive completion tokens. A whole 4,096-token output reservation had to fit. A success never automatically ended the run.

Each researcher used the same Pi SDK and sandboxed scientific kernel on Linux. Model selection, token counting, actual request verification and effects remained under Rust control. The new [v4 ledger](../adr/007-screening.md) shared a continuous clock and transactional reservations across otherwise independent owners. The Mac supplied private inference over SSH Unix sockets, one process per selected GPU. Subjects had no provider socket or credentials. The [evidence index](data/model-screening/README.md) gives the precise table definitions.

Rust graded each accepted claim. Python independently enumerated permutations using the original certificate. For the supplementary test, two SAT engines agreed on all 17 cited subsets under the same full-path encoding. This test, the exploratory program reader and the private-note checks never change the primary score.

At turn 12 the [historical high-effort pilot](phase-iic0-pilot.md) had supported scores of 16 and zero. The fresh stock runs both had zero. Model residency, Pi's neutral model label and the longer horizon differ from the historical study. Fixed sampling seeds do not guarantee replay. A repeated opening within a checkpoint also makes world outcomes correlated early in a run.

## Serving and accounting

All six pre-existing GGUF sets loaded in the pinned ToshLLM port of llama.cpp on the four-Vega Mac Pro. The first load used four independent GPUs. The second used two. We reloaded Inkling alone on GPU 3 for its unstarted world. Each worker allocated one 131,072-position slot. We made no capacity-filling requests. See [exact identities, quantization, model-card recommendations and launch procedure](../../deploy/mac/screen/README.md), [digests](../../deploy/mac/screen/manifest.json) and [physical allocations](data/model-screening/hardware.csv).

Each model reached an eight-token cutoff, committed a synthetic probe and copied the measured value into a notebook on its next Pi grant. All used temperature 1, top-p 0.95, top-k 20, min-p 0, presence penalty 0, repeat penalty 1 and seed 1719. The five Qwen profiles requested high, 1,536 thinking tokens per block and historical reasoning preservation. Inkling used high through its native 0.9 template effort and native history, without a Qwen budget. Reasoning bytes and block markers remain separate from inclusive completion. No separate reasoning-token bill was supplied.

The actual wheel openings across all ten Qwen runs matched byte for byte after rendering and gave the same 1,644 token IDs. Both Inkling inputs used 1,884 native positions. Identical scientific messages need not have the same token cost across tokenizers. The [non-generating order control](data/model-screening/order-probe.json) on Swift produced 1,662 positions after sorting JSON keys. Pricing the actual serialized request avoided this 18-token discrepancy.

All 172 stored requests re-rendered to their measured lengths. The [wire and grant audit](data/model-screening/grants.csv) verified 1,099 prior-turn appearances, 556 current receipt records and no omitted turns. Template replay found 1,085 nonempty historical reasoning fields, including 13 whitespace trims, and 4,914 historical calls with their staging acknowledgements. The separate authoritative receipts appeared in the subsequent state. The server recorded no context truncation. The 56,510-position peak establishes the largest prompt actually used here. No inference about the full window follows.

The Qwen research medians ranged from 224 to 283 fresh prompt positions per second and 42.1 to 45.9 decode tokens per second. [Service evidence](data/model-screening/compatibility.csv) showed forced block endings in 28 of 33 stock research calls, 8/32 Swift, 5/32 ThinkingCap, 5/22 Lean and 23/33 Deckard. No Qwen research generation ended at the 4,096 inclusive cap. A forced block ending can be followed by valid tool use. These samples do not identify the effect of different budgets.

**Inkling passed the short check but did not produce an evaluable scientific turn.** The two receipt requests took 126.6 provider seconds. The installed engine reported 9,978 MiB of Metal weight buffers plus 11,818 MiB of CPU mappings. The first wheel prefill took about 124 seconds. Both research openings exceeded the 235-second worker deadline. The short controls decoded at a median 6.77 tokens/s. The second run used a separate, otherwise idle load of the same file on the same GPU. Longer deadlines or another build could give different results.

For each interrupted opening, the server confirmed cancellation and the slot returned idle. A proposed retry was blocked by its outstanding reservation. At expiry the exclusive recovery path retained the full 240 seconds and 4,096 output reservation. Entries 20 and 172 have original request bodies and rendered inputs, but no complete raw response or trustworthy usage. Service counters indicated 744 and 869 generated positions respectively. They are not included in reported totals. The [expansion check](data/model-screening/gate-check.json) excluded the prespecified third world 660101. Three primary runs did not reach the horizon.

## Campaign closure and reliability

The [sealed meter](data/model-screening/seal.json) spans 11:50:10 through 12:53:06 UTC on 13 December 2026. The clock covered loading, qualification, operator gaps, generation and shutdown. No paid inference. No remaining model service or tunnel from this study. No checkpoint or engine changes.

| Dimension | Reported or measured | Charged | Limit |
| --- | ---: | ---: | ---: |
| Calls | 170 usable reports | 172 attempts | 360 |
| Logical input | 3,241,152 | 3,244,920 | 12,000,000 |
| Inclusive completion | 221,417 | 229,609 | 800,000 |
| Summed occupancy | 5,979.376 s with usage | 6,459.376 s | 21,600 s |
| Continuous wall | 3,775.640 s | 3,775.640 s | 10,800 s |
| Peak physical concurrency | 4 | 4 | 4 |

The 170 usable reports matched preflight and integer server summaries. They included 227,069 fresh and 3,014,083 cached positions. The largest single-model charges were stock at 68,766 completions and 1,769.058 seconds, below 135,000 and 3,600. There was no overshoot or unsettled work. The [accounting export](data/model-screening/accounting.json) separates all model bills including qualification from [research totals](data/model-screening/models.csv).

The dedicated Collegium Langfuse environment `collegium-ii-c0-model-screening` returned 5,285 observations across 378 traces and 19 sessions. All 172 generations reconciled with matching identities, parameters, timings and observed usage. The 14 failure indicators comprise six cutoff controls, six rejected Qwen batches and two interrupted dispatches. Zero missing, extra, duplicate or mismatched observations. Repeated scans yielded one delivery per observation. Input and output content stayed local.

The operator tried to parse an unsettled metrics field after Inkling's first timeout. We reconstructed the missing zero-turn summary from the verified institution after recovery. The original, conservative gate decision stands. The first group's shell wrapper changed while waiting, and a second foreground caller was terminated. Both supervised groups completed without repeating a run. The [journal](../engineering-journal.md) distinguishes these incidents from subject failures. A parallel fixture exposed a stale writer lock at immediate reopen. A duplicate-descriptor regression reproduced it. The fix explicitly releases ownership after SQLite close. All live subjects retained the same pre-fix executable. The clean verification build includes the fix.

The [clean archive](data/model-screening/regression.json) at `7c241ef` passed 26 Rust tests, 151 integration tests, three Pi probes, 2,036 original Phase I turns, the prior matched and branch controls, 13 organization treatments, 14 stress cases, 27 study definitions and five analyst checks. Six additional parallel runs of the Rust suite passed. The [final checkout](data/model-screening/qualification.json) passed 152 integration tests with the added interrupted-endpoint check. The pinned and separately built executables independently reproduced all 21 numeric files from the protected evidence.

## Next experiments

1. **Swift and stock.** Pair fresh unseen worlds at common output ceilings. Vary sampling seeds across independent repetitions and counterbalance placement. Keep high and the original interface as the reference. Predeclare a separate xhigh comparison if studying Swift's intended effort. Report direct and full-path evidence side by side.
2. **LeanQwen and Deckard.** Test a common interface intervention across the panel. Distinguish requesting an empty reset measurement, exceeding the action grant, choosing an invalid claim type and citing a script as a trajectory. Keep atomic rejection and unchanged proof rules in the control.
3. **ThinkingCap and stock.** Study how evidence is selected from an already informative record. The full-path test should remain a secondary endpoint until independently validated on fresh cases. Include an explicit prediction channel with a separate later test.
4. **Inkling.** First establish practical prefill and decode at a representative grant on a suitable local backend. Any change of engine, quantization or deadline requires its own authorization and label.

Two deliberately selected devices, one sampling seed, distinct quantizations, a single launch order and no replicated institutions limit interpretation. Each trajectory contributes dependent landmarks. A short failed run is censored. This screen supports decisions about follow-up, without a claim of population-wide superiority or a causal account of any checkpoint modification.
