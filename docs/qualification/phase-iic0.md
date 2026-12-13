# Project Collegium · Phase II-C.0
## Scientific calibration, long context and sustained research

**Stock Qwen4-35B-A3B recovered hidden rules, tested new predictions and filed evidence that passed independent grading. The wheel reached a ceiling well before the model ran out of context.** By turn six both held-out researchers had enough data to identify all 16 transitions. Neither had filed a supported finding. S1 completed its filings on turn ten and S2 on turn nine. Later grants exposed self-testing, error repair and eventually prolonged repetition.

This is a bounded engineering qualification and a descriptive study of one quantized checkpoint. No ranking of reasoning settings, memory policies or organizations follows from these samples. The campaign is [sealed](data/phase-iic0/seal.json). No paid inference was used. The private Mac processes and transports have been stopped.

[Open the offline trajectory reader](data/phase-iic0/trajectories.html) · [Read the tables](data/phase-iic0/README.md) · [Reconstruct the study](../research/phase-iic0-runbook.md) · [Check the protocol and adaptive gates](../research/phase-iic0.md)

### Findings that change the next experiment

* **Separate collecting evidence from making a supported filing.** In five of nine primary trajectories the measurements were sufficient to identify at least ten entries by turn six. None had a supported positive result. Four of the eight that reached turn twelve had filed all 16 entries by then. A ninth was technically censored. Filing errors, missing opportunities to see results and a decision to write private notes were all observed.
* **Keep a long condition but score the path.** One held-out researcher tested eight additional composite paths after complete filing. The other predicted 62 sensor readings before requesting five new experiments. It later recovered from a failed pairwise search by separating the two operations. Its final 31 answers, however, repeated exactly the same returned reasoning field. A larger horizon can reveal both productive scientific slack and its opportunity cost.
* **Measure cache behavior separately.** A rolling eight-turn history consumed 87,058 fresh input tokens over six requests. A cold full-history control consumed 66,340, and the parent with its prefix still resident consumed 4,188. A smaller context can increase prefill work.
* **Track the route by which information entered.** The community with optional tools published nine messages without an instruction to cooperate. For one recipient, 576 map pairs were compatible with its observations. After seeing the correct maps in a peer message it tested both and filed all 16 entries. Ten still lacked supporting proof. It later collected sufficient evidence. There was no typed cross-author citation. An artifact-only analysis would have missed this event.

### Evidence chapters

| Chapter | Reproducible evidence |
| --- | --- |
| [Provider, placement and capacity](phase-iic0-provider.md) | Hashes, control corpus, template behavior, streaming, limits, counter precision and shutdown |
| [Individual calibration](phase-iic0-pilot.md) | Per-world curves, completion and thinking budgets, difficulty, scaffolding, citations and technical recoveries |
| [Sustained subjects](phase-iic0-sustained.md) | 48 and 64 turns, fresh predictions, method repair, rest and late repetition |
| [History interventions](phase-iic0-history.md) | Six matched histories, detached questions, contextual access, nested recovery and source withholding |
| [Leaderless communities](phase-iic0-community.md) | Two institutions, outreach attempts, exposure, peer testing, indexing errors and individual failures |

## 1. Instrument and provider

The branch starts at published II-B `271cd8d`. Linux retains the single authoritative Rust writer, asynchronous fair scheduling, committed frozen views, isolated cold Pi AgentSession workers, independent grading, the restricted Python kernel and the delivery sidecar. Agent identities and histories survive process reconstruction. Only the broker can reach an operator-provided private SSH Unix socket. The researcher cannot choose a network address, import a host extension, obtain a shell or see deployment and tracing credentials. The [new pricing and history contract](../architecture/calibration.md) supplements [ADR 005](../adr/005-causal-scheduling.md) and [ADR 006](../adr/006-calibration.md).

The [manifest](../../deploy/mac/manifest.json) records the installed Mac port with llama.cpp base 1579b025, the local ToshLLM patch and kernel digests. The [launcher](../../deploy/mac/serve.sh) bypasses the installed script's modified-model default. Both stock UD-Q4_K_M shards from Unsloth revision 3260a77d matched the earlier RTX 3090 installation. The embedded tokenizer and Jinja template also matched. The RTX used its pinned upstream build, different kernels and shorter slots. All institutional inference ran on the Mac. No trajectory changed backend.

| Placement | Allocated per slot | Demonstration |
| --- | ---: | --- |
| Mac, split over four GPUs | 1,048,576 | Three correct keyed lookups in one structured call at 261,889 input positions, 1,382.90 s total |
| Mac, four replicas | 262,144 | Four simultaneous successful 65,281-position retrievals, three values per request |
| Mac, sustained natural history | Same replica profile | One full 118,132-position input. The run's late answers were highly repetitive. |
| RTX reference | 12,288 | Nine matched requests, including two tools and the common 7,937-position lookup |

