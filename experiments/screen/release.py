"""Compact evidence built offline from a quiescent screening series. No subject text."""

from collections import defaultdict
from pathlib import Path
from statistics import median
import argparse
import json
import os

from panel import PROFILES, WORLDS, order
from evidence import data, receipt
from account import reconcile
from service_audit import server
from score import scientific, ratio
from controls import digest, require
from diagnostics import events
from campaign import table


def pooled(rows):
    """Descriptive totals by model across worlds, never pooling optional worlds."""
    output = []
    for key in PROFILES:
        sub = [r for r in rows if r["model"] == key and r["panel"] == "primary"]
        observed = [r for r in sub if r["science_observed"]]
        if not sub:
            continue

        def total(col, part=sub):
            values = [r[col] for r in part if r.get(col) is not None]
            return sum(values) if values else None

        row = dict(
            model=key,
            attempted=len(sub),
            observed=len(observed),
            at_horizon=sum(r["turns"] == 16 for r in sub),
            solved=sum(r["supported"] == 16 for r in observed) if observed else None,
            first_wall_ms_min=min(
                (r["first_wall_ms"] for r in sub if r["first_wall_ms"] is not None),
                default=None,
            ),
            peak_context=max(r["max_context"] for r in sub),
        )
        for k in """supported direct indirect identifiable full_path cited_paths program_unfiled note_unfiled only_notes false unsupported_true excluded repeated_supported corrected unresolved
          trials repeated_trial programs programs_failed printed_both after_output after_turns after_new_evidence after_repeated_supported after_no_tool_turn no_tool_turn distinct_tested correct_tested""".split():
            row[k] = total(k, observed)
        for k in """turns attempts pre_dispatch_stops reported_output charged_output unknown logical fresh cached occupancy_ms elapsed_ms valid_schema invalid_schema denied committed recovered retry
        oversized failed discarded_batch discarded malformed truncated failure_output failure_debit""".split():
            row[k] = total(k)
        row["output_per_result"] = ratio(row["reported_output"], row["supported"])
        row["repeat_share"] = ratio(row["repeated_trial"], row["trials"])
        row["cache_share"] = ratio(
            row["cached"], (row["cached"] or 0) + (row["fresh"] or 0)
        )
        output.append(row)
    return output


def contrasts(rows):
    stock = {r["world"]: r for r in rows if r["model"] == "stock"}
    for r in rows:
        if r["model"] == "stock" or r["world"] not in stock:
            continue
        control = stock[r["world"]]
        both = r["science_observed"] and control["science_observed"]
        item = dict(
            world=r["world"],
            panel=r["panel"],
            model=r["model"],
            observed=both,
            both_at_horizon=r["turns"] == control["turns"] == 16,
        )
        for k in """supported identifiable full_path cited_paths first_output sufficient_output complete_output first_wall_ms reported_output logical fresh cached occupancy_ms elapsed_ms turns programs_ok denied failed repeated_trial""".split():
            item["delta_" + k] = (
                r[k] - control[k]
                if both and r[k] is not None and control[k] is not None
                else None
            )
        yield item


