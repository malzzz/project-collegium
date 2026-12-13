"""Operator-only local Mac cohorts. Offline prepare has no SSH or generation."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
from pathlib import Path
import argparse
import json
import os
import subprocess as sp
import time
import traceback

from panel import ROOT, DEPLOY, PROFILES, PIN, WORLDS, optional, definition, order
from conduct import inspect, idle, ms, status, subject, run, preflight
from controls import save, cli, require, compact, digest
from evidence import data, initial

SSH = [
    "ssh",
    "-T",
    "-oBatchMode=yes",
    "-oConnectTimeout=10",
    "-oServerAliveInterval=15",
    "-oServerAliveCountMax=3",
]
HOST = "malzzz@macpro"
BASE = ROOT / "runs/screen"


def prepare(base):
    for name in ("transport", "controls", "research", "loads", "planned", "renders"):
        (base / name).mkdir()
    hashes = set()
    for key in PROFILES:
        for w in (None, *WORLDS):
            d = definition(key, w)
            db = base / "planned" / (d["name"] + ".sqlite")
            save(db.with_suffix(".json"), d)
            cli(db, "create", db.with_suffix(".json"))
            preview = json.loads(cli(db, "preview")[0]["body"])
            require(
                str(d["seed"]) not in compact(preview) if w else True, "world disclosed"
            )
            if w:
                hashes.add(initial(preview))
                if w == WORLDS[0]:
                    save(base / "planned" / (key + ".json"), preview)
    require(len(hashes) == 1, "unmatched initial payloads")
    info = dict(
        opening=hashes.pop(),
        pin=PIN,
        binary=digest(Path(os.environ["COLLEGIUM_BIN"]).read_bytes()),
        worker=digest((ROOT / "dist/worker.js").read_bytes()),
        source=sp.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    )
    save(base / "planned/lock.json", info)
    print(compact(info))


def command(remote, script, **opts):
    return sp.run(
        SSH + [HOST, f"cd {remote} && " + script], check=True, timeout=60, **opts
    )


def verified_turns(db):
    """Require a verified quiescent endpoint even when the operator was interrupted."""
    if not db.exists():
        return None
    record = cli(db, "verify")
    summary = record["summary"]
    require(
        not summary["pending"]
        and summary["status"] not in ("running", "suspended", "created"),
        "not a terminal arm",
    )
    audit = db.with_suffix(".audit")
    if not audit.exists():
        # Keep the endpoint in the record. Missing disclosure or receipt
        # verification must still block promotion to an optional world.
        return summary["turns"] if summary["turns"] < 16 else None
    saved = json.loads(audit.read_text())
    require(
        saved["head"] == record["hash"] and saved["turns"] == summary["turns"],
        "endpoint summary drift",
    )
    return summary["turns"]


def eligible(base):
    used = {}
    done = {}
    for k in PROFILES:
        if (base / "controls" / (k + ".pass")).exists():
            rows = data(base, k).values()
            used[k] = dict(
                output=sum(
                    r["completion"] if r["completion"] is not None else r["maximum"]
                    for r in rows
                ),
                ms=sum(
                    max(r["ended"] - r["started"], 1)
                    if r["completion"] is not None
                    else r["deadline"]
                    for r in rows
                ),
            )
            for w in WORLDS[:2]:
                done[k, w] = verified_turns(base / "research" / f"{k}-w{w}.sqlite")
    s = status(base)
    decision = dict(
        allow=optional(s, used, done),
        usage=used,
        finished={f"{k}-{w}": v for (k, w), v in done.items()},
        ledger=s,
    )
    save(base / "controls/gate.json", decision)
    print(compact(decision))


def stop(remote, prefix, key):
    # Only the process whose pinned executable, alias, cwd and private socket agree.
    code = f"""
import os,signal,subprocess,time
from pathlib import Path
f=Path('{prefix}.pid')
if f.exists():
    pid=int(f.read_text())
    def ps():
        return subprocess.run(['ps','-ww','-p',str(pid),'-o','command='],text=True,capture_output=True).stdout.strip()
    cmd=ps()
    if cmd:
        if not cmd.startswith('/Users/malzzz/macpro-llama/v1.1.1-tosh/build/bin/llama-server ') or ' --alias {PROFILES[key]["alias"]} ' not in cmd or ' --host {remote}/{prefix}.sock ' not in cmd or os.getcwd()!='{remote}':raise RuntimeError('refusing unverified process')
        os.kill(pid,signal.SIGINT)
        for _ in range(120):
            if not ps():break
            time.sleep(.2)
        else:raise RuntimeError('shutdown pending')
