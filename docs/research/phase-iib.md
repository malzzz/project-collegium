# Phase II-B protocol

Declared before trained inference. The independent unit is an institution. Repeated samples of a branch share history and provider conditions. Treat all results as engineering observations. No hypothesis test or ranking is planned.

## Campaign

One new II-B ledger. Never use the archived II-A ledger or delivery journal. Preserve the same private socket, model, weights, server, tokenizer, parser, explicit low effort, template preservation, sampling seed 1719, top-k 20, top-p 0.95 and temperature 1. Use at most four outstanding physical requests and one per actor. Every submitted request, including branches, managers and failures, gets a new series entry. The database enforces **256 attempts, 2,000,000 inclusive prompt tokens, 128,000 inclusive completions and 14,400,000 cumulative request milliseconds**. Reserve 75,000 ms per provider attempt. Worker deadline 70,000 ms. Sum overlaps and charge missing usage at the reserved maxima. Stop on a capacity limit, provider mismatch, inconsistent evidence or completion of the declared probes, whichever comes first. No model calls for scheduling or analysis.

| Stage | Attempt ceiling | Design |
| --- | ---: | --- |
| Q6 | 36 | One shared author prefix, then matched researcher, manager and reviewer turns at 1,000, 2,048 and 4,096. Compare fixed rejection with one ordinary retry and one separately funded larger retry after a length stop. |
| Q7 | 12 | Fair asynchronous service for independent, deliberately heterogeneous investigations. Test suspension and restoration. |
| Q8 | 18 | Complementary wheel investigations. Publish observations with artifact references and explicitly retrieve peer evidence. Preserve a pre-exposure boundary. |
| Q9 | 72 | Hold researcher identities, wheel, horizon and total treasury fixed. Compare peers with and without management and compare the same organization with and without wave barriers. Leadership competes for the same ceiling. |
| Q10 | 30 | Two unchanged continuations and a prospective peer withholding, with delay if informative. Follow alternate evidence and subsequent citations. |
| Q11 | 12 | Optional equal-role, non-prescriptive collaboration pilot. Absence of affiliation is a valid outcome. |
| Diagnostics | 76 | Reserved for consequential engineering failures. No obligation to spend unused resources. |

Ceilings are maxima, not expected spend. Reconsider later stages if early controls warrant it. Keep II-A one-request grants and atomic rejection. Compare confirmed tool effects to malformed and discarded fragments. Count direct and indirect supported edges separately from unsupported true predictions. Report repeated results separately. No claim of causal influence from a communication edge.

## Historical timing simulation

[Simulator](../../experiments/iib/simulate.py) uses a timing-only projection of the sealed Q4 event file, opened immutable and checked against its archived head. No access to the previous campaign ledger. It replays per-identity service times in a fixed roster under complete wave barriers and under work-conserving ready-time FIFO. The latter admits one job per identity at a time. Model behavior, job counts and per-job times are frozen even when slot count changes. In the trim sensitivity scale only the recorded decode portion down to at most the time of 400 generated tokens. Long-tail doubles that portion for calls with at least 600 completion tokens. An additional scenario adds 500 ms of hypothetical computation per researcher per grant, serial after waves or independently overlapped on async. No cost for SQLite or attention beyond already recorded worker duration. Here queue delay means physical worker admission. All simultaneous initial jobs are ready at time zero.

With four slots, replay of 31 calls predicts 145.952 s with barriers and 138.546 s without. Utilization rises from 84.765% to 89.296%. Median ready-to-settlement falls from 37.196 s to 29.805 s while waiting shifts into the ready queue. The median leader's post-completion wait falls from 18.299 s to zero and its median admission delay rises from zero to 14.564 s. Under the long-tail stress the corresponding makespans are 220.778 and 196.446 s. The release sequence changes the critical path, so adding hypothetical compute can also change ordering. These are scheduling simulations only. [All sensitivity cases](../qualification/data/phase-iib/simulation.json).

## Q6 scoring rules

Before the first live grant, create one seed-73129 author, one reporting researcher, the supervising manager and a reviewer. Only the author is awake for three rounds. Wake the other three and freeze the author before copying that boundary. A publication must contain an accessible claim and supporting observations. Give each participant a single, deliberately demanding reporting opportunity with several tools and detailed rationale. Role workloads differ. Keep the serialized inputs within each role identical except for max_tokens at first admission and verify this after execution. Subsequent retry requests can see previously committed peer outcomes under the same normal visibility rules. Keep Pi and provider seed settings fixed but do not assume deterministic samples.

Use one slot to remove co-batching, 7,900 maximum input positions, thinking budget 316 and a 1,536 author limit. The three fixed arms stop on length. Ordinary re-authorizes at 1,000 once after length. Expanded re-authorizes at 4,096 once. Reject the incomplete batch wholesale. The reporting format deliberately stresses structured output. It is not the distribution of ordinary worker turns.

Report submitted, parsed, truncated, denied and committed actions separately. A narrow operational count includes distinct probe coordinates, effective transfers, accepted directions, exact proposed coefficient vectors and completed independent reviews within each continuation. It excludes text-only notes, simple publication counts and duplicates. Cost per such effect is descriptive. Only the verifier establishes reviewed findings. Repeated checks of the common claim are a shared test, not fresh discoveries. Report prompt pressure as slot capacity remaining after measured input and maximum response. Keep visible and reasoning bytes separate from inclusive completion tokens.

## Independent evidence predicates

Keep the original direct wheel grade. Add an opt-in permutation certificate for studies. Use only the cited calibration and trajectory records to restrict possible destinations. For each trace, count ticks before the first unknown operation, then use up to three observed bits starting with its result. Stop at a subsequent unknown operation. Intersect the compatible destinations for each source. A candidate edge is possible only if a perfect matching includes it. An assertion is supported when its destination is the sole possibility. An exclusion is supported when the destination is impossible. A full three-bit witness is direct. An entailed statement with no such witness is indirect. The hidden truth grader separately tests correctness. A correct guess with insufficient evidence stays unsupported. A statement contradicted by the evidence has a refutation. Lack of support alone cannot refute it.

The verifier deliberately leaves some proofs unrecognized. It needs an explicit seven-tick calibration, and does not propagate arbitrary multi-step symbolic constraints through multiple unknown operations. A second grader enumerates the 8! complete permutations and checks for agreement. Count supported positives by operation, source and target, supported exclusions separately. Preserve the first source of each, repetitions and any later contrary statement.
