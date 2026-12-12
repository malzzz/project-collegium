#!/usr/bin/env bash
# Offline fixture acceptance. No credentials, SSH forward, deployment or model required.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
out=${1:-runs/acceptance-iia}
mkdir -p "$(dirname "$out")"
mkdir "$out"
export COLLEGIUM_ROOT="$PWD" CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-6}
unset COLLEGIUM_SOCKET LANGFUSE_PUBLIC_KEY LANGFUSE_SECRET_KEY LANGFUSE_HOST LANGFUSE_BASE_URL
scripts/qualify.sh "$out/acceptance" --bench
cargo build --locked
target=$(cargo metadata --no-deps --format-version 1 | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
export COLLEGIUM_BIN="$target/release/collegium"
python3 experiments/hidden_wheel.py "$COLLEGIUM_BIN" "$out/wheel"
python3 experiments/matched.py "$COLLEGIUM_BIN" "$out/matched"
python3 experiments/matched.py "$COLLEGIUM_BIN" "$out/matched-9191" --seed 9191
python3 scripts/regression.py "$out" | tee "$out/regression.json"
