# Project Collegium · Phase II-B engineering and scientific report

12 December 2026 · private branch `phase-ii-b` · based on `phase-ii-a` at `b97a720`

## 1. Executive summary

**Qualified for small, bounded, single-host studies of institutional dynamics on the pinned Qwen4 deployment.** A slow trained researcher remained in its first inference while another committed two turns. The operator drained, verified and resumed the institution. Real peer communication, manual attention, authorized artifact reuse, model-generated management and an asynchronous counterfactual were observed. A complete phase audit matched 132 unique generation attempts and 3,224 observations in the dedicated Langfuse project.

Scientific outcomes were substantially less reliable than process completion. Four short wheel institutions produced **zero supported transitions** under the declared grader. The strongest demonstration of collaboration was an artifact-level audit. The reader's Python program used another researcher's raw trajectory and independently recovered the right transition. Its first submission was rejected for including a supplementary computation in a trajectory-only field. A later, separately funded diagnostic with identical input cited the peer correctly. The original denial remains in the record.

No institutional ranking, causal effect size or spontaneous leadership claim is supported. The pilots expose mechanisms, overheads and failures. The unit of analysis is an institution, including its managers. Forks are dependent continuations. Treating agents, tool calls or branches as independent replicates would overstate the evidence.

| Evidence | Scope |
| --- | --- |
| Implementation and controlled tests | S0–S3, O0–O4, social consent, policy denials, feedback limits, stale decisions, recovery, indirect evidence and typed supplementary references |
| Trained model | Q6–Q11 and a one-request diagnostic, S0 and S1, isolated, leaderless, centralized scope in Q6 and federated roles in Q9 |
| Simulation | Per-actor service-time replay and length sensitivities with the archived Q4 timings |
| Unestablished | Superior organization, emergent specialization, a benefit from management, general checkpoint portability, safe execution of adversarial workloads, universal token-count equivalence |

The private deployment was inspected on mallory-dev-1 before use. Its unit, server executable, embedded template, engine revision, driver and four 12,288-token slots matched the [Phase II-A manifest](../../deploy/qwen4/manifest.json). No engine changes, paid service, Mac Pro use, production data, global service installation or new database service were needed. The campaign is closed. The dedicated user unit was left running. Temporary SSH forwarding was closed.

## 2. Coordination systems and decisions

