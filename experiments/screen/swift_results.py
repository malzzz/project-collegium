"""Content-free release from a sealed II-C.0-E.2 run. No network or model calls."""

import argparse
import csv
from collections import Counter, defaultdict
import json
import os
from pathlib import Path

from swift_panel import PLAN, ARMS, PROFILES, PARENT, read, rows, cohort
from swift_audit import account, service, reconcile
from swift_science import trajectory
from controls import digest, compact, require, save
from history_audit import load, content, verify
from diagnostics import wire_calls
from campaign import table
from inkling_budget import original
from inkling_results import historical_lookup
from evidence import initial


def compare(base, ledger, services):
    """Use comparisons only after settlement. Leave all actual prompts intact."""
    service_rows = {s["entry"]: s for s in services}
    pre = {k: read(base / "controls" / (k + ".json")) for k in PROFILES}
    arms = defaultdict(list)
    rows = []
    for i, row in ledger.items():
        stage = row["source"]
        arms[stage].append(row)
        artifact = load(base / "renders" / f"{i}.json.gz")
        report = verify(row, artifact, profiles=PROFILES)
        require(
            not any(v for k, v in report.items() if k.endswith("_missing")),
            "omitted content",
        )
        if len(arms[stage]) == 1:
            first = pre[row["backend"]]["openings"][stage]
            require(
                (first["prompt_sha256"], first["token_sha256"])
                == (report["render_sha256"], report["token_sha256"])
                and service_rows[i]["cached"] in (0, None),
                "cold opening mismatch",
            )
        rows.append(dict(stage=stage, request=row["digest"], **report))
    pairs = []
    rendered = {r["entry"]: r for r in rows}
    for a, b in (
        ("K0", "K1"),
        ("K3", "K2"),
        ("A0", "A1"),
        ("A3", "A2"),
        ("H0", "H1"),
        ("H2", "H3"),
        ("H1", "M0"),
        ("H3", "M1"),
    ):
        for n, (x, y) in enumerate(zip(arms[a], arms[b]), 1):
            bx, by = json.loads(x["body"]), json.loads(y["body"])
            changed = sorted(k for k in bx.keys() | by.keys() if bx.get(k) != by.get(k))
            req = x["body"].replace(bx["model"], by["model"], 1)
            if b.startswith("M"):
                req = req.replace(
                    '"reasoning_effort":"high"', '"reasoning_effort":"max"'
                )
            i, j = x["id"], y["id"]
            tokens = rendered[i]["token_sha256"] == rendered[j]["token_sha256"]
            match = rendered[i]["render_sha256"] == rendered[j]["render_sha256"]
            slots = [service_rows[t] for t in (i, j)]
            if n == 1:
                require(
                    initial(bx) == initial(by)
                    and req == y["body"]
                    and tokens == match == (not b.startswith("M")),
                    "paired opening inequivalence",
                )

            def tool_ids(w):
                return [c["id"] for m in w["messages"] for c in m.get("tool_calls", [])]

            def workspace(w):
                return [
                    item["id"]
                    for item in json.loads(content(w["messages"][-1]))["workspace"]
                ]

            def actions(row):
                calls, broken = wire_calls(row["reply"])
                return [dict(name=c["name"], args=c["args"]) for c in calls], broken

            lhs, rhs = workspace(bx), workspace(by)
            ax, ay = actions(x), actions(y)
            pairs.append(
                dict(
                    left=a,
                    right=b,
                    attempt=n,
                    entry_left=i,
                    entry_right=j,
                    changed_fields=" ".join(changed),
                    same_other_bytes=req == y["body"],
                    same_messages_tools=initial(bx) == initial(by),
                    same_render=match,
                    same_tokens=tokens,
                    same_past_call_ids=tool_ids(bx) == tool_ids(by),
                    same_workspace_set=set(lhs) == set(rhs),
                    same_workspace_order=lhs == rhs,
                    left_cache=slots[0]["cached"],
                    right_cache=slots[1]["cached"],
                    identical_nonempty_actions=bool(ax[0]) and ax == ay and not ax[1],
                )
            )
    return rows, pairs


def detached(base):
    replay = {
        k: read(base.parent / ("replay-" + k + ".json"))
        for k in ("original", "repaired")
    }
    a, b = replay.values()
    require(
        a["request_sha256"] == b["request_sha256"] == ARMS["H2"]["sha256"]
        and a["reply_sha256"] == b["reply_sha256"]
        and a["wait_ms"] >= 315122
        and b["wait_ms"] >= 315122
        and a["missing_finish"]
        and a["proposed"] == 0
        and b["provider_timeout_ms"] == 600000
        and b["exact_call"]
        and b["exit"] == 0
        and b["worker_sha256"] == read(base / "planned/lock.json")["worker"],
        "offline timeout receipt",
    )
    return replay


