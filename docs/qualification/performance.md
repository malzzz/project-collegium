# End-to-end throughput

Ubuntu 24.04 x86-64, 64 visible CPUs, Node 22.23.2, release Rust build, disposable bubblewrap process per grant. SQLite WAL with FULL synchronous. The entire run command is timed, including open, verified replay, fresh processes, Pi SDK setup, fixture, staging and commits. Local concurrent load was uncontrolled. These are synthetic whole-turn rates. They say nothing about GPU prompt processing or generation throughput.

For 16 logical researchers each doing two turns, two trials in reverse slot order yielded the following results. Median and p95 refer to the per-request worker interval and exclude queueing before a physical slot. The hashes of all 32 request bodies paired with actors and ticket IDs agreed across all ten runs.

| Slots | Observed peak | Turns/s range | Median worker ms range | p95 worker ms range |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 1.629–1.695 | 576.5–610 | 632–638 |
| 2 | 2 | 3.226–3.33 | 571–615 | 651–654 |
| 4 | 4 | 6.015–6.204 | 619–637 | 667–713 |
| 8 | 8 | 10.682–10.888 | 659.5–688.5 | 733–752 |
| 16 | 16 | 16.371–16.522 | 790.5–832.5 | 900–912 |

The larger stress case used 64 logical researchers, 16 slots, eight rounds and journal compaction every two turns. It recorded 5,533 events, 512 successful turns, 27.937 s wall time, 18.327 turns/s and 925 ms p95. A separate verify process replayed and checked the 6,385,664-byte database in 109.41 ms. One trial. This exercises repeated restoration and a longer log. It does not establish a capacity limit.

The 2-slot stall regression initially failed. Buffered ordered collection held up independent work behind a slow first provider call. Unordered refill with roster-ordered settlement retained the logical barrier while letting the remaining three agents complete dispatch in the other slot.

A fresh worker costs roughly half a second or more here. The durable wave retains one outcome per active participant, regardless of the physical slot count. The broker buffers complete SSE before passing it to Pi. Replay currently loads events into memory. Large payloads, long histories and huge populations need a separate memory and latency study. The measured workload does not justify distributed coordination.

See [concurrency data](data/concurrency.json) and [load data](data/load.json), including build digests. Reproduce from a release build with

```sh
python3 experiments/benchmark.py "$TARGET/release/collegium" runs/bench
python3 experiments/benchmark.py "$TARGET/release/collegium" runs/load --agents 64 --rounds 8 --slots 16 --repetitions 1
```

## Clean archive confirmation

A clean archive of db1c035 was installed from the lockfiles, built into a new Cargo target and exercised with the same script and workload. The request digests matched the development series. The 32-turn range at each setting was 1.891–1.900 turns/s with 1 slot, 3.607–3.635 with 2, 6.686–6.767 with 4, 12.011–12.097 with 8 and 19.298–19.508 with 16. The 512-turn case completed in 23.701 s, with 785 ms p95 and 110.17 ms verification. It reached 16 concurrent workers and 5,533 events.

The clean run was faster. Both the build and uncontrolled host conditions differed, so attributing the gain to a code change would be unwarranted. See the [clean concurrency runs](data/acceptance-concurrency.json) and [clean load run](data/acceptance-load.json).
