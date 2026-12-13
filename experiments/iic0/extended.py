"""Sustained and community operating conditions. Definitions only."""

import argparse
from pathlib import Path

from controls import require, save
from difficulty import operational

EXTENSION = (
    " Beyond individual entries you may explore composite predictions, reproduction, anomalies or "
    "alternative explanations. Choose what merits further investigation."
)


def build(name):
    require(name in ("s1", "s2-32", "s2-64", "c1", "c2"), "unknown operating condition")
    peers = name.startswith("c")
    if peers:
        trial = operational(
            name,
            660097,
            "high",
            stage="community",
            turns=24,
            scaffold="method",
            social=name.upper(),
        )
    else:
        n = 48 if name == "s1" else int(name.split("-")[1])
        trial = operational(
            name,
            660071 if name == "s1" else 660083,
            "high",
            stage="sustained",
            turns=n,
            scaffold="method",
        )
        trial["limits"]["total_tokens"] = 8_000_000
        trial["allocation"]["personal"] = 2_000_000
    trial["profiles"]["scholar"]["instruction"] += EXTENSION
    return trial


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("name", choices=["s1", "s2-32", "s2-64", "c1", "c2"])
    a = p.parse_args()
    folder = a.base / "adaptive"
    folder.mkdir(exist_ok=True)
    require(
        not a.name.startswith("s2") or not list(folder.glob("s2-*.json")),
        "second horizon already fixed",
    )
    save(folder / (a.name + ".json"), build(a.name))