[ADR 004](../adr/004-coordination.md) records the source-level comparison and pinned references. [Agensh](https://github.com/microsoft/Agensh/tree/f7b6569cc889101a51574f88737577a36b24d059) separates peer decisions from durable per-worker event delivery. Its worker prompt prescribes claiming, conflict management, integration and publishing. Workers choose what to pursue and whom to coordinate with. In the [paper](https://arxiv.org/abs/2609.26781), equal wall time lets total work vary with population. The 1,024-worker result concerns one programming task. The reported experiments use Copilot. The released Pi ACP bridge uses native RPC. Neither the paper's performance nor its examples of specialization directly measure benefit in Collegium.

[Gas City](https://github.com/gastownhall/gascity/tree/16499ebb1b265d7b15c14fc87af8e6320a718c7b) separates roles, durable work, event-driven reconciliation, mailbox records, wakeups, bounded workflow convergence and elastic pools. Durable intent can survive process death. A surviving session or a closed work item does not verify a scientific finding.

Collegium adapts serialization per identity, explicit delivery receipts, fair admission and separate wake signals. Scripts may offer peer coordination and researchers may decline. Explicit scientific claims retain their measurements and an independent grader. Replacing the runtime wholesale would add authorities for retries, workflow progress, tool effects and context injection and would make clean counterfactual cuts harder. No code from either framework was imported or run as a service.

## 3. Q6 · Completion allowances and recovery

[Predeclared design](../research/phase-iib.md) · [Per-request data](data/phase-iib/q6.json) · [Server slot check](data/phase-iib/q6-slot.json)

One author used three grants to collect the axes and diagonal of bilinear-101-v1, propose [55,47,61] and publish the claim plus three measurements. Its shared cost was 5,551 input and 1,254 completion tokens. Five branches at the same quiescent state afforded one researcher, one manager and one reviewer a deliberately demanding single turn each. The reporting requirements stressed long structured responses. We compared the actual first requests for each role after removing max_tokens. All other serialized parameters and inputs matched. Balances that would leak the cap were omitted in this treatment. Fixed arms terminated on a length stop. Two other arms could spend a fresh grant after a length failure. Service occupancy was one at a time.

| Treatment | Calls | Length stops | Committed actions | Discarded calls | Operational effects | Input | Output | Output/effect | Wall s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 fixed | 3 | 1 | 8 | 4 | 6 | 4,689 | 2,392 | 398.7 | 25.06 |
| 2,048 fixed | 3 | 0 | 13 | 0 | 8 | 4,689 | 2,926 | 365.8 | 28.71 |
| 4,096 fixed | 3 | 0 | 13 | 0 | 8 | 4,689 | 2,926 | 365.8 | 28.55 |
| 1,000 → 1,000 | 4 | 1 | 10 | 4 | 6 | 6,269 | 3,199 | 533.2 | 32.66 |
| 1,000 → 4,096 | 4 | 1 | 10 | 4 | 6 | 6,269 | 3,199 | 533.2 | 32.12 |

The measured effects count distinct probes, executed transfer links, accepted directions, exact proposed vectors and completed reviews. This intentionally narrow operational proxy excludes note volume and publication counts. There were **no new independently reviewed findings** in any arm. The researcher used two journal actions. The reviewer chose six measurements in place of the requested formal review. A correct author result in the common prefix cannot be credited again to each branch.

All three initial manager attempts at 1,000 ended inside a tool argument. Each discarded three complete calls and one incomplete call. A 2,048 or 4,096 allowance let the manager complete five calls using 1,534 tokens. The server's default prediction length of 1,536 did not prevent a requested 4,096, as confirmed in live slot metadata. The tightest remaining context after reservation was 6,612 tokens. This is evidence for an output constraint, with ample prompt headroom.

Both separately funded retries completed in 807 tokens. They wrote two journal entries and did not perform the transfer or direction. The normal roster state of peers had changed by retry time. More room alone did not restore the intended action sequence. Reasoning bytes and ordinary visible content bytes were 1,649 and 165 per fixed arm, 1,967 and 165 per retry arm. Tool argument bytes are separate. The provider supplied no independent reasoning-token category. No split was fabricated.

**Decision.** Use 2,048 for Q7–Q11. It was the smallest tested fixed cap that completed the long manager batch, while 4,096 yielded no additional observed actions. Generalizing beyond these prompts requires more workloads. The optional recommendation tool allows an agent to suggest a one-turn increase, still subject to policy, context, purse, campaign and final request checks. This path was exercised with fixtures. No incomplete batch was salvaged.

## 4. Scheduling architecture and causal contract

[ADR 005](../adr/005-causal-scheduling.md) was written before implementation. The [execution guide](../architecture/asynchronous.md) specifies clocks, eligibility, state and recovery. Phase II-B retains the upstream Pi 1.10.0 AgentSession, clean worker per invocation, one intercepted fetch, one Rust owner, SQLite WAL, isolated Python and verified historical forks.

| Policy | Service discipline | Qualification |
| --- | --- | --- |
| S0 | Wave reservation, physical slot refill, roster settlement after barrier | Legacy baselines, matched Q6, Q9, fixtures |
| S1 | Oldest continuously ready actor, roster tie-break | Real Q7–Q11 and fixtures |
| S2 | Bounded mail urgency and management priority, compulsory oldest service after aging | Deterministic controls |
| S3 | Alternating protected and general service opportunities with FIFO fallback | Deterministic controls |

The owner commits reservations before dispatch. Each immutable job points to a particular committed view with effective objective, tools, role, model, allowance, mailbox selection and scoped memory. The separately prepared HTTP body supplies the exposure evidence. There is at most one pending ticket per actor. A tool receives no authority by being syntactically valid. Reads are bounded by the view and acknowledged evidence. Writes recheck discretionary balances, quotas and conflicts at the serial settlement. A grant can spend only its own reservation. Publication and assignment follow separate stages.

The broker records worker completion and the durable result separately. Scripts release inference capacity before their own settlement, and numerical results pass through the owner. The owner publishes valid actions, receipts, ledger updates and the new trajectory together. A failure can discard a pending job, including a just-computed result. Already committed peer results survive. An actor may be temporarily ineligible while waiting for funding, rest expiry, a managerial trigger or capacity. No received message calls a model directly.

S0 limits institutional rounds. Async uses a per-actor turn horizon and counts settlement ticks separately. Mid-run control changes are durable and rescanned between decisions. Drain blocks fresh admissions and waits for authorized work, bounded computation and settlement. Only a verified empty-pending checkpoint is returned. Restored state excludes in-flight decoding, GPU caches and server randomness.

## 5. Organizational variables, communication and slack

The [organization generator](../../experiments/iib/institutions.py) builds populations and a separate schedule setting. The five fixture conditions were O0 isolated researchers, O1 leaderless peers, O2 a central manager, O3 a director with local group managers, and O4 the same reporting structure with directed exchange. The same four researcher identities and prompt profile were retained. Another seven-researcher O1 control matched total O3 population instead of investigator count. That changes scientific labor.

A directed edge list can replace reporting-based communication, subject to isolation. Available channels cover peer mail, group publication, open publication, hierarchical routing, scoped exchange retrieval and request-only storage. The latter hides content until explicit examination. Passive storage, deferred delivery, eligible wakes, priority and attention are independently logged. Repeated delivery of one route does not create repeated wake credits. Fanout and total route ceilings bound amplification, in addition to publication quotas and the grant ledger. A high count of exposed messages alone earns no scientific credit.

Periodic managers use aggregate completed researcher turns as a clock. Event and explicit-request modes consult durable notification counters. Managers can propose direction changes, prioritize a report for its next grant, recommend continuing or terminating, invite collaboration and initiate review. A terminated trajectory requires an operator action or the actor's own bounded decision. A manager can move only unreserved regular balances within its reporting authority, or allocate protected group exploration to a local report. Personal protection is separate. Even a high-priority request must be affordable.

The optional social tools advertise interests, propose, accept or decline, recommend a coordinator, request review and form or leave a small voluntary circle. Actual consent requires an exposed invitation. Circle membership is versioned, affected by checkpoint restoration and limited by reciprocal communication permission. It carries no power to reprioritize, redefine a formal reporting relationship or transfer funds. Scientific reputation can be investigated through the checked-contribution graph, without a reputation score granting permissions.

## 6. Offline timing and controlled workloads

### Historical simulation

The [fixed service-time simulation](data/phase-iib/simulation.json) uses only a [timing projection](data/phase-iib/q4-service.json) of 31 Q4 workers. Read-only immutable SQLite access was confined to the sealed Q4 institution. The old campaign ledger and delivery journal were never opened. The single run fixes service durations, actor paths and work counts. It cannot predict what an earlier delivery would cause a model to do.

| Four-slot scenario | Wave span s | FIFO span s |
| --- | ---: | ---: |
| Original recorded durations | 145.952 | 138.546 |
| Decode portion scaled to at most 400 tokens | 101.675 | 96.689 |
| Double decode time for outputs of at least 600 tokens | 220.778 | 196.446 |
| Add 500 ms of computation per researcher turn | 153.452 | 134.879 |

With observed durations, modeled busy fraction increased from 84.77% to 89.30% and median ready-to-settlement decreased from 37.196 s to 29.805 s. The median leader's wait after completion fell from 18.299 s to zero in the idealized asynchronous simulation. Its median admission delay rose from zero to 14.564 s. Added computation can change FIFO ordering and the critical path. The last row is a hypothetical overlap sensitivity. No realized speedup is implied.

### Actual Pi with controlled replies

The [stress series](data/phase-iib/stress.json) ran 268 synthetic requests in fourteen cases, including deliberate skew, three rounds of burst traffic and eight-turn trajectories. The following are individual development runs. Wall time includes the driver and verification. Commit delay uses the first closing state.commit after the debit. The initial analysis mistakenly stopped the clock at the debit and missed subsequent synchronous computation. The measurements below are from the corrected rerun.

| Workload | S0 wall s | S1 wall s | S0 median ready-to-commit ms | S1 median ms |
| --- | ---: | ---: | ---: | ---: |
| Slow researcher | 7.162 | 7.745 | 2,372 | 1,722.5 |
| Slow manager | 7.122 | 7.703 | 2,356 | 1,666.5 |
| Failed participant | 3.601 | 3.061 | 1,177 | 892 |
| Bursts | 3.822 | 3.678 | 1,262 | 1,190 |
| Delayed computation | 5.304 | 3.727 | 1,220 | 1,199.5 |
| Eight researchers × eight turns | 11.398 | 10.397 | 1,410.5 | 1,238 |

For either slow identity, a peer started another turn before it finished under S1 only. Despite earlier settlement, the total run took longer in both skew controls. Under bursts S0–S3 each stopped at 54 routes. All surviving actors reached the horizon. In the longer run the maximum S1 service age at selection was seven intervening admissions and the queue reached eight identities. The store grew to 1,499,136 bytes versus 1,380,352 under S0. Worker occupancy was approximately 95.2% versus 93.5%. Private markers stayed out of other agents' contexts across compaction. A separate 240-admission policy test exercised persistent priority and protected demand. No warm process reuse was introduced.

## 7. Trained trajectories and the scientific instrument

[Executable designs](../../experiments/iib/pilots.py) · [Reconstructed institutional metrics](data/phase-iib/trajectories.json) · [Run provenance](data/phase-iib/provenance.json)

### Q7 · Can B advance while A is still thinking?

Two isolated researchers shared two model slots. One was asked for terse probes, the other for extended reasoning on identifiability. Relative to the initial event, the slow worker dispatched at 0.628 s and finished at 12.138 s. The short researcher settled at 2.080 s, dispatched again at 2.662 s and settled again at 3.758 s. Its two successful settlements preceded the first long result by over eight seconds.

The operator requested drain after the third dispatch. The owner applied it at 2.691 s, waited for the two outstanding grants, recorded the checkpoint and returned verified quiescent event 91. Both sessions then resumed. Six paid attempts cost 13,242 tokens. The slow researcher submitted [3,66,36] with six measurements. It was exact and identifiable under the independent field grader. This was a checked claim without a separate reviewer. There were nine probes, six distinct points and three cross-actor repetitions. No one identity ran two requests at once.

### Q8 · Did access to a peer observation matter?

The [wheel apparatus](../research/wheel.md) returns one bit per state. The reader needed to reconstruct A(0) using a seven-tick calibration and a diagnostic ATT trajectory. Both subjects could measure ATT. A single peer publication was allowed. Request-only storage exposed the mailbox ID but held back the payload until an explicit examine. Private and shared memory were disabled.

| Trajectory | Attempts | Tokens | Evidence and result |
| --- | ---: | ---: | --- |
| Original | 6 | 15,624 | Reader retrieved ATT and repeated it. A(0)=6 was correct. Both cited records were its own. |
| Explicit replication | 6 | 16,492 | Reader cited its own calibration and the peer's ATT. A(0)=0 was false and refuted by those observations. |
| Computation control | 6 | 15,885 | Reader used the two authorized records as Python inputs. Reproduced 6. Submission included a computation in the trajectory list and was denied. |

The second and third controls were specified after inspecting earlier behavior, within Q8's declared ceiling of 18. They test different instructions. They cannot replace the first run or establish an improvement rate. The separate computation check deliberately cued the indexing method. In all three, the reader explicitly requested examination, received exposure in a later provider input and invoked retrieval.

The independent check recomputed the index of the triple 110 in the doubled ring 00010111. It also reproduced the script output using the original inputs. This constitutes verified computational use of a peer's record. It did not produce an accepted claim in the original control. A separate [D1 result](data/phase-iib/diagnostic.json) below tests the distinction.

### Q9 · Cross organization and schedule, with the same researchers

Four investigator identities retained their toolkit, initial operation/source remits, model and three-turn horizon. All cells used seed 65347, four slots, peer links within the same two groups, a 24-attempt maximum and 256,000-token treasury. O3 added formal reporting links, a director, two managers, periodic service every six completed researcher turns, protected group funding and discretionary transfer permissions. The two schedules within each organization differ only in policy and run label. The organizational contrast changes several coordinated mechanisms including total population. The sequence was O1/S0, O1/S1, O3/S1, O3/S0.

| Organization | Agents | Grants | Wall s | Input + output | Leadership | Personal protected | Exposures | Measurements / redundant |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| O1 waves | 4 | 12 | 42.12 | 38,161 | 0 | 12,352 | 0 | 15 / 3 |
| O1 fair async | 4 | 12 | 39.17 | 39,090 | 0 | 12,662 | 0 | 13 / 3 |
| O3 waves | 7 | 18 | 58.79 | 51,998 | 15,968 (30.7%) | 11,968 | 4 | 12 / 4 |
| O3 fair async | 7 | 20 | 70.24 | 66,879 | 25,033 (37.4%) | 14,099 | 6 | 21 / 10 |

Active durations use controller event time. All four investigators received three grants in every cell. All four conditions ended with **zero supported transitions**. No tokens-per-result ratio is defined in those cases. The authorized budgets were matched and realized work differed.

**Outcomes and management.** Neither O1 population published a message. O1/S0 produced a rejected mixed-reference submission and one computation exited with code 137 after approximately two seconds under the CPU limit. O1/S1 made one false assertion. O3/S0 submitted a table with three false entries and a true, unsupported guess. O3/S1 recorded more measurements but made no submission. A blank result in the log is distinct from a wrong one.

O3/S0 admitted six leadership turns. Four directions were exposed and became formal assignments. One transfer of 9,948 tokens came from regular funds, and the target later received a grant. That temporal sequence does not show the transfer was necessary. Two management requests were denied and one other action was accepted. O3/S1 admitted eight leadership turns. Six directions became assignments. Four requests were denied for an unavailable reference, invalid transfer source, disallowed route and invalid message kind. No valid transfer occurred in that cell. Neither live O3 condition consumed protected group funds. Their preservation, transfer and eventual use were demonstrated in controlled tests. No marginal benefit of management can be estimated.

| Cell | Median ready to settle ms | Median worker finish to settlement ms | Approx. HTTP occupancy | Median first delta ms | Largest prompt |
| --- | ---: | ---: | ---: | ---: | ---: |
| O1/S0 | 14,437 | 1,336.5 | 73.5% | 2,473 | 4,043 |
| O1/S1 | 12,199.5 | 5 | 84.6% | 2,276 | 4,499 |
| O3/S0 | 15,530 | 1,712 | 80.4% | 3,020 | 3,832 |
| O3/S1 | 14,893.5 | 5 | 84.4% | 1,364 | 5,336 |

Occupancy here is summed phase entry duration divided by the four-slot active interval. Worker utilization in the JSON includes Pi setup and bookkeeping. Neither measures pure GPU utilization. Median manager admission delay in O3/S1 was 6 ms with a 6,705 ms maximum. Maximum bypass count was six. No ready researcher went entirely unserved. A smaller post-completion wait coexisted with a longer federated run. Admission order, prompt contents, decoding lengths and managerial frequency all moved. Equal sampling seeds did not hold trajectories constant. No treatment has an independent replication.

## 8. Q10 · Matched prospective intervention

[Branch outcomes and hashes](data/phase-iib/intervention.json) · [Langfuse family readback](data/phase-iib/q10-tracing.json)

All four children copied the first 75 events of the **original** Q8, through the drain at head `a61c3439140571dd9171ea925526fcb72ffe088da64b2e4d213aa98797b55b62`. The shared state digest was `58afccb1431dc0bc33025207f17685e98a2883d3c9522d41e0f2975040405851`. The field researcher had published m00000001. The route had reached storage. The reader had no prior inference or content exposure. Withholding therefore intervened after durable delivery, before the reader saw the handle or content. The four additional attempts per branch include both actors. The original prefix's two dispatches were counted once under Q8.

| Arm | Exposure | Peer retrieval | Reader's own diagnostic work besides calibration | New tokens | Outcome |
| --- | --- | --- | --- | ---: | --- |
| Unchanged | q5 | Yes | No independent diagnostic | 12,335 | Cited peer. A(0)=2, false. |
| Withheld | None | No | ATT and computation | 14,409 | Submitted 6 in position 1 instead of position 0. False. |
| Unchanged repeat | q5 | Yes | ATTT, TTATT, TTTTATT and computation | 14,422 | No claim |
| Delayed one tick | q6 | Yes | ATT | 13,300 | Retrieved on the last grant. No claim. |

The emitted first request matched between the unchanged controls and between the two treatments. The first field request matched across all four. Automatic exposure was disabled. Existing routes, actual request bodies, memory state and artifact inputs were checked. No reader request in the withheld arm contained the peer artifact ID. The same numerical information remained independently obtainable. No alternate correspondent or shared memory was present. The delay postponed the *opportunity to request attention*. Actual exposure also depended on choosing to examine.

Both controls retrieved the peer record and then diverged. The earlier parent reached the correct conclusion with its own evidence. Distinguish the assigned remits, timing, realized exposure and evidence use. The controls demonstrate uncertainty within a fixed initial condition. These observations cannot identify whether exposure helped or harmed discovery.

## 9. Q11 and D1

**Voluntary organization.** Three equal-role researchers had three grants each in an open community with no demanded coordination act. They obtained 23 trajectory records including two repeated measurements across the institution. They also used journal and computation tools. One journal kind was denied. There were zero messages, collaboration requests, elections or membership changes and no submitted transition. The pilot demonstrates an opportunity to self-organize, with no evidence that this population took it. The scripted consent, rejection, role boundary and exit tests remain the evidence for the social protocol.

**Prospective citation diagnostic.** Q8 and Q9 both exposed a mismatch between how trained researchers described their method and the validator's trajectory-only field. The original policy was retained throughout Q6–Q11. An explicitly labelled alternative permits supplementary, successful computer runs whose nonempty input set is wholly covered by separately authorized, cited raw trajectories. The grader ignores script assertions. Controlled tests admitted only the valid mixed list. They rejected missing raw inputs, failed scripts, job-only lists and empty-input runs.

One diagnostic grant forked Q8-compute at event 130, after calculation, before submission. The actual request was byte-identical. The answer cited the peer and the calibration and correctly submitted A(0)=6, with one directly supported transition. The model omitted the supplementary script ID this time. The original policy would also accept that list. Hence **only fixtures qualify mixed-reference acceptance**. This branch cost an additional 4,224 prompt and 357 completion tokens and changed no original record.

## 10. Institutional metrics and observability

[Analysis export](../../experiments/iib/analysis.py) · [Independent verification](../../experiments/iib/verify_series.py) · [Live readback](data/phase-iib/strict.json)

The event store is authoritative. The graph export associates a namespace, parent head and ordered event IDs with typed edges. These distinguish formal hierarchy, voluntary affiliation, admission, publication, routing, delivery, attention, exposure to a specific request, response, assignment, measurements, computation inputs, citations, support and independent review. A sender's observation does not confer authority. A message exposure is evidence of an opportunity. The graph contains no inferred causal edge.

**Discovery.** The field grader requires correct coefficients and three independent measurement rows for a supported exact solution. Distinguish the raw exact score from separate review and from identifiability. The wheel retains its original direct-witness metric. An additional certificate finds all compatible targets using a perfect matching over transitions constrained by cited observation windows. Independent Python enumeration checks its results. Seven determined transitions can force the eighth without an eighth direct trace. Correct but unforced targets, false assertions, exclusions, refutations by the cited records, corrections and repeated supported statements are separate. A method or authority label contributes no proof. The strict and supplementary modes are documented in the [protocol](../research/phase-iib.md).

**Coverage and cost.** The positive fact domain is 16 for the wheel and one complete law for the field. New and inherited support are counted separately. Time to first supported result uses committed active-controller intervals. Tokens per distinct result includes all actors and is undefined at zero. Distinct hypothesis wording is an exact, normalized text count. It neither measures conceptual novelty nor captures unjournaled thoughts. Repeated measurements are duplicate probe coordinates or identical trajectory words. Pairwise Jaccard measures overlap between observed trial sets. Semantically equivalent but differently expressed tests can escape this metric.

**Error control.** A scripted source published a deliberately false typed assertion. After exposure, a scripted peer submitted it and then corrected it following a measurement. Withholding removed the peer's false copy. Both branches ended with the same supported edge. The analysis reports matching false statements after exposure, unresolved false statements and correction latency for the same actor and source index. Unstructured prose and implicit beliefs remain unscored. No trained-model conclusion about authority bias follows from this [scripted intervention](data/phase-iib/errors.json).

**Observability.** The separate exporter used only the dedicated collegium project and environment `collegium-ii-b`. Versioned decisions, queue waits, physical capacity, trajectory pseudonyms, wakeups, managerial and voluntary actions, assessments and branch metadata travel as redacted OTLP attributes. No raw prompts, completions, scripts, notes, credentials or arbitrary diagnostic strings were uploaded. The exporter preserves the existing receipt journal protocol and checks the project before delivery. The original journal is separate. A tracing outage never acquires institutional authority.

Twenty stored histories contain 160 dispatch records and 4,129 projected observations before prefix deduplication. The read API reconciled **3,224 distinct observations, 282 traces, 10 family sessions, 20 lineage segments, 37 pseudonymous identities and 132 generations**. Three generations are failed length stops. No missing, extra, duplicate or mismatched records remained. The verification checked identity, parent and branch correlation, times, parameters, usage and absence of private I/O. All original grant hashes and delivered span fingerprints were rebuilt from a clean archive, including 905 copied prefix observations. No additional inference was performed for those checks.

## 11. Actual resource consumption

[Phase ledger counters](data/phase-iib/final-status.json) · [Accounting reconciliation](data/phase-iib/accounting.json) · [Render audit](data/phase-iib/render.json)

| Stage | Unique calls | Inclusive input | Completion | Total debit | Request occupancy s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Q6 | 20 | 32,156 | 15,896 | 48,052 | 150.299 |
| Q7 | 6 | 11,361 | 1,881 | 13,242 | 24.167 |
| Q8 including controls | 18 | 40,625 | 7,376 | 48,001 | 89.764 |
| Q9 | 62 | 167,107 | 29,021 | 196,128 | 682.636 |
| Q10 additional only | 16 | 45,423 | 9,043 | 54,466 | 171.178 |
| Q11 | 9 | 30,250 | 5,568 | 35,818 | 104.482 |
| D1 diagnostic | 1 | 4,224 | 357 | 4,581 | 4.776 |
| **Total** | **132** | **331,146** | **69,142** | **400,288** | **1,227.302** |

All 132 reports were usable. Conservative charges therefore equal measured charges. Across unique institutional grants 1,309,312 positions were reserved, 909,024 refunded and 400,288 consumed. The phase budget separately reserved measured input, maximum completion and 75 seconds per request. Its peak booked completion including outstanding work was 71,665 and peak booked time 1,392.661 seconds. The maximum number of simultaneous HTTP requests was four. The first-to-last interval including engineering gaps was 2,584.004 seconds. Final counts stayed within 256 attempts, 2,000,000 input, 128,000 output and 14,400 cumulative request seconds. Nothing remained pending and there was no overrun.

Independent deployment counter differences were 244,110 newly processed and 87,036 cached prompt tokens plus 69,142 generated tokens. The server reported no separately attributable reasoning token count. Reported bytes included 109,986 reasoning and 8,455 visible-content bytes, apart from tool syntax. Treat these as diagnostics, never tokens. Across the unique attempts 242 tool actions committed, eleven were denied and twelve were discarded from incomplete batches. The non-generating render and BPE replay located all 33 unique message injections and matched 132 prompt lengths with unchanged server generation counters.

## 12. Engineering qualification

[Clean counters](data/phase-iib/regression.json) · [Pre-live fixture gate](data/phase-iib/prelive.json) · [Organization results](data/phase-iib/organizations.json) · [Stress results](data/phase-iib/stress.json)

Before generation we ran a fresh install and build of ebdebe0, all three upstream runtime probes, 17 unit tests, 56 CLI/integration tests, the scientific, branching, matched-budget and performance workloads, and a separate 24-submission Q6 rehearsal with controlled HTTP responses. Before trained asynchronous trials we ran the new scheduling and social tests, thirteen organizational fixtures and fourteen heterogeneous stress cases.

The final clean archive at `606fca8` used fresh node_modules and a separate Cargo target with locked dependencies. The suite ran npm ci with install scripts disabled, Pi SDK/RPC/Durable probes, Rust formatting, Clippy with warnings denied, debug and release builds, **19 Rust tests and 87 integration tests**. The latter took 169.486 s. Stable Phase I fixture metrics matched the reference on six scientific and reviewer conditions, both five-condition matched series, three intervention variants, ten concurrency profiles and a 512-turn load test. The common workload accounts for 2,036 turns excluding branch and wheel calls. The 64-actor, 16-slot load completed in 23.598 s and verified 5,533 events in 115.57 ms. The four original wheel controls also agreed. On the final build all thirteen organizational runs supported all 16 edges, and both O4 modes delivered four cross-group exposures. The false-copy check and all fourteen stress cases passed, with 266 completed turns in 268 attempts including two deliberate failures. The clean executable verified the private research histories and reproduced the independent accounting and graph summaries without live inference.

| Injected condition | Qualification evidence |
| --- | --- |
| Competing admissions | At most one pending actor ticket and no excess physical workers. With one remaining affordable completion the second reservation failed before a second HTTP generation. |
| Long-running peer or leader | Other actors advanced with earlier grants intact. An old view could not recall new shared memory, attend a future mailbox ID or retrieve later exchange data. |
| Competing transfers and cancelled reports | Existing reservations were unspendable. Insufficient or stale funds were denied individually. A held manager could not direct or move funds to a cancelled report in the final build. |
| Actor cancellation | The in-flight grant was charged and actions discarded. A stop recommendation alone could not cancel the recipient. |
| Storage failure at selection, view, scientific preparation, result or settlement | A failed transaction could not partially publish results. An interrupted grant before dispatch was refunded. Already settled peers survived. |
| Broker termination with a live peer request | Pending-only recovery kept committed results, charged uncertainty, and admitted the bounded retry under a new grant. The fixture injected deadline expiry for slot recovery. |
| Drain with model or CPU work pending | No premature fork. A failed checkpoint transaction left the durable control queued. A new owner applied it without making a model call. |
| Failed or slow Python | Exceptions, output, memory, CPU and wall limits produced bounded outcomes. Scripts had no unrestricted filesystem, process or network capability. |
| Mail and consent | Directed-link denials, fanout ceilings, request-only storage, delayed event triggers, bounded wakes, decline, group departure and privilege denial across a fork were checked. |
| Trace retry | Fixture acknowledgement loss, deduplication, redaction and timing mismatches were exercised. API readback verified the real branch families. There was no induced shared-service outage. |

The full verification pass uncovered two analysis defects. The initial historical-fork clock included inactive wall time between the parent cutoff and the diagnostic branch. It now closes the inherited interval at the cut. Unordered set traversal could reorder citation edges across Python processes. The verifier now preserves first citation order and reproduced the evidence under independent hash seeds. These affected timing and graph serialization, with no change to the accounting or scientific verdicts.

### Version boundaries

Q6 used the M1 clean artifact. Q7–Q11 used the shared runtime and worker at 6da87f1. D1 used the new evidence rule in e282fc0. The final code also performs an earlier check on exhausted series, rejects inactive report targets, and rechecks ranker output independently of the policy. Those later changes have local controlled evidence. The closed trained series was not rerun. Per-file provenance records the actual binary and worker digests.

## 13. Limits and Phase II-C recommendations

1. **Scientific sensitivity.** The short, uncoached organization pilot had no supported wheel results. Before testing cognitive components, establish a task/horizon calibration with measurable variation. Separate finding, evidence selection, citation format, arithmetic and uncertainty. Keep unpublished discoveries and unsupported true guesses distinct from verified contributions. Improve the error-recognition control with preregistered true, false and uninformative messages.
2. **Inference and prompt controls.** Keep fixed and adaptive caps and the whole-batch atomicity rule. Explicitly compare shorter reporting instructions, typed evidence, ordinary retry and a larger allowance over independent institutions. Use identical remits and counterbalanced order. A denominator of tool actions can reward busywork. The causal cost of a particular message remains unknown.
3. **Scheduling.** Manager cadence responds to realized research progress. To isolate scheduler effects, independently randomize the schedule and cadence or use matched exogenous opportunities. The four-slot cap, cache history, per-request lengths, cold Pi startup and population all affect latency. No warm-worker alternative was introduced. Require strong reset, namespace isolation, recovery and payload-integrity evidence before reuse.
4. **Cognition.** First replay eligible candidate sets through a shadow attention policy. Log selection probabilities, cost and all excluded alternatives before giving CLEF authority to rank. For Alchemical Rabbit preserve versioned asymmetric visibility, provenance and restorable memory snapshots. Counterbalance differentiated Qwen4 checkpoints after separate rendering, counting and parser checks. None of those future systems was introduced here.
5. **Safety and scale.** Keep the single trusted owner, phase file, private SSH socket and isolated sidecar. The controller and kernel are trusted. Filesystem owners can rewrite the store, and a broken or externally bypassed provider can violate assumptions. No independent security certification, multi-host coherence or exactly-once side effects are claimed. Frozen world copies, repeated JSON projections and full-prefix validation are deliberate costs. Profile them before materially longer studies. The phase limiter binds the operator and broker. Other applications on the GPU remain outside its control.

Reproduction and inspection instructions are in the [Phase II-B operator guide](../research/phase-iib-runbook.md). The [engineering journal](../engineering-journal.md) records negative evidence and changes of direction.
