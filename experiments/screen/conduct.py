"""One authorized operator per stable worker. All generations go through the Rust v4 meter."""

from contextlib import closing
import json
import os
import time

from panel import PIN, PROFILES, definition, order
from controls import Inspect, cli, require, save, compact, request
from evidence import data, initial, history, audit_render, receipt
from history_audit import collect, check_prompt


def ms():
    return time.time_ns() // 1_000_000


def status(base):
    require(
        base.name == "screen" and not (base / "phase.sqlite").is_symlink(),
        "unexpected evidence directory",
    )
    result = cli(base / "phase.sqlite", "phase-status")
    require(
        result["series"] == "II-C.0-E"
        and result["manifest_sha256"] == PIN
        and not result["overspent_attempts"]
        and not result["closed"],
        "wrong or closed ledger",
    )
    return result


def prepared(base, key):
    return dict(
        PATH=os.environ["PATH"],
        COLLEGIUM_ROOT=os.environ["COLLEGIUM_ROOT"],
        COLLEGIUM_SOCKET=str(base / "transport" / (key + ".sock")),
    )


def inspect(base, key):
    return Inspect(base, key, profiles=PROFILES)


def idle(c):
    counters = c.counters()
    require(
        counters["requests_processing"] == counters["requests_deferred"] == 0
        and all(not x["is_processing"] for x in c.get("/slots")),
        "busy slot",
    )
    return counters


def preflight(base, key):
    """Test the actual first scientific body plus a detached historical tool receipt."""
    raw = json.loads((base / "planned" / (key + ".json")).read_text())
    with closing(inspect(base, key)) as c:
        before = idle(c)
        cold, report = c.render(raw)
        if key == "inkling" and c.m["server_defaults"]["top_k"] == 0:
            fields = (
                "temperature",
                "top_p",
                "top_k",
                "min_p",
                "presence_penalty",
                "repeat_penalty",
            )
            params = c.props["default_generation_settings"]["params"]
            actual = {k: params[k] for k in fields}
            require(
                actual
                == {k: raw[k] for k in fields}
                == {k: c.m["server_defaults"][k] for k in fields},
                "sampler drift",
            )
            report["server_sampler"] = actual
        require(
            report["tokens"] + 4096 <= c.m["slot_tokens"]
            and all(k["function"]["name"] in cold for k in raw["tools"]),
            "schema or context mismatch",
        )
        report.update(
            wire=initial(raw), model=c.props["model_alias"], context=c.m["slot_tokens"]
        )
        raw["messages"] += [
            dict(
                role="assistant",
                content="Text718",
                reasoning_content="Thought192",
                tool_calls=[
                    dict(
                        type="function",
                        id="c42",
                        function=dict(
                            name="trajectory", arguments=compact({"word": "ABBAT"})
                        ),
                    )
                ],
            ),
            dict(role="tool", tool_call_id="c42", content="Staged977"),
            dict(role="user", content="Receipt309"),
        ]
        text, summary = c.render(raw)
        checks = check_prompt(raw, text, inkling=key == "inkling")
        require(
            not any(n for k, n in checks.items() if k.endswith("_missing"))
            and checks.get("argument") == 1
            and checks.get("reasoning") == 1,
            "template discarded a historical item",
        )
        if key == "inkling":
            require("Thinking effort level: 0.9" in text, "native high unavailable")
        require(before == idle(c), "generations during inspection")
    return dict(opening=report, marker=summary, history=checks, counters=before)


def cutoff(base, key, repair=False):
    b = request(
        "Give the first 25 positive squares and show how you checked them.",
        effort="high",
        budget=1536,
        maximum=8,
    )
    b.update(model=PROFILES[key]["alias"], cache_prompt=False)
    if key == "inkling":
        sampler = PROFILES[key]["server_defaults"]
        b.update(top_k=sampler["top_k"], top_p=sampler["top_p"])
        b.pop("reasoning_budget_tokens")
        b["chat_template_kwargs"] = dict(reasoning_effort="high")
    if repair:
        b["messages"][0]["content"] = (
            "Count in words from one through one hundred, without abbreviations."
        )
    name = key + "-cut" + ("-repair" if repair else "")
    f = base / "controls" / (name + ".json")
    save(f, [dict(label=name, body=compact(b))])
    result = cli(
        base / "phase.sqlite",
        "provider-probe",
        f,
        "--backend",
        key,
        "--allow-loopback",
        env=prepared(base, key),
    )
    save(f.with_suffix(".result"), result)
    record = list(data(base, key).values())[-1]
    require(
        record["ticket"] == name and record["completion"] is not None,
        "unmeasured cutoff",
    )
    collect(base, key, 0, profiles=PROFILES)
    audit_render(base, record)
    return (
        record["completion"] == 8
        and json.loads(record["metrics"])["finish"] == "length"
    )


