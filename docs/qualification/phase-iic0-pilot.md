# II-C.0 · Individual calibration and nonpublication

This chapter covers the nine primary wheel trajectories, the short field control, the low-budget comparison and two recovery continuations. The [design](../research/phase-iic0.md) preceded the first request. The [diagnostic definitions](../research/phase-iic0-scoring.md) separate evidence from action. The outcomes below concern stock UD-Q4_K_M on the single-Vega Mac profile, with one resident worker assigned to the researcher and an upstream Pi AgentSession recreated for each opportunity.

## What changed with more opportunity?

**At turn six, five of nine researchers had obtained evidence for ten or more transitions. None had filed a supported result.** Four eventually filed both complete tables. Among all eight subjects reaching twelve turns, seven held enough measurements to identify all 16 entries under the original certificate. Only four had filed them successfully. The remaining primary subject experienced a technical stop after six turns. Retain that outcome separately.

This is a longitudinal observation. All saw a broad objective and no intermediate deadline reminders. There was no randomized three-turn comparison. A researcher who knows that this is its last chance might file earlier. The floor in II-B cannot be attributed solely to turn count. The new backend, model opportunity, tool capacity, prompt and history treatments differ.

![Individual discovery curves against cumulative reported output and active time](data/phase-iic0/pilot.svg)

### The three blocks

The unit is one independently run institution on one generated world. The same three worlds are used at each effort and the order rotates. The first serialized bodies match exactly as JSON after removing effort. Requested thinking 1,536 per block, inclusive maximum 4,096, temperature 1, top-p 0.95, top-k 20, sampling seed 1719. One retry per failed turn within an overall 15-request limit. Tool batches allow 16 calls. Formal grading remained offline. No managerial inference. The objectives and tool instructions are fixed by [treatments.py](../../experiments/iic0/treatments.py). The original supported-positive denominator is 16. Evidence at each checkpoint is the number identifiable from all accumulated measurements, including new measurements whose receipts await a next grant.

| World | Effort | Evidence at 3 → 6 → 12 | First supported turn | Final supported | Attempts | Reported output | Logical input | Known fresh |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 660041 | low | 0 → 0 → 0 | · | 0 | 14 | 32,074 | 298,106 | 22,783 |
| 660041 | high | 0 → 10 → 16 | 12 | 16 | 12 | 21,179 | 182,665 | 13,261 |
| 660041 | xhigh | 0 → 16 → 16 | 9 | 16 | 13 | 19,728¹ | 227,508¹ | 20,001¹ |
| 660047 | high | 12 → 12 → 16 | · | 0 | 12 | 22,582 | 211,955 | 19,299 |
| 660047 | xhigh | 0 → 0 → 16 | · | 0 | 12 | 21,794 | 183,595 | 19,495 |
| 660047 | low | 0 → 2 → 16 | · | 0 | 12 | 17,839 | 180,957 | 14,584 |
| 660061 | xhigh | 2 → 11 → missing | · | 0² | 6 | 7,879 | 43,642 | 8,855 |
| 660061 | low | 0 → 0 → 16 | 12 | 16 | 12 | 22,536 | 218,953 | 21,006 |
| 660061 | high | 0 → 16 → 16 | 10 | 16 | 12 | 20,756 | 204,190 | 20,150 |

¹ An owner interruption left one request without a usable response. Logical input includes the reserved 24,194 positions on that attempt. Reported input was 203,314 and charged output was 23,824. The active event clock excludes the unobserved gap. The campaign's conservative clock includes it.

² The last observed score was zero. Turn twelve remains missing. Two further **preparations** were blocked without sending or charging a generation. The R2 continuation below does not replace the failed source.

Using the predeclared operational criterion, high was the only setting with two observed positive worlds and no early saturation. Its median reported completion was 21,179. This is a practical choice for further calibration on these devices. It cannot resolve whether high is superior. One xhigh path has missing output, another is censored, and only three worlds were sampled. Successful formal submissions were all-or-nothing. This limits sensitivity for studying gradual improvement, even though evidence acquisition varied continuously.

## Three reasons a filing can be missing

On 660047 every subject acquired sufficient primary evidence. The following observations were checked against the actual recorded tools, program outputs and subsequent requests. They are retrospective case analyses.

