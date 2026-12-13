# II-C.0-E • Mac operator notes

These are records for a bounded local experiment. Any new inference requires a separate authorization, operator directory, v4 ledger, manifest and delivery journal. Never use these launchers to reopen a closed campaign.

The [deployment set](manifest.json) and [header extractor](headers.py) identify the exact GGUF files, placement and operator-selected settings. The [matched design](../../../docs/research/model-screening.md) was fixed before the clock started. All byte digests are SHA-256. The profile weights_revision is the digest of the concatenated lowercase hexadecimal file digests, in shard order. It is a local content identity. The tokenizer revision hashes canonical JSON for the GGUF tokenizer.ggml entries, with arrays represented by their type, count and digest of encoded elements. The embedded template digest covers the exact stored text. The service comparison uses whitespace-trimmed template bytes as reported by /props. Only the stock shards have a verified upstream revision from [the prior manifest](../manifest.json).

## Model inventory

| Key | Local file label | File bytes | Shards | Architecture | Device | Primary order |
| --- | --- | ---: | ---: | --- | ---: | --- |
| stock | Qwen4-35B-A3B UD-Q4_K_M | 35,184,587,040 | 2 | qwen4exp | 0 | 41, 47 |
| swift | Swift-Qwen4-35B-A3B Q4_K_XL | 36,239,364,256 | 2 | qwen4exp | 1 | 47, 41 |
| cap | ThinkingCap-Qwen4-35B-A3B Q4_K_M | 35,184,587,296 | 3 | qwen4exp | 2 | 41, 47 |
| inkling | Inkling-2-Mini UD-Q8_K_XL | 22,867,452,896 | 1 | inkling2_loop | 3 | 47, 41 |
| lean | LeanQwen-35B-A3B Q4_K_M | 36,107,027,744 | 1 | qwen4exp | 1 | 47, 41 |
| deckard | Qwen4-35B-A3B-Heavy-Deckard-UNCENSORED-Turbo-Brilliance-2.0-200x Q4_K_M | 36,582,880,960 | 1 | qwen4exp | 3 | 41, 47 |

The five Qwen headers specify 41 blocks, one next-token prediction layer, 256 experts and eight routed experts. All five tokenizer tables and merges match. Deckard also specifies BOS ID 248044, with automatic insertion off. Swift and stock have byte-identical templates. ThinkingCap and Lean share a variant that locates the prefilling tags outside a Jinja generation block. Deckard embeds a much larger instruction and mode library. We requested high without any special mode tags. Use the actual opening digests for prompt equivalence. The Swift and Lean name fields are generic (Src and Hf). A publisher's description is contextual evidence only. It cannot establish how these particular files were trained.

Inkling has 24 physical blocks, a three-pass loop over blocks 6 to 17, 128 experts with eight routed, 200,058 vocabulary entries, different BPE merges, a 1,024-position sliding pattern with periodic full attention and native JSON tool blocks. The filename includes Q8, but the actual tensor inventory is 374 F32, 330 BF16 and 40 NVFP4 tensors in this build's GGML enumeration. The 503,889,952-byte dspark file (SHA-256 3da00cf7c31bbe5662b3c0d373ecf782d74d32ef43990acc158ce60c2add72e0) declares dflash. It was inventoried only. No speculative head or vision projector participated. Qwen variants have different mixed tensor types even when labelled Q4_K_M. See tensor_types and shards in the manifest.

## Sampling evidence

