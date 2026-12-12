"""One prospective scientific intervention with two matched control samples."""
import argparse
import json
from pathlib import Path
import subprocess

from design import SEED, condition
from qualify import matching, require, truth_for


def run(binary, directory, seed):
    directory.mkdir(parents=True, exist_ok=False)
    cfg = condition("H3", seed, 2)
    cfg["name"] = "diagonal-withholding"
    cfg["population"] = [m for m in cfg["population"] if m["id"] in ("a1", "a3")]
    for person in cfg["population"]:
        del person["reports_to"]
    cfg["allocation"]["managed"] = False
    cfg["limits"]["rounds"] = 5
    path = directory / "parent.json"
    path.write_text(json.dumps(cfg, indent=2) + "\n")

    def db(name):
        return directory / f"{name}.sqlite"

    def cmd(name, *args):
        return json.loads(subprocess.check_output([binary, "--db", db(name), *args], timeout=90))

    cmd("parent", "create", path)
    cmd("parent", "run", "--rounds", "2")
    before = cmd("parent", "inspect", "state")
    msg = next(m for m in before["messages"].values() if m["sender"] == "a3" and m["kind"] == "experiment")
    require(json.loads(msg["text"])["measurement"]["x"] == json.loads(msg["text"])["measurement"]["y"] == 1,
            "wrong intervention target")
    checkpoint = cmd("parent", "checkpoints")[-1]
    result = dict(seed=seed, checkpoint=checkpoint, withheld=msg["id"], recipient="a1", rows=[])
    for name, sample in [("control", 0), ("withheld", 0), ("resample", 1)]:
        opts = []
        if name == "withheld":
            opts = ["--edit", json.dumps(dict(action="withhold", recipient="a1", message=msg["id"]))]
        cmd("parent", "branch", db(name), "--at", str(checkpoint["sequence"]), "--sample", str(sample), *opts)
        start = cmd(name, "inspect", "state")
        for key in before.keys() - {"lineage", "messages"}:
            require(start[key] == before[key], f"start drift in {key}")
        cmd(name, "resume")
        scores = cmd(name, "evaluate")
        exact = [c for c in scores["claims"] if c["owner"] == "a1" and c["exact"]]
        require(len(exact) == 1 and matching(truth_for(seed), exact[0]["coeff"]) == 10201, "invalid exact fit")
        trace = cmd(name, "trace", msg["id"])
        exposed = any(e["actor"] == "a1" and e["kind"] == "message.exposed" and e["data"]["id"] == msg["id"]
                      for e in trace)
        after = cmd(name, "inspect", "state")
        measurement_ids = [k for k, v in after["artifacts"].items() if v.get("name") == "measurement" and v["owner"] == "a1"]
        result["rows"].append(dict(branch=name, sample=sample, exposed=exposed,
                                   a1_measurements=len(measurement_ids), first_exact_round=exact[0]["round"],
                                   evidence=exact[0]["evidence"], head=cmd(name, "verify")["hash"]))
    require([r["exposed"] for r in result["rows"]] == [True, False, True], "wrong exposure")
    require([r["first_exact_round"] for r in result["rows"]] == [2, 3, 2], "unexpected fixture path")
    require(cmd("parent", "inspect", "state") == before, "parent mutated")
    (directory / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("binary", type=Path)
    ap.add_argument("destination", type=Path)
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()
    print(json.dumps(run(args.binary.resolve(), args.destination, args.seed), indent=2))