def deployment(base):
    info = read(base / "controls/identity.json")
    p = PROFILES["stock0"]
    require(
        info["digests"]
        == [
            p[k]
            for k in (
                "engine_revision",
                "server_sha256",
                "patch_sha256",
                "kernel_list_sha256",
            )
        ]
        + [PROFILES[k]["shards"][0]["sha256"] for k in ("stock0", "swift1")],
        "unverified files",
    )
    folder = base.parent / "evidence"
    profiles = [p, PROFILES["swift1"]]
    summary = []
    inventory = []
    templates = []
    for model, head, layout in zip(
        profiles,
        (folder / "header.jsonl").read_text().splitlines(),
        (folder / "layout.jsonl").read_text().splitlines(),
        strict=True,
    ):
        row = json.loads(head)
        fields = row["data"]
        template = fields["tokenizer.chat_template"]
        templates.append(template)
        layers = json.loads(layout)
        require(
            model["shards"][0]["file"] == row["file"]
            and Path(row["file"]).name == layers["file"]
            and row["bytes"] == model["shards"][0]["bytes"]
            and row["types"] == model["tensor_types"]
            and digest(template) == model["embedded_template_sha256"]
            and digest(template.strip()) == model["template_sha256"]
            and digest(
                compact(
                    {k: v for k, v in fields.items() if k.startswith("tokenizer.ggml.")}
                )
            )
            == model["tokenizer_revision"]
            and "40" not in row["types"]
            and fields["general.architecture"] == "inkling2_loop",
            "header identity",
        )
        counts = Counter()
        routed = Counter()
        for tensor in layers["tensors"]:
            kind = {0: "F32", 8: "Q8_0", 13: "Q5_K", 14: "Q6_K", 20: "IQ4_NL"}[
                tensor["kind"]
            ]
            counts[kind] += tensor["count"]
            if "_exps." in tensor["family"]:
                routed[kind] += tensor["count"]
            inventory.append(
                dict(
                    file=layers["file"],
                    family=tensor["family"],
                    type=kind,
                    dimensions="x".join(map(str, tensor["shape"])),
                    count=tensor["count"],
                    span_bytes=tensor["bytes_per_tensor"],
                )
            )
        require(
            sum(counts.values()) == 704 and sum(routed.values()) == 48,
            "incomplete tensor records",
        )
        summary.append(
            dict(file=layers["file"], tensor_types=dict(counts), routed=dict(routed))
        )
    require(
        templates[0].replace(
            "Inkling 2 does not accept audio input",
            "Swift Inkling 2 Mini does not accept audio input",
        )
        == templates[1],
        "unexpected template changes",
    )
    hf = read(folder / "hf.json")
    s = profiles[1]
    require(
        hf["sha"] == s["repository_revision"]
        and any(
            f["rfilename"] == summary[1]["file"]
            and f["lfs"]["sha256"] == s["shards"][0]["sha256"]
            for f in hf["siblings"]
        ),
        "publisher identity",
    )
    return summary, inventory


def operational(ledger, native, tables):
    """Read old public hashes only. Never import earlier responses into a run."""
    root = (
        Path(__file__).resolve().parents[2] / "docs/qualification/data/inkling-budget"
    )
    samples = {n["entry"]: n for n in read(root / "native.json")}
    with (root / "attempts.csv").open() as f:
        archived = {int(x["entry"]): x for x in csv.DictReader(f)}
    with (root / "computations.csv").open() as f:
        previous = list(csv.DictReader(f))
    for stage, old in (("H0", 29), ("H2", 33)):
        first = next((i for i, r in ledger.items() if r["source"] == stage), None)
        if first is None:
            continue
        row = ledger[first]
        require(
            row["digest"] == archived[old]["request_sha256"],
            "prior stock wire mismatch",
        )
        tables["prior_openings"].append(
            dict(
                stage=stage,
                entry=first,
                old_arm=archived[old]["arm"],
                old_entry=old,
                identical_request=True,
                old_output=archived[old]["output"],
                new_output=row["completion"],
                same_sample_ids=native[first].get("sample_sha256")
                == samples[old]["sample_sha256"],
            )
        )
    for job in tables["computations"]:
        if job["received_entry"] is not None:
            user = json.loads(
                content(
                    json.loads(ledger[job["received_entry"]]["body"])["messages"][-1]
                )
            )
            job["workspace_position"] = next(
                (
                    i
                    for i, x in enumerate(user["workspace"], 1)
                    if x["id"] == job["artifact"]
                ),
                None,
            )
        for old in previous:
            if old["source_hash"] != job["source_hash"]:
                continue
            tables["job_matches"].append(
                dict(
                    stage=job["run"],
                    entry=job["entry"],
                    old_entry=int(old["entry"]),
                    old_arm=old["run"],
                    same_payload_without_clock=old["payload_without_clock"]
                    == job["result_without_clock"],
                    same_artifact=old["artifact"] == job["artifact"],
                    elapsed_ms=job["elapsed_ms"],
                    old_elapsed_ms=int(old["execution_ms"]),
                    next_position=job.get("workspace_position"),
                )
            )


