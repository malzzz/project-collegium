"""Check the scientific, accounting and wire invariants of the stored Phase I controls."""

from pathlib import Path
import argparse
import json
import re

REFERENCE = Path(__file__).resolve().parents[1] / "docs/qualification/data"
VARIABLE = {
    "wall_s",
    "bytes",
    "head",
    "duration_s",
    "turns_s",
    "p50_ms",
    "p95_ms",
    "verify_ms",
    "size",
    "peak",
}


def stable(rows):
    return [{k: v for k, v in row.items() if k not in VARIABLE} for row in rows]


def compare(root):
    accept = root / "acceptance"
    summary = {}
    turns = 0
    for name, folder in (
        ("discovery", accept / "discovery"),
        ("matched", root / "matched"),
        ("matched-9191", root / "matched-9191"),
        ("branch", accept / "branch"),
        ("concurrency", accept / "benchmark"),
        ("load", accept / "load"),
    ):
        reference = json.loads((REFERENCE / (name + ".json")).read_text())
        actual = json.loads((folder / "summary.json").read_text())
        field = "runs" if "runs" in reference else "rows"
        if actual.get("seed") != reference.get("seed") or stable(
            reference[field]
        ) != stable(actual[field]):
            raise ValueError("Phase I drift in " + name)
        if name == "branch":
            for k in ("recipient", "withheld"):
                if actual[k] != reference[k]:
                    raise ValueError("different branch treatment")
        for r in actual[field]:
            if "peak" in r and r["peak"] > r["slots"]:
                raise ValueError("physical concurrency exceeded")
            turns += r.get("turns", 0)
        summary[name] = len(actual[field])
        if name == "load":
            summary["scale"] = actual["rows"][0]
    wheel = json.loads((root / "wheel/summary.json").read_text())
    old = json.loads((REFERENCE / "phase-iia/wheel-fixtures.json").read_text())

    def clean(seq):
        return [{k: v for k, v in x.items() if k != "verified"} for x in seq]

    if clean(wheel) != clean(old):
        raise ValueError("wheel control drift")
    probes = [
        json.loads(s)
        for s in (accept / "probes.log").read_text().splitlines()
        if s.startswith("{")
    ]
    if len(probes) != 3:
        raise ValueError("missing probe")
    log = (accept / "integration.log").read_text()
    if "ResourceWarning:" in log or not log.rstrip().endswith("OK"):
        raise ValueError("incomplete integration log")
    summary.update(
        probes=len(probes),
        wheel=len(wheel),
        phase_i_turns_excluding_branch=turns,
        rust=int(
            re.search(
                r"test result: ok. (\d+) passed", (accept / "rust.log").read_text()
            )[1]
        ),
        integration=int(re.search(r"Ran (\d+) tests", log)[1]),
        integration_s=float(re.search(r"tests in ([\d.]+)s", log)[1]),
        provenance=json.loads((accept / "doctor.json").read_text())["provenance"],
    )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    print(json.dumps(compare(p.parse_args().root), indent=2))
