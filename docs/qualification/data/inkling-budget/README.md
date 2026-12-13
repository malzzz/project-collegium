# Inkling budget evidence

[Report](../../inkling-budget.md) · [Design](../../../research/inkling-budget.md) · [Deployment](../../../../deploy/mac/screen/inkling-budget.json)

Every row belongs to the single historical device 660047, with the exception of the separately labeled two-device termination counts in contrasts.json. A branch is a dependent continuation. Eligibility, rendering, computation, acknowledgement and formal scientific support have different meanings.

| File | Interpretation |
| --- | --- |
| [boundary.json](boundary.json) | Verified source cut, ledger identity, pending receipts, evidence checks and prior computation. The last two historical requests describe the observed failures after the cut. |
| [openings.json](openings.json) | Non-generating preflight and subsequent wire, slot, render and token hashes. Compare the top-p value at binary32 precision on the active slot. |
| [attempts.csv](attempts.csv) | One row per new dispatch, in execution order. Turn counts successful opportunities **since** the cut. Retained counts all successful prior turns, including the historical three. Counters and durations are reported at settlement. |
| [arms.csv](arms.csv) | Suffix totals, cumulative output to first and complete support, stop reason, head and branch hashes. Raw status can be series_limit at the one-call cap. |
| [computations.csv](computations.csv) | Sandbox job outcomes, replay, error category, literal check of the program inputs, and next exposure. Dictionary checks supplement the earlier labelled-vector detector. The payload hash omits only elapsed time. |
| [filings.csv](filings.csv) | Proposed and evaluated events with original support and complete-path checks on the actual citations. |
| [native.json](native.json) | One-based sampled offsets for the five native delimiters. Interior excludes markers and terminal EOG. The sample hash covers all emitted IDs, including controls. Server stop is independent of the API finish field. |
| [contrasts.json](contrasts.json) | Paired request and response prefix lengths, observed tool and artifact ID drift, and earlier termination counts. Later rows compare the same attempt number, without assuming matched state. |
| [service.csv](service.csv) | Provider timing and the independent one-slot task join. Empty Qwen budget flags are inapplicable to Inkling. |
| [comparison.csv](comparison.csv) | Panel costs and dependent continuations. Reported output includes inherited tokens. Charged output applies only to the named experiment. Identifiable and all_paths_identifiable refer to every collected measurement. The cited_paths column counts positive submitted entries forced by cited paths alone. A blank is unavailable or unreached. |
| [accounting.json](accounting.json) | Admission limits, session and elapsed clock checks, manifest, executable IDs, GPU placement, optional gate, independently summed bill, readback and outbox totals. |
| [sdk-replay.json](sdk-replay.json) | Detached Pi timings, saved request and reply hashes, worker identity, exit status and proposed-call equality. Nothing from these parser tests was settled. |
| [discovery.svg](discovery.svg) | Cumulative supported transitions against inclusive output, including the common prefix. No inferred intermediate credit. |

## Offline checks

From the repository root run `python3 experiments/screen/verify_inkling_budget.py`. This checks redacted counts, hashes against the pinned plan, matched pairs, reservation arithmetic and telemetry totals. It never opens a socket. To redraw the figure use `python3 experiments/screen/inkling_figure.py` in the existing Matplotlib environment.

Protected reconstruction requires the sealed series, Linux sandbox, pinned analyst dependencies and code in this checkout. The following reads the historical meter through an immutable SQLite connection, uses the copied prefix, runs the recorded synthetic computations in isolation and compares the redacted output to the checked-in files. It does not perform inference or telemetry delivery.

```sh
umask 077
export COLLEGIUM_ROOT="$PWD"
export COLLEGIUM_BIN="$PWD/runs/inkling-budget/collegium"
export PYTHONPATH="$PWD/experiments/screen:$PWD/experiments/iic0:$PWD/scripts/otel:$PWD/runs/screen/analyst"
python3 experiments/screen/inkling_results.py \
  runs/inkling-budget/series runs/iq4/work/runs/screen \
  --check docs/qualification/data/inkling-budget
```

The frozen operator used the 90e26c2 archive in runs/inkling-budget/work. Its private copy of deploy/mac/screen/manifest.json was replaced by the registered inkling-budget.json. Ledger entry IDs start at 25 after the 24-entry parent. The three inherited grants are entries 4–6. No row from the parent belongs in the diagnostic outbox. Use the distinct root and per-arm hashes before joining ticket IDs. Credentials, program text, slot logs, actual inputs, receipt contents and sampled IDs stay private.

For a detached timing check with those same protected paths and exports, use the following commands. Each waits 315.122 seconds after the first frame before supplying the stored stream. The result is a local parse comparison. No broker, science tool or live model participates. Do not write the output back into the original receipts.

```sh
base="$PWD/runs/inkling-budget"
python3 experiments/screen/inkling_replay.py "$base/series" "$base/work" --delay-ms 315122
python3 experiments/screen/inkling_replay.py "$base/series" "$base/repair" --delay-ms 315122 --provider-timeout-ms 600000
```