The shared short prompts had identical flat renders and token vectors across engines. Generations could differ. The deepest Mac generation had a low-information prefix and a prior cache. We verified rendering and token counting at 524,033 and 1,048,321 without generation. Predicted prefill cost and the limited scientific information from a larger filler test favored sustained research. No claim of usable million-token reasoning or four million-token slots.

The template supported low, high, xhigh and off. Medium returned HTTP 500 on the non-generating template route. The actual three template settings were rotated across three device seeds. The common stock configuration was temperature 1, top-p 0.95, top-k 20, min-p 0, presence penalty 0, repeat penalty 1, seed 1719 and historical thinking preserved. Pi's generic effort remained off. The explicit provider settings, enforced by Rust, controlled these experiments. The requested thinking budget is a per-block control. The engine supplied an inclusive completion count. Separate reasoning and visible byte counts and [closure markers](data/phase-iic0/closures.csv) remain separate observations. No reasoning-token partition was inferred.

## 2. Accounting and integrity

A provisional hold lets a worker prepare a request. It cannot authorize generation. After the disposable worker prepares the complete request, the broker tokenizes those exact bytes through the pinned provider's chat counter. The owner durably reserves the measured input plus the allowed completion. The independent v3 ledger reserves the same exposure, maximum output, attempt, placement and deadline. Dispatch requires both. Direct calibration calls use the same campaign meter without an institutional actor. No internal retry or additional budget can be obtained by a model. Institutional holds and phase totals are two views of the same spend.

| Campaign dimension | Provider-reported or observed | Conservatively charged | Ceiling |
| --- | ---: | ---: | ---: |
| Generation reservations | 636 usable reports | 639 | 1,024 |
| Logical input | 19,870,092 | 20,156,487 | 48,000,000 |
| Inclusive completion | 865,341 | 869,697 | 1,500,000 |
| Request occupancy, seconds | 28,974.816 with usage | 31,674.816 | 86,400 |
| Active campaign time, seconds | 24,253.871 | 24,253.871 | 43,200 |
| Concurrent requests | Peak 4 | Peak 4 | 4 |

Reported input divides exactly into 17,626,399 cached and 2,243,693 fresh positions. The three unreported attempts were the oversized control, an intentional stream interruption and loss of the foreground owner. All retained their full reservations. No usage was transferred from independent slot-counter estimates. No observed overshoot, no earlier ledger reopened, no residual active session. A provider could still violate a cap before detection. The enforcement guarantee applies to admission, reconciliation and fencing subsequent work. No exact-once claim is made about arbitrary side effects.

| Charged stage | Attempts / maximum | Input | Output | Request seconds |
| --- | ---: | ---: | ---: | ---: |
| Direct including detached observations | 63 / 64 | 1,439,884 | 36,891 | 6,469.307 |
| Individual calibration | 159 / 192 | 2,525,905 | 287,831 | 7,945.263 |
| Apparatus and interface controls | 71 / 120 | 864,774 | 91,663 | 3,202.719 |
| Sustained | 112 / 168 | 7,521,829 | 103,214 | 3,078.960 |
| History interventions | 36 / 100 | 1,155,932 | 45,294 | 2,154.990 |
| Community | 183 / 240 | 6,225,200 | 274,375 | 7,621.153 |
| Recovery and reserve | 15 / 140 | 422,963 | 30,429 | 1,202.424 |

Stage attempt limits were hard. Other stage shares were forecasts. Direct output exceeded its initial planning share of 32k after the two detached studies. The aggregate ceilings never changed. The first and last generating sessions spanned 21:03 UTC on 12 December to 04:06 UTC on 13 December 2026. Active time includes preparation, controller work, interrupted owner recovery and settlement within generating invocations. It excludes ordinary engineering and idle intervals. Physical concurrency makes the sum of request durations larger than active wall time.

The [wire audit](data/phase-iic0/tables/wire.json) covered 576 unique institutional dispatches, 564 accepted turns and 12 failed attempts. Some blocked preparations never reached the provider and therefore have no generation entry. Of 1,420 recognized action attempts or fragments, 1,288 committed, 66 were denied and 66 discarded. Fifty-six otherwise valid actions were in rejected batches. The [validator replay](data/phase-iic0/tables/tool_schema.csv) preserves malformed fragments, length violations and valid calls lost to atomic settlement. Of nine dispatched retry grants, six ended in accepted turns. The institution released 1,506,010 unused units from 21,055,419 reserved on dispatched grants. A total of 19,549,409 remained debited to institutional purses.

