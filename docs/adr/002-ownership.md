# ADR 002 · Atomic institutional boundaries

Accepted after M1 and refined during M4 and M6.

## Context

A Pi session may contain an uncommitted tool request, a receipt or a compacted summary. The experiment additionally needs the exact eligibility of a recipient, protected funds, artifact authorizations, pending operations, memory records and causal links. Replaying one transcript cannot establish that state. Committing a grant only after a call can silently lose spend on process death.

## Decision

One Rust process owns the run and one local SQLite database. It reserves each wave transactionally before dispatch and writes a durable attempt record before any provider contact. The worker accepts no general-purpose commands. A model call produces a staged outbox of bounded intents. The Rust service evaluates those intents in the predeclared population order at settlement and commits accepted effects, denials, charges, Pi entries and state delta together. A fork appends its verified historical prefix and interventions in the same transaction in a fresh database.

Raw observations retain the concurrent order in which the broker saw them. The effective institutional order is determined by the barrier and roster. An event is addressed by sequence and hash. Stable ticket, call, message, artifact and claim IDs join events. The operational projection is reconstructable from the deltas and separately checked against charges, artifact hashes and exposure events. SQLite is the authoritative store even when optional tracing is exported.

## Tradeoffs

* The grant boundary is explicit. A tool result reaches reasoning on the next ticket. Steering is possible at that boundary. Arbitrarily long Pi tool loops would require new interactive grants.
* Interrupted waves may waste finished work. Cross-agent effects never commit half a wave. Lost model calls may be charged and retried. This deliberately favors inspectability over preserving partial outputs.
* Roster order is a variable that can bias competing transfers or publications. Counterbalance or randomize the definition per replicate and record it. Worker timing alone does not choose allocation winners.
* A full event prefix per fork trades disk for stand-alone verification. Data provenance and branch secrets travel with the copy. Avoid interpreting the copied observations as new samples.
* One local writer is sufficient for this qualification. PostgreSQL would add an external dependency without removing the need for the same admission and commit protocol. Revisit transactional multi-writer storage or immutable shared prefixes when measured run size, multi-host requirements or restart latency justify them. Redis is unnecessary for current mailbox behavior.
