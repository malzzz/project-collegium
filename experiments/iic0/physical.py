"""CPU summaries and opt-in inspection of dedicated hardware. No generation."""

import argparse
import json
import os
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from statistics import median

from controls import PROFILES, Inspect, compact, digest, require, save
from meter import provider_summary, read


def snapshot(base, key, backend, workers=None):
    data = {}
    for worker in workers or range(PROFILES[backend]["workers"]):
        with closing(Inspect(base, backend, worker)) as client:
            t = client.counters()
            require(t["requests_processing"] == t["requests_deferred"] == 0, "not idle")
            data[worker] = t
    save(base / "private" / f"{backend}-{key}-counters.json", data)
    print(compact(data))


def placement(rows, sessions):
    groups = defaultdict(list)
    for r in provider_summary(
        {key: v for key, v in rows.items() if v["source"] == "direct"}
    ):
        if r["label"].startswith(("depth-", "parallel-")):
            groups[r["session"]].append(r)
    result = []
    for session, items in sorted(groups.items()):
        require(
            len({i["request_sha256"] for i in items}) == 1,
            "not matched across worker count",
        )
        first = items[0]
        start = min(rows[i["entry"]]["started"] for i in items)
        end = max(rows[i["entry"]]["ended"] for i in items)
        lead = max(rows[i["entry"]]["started"] for i in items)
        finish = min(rows[i["entry"]]["ended"] for i in items)
        hit = sum(
            all(i.get(k) for k in ("early", "middle", "late", "structured"))
            for i in items
        )
        inverse = sum(i.get("contains_solution", False) for i in items)
        result.append(
            dict(
                session=session,
                backend=first["backend"],
                request=first["request_sha256"],
                workers=len(items),
                overlap_ms=max(finish - lead, 0),
                wall_ms=sessions[session]["ended"] - sessions[session]["started"],
                service_ms=end - start,
                prompt_per_request=first["logical"],
                cached=sum(i.get("cached", 0) for i in items),
                processed=sum(i.get("fresh", 0) for i in items),
                output=sum(i["output"] for i in items),
                correct=hit if first["label"].startswith("depth-") else inverse,
                fill_tps_median=round(median(i["prefill_tps"] for i in items), 3),
                decode_tps_median=round(median(i["decode_tps"] for i in items), 3),
                ttft_ms_median=round(median(i["ttft_us"] for i in items) / 1000, 3),
                latency_ms_median=median(i["elapsed_ms"] for i in items),
                generated_per_service_second=round(
                    1000 * sum(i["output"] for i in items) / (end - start), 3
                ),
            )
        )
    return result


def sampled(path):
    records = [json.loads(x) for x in path.read_text().splitlines()]
    samples = [r for r in records if r["process_rss_mib"]]
    per_process = defaultdict(list)
    free = defaultdict(list)
    for r in samples:
        for k, v in r["process_rss_mib"].items():
            per_process[k].append(v)
        for i, info in enumerate(r["gpu_registry_order"]):
            free[i].append(info["free_mib"])
    return dict(
        records=len(samples),
        capture_span_s=(samples[-1]["at_ms"] - samples[0]["at_ms"]) / 1000,
        process_rss_peak_mib={k: max(v) for k, v in per_process.items()},
        simultaneous_rss_peak_mib=max(
            sum(item["process_rss_mib"].values()) for item in samples
        ),
        sampled_free_vram_min_mib=[min(v) for v in free.values()],
        max_swap_mib=max(r["swap_mib"] for r in samples),
    )


def deployment(base, rows):
    root = base / "private"
    report = {}
    for backend in PROFILES:
        begin = root / f"{backend}-start-counters.json"
        if not begin.exists():
            begin = {
                "0": json.loads((root / f"preflight-{backend}.json").read_text())[
                    "before"
                ]
            }
        else:
            begin = json.loads(begin.read_text())
        end = json.loads((root / f"{backend}-end-counters.json").read_text())
        keys = (
            "prompt_tokens_total",
            "prompt_tokens_cached_total",
            "tokens_predicted_total",
        )
        delta = Counter()
        observed = Counter()
        unaccounted = 0
        for worker, v in end.items():
            for k in keys:
                delta[k] += v[k] - begin[worker][k]
        for row in rows.values():
            if row["backend"] != backend:
                continue
            if row["prompt"] is None:
                unaccounted += 1
                continue
            timing = json.loads(row["metrics"])["timings"]
            observed.update(
                dict(
                    zip(
                        keys,
                        (timing["prompt_n"], timing["cache_n"], timing["predicted_n"]),
                        strict=True,
                    )
                )
            )
        report[backend] = dict(
            delta=delta,
            observed=observed,
            unknown=unaccounted,
            residual={k: delta[k] - observed[k] for k in keys},
        )
    return report


def profile(base):
    rows, sessions, _ = read(base / "phase.sqlite")
    return dict(
        placements=placement(rows, sessions),
        sampler={
            k: sampled(base / "private" / f"{k}-samples.jsonl") for k in ("deep", "mac")
        },
        counters=deployment(base, rows),
        backend_manifests={k: digest(compact(m)) for k, m in PROFILES.items()},
        preflight={
            k: json.loads((base / "private" / f"preflight-{k}.json").read_text())
            for k in PROFILES
        },
        efforts={
            k: json.loads((base / "private" / f"efforts-{k}.json").read_text())
            for k in PROFILES
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--snapshot", choices=("start", "end", "idle"))
    p.add_argument("--backend", choices=PROFILES)
    p.add_argument("--authorize-read", action="store_true")
    args = p.parse_args()
    os.umask(0o077)
    if args.snapshot:
        require(args.authorize_read and args.backend, "authorize operator-only metrics")
        snapshot(args.base, args.snapshot, args.backend)
    else:
        print(json.dumps(profile(args.base), sort_keys=True, indent=2))
