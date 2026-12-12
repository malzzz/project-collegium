#!/usr/bin/env bash
set -euo pipefail
rev=3260a77d6f04ad2a5b227b1915b6a1d148140fad
dir=/bulk/shared/models/gguf/collegium/$rev/UD-Q4_K_M
mkdir -p "$dir"
cd "$dir"
fetch() {
    local shard=Qwen4-35B-A3B-UD-Q4_K_M-0000$1-of-00002.gguf
    if [ ! -f "$shard" ]; then
        curl --proto '=https' --proto-redir '=https' -fsSL --retry 4 -C - -o "$shard.part" "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/$rev/UD-Q4_K_M/$shard"
        echo "$2  $shard.part" | sha256sum -c -
        mv "$shard.part" "$shard"
    else
        echo "$2  $shard" | sha256sum -c -
    fi
}
fetch 1 d37d19099ff3c2eebc58c0bea9e0919fb4a1a4697d61e6081660762489b5f433
fetch 2 419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4
