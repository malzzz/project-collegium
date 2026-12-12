# Project Collegium

Private experimental institution for synthetic research with persistent Pi agents. See [handoff](HANDOFF.md), [engineering journal](docs/engineering-journal.md) and [runtime decision](docs/adr/001-runtime.md).

On Ubuntu 24.04 with Node 22.19+, Rust 1.95 and working bubblewrap user namespaces, from the project root run

```sh
npm ci --ignore-scripts
npm run probe
cargo build --locked
cargo run -- --db runs/slice.sqlite create configs/slice.json
cargo run -- --db runs/slice.sqlite start --rounds 1
cargo run -- --db runs/slice.sqlite inspect agent ada
cargo run -- --db runs/slice.sqlite resume
cargo run -- --db runs/slice.sqlite verify
python3 -m unittest discover -s tests
```

Each create requires a fresh path. The default fixture exercises the real upstream Pi AgentSession and OpenAI adapter. No trained model or external service participates.
