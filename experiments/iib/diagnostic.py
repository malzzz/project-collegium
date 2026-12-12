"""Optional D1 prospective evidence typing on exactly one authorized continuation."""

from argparse import ArgumentParser
from pathlib import Path
from series import Series, require, cli
from q6_report import events


def trial(s):
    original = s.base / "research/q8-compute.sqlite"
    destination = s.base / "research/d1.sqlite"
    history = events(original)
    receipts = [
        e
        for e in history
        if e["kind"] == "experiment.computed"
        and e["data"]["termination"] == "exited"
        and e["actor"] == "reader"
    ]
    require(len(receipts) == 1, "expected one computation")
    mark = next(
        e
        for e in history
        if e["seq"] > receipts[0]["seq"]
        and e["kind"] == "state.commit"
        and e["data"]["quiescent"]
    )
    require(
        mark["seq"] == 130
        and sum(e["kind"] == "provider.dispatch" for e in history[mark["seq"] :]) == 1,
        "check historical protocol",
    )
    cli(
        original,
        "branch",
        destination,
        "--at",
        mark["seq"],
        "--typed-evidence",
        "--stage",
        "diagnostic",
    )
    child = events(destination)
    require(child[: mark["seq"]] == history[: mark["seq"]], "unmatched origin")
    cfg = cli(destination, "inspect", "config")
    require(
        cfg["limits"]["requests"] - cli(destination, "inspect")["requests"] == 1,
        "expected exactly one grant remaining",
    )
    s.run(destination)
    require(events(original) == history, "parent mutated")
    new = events(destination)[mark["seq"] :]
    wires = lambda raw: [
        e["data"]["sha256"] for e in raw if e["kind"] == "provider.dispatch"
    ]
    require(
        wires(new) == wires(history[mark["seq"] :]),
        "different provider input, retain as separate observation",
    )


if __name__ == "__main__":
    ap = ArgumentParser()
    ap.add_argument("base", type=Path)
    ap.add_argument("--live", action="store_true", required=True)
    args = ap.parse_args()
    trial(Series(args.base, args.live))
