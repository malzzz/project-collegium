"""Check compact arithmetic and cross-table identities. No network, credentials or DB."""

from collections import Counter, defaultdict
from pathlib import Path
import argparse
import csv
import json

from panel import ROOT, DEPLOY, MANIFEST, WORLDS
from controls import compact, digest, require


def verify(root, *, manifest=MANIFEST):
    profiles = manifest["profiles"]

    def get(name):
        with (root / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    a = json.loads((root / "accounting.json").read_text())
    require(
        a["closed"]
        and 0 < a["elapsed_ms"] <= 10800000
        and a["runtime"]["pin"] == digest(compact(manifest)),
        "campaign status",
    )
    for name, sha in a["tables"].items():
        require(
            Path(name).name == name
            and name.endswith(".csv")
            and digest((root / name).read_bytes()) == sha,
            "table drift " + name,
        )
    api = a["readback"]
    require(
        api["seen"]
        == api["expected"]
        == a["expected_spans"]
        == api["delivery_attempts"]
        and not any(
            api[k] for k in ("missing", "mismatch", "duplicates", "unexpected")
        ),
        "observations",
    )
    tasks = get("service")
    charges = Counter()
    groups = defaultdict(Counter)
    runs = defaultdict(Counter)
    for i, t in enumerate(tasks, 1):
        known = bool(t["completion"])
        x = int(t["measured"])
        key = t["model"]
        require(
            int(t["entry"]) == i
            and int(t["device"]) == profiles[key]["gpu_index"]
            and int(t["truncated"]) == 0,
            "dispatch order or placement",
        )
        values = Counter(
            attempts=1,
            logical=x,
            occupancy_ms=max(1, int(t["elapsed_ms"] if known else t["reserved_ms"])),
            unknown=int(not known),
        )
        if known:
            fresh, cached = int(t["fresh"]), int(t["cached"])
            output = int(t["completion"])
            require(
                x == fresh + cached and int(t["release_position"]) == x + output - 1,
                "slot accounting",
            )
            values.update(
                output=output,
                reported_input=x,
                fresh=fresh,
                cached=cached,
                output_charged=output,
            )
        else:
            require(
                t["status"] == "lost"
                and not t["fresh"]
                and not t["cached"]
                and t["stage"].startswith("w"),
                "unreported work",
            )
            values.update(output_charged=4096)
        charges.update(values)
        groups[key].update(values)
        if t["stage"].startswith("w"):
            runs[key + "-" + t["stage"]].update(values)
    require(
        len(tasks) == a["charged"][0] == api["generations"] == len(get("renders"))
        and a["observed"]
        == [
            len(tasks) - charges["unknown"],
            charges["reported_input"],
            charges["output"],
        ]
        and api["observed_usage"] == api["local_usage"] == a["observed"][1:],
        "usage readback",
    )
    require(
        [charges[k] for k in ("attempts", "logical", "output_charged", "occupancy_ms")]
        == a["charged"]
        and all(
            i <= j
            for i, j in zip(
                a["maximum_booked"], (360, 12000000, 800000, 21600000), strict=True
            )
        )
        and a["peak"] <= 4,
        "ceiling",
    )
    for key, bill in groups.items():
        require(
            all(a["bills"][key][k] == v for k, v in bill.items())
            and bill["output_charged"] <= 135000
            and bill["occupancy_ms"] <= 3600000,
            "model account " + key,
        )
    points = defaultdict(list)
    for r in get("curves"):
        points[r["run"]].append(r)
    # The release writer omits empty tables. The equality checks below
    # still require one proof per distinct supported transition.
    proofs = (
        Counter(p["run"] for p in get("proofs") if int(p["new"]))
        if "proofs.csv" in a["tables"]
        else Counter()
    )
    results = get("worlds")
    require(set(points) == set(runs) == {r["run"] for r in results}, "missing run")
    for w in results:
        key = w["run"]
        p = points[key]
        billed = runs[key]
        require(
            len(p) == int(w["attempts"]) == billed["attempts"] <= 18
            and int(w["charged_output"]) == billed["output_charged"] <= 40000
            and int(w["logical"]) == billed["logical"],
            "trajectory account",
        )
        require(
            int(w["supported"])
            == proofs[key]
            == int(w["direct"]) + int(w["indirect"])
            <= int(w["cited_paths"])
            <= int(w["full_path"])
            <= 16,
            "citations",
        )
        turns = 0
        for r in p:
            require(
                turns == int(r["retained"]) and r["history"] == "M0", "omitted history"
            )
            turns += int(r["accepted"])
            require(
                turns == int(r["turn"])
                and int(r["supported"])
                <= int(r["recoverable"])
                <= int(r["full_path"])
                <= 16,
                "progress",
            )
        require(
            turns == int(w["turns"]) <= 16
            and int(p[-1]["output"]) == billed["output"]
            and p[-1]["supported"] == w["supported"],
            "terminal score",
        )
    grid = get("landmarks")
    require(len(grid) == len(results) * 9, "missing checkpoints")
    for r in grid:
        values = points[r["run"]]
        n = int(r["boundary"])
        if r["axis"] == "turn":
            valid = [s for s in values if int(s["turn"]) == n and int(s["accepted"])]
        else:
            observed = [s for s in values if not int(s["unknown_so_far"])]
            valid = (
                [s for s in observed if int(s["output"]) <= n]
                if observed and int(observed[-1]["output"]) >= n
                else []
            )
        require(
            bool(int(r["reached"])) == bool(valid)
            and all(
                r[k] == (valid[-1][k] if valid else "")
                for k in ("entry", "turn", "output", "supported", "recoverable")
            ),
            "interpolated or censored landmark",
        )
    require(
        all(
            {
                int(r["world"])
                for r in results
                if r["model"] == m and r["panel"] == "primary"
            }
            == set(WORLDS[:2])
            for m in groups
            if any(w["model"] == m for w in results)
        ),
        "unpaired trial",
    )
    return dict(
        models=len(groups),
        worlds=len(results),
        attempts=len(tasks),
        observed=a["observed"],
        charged=a["charged"],
        spans=api["seen"],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root",
        type=Path,
        nargs="?",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--inkling-iq4",
        action="store_true",
        help="Verify the separate IQ4_NL follow-up.",
    )
    group.add_argument(
        "--inkling-recommended",
        action="store_true",
        help="Verify the IQ4_NL top-k off, top-p 1 pair.",
    )
    args = parser.parse_args()
    study = "model-screening"
    if args.inkling_iq4:
        study = "inkling-iq4"
    elif args.inkling_recommended:
        study = "inkling-recommended"
    manifest = (
        MANIFEST
        if study == "model-screening"
        else json.loads((DEPLOY / (study + ".json")).read_text())
    )
    root = args.root or ROOT / "docs/qualification/data" / study
    print(json.dumps(verify(root, manifest=manifest)))