The [Qwen card](https://huggingface.co/Qwen/Qwen4-35B-A3B) and Qwen headers support the common thinking sampler in the protocol. The [Swift card](https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B) emphasizes xhigh. [ThinkingCap](https://huggingface.co/bottlecapai/ThinkingCap-Qwen4-35B-A3B) reports experiments at xhigh with base sampling. [LeanQwen](https://huggingface.co/headroomlabs/LeanQwen-35B-A3B-GGUF) includes an example with temperature 0.6. We held high and the common sampler fixed. The [Deckard card](https://huggingface.co/DavidAU/Qwen4-35B-A3B-Heavy-Deckard-UNCENSORED-Turbo-Brilliance-2.0-200x) is relevant to its nonstandard template. No per-model tuning.

The [Inkling model family](https://huggingface.co/thinkingmachines/Inkling-2-Mini) has its own template. The local GGUF suggests temperature 1, top-k 0, top-p 1, min-p 0. We retained the matched sampling treatment including top-k 20 and top-p 0.95, with high mapped by its template to 0.9. The worker omits enable_thinking, preserve_thinking and reasoning_budget_tokens for this profile. Native rendering emits prior thinking and tool JSON. All models use the installed automatic common chat parser with deepseek separation. The Inkling specialization is in common/parsers/inkling.cpp. Effort, byte lengths and closure events cannot supply unreported reasoning token counts.

## Reconstructing the inventory

Use the [original Mac instructions](../README.md) to check the installed executable, source, patch and kernel list, GPU occupancy, host and paths. The installed default launcher selects an unrelated variant. The screening launcher uses the existing binary in the v1.1.1-tosh tree directly. No files in the model directories need changing.

For an authorized inventory, point R at a new private working directory. The file expressions below were reviewed on the original host. Narrow them if other checkpoints have since appeared. The header output contains embedded templates and must stay private. Check all shard hashes, sizes and mtimes again after staging. Run from the Linux repository root.

```bash
umask 077
files='models/Swift-Qwen4*gguf models/Qwen4-35B-A3B-UD-Q4*gguf Downloads/*Inkling*Mini*gguf Downloads/*ThinkingCap*gguf Downloads/*LeanQwen*gguf Downloads/*Deckard*gguf'
ssh -T malzzz@macpro "cd /Users/malzzz && python3 - $files" < deploy/mac/screen/headers.py >"$R/header.jsonl"
ssh -T malzzz@macpro "cd /Users/malzzz && printf '%s\\n' $files | xargs -n 1 -P 3 openssl dgst -sha256" >"$R/digests.txt"
python3 deploy/mac/screen/inventory.py "$R" >"$R/rebuilt.json"
cmp "$R/rebuilt.json" deploy/mac/screen/manifest.json
```

## Historical operator sequence

The Linux [foreground entry](../../../experiments/screen/operate.sh) uses a transient user unit without a restart policy. The original private root was runs/screen. Prepare is offline. It creates and previews the definitions, checks identical messages and tools and records the launch digests. Start initializes the one continuous v4 clock. Primary1 and primary2 use fresh remote folders, one private SSH forward per process socket and separate pinned workers. Only those actions with the explicit local-generation switch have live access. The one-time pair option checks for a never-started world after an earlier lost dispatch. Gate records whether both optional groups are affordable and eligible. The release procedure requires an inactive ledger and a verified discharge of all outstanding reservations.

The Mac process has a private directory, minimal environment, a single GPU index, no TCP listener and no access from subjects. The operator starts sampling once per load group. Service counters and precise integer task summaries are checked separately. Re-rendering during idle intervals uses only /apply-template and /tokenize with the original serialized body. The controller validates the exact alias, build, served template, context and slot count before grants. The first request in each institution sets cache_prompt false. Only the measured hits count as cache reuse.

Inspect local status with the pinned CLI and the new ledger. Health checks use the corresponding private socket. For example, during a live group only, `curl -fsS --unix-socket "$R/transport/stock.sock" http://localhost/health`. For recovery, wait for expiry and exclusive access, confirm the exact original worker and an idle slot and queue, and run phase-recover with the corresponding --backend, private COLLEGIUM_SOCKET and --allow-loopback. This retains full unknown charges. Preserve the raw evidence before a reload. The supervisor verifies the command, PID, alias, socket and working directory before sending SIGINT. Confirm exit, close only the associated tunnel and check restored GPU availability. Keep the private load directories and logs. The timeout alarm is a final guard against a disconnected operator. There is no permanent service.

## II-C.0-E.2 · Matched Inkling residents

The [v6 manifest](swift-inkling.json) pins both local IQ4_NL files, the ToshLLM installation and all cold body hashes. See the [protocol](../../../docs/research/swift-inkling.md). No change to the server binary, Metal kernels or model files. The archived launch used worker.py with keys stock0, swift1, swift2 and stock3. The index is the physical device selected by GGML_METAL_DEVICE_INDEX, verified from the Metal device list, registry IDs, peer groups, PID environments and actual buffers. The same aliases can occur on two independent sockets. The index in each grant is local slot worker 0. The backend and physical GPU in the deployment record disambiguate them.

The launch default remains 4,096. Each measured request supplies 8,192 explicitly. The slot observer checks the effective n_predict and binary32 sampler, and the per-token log independently reconciles the remaining positions. Verbosity 5 logs can include model text. Keep them private. The registered high and max body hashes use the native renderer and no separate thinking budget. No template override, vision projector or draft model is permitted by this profile.

This is a record of a bounded campaign. The original manifest.json in this checkout is still the six-model screen. Keep the archived v6 profile selection local to its own working copy. A new study needs fresh authorization and a new clock, ledger and trace outbox.
