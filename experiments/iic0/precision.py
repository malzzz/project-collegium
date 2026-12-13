"""Compare integer slot summaries, raw usage and displayed server counters.

Prometheus string-stream counters have six significant digits. Estimate activity
during unknown attempts only with isolated, still-exact early counter differences.
These deltas never become reported usage or reduce an authorization charge.
"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from closures import align
from controls import LEDGER, require
from meter import read

FIELDS = dict(
    fresh="prompt_tokens_total",
    cached="prompt_tokens_cached_total",
    output="tokens_predicted_total",
)


def numbers(snapshot):
    require(
        all(
            type(snapshot[k]) in (int, float)
            and snapshot[k] >= 0
            and int(snapshot[k]) == snapshot[k]
            for k in FIELDS.values()
        ),
        "fractional or missing counter",
    )
    return Counter({k: int(snapshot[v]) for k, v in FIELDS.items()})


def measured(row):
    t = json.loads(row["metrics"])["timings"]
    return Counter(fresh=t["prompt_n"], cached=t["cache_n"], output=t["predicted_n"])


def residual(start, end, observed):
    a, b = numbers(start), numbers(end)
    require(max([*a.values(), *b.values()]) < 1_000_000, "rounded residual")
    difference = b.copy()
    difference.subtract(a)
    difference.subtract(observed)
    require(min(difference.values()) >= 0, "negative counter")
    return difference


def missing(base, rows):
    root = base / "private"

    def load(name):
        return json.loads((root / name).read_text())

    over = load("mac-oversize.json")
    cancel = load("mac-cancel.json")
    idle = load("mac-idle-counters.json")["0"]
    require(
        [r["entry"] for r in over["results"] + cancel["results"]] == [53, 54]
        and idle["requests_processing"] == idle["requests_deferred"] == 0,
        "missing control interval",
    )
    lost = json.loads((base / "research/w660041-xhigh.26.interruption").read_text())
    lo = lost["previous"][0] + 1
    require(
        lost["current"][0] == 94
        and all(rows[i]["session"] == lost["session"] for i in range(lo, 95)),
        "wrong interruption interval",
    )
    other = sum((measured(rows[i]) for i in range(lo, 94)), Counter())
    result = {
        53: residual(over["before"]["0"], over["after"]["0"], {}),
        54: residual(cancel["before"]["0"], idle, {}),
        94: residual(lost["before"]["0"], lost["after"]["0"], other),
    }
    require(
        {i for i, r in rows.items() if r["prompt"] is None} == result.keys(),
        "unexpected unavailable usage",
    )
    return result


def display(actual):
    return int(float(format(actual, ".6g")))


def reconcile(base, rows, markers, logs, complete=True):
    unique = set()
    absent = missing(base, rows)
    task = align(rows, markers)
    totals = defaultdict(Counter)
    known = Counter()
    printed = Counter()
    snapshots = defaultdict(dict)
    for t in task:
        i, d = t["entry"], t["device"]
        key = str(t["task"])
        require((d, key) not in unique, "duplicate server task")
        unique.add((d, key))
        sample = logs[d].get(key)
        if i in absent:
            require(sample is None, "unexpected timing during interruption")
            amount = absent[i]
        else:
            amount = measured(rows[i])
            require(
                sample
                == dict(
                    fresh=amount["fresh"],
                    output=amount["output"],
                    sum=amount["fresh"] + amount["output"],
                )
                and amount["fresh"] + amount["cached"] == t["prompt"],
                "integer server summary disagreement",
            )
            known.update(amount)
            printed[d] += 1
        totals[d].update(amount)
        snapshots[d][i] = totals[d].copy()
    if complete:
        require(
            sum(len(v) for v in logs.values()) == sum(printed.values()),
            "unmatched engine record",
        )
    checks = Counter()
    differences = Counter()

    def compare(device, stop, snapshot):
        idx = max((i for i in snapshots[device] if i <= stop), default=None)
        x = snapshots[device].get(idx, Counter())
        for k, num in numbers(snapshot).items():
            require(display(x[k]) == num, f"counter mismatch {device} at {stop} {k}")
            checks["fields"] += 1
            checks["rounded"] += int(num != x[k])
            differences[k] = max(differences[k], abs(num - x[k]))

    for path in [
        *base.glob("research/*.timing"),
        *base.glob("research/*.interruption"),
    ]:
        j = json.loads(path.read_text())
        if j["current"][0] > max(rows):
            continue
        for at, stage in (("previous", "before"), ("current", "after")):
            for worker, data in j[stage].items():
                compare("mac" + worker, j[at][0], data)
    if complete:
        for profile in ("mac", "deep"):
            final = json.loads(
                (base / f"private/{profile}-end-counters.json").read_text()
            )
            for w, data in final.items():
                compare("mac" + w if profile == "mac" else "deep", max(rows), data)
    return dict(
        integer_summaries=printed,
        verified_observed=known,
        unreported_service_deltas=absent,
        physical_totals=totals,
        display_checks=checks,
        largest_display_error=differences,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    base = p.parse_args().base.resolve()
    rows, _, _ = read(base / LEDGER)

    def streams(kind):
        return {
            k: v
            for profile in ("mac", "deep")
            for k, v in json.loads(
                (base / f"private/{profile}-{kind}.json").read_text()
            ).items()
        }

    print(
        json.dumps(
            reconcile(base, rows, streams("closures"), streams("slots")),
            indent=2,
            sort_keys=True,
        )
    )