def export(base, final=False, reproduce=False):
    rows = data(base)
    summary, renders, grants = reconcile(base, final)
    out = defaultdict(list)
    out["renders"] = renders
    out["grants"] = grants
    out["service"], out["hardware"] = server(base, rows)
    summary["gpu_audit"] = dict(
        integer_checked=sum(bool(r["prompt"]) for r in rows.values()),
        truncations=sum(r["truncated"] for r in out["service"]),
    )
    for d in sorted((base / "research").glob("*-w*.sqlite")):
        print("Checking", d.stem, flush=True)
        results = scientific(d, rows, reproduce=reproduce)
        w = results["worlds"][0]
        w["cited_paths"] = len(
            {
                (s["operation"], s["source"])
                for s in results["claim_paths"]
                if s["full_path"] and s["correct"] and not s["negative"]
            }
        )
        require(w["supported"] <= w["cited_paths"] <= w["full_path"], "proof hierarchy")
        for label, values in results.items():
            out[label].extend(values)
    out["models"] = pooled(out["worlds"])
    out["paired"] = list(contrasts(out["worlds"]))
    for k, p in PROFILES.items():
        checks = sorted((base / "research").glob(k + "-check*.sqlite"))
        cutoff = [
            r for r in rows.values() if r["source"] == "direct" and r["backend"] == k
        ]
        if not checks and not cutoff:
            continue
        passed = (base / "controls" / (k + ".pass")).exists()
        valid = any(receipt(events(c)) for c in checks)
        stopped = any(
            r["completion"] == 8 and json.loads(r["metrics"])["finish"] == "length"
            for r in cutoff
        )
        require(not passed or valid and stopped, "unqualified subject")
        research = [
            r
            for r in rows.values()
            if r["backend"] == k and r["source"].startswith("w")
        ]
        if research:
            require(
                passed
                and json.loads((base / "controls" / (k + ".pass")).read_text())["time"]
                <= research[0]["started"],
                "premature research",
            )
        if final and passed:
            require(
                all(any(r["source"] == f"w{s}" for r in research) for s in WORLDS[:2]),
                "incomplete panel",
            )
            require(research[0]["source"] == f"w{order(k)[0]}", "world order")
        probe = [
            r
            for r in rows.values()
            if r["backend"] == k and not r["source"].startswith("w")
        ]
        group = [
            r
            for r in out["service"]
            if r["model"] == k
            and r["stage"].startswith("w")
            and r["completion"] is not None
        ]
        out["compatibility"].append(
            dict(
                model=k,
                profile=p["alias"],
                attempts=len(probe),
                cutoff=stopped,
                receipt=valid,
                passed=passed,
                charged_output=sum(
                    r["completion"] if r["completion"] is not None else r["maximum"]
                    for r in probe
                ),
                charged_ms=sum(
                    max(1, r["ended"] - r["started"])
                    if r["completion"] is not None
                    else r["deadline"]
                    for r in probe
                ),
                research_reports=len(group),
                forced=sum(r["forced"] or 0 for r in group) if k != "inkling" else None,
                median_prefill_tps=round(median(r["prefill_tps"] for r in group), 3)
                if group
                else None,
                median_decode_tps=round(median(r["decode_tps"] for r in group), 3)
                if group
                else None,
            )
        )
    if final:
        gate = json.loads((base / "controls/gate.json").read_text())
        require(
            gate["allow"] == any(r["panel"] == "additional" for r in out["worlds"]),
            "held-out selection",
        )
        summary["heldout"] = gate["allow"]
    summary["reproduced"] = len(out["reproduction"])
    summary["same_output"] = sum(r["outputs_matched"] for r in out["reproduction"])
    summary["same_environment"] = sum(
        r["environment_matched"] for r in out["reproduction"]
    )
    files = {k + ".csv": table(v) for k, v in out.items() if v}
    summary["tables"] = {k: digest(v) for k, v in files.items()}
    files["accounting.json"] = json.dumps(summary, sort_keys=True, indent=2) + "\n"
    return files


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", type=Path)
    g.add_argument("--check", type=Path)
    p.add_argument("--final", action="store_true")
    p.add_argument(
        "--reproduce",
        action="store_true",
        help="Re-execute every recorded job inside the original sandbox",
    )
    a = p.parse_args()
    require(not a.final or a.reproduce, "final requires --reproduce")
    result = export(a.base.resolve(), a.final, a.reproduce)
    if a.write:
        a.write.mkdir(parents=True)
    for name, txt in result.items():
        if a.write:
            (a.write / name).write_text(txt)
        else:
            require((a.check / name).read_text() == txt, "changed " + name)
    print("Rebuilt", len(result), "files")


if __name__ == "__main__":
    main()
