# The instrument

The original execution and budget baseline follows. Phase II-A adds [measured provider admission](provider.md) and [controlled scientific computing](computation.md). The byte estimate below is diagnostic on the measured path.

## Execution boundary

```mermaid
flowchart TD
    A[Committed institution] --> B[Deliver eligible routes]
    B --> C[Reserve one grant per ready identity]
    C --> D[Choose mail and eligible memories]
    D --> E[Persist tickets and selections]
    E --> F[Bounded pool of isolated Pi invocations]
    F --> G[Verify and log serialized provider request]
    G --> H[Fixture or authorized loopback provider]
    H --> I[Record observed usage and wire exposures]
    I --> J[Pi validates and stages tool calls]
    J --> K[Settle in roster order]
    K --> L[Commit entries, effects, receipts and ledger]
    L --> A
    L --> M[Suspend, inspect or fork]
```

The Rust engine reads a declarative definition, creates one logical identity per member and grants at most one inference per eligible member per wave. A wave is the group of current reservations. It may require several batches of physical workers. The scheduler replenishes slots as they free up. Successful agents advance to the next round. Failed attempts can retry in the same round while peers wait at a barrier. If everyone rests, the engine jumps to the next affordable wake time subject to the round limit.

A worker receives one agent's entries, approved tools, role instruction, world projection for that agent and selected injections over stdin. It reconstructs SessionManager from header plus entries, installs a custom OpenAI-compatible provider and inline Pi hooks, then calls AgentSession.prompt. A validated batch of tools terminates that turn. Each tool acknowledges only staging. The next prompt carries the broker's authoritative receipts. The worker can never open a raw research database. The broker knows neither API keys nor an upstream Pi patch. See [ADR 001](../adr/001-runtime.md).

The provider hook fixes output length and temperature. A transport adapter compares the actual serialized request with that hook result. The Rust gate checks the model, maximum output, tool set, stream mode, input estimate and exact positions of appended context. Retries and cache warming inside Pi are disabled. No arbitrary Pi extensions, skills, prompt templates, context files, normal coding tools or shell are enabled.

## Definition

Examples are [the slice](../../configs/slice.json) and [the institution](../../configs/institution.json). Generate all six discovery definitions with [design.py](../../experiments/design.py). Each file is self-contained. Unknown fields are rejected.

| Field | Experimental meaning |
| --- | --- |
| name, objective, evaluation, seed | Label, visible scientific question, scoring protocol and apparatus generation. The seed stays out of model input. |
| models | Map of declared model keys to provider model ID, input and output caps, temperature and optional loopback port. Without a port the deterministic fixture is used. |
| profiles | Named role, instruction, model key and explicit tool allowlist. Multiple profiles may have the same role. |
| population | Stable ID, profile, remit, optional group, direct superior and per-agent model override. Reporting edges form an acyclic forest of arbitrary depth. |
| communication | Channel, directed group pairs, attention score policy, maximum exposures per grant and extra deferred-delivery rounds. |
| memory | Enabled scopes, optional reader and writer ID lists, context retrieval count and offline consolidation switch. |
| allocation | Managed transfers, cumulative per-allocator transfer ceiling, protected allotments and exploration cadence. |
| limits | Rounds, request attempts, parallelism, worker deadline, retry cap, tokens, calls per response, journal compaction cadence, institution and sender message counts. |
| initial | Map of immutable, public synthetic inputs by identifier. Agents see a workspace index and use retrieve for contents. |

The role taxonomy is fixed. Profiles, models, populations, instructions, grouping and reporting edges are data. Only directors and managers can supervise. A member may pursue a hypothesis and probe within its remit without a grant from a manager. At any time a manager may send an ordinary recommendation or request a formal direction for a direct report. The latter is a steering publication and becomes a standing objective only after the recipient's successful exposed turn. A researcher can revise a personal hypothesis, abandon a direction, publish a negative result, archive evidence or rest. Review authority is separately checked. A reviewer cannot approve its own claim.

