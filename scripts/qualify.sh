#!/usr/bin/env bash
# Run in a clean local checkout. All generated data goes under a fresh directory.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
out=${1:-runs/qualification}
if [[ -e "$out" ]]; then
    echo "Use a new output directory" >&2
    exit 2
fi
mkdir -p "$out"
export COLLEGIUM_ROOT="$PWD"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-6}
npm ci --ignore-scripts --no-audit --no-fund
PI_OFFLINE=1 npm run probe 2>&1 | tee "$out/probes.log"
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked | tee "$out/rust.log"
cargo build --release --locked
target=$(cargo metadata --no-deps --format-version 1 | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
export COLLEGIUM_BIN="$target/release/collegium"
"$COLLEGIUM_BIN" doctor | tee "$out/doctor.json"
python3 -W always::ResourceWarning -m unittest discover -s tests -v 2>&1 | tee "$out/integration.log"
if grep -q 'ResourceWarning:' "$out/integration.log"; then
    echo "Resource leak in integration suite" >&2
    exit 1
fi
python3 experiments/qualify.py "$COLLEGIUM_BIN" "$out/discovery"
python3 experiments/counterfactual.py "$COLLEGIUM_BIN" "$out/branch"
if [[ ${2:-} == --bench ]]; then
    python3 experiments/benchmark.py "$COLLEGIUM_BIN" "$out/benchmark"
    python3 experiments/benchmark.py "$COLLEGIUM_BIN" "$out/load" --agents 64 --rounds 8 --slots 16 --repetitions 1
fi
