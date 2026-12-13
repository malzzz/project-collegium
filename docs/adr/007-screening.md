# ADR 007 · Shared reservations for independent subjects

Accepted for the [model screen](../research/model-screening.md) on 13 December 2026.

## Decision

Use the measured request and history contract of [ADR 006](006-calibration.md). Keep one authoritative writer per institution. Separate databases prevent peer information paths. Each investigator retains one fixed server for the entire world. The first call requests a cold prefix even if another institution just occupied the device. Keep a neutral Pi label inside each screening conversation because a preview showed that the SDK includes its provider model name in the system message. Bind the actual model alias in the serialized request and verify the deployment independently. Each prior phase retains its original profile semantics.

The earlier phase meter locked an entire invocation and summed invocation times. That serialized independent trials and excluded time spent on weight loading. For screening, a distinct SQLite v4 file tracks one clock, six named profiles, physical device placement and the three legal worlds. Initialize it before the first launch. Use the larger of elapsed UTC and elapsed Linux boot time, refusing clock discontinuity while active. Persist the close. Earlier files keep their own version, clock and locking.

* Hold a shared campaign file lock for ordinary screening traffic and require exclusive access for recovery. A unique live session index prevents overlapping sessions on one GPU or one profile. Each profile here has one process and one slot. A separate unique index prevents two open grants for that model.
* Serialize admission with a short immediate transaction. Check global reservations, model occupancy and completion, stage and world charges, wall headroom, and unresolved reservations before inserting the immutable request. Hold no SQLite write transaction over the network. A preliminary check can reject work early. Only the durable reservation authorizes dispatch. Only that session can settle its own entry.
* Reserve the complete output allowance even near a boundary. Unknown work retains the whole deadline and output. Keep each late or missing result outside the verified success count. No controller can convert a blocked preparation to a provider attempt. Exhaustion can strand a final partial grant.
* Preserve the two distinct signals of a worker timeout. Institutional settlement records a failed attempt. If the future was dropped, the external reservation remains unresolved until its deadline has expired, all controllers have drained and the observed matching service is idle. A later blocked retry can leave an additional institutional ticket without a corresponding model call. Preserve both events. No earlier experiment or budget may be reopened.

## Qualification and limitations

The bounded [operator](../../experiments/screen/operator_run.py), [admission implementation](../../crates/collegium/src/phase/screen.rs), [independent audit](../../experiments/screen/account.py) and original cold Pi adapter implement the design. [Fixture checks](../../tests/test_screen.py) exercise the native Inkling wire shape and receipt, blinding and journal projection. The Rust tests include four competing owners with input capacity for one final request. The operator uses the approved manifest, not an arbitrary alias chosen by a subject.

A cold server can require materially different prefill work for the same task. A uniform client deadline is a treatment. Exact input and output counters are different from server activity visible after a disconnected request. The integer service record corroborates reported usage when present. It cannot turn a lost stream into an accepted response. The [screening deployment notes](../../deploy/mac/screen/README.md) explain the placement and custody boundaries. See [the ledger and reporting protocol](../research/model-screening.md) before comparing results.