"""
    command(remote, "/usr/bin/python3 -", input=code, text=True)


def missing_pair(base, key):
    """Only a never-started second world, after an interrupted first world."""
    first, second = order(key)
    previous = base / "research" / f"{key}-w{first}.sqlite"
    require(
        json.loads((base / "controls" / (key + ".pass")).read_text())["pin"] == PIN
        and previous.is_file(),
        "no qualified first arm",
    )
    require(
        json.loads(previous.with_suffix(".timing").read_text())["verification"]
        == cli(previous, "verify"),
        "first arm unclear",
    )
    all_rows = list(data(base, key).values())
    require(
        any(r["source"] == f"w{first}" and r["status"] == "lost" for r in all_rows)
        and all(r["ended"] and r["source"] != f"w{second}" for r in all_rows)
        and not (base / "research" / f"{key}-w{second}.sqlite").exists(),
        "no unstarted match after recovery",
    )
    return second


def cohort(base, n, additional, match=None):
    keys = [k for k, p in PROFILES.items() if p["group"] == n]
    if match:
        keys = [match]
        world = missing_pair(base, match)
    if additional:
        gate = json.loads((base / "controls/gate.json").read_text())
        require(gate["allow"], "held-out panel not affordable")
        keys = [k for k in keys if k in gate["usage"]]
    if not keys:
        return
    s = status(base)
    require(
        s["active"] == s["pending"] == 0 and s["wall_ms"] + 360000 < s["wall_limit_ms"],
        "campaign unavailable",
    )
    label = ("held" if additional else "primary") + str(n)
    if match:
        label = "paired-" + match

    def task(k):
        if match:
            second = preflight(base, k)
            first = json.loads((base / "controls" / (k + "-preview.json")).read_text())
            require(
                second["opening"]["token_sha256"] == first["opening"]["token_sha256"],
                "renderer changed on reload",
            )
            save(base / "loads" / label / (k + ".preflight"), second)
            run(base, k, world, solo=True)
        else:
            subject(base, k, additional)

    launch(base, label, keys, s, task)


def launch(base, label, keys, s, task, *, ledger=data, current=status):
    """Shared private load, supervised socket and verified release. No scheduling policy."""
    folder = base / "loads" / label
    folder.mkdir()
    remote = f"/Users/malzzz/collegium-c0-screen-{label}-{ms()}"
    save(folder / "plan.json", dict(remote=remote, at=ms(), keys=keys))
    sp.run(
        SSH
        + [
            HOST,
            "umask 077; ! pgrep -x llama-server >/dev/null && mkdir -m700 " + remote,
        ],
        check=True,
        timeout=20,
    )
    sp.run(
        [
            "scp",
            "-q",
            "-oBatchMode=yes",
            DEPLOY / "worker.py",
            DEPLOY / "manifest.json",
            DEPLOY.parent / "sample.py",
            HOST + ":" + remote + "/",
        ],
        check=True,
        timeout=30,
    )
    forwards = []
    for k in keys:
        path = base / "transport" / (k + ".sock")
        require(not os.path.lexists(path), "socket occupied")
        forwards += ["-L", f"{path}:{remote}/mac{PROFILES[k]['gpu_index']}.sock"]
    launched = {}
    results = {}

    def runner(k):
        start = ms()
        server = launched[k]
        for _ in range(180):
            if server.poll() is not None:
                raise RuntimeError(f"load failed: {k}")
            try:
                with closing(inspect(base, k)) as c:
                    if c.get("/health").get("status") == "ok":
                        save(
                            folder / (k + ".ready"),
                            dict(at=ms(), ms=ms() - start, counters=idle(c)),
                        )
                        break
            except (OSError, ValueError):
                time.sleep(1)
        else:
            raise RuntimeError(f"no matching healthy model: {k}")
        print("ready", k, ms() - start, flush=True)
        task(k)
        return True

    with (folder / "transport.log").open("wb") as stderr:
        tunnel = sp.Popen(
            SSH + ["-N", "-oExitOnForwardFailure=yes", *forwards, HOST],
            stderr=stderr,
            stdin=sp.DEVNULL,
        )
        sample = None
        try:
            for _ in range(50):
                require(tunnel.poll() is None, "transport exited")
                if all((base / "transport" / (k + ".sock")).is_socket() for k in keys):
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError("transport unavailable")
            for k in keys:
                with (folder / (k + ".launcher")).open("wb") as log:
                    launched[k] = sp.Popen(
                        SSH
                        + [
                            HOST,
                            f"cd {remote} && exec /usr/bin/python3 worker.py {k} {int((s['wall_limit_ms'] - s['wall_ms']) / 1000) - 30}",
                        ],
                        stdout=log,
                        stderr=log,
                        stdin=sp.DEVNULL,
                    )
            time.sleep(2)
            with (folder / "resources.jsonl").open("wb") as out:
                sample = sp.Popen(
                    SSH
                    + [HOST, f"cd {remote} && exec /usr/bin/python3 sample.py 1080"],
                    stdout=out,
                    stderr=stderr,
                    stdin=sp.DEVNULL,
                )
            with ThreadPoolExecutor(max_workers=len(keys)) as pool:
                jobs = {pool.submit(runner, k): k for k in keys}
                for job in as_completed(jobs):
                    k = jobs[job]
                    try:
                        results[k] = job.result()
                    except Exception:
                        results[k] = False
                        (folder / (k + ".failure")).write_text(traceback.format_exc())
                        print("inspect", label, k, flush=True)
        finally:
            failures = []
            for k, server in launched.items():
                prefix = f"mac{PROFILES[k]['gpu_index']}"
                try:
                    if server.poll() is None:
                        try:
                            with closing(inspect(base, k)) as c:
                                save(
                                    folder / (k + ".final"),
                                    dict(at=ms(), counters=idle(c)),
                                )
                        except (OSError, ValueError):
                            # A load failure can lack a usable HTTP endpoint.
                            if any(not r["ended"] for r in ledger(base, k).values()):
                                raise
                        stop(remote, prefix, k)
                    server.wait(timeout=30)
                    with (folder / (k + ".log.gz")).open("xb") as log:
                        command(remote, f"gzip -c {prefix}.log", stdout=log)
                except Exception:
                    failures.append(k)
                    (folder / (k + ".shutdown-error")).write_text(
                        traceback.format_exc()
                    )
            if sample and sample.poll() is None:
                sample.terminate()
                sample.wait(timeout=10)
            tunnel.terminate()
            tunnel.wait(timeout=10)
            for key in keys:
                path = base / "transport" / (key + ".sock")
                if path.is_socket():
                    path.unlink()
            save(
                folder / "end.json", dict(at=ms(), results=results, inspection=failures)
            )
            require(not failures, f"cleanup needs inspection {failures}")
    print("released", label, results, compact(current(base)), flush=True)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "action",
        choices=(
            "prepare",
            "start",
            "primary1",
            "primary2",
            "gate",
            "held1",
            "held2",
            "pair",
        ),
    )
    p.add_argument("--authorize-local-generation", action="store_true")
    p.add_argument("--model", choices=PROFILES)
    args = p.parse_args()
    base = BASE
    require(
        base.is_dir() and not base.is_symlink() and not base.stat().st_mode & 0o077,
        "private directory required",
    )
    if args.action == "prepare":
        prepare(base)
        return
    require(args.authorize_local_generation, "opt-in only")
    lock = json.loads((base / "planned/lock.json").read_text())
    require(
        PIN == lock["pin"]
        and digest(Path(os.environ["COLLEGIUM_BIN"]).read_bytes()) == lock["binary"]
        and digest((ROOT / "dist/worker.js").read_bytes()) == lock["worker"],
        "unmatched runtime",
    )
    if args.action == "start":
        print(
            compact(
                cli(
                    base / "phase.sqlite",
                    "phase-init",
                    DEPLOY / "manifest.json",
                    "--screen",
                )
            ),
            flush=True,
        )
    elif args.action == "pair":
        require(args.model, "model required")
        cohort(base, PROFILES[args.model]["group"], False, args.model)
    elif args.action == "gate":
        eligible(base)
    else:
        cohort(base, int(args.action[-1]), args.action.startswith("held"))


if __name__ == "__main__":
    main()