| Subject | Last successful program or submission | Opportunity to act |
| --- | --- | --- |
| High | Turn eleven printed a pair with two transposed entries. Turn twelve printed both exact tables. Independent execution reproduced both. | The final program output never appeared in a later request. |
| Xhigh | After a calibration and seven turns of other activity, a 16-call measurement batch on turn nine established both tables. The next script printed the exact pair. The researcher subsequently wrote all 16 correct entries in private notes. | The generated receipt was present on turn eleven. Two opportunities remained after the computation. No discover action followed. |
| Low | On turn twelve the two submitted vectors were true. Each filing cited nine sufficient trajectories and a program with no bound inputs. Both were denied. | There was no remaining grant to see and repair the denial. The original grade stays zero. |

A comparable mixed-evidence error by the low researcher on 660061 occurred one turn earlier. Both corrected submissions passed at twelve. No causal estimate follows from these different worlds. A real system can measure the behavior lost at an interface without granting credit for an invalid submission.

### Correcting oneself versus correcting a submission

In the positive field control at 660031 the researcher formed a hypothesis and measured 14 distinct coordinates, then wrote a program that returned the exact triple [70, 22, 46]. Its next action cited a program alongside eleven measurements. The receipt said the evidence was invalid. On turn four it retained the same coefficients, used all 14 measurements, and passed the exhaustive field test and rank check. A further eight measurements and one computation followed. Both scripts reproduced. This is a repair of a filing. The initial mathematical answer was already correct.

The 660041 high researcher produced actual opposing evidence. At turn ten it simulated 22 previously measured paths. The A entries for sources 4 and 5 were reversed. Its program reported two mismatches. That exact receipt reached the next request. The next program changed the two entries, held the 22 observations constant and achieved zero discrepancies. Turn twelve filed all 16 correct entries with sufficient direct evidence. The literal copies in both programs were independently compared with the source receipts, the programs rerun inside the sandbox, and the corrected entries checked against ground truth. This is evidence for self-correction **before** publication. No false public filing was formally refuted. It does not establish a general ability to recover from false beliefs.

### Correct work not visible to the primary certificate

The 660041 low subject used 32,074 completions, more than any other primary subject. It measured 20 different words and ran eight programs. Its first 11 paths implied no unique edge. A full-path solver restricted the possible ordered permutation pairs to 1,728, then 576 after 15 measurements and 288 after 20. The subject's successful programs printed those exact counts. A(0)=1 was uniquely determined by turn ten. The final output also listed 50 correct exclusions on the other sources. None was filed. The narrow certificate never identified a positive edge from these measurements.

This check was motivated by the subject's composite experiments. [The additional solver](../../experiments/iic0/paths.py) treats the sensor and both permutations as unknown, propagates every observation through a shared prefix graph, and tests alternatives with temporary SAT assumptions. The analyst sees the seed for subsequent checking. The solver receives only the words and sensor bits. The subject has no access to it. Removing a cited observation to test proof sufficiency is also an analyst operation. Neither check changes a grade or infers personal understanding.

The same subject attempted scripts 4,344 and 4,273 characters long against a 4,096-character schema. The latter batch included three individually valid measurements. Both entire batches were rejected. Each next separately charged request succeeded. Scripts that did execute also encountered an absent file, an undefined variable and a read-only filesystem. This is evidence for documenting kernel constraints to future subjects without giving them the answer. [Case evidence](data/phase-iic0/cases.json)

## Technical failures and dependent continuations

During 660041 xhigh request 94, the foreground operator command exited with status 143. The source of the termination signal is unresolved. The server logged client cancellation and a 48.19-second interval. The dedicated counters beyond the observed requests in this interval contained 22,734 cached and 1,460 fresh prompt tokens and 1,906 output tokens. These are server-level differences. The slot was not released by the campaign until real expiry and idle checks. The accounting retained the full 24,194 + 4,096 grant and 900 s deadline. No partial output was assumed to be a response. Entry 95 produced the two exact filings. The subsequent owner used an immediate, unprivileged transient systemd unit. No installed unit or automatic retry policy was created.

R1 used the original post-turn-eight cut at 300 and proceeded without a lost ninth attempt. The next prompt token vector matched that of 94. The cache request differed. Recovery also had a different scheduler tick. Both continuations supplied 16 supported entries on their ninth successful turn. The continuations used 1,945 and 2,522 completions on that opportunity and did different subsequent work. Neither correct outcome reconstructs the missing answer. Count the eight earlier grants only once.

The 660061 xhigh stop was a different engineering failure. Pi preserved a reasoning-only assistant entry but its OpenAI conversion omitted the entry when preparing new requests. The broker rejected the omission. R2 restored the same committed state at 198 with the narrowly corrected worker. The independent audit found all 272 reasoning bytes in the next HTTP request and the content in the actual engine render. Six additional requests used 11,418 output tokens, bringing identifiable evidence to 16 without any supported filing. The substantive outcome is still negative under the primary endpoint. Keep the corrected branch separate from the technical stop.