def summaries(tables):
    """Do not substitute a partial endpoint for a missing cost to full coverage."""
    for suite in ("fresh", "history"):
        groups = [x for x in tables[suite]]
        for model in ("stock", "swift"):
            arms = [x for x in groups if x["model"] == model]
            if not arms:
                continue
            solved = [x for x in arms if x["full_output"] is not None]
            fields = "supported turns calls output thinking logical fresh cached occupancy_ms failed length denied programs_correct repeated new_words after_output after_no_tools".split()
            result = dict(
                suite=suite, model=model, arms=len(arms), complete=len(solved)
            )
            for k in fields:
                result[k] = (
                    sum(x[k] for x in arms)
                    if all(x[k] is not None for x in arms)
                    else None
                )
            for k in (
                "full_output",
                "full_thinking",
                "full_occupancy_ms",
                "committed_to_full",
                "gap_output",
            ):
                result[k] = (
                    sum(x[k] for x in solved)
                    if solved and all(x[k] is not None for x in solved)
                    else None
                )
            if result["full_thinking"] is not None:
                result["other_positions_to_full"] = (
                    result["full_output"] - result["full_thinking"]
                )
            tables["cohorts"].append(result)
        for stock in (a for a in groups if a["model"] == "stock"):
            swift = next(
                (
                    a
                    for a in groups
                    if a["model"] == "swift"
                    and a["seed"] == stock["seed"]
                    and a["device"] == stock["device"]
                ),
                None,
            )
            if not swift:
                continue
            diff = dict(
                suite=suite,
                stock=stock["stage"],
                swift=swift["stage"],
                device=stock["device"],
                seed=stock["seed"],
            )
            for k in (
                "sufficient_output",
                "sufficient_thinking",
                "supported",
                "full_output",
                "full_thinking",
                "gap_output",
                "full_occupancy_ms",
                "committed_to_full",
                "after_output",
                "output",
                "thinking",
                "repeated",
                "failed",
            ):
                diff["delta_" + k] = (
                    swift[k] - stock[k]
                    if swift[k] is not None and stock[k] is not None
                    else None
                )
            tables["contrasts"].append(diff)


def build(base, parent, reproduce=True, final=False):
    boundary = original(base, parent)
    require(
        boundary == read(base / "boundary.json") and PLAN["parent"] == PARENT,
        "changed historical cut",
    )
    if reproduce:
        boundary["prior_lookup"] = historical_lookup(base)
    ledger = rows(base)
    tables = defaultdict(list)
    tables["reservations"], accounting = account(base, ledger)
    accounting["inventory"], tables["tensors"] = deployment(base)
    accounting["detached_replay"] = detached(base)
    tables["service"], tables["hardware"], native = service(base, ledger)
    tables["renders"], tables["matched"] = compare(base, ledger, tables["service"])
    panel = {}
    for stage in ARMS:
        if any(r["source"] == stage for r in ledger.values()):
            trajectory(
                base, parent, stage, ledger, native, tables, panel, reproduce=reproduce
            )
    require(set(panel) == set(map(str, ledger)), "incomplete observations")
    timed = sorted(tables["attempts"], key=lambda p: p["entry"])
    require([p["entry"] for p in timed] == list(ledger), "duplicate or missing grant")
    tables["attempts"] = timed
    summaries(tables)
    operational(ledger, native, tables)
    for k in cohort("A"):
        if any(t["stage"] == k for t in timed):
            a = [t for t in timed if t["stage"] == k]
            require(len(a) <= 18 and a[-1]["turn"] <= 16, "fresh horizon drift")
    accounting["over_300s"] = [
        dict(
            entry=r["entry"],
            stage=r["stage"],
            elapsed_ms=r["measured_ms"],
            finish=r["finish"],
            accepted=r["accepted"],
            settled=r["settled"],
            committed=r["committed"],
        )
        for r in timed
        if r["measured_ms"] > 300_000
    ]
    accounting["failed_charge"] = sum(p["failed_charge"] for p in timed)
    accounting["failed_ms"] = sum(p["charged_ms"] for p in timed if not p["accepted"])
    accounting["trace"] = reconcile(base, ledger, panel, final)
    reports = {
        "accounting": accounting,
        "boundary": boundary,
        "native": [native[i] for i in ledger],
    }
    return tables, reports, panel


def release(tables, reports):
    files = {k + ".csv": table(rs) for k, rs in tables.items() if rs}
    files.update(
        {
            k + ".json": json.dumps(v, sort_keys=True, indent=2) + "\n"
            for k, v in reports.items()
        }
    )
    return files


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("parent", type=Path)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--prepare-outbox", action="store_true")
    actions.add_argument("--release", type=Path)
    actions.add_argument("--check", type=Path)
    args = parser.parse_args()
    base = args.base.resolve()
    t, r, panel = build(base, args.parent.resolve(), final=not args.prepare_outbox)
    print(compact(r["accounting"]["trace"]))
    f = base / "verification/generations.json"
    if args.prepare_outbox:
        f.parent.mkdir(exist_ok=True)
        if not f.exists():
            save(f, panel)
    require(read(f) == panel, "telemetry classification drift")
    if not args.prepare_outbox:
        files = release(t, r)
        for name, text in files.items():
            if args.check:
                require(
                    (args.check / name).read_text() == text, "release drift " + name
                )
            else:
                args.release.mkdir(exist_ok=True)
                with (args.release / name).open("x") as out:
                    out.write(text)
        print("verified files", len(files))
