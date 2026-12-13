#!/usr/bin/env bash
# Recompute the numeric release. No new model calls or live telemetry. The
# private path re-executes recorded synthetic scripts via the isolated kernel.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
D=docs/qualification/data/phase-iic0
E=experiments/iic0
unset COLLEGIUM_SOCKET COLLEGIUM_SOCKET_1 COLLEGIUM_SOCKET_2 COLLEGIUM_SOCKET_3
unset LANGFUSE_PUBLIC_KEY LANGFUSE_SECRET_KEY LANGFUSE_HOST LANGFUSE_BASE_URL
if [[ $# -gt 1 ]]; then
    echo "Usage: scripts/verify-iic0.sh [private-campaign-directory]" >&2
    exit 2
fi
python3 "$E/verify_tables.py" "$D/tables"
python3 "$E/viewer.py" "$D/tables" "$D/trajectories.html" --check
if [[ $# -eq 0 ]]; then
    echo "Compact arithmetic and reader verified. No private input was supplied."
    exit
fi
R=$(realpath "$1")
[[ -f "$R/phase.sqlite" && -f "$R/verification/strict.json" && -f "$R/delivery.sqlite" ]]
export COLLEGIUM_ROOT="$PWD"
if [[ -z "${COLLEGIUM_BIN:-}" ]]; then
    target=$(cargo metadata --no-deps --format-version 1 | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
    export COLLEGIUM_BIN="$target/release/collegium"
fi
python3 "$E/campaign.py" "$R" --final --reproduce --check "$D/tables"
python3 "$E/blocks.py" "$R" "$D/tables" --check
python3 "$E/closures.py" "$R" "$D/closures.csv" --check
python3 "$E/paths.py" "$R" --check "$D/path-scores"

function compare_collegium_record() {
    local expected=$1 program=$2
    shift 2
    python3 "$E/$program.py" "$R" "$@" | python3 -c '
import json,sys
from pathlib import Path
source=Path(sys.argv[1])
if json.load(sys.stdin)!=json.loads(source.read_text()):
    raise SystemExit("Comparison failed for "+source.name)
print("Matched",source.name)
' "$D/$expected.json"
}
compare_collegium_record physical physical
compare_collegium_record precision precision
compare_collegium_record cases cases --reproduce
compare_collegium_record restored-reasoning reasoning_case verify
compare_collegium_record interface-journal interface verify --case i1
compare_collegium_record interface-citations interface verify --case i2
compare_collegium_record extra-thinking expansion verify
compare_collegium_record extra-cap cap_probe verify
compare_collegium_record difficulty difficulty verify
compare_collegium_record scope-cases scope_cases --reproduce
compare_collegium_record s1-checks followthrough --reproduce
compare_collegium_record s2-checks s2_case --reproduce
compare_collegium_record c1-case contact_case --reproduce
compare_collegium_record c2-case cycle_case --reproduce
compare_collegium_record operating operating
compare_collegium_record history continuity
if [[ -f "$D/recall.json" || -f "$R/private/recall-m2.json" ]]; then
    compare_collegium_record recall recall verify
fi
if [[ -f "$D/operation.json" || -f "$R/research/i3-mixed.cuts" ]]; then
    compare_collegium_record operation operation verify
fi
compare_collegium_record recurrence recurrence diagnose --reproduce
if [[ -f "$D/recovery.json" || -f "$R/research/r3.sqlite" ]]; then
    compare_collegium_record recovery recurrence verify --reproduce
fi
if [[ -f "$D/source.json" || -f "$R/private/source-plan.json" ]]; then
    compare_collegium_record source source_probe verify
fi
echo "Reconstructed reports and stored readback match. See reproduction.csv for byte-level differences."
