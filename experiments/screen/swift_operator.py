"""Single, opt-in local comparison. The Rust broker is the sole generation path."""

import argparse
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import threading
import time
import traceback

from conduct import idle, prepared, ms
from controls import Inspect, cli, require, save, digest
from evidence import receipt
from history_audit import check_prompt, collect, load
from inkling_budget import KEYS, same_sampler
from operator_run import command, launch, HOST, SSH
from panel import MANIFEST
from swift_panel import (
    PLAN,
    PLAN_PATH,
    PIN,
    PROFILES,
    ARMS,
    WALL,
    OCCUPANCY,
    MARGIN,
    read,
    rows,
    cohort,
    inherited,
    opening_cost,
    research_db,
    history,
    lock,
    prepare,
)

MARKERS = (
    "message_model",
    "content_thinking",
    "content_text",
    "content_invoke_tool_json",
    "end_message",
)


def identity(base):
    """Verify local GGUF files and Metal pair order before the load clock starts."""
    script = """
set -e
! pgrep -x llama-server >/dev/null || exit 1
cd /Users/malzzz/macpro-llama/v1.1.1-tosh
git -C llama.cpp rev-parse HEAD
shasum -a 256 build/bin/llama-server tosh-v1.1.1.patch
shasum -a 256 build/bin/kernels/* | shasum -a 256
for f in /Users/malzzz/models/Inkling-2-Mini-IQ4_NL.gguf /Users/malzzz/models/Swift-Inkling-2-Mini-IQ4_NL.gguf; do
    openssl dgst -sha256 "$f" | awk '{print $NF}'
done
/usr/bin/swift -e 'import Metal; for (j,g) in MTLCopyAllDevices().enumerated(){ print(j,g.registryID,g.peerGroupID,g.peerIndex,g.recommendedMaxWorkingSetSize) }'
"""
    raw = subprocess.check_output(
        SSH + [HOST, script], text=True, timeout=300
    ).splitlines()
    save(
        base / "controls/identity.json",
        dict(
            at=ms(),
            digests=[line.split()[0] for line in raw[:6]],
            devices=[list(map(int, line.split())) for line in raw[6:]],
        ),
    )
    check_identity(base)


def check_identity(base):
    evidence = read(base / "controls/identity.json")
    p = PROFILES["stock0"]
    gpu = evidence["devices"]
    require(
        evidence["digests"]
        == [
            p[k]
            for k in (
                "engine_revision",
                "server_sha256",
                "patch_sha256",
                "kernel_list_sha256",
            )
        ]
        + [PROFILES[k]["shards"][0]["sha256"] for k in ("stock0", "swift1")]
        and len(gpu) == 4
        and [x[0] for x in gpu] == list(range(4))
        and len({x[1] for x in gpu}) == 4
        and gpu[0][2] == gpu[1][2] != gpu[2][2] == gpu[3][2]
        and [x[3] for x in gpu] == [1, 0, 1, 0]
        and all(x[4] > 30 * 2**30 for x in gpu)
        and 0 <= ms() - evidence["at"] < 900_000,
        "unexpected hardware or model identity",
    )


def meter(base):
    report = cli(base / "phase.sqlite", "phase-status")
    require(
        report["series"] == PLAN["series"]
        and report["manifest_sha256"] == PIN
        and not report["closed"],
        "unavailable panel",
    )
    return report


def client(base, key):
    return Inspect(base, key, profiles=PROFILES)


def placement(log, profile, peer):
    def find(pattern):
        match = re.search(pattern, log)
        require(match is not None, "missing placement evidence " + pattern)
        return match[1]

    gpu = profile["gpu_index"]
    metal = float(find(r"MTL0_Private model buffer size =\s*([0-9.]+) MiB"))
    cpu = float(find(r"CPU_Mapped model buffer size =\s*([0-9.]+) MiB"))
    splits = list(
        map(int, find(r"sched_reserve: graph .*?splits = (\d+ / \d+)").split(" / "))
    )
    require(
        int(find(r"peer group (\d+)")) == peer
        and "offloaded 49/49 layers" in log
        and "K (q8_0)" in log
        and "V (q8_0)" in log
        and abs(cpu - 469.31) <= 0.02
        and metal > 14000
        and max(splits) < 10,
        "unexpected CPU fallback or GPU placement",
    )
    return dict(gpu=gpu, weight_mib=metal, cpu_mib=cpu, graph_splits=splits)


