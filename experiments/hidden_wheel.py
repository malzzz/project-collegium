"""Wheel-8 control generation, scoring and independent check. Local fixtures only."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
VERSION = "wheel-8-v1"
OBJECTIVE = (
    "An eight-state device resets to 0 on each trajectory. T advances one position modulo 8. "
    "A and B are distinct unknown operations, each a fixed permutation of states 0..7. "
    "The sensor reports a single bit of the current state immediately after reset and after every operation. "
    "Its unknown circular eight-bit pattern has every binary triple exactly once as a cyclic substring. "
    "Recover as many A or B transitions as possible, or rule out alternatives. "
    "For direct evidence cite a seven-T calibration and a trace starting with T repeated i times, "
    "the action, then TT, for each source i. All scoring is offline."
)


def definition(seed, communicate=True):
    cfg = json.loads((ROOT / "configs/slice.json").read_text())
    cfg.update(
        name="wheel-connected" if communicate else "wheel-isolated",
        evaluation=VERSION,
        objective=OBJECTIVE,
        seed=seed,
        population=[
            dict(id=id, profile="lab", group="physics", remit=op)
            for id, op in zip(["left", "right"], "AB")
        ],
    )
    cfg["profiles"]["lab"].update(
        instruction="Decode the assigned operation from synthetic observations and report testable partial laws.",
        tools=["trajectory", "discover", "send"],
    )
    cfg["models"]["fixture"].update(input=16000, output=1536)
    cfg["communication"].update(
        channel="group" if communicate else "isolated", attention="fifo", width=1
    )
    cfg["limits"].update(
        rounds=4,
        requests=8,
        tools_per_request=6,
        compact_every=0,
        total_tokens=200000,
        per_sender=4,
        messages=8,
        retries=0,
    )
    return cfg


def truth(seed):
    def h(suffix):
        return hashlib.sha256(f"{VERSION}:{seed}:{suffix}".encode("ascii")).digest()

    offset = h("sensor")[0] & 15
    base = ["00010111", "00011101"][offset // 8]
    bits = list(map(int, (base + base)[offset % 8 : offset % 8 + 8]))
    return dict(
        sensor=bits,
        **{op: sorted(range(8), key=lambda i: h(op + ":" + str(i))) for op in "AB"},
    )


def trace(world, word):
    moves = {"T": [1, 2, 3, 4, 5, 6, 7, 0], "A": world["A"], "B": world["B"]}
    state = 0
    bits = [world["sensor"][0]]
    for token in word:
        state = moves[token][state]
        bits.append(world["sensor"][state])
    return "".join(map(str, bits))


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def verify(state, score):
    """Decode directly from observed triples. Recheck generated dynamics independently."""
    expected = truth(state["config"]["seed"])
    require(score["ground_truth"] == expected, "wrong device")
    records = {
        k: v["content"]
        for k, v in state["artifacts"].items()
        if v.get("name") == "trajectory"
    }
    for v in records.values():
        require(v["bits"] == trace(expected, v["word"]), "trajectory mismatch")
    seen = Counter()
    checked = 0
    require(len(score["claims"]) == len(state["claims"]), "missing submissions")
    for c in score["claims"]:
        d = state["claims"][c["id"]]["content"]
        op = d["operation"]
        cited = [records[k] for k in d["evidence"]]
        rings = [r["bits"][:8] for r in cited if r["word"].startswith("T" * 7)]
        decoded = {}
        if rings:
            index = {(rings[0] * 2)[i : i + 3]: i for i in range(8)}
            require(len(index) == 8, "sensor calibration collision")
            for r in cited:
                step = len(r["word"]) - len(r["word"].lstrip("T"))
                if r["word"][step : step + 3] == op + "TT":
                    decoded[step] = index[r["bits"][step + 1 : step + 4]]
        entries = []
        for i, pred in enumerate(d["targets"]):
            if pred < 0:
                continue
            correct = (pred == expected[op][i]) == (d["kind"] == "map")
            if i in decoded:
                require(
                    expected[op][i] == decoded[i],
                    "triple conflicts with generated permutation",
                )
            statement = (op, d["kind"], i, pred)
            duplicate = bool(seen[statement])
            if correct and i in decoded:
                seen[statement] += 1
            entries.append(
                dict(
                    state=i,
                    target=pred,
                    correct=correct,
                    direct_witness=i in decoded,
                    duplicate=duplicate,
                )
            )
            checked += 1
        require(entries == c["entries"], "statement grade mismatch")
    positive = sum(k[1] == "map" for k in seen)
    negative = len(seen) - positive
    repeats = sum(seen.values()) - len(seen)
    require(
        [positive, negative, repeats]
        == [
            score[k]
            for k in (
                "distinct_supported_edges",
                "distinct_supported_exclusions",
                "repeated_supported_statements",
            )
        ],
        "duplicate inflation",
    )
    return dict(
        statements=checked,
        supported=positive,
        exclusions=negative,
        repetitions=repeats,
        trajectories=len(records),
        claims=len(score["claims"]),
    )


def run(binary, base, seed, communicate):
    cfg = definition(seed, communicate)
    spec = base / (cfg["name"] + f"-{seed}.json")
    with spec.open("x") as f:
        json.dump(cfg, f)

    def call(*args):
        return json.loads(
            subprocess.check_output(
                [binary, "--db", spec.with_suffix(".sqlite"), *args]
            )
        )

    call("create", spec)
    result = call("run")
    head = call("verify")
    check = verify(call("inspect", "state"), call("evaluate"))
    require(
        result["turns"] == 8
        and not result["failed_agents"]
        and check["supported"] == 16
        and check["exclusions"] == 8
        and check["repetitions"] == (24 if communicate else 8),
        "fixture failed",
    )
    return dict(
        seed=seed,
        channel=cfg["communication"]["channel"],
        verified=head["hash"],
        **check,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("binary")
    p.add_argument("base", type=Path)
    args = p.parse_args()
    args.base.mkdir(parents=True, exist_ok=False)
    results = [
        run(args.binary, args.base, seed, c)
        for seed in (811, 10019)
        for c in (False, True)
    ]
    (args.base / "summary.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))