## Channels and attention

| Channel | Permitted communication |
| --- | --- |
| isolated | No publication or cross-identity memory access. |
| hierarchy | Direct reporting edges in either direction. Multiple hops require active relaying. |
| group | Reporting edges plus same-group peers. A missing group never implicitly forms a peer group. |
| open | Any two distinct members. Broadcast to all or use the exchange. |
| exchange | Direct links as in group, plus institution-wide selective retrieval. |
| federated | Group links plus explicitly directed cross-group pairs. The exchange honors the same graph. |

A publication may target a member ID, group, all eligible members or exchange. A broadcast is filtered to authorized routes. A publication key is scoped to the sender. Same key and content returns the prior ID without another debit. Conflicting reuse is rejected. The message cap counts accepted publications. Fanout is separately visible in routing records. Communication never directly schedules another inference.

Steer is eligible at the next committed round and prioritized over ordinary mail. Deferred adds the configured delay. Passive is delivered straight to storage. Mailbox handles reveal availability without injecting content. Search turns matching prior exchange publications into requested routes. Eligibility precedes scoring. Explicitly requested mail outranks steering. FIFO uses publication order, priority uses the declared number, relevance counts overlapping objective words and manual allows only requested items. The width cap applies even to manual requests. The attention tool can examine, defer, store, clarify, forward or ignore. Clarification and forwarding require prior exposure, send permission and fresh routing and publication checks. Sender masking disables automatic reply to that sender.

Only the serialized request, matched to a complete provider response, establishes a recorded exposure. A later response references the exposed IDs. This establishes a communication opportunity. It does not establish that a finding influenced an answer. Verbatim or paraphrased material retained in personal notes may recur later. There is no general semantic taint tracker.

## Budget accounting

The initial treasury is finite. Each researcher receives the personal protected amount and each manager receives a group exploration pool. The residual is divided equally including directors and reviewers. Integer remainder stays unassigned. Set protected amounts to zero and disable managed transfers for equal static allocation. The examples use one manager per group. Multiple managers in a group receive separate pools.

A manager can transfer only unreserved regular funds from itself or a direct report to another direct report. A group pool may fund only exploration for a local researcher reporting to its manager. A director may move ordinary funds across directly supervised group managers. A protected balance is never an eligible source for a regular transfer. Saying that a transfer happened changes nothing. See budget.transferred or budget.denied.

The cadence prefers protected exploration every Nth successful turn. Protected exploration also remains usable if the regular purse cannot fit a full request. The engine labels an exploratory grant in context. It cannot guarantee intellectual novelty. A protected group pool still requires an authorized allocation. A manager can leave it idle. A request must fit a single fund, so small residuals can remain stranded. Model assignment changes future grant sizes.

Before dispatch the engine reserves input cap plus output cap. The fixture and legacy loopback controls estimate input by rounding serialized UTF-8 byte length up after division by four. This is a heuristic. Unknown usage consumes the full grant after dispatch, otherwise the ledger debits provider counts or explicitly labeled fixture estimates and refunds the rest. Observed overruns halt further dispatch. Already issued requests may finish. Every committed transition checks

```text
unassigned + current balances + pending grants + debits = initial treasury + observed excess
```

The CLI usage view splits debits by actor, role, fund and source. The communication, management, failed and retry slices overlap. Communication includes attempts that exposed mail or staged send, direction, search or attention actions. It is a whole-attempt attribution. It does not isolate marginal communication tokens. Compaction and offline consolidation are extractive and have no model spend.

## Termination and recovery

Request count limits all grants including abandoned attempts. A per-agent turn can exhaust retries independently. Run-level stopping conditions include a round or request limit, lack of a funded active identity, termination, all agents failing and observed overspend. Suspension is resumable. The run summary reports failed identities even when siblings continue. Scientific success is recorded separately. See [recovery](recovery.md) and [event inspection](state.md).