## Completion cap and thinking budget

The two additional low controls reused 660041 and requested 316 thinking tokens. With caps 4,096 and 2,048 they consumed 10,392 and 9,224 output tokens respectively. Both completed twelve turns with zero length stops and no filing. The larger cap arm obtained evidence for two primary edges (eight under full-path analysis). The tighter arm identified zero (one under full-path analysis). The 1,536 thinking, 4,096 cap primary low run consumed 32,074 output tokens with zero credited filings. Equality of first requests outside the declared parameters does not make the stochastic paths identical. These contrasts do not isolate the cause of later measured differences.

### E1 · Matched high-effort expansion

The engine forced an end sequence on 28 of the 36 primary high-effort requests. We selected high for an adaptive thinking-budget expansion. Under the two high settings, pairs have identical rendered opening token sequences and all serialized parameters other than the thinking allowance agree. The narrow adapter repair would affect only a missing reasoning-only assistant. All three follow-ups have a different worker digest and were run in reverse world order. Each answer remained subject to the same 4,096 completion and 16-action limits.

| World | Original first support | Extra thinking first support | Extra thinking outcome |
| --- | --- | --- | --- |
| 660061 | Turn 10, 17,501 output, 442 s | Turn 8, 23,176 output, 551 s | All 16 after a pair of denied filings. Twelve successful turns cost 29,594 output. |
| 660047 | No filing in 12 turns | None | Three separately generated 17-action batches rejected. Only two accepted turns, 16,164 output across five grants. |
| 660041 | Turn 12, all 16 | None | One 4,095-token response succeeded. Two length stops at 4,096 ended research at six successful turns, 23,252 output in eight grants. |

The 660061 contrast illustrates the problem with comparing only nominal rounds. The researcher reached a complete measurement set in four turns rather than six and spent more tokens getting there. A whole-world summary of E1 must also include the 51 discarded actions at 660047 and four complete or partial calls at 660041. These probes do not identify a universal optimum. Keep the 1,536 high setting for the main extended trajectories.

### E2 · Change the cap alone

After the two 660041 length stops, we copied the last intact E1 boundary at sequence 275. Two cold branches offered 4,096 and 8,192 completion tokens, both with 3,072 requested thinking. The [cap audit](data/phase-iic0/extra-cap.json) verifies the same rendered token vector and serialized request modulo max_tokens. Both branches spent 2,540 completion tokens and committed a single computation. Both executions failed with the same TypeError and matching job and stderr hashes. The repeated 4,096 control itself did not reproduce the warm truncation. This leaves the benefit of 8,192 unanswered. No partial work from the original length stops entered the record. The case does not motivate a general move to a larger cap.

## Can a clearer interface recover unpublished work?

These are **selected failures** on 660047. Each row below is one dependent continuation. All begin cold from the specified parent's committed cut. Both original and clarified schemas accept references to raw observations. The validator and clarified arms additionally recognize successful computations with bound inputs as supplementary references if all the raw inputs are cited. Only the clarified schema adds an optional methods array and explains these requirements. Permission to cite a computation never substitutes for a measurement. The validator-only and control openings were byte-identical within each case. Outside of the discover definition the clarified opening was identical as well.

| Cut and arm in actual order | New calls | Output | New research actions |
| --- | ---: | ---: | --- |
| I1 original | 2 | 3,988 | Two journal entries, computation |
| I1 clarified | 2 | 742 | Computation, no further tool |
| I1 validator only | 2 | 2,699 | Two journal entries, computation |
| I2 validator only | 1 | 2,261 | Two denials and a journal entry |
| I2 clarified | 2 | 3,701 | Entire batch failed, retry with two denials |
| I2 original | 1 | 2,261 | Two denials and a journal entry |

[I1](data/phase-iic0/interface-journal.json) began immediately before seeing a correct program result, following the tenth turn of xhigh. None of the three arms attempted to file within the last two opportunities. The validator cannot help a researcher that does not invoke the tool. Identical initial requests yielded different continuation costs even with a fixed seed.

