# II-C.0 · Serving, accounting and capacity evidence

Direct controls precede research. The [frozen design](../research/phase-iic0.md), [deployment](../../deploy/mac/README.md), [manifest set](../../deploy/mac/manifest.json) and [accounting contract](../architecture/calibration.md) identify what ran. All figures below are from local trained models. The polling benchmark and interruption test doubles are separate fixtures.

## Deployment and scope

The Mac Pro runs macOS 26.6.2 (25G83), an Intel Xeon W-3245, 176 GiB of RAM, and two Radeon Pro Vega II Duo modules exposing four distinct 32 GiB graphics devices. No inference service occupied them on initial inspection. The installed launcher defaulted to a modified model. The dedicated launcher selects the two stock files in /Users/malzzz/models. Their byte lengths and SHA-256 digests match both II-A shards at Unsloth revision 3260a77d6f04ad2a5b227b1915b6a1d148140fad. No custom checkpoint, vision projector, speculative head, model download or engine replacement.

The server is an existing local port of ToshLLM patches onto llama.cpp v1.1.1 base 1579b02545274244eb159d204218d8dfab37baf0. Binary SHA-256 6b849140157f208d04cda966c6cb997192874c402186efe0a2fbf1f2a38376a0. Preserve the installation's local aggregate patch and kernels. The RTX reference reported the established upstream build a96a04d, driver 580.196.07 and four 12,288-position slots. It was idle at 23,104 MiB GPU use. Only the dedicated service socket was forwarded. The unit was left running. Neither service was exposed over TCP.

| Placement | Weight buffers on GPU | Attention + indexer KV | Model capacity requested | Load to listen |
| --- | ---: | ---: | ---: | ---: |
| Split across four Vegas | 5,536.74 + 5,620.52 + 5,108.44 + 5,391.99 MiB | 10,880 + 2,720 MiB | One slot of 1,048,576 | 8.96 s |
| Replica per Vega | 21,657.69 MiB each | 2,720 + 680 MiB each | Four separate slots of 262,144 | 8.86, 9.52, 9.77, 10.24 s |

Each Mac load offloaded 42/42 layers. The reported CPU mappings included 333.44 and 10,986.57 MiB. One replica reported 63.09 MiB recurrent and 915.16 MiB compute buffers. Initial free device memory after all four loads was 5,716, 5,512, 4,155 and 6,423 MiB on devices 0–3. Process RSS includes shared mapped files and must not be added to device allocations as if they were non-overlapping physical pages. The first long-slot sample series, during the end of the 128 and 256 Ki checks, saw at most 24,655.1 MiB process RSS with zero swap. A process restart rebuilds model and caches. Timings include warm file-cache conditions. Releasing the split process with SIGINT restored the initial memory availability before the replicas were launched.

## Model and protocol

Both systems use the identical embedded gpt2 Qwen4 BPE, vocabulary 248,320 and Jinja template SHA-256 529011739d28ea415eb66acad3f93e30e7b62c1b6706b90958ed8519efeb53c3. Q8_0 keys and values, no context shift, no shared RAM prompt cache. Each Mac process keeps up to eight context checkpoints, uses batch 2,048, microbatch 128, AMD flash attention, and the installed common chat parser with deepseek-format reasoning separation. The RTX uses different CUDA code and batching. Each broker reuses the same HTTP bytes for chat counting and generation. The Mac counter calls the installed chat parameter parser and tokenizer in tools/server/server-context.cpp, handle_count_tokens. Independent replay applies the template and tokenizes with special tokens enabled. This parity applies to the two measured renderers.

For all eight short controls and the shared 7,937-position prompt, SHA-256 of the flat render and of the complete token ID vector agreed across the two hosts. The tests included non-streaming multilingual JSON, a mathematical inverse, code-like input, a two-function request, early cutoff, and structured retrieval. Both servers emitted the two named calls with the prescribed arguments. Both sorted the values correctly but enclosed the JSON in a Markdown fence. All five inverse controls per backend contained the correct values 65 and 2,795. None was exclusively a JSON document. The prompt requested ending with a JSON object. Correct mathematics and bare response format are different checks.

### Requested effort and observed termination

The actual template admits low, high, xhigh and off. A medium render returned HTTP 500 on all three profiles. Default and explicit high yielded the same digest in the control. Preserving historical reasoning retained a synthetic marker in a 55-position input. Disabling preservation removed it, leaving 48. Pi's generic effort stays off while the broker checks explicit template arguments, per-block reasoning budget and inclusive completion maximum. For the inverse controls, cap 1,536 and fixed sampling, each cell under a backend gives total completion tokens followed by reasoning bytes.

| Effort | Thinking requested | One Vega | Split Mac | RTX | Mac marker |
| --- | ---: | ---: | ---: | ---: | --- |
| low | 768 | 950 / 769 | 950 / 769 | 838 / 751 | natural |
| high | 768 | 929 / 852 | 929 / 852 | 1,243 / 872 | natural |
| xhigh | 768 | 899 / 637 | 899 / 637 | 1,236 / 1,110 | natural |
| low | 316 | 738 / 523 | 738 / 523 | 847 / 472 | forced |
| off | 0 | 518 / 0 | 518 / 0 | 658 / 0 | disabled |

Values are singleton observations. Neither requested budget nor reported bytes are independent reasoning-token totals. The Mac sampler's common/reasoning-budget.cpp logs the start and end of a reasoning block. Its explicit allowance can force closure, wait for a complete UTF-8 unit or re-arm on a new block. An earlier natural end is possible. The [numeric extractor](../../deploy/mac/reasoning.py) records these transitions. The [join](../../experiments/iic0/closures.py) checks process, order, task ID, prompt length, allowance and release position. A category for exhausted is evidence of contact with the allowance. Do not add it to usage.

