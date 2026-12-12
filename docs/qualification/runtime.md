# M0 runtime qualification

Run `npm ci --ignore-scripts` then `npm run probe`. The TypeScript assertions use ephemeral directories, a loopback OpenAI chat-completions SSE fixture, and Pi's faux provider for Durable. No model authentication required. Pinned release 1.10.0, Node 22.23.2. SQLite in this Node version emits an experimental warning.

| Experiment | Observation |
| --- | --- |
| SDK, first attempt | Explicit empty active list disabled even the supplied custom tool. The unknown tool generated a result and a second request. |
| SDK, corrected | Naming measure explicitly produced one validated tool result and ended the batch in one request. |
| SDK context | EPHEMERAL reached the HTTP body but was absent from saved entries. A temperature override reached the server. Throwing in the payload hook still sent a request without that override. |
| SDK queues and usage | In-flight steer and follow-up arrived in separate requests in that order. Five calls overall, fixture usage 50 input and 20 output. |
| SDK restoration | Externalized header and entries restored session identity. Branch at the first tool result excluded later turns. Appending a supplied compaction replaced prior visible messages with SUMMARY. No generated summary model tested. |
| RPC | Fresh pinned CLI with tools disabled, local provider. Prompt acceptance followed by agent_start, turn and message events, agent_end and agent_settled. HTTP receipt asserted. |
| Durable | Child process exited 42 inside faux provider after SQLite admission. Reopen, resubmit same request ID, one new beforeRequest and one provider call, settled done. Another duplicate returned the same result. Fork obtained a distinct conversation ID. |

The forced exit covers process loss during generation. It does not establish power-loss durability, atomic external side effects or reproducible stochastic outputs. See [ADR 001](../adr/001-runtime.md).
