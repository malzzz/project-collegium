#!/usr/bin/env bash
# Keep in foreground. Both socket endpoints are private to the operator.
set -euo pipefail
umask 077
: "${COLLEGIUM_SOCKET:?choose a fresh path in a private local directory}"
test ! -e "$COLLEGIUM_SOCKET"
remote=mallory@mallory-dev-1
uid_remote=$(ssh -T -oBatchMode=yes "$remote" id -u)
[[ $uid_remote =~ ^[0-9]+$ ]]
exec ssh -N -T -o BatchMode=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=20 \
    -o ServerAliveCountMax=3 -L "$COLLEGIUM_SOCKET:/run/user/$uid_remote/collegium-qwen4/server.sock" "$remote"