[I2](data/phase-iic0/interface-citations.json) gave low a final reporting opportunity at the end of turn eleven. In the clarified arm two descriptive operation arguments exceeded the 128-character limit, failing before effect settlement. A separately charged retry repaired that part. All three arms then submitted correct target vectors and cited raw subsets sufficient for all 16 entries. Each included a computation with no bound trajectory inputs and both submissions were denied. The institution credited zero in every continuation. Without changing the proof rule, clarifying the citation contract alone did not repair these cases. The evidence is too sparse and selected to estimate an interface effect across researchers.

## D · Adjusting scope without changing the world

The [seven controls](data/phase-iic0/difficulty.json) all used 660067. They received the same initial state apart from the stated target and guidance, the same computing and reporting interface, and eight successful turns. Each used exactly eight requests. One entry means A at source 0. Three means A at sources 0 through 2. A covers its eight sources. Both means all 16 transitions. Each treatment used the chosen high setting, 1,536 requested thinking, 4,096 completion maximum, preserved historical reasoning and the same seed. General guidance recommends discriminating tests and revision. The hint points to distinguishing states by short tick runs. The procedure gives the measurement design and decoding operation. All have the same operational reminders.

| Requested | Guidance | Trials | Identifiable after 3 → 6 → 8 | Supported in scope | First filing turn | Output | Active seconds |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| A | General | 14 | 8 → 8 → 8 | 8/8 | 5 | 12,599 | 306 |
| Three | None | 8 | 0 → 0 → 0 | 0/3 | · | 12,831 | 315 |
| Both | General | 4 | 0 → 0 → 0 | 0/16 | · | 9,847 | 235 |
| Three | Procedure | 4 | 3 → 3 → 3 | 3/3 | 5 | 8,437 | 204 |
| One | General | 13 | 0 → 1 → 1 | 1/1 | 6 | 8,222 | 203 |
| Three | General | 7 | 3 → 3 → 3 | 3/3 | 6 | 9,489 | 230 |
| Three | Hint | 4 | 0 → 3 → 3 | 0/3 | · | 8,016 | 202 |

Identifiable counts refer to all owned measurements under the primary certificate. No subject filed outside the named goal. In the A case the supplemental full-path check identified nine entries including one outside A. No change to the primary grade. In the three-entry no-guidance case the full-path diagnostic excluded 24 false destinations by the end, yet no positive entry was forced.

A supplementary [sandbox reproduction](data/phase-iic0/scope-cases.json) checks four specific observations selected after reading the execution evidence.

* The both-maps subject enumerated exactly all 16 oriented, reset-anchored sensor sequences on its first turn. All four later measurements consisted of ticks alone. The methodological result is correct. It cannot distinguish A or B.
* The hint subject's sixth-turn program printed the correct offsets at all three requested sources. The exact output was in turn seven's request. No filing followed. The general-method subject also printed the three correct numbers and filed them.
* The procedural subject's numbers and four references did not change between a rejected fourth-turn attempt and the accepted fifth-turn attempt. The operation field changed from a description to a valid symbol after the denial was presented. This is an observable submission repair.

These outcomes support using a smaller scope as a positive control and separating evidence acquisition, computed output and publication. They give no reliable ordering of difficulty or teaching methods. The one-entry and three-entry general runs were both successful but the former used almost twice as many measurement calls. The paired scope comparison is just one world. We kept the open, two-map objective for the held-out long trajectories because the principal question is whether additional investigation changes the process, even on tasks showing early floors.

## I3 · Constraining a single input field

The [two additional pairs](data/phase-iic0/operation.json) used a different, separately qualified worker for both arms. Only the operation field acquired a list of the two allowed values. The clarification, proof rules, historical state and model settings remained fixed. The enum added ten positions to each opening prompt.

* **Procedure case.** At the post-turn-three cut on 660067 the free field again received a descriptive value and the filing was denied. The constrained field received A. Every other submitted argument was identical, including the three numerical targets and the four references. All three entries passed on that opportunity. Output cost was 331 versus 367. The original parent eventually fixed the same error after a denial, so this comparison concerns the first filing opportunity.
* **Mixed citation case.** At the 660047 cut the free arm reproduced the two prior I2 clarified requests and discover arguments, including two oversized operation labels in the first failed batch. It used 3,701 completions including the separately authorized retry. The constrained arm used 2,171 and issued valid operation names immediately. Both still included an unbound program in their evidence and neither obtained an accepted claim.

This distinguishes an expressive error from a mathematical one in one selected case. It does not establish a general benefit of constrained fields. The fixture also demonstrates a downside. One malformed operation can move a rejection from settlement to the earlier whole-batch validation boundary, discarding other acceptable work. Retain both interfaces as explicitly identified treatments.
