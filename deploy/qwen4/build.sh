#!/usr/bin/env bash
set -euo pipefail
mkdir -p "$HOME/collegium-q4"
cd "$HOME/collegium-q4"
rev=a96a04da020c5ca9bc881d9752d67d409436295a
if [ ! -d llama.cpp ]; then
  git init llama.cpp
  git -C llama.cpp fetch --depth=1 https://github.com/ggml-org/llama.cpp "$rev"
  git -C llama.cpp checkout --detach "$rev"
fi
test "$(git -C llama.cpp rev-parse HEAD)" = "$rev"
export PATH=/usr/local/cuda-12.8/bin:$PATH CC=/usr/bin/gcc-13 CXX=/usr/bin/g++-13
cmake -S llama.cpp -B build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=86 -DCMAKE_BUILD_TYPE=Release -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=ON -DLLAMA_OPENSSL=OFF -DLLAMA_CURL=OFF -DLLAMA_BUILD_WEBUI=OFF
nice -n 10 cmake --build build --target llama-server -j12 > build.log 2>&1 || { tail -40 build.log; exit 1; }
build/bin/llama-server --version
