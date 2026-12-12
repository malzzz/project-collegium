"""Matched scope and methodology probes, unchanged wheel grader. No inference."""

import argparse
import json
from pathlib import Path

from controls import compact, digest, require, save
from diagnostics import cli, events, statements
from q6_report import read_provider
from treatments import config

DESIGN = (
    ("A", "method"),
    ("three", "none"),
    ("both", "method"),
    ("three", "procedure"),
    ("one", "method"),
    ("three", "method"),
    ("three", "hint"),
)

OPERATIONS = (
    " Each compute call starts a fresh interpreter. It has no writable files and no variables "
    "from previous calls. Keep the script within 4096 UTF-8 bytes. Print the output you need. "
    "The only enabled memory scope is the literal string personal. Use remember for important "
    "findings and open questions. An observation in your notebook is private. File supported partial "
    "results with discover as they become available. Use actual raw trajectory IDs in evidence."
)


def operational(*args, **kwargs):
    trial = config(*args, **kwargs, clarified=True)
    trial["profiles"]["scholar"]["instruction"] += OPERATIONS
    return trial


def definitions():
    cases = {}
    for task, scaffold in DESIGN:
        name = f"d-{task.lower()}-{scaffold}"
        cases[name] = operational(
            name,
            660067,
            "high",
            turns=8,
            stage="apparatus",
            task=task,
            scaffold=scaffold,
        )
    return cases


def goal(op, i, task):
    if task == "both":
        return True
    return op == "A" and i < {"one": 1, "three": 3, "A": 8}[task]


def compare(base):
    rows = read_provider(base)
    prior = 0
    matched = set()
    data = []
    for (task, scaffold), (name, design) in zip(
        DESIGN, definitions().items(), strict=True
    ):
        path = base / "research" / (name + ".sqlite")
        raw = events(path)
        state = cli(path, "inspect", "state")
        require(
            design == json.loads(path.with_suffix(".json").read_text()),
            "scope definition changed",
        )
        grants = [
            rows[e["data"]["entry"]] for e in raw if e["kind"] == "provider.dispatch"
        ]
        first = grants[0]
        require(first["id"] > prior, "order changed")
        prior = grants[-1]["id"]
        body = json.loads(first["body"])
        require(
            body["messages"][0]["content"].startswith(
                design["profiles"]["scholar"]["instruction"]
            ),
            "wrong instruction",
        )
        body["messages"][0]["content"] = body["messages"][0]["content"].removeprefix(
            design["profiles"]["scholar"]["instruction"]
        )
        start = json.loads(body["messages"][1]["content"][0]["text"])
        require(start.pop("objective") == design["objective"], "wrong goal")
        body["messages"][1]["content"][0]["text"] = compact(start)
        matched.add(digest(compact(body)))
        scored = statements(path, state)
        supported = {
            (s["operation"], s["state"])
            for s in scored
            if s["correct"] and not s["negative"] and s["witness"] != "unsupported"
        }
        within = sum(goal(*key, task) for key in supported)
        data.append(
            dict(
                run=name,
                task=task,
                scaffold=scaffold,
                scope_size=sum(goal(op, i, task) for op in "AB" for i in range(8)),
                inside=within,
                outside=len(supported) - within,
                attempts=len(grants),
                output=sum(r["completion"] or 0 for r in grants),
                status=state["status"],
            )
        )
    require(len(matched) == 1, "uncontrolled opening difference")
    return dict(
        shared_world=660067, normalized_request=next(iter(matched)), trials=data
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("action", choices=("prepare", "verify"))
    args = p.parse_args()
    if args.action == "prepare":
        folder = args.base / "adaptive"
        folder.mkdir(exist_ok=True)
        for name, cfg in definitions().items():
            save(folder / (name + ".json"), cfg)
            print(name)
    else:
        print(json.dumps(compare(args.base.resolve()), indent=2))
