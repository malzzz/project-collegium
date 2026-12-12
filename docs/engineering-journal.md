# Engineering journal

## M0 · 2026-12-12

Started from an empty project directory except for the pre-existing graft cache. Git initialized here. Node 22.23.2, npm 10.9.8, Rust 1.95, Ubuntu 24.04 x86-64. No local inference endpoint explicitly authorized. No global installs or production infrastructure. Cloned upstream tag v1.10.0 (23b38e60d3506a7fefc2b31db65e680f4d7a8350) in ignored .lab. The installed Pi CLI is outside the experiment. Both runtime candidates are pinned locally. Bubblewrap network namespaces available.

Open questions before runtime selection include the difference between queued prompts and completed work, what happens to context injections on restore, tool-round termination, automatic spending on recovery, and how to obtain an authoritative rendering of actual provider input.

M0 probes passed after fixing a wrong assumption about the empty tool list. A throwing provider hook was explicitly tested and failed open. Durable's recovery is real and creates an accounting coordination problem if combined with a second scheduler. Selected the SDK with a separate transport grant. See ADR 001 and qualification/runtime.md.