def preflight(base, parent, key):
    gpu = PROFILES[key]["gpu_index"]
    peer = read(base / "controls/identity.json")["devices"][gpu][2]
    remote = read(base / "loads/comparison/plan.json")["remote"]
    # Return only fixed initialization diagnostics, before the first request.
    log = command(
        remote,
        rf"""pid=$(cat mac{gpu}.pid) && ps eww -p "$pid" -o command= | grep -q 'GGML_METAL_DEVICE_INDEX={gpu}' &&
    grep -E 'peer group|offloaded |model buffer size|sched_reserve: graph |K \(q8_0\)' mac{gpu}.log""",
        capture_output=True,
        text=True,
    ).stdout
    placed = placement(log, PROFILES[key], peer)
    old = load(parent / "renders/7.json.gz")
    reports = {}
    with closing(client(base, key)) as c:
        before = idle(c)
        params = c.props["default_generation_settings"]["params"]
        require(
            before["tokens_predicted_total"] == 0
            and same_sampler(
                params, {k: PROFILES[key]["server_defaults"][k] for k in KEYS[:-1]}
            ),
            "unexpected worker defaults",
        )
        markers = {k: c.tokenize("<|" + k + "|>") for k in MARKERS}
        require(all(len(v) == 1 for v in markers.values()), "unknown boundary marker")
        for stage, spec in ARMS.items():
            if spec["backend"] != key:
                continue
            raw = (base / "planned" / stage).read_text()
            require(digest(raw) == spec["sha256"], "unpinned body")
            body = json.loads(raw)
            prompt, report = c.render(raw)
            counts = check_prompt(body, prompt, inkling=True)
            effort = "0.99" if stage.startswith("M") else "0.9"
            require(
                re.findall(r"Thinking effort level: ([0-9.]+)", prompt) == [effort]
                and all(t["function"]["name"] in prompt for t in body["tools"])
                and not any(v for k, v in counts.items() if k.endswith("_missing"))
                and report["tokens"] + 8192 <= 131072,
                "unmatched native render",
            )
            if inherited(stage):
                require(
                    prompt
                    == old["prompt"].replace(
                        "Thinking effort level: 0.9",
                        "Thinking effort level: " + effort,
                        1,
                    )
                    and (stage.startswith("M") or c.tokenize(prompt) == old["tokens"]),
                    "changed inherited prompt",
                )
            reports[stage] = dict(**report, effort=effort, history=counts)
        require(before == idle(c), "preflight changed provider counters")
    save(
        base / "controls" / (key + ".json"),
        dict(placement=placed, markers=markers, openings=reports),
    )
    print("preflight", key, placed, flush=True)
    return reports, markers


def watch(base, stop):
    """Sample effective numeric parameters. No prompts or arbitrary slot fields."""
    while not stop.wait(0.35):
        try:
            with closing(
                sqlite3.connect((base / "phase.sqlite").as_uri() + "?mode=ro", uri=True)
            ) as db:
                for i, key in db.execute(
                    "select id,backend from entries where ended is null"
                ).fetchall():
                    out = base / "controls" / f"slot-{i}.json"
                    if out.exists():
                        continue
                    with closing(client(base, key)) as c:
                        slot = c.get("/slots")[0]
                    if (
                        slot["is_processing"]
                        and db.execute(
                            "select ended from entries where id=?", (i,)
                        ).fetchone()[0]
                        is None
                    ):
                        save(
                            out,
                            dict(
                                entry=i,
                                backend=key,
                                task=slot["id_task"],
                                params={
                                    k: slot["params"][k] for k in (*KEYS, "n_predict")
                                },
                            ),
                        )
        except (OSError, ValueError, sqlite3.Error):
            continue


def execute(base, stage):
    """One entire fresh trajectory, or one opportunity at a time on a short branch."""
    db = research_db(base, stage)
    key = ARMS[stage]["backend"]
    start = ms()
    print("begin", stage, start, flush=True)
    with closing(client(base, key)) as c:
        before = idle(c)
    save(db.with_suffix(".opening"), dict(start=start, counters=before))
    short = stage.startswith("H")
    complete = False
    for i in range(4 if short else 1):
        if meter(base)["wall_ms"] + OCCUPANCY + MARGIN > WALL:
            break
        after_solution = complete
        result = cli(
            db,
            "run",
            *(["--rounds", 1] if short else []),
            "--allow-loopback",
            "--phase",
            base / "phase.sqlite",
            env=prepared(base, key),
        )
        record = cli(db, "verify")
        require(
            record["summary"] == result and not result["pending"], "invalid settlement"
        )
        complete = short and cli(db, "evaluate")["assessment"]["complete"]
        save(
            base / "controls" / f"{stage}-{i + 1}.json",
            dict(
                at=ms(),
                result=result,
                post=after_solution,
                full=complete,
                head=record["hash"],
            ),
        )
        print(
            "settled",
            stage,
            result["status"],
            result["requests"],
            result["turns"],
            ms(),
            flush=True,
        )
        if not short or result["status"] != "suspended" or after_solution:
            break
    save(db.with_suffix(".timing"), dict(at=ms(), verification=cli(db, "verify")))


def audit(base, parent, stage):
    key = ARMS[stage]["backend"]
    with closing(client(base, key)) as c:
        idle(c)
    collect(base, key, 0, profiles=PROFILES)
    bills = rows(base, stage=stage)
    hist, grants = history(base, parent, stage, bills)
    for i, r in bills.items():
        path = base / "controls" / f"slot-{i}.json"
        if path.exists():
            raw = json.loads(r["body"])
            slot = read(path)
            require(
                slot["backend"] == key
                and same_sampler(
                    slot["params"], dict({k: raw[k] for k in KEYS}, n_predict=8192)
                ),
                "active sampler disagreement",
            )
    summary = read(research_db(base, stage).with_suffix(".timing"))["verification"][
        "summary"
    ]
    result = dict(
        stage=stage,
        status=summary["status"],
        calls=len(grants),
        turns=summary["turns"] - (3 if inherited(stage) else 0),
        completion=sum(
            r["completion"] if r["completion"] is not None else r["maximum"]
            for r in bills.values()
        ),
        receipt=receipt(hist) if stage.startswith("K") else None,
    )
    save(research_db(base, stage).with_suffix(".audit"), result)
    print("audited", result, flush=True)
    return result


