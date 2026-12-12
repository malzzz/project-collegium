#!/usr/bin/env bash
# From Linux, forward only designated private Mac sockets. Keep in foreground.
set -euo pipefail
umask 077
directory=${1:?private local directory}
remote=${2:?Mac run directory}
shift 2
[[ "$remote" =~ ^/Users/malzzz/collegium-c0-[a-zA-Z0-9_-]+$ ]]
test -O "$directory"
test "$(stat -c %a "$directory")" = 700
test "$#" -ge 1 && test "$#" -le 4
forward=()
for instance in "$@"; do
  [[ "$instance" =~ ^(mac[0-3]|deep)$ ]]
  test ! -e "$directory/$instance.sock"
  forward+=(-L "$directory/$instance.sock:$remote/$instance.sock")
done
exec ssh -NT -o BatchMode=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=20 \
    -o ServerAliveCountMax=3 "${forward[@]}" malzzz@macpro