## Context and time

The capacity checks used a low-information synthetic archive with distinct keyed records at three depths. Increasing prompts extend a common archive, never insert prior answers. Each generation had room for 192 output tokens. The query requested one function with the three labels. The positions below are tokenized-prefix lengths up to the record labels. Rates apply to newly processed tokens and inter-token decoding on the server. TTFT is from the broker's first request to a nonempty delta. Total includes the request-side timing to settlement in the phase meter.

| Split input | Early / middle / late | Cached | Fresh | Prefill t/s | Decode t/s | TTFT s | Total s | Exact arguments |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 7,937 | 484 / 4,317 / 7,802 | 0 | 7,937 | 388 | 38.4 | 20.64 | 22.21 | 3/3 |
| 32,513 | 1,254 / 16,615 / 32,387 | 7,805 | 24,708 | 322 | 36.0 | 76.95 | 78.57 | 3/3 |
| 65,281 | 2,281 / 33,012 / 65,170 | 32,381 | 32,900 | 243 | 32.2 | 135.52 | 137.43 | 3/3 |
| 130,817 | 4,334 / 65,788 / 130,709 | 65,149 | 65,668 | 167 | 29.0 | 393.60 | 395.68 | 3/3 |
| 261,889 | 8,446 / 131,326 / 261,784 | 130,685 | 131,204 | 95 | 24.2 | 1,380.44 | 1,382.90 | 3/3 |

The next two renders produced 524,033 and 1,048,321 positions. Those counts did not run through generation. The latest incremental prefill was below 85 tokens/s. A further 262,144 tokens at that rate alone would exceed 51 minutes. The direct allocation also had to cover replicas and failure tests. The deepest effective result here is **one structured retrieval at 261,889 positions**. It has a repetitive prefix and does not measure arbitrary long-distance reasoning or the success distribution. The advertised model window and the useful experimental range are separate.

The 3090 needed 3.34 s for the same 7,937-position lookup (2,922 prefill t/s, 111 decode t/s). The one-Vega measurement below overlapped loading the second replica. No attempt to attribute this host comparison solely to context, hardware, quantization or engine.

### Independent replicas

A short inverse at low effort with 316 requested thinking and uncached input gave 738 output tokens per worker. Wall time is from first reservation to last settlement. Aggregate output/s divides all completions by that interval, including prefill. Independent processes were physically active together.

| Workers | Request interval s | All active overlap s | Median decode t/s | Aggregate output/s | Exact results |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 15.103 | 15.103 | 50.77 | 48.86 | 1/1 |
| 2 | 15.510 | 15.031 | 50.41 | 95.16 | 2/2 |
| 4 | 15.693 | 15.106 | 50.49 | 188.11 | 4/4 |

| Workers × input each | Total cached | Total fresh | Median prefill t/s | Median decode t/s | Batch s | Correct tool responses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 × 7,937 | 0 | 7,937 | 363.6 | 48.3 | 23.24 | 1/1 |
| 2 × 7,937 | 0 | 15,874 | 359.7 | 47.4 | 23.74 | 2/2 |
| 4 × 7,937 | 0 | 31,748 | 360.7 | 47.6 | 23.77 | 4/4 |
| 4 × 32,513 | 31,220 | 98,832 | 296.4 | 44.7 | 87.12 | 4/4 |
| 4 × 65,281 | 129,524 | 131,600 | 223.8 | 41.0 | 160.83 | 4/4 |

The four long requests at 65,281 positions had first-token times of 141.5–159.3 s. This is the deepest controlled four-request lookup. It does not prove simultaneous use of every allocated position under sustained generation. The throughput figures come from single matched batches with no background clients.

## Admission, cancellation and failures

The direct series used 54 requests. The three eight-token limits each returned length. A 262,169-position direct rejection control (four-token maximum) on a 262,144-position Mac worker returned HTTP 400. Another stream was disconnected at its first nonempty delta. The server recorded cancel and slot release. All known completions were within their separate caps. The measured usage check covered 52 of 54 requests, with no reported-input discrepancies. Unknown results retained their full measured prompt, maximum output and 900 s occupancy charge each.

| Direct accounting | Input | Output |
| --- | ---: | ---: |
| Reported | 955,774 | 19,739 |
| Reported cache subset | 396,828 | · |
| Reported fresh subset | 558,946 | · |
| Conservative total | 1,217,975 | 19,999 |

Direct active time was 2,621.847 s and cumulative charged request occupancy was 5,268.669 s. Incomplete responses are not interpreted as complete exposures. The [first live receipt](data/phase-iic0/direct-receipt.json) shows the isolated tracing project returned all 54 generations. The later research interruption is a separate case.

### Completion defaults and explicit requests

The installed Mac source uses the command line's 4,096 predictions as a default. In tools/server/server-schema.cpp lines 46–50 and 494–500, max_tokens is a request alias for n_predict. In server-context.cpp at line 2343, the slot takes the supplied request value when present. The inspected file SHA-256 digests are a142e3ee190802f8afccf020185d8126a2c1c349fed4edd208e2618a9eb00c99 and 5cabbb8bc90a422a4d2ec57529ddcc001a7421dd1403534dd1388857ed12abc5 respectively. The paired E2 treatment requested 8,192 at the wire. That sample finished at 2,540. It did not demonstrate a successful generation longer than 4,096. The grant limit also cannot prevent a lower-level service bug from consuming excess resources before the broker sees a response.