## 3. Scientific interpretation

The field control produced the exact law and repaired an invalid citation. Solving wheel-8-v1 required finding a sensor calibration, designing discriminating measurements, interpreting them and supplying an adequate witness. The unscaffolded comparison used identical starting bodies outside effort, 1,536 requested thinking, 4,096 completion and 12 successful opportunities. High reached positive support on two of three primary worlds with no early saturation. Low reached it on one. Xhigh reached it on one with a third endpoint unobserved. A technical continuation was kept outside that comparison. At 3,072 requested thinking under the same cap, one paired world reached full support earlier by turn count but later by time and output. Two others terminated on oversized tool batches or length. Medium was unavailable. The 8,192 cap diagnostic was inconclusive and no 16,384 treatment was needed.

Use **8–12 unannounced opportunities, or approximately 15–25k cumulative reported completion tokens**, to observe the acquisition-to-filing gap on this apparatus. This exploratory range requires confirmation on new worlds. Keep earlier observations at turns three and six. Treat the one- and three-transition scopes as controls. Reliable nonsaturated variation in final positive counts remains unestablished. Several settings produced all-or-none filing behavior. A future primary outcome should separately report identifiable coverage, time and output to supported submission, out-of-sample forecasts, corrections and the fraction of known evidence that is actually cited.

Both longer subjects ran with operational clarification and general methodological guidance. They reached full coverage at 21,302 and 18,695 cumulative completion tokens. The studies show that continuing after saturation can expose method repair or yield mostly repeated responses. A self-selected attempt to rest is different from a verified conclusion. The scheduler designated every fifth opportunity for independent exploration and charged its protected purse. This controls access to resources. It does not establish that protected tokens caused later discoveries.

The matched history study began with an already-solved subject at turn 24. Full history, last-three, last-eight, extraction, extraction with scoped retrieval, and full history with explicit recall disabled all retained literal answers. The summaries and workspace indexes themselves were alternate information paths. The five detached questions did not affect the history. Three returned JSON with both correct tables, one correct sensor string across nine questions and no correct artifact IDs. Two attempted unexecutable tools. The nested recovery repaired the original assertion and introduced a new analysis error. The source-omission controls failed to reproduce the original error even without masking. They supply no identified causal effect.

There was genuine unprompted outreach in C1. C2 supplied explicit cooperative guidance and an example of a peer identifying a concrete counting mistake. Neither community established a formal collaboration or a coordinator. Both reached 16 distinct supported positives, at different costs, with different information paths and different outcomes on exclusions. Treat each as one institution. Device seeds, sampling seeds, continuation windows, concurrent agents and shared prefixes do not create extra independent replicates. No organizational advantage, general long-context benefit or intrinsic rate of self-correction can be estimated here.

## 4. Engineering performance and provenance

**Preserving the full record worked technically.** The controller verified 6,798 earlier-turn appearances in 576 research requests. Each was joined to prior model output, staged calls, actual next receipts and eligible history, with separate current injection events. Earlier roles can contain empty system updates. They do not create synthetic assistant replies. On the Mac the explicit preservation argument kept earlier reasoning. On the first field control the SDK restored system sections in a different order on four later requests. The subsequent wheel subjects used stable order. The original technical stop at 660061 xhigh remains in the record. A later branch qualified a narrow adapter for a previously omitted reasoning-only assistant response.

We captured the exact HTTP bytes and independently reapplied the pinned engines' templates and tokenizers, covering all 639 measured requests. Across all replayed prompts, 151 reasoning occurrences required trimming boundary whitespace for matching. Call IDs are on the wire but are not rendered literally by this template. No missing tested role content or parsed function argument was observed in the effective-render check. See [render.json](data/phase-iic0/tables/render.json). These checks cover the request and its equivalent server rendering. Internal attention and historical GPU cache state remain unobserved.

| Research measurement | Median | P95 | Maximum |
| --- | ---: | ---: | ---: |
| Cold worker ready, ms | 509.49 | 550.95 | 599.99 |
| Frozen institutional state copy, ms | 0.253 | 3.669 | 6.716 |
| Controller reconstruction, ms | 0.207 | 0.956 | 2.142 |
| Pi restore, ms | 3.21 | 3.77 | 4.36 |
| Preflight, ms | 49.90 | 96.26 | 127.15 |
| Dispatch, ms | 3.88 | 5.33 | 12.92 |
| Time to first nonempty delta, s | 5.40 | 23.12 | 263.10 |
| Provider interval, s | 41.25 | 78.51 | 279.83 |

