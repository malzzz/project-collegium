"""Read the one-slot server records without exporting any messages or file paths."""

from collections import Counter
import gzip
import json
import re
import sys

from panel import DEPLOY, PROFILES
from controls import require
from precision import measured, numbers, display

sys.path.append(str(DEPLOY.parent))
import reasoning as marks
import slot_counts


def clock_tasks(lines, native):
    if not native:
        return marks.extract(lines)
    # Native Inkling has no Qwen budget activation. Align directly by slot IDs.
    result = {}
    for raw in lines:
        line = marks.HEADER.match(raw.rstrip())
        if not line:
            continue
        text = line[5]
        if m := marks.START.fullmatch(text):
            result[int(m[1])] = dict(
                task=int(m[1]),
                slot=int(m[2]),
                keep=int(m[3]),
                prompt=int(m[4]),
                requested=None,
                markers=[],
            )
        elif m := marks.END.fullmatch(text):
            result[int(m[1])].update(n_tokens=int(m[2]), truncated=int(m[3]))
        elif m := marks.CANCEL.fullmatch(text):
            result[int(m[1])]["cancelled"] = True
    return list(result.values())


def server(base, rows, *, profiles=PROFILES):
    seen = set()
    tasks = []
    hardware = []
    for root in sorted((base / "loads").iterdir()):
        plan = json.loads((root / "plan.json").read_text())
        end = json.loads((root / "end.json").read_text())["at"]
        samples = [
            json.loads(l) for l in (root / "resources.jsonl").read_text().splitlines()
        ]
        for key in plan["keys"]:
            if not (root / (key + ".ready")).exists():
                continue
            profile = profiles[key]
            ready = json.loads((root / (key + ".ready")).read_text())
            final = json.loads((root / (key + ".final")).read_text())
            with gzip.open(root / (key + ".log.gz"), "rt", errors="replace") as f:
                lines = f.readlines()
            info = "".join(lines)

            def mib(label):
                return round(
                    sum(
                        float(x)
                        for x in re.findall(
                            label + r" buffer size =\s*([0-9.]+) MiB", info
                        )
                    ),
                    2,
                )

            gpu = profile["gpu_index"]
            proc = f"mac{gpu}"
            hardware.append(
                dict(
                    load=root.name,
                    model=key,
                    gpu=gpu,
                    ready_ms=ready["ms"],
                    started_ms=plan["at"],
                    end_ms=end,
                    weights_mib=mib("MTL0_Private model"),
                    mapped_mib=mib("CPU_Mapped model"),
                    kv_mib=mib("MTL0_Private KV"),
                    compute_mib=mib("MTL0_Private compute"),
                    max_rss_mib=max(t["process_rss_mib"].get(proc, 0) for t in samples),
                    min_cohort_free_mib=min(
                        d["free_mib"] for t in samples for d in t["gpu_registry_order"]
                    ),
                    max_swap_mib=max(t["swap_mib"] for t in samples),
                )
            )
            attempts = [
                r
                for r in rows.values()
                if r["backend"] == key and plan["at"] <= r["started"] <= end
            ]
            records = clock_tasks(
                lines,
                profile.get("architecture") == "inkling2_loop" or key == "inkling",
            )
            counts = slot_counts.extract(lines)
            cumulative = Counter()
            require(
                not any(numbers(ready["counters"]).values()), "nonzero initial counters"
            )
            require(
                len(attempts) == len(records),
                f"unmatched server grants {key} {len(attempts)} {len(records)}",
            )
            for row, task in zip(attempts, records, strict=True):
                i = row["id"]
                require(
                    i not in seen
                    and task["prompt"] == row["measured"]
                    and not task["truncated"]
                    and task["keep"] == 0
                    and task["slot"] == profile["slot_tokens"],
                    f"server prompt mismatch {i}",
                )
                seen.add(i)
                body = json.loads(row["body"])
                meta = json.loads(row["metrics"])
                require(
                    body.get("reasoning_budget_tokens") == task["requested"],
                    "reasoning configuration mismatch",
                )
                flags = task["markers"]
                if row["prompt"] is not None:
                    n = measured(row)
                    summary = counts.pop(str(task["task"]))
                    require(
                        summary
                        == dict(
                            fresh=n["fresh"],
                            output=n["output"],
                            sum=n["output"] + n["fresh"],
                        )
                        and task["n_tokens"] == row["prompt"] + row["completion"] - 1
                        and not task.get("cancelled"),
                        f"service totals differ at {i}",
                    )
                    cumulative.update(n)
                timing = meta.get("timings") or {}
                tasks.append(
                    dict(
                        entry=i,
                        model=key,
                        stage=row["source"],
                        task=task["task"],
                        load=root.name,
                        device=gpu,
                        requested=task["requested"],
                        forced=int("exhausted" in flags) if task["requested"] else None,
                        natural=int("natural" in flags) if task["requested"] else None,
                        cancelled=bool(task.get("cancelled")),
                        truncated=task["truncated"],
                        release_position=task["n_tokens"],
                        measured=row["measured"],
                        completion=row["completion"],
                        status=row["status"],
                        finish=meta.get("finish"),
                        reasoning_bytes=meta.get("reasoning_bytes"),
                        visible_bytes=meta.get("visible_bytes"),
                        ttft_us=meta.get("ttft_us"),
                        prefill_tps=timing.get("prompt_per_second"),
                        decode_tps=timing.get("predicted_per_second"),
                        prompt_ms=timing.get("prompt_ms"),
                        decode_ms=timing.get("predicted_ms"),
                        fresh=timing.get("prompt_n"),
                        cached=timing.get("cache_n"),
                        reserved_ms=row["deadline"],
                        elapsed_ms=row["ended"] - row["started"],
                    )
                )
            counters = numbers(final["counters"])
            if all(r["prompt"] is not None for r in attempts):
                require(
                    not counts
                    and all(display(cumulative[k]) == v for k, v in counters.items()),
                    "service counter gap",
                )
            else:
                require(max(counters.values()) < 1000000, "rounded service totals")
                counters.subtract(cumulative)
                require(min(counters.values()) >= 0, "negative unknown activity")
                hardware[-1].update({"unknown_" + k: n for k, n in counters.items()})
    require(seen == set(rows), "missing service record")
    return sorted(tasks, key=lambda r: r["entry"]), hardware
