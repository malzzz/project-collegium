"""Build an offline trajectory reader from the numeric tables. No event logs needed."""

import argparse
import csv
import json
import re
from pathlib import Path

META = "run stage world effort thinking_budget cap history social workers horizon scaffold".split()
STEP = "entry segment actor turn accepted wall_ms logical fresh output occupancy_ms supported recoverable exclusions unresolved_false context fresh_input generated retained".split()
EFFECT = "trials repeated_trial programs programs_ok filings denied discarded false correction message.published message.exposed peer_citation memory.exposed".split()


def load(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def dataset(directory):
    curves = load(directory / "curves.csv")
    actions = {row["entry"]: row for row in load(directory / "activity.csv")}
    runs = []

    def label(s):
        if not re.fullmatch("[a-zA-Z0-9_-]{1,64}", s):
            raise ValueError("invalid identifier in summary table")
        return s

    for spec in load(directory / "trajectories.csv"):
        item = {k: label(spec[k]) for k in META}
        item["rows"] = []
        for c in curves:
            if c["run"] != spec["run"]:
                continue
            e = actions[c["entry"]]
            item["rows"].append(
                [
                    label(c[k]) if k == "actor" else int(c[k]) if c[k] else None
                    for k in STEP
                ]
                + [int(e.get(k) or 0) for k in EFFECT]
            )
        if item["rows"]:
            runs.append(item)
    if not runs:
        raise ValueError("empty series")
    return {"columns": STEP + EFFECT, "runs": runs}


def export(directory):
    body = Path(__file__).with_name("viewer.html").read_text()
    data = json.dumps(dataset(directory), separators=(",", ":")).replace("<", "\\u003c")
    return body.replace("<!-- MEASUREMENTS -->", data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("file", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = export(args.directory)
    if args.check:
        if result != args.file.read_text():
            raise ValueError("reader differs")
    else:
        with args.file.open("x") as f:
            f.write(result)