def run(base, key, world=None, *, repair=False, solo=False):
    d = definition(key, world, repair=repair)
    name = d["name"]
    db = base / "research" / (name + ".sqlite")
    require(not db.exists(), "no replacement runs")
    save(db.with_suffix(".json"), d)
    cli(db, "create", db.with_suffix(".json"))
    status(base)
    with closing(inspect(base, key)) as c:
        before = idle(c)
    start = ms()
    save(db.with_suffix(".opening"), dict(before=before, started=start))
    print("start", name, start, flush=True)
    result = cli(
        db,
        "run",
        "--allow-loopback",
        "--phase",
        base / "phase.sqlite",
        env=prepared(base, key),
    )
    elapsed = ms() - start
    with closing(inspect(base, key)) as c:
        after = idle(c)
    verified = cli(db, "verify")
    require(verified["summary"] == result, "run verification")
    save(
        db.with_suffix(".timing"),
        dict(after=after, elapsed=elapsed, verification=verified),
    )
    rows = data(base, key)
    pending = [r for r in rows.values() if r["ended"] is None]
    if pending:
        # A worker timeout can drop a future before settlement. Never parse a
        # pending row as a response or release its charge. Concurrent owners
        # have to drain before the recovery handle can take the exclusive lock.
        require(
            solo and len(pending) == 1 and status(base)["active"] == 1,
            "wait for exclusive recovery",
        )
        lost = pending[0]
        delay = max(0, lost["started"] + lost["deadline"] + 50 - ms())
        require(delay <= lost["deadline"] + 50, "clock discontinuity")
        time.sleep(delay / 1000)
        recovery = cli(
            base / "phase.sqlite",
            "phase-recover",
            "--backend",
            key,
            "--allow-loopback",
            env=prepared(base, key),
        )
        save(base / "controls" / f"entry{lost['id']}-recovery.json", recovery)
        require(recovery["closed"] == 1, "missing recovery")
        rows = data(base, key)
    collect(base, key, 0, profiles=PROFILES)
    hist, metrics, grants = history(db, rows)
    for grant in grants:
        audit_render(base, rows[grant["entry"]])
    info = dict(
        name=name,
        turns=metrics["accepted"],
        attempts=metrics["dispatches"],
        status=result["status"],
        wall_ms=elapsed,
        output=sum(rows[g["entry"]]["completion"] or 0 for g in grants),
        head=verified["hash"],
    )
    if world is None:
        info["passed"] = receipt(hist)
    print("finish", compact(info), flush=True)
    save(db.with_suffix(".audit"), info)
    return info


def qualify(base, key):
    save(base / "controls" / (key + "-preview.json"), preflight(base, key))
    repaired = not cutoff(base, key)
    if repaired:
        require(cutoff(base, key, True), "cutoff failed twice")
    check = run(base, key)
    if not check["passed"] and not repaired:
        check = run(base, key, repair=True)
        repaired = True
    require(check["passed"], "instrument receipt not demonstrated")
    require(
        all(r["prompt"] is not None for r in data(base, key).values()),
        "unknown compatibility usage",
    )
    save(
        base / "controls" / (key + ".pass"),
        dict(pin=PIN, time=ms(), correction=repaired, head=check["head"]),
    )


def subject(base, key, additional=False):
    if not additional:
        qualify(base, key)
    require(
        json.loads((base / "controls" / (key + ".pass")).read_text())["pin"] == PIN,
        "no provider clearance",
    )
    for seed in [660101] if additional else order(key):
        run(base, key, seed, solo=len(PROFILES) == 1)
