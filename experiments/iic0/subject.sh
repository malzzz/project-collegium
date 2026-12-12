#!/usr/bin/env bash
# Run exactly one explicitly authorized invocation under the local user manager.
# No installation, restart policy, timer or credentials. Output survives a lost tty.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
: "${COLLEGIUM_BIN:?pin a release executable}"
base=$(realpath "${1:?operator directory}")
name=${2:?experiment name}
shift 2
[[ "$name" =~ ^[a-z0-9-]+$ && -f "$base/phase.sqlite" ]]
mkdir -p "$base/operator"
suffix=$(date +%s%N)
log="$base/operator/$name-$suffix.log"
unit="collegium-c0-$name-$suffix"
printf 'Unit %s\nLog %s\n' "$unit" "$log"
rc=0
systemd-run --user --wait --quiet --collect --unit="$unit" --service-type=exec --working-directory="$PWD" \
    --property=UMask=0077 --property="StandardOutput=append:$log" --property=StandardError=inherit \
    --property=Restart=no --property=RuntimeMaxSec=43200 -- /usr/bin/env -i PATH="$PATH" \
    COLLEGIUM_ROOT="$PWD" COLLEGIUM_BIN="$(realpath "$COLLEGIUM_BIN")" \
    python3 -u experiments/iic0/execute.py "$base" "$name" "$@" || rc=$?
cat "$log"
exit "$rc"
