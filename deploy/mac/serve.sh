#!/bin/bash
# One supervised, local-only instance. Run on macpro in a fresh private directory.
set -euo pipefail
umask 077
ulimit -c 0
test "$(id -un)" = malzzz
base=/Users/malzzz/macpro-llama/v1.1.1-tosh
bin=$base/build/bin/llama-server
model=/Users/malzzz/models/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf
test "$(shasum -a 256 "$bin" | cut -d' ' -f1)" = 6b849140157f208d04cda966c6cb997192874c402186efe0a2fbf1f2a38376a0
test "$(stat -f %z "$model")" = 23664328800
test "$(stat -f %z "${model/00001/00002}")" = 11520258240
test "$(stat -f %Lp .)" = 700
case "$1" in
  deep) devices=GGML_METAL_DEVICES=4; ctx=1048576; deadline=3600; threads=12 ;;
  mac[0-3]) devices="GGML_METAL_DEVICE_INDEX=${1#mac}"; ctx=262144; deadline=900; threads=4 ;;
  *) echo "choose deep or mac0..mac3" >&2; exit 1 ;;
esac
sock="$PWD/$1.sock"
test ! -e "$sock" && test ! -L "$sock" || exit 2
echo "$$" >"$1.pid"
exec /usr/bin/env -i HOME="$HOME" PATH=/usr/bin:/bin "$devices" TOSH_FA_AMD=1 "$bin" \
    --model "$model" --alias collegium-qwen4-3260a77d --host "$sock" --cors-origins localhost \
    --offline --no-agent --no-webui --no-mmproj --no-warmup --metrics --jinja --reasoning-format deepseek \
    --ctx-size "$ctx" --parallel 1 --no-kv-unified --no-context-shift --cache-ram 0 --ctx-checkpoints 8 \
    --split-mode layer --fit off --flash-attn on --cache-type-k q8_0 --cache-type-v q8_0 \
    --batch-size 2048 --ubatch-size 128 --n-gpu-layers all --threads "$threads" --threads-batch "$threads" \
    --timeout "$deadline" --n-predict 4096 --temp 1 --top-p 0.95 --top-k 20 --min-p 0 \
    --presence-penalty 0 --repeat-penalty 1 --log-verbosity 4 > "$1.log" 2>&1
