"""II-C.0-E.1. Only 'run --authorize-local-generation' can open an inference session."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess as sp
import threading
import time

from panel import DEPLOY, MANIFEST, ROOT
from controls import Inspect, cli, compact, digest, require, save
from conduct import idle, prepared, ms
from diagnostics import events, recoverable, truth
from history_audit import check_prompt, collect, content, load, verify
from operator_run import command, launch, HOST, SSH
from reconstruct import check_history

PLAN_PATH = DEPLOY / "inkling-budget.json"
PLAN = json.loads(PLAN_PATH.read_text())
PIN = digest(compact(PLAN))
OLD = json.loads((DEPLOY / "inkling-iq4.json").read_text())
PARENT = PLAN["parent"]
PROFILE = PLAN["profiles"]["inkling"]
ARMS = ("B0", "B1", "B1-R", "B0-R")
KEYS = "temperature top_p top_k min_p presence_penalty repeat_penalty seed".split()
DURATION = PROFILE["deadline_ms"]


def rows(base, key="inkling", parent=False):
    file = base / "phase.sqlite"
    require(key == "inkling" and file.is_file(), "missing ledger")
    if parent:
        require(not Path(str(file) + "-wal").exists(), "need a sealed snapshot")
    uri = file.resolve().as_uri() + ("?immutable=1" if parent else "?mode=ro")
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        require(
            db.execute("pragma user_version").fetchone()[0] == (4 if parent else 5)
            and digest(db.execute("select manifest from deployment").fetchone()[0])
            == (PARENT["manifest_sha256"] if parent else PIN),
            "ledger identity",
        )
        if parent:
            require(
                db.execute("select count(*) from closure").fetchone()[0] == 1
                and db.execute("select max(id) from entries").fetchone()[0] == 24,
                "open or changed parent",
            )
        sql = (
            "SELECT * FROM entries "
            + ("WHERE id BETWEEN 4 AND 8 " if parent else "")
            + "ORDER BY id"
        )
        return {r["id"]: dict(r) for r in db.execute(sql)}


def original(base, parent):
    import paths

    source = base / "source.sqlite"
    hist = events(source)
    old = rows(parent, parent=True)
    require(
        len(hist) == 187
        and hist[-1]["hash"]
        == "2d02406ffae77680114308b5d5cdb517c7ce39544bc0983a75f479fcefee32de",
        "original head",
    )
    require(
        hist[140]["hash"] == PARENT["head"]
        and hist[140]["data"]["digest"] == PARENT["state"]
        and hist[140]["data"]["quiescent"],
        "source cut",
    )
    check_history(hist, old, manifest=OLD)
    cut = cli(base / "exact.sqlite", "inspect", "state")
    require(events(base / "exact.sqlite")[:141] == hist[:141], "parent mismatch")
    agent = cut["agents"]["r0"]
    tr = {
        k: v["content"]
        for k, v in cut["artifacts"].items()
        if v["name"] == "trajectory"
    }
    words = tuple(sorted((r["word"], r["bits"]) for r in tr.values()))
    require(
        len(tr) == len(set(w for w, _ in words)) == 17
        and len(recoverable(tr, True)) == 16
        and paths.pair_count(words) == 1
        and all(
            len(v) == 1 for v in paths.examine(tr.values(), truth(660047)).values()
        ),
        "certificate mismatch",
    )
    require(
        agent["turns"] == cut["requests"] == 3
        and agent["failures"] == 0
        and not any([cut["pending"], cut["claims"], cut["memories"], agent["journal"]])
        and len(agent["receipts"]) == 16
        and sum(old[i]["completion"] for i in (4, 5, 6)) == 4987,
        "changed starting state",
    )
    exposure = []
    for i, row in old.items():
        rendered = load(parent / "renders" / f"{i}.json.gz")
        audit = verify(row, rendered, profiles=OLD["profiles"])
        require(
            not any(n for k, n in audit.items() if k.endswith("_missing")),
            "parent render",
        )
        body = json.loads(row["body"])
        receipts = json.loads(content(body["messages"][-1]))["receipts"]
        require(
            json.loads(content(body["messages"][-1]))["round"] == i - 4, "round drift"
        )
        require(
            [x["tool"] for x in receipts]
            == {4: [], 5: ["trajectory"], 6: ["compute"]}.get(i, ["trajectory"] * 16)
            and all(x["ok"] for x in receipts),
            "receipt order",
        )
        if i >= 7:
            require(
                receipts == agent["receipts"]
                and (i == 8 or audit["token_sha256"] == PARENT["opening_tokens_sha256"])
                and row["completion"] == 4096
                and json.loads(row["metrics"])["finish"] == "length",
                "historical cutoff",
            )
        exposure.append(
            dict(
                entry=i,
                input=row["prompt"],
                output=row["completion"],
                latest_receipts=len(receipts),
                reasoning_blocks=audit.get("reasoning", 0),
                trajectory=sum(x["tool"] == "trajectory" for x in receipts),
                computation=sum(x["tool"] == "compute" for x in receipts),
            )
        )
    return dict(
        **PARENT,
        parent_head=hist[-1]["hash"],
        verified_entries=exposure,
        unique_measurements=len(words),
        identifiable=16,
        compatible_pairs=1,
        supported=0,
        pending_receipts=16,
        spent=agent["wallet"]["spent"],
    )


def prepare(base, parent):
    require(not base.exists(), "new directory required")
    base.mkdir(mode=0o700)
    for name in ("research", "controls", "transport", "loads", "renders", "planned"):
        (base / name).mkdir()
    db = parent / "research" / "inkling-w660047.sqlite"
    require(not Path(str(db) + "-wal").exists(), "parent WAL")
    src = base / "source.sqlite"
    shutil.copyfile(db, src)
    cli(src, "branch", base / "exact.sqlite", "--at", 141)
    boundary = original(base, parent)
    save(base / "boundary.json", boundary)
    old = rows(parent, parent=True)
    target = json.loads(old[7]["body"])
    original_state = cli(base / "exact.sqlite", "inspect", "state")
    for key in ARMS:
        spec = PLAN["openings"][key]
        test = base / "research" / (key + ".sqlite")
        cli(src, "branch", test, "--at", 141, "--stage", key)
        state = cli(test, "inspect", "state")
        require(events(test)[:141] == events(src)[:141], "prefix drift")
        cfg = state.pop("config")
        require(
            state == {k: v for k, v in original_state.items() if k != "config"},
            "state drift",
        )
        save(test.with_suffix(".json"), cfg)
        # Exercise both segments through the independent grant and history audit.
        check_history(events(test), old, manifest=OLD, continuation=(cfg, PLAN))
        raw = cli(test, "preview")[0]["body"]
        require(
            digest(raw) == spec["sha256"]
            and json.loads(raw)
            == dict(
                target,
                cache_prompt=False,
                max_tokens=spec["maximum"],
                seed=spec["seed"],
            ),
            "opening does not match historical request",
        )
        (base / "planned" / key).write_text(raw)
    save(
        base / "planned/lock.json",
        dict(
            manifest=PIN,
            worker=digest((ROOT / "dist/worker.js").read_bytes()),
            binary=digest(Path(os.environ["COLLEGIUM_BIN"]).read_bytes()),
            original=digest(db.read_bytes()),
        ),
    )
    print("verified cut", boundary["head"], "and four cold Pi previews", flush=True)


def status(base):
    s = cli(base / "phase.sqlite", "phase-status")
    require(
        s["series"] == PLAN["series"]
        and s["manifest_sha256"] == PIN
        and not s["closed"]
        and not s["overspent_attempts"],
        "wrong or closed series",
    )
    return s


def affordable(s):
    # Reserve headroom for both singletons before deciding to start either.
    return (
        not any(
            s[k]
            for k in ("pending", "active", "unknown", "overspent_attempts", "closed")
        )
        and s["wall_ms"] + 2 * DURATION + 120000 <= s["wall_limit_ms"]
        and all(
            used + extra <= cap
            for used, extra, cap in zip(
                s["charged"],
                [2, 2 * 10682, 12288, 2 * DURATION],
                s["limits"],
                strict=True,
            )
        )
    )


def inspect(base):
    return Inspect(base, "inkling", profiles=PLAN["profiles"])


def same_sampler(actual, expected):
    # llama.cpp stores top_p as a float. Compare its exact binary32 value.
    return all(
        (
            struct.pack("!f", actual[k]) == struct.pack("!f", v)
            if k == "top_p"
            else actual[k] == v
        )
        for k, v in expected.items()
    )


def preflight(base, parent):
    remote = json.loads((base / "loads/budget/plan.json").read_text())["remote"]
    # Fixed paths and a numeric device index only. Never capture the remote environment.
    check = command(
        remote,
        """pid=$(cat mac3.pid) && ps eww -p "$pid" -o command= | grep -q 'GGML_METAL_DEVICE_INDEX=3' &&
        grep -q 'offloaded 49/49 layers' mac3.log &&
        grep -q 'MTL0_Private model buffer size = 16330.58 MiB' mac3.log &&
        grep -q 'K (q8_0).*V (q8_0)' mac3.log && echo placed""",
        capture_output=True,
        text=True,
    )
    require(check.stdout.strip() == "placed", "wrong placement")
    old = load(parent / "renders/7.json.gz")
    with closing(inspect(base)) as c:
        before = idle(c)
        require(before["tokens_predicted_total"] == 0, "busy")
        params = c.props["default_generation_settings"]["params"]
        require(
            same_sampler(params, {k: PROFILE["server_defaults"][k] for k in KEYS[:-1]}),
            "default sampler",
        )
        marker_ids = {}
        for label in (
            "message_model",
            "content_thinking",
            "content_text",
            "content_invoke_tool_json",
            "end_message",
        ):
            marker_ids[label] = c.tokenize("<|" + label + "|>")
            require(len(marker_ids[label]) == 1, "unrecognized native marker")
        results = {}
        for key in ARMS:
            raw = (base / "planned" / key).read_text()
            require(digest(raw) == PLAN["openings"][key]["sha256"], "plan drift")
            prompt, details = c.render(raw)
            markers = check_prompt(json.loads(raw), prompt, inkling=True)
            require(
                prompt == old["prompt"]
                and c.tokenize(prompt) == old["tokens"]
                and details["tokens"] == 10682
                and "Thinking effort level: 0.9" in prompt
                and not any(n for k, n in markers.items() if k.endswith("_missing")),
                "render or native effort drift",
            )
            results[key] = dict(**details, body_sha256=digest(raw), history=markers)
        require(before == idle(c), "non-generating preflight changed counters")
    save(
        base / "controls/preflight.json",
        dict(
            openings=results,
            markers=marker_ids,
            gpu_index=3,
            metal_weights_mib=16330.58,
            effort=0.9,
        ),
    )
    print("four identical renders and token sequences; GPU 3 verified", flush=True)


def watch(base, stop):
    # This thread only samples a numeric allowlist from the private active slot.
    while not stop.wait(0.75):
        try:
            with closing(
                sqlite3.connect((base / "phase.sqlite").as_uri() + "?mode=ro", uri=True)
            ) as db:
                pending = db.execute(
                    "select id from entries where ended is null"
                ).fetchall()
            if len(pending) != 1:
                continue
            entry = pending[0][0]
            path = base / "controls" / f"slot-{entry}.json"
            if path.exists():
                continue
            with closing(inspect(base)) as c:
                slot = c.get("/slots")[0]
            if slot["is_processing"] and rows(base)[entry]["ended"] is None:
                save(
                    path,
                    dict(
                        entry=entry,
                        task=slot["id_task"],
                        params={k: slot["params"][k] for k in (*KEYS, "n_predict")},
                    ),
                )
        except (OSError, ValueError, sqlite3.Error):
            continue


def audit_arm(base, parent, key):
    db = base / "research" / (key + ".sqlite")
    new = {i: r for i, r in rows(base).items() if r["source"] == key}
    cfg = json.loads(db.with_suffix(".json").read_text())
    require(cfg == cli(db, "inspect", "config"), "subject config drift")
    counters, _ = check_history(
        events(db),
        {**rows(parent, parent=True), **new},
        manifest=OLD,
        continuation=(cfg, PLAN),
    )
    require(
        not counters["omitted_turns"] and not counters["different_system_from_initial"],
        "history drift",
    )
    for i, row in new.items():
        raw = json.loads(row["body"])
        slot = json.loads((base / "controls" / f"slot-{i}.json").read_text())
        require(
            same_sampler(
                slot["params"],
                dict({k: raw[k] for k in KEYS}, n_predict=raw["max_tokens"]),
            ),
            "active slot differs",
        )
        audit = verify(
            row, load(base / "renders" / f"{i}.json.gz"), profiles=PLAN["profiles"]
        )
        require(
            not any(n for k, n in audit.items() if k.endswith("_missing")),
            "render omission",
        )
        if row["ticket"] == "q4":
            require(
                row["digest"] == PLAN["openings"][key]["sha256"]
                and audit["token_sha256"] == PARENT["opening_tokens_sha256"]
                and json.loads(row["metrics"])["timings"]["cache_n"] == 0,
                "cold opening drift",
            )
    return counters


def opportunity(base, parent, key):
    db = base / "research" / (key + ".sqlite")
    for n in range(1, 5):
        was_complete = cli(db, "evaluate")["assessment"]["complete"]
        print("admit", key, n, ms(), flush=True)
        result = cli(
            db,
            "run",
            "--rounds",
            1,
            "--allow-loopback",
            "--phase",
            base / "phase.sqlite",
            env=prepared(base, "inkling"),
        )
        verified = cli(db, "verify")
        require(
            verified["summary"] == result and not result["pending"],
            "unverified settlement",
        )
        with closing(inspect(base)) as c:
            idle(c)
        pending = [r for r in rows(base).values() if r["ended"] is None]
        if pending:
            require(len(pending) == 1, "pending grants")
            time.sleep(max(0, (pending[0]["started"] + DURATION + 100 - ms()) / 1000))
            cli(
                base / "phase.sqlite",
                "phase-recover",
                "--backend",
                "inkling",
                "--allow-loopback",
                env=prepared(base, "inkling"),
            )
            raise ValueError("interrupted request, retained charge")
        collect(base, "inkling", 0, profiles=PLAN["profiles"])
        metrics = audit_arm(base, parent, key)
        grade = cli(db, "evaluate")["assessment"]
        save(
            base / "controls" / f"{key}-{n}.json",
            dict(
                at=ms(),
                summary=result,
                head=verified["hash"],
                history=dict(metrics),
                supported=grade["supported"],
                post_coverage=was_complete,
            ),
        )
        print(
            key,
            result["status"],
            "new turns",
            result["turns"] - 3,
            "calls",
            result["requests"] - 3,
            "supported",
            grade["supported"],
            "charged",
            status(base)["charged"],
            flush=True,
        )
        if was_complete or result["status"] != "suspended" or key.endswith("-R"):
            break
    return result["status"]


def study(base, parent):
    preflight(base, parent)
    stop = threading.Event()
    observer = threading.Thread(target=watch, args=(base, stop), daemon=True)
    observer.start()
    try:
        primary = {k: opportunity(base, parent, k) for k in ARMS[:2]}
        s = status(base)
        allow = affordable(s) and all(
            v not in ("overrun", "exhausted") for v in primary.values()
        )
        save(
            base / "controls/gate.json",
            dict(allow=allow, primary=primary, at=ms(), meter=s),
        )
        if allow:
            for k in ARMS[2:]:
                opportunity(base, parent, k)
    finally:
        stop.set()
        observer.join(timeout=10)


def run(base, parent):
    require(
        MANIFEST == PLAN
        and not (base / "phase.sqlite").exists()
        and not (base / "delivery.sqlite").exists()
        and not base.is_symlink()
        and base.stat().st_mode & 0o077 == 0,
        "fresh private campaign and pinned archive required",
    )
    locked = json.loads((base / "planned/lock.json").read_text())
    require(
        locked["worker"]
        == digest((Path(os.environ["COLLEGIUM_ROOT"]) / "dist/worker.js").read_bytes())
        and locked["binary"] == digest(Path(os.environ["COLLEGIUM_BIN"]).read_bytes())
        and locked["original"] == digest((base / "source.sqlite").read_bytes()),
        "execution lock drift",
    )
    for key in ARMS:
        require(
            cli(base / "research" / f"{key}.sqlite", "verify")["verified"] == 144,
            "changed branch",
        )
    machine = json.loads((base / "controls/identity.json").read_text())
    require(
        machine["digests"]
        == [
            PROFILE["engine_revision"],
            PROFILE["server_sha256"],
            PROFILE["shards"][0]["sha256"],
        ]
        and 0 <= ms() - machine["at"] <= 900000,
        "missing or stale machine inspection",
    )
    cli(base / "phase.sqlite", "phase-init", "--screen", PLAN_PATH)
    launch(
        base,
        "budget",
        ["inkling"],
        status(base),
        lambda _: study(base, parent),
        ledger=rows,
        current=status,
    )
    end = json.loads((base / "loads/budget/end.json").read_text())
    require(
        end["results"] == {"inkling": True} and not end["inspection"],
        "inspect campaign failure",
    )
    save(base / "seal.json", cli(base / "phase.sqlite", "phase-seal"))


def identity(base):
    info = sp.check_output(
        SSH
        + [
            HOST,
            """set -e; ! pgrep -x llama-server >/dev/null || exit 1
        cd /Users/malzzz/macpro-llama/v1.1.1-tosh
        git -C llama.cpp rev-parse HEAD
        shasum -a 256 build/bin/llama-server /Users/malzzz/models/Inkling-2-Mini-IQ4_NL.gguf""",
        ],
        text=True,
        timeout=240,
    ).splitlines()
    require(
        [s.split()[0] for s in info]
        == [
            PROFILE["engine_revision"],
            PROFILE["server_sha256"],
            PROFILE["shards"][0]["sha256"],
        ],
        "wrong build or checkpoint",
    )
    save(
        base / "controls/identity.json",
        dict(at=ms(), digests=[s.split()[0] for s in info]),
    )


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare", "identity", "run"))
    p.add_argument("base", type=Path)
    p.add_argument("parent", type=Path)
    p.add_argument("--authorize-local-generation", action="store_true")
    a = p.parse_args()
    if a.action == "run" and not a.authorize_local_generation:
        p.error("explicit local-generation authorization required")
    if a.action == "identity":
        identity(a.base.resolve())
    elif a.action == "prepare":
        prepare(a.base.resolve(), a.parent.resolve())
    else:
        run(a.base.resolve(), a.parent.resolve())