The timings pool related attempts for descriptive analysis. Use the [distributions](data/phase-iic0/tables/distribution.json) for denominators. Some components nest within others. The provider median covers 575 requests with observed timing. Cold startup remained small relative to inference and gave a strong isolation boundary. No warm-worker alternative was introduced. Profiling did identify a separate cost in the [reservation lookup](data/phase-iic0/lookup.json). Scanning SQLite overflow pages on 256 simulated records took a median 24,892 µs, compared with 36 µs using the covering index. The aggregate was identical. The change is limited to the new series.

Among requests with reuse enabled, the 74 observed inputs at or below 8,192 positions had median fresh prefill and decode of 271.6 and 48.2 tokens/s. For 82 requests over 65,536 and at most 131,072, the corresponding rates were 141.4 and 39.0. Median preflight rose from 27.3 to 93.6 ms. These [length groups](data/phase-iic0/tables/context_bands.csv) differ in task, throughput history and batching as well as position. On S2 the SQLite file grew from 2,015,232 bytes at 16 turns to 19,120,128 at 64. Recorded verification grew from 51.49 to 486.21 ms. C1 verification took 1,105.82 ms. Context and event copying have a measurable cost, but replacing the isolated worker is not justified by these measurements.

### Execution and tracing

The late follow-ups provide two negative controls on apparent success. In the recovery study both new jobs exited zero but the last program filtered candidates with an incorrect assumption. In the archive study neither unchanged cold control repeated the original error. No source-masking effect was established. Of 179 unique executed programs in the campaign, 149 exited successfully without truncation. All 179 were rerun in the isolated kernel. The environments matched throughout. The exact output check matched 178. The remaining failed assertion printed an identical mathematical set in different orders. Its exact comparison remains false in [reproduction.csv](data/phase-iic0/tables/reproduction.csv).

The dedicated Collegium Langfuse project used environment collegium-ii-c0. Trace admission and delivery remained separate from the engineering session. The restricted sidecar alone read the tracing configuration. Content capture was off. [Strict live readback](data/phase-iic0/tables/readback.json) returned **15,961 observations, 1,328 traces, 27 sessions and 639 generations**. The 17 failed-generation indicators include the deliberately bounded provider failures. There were zero missing, duplicate, unexpected or mismatched observations. The observed input and completion totals agreed exactly. Acknowledged and separately verified records survived repeated export scans. There were 15,961 observation delivery attempts in the journal.

The offline reconstruction authenticated all delivered fingerprints, removed 8,742 copied span occurrences and counted 291 inherited institutional grant rows only in their original segments. It did not treat a sibling as another independent observation of the common prefix. The [trajectory reader](data/phase-iic0/trajectories.html) was exercised on all 47 histories over five axes at widths 414 and 1,440 pixels. Histories include forks. The direct calibrations are separately metered in [direct.json](data/phase-iic0/tables/direct.json).

### Reproducibility boundary

The [runtime registry](data/phase-iic0/provenance.json) identifies exact code and executable digests by entry. The first direct controls used e6f3755. The field used 00c8ca1. The primary wheel runtime was ef410da. The repaired adapter, 7de43ff, was introduced on entry 193. Only the I3 pairs used the 4dffece build with optional operation enumeration. R3 retained the original M4 configuration. The live binaries used Rust 1.95.0. During final qualification the host's default had changed to Rust 1.100.1. Its strict Clippy check rejected an earlier spelling of a two-byte array. The updated spelling supplies the identical bytes A and B in the same order. No live run was repeated with the change.

A clean build is not guaranteed to have the same binary hash at another path. The manifest directory is embedded in this executable. Actual observed versions and runtime digests are preserved, including a separate local and clean verification build. A verification executable built by the new compiler checked the original event and scientific records. The runbook explains the private inputs required. The compact release alone supports arithmetic, provenance and reporting checks. The original private trials, credentials, exact source programs, complete prompts, raw reasoning and recovered artifacts stay outside Git.

## 5. Qualification decision

**Accepted for bounded, single-owner synthetic research.** We demonstrated real inference, controlled intervention, failure recovery, live trace reconciliation and independent re-evaluation. We also observed ceiling effects in the scientific apparatus, unscorable behavior and sensitivity to caching. These limit the questions this version can answer.

The [clean gate](data/phase-iic0/regression.json) ran from a fresh archive of d5129fd with locked npm and Cargo dependencies. Three Pi runtime probes, 22 Rust tests, 140 integration and CLI tests, 27 definitions and five independent solver checks passed. It reran the Phase I, II-A and II-B fixture suites, including the original matrix and branch checks, 13 organization cases and 14 stress cases. The Phase I controls covered 2,036 turns excluding the branch control. The 64-agent, 16-slot fixture completed 512 turns at 21.75 turns/s. That is synthetic throughput. The trained campaign never exceeded four requests.