def recover(base):
    """Only after all operators have drained. Unknown usage stays fully charged."""
    for i, r in rows(base).items():
        if r["ended"] is not None:
            continue
        key = r["backend"]
        time.sleep(max(0, (r["started"] + r["deadline"] + 100 - ms()) / 1000))
        with closing(client(base, key)) as c:
            idle(c)
        recovery = cli(
            base / "phase.sqlite",
            "phase-recover",
            "--backend",
            key,
            "--allow-loopback",
            env=prepared(base, key),
        )
        save(base / "controls" / f"recovery-{i}.json", recovery)
        require(recovery["closed"] == 1, "failed recovery")


def study(base, parent):
    with ThreadPoolExecutor(max_workers=4) as pool:
        checks = list(pool.map(lambda key: preflight(base, parent, key), PROFILES))
        renders = {
            stage: rep for reports, _ in checks for stage, rep in reports.items()
        }
        for block in "KAHM":
            require(
                len({renders[k]["token_sha256"] for k in cohort(block)}) == 1,
                "different opening tokens",
            )
        require(
            all(t == checks[0][1] for _, t in checks), "incompatible native markers"
        )
        for prefix in "KAHM":
            arms = cohort(prefix)
            state = meter(base)
            ok = opening_cost(state, len(arms))
            if prefix == "M":
                ok = ok and all(
                    read(research_db(base, x).with_suffix(".audit"))["calls"] > 0
                    for x in cohort("A") + cohort("H")
                )
            save(
                base / "controls" / f"gate-{prefix}.json",
                dict(at=ms(), meter=state, allow=ok),
            )
            if not ok:
                print("stop before", prefix, state, flush=True)
                return
            done = [pool.submit(execute, base, k) for k in arms]
            wait(done)
            recover(base)
            for f in done:
                f.result()
            reports = list(pool.map(lambda k: audit(base, parent, k), arms))
            if prefix == "K":
                good = {
                    ARMS[r["stage"]]["backend"][:-1] for r in reports if r["receipt"]
                }
                require(
                    good == {"stock", "swift"}
                    and all(r["calls"] == 2 for r in reports),
                    "qualification failed",
                )
            print("stage complete", prefix, meter(base)["charged"], flush=True)


def run(base, parent):
    require(
        MANIFEST == PLAN
        and not base.is_symlink()
        and not base.stat().st_mode & 0o077
        and not any(
            (base / f).exists()
            for f in ("phase.sqlite", "delivery.sqlite", "seal.json")
        ),
        "fresh protected series and pinned archive only",
    )
    require(
        lock(base) == read(base / "planned/lock.json")
        and digest((Path(os.environ["COLLEGIUM_ROOT"]) / "dist/worker.js").read_bytes())
        == lock_worker()
        and digest((base / "source.sqlite").read_bytes())
        == digest((parent / "research/inkling-w660047.sqlite").read_bytes()),
        "deployment drift",
    )
    check_identity(base)
    ready = set()
    guard = threading.Lock()

    def worker(key):
        with guard:
            ready.add(key)
            if len(ready) != 4:
                return
        stop = threading.Event()
        observer = threading.Thread(target=watch, args=(base, stop), daemon=True)
        observer.start()
        try:
            study(base, parent)
        except Exception:
            (base / "controls/error").write_text(traceback.format_exc())
            raise
        finally:
            stop.set()
            observer.join(timeout=15)

    db = base / "phase.sqlite"
    cli(db, "phase-init", "--screen", PLAN_PATH)
    try:
        launch(
            base,
            "comparison",
            list(PROFILES),
            meter(base),
            worker,
            ledger=rows,
            current=meter,
        )
    finally:
        state = meter(base)
        if not state["pending"] and not state["active"]:
            save(base / "seal.json", cli(db, "phase-seal"))
    end = read(base / "loads/comparison/end.json")
    require(
        all(end["results"].values())
        and not end["inspection"]
        and read(base / "seal.json")["wall_ms"] <= WALL,
        "inspect campaign",
    )


def lock_worker():
    return "724c669e932109f80265785c9a153b4d7ddf92ae1591474ff1ef11335a78aa0d"


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "identity", "run"))
    parser.add_argument("base", type=Path)
    parser.add_argument("parent", type=Path)
    parser.add_argument("--authorize-local-generation", action="store_true")
    args = parser.parse_args()
    if args.action == "run" and not args.authorize_local_generation:
        parser.error("explicit authorization required")
    if args.action == "identity":
        identity(args.base.resolve())
    else:
        {"prepare": prepare, "run": run}[args.action](
            args.base.resolve(), args.parent.resolve()
        )
