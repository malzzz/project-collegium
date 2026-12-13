# Inkling 2 Mini IQ4_NL • Does the recommended sampler change the result?

**The scores stayed the same, and the recommended sampler used 83.6% more research output.** On both settings Inkling filed all 16 supported transitions on 660041 and none on 660047. On the latter, the new run also collected weaker evidence. I would keep the existing sampler as the economical control for this 4,096-token configuration and treat the recommendation as a separate experimental condition.

[Matched outcomes](data/inkling-recommended/comparison.json) · [Per-request curves](data/inkling-recommended/curves.csv) · [Per-world results](data/inkling-recommended/worlds.csv) · [Live sampler checks](data/inkling-recommended/sampler.json)

| World | Sampler | Successful turns / calls | Supported | Identifiable at end | Length stops | Output tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 660047 | Screen (p 0.95, k 20) | 3 / 5 | 0 | 16 | 2 | 13,179 |
| 660047 | Recommended (p 1, k 0) | 3 / 6 | 0 | 12 | 3 | 22,821 |
| 660041 | Screen | 16 / 16 | 16 | 16 | 0 | 15,376 |
| 660041 | Recommended | 16 / 18 | 16 | 16 | 2 | 29,605 |

Both pairs produced 19 successful opportunities. Excluding the three qualification requests in each series, output rose from 28,555 to 52,426 and summed provider time from 22.9 to 42.3 minutes. Of 23,871 additional output tokens, 12,288 went to extra length failures and 11,583 to successful responses. All five new length failures ended without visible text or parsed tool calls. No tool actions from incomplete attempts were rescued. Reasoning text was present. The provider supplies no separate reasoning-token total.

## What changed before the first filing

Both devices start with the same 1,884-token request. The researcher only learns which device it has from its measurements. With the screen sampler, both openings spent 2,940 output tokens and committed one measurement. With the recommended sampler both hit 4,096 without a committed action. Both retries used 3,771 tokens and requested the same three measurements. The first differing state included the new receipts and workspace index. This is one repeated opening behavior.

At three successful opportunities, including any earlier failure expenditure, the original sampler had sufficient evidence for every entry in each device. The recommended sampler had taken more measurements. They were less informative under both the original test and the supplemental path solver.

| Device | Sampler | Distinct measurements | Original test / 16 | Full path / 16 | Possible pairs | Output through turn 3 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 660047 | Screen | 17 | 16 | 16 | 1 | 4,987 |
| 660047 | Recommended | 19 | 12 | 12 | 4 | 14,629 |
| 660041 | Screen | 17 | 16 | 16 | 1 | 4,519 |
| 660041 | Recommended | 19 | 8 | 10 | 36 | 12,032 |

These columns describe what the collected measurements logically identify. The primary scientific outcome requires a valid submission with sufficient citations. The possible pair count projects the full-path solutions onto the two hidden tables.

On 660047 both runs stopped after three successful turns with no formal discovery. The older run held enough evidence for all entries, then hit the output cap twice. The recommended run encountered the additional opening cutoff and still had four compatible pairs when it hit the same pair of cutoffs. It spent 22,821 output tokens against 13,179 previously.

## Same filing turn, different cost on 660041

The recommended run reached diagnostic sufficiency with 27 measurements at 19,171 output tokens. The earlier run needed 17 measurements and 4,519 tokens. The fourth opportunity was decisive. A length failure discarded the first response. Its separately funded retry supplied eight new measurements. The next computation printed the two correct labelled tables, and the result appeared unchanged in the next provider input.

Both runs filed two complete tables on their sixth successful turn. The new run ultimately reached the 16-turn horizon and the 18-call limit together. Each filing cited nine measurements and each target had a direct witness. The independent Python permutation grader and full-path solver agreed. The new run needed eight provider attempts and 24,210 output tokens for the first complete filing. The earlier run's corresponding cost was six attempts and 9,402 output tokens.

Of the additional 14,808 tokens, two length failures account for 8,192 and longer successful generations account for 6,616. This cost difference was already present before any post-solution activity. Private evidence is in inkling-w660041, computation artifact `art-ce556710d00e2c4a883cc376` at sequence 267, assessments at 292 and 295, and settlement at 297. The program and the filing were separate events.

## What changed

We used [Unsloth’s recommended sampler](https://huggingface.co/unsloth/Inkling-2-Mini-GGUF/blob/main/Mainline_Support/README.md) on the same Inkling-2-Mini-IQ4_NL.gguf. The [new profile](../../deploy/mac/screen/inkling-recommended.json) and [prior profile](../../deploy/mac/screen/inkling-iq4.json) differ only in top-p and top-k. Both used temperature 1.0, min-p 0, presence penalty 0, repeat penalty 1, seed 1719, native high effort (template value 0.9) and no separate thinking allowance.

The installed llama.cpp code accepts these values in tools/server/server-schema.cpp at lines 91–101. Its src/llama-sampler.cpp returns without truncating the distribution for top-k 0 and top-p 1 at lines 327 and 1559. We enabled zero in Rust only for the explicit Inkling profile. The worker still receives one independently priced grant per request. The Mac launcher, direct check and Pi requests use the same pinned sampler. The service defaults and live request slots were checked separately from the broker’s request records.

The new subjects used GPU 3 on the same Mac Pro and the same ToshLLM build. We retained one 131,072-position slot, a cold opening, full eligible history, the original unscaffolded instructions and tool definitions, and world order 660047 then 660041. Each world allowed up to 16 successful opportunities, at most 18 attempts, at most one retry per failed turn, an inclusive 4,096-token response cap, a 40,000 completion ceiling, a 235-second worker timeout and a 240-second occupancy reservation. We did not extend a failed trajectory.

Only two worlds and one sampling seed were tested. The resulting trajectories are dependent on the initial sample and later receipts. The contrast is descriptive and cannot separate the effects of top-k and top-p.

## Verification and custody

The recommended pair used a fresh ledger and a separate delivery journal. All 27 dispatches, including one eight-token cutoff control and two Pi receipt checks, matched provider input counts and integer server records. The complete series used 489,644 logical input tokens (33,920 fresh and 455,724 cached), 52,724 completion tokens and 2,553.932 seconds of summed occupancy. The [ledger](data/inkling-recommended/seal.json) closed after 2,596.990 seconds of elapsed time with no overshoot or unresolved requests. The Mac worker and its SSH forward exited. No weights or inference engine were changed.

The [accounting audit](data/inkling-recommended/accounting.json) reconciled 713 observations and 27 generations across 59 traces in the dedicated Langfuse project. No missing, extra, duplicated or mismatched observations. The approved settings were verified on all 27 serialized requests and sampled directly on the live slot for all 24 research calls. All 133 prior-turn appearances survived the history audit. All three [sandbox jobs](data/inkling-recommended/reproduction.csv) reproduced. The Rust grader and the independent Python certificate both confirmed the 16 direct witnesses on 660041. There were no unsupported or false accepted filings.

From the repository root, run the following offline checks.

```sh
python3 experiments/screen/verify.py --inkling-recommended
python3 experiments/screen/inkling_pair.py --check
```

The private evidence directory is runs/inkling-native/work/runs/screen. The operator used an archive of 9d090d8 with the one-model manifest substituted for deploy/mac/screen/manifest.json in that copy. Only the authorized profile ran. For reconstruction follow the [IQ4_NL verification procedure](inkling-iq4.md) using runs/inkling-native/work as the work directory and docs/qualification/data/inkling-recommended as the --check argument. The comparison uses the original published tables without opening the earlier research databases.
