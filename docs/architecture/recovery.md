# Failure model and counterfactuals

## Execution transaction

A single writer reserves a wave before spawning workers. Each agent can be in that wave once. The browser-free broker records each serialized body before attempting delivery. A completed response commits usage and matching wire exposures together. Tool calls are staged locally. The wave closes by applying successful outboxes in roster order and committing them with Pi entries, grants, receipts and a state delta. Interrupted or invalid tool batches do not partially advance the world. Policy rejections of individual well-formed intents are ordinary recorded results. Other intents in the batch may succeed.

An interrupted wave has reservations with no matching committed settlement. On resume, discard every outbox in it, including any peer already finished. Reconstruct each spend from recorded response usage. With a dispatch record and no usable usage, debit the whole reservation. Without dispatch, refund it. Count the lost attempt and reserve anew within the configured retry and request caps. This can overcharge or repeat inference. A provider that ignores limits or miscounts input can exceed a grant. An observed overrun halts further dispatches, charges already dispatched peers and stops the run after the current wave. Missing usage cannot establish an upper bound on true provider costs. Limit exposure to one outstanding request per participating agent. Concurrency bounds the simultaneous HTTP operations. Receipt of a complete response and a matching input position are the operational definition of exposure. An incomplete call may have reached the model.

SQLite insert or settlement failure stops progress and leaves prior commits replayable. Correct the storage fault before resuming. Writer death releases the lock. Control signals take effect at the next boundary, including pause, wake, cancel, suspend and stop. Cancel is permanent for that logical agent. It does not revoke an already running operation. A request deadline kills its worker. No arbitrary external side effect is retried as though it were exactly once. The admitted tools affect only the local ledger.

## Matched branches

From the repository root after building, use fresh paths.

```sh
cargo run -- --db runs/base.sqlite create configs/institution.json
cargo run -- --db runs/base.sqlite run --rounds 1
cargo run -- --db runs/base.sqlite checkpoints
cargo run -- --db runs/base.sqlite inspect messages
cargo run -- --db runs/base.sqlite branch runs/control.sqlite --sample 1
cargo run -- --db runs/base.sqlite branch runs/without.sqlite --sample 1 \
  --edit '{"message":"m00000002","recipient":"a1","action":"withhold"}'
cargo run -- --db runs/control.sqlite resume
cargo run -- --db runs/without.sqlite resume
cargo run -- --db runs/without.sqlite trace m00000002
```

Use `--at SEQUENCE` to select a historical quiescent state.commit. Terminal checkpoints cannot resume. A branch copies the independently verifiable prefix and appends a lineage record with parent head, state digest, edits and a sample tag. The parent can subsequently move. A child retains previously applied control effects and starts with an empty operator command queue. Newly submitted operator actions are exogenous inputs. Raw exports of related runs share the prefix. Deduplicate by event hash.

Repeat --edit for multiple changes. The supported actions are withhold, delay (positive rounds), mask, replace and summarize (operator-supplied text). Replacement and summary remove reference access for that rendering. Mask changes the sender field. It cannot remove identifying clues in free text or earlier observations. Changes affect only an existing route and only before possible exposure. A route through a different agent, publication or memory can still transmit the same information. Match and control those paths separately. The sample tag documents repetitions without overriding provider sampling.

State reconstruction covers all committed Pi entries, role and queue state, unpublished artifacts, memory, allocation balances, clocks in logical rounds and model configuration. It excludes live processes, uncommitted operations, provider caches, RNG internals, and the discarded ephemeral filesystem. The fixture can give matched semantic responses. Fresh UUIDs, wall clocks, ordering of concurrent raw events and timing make byte-identical runs inappropriate as a criterion. No stochastic inference replay claim.

## Measured deployments

A measured run requires the same --phase ledger and explicit transport opt-in after restart. Keep the phase file out of experiment forks. A process death can leave an unsettled phase reservation even before the research dispatch commits. Unknown phase usage charges the full measured prompt, maximum output and deadline. A separate institutional reservation without a dispatch is still refunded. A dispatched unknown call is charged at the larger institutional cap. Do not sum these two accounting views. They answer different questions.

Inspect `"$BIN" --db "$LEDGER" phase-status`. Pending reservations retain their slots. After the last pending deadline has elapsed and the pinned server is idle, run `"$BIN" --db "$LEDGER" phase-recover --allow-loopback` with the same operator transport. It requires the exclusive ledger lock, matching model properties, four idle slots, and zero processing and deferred requests in server metrics. It marks pending entries lost, sets their end bound to the original deadline and retains all their charges. If any condition fails no slots are reclaimed. Resume the experiment through its normal run command with the original ledger. The interrupted wave is still subject to recovery, retries and grant limits. A permanently lost service can leave charges pending indefinitely.

This check assumes exclusive operator control of the service. It cannot fence another operator or repair a corrupted ledger. Existing admission decisions are durable. Never replace the phase file to bypass a stuck reservation. The four-slot kill and queue tests use a controlled HTTP server. The deployed server's health, slots and queue fields were observed independently.
