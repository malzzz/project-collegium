#!/usr/bin/env bash
# One foreground invocation. A transient scope prevents loss of a terminal
# from restarting or duplicating a research request. No unattended schedule.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
: "${COLLEGIUM_BIN:?select the release executable}"
base=$PWD/runs/screen
[[ -d "$base" && ! -L "$base" && "$(stat -c %a "$base")" = 700 ]]
case "$1" in
    prepare) exec python3 experiments/screen/operator_run.py prepare ;;
    start|primary1|primary2|gate|held1|held2) [[ "${2-}" = --authorize-local-generation ]] ;;
    *) exit 2 ;;
esac
log="$base/$1-$(date +%s%N).log"
echo "$log"
rc=0
systemd-run --user --wait --quiet --collect --unit="collegium-screen-$1-$$" --service-type=exec \
    --working-directory="$PWD" --property=UMask=0077 --property="StandardOutput=append:$log" \
    --property=StandardError=inherit --property=Restart=no --property=RuntimeMaxSec=10800 \
    /usr/bin/env -i PATH="$PATH" HOME="$HOME" SSH_AUTH_SOCK="${SSH_AUTH_SOCK:-}" \
    COLLEGIUM_ROOT="$PWD" COLLEGIUM_BIN="$(realpath "$COLLEGIUM_BIN")" \
    python3 -u experiments/screen/operator_run.py "$1" --authorize-local-generation || rc=$?
tail -12 "$log"
exit "$rc"
