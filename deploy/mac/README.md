# Stock Qwen4 · Mac Pro

Operator guide for an explicitly authorized local campaign. Linux retains both sandboxes, institutional ownership, the private campaign meter and the trace sidecar. The Mac runs only the installed server under the operator account. No inbound TCP listener, launch daemon, global package or reboot is needed. The RTX reference is described [separately](../qwen4/README.md).

## Identity

The installed tree is /Users/malzzz/macpro-llama/v1.1.1-tosh on macpro. It contains the shallow v1.1.1 release tree at 1579b02545274244eb159d204218d8dfab37baf0 plus an operator-supplied port of the ToshLLM v0.89 patches. The server reports b1-1579b02. Its executable digest and the local patch identify the actual experiment. A base commit alone is insufficient. The patch, build-mac.sh and kernel directory are installation assets. Keep the patched source, binary, and matching precompiled shaders together. The manifest does not make a vanilla checkout equivalent.

On the operator account use these read-only checks before a launch.

```sh
ssh malzzz@macpro
cd ~/macpro-llama/v1.1.1-tosh
git -C llama.cpp rev-parse HEAD
git -C llama.cpp status --short
./build/bin/llama-server --version
shasum -a 256 tosh-v1.1.1.patch build/bin/llama-server
shasum -a 256 build/bin/kernels/* | shasum -a 256
shasum -a 256 ~/models/Qwen4-35B-A3B-UD-Q4_K_M-*.gguf
GGML_METAL_DEVICES=4 TOSH_FA_AMD=1 ./build/bin/llama-server --list-devices
ps -Ao pid,rss,comm | grep llama-server
```

Compare with [the deployment set](manifest.json). The installed serve.sh defaults to a modified Uncensored-AD model. Never use it for the stock comparison. The private [launcher](serve.sh) selects the stock UD-Q4_K_M pair checked against the RTX reference. It fixes the executable digest and file sizes. Verify both full model hashes before a new campaign. Here kernel_list_sha256 is over shasum output including the relative paths exactly as above. The result is host installation evidence. No weights or system binaries live in Git.

## Scoped launch

Use one fresh private run directory on the Mac and a different private local directory under the new campaign's ignored output tree. The paths below are examples. Do not reuse an existing directory, replace a socket or attach a new experiment to a closed ledger.

```sh
# Linux, after matching the manifest and confirming free GPUs
umask 077
remote=/Users/malzzz/collegium-c0-example
ssh -T malzzz@macpro "umask 077 && mkdir -m700 $remote && cat >$remote/serve.sh" <deploy/mac/serve.sh
ssh -tt malzzz@macpro "cd $remote && exec bash serve.sh mac0"
```

Run in the foreground. Keep the SSH connection open. Each server has a private log, PID file and .sock inside that directory. Use separate terminals with mac1, mac2 and mac3 for additional physical workers, after checking available memory. For the large split instance choose deep instead, by itself. The four replica processes each take a separate physical device through GGML_METAL_DEVICE_INDEX and expose a single model slot. The deep process uses GGML_METAL_DEVICES=4 with layer splitting, also a single slot. The per-slot sizes and deadlines are fixed by profile. A 1M split slot is never assigned to a single Vega in this test.

```sh
# Linux, separate terminal
umask 077
mkdir -m700 "$R/transport"
deploy/mac/connect.sh "$R/transport" /Users/malzzz/collegium-c0-example mac0 mac1 mac2 mac3
# Check the desired endpoint from another local terminal
curl -fsS --unix-socket "$R/transport/mac0.sock" http://localhost/health
ssh -T malzzz@macpro 'cd ~/collegium-c0-example && /usr/bin/python3 - 1' <deploy/mac/sample.py
```

The Linux transport helper validates the remote path and local directory mode. The agents never see either path. Counters, PID, log inspection and controlled shutdown are operator functions. Keep server logs and sampler outputs private. Before stopping, check for active requests on /metrics. End the foreground process with Ctrl-C, or verify its PID, executable, private socket and working directory before sending SIGINT solely to that PID. Check for exit and reclaimed memory, then end the matching SSH forward. Do not use broad process-name kills. A disconnected terminal is insufficient proof of shutdown. Keep the original credentials and event stores separate.

## Reproduction boundary

The installed build uses AppleClang 21.0.0.21000101 with embedded Metal shaders, private GPU layers and CPU-mapped embedding weights. The operator build recipe uses the Command Line Tools developer directory, CMake and Ninja targeting x86_64 macOS 14 with AVX2 and dynamic MoE enabled. No rebuild during this campaign. To reconstruct on replacement hardware, stage a clean source tree at the base revision, apply the exact locally retained patch in a fresh directory, inspect the result against the preserved tree, and use the retained build-mac.sh recipe and matching kernels. Re-qualify if any digest, embedding mapping, hardware choice, tokenizer, template, KV setting or parser differs. The [experimental protocol](../../docs/research/phase-iic0.md) and [contract](../../docs/architecture/calibration.md) define the checks. A rebuilt binary cannot inherit evidence from the installed one automatically.
