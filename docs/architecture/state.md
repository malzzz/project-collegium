# Research state and inspection

The Phase I offline OTLP view is retained. Phase II-A additionally provides [live opt-in tracing and reconciliation](tracing.md) and a [separate measured qualification ledger](provider.md).

Each database is one run. Events are immutable through the application and protected by SQL update/delete triggers. SQLite WAL, FULL synchronous and a cooperative file lock serialize institutional changes. The control table admits operator requests independently. Logical IDs are scoped to a run. A committed event is addressed by its hash and sequence. The first event hash identifies the run. A cause beginning with q denotes a ticket allocated in budget.reserved. A cause beginning with m denotes a publication. An exposure records both the ticket and message identifier. A response links to the selected messages without claiming that they caused its contents.

Each transition appends semantic events and a state.commit carrying an RFC 6902 delta and projected-state digest in one transaction. Dispatch and worker observations can commit between transitions. Replay verifies the chain and projection digests. Inspect reports the last committed projection even while raw events for a pending wave arrive. A reader who controls the file can rewrite the entire chain. Keep an independently saved head if tamper evidence matters.

## Private workspaces

The workspace is a logical set of immutable artifacts and research entries, backed by the institution store. A new disposable /work in a private mount and network namespace is created at each invocation. Arbitrary filesystem writes cannot become durable research artifacts. The archive tool accepts literal names and text. No paths are interpreted. Use retrieve with an artifact identifier. The owner, an initial public artifact, or a reference in an acknowledged publication authorizes retrieval. inspect is for a trusted experimenter and can see private state. Protect both SQLite and all exports.

A research journal stores typed hypotheses, revisions, investigations, questions, notes, observations and abandonment with references. Assignment is separate. Claims and evidence have their own records. No inference result alone confers a verified status.

## Replaceable mechanisms

* PersistentMemory receives scope, reader, query and world state. Scoped checks configured scopes and optional reader and writer allowlists. Personal reads are owner-only. Group reads also require group membership. All non-owner reads require a communication edge and a completed previous round. The reviewer demonstration disables shared memory. Empty scopes disable storage and retrieval. This baseline is lexical.
* ContextRetrieval selects recent eligible records. The renderer injects selected records through Pi's context hook. The transport compares them to the actual wire body and records exposures. Explicit recall results appear in a later receipt.
* Consolidator runs offline at an inactive boundary. Extractive appends a private digest and source references without invoking a model. It never deletes earlier notes. Pi history compaction separately appends an extract of recent journal entries and charges zero model tokens.
* ArtifactRetrieval enforces access. The authorization layer belongs outside a future vector index. A future provider can retain a sidecar index if branch lineage, visibility and snapshots stay coherent.

## Analysis exports

`export` writes one full event per JSONL line. This includes serialized requests and private research. `export --otlp` produces a separate offline OTLP/HTTP JSON object for completed dispatched attempts, grouped by experiment with a nested generation span. It includes model IDs, ticket IDs, usage source and counts. Review even this smaller output before sharing. Actor hashes are pseudonyms, not anonymity guarantees. No network client for observability or credentials are needed. See the [Langfuse native OpenTelemetry mapping](https://langfuse.com/integrations/native/opentelemetry) and [OTLP specification](https://opentelemetry.io/docs/specs/otlp/). Shape and omission of private fixture content are tested locally. The original Phase I tests were offline.
