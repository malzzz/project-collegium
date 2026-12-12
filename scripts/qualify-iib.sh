#!/usr/bin/env bash
# Fixture-only acceptance. No real model, trace credentials or existing databases.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
out=${1:-runs/acceptance-iib}
mkdir -p "$(dirname "$out")"
mkdir "$out"
unset COLLEGIUM_SOCKET LANGFUSE_PUBLIC_KEY LANGFUSE_SECRET_KEY LANGFUSE_HOST LANGFUSE_BASE_URL
export COLLEGIUM_ROOT="$PWD" CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-6}
scripts/qualify-iia.sh "$out/baseline"
target=$(cargo metadata --no-deps --format-version 1 | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
export COLLEGIUM_BIN="$target/release/collegium"
python3 experiments/iib/simulate.py >"$out/simulation.json"
cmp "$out/simulation.json" docs/qualification/data/phase-iib/simulation.json
python3 experiments/iib/matrix.py "$out/organizations"
python3 experiments/iib/errors.py "$out/errors"
python3 experiments/iib/stress.py "$out/stress"
python3 experiments/iib/analysis.py "$out/errors/exposed.sqlite" --graph >"$out/exposed-graph.json"
python3 experiments/iib/analysis.py "$out/errors/withheld.sqlite" >"$out/withheld.json"