Checks included denied and interrupted quotes, malformed or missing usage, asynchronous recovery, isolated workers, rollback of incomplete batches, retained reasoning, actual context order and message reappearance, prospective interface changes, controlled compaction, nested branch ancestry, receipt association, program isolation, redaction and shared-prefix accounting. Fixture tests used no trained endpoint or live project keys.

We rebuilt the analysis again from the separately extracted b3c4820 checkout with the clean executable. The first comparison had caught a stale C1 JSON export that omitted the terminal indexing check. A subsequent comparison detected that the verification wrapper omitted the mathematical reconstruction flag for R3. We fixed both and reran the full check. It verified **47 institutional histories, 639 unique reservations, 179 execution comparisons, the public arithmetic and all 21 supplemental reports**. The known byte-level mismatch remained visible. All three SVG figures were regenerated from the final tables and compared byte for byte.

### Limits, safety and deviations

* The installed Mac build and matching kernels are operator-held assets. Their source, executable and launch digests are recorded. A vanilla build, modified checkpoint, different tokenizer or replacement service needs its own qualification. No experimental reasoning weights participated.
* Deadlines were 75 s on the RTX, 900 s per replica and 3,600 s for the split worker. The long prefill and loss of one foreground owner justify explicit deadlines, process supervision and an idle-service check on uncertain outcomes. A fresh worker and fixed sampling seed cannot reproduce GPU state.
* All research data were synthetic. The kernel allowed bounded numerical work with process, file, CPU, memory, network and output restrictions. Its qualification is restricted to these tasks. The sidecar cannot spend inference or modify a grade. The archived API readback establishes ingestion at the time of verification. Continued retention on an external service is outside the guarantee.
* We did not run the full factorial grid, a matched four-actor isolation campaign, independent replications of each community, million-token generation or a production deployment. No separate reasoning-token count was available. The smaller interventions are selected diagnostics. No memory or attention learner was installed.
* The wheel supports partial certificates. Both long subjects nevertheless reached full coverage quickly. Correct auxiliary results such as the sensor cycle cannot be formally filed under this schema. Fixed horizons can prolong repetition, while stopping at the first full answer censors later checks.
* The study recorded no independent actor review or new organizational roles. Peer messages supplied accurate answers without attached formal evidence. Exposure, subsequent checks, certified support and causation are distinct.

## 6. Recommended next studies

**II-C.1 · Memory.** Freeze the stock checkpoint, serving profile, instructions, allowance and communication graph. Select cuts prospectively by evidence coverage and unresolved questions, before every summary contains a final answer. Compare full history, explicit recall, extraction with scoped retrieval and an Alchemical Rabbit adapter under the same authorization contract. Snapshot index version, visible namespace, query, returned records and consolidation lineage. Distinguish a previously viewed result, a handle, a recoverable source and an actual retrieval. Include a read-only question, a bounded retrieval opportunity and an untouched research suffix. Record both logical exposure and fresh prefill. Match cold starts and confirm on separate worlds.

**II-C.2 · Attention, cooperation and stopping.** Add an explicit option to stop or wait for new evidence and retain fixed-horizon subjects as controls. Protect a follow-up allowance after an apparent solution. Measure whether it produces new predictions, independent tests or only repeated summaries. Score eligible items with CLEF offline before letting a learned decision affect visibility. Retain external control of routing, scope, grants and exposure limits. Predeclare true, false and neutral information with matched alternate paths. Measure publication success conditional on an attempt, then scientific use conditional on exposure. Separate explicit encouragement from free choice of recipient or timing.

**Custom Qwen4 checkpoints.** First pair each candidate with stock on the same wheel seeds. Then confirm on an untouched new panel of worlds. Keep backend, weight format, tokenizer and template fixed where possible. Recheck tokenization, structured calls, historical reasoning and interruption for every new manifest. Use high / 1,536 / 4,096 as one reference and low with the same headroom as a control. Hold cap and opportunity count fixed when changing effort and add an equal measured completion budget as a separate comparison. Carry forward ordinary tool failures alongside a typed reporting condition. Compare acquisition, valid submission, prediction, recovery from disconfirmation and repetition before a larger institutional study. A changed output distribution may warrant a separate cap study. Account for failed generations and management and communication costs.

The [roadmap](../../ROADMAP.md) records these as proposals. They require a new campaign and explicit resource authorization.
