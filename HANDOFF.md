# Handoff

M0–M5 implemented. See docs/engineering-journal.md, docs/research/discovery.md and docs/architecture. Fresh scientific runs and branch tests passed with synthetic providers only. Data in .lab is generated, disposable and excluded. No global services, external publication or authorized real-model endpoint.

Next M6. Profile concurrency, inspect bottlenecks and failure behavior, qualify sandbox restrictions, rerun the full suite and experimental series from locks, add operational and systemd guidance, final review and report. Retain fixture labeling. Use cargo metadata for the host-specific target directory and COLLEGIUM_BIN for release-mode Python tests.

M6 in progress. Head-of-line scheduling regression fixed. Benchmark scripts and initial timings are in place. Further qualification must use the final release build. Rerun locks, tests, all conditions and a branch, then finish documentation. Final review should check the provider guard on invalid tool batches, budget denials, exact export validation and startup isolation.
