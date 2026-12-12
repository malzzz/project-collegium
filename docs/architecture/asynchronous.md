# Running one institution with independent progress

[ADR 005](../adr/005-causal-scheduling.md) sets the causal contract. The scheduler is compiled into the existing Rust executable. It owns a single SQLite writer per active institution. Provider I/O and isolated workers overlap on that owner. Prepared numerical jobs run on blocking threads. The trusted operator can examine any local event. Agents see a projection.

## Reading a trajectory

```mermaid
sequenceDiagram
    participant A as Researcher A
    participant R as Institutional owner
    participant B as Researcher B
    R->>A: q1 reserved at cut X
    R->>B: q2 reserved at cut Y
    B-->>R: Staged publication
    R->>R: Settle q2, publish and route
    R->>B: q3 at cut Z
    Note over A: Input and grant remain at X
    A-->>R: Return q1
    R->>R: Recheck writes, settle q1
    R->>A: q4 may attend eligible delivery
    Note over A,R: Only actual provider content proves exposure
```

The figure is one possible order. Admissions and settlements interleave. The event sequence and state.commit references determine what was available. UTC stamps measure timing. Causal links use the recorded view and ticket. A session can have multiple terms of work across processes. A ticket carries exactly one agency decision and one possible model request. Ticket and artifact IDs are local to a lineage. Join independent streams by event hash, experiment root, branch and phase entry.

* **S0** reserves each ready roster member as part of a wave. Parallelism limits physical starts. Settlement follows roster order after all workers finish. The next wave cannot run ahead. Existing definitions omit study and retain their original path. S0 with a study logs logical decisions. A logical reservation can wait in the physical queue. Measure ready-to-worker separately from ready-to-decision.
* **S1** grants the oldest waiting eligible identity. Service age is the number of intervening admissions. Roster order breaks ties. A completed actor that remains eligible joins the queue again.
* **S2** adds 1 for ordinary delivered mail, or 2 for steering or requested mail, plus at most 3 of formal one-grant priority. Mail urgency is a maximum across messages. Age and roster break ties. At twice the current eligible count, the oldest waiting participant gets the next admission ahead of priority.
* **S3** reserves every other decision, starting at index 0, for the oldest candidate whose next affordable grant is protected. Unused opportunities revert to FIFO. The intervening decisions are always FIFO. A grant can use protected group exploration, then personal exploration when cadence or lack of regular funds calls for it. A protected grant and a slot allocation are distinct policy decisions.

The [ranking interface](../../crates/collegium/src/scheduler/rank.rs) receives only eligible candidates. Authority to select a purse and commit a reservation remains outside the ranking method. The ledger, pending identity, pool and available slots are checked regardless of selected policy. The service guarantee applies to continuously eligible, funded identities while admissions remain available. It cannot promise service before a short horizon, for an exhausted purse, during suspension or in the absence of a required managerial trigger.

## Timing and authority

The [owner loop](../../crates/collegium/src/scheduler.rs) logs readiness and decisions with the eligible list, account balances, requested cost, protected status, effective priority, service age, wait and available capacity. A state.commit makes the deduction and pending ticket durable. An inference.view points to that sequence and carries the hash of the complete Pi job, including history, selected injections, role instruction, authorization and current state. A later actor can be admitted before the earlier process actually starts. The cut still determines the earlier input.

The [verifier](../../crates/collegium/src/audit/cuts.rs) replays each delta, checks pending identities and conservation, reconstructs each job at its first committed reservation and compares the view hash. It cross-checks wire limits, injection positions, exposure contents, debit identity and settlement. The provider contract and display of private data are unchanged from [measured transport](provider.md). Quiescent branch ancestors retain their exact original records. If the renderer changes, use the recorded revision to reproduce its job digest.

An actor can examine mail only at an admission. Receipt of a complete provider response records exposure even if an action batch fails. Successful turns acknowledge the selected routes. This authorizes their attached evidence for that turn. The frozen copy is then available to explicit retrieval, computation preparation, exchange horizon and memory reads. Unknown references, later mail and records added by concurrently finishing peers cannot be read by guessing an ID. The owner applies staged writes to current state, never replacing the live world with an old copy. Each policy denial has its own receipt. A malformed or length-truncated batch has no accepted actions.

A formal direction changes the standing objective upon successful acknowledgement. It can be an input to the acknowledging inference as a selected message. Priority changes apply on a future reservation. Transfers use current free balances only, after excluding reservations. A conflicting transfer can therefore lose the race. Cancelled and failed reports reject new managerial dispositions in the final build. A recommendation to terminate is advisory. Operator cancellation fences outstanding effects. Already admitted work can finish and is charged.

The asynchronous tick is a settlement counter, including unsuccessful outcomes. Ready times for ordinary messages and rest start at the next tick. Configured delay adds ticks. An idle owner can advance to a future eligible delivery or wake time, subject to the turn and attempt budgets. The asynchronous rounds field limits successful turns per identity. An invocation with --rounds N permits each actor up to N additional turns within its horizon. S0 instead uses institutional rounds. A barrier between invocations is itself a treatment, so report operator pauses.

## Computation, interruption and drains

On a compute call the worker's model slot is returned. Up to twice the slot count of unsettled tickets, including computations, can exist. Each ticket runs its own scripts sequentially, under [the same sandbox limits](computation.md). The actor cannot be re-admitted while it has unsettled work. Another actor may use the available inference slot. The private result is presented to one serialized settlement with the other effects. Failure before this commit can discard an executed computation. Its staged input and known charge survive.

```sh
"$BIN" --db "$RUN" drain --wait-ms 120000
"$BIN" --db "$RUN" checkpoints
"$BIN" --db "$RUN" branch "$CHILD" --at "$SEQ" --sample 1
```

A drain queues a durable control. It stops new admissions after control application, keeps already authorized tickets until completion or deadline, and waits for computation and state writes. The return receipt identifies a verified quiescent state.commit with no pending tickets. A timeout leaves the control queued. Drain is also available on an inactive resumable async run. If an owner died with pending grants, use normal recovery first. An intermediate state during drain cannot be forked. A branch copies committed mailbox, social, research, model, ledger and scheduler state and begins with its own empty operator control queue. Scheduled deliveries and accepted control effects remain. A running service, provider cache and sampling state are external.

S0 loses unsettled wave effects after a process crash. Async loses only tickets without a committed settlement. A dispatched grant without usable usage consumes its full cap. An unsent institutional reservation is refunded. The phase ledger retains its own uncertainty and elapsed-time bound. See [series recovery](recovery.md). No stale worker is adopted. Every retry takes another grant. State verification and full snapshot copies trade throughput and storage for auditability. Before long campaigns, measure retained histories and independent verification latency again.

## Status interpretation

A temporarily empty ready set can advance the logical clock to scheduled eligible work. Paused identities and an invocation-specific turn bound can instead cause suspension. Quiescent describes an institutional fixed point such as a waiting manager with no remaining source of notifications. Limit, exhausted, inactive, stopped, overrun and series_limit are execution outcomes. Check failed agents, delivery and funding records independently. No scheduler status marks a scientific objective solved. Only the offline evaluation and recorded evidence support that distinction.
