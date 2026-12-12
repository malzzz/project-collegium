# Collegium contributor guide

This is a private scientific instrument. Keep all test subjects synthetic, endpoints opt-in and artifacts local. Never use ambient provider credentials or install global services. Keep worker sandbox failures fatal. Do not grant shell, generic file access, external extensions or arbitrary network to a model.

Read HANDOFF.md and the ADRs. Record consequential changes and negative evidence in docs/engineering-journal.md. Preserve independent communication stages, causal IDs and the ledger invariant. Add regression tests with policy, runtime and recovery changes. Validate with npm ci --ignore-scripts, npm run probe, cargo fmt --check, cargo clippy --all-targets -- -D warnings, cargo test, cargo build and python3 -m unittest discover -s tests. Exclude databases, transcripts and scratch from commits.
