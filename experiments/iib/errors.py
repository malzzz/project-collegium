"""Scripted rumor and correction control over an actual peer route."""

import argparse
from pathlib import Path
import json
from institutions import config
from series import cli, write, require
from q6_report import events
from witness import evaluate


def execute(base):
    cfg = config("O1", "S0")
    cfg["population"] = cfg["population"][:2]
    for member, remit in zip(cfg["population"], ["source", "replicate"]):
        member["remit"] = remit
    cfg["models"]["base"]["id"] = "wheel-error-control"
    cfg["limits"]["rounds"] = 4
    cfg["name"] = "error"
    base.mkdir(parents=True, exist_ok=False)
    write(base / "error.json", cfg)
    original = base / "parent.sqlite"
    cli(original, "create", base / "error.json")
    cli(original, "run", "--rounds", 2)
    turn = events(original)
    results = {}
    for label in ["exposed", "withheld"]:
        path = base / (label + ".sqlite")
        edit = (
            [
                "--edit",
                json.dumps(
                    dict(message="m00000001", recipient="r1", action="withhold")
                ),
            ]
            if label == "withheld"
            else []
        )
        cli(original, "branch", path, *edit)
        cli(path, "run")
        history = events(path)
        require(history[: len(turn)] == turn, "copied prefix drift")
        score = cli(path, "evaluate")["assessment"]["statements"]
        state = cli(path, "inspect", "state")
        independent = evaluate(
            cfg["seed"],
            {k: v["content"] for k, v in state["artifacts"].items()},
            list(state["claims"].values()),
        )
        require(score == independent, "grade mismatch")
        copied = sum(s["owner"] == "r1" and not s["correct"] for s in score)
        require(
            copied == int(label == "exposed") and sum(s["correct"] for s in score) == 2,
            "invalid correction control",
        )
        results[label] = dict(
            head=history[-1]["hash"], false_copies=copied, statements=score
        )
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    d = p.parse_args().directory.resolve()
    outcome = execute(d)
    write(d / "summary.json", outcome)
    print(json.dumps(outcome, indent=2))
