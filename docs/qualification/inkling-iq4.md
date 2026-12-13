# Inkling 2 Mini on Vega • IQ4_NL follow-up

**The original file left its 40 NVFP4 expert tensors on the CPU path.** The IQ4_NL file moved those expert weights to Metal. It finished both wheel openings under the unchanged 235-second worker deadline. The earlier timeouts remain in the [original six-model screen](model-screening.md). The follow-up has its own ledger and trace delivery journal.

## Placement and speed

Same physical GPU 3, pinned ToshLLM-patched llama.cpp, one 131,072-position slot, Q8_0 KV, no speculative head. The [new file](../../deploy/mac/screen/inkling-iq4.json) and [earlier file](../../deploy/mac/screen/manifest.json) have the same architecture, tokenizer, embedded template and loop configuration. The same sampler, native high effort, seed 1719 and inclusive 4,096-token allowance applied.

| Observation | UD-Q8_K_XL | IQ4_NL |
| --- | ---: | ---: |
| Metal weight buffers | 9,978 MiB | 16,331 MiB |
| CPU-mapped weight buffers | 11,818 MiB | 469 MiB |
| Prefill / decode graph splits | 90 / 90 | 2 / 2 |
| Median prompt positions/s, two Pi controls | 14.52 | 173.05 |
| Median generated tokens/s, two Pi controls | 6.76 | 26.44 |
| First 1,884-token wheel prefill | ~124 s | 8.70 s |
| First wheel generation on each world | Both timed out | 2,940 tokens each |

The first Pi input has the same 625 token IDs under both files. It ran at 14.98 versus 200.57 prompt positions/s and 6.87 versus 26.88 decode tokens/s. The second prompt follows a model-specific reply and its length differs. The two-request medians indicate roughly **12× prompt throughput and 3.9× decode throughput**. Both cold wheel inputs matched their earlier token digests. One IQ4_NL opening took 124 seconds end to end, about the previous prefill time alone.

Both launches reported 49/49 layers offloaded. The [tensor spans](data/inkling-iq4/placement.json) explain why that message was insufficient. Twenty gate/up tensors of 364.5 MiB and twenty down tensors of 182.25 MiB total 10,935 MiB under either encoding. The old log reported twenty extra CPU mappings of 546.75 MiB each plus the 883.41 MiB token embedding. Under IQ4_NL the single 469.31 MiB CPU mapping matches the new embedding. On the installed source tree, ggml/src/ggml-metal/ggml-metal-device.m at line 3348 rejects NVFP4 indexed matrix multiplication on the observed 64-wide Vega path without the tensor API. The logs and inventory agree on partial CPU fallback. Other tensor precisions also changed, so the speed ratio cannot isolate the effect of NVFP4 alone.

## Research conditions

The operator checked the eight-token limit, actual probe, authoritative receipt and subsequent notebook write. The speed gate required all layers offloaded, over 90% of model buffers on Metal and median prompt/decode rates of at least 80/20 tokens/s respectively. Both runs retained the [original protocol](../research/model-screening.md), starting on 660047 then 660041, full eligible history, isolation, 16 successful opportunities, at most 18 attempts and one retry per failed opportunity. Each world had 40,000 inclusive completion tokens. No original world or quota was reopened.

**Sampling matters for interpretation.** The actual serialized requests used temperature 1.0, top-p 0.95, top-k 20, min-p 0, presence penalty 0, repeat penalty 1 and seed 1719. Inkling's template mapped native high effort to 0.9. No separate reasoning budget was sent. [Unsloth recommends](https://huggingface.co/unsloth/Inkling-2-Mini-GGUF/blob/main/Mainline_Support/README.md) temperature 1, top-p 1, top-k disabled and min-p 0. The IQ4_NL header itself has top-k 50. Explicit request settings preserved the original screen's comparison. At the time of this screen, the configuration validator accepted top-k 1 through 512. The later [recommended-sampler comparison](inkling-recommended.md) enabled zero for Inkling and kept the original results intact.

| Device | Successful turns / calls | Evidence sufficient | Supported filing | Output spent |
| --- | ---: | ---: | ---: | ---: |
| 660047 | 3 / 5 | Turn 3, 4,987 tokens | None | 13,179 |
| 660041 | 16 / 16 | Turn 3, 4,519 tokens | 16/16 on turn 6, 9,402 tokens | 15,376 |

Each investigator collected 17 distinct measurements in its first three turns. Both the original certificate and complete-path solver found a unique solution. The next provider input contained all 16 latest receipts in each case. The devices differed in what happened afterward.

* **660047.** Entries 7 and 8 each returned length at 4,096 tokens with no visible answer or tool call. The retry exhausted the attempt policy. The server provided valid usage. This result is censored by the completion allowance, distinct from the original elapsed-time failures.
* **660041.** Program artifact `art-61e8755361460eadc8be5e84` at entry 12 printed both correct tables. The next request included the exact receipt. Entry 14 filed both with nine references each. All 16 entries had direct witnesses. See committed assessments 213 and 216 and settlement 218. Later work used 5,974 additional output tokens and included four new measurements. No additional discovery credit.

The [service records](data/inkling-iq4/service.csv) show medians of 152.5 fresh positions/s and 22.4 generated tokens/s across the 21 research requests. Prompt lengths reached 33,220. These two selected cases demonstrate workable inference and divergent outcomes. No comparative claim about reasoning quality follows.

## Closure and checks

The isolated [ledger](data/inkling-iq4/seal.json) closed after 24 requests including three controls, 360,702 logical input positions (27,037 fresh) and 28,845 completions. The active clock covered 1,432.080 seconds with 1,392.678 seconds of request occupancy. No unknown usage, discrepancy, pending reservation or overshoot. All three programs reproduced. All 619 observations and 24 generations reconciled in the existing Collegium project under the new model alias `collegium-inkling-dd18b159` with a separate journal. The server and private forward were removed. Both file digests were verified. Neither the engine nor the weights changed.

Run `python3 experiments/screen/verify.py --inkling-iq4` offline. See the [trajectory table](data/inkling-iq4/worlds.csv), [curves](data/inkling-iq4/curves.csv), [proofs](data/inkling-iq4/proofs.csv), [replays](data/inkling-iq4/reproduction.csv), [accounting](data/inkling-iq4/accounting.json) and [table definitions](data/model-screening/README.md).

The private root is runs/iq4/work/runs/screen. The operator used an isolated source archive at 294faf2 with the one-model deployment set substituted in that copy. The release reader uses the original screen scripts there and the current content-filtered IQ4_NL metadata projection. To verify from the protected Linux checkout after building the release CLI, run the following. The final step reruns only the stored sandbox jobs.

```bash
export COLLEGIUM_ROOT="$PWD"
target=$(cargo metadata --no-deps --format-version 1 | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
export COLLEGIUM_BIN="$target/release/collegium"
work="$PWD/runs/iq4/work"
export PYTHONPATH="$work/experiments/screen:$work/experiments/iic0:$PWD/scripts/otel:$PWD/runs/screen/analyst"
python3 "$work/experiments/screen/release.py" "$work/runs/screen" --final --reproduce --check "$PWD/docs/qualification/data/inkling-iq4"
```
