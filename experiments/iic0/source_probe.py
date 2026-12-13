"""K: partial views of one archived source field, detached from the experiment.

No generated tool is executed. Only probe, with explicit authorization, uses
a generation endpoint via the original series meter.
"""

import argparse
import json
import os
from contextlib import closing
from pathlib import Path

from controls import Inspect, digest, require, save, submit
from diagnostics import wire_calls
from history_audit import load, verify
from meter import parse
from q6_report import read_provider
from recurrence import LINE, LOCATION, SOURCE, anchor, features

ARMS = {"control": None, "omit": LINE, "location": LOCATION, "repeat": None}


def encode(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def render_copy(raw, source, key, line, padding):
    b = json.loads(raw)
    require(encode(b) == raw and b["cache_prompt"] is True, "unexpected serialization")
    b["cache_prompt"] = False
    if line is not None:
        require(line in (LINE, LOCATION) and 0 <= padding <= 96, "unplanned mask")
        # Edit only this one copied, displayed value. All receipt metadata
        # and artifact hashes identify the original unedited stored program.
        candidates = []
        for index, m in enumerate(b["messages"]):
            if m["role"] != "user" or not isinstance(m["content"], list):
                continue
            item = m["content"][0]
            if index == 1 and "Recent personal journal:" in item["text"]:
                continue
            state = json.loads(item["text"])
            for receipt in state.get("receipts", []):
                result = receipt.get("result", {})
                if (
                    receipt.get("tool") == "retrieve"
                    and receipt.get("ok")
                    and result["id"] == key
                ):
                    candidates.append((item, state, result["content"]["job"]))
        require(len(candidates) == 1, "ambiguous source exposure")
        item, state, job = candidates[0]
        require(
            state["turn"] == 26
            and encode(state) == item["text"]
            and job["script"] == source,
            "source drift",
        )
        lines = source.splitlines(keepends=True)
        old = lines[line - 1]
        require(old.endswith("\n") and old.strip(), "bad omission location")
        indent = old[: len(old) - len(old.lstrip())]
        lines[line - 1] = indent + "# [source line withheld]" + " -" * padding + "\n"
        job["script"] = "".join(lines)
        item["text"] = encode(state)
    else:
        require(padding == 0, "unexpected control change")
    return encode(b)


def match(c, raw, source, key, line, n):
    padding = 0
    for _ in range(6):
        copy = render_copy(raw, source, key, line, padding)
        actual = c.count(copy)
        if n == actual:
            return padding, copy
        require(line is not None, "cold control changed tokens")
        padding += n - actual
    raise ValueError("unable to match token count")


def prepare(base, client):
    _, key, source, _, expr = anchor(base)
    row = read_provider(base)[SOURCE]
    template = load(base / "renders" / f"{SOURCE}.json.gz")
    verify(row, template)
    plan = {}
    start = client.counters()
    require(
        start["requests_processing"] == start["requests_deferred"] == 0, "busy replica"
    )
    for name, line in ARMS.items():
        n = row["measured"]
        pad, body = match(client, row["body"], source, key, line, n)
        prompt, tokens = client.render(body)
        require(
            tokens["tokens"] == n
            and prompt.count(expr) == int(line != LINE)
            and prompt.count("[source line withheld]") == int(line is not None),
            "wrong effective treatment",
        )
        if line is None:
            require(prompt == template["prompt"], "cold control render mismatch")
        plan[name] = dict(
            line=line,
            pad=pad,
            body=digest(body),
            tokens=n,
            token_hash=tokens["token_sha256"],
        )
    require(start == client.counters(), "probe overlapped another generation")
    require(
        plan["control"] == plan["repeat"]
        and len({v["token_hash"] for v in plan.values()}) == 3,
        "unchanged mask",
    )
    return plan


def analyze(base, arm=None):
    plan = json.loads((base / "private/source-plan.json").read_text())
    require(list(plan) == list(ARMS), "changed plan")
    _, key, source, target, expr = anchor(base)
    rows = read_provider(base)
    original = rows[SOURCE]

    def body(name):
        p = plan[name]
        text = render_copy(original["body"], source, key, ARMS[name], p["pad"])
        require(
            p["line"] == ARMS[name]
            and p["body"] == digest(text)
            and p["tokens"] == original["measured"],
            "changed body",
        )
        return text

    responses = [
        r
        for r in rows.values()
        if r["source"] == "direct" and r["ticket"].startswith("source-")
    ]
    require(
        [r["ticket"] for r in responses]
        == ["source-" + n for n in list(ARMS)[: len(responses)]],
        "out of order",
    )
    results = {}
    for r in responses:
        name = r["ticket"].removeprefix("source-")
        require(
            r["body"] == body(name)
            and r["backend"] == "mac"
            and r["worker"] == 0
            and r["measured"] == original["measured"]
            and r["ended"],
            "unmatched probe",
        )
        p = load(base / "renders" / f"{r['id']}.json.gz")
        info = verify(r, p)
        require(
            info["token_sha256"] == plan[name]["token_hash"]
            and p["prompt"].count(expr) == int(name != "omit"),
            "render drift",
        )
        parse(r)
        calls, bad = wire_calls(r["reply"])
        programs = [
            features(c["args"].get("script"), target)
            for c in calls
            if c["name"] == "compute"
        ]
        results[name] = dict(
            entry=r["id"],
            prompt=r["prompt"],
            output=r["completion"],
            finish=json.loads(r["metrics"])["finish"],
            complete_calls=len(calls),
            malformed=bad,
            proposed_programs=programs,
        )
    if arm is None:
        require(len(results) == len(ARMS), "incomplete source probes")
        print(json.dumps(dict(original=SOURCE, plan=plan, outcomes=results), indent=2))
        return
    require(
        len(results) < len(ARMS)
        and list(ARMS)[len(results)] == arm
        and all(v["prompt"] is not None for v in results.values()),
        "duplicate, invalid order or prior unknown",
    )
    label = "source-" + arm
    result = submit(base, "mac", label, [dict(label=label, body=body(arm))])
    r = result["results"][0]
    require(
        r["usage"]
        and r["usage"]["prompt_tokens"] == r["measured"] == original["measured"],
        "unexpected usage",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("action", choices=("prepare", "probe", "verify"))
    p.add_argument("--arm", choices=ARMS)
    p.add_argument("--authorize-render", action="store_true")
    p.add_argument("--authorize-local-generation", action="store_true")
    args = p.parse_args()
    os.umask(0o077)
    folder = args.base.resolve()
    if args.action == "prepare":
        require(args.authorize_render, "explicit render authorization required")
        with closing(Inspect(folder, "mac")) as client:
            plan = prepare(folder, client)
        save(folder / "private/source-plan.json", plan)
        print(json.dumps(plan))
    elif args.action == "probe":
        require(
            args.authorize_local_generation and args.arm, "explicit generation required"
        )
        analyze(folder, args.arm)
    else:
        analyze(folder)
