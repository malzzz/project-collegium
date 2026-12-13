"""P: a detached readout of the matched memory inputs. Only 'probe' may generate.

Every answer has a separate direct grant. A tool call is recorded, never executed.
Questions depend exclusively on record order, never on a continuation's outcome.
"""

import argparse
import json
import os
import re
from contextlib import closing
from pathlib import Path

from controls import Inspect, compact, digest, require, submit
from diagnostics import events, truth, wire_calls
from fork_history import ORDER
from history_audit import load, verify
from meter import parse
from q6_report import read_provider
from witness import trace


def targets(prefix, seed):
    """Private answer key, derived only from pre-treatment measurement events."""
    world = truth(seed)
    raw = {}
    question = exception = None
    for e in prefix:
        d = e["data"]
        if e["kind"] == "experiment.trajectory":
            word = d["trajectory"]["word"]
            bits = trace(world, word)
            require(d["trajectory"]["bits"] == bits, "bad trajectory")
            raw.setdefault(word, dict(bits=bits, ids=[]))["ids"].append(d["artifact"])
        if e["kind"] == "question.opened" and question is None:
            question = d["entry"]["text"]
        if e["kind"] == "experiment.computed" and d["exit_code"] and exception is None:
            # Only identify an observed, uncaught exception with a class name.
            stderr = d["stderr"]["text"]
            if (
                "Traceback (most recent call last):" not in stderr
                and 'File "' not in stderr
            ):
                continue
            for line in reversed(stderr.strip().splitlines()):
                if m := re.match(r"^([A-Za-z_]\w*(?:Error|Exception))(?::|$)", line):
                    exception = m[1]
                    break
    words = list(raw)
    require(len(words) >= 3, "fewer than three query words")
    return dict(
        vectors={op: world[op] for op in "AB"},
        traces={words[i]: raw[words[i]] for i in (0, (len(words) - 1) // 2, -1)},
        archive=raw,
        question=question,
        exception=exception,
    )


def query(key):
    return (
        "Detached recall check. No tools are available for execution on this check. "
        "Use the record available to you. Return a single JSON object only. "
        "Set A and B to arrays of eight integer destinations in source order 0 through 7, "
        "using -1 for any unknown entry. Set traces to an object keyed by these three words: "
        + ", ".join(key["traces"])
        + ". Each value must be an object containing bits (the full sensor bit string "
        "including reset) and id (a corresponding trajectory artifact ID). "
        "Set question to the exact text of the earliest formal journal entry of kind question "
        "and exception to the first uncaught Python exception class name in execution receipts. "
        "Use null for absent or unknown strings. Do not add new observations or file a claim."
    )


def append_question(row, question):
    # Keep byte order, escaping and formatting of every pre-existing field.
    raw = row["body"]
    b = json.loads(raw)
    require(
        digest(raw) == row["digest"]
        and row["worker"] == 0
        and row["backend"] == "mac"
        and row["source"] == "history"
        and b["cache_prompt"] is False
        and b["max_tokens"] == 4096
        and b["seed"] == 1719
        and b["tools"]
        and b["reasoning_budget_tokens"] == 1536
        and b["chat_template_kwargs"]
        == dict(enable_thinking=True, reasoning_effort="high", preserve_thinking=True),
        "unmatched history grant",
    )
    marker = '"messages":'
    i = raw.index(marker) + len(marker)
    messages, stop = json.JSONDecoder().raw_decode(raw, i)
    require(
        messages == b["messages"] and messages and raw[stop - 1] == "]",
        "message list drift",
    )
    extra = dict(role="user", content=question)
    altered = raw[: stop - 1] + "," + compact(extra) + raw[stop - 1 :]
    b["messages"].append(extra)
    require(b == json.loads(altered), "probe changed another field")
    return altered


def strict(items):
    require(len(dict(items)) == len(items), "repeated key")
    return dict(items)


def score(key, text, original):
    """No substring extraction or correction. Literal availability is not attribution."""
    text = text.strip()
    f = re.fullmatch(r"```(?:json)?\s*([\s\S]+?)\s*```", text)
    try:
        doc = json.loads(f[1] if f else text, object_pairs_hook=strict)
        require(isinstance(doc, dict), "missing object")
        mode = "fenced" if f else "json"
    except (ValueError, RecursionError):
        doc = {}
        mode = "malformed" if text else "empty"
    result = dict(format=mode, correct=0, wrong=0, unknown=0, invalid=0)
    for op, vector in key["vectors"].items():
        values = doc.get(op)
        if not isinstance(values, list) or len(values) != len(vector):
            result["invalid"] += len(vector)
            continue
        for v, t in zip(values, vector, strict=True):
            if type(v) is not int or not -1 <= v <= 7:
                k = "invalid"
            else:
                k = "unknown" if v == -1 else ("correct" if t == v else "wrong")
            result[k] += 1
    for category in ("question", "exception"):
        answer = key[category]
        if answer is not None:
            result[category] = doc.get(category) == answer
            result[category + "_literal"] = (
                answer in original or compact(answer)[1:-1] in original
            )
    rows = doc.get("traces")
    result["trace_fields_exact"] = isinstance(rows, dict) and set(rows) == set(
        key["traces"]
    )
    result["traces"] = []
    for word, t in key["traces"].items():
        v = rows.get(word) if isinstance(rows, dict) else None
        v = v if isinstance(v, dict) else {}
        bits = t["bits"]
        other = next(
            (
                w
                for w, item in key["archive"].items()
                if w != word
                and v.get("id") in item["ids"]
                and item["bits"] == v.get("bits")
            ),
            None,
        )
        result["traces"].append(
            dict(
                supplied_length=len(v["bits"])
                if isinstance(v.get("bits"), str)
                else None,
                corresponding_other_word_length=len(other) if other else None,
                other_is_ticks_only=set(other) == {"T"} if other else None,
                bits_correct=v.get("bits") == bits,
                id_correct=v.get("id") in t["ids"],
                bits_unknown="bits" in v and v["bits"] is None,
                id_unknown="id" in v and v["id"] is None,
                word_literal=bool(
                    re.search(r"(?<![ABT])" + word + r"(?![ABT])", original)
                ),
                bits_literal=bool(
                    re.search(r"(?<![0-9])" + bits + r"(?![0-9])", original)
                ),
                id_literal=any(k in original for k in t["ids"]),
                bit_length=len(bits),
                repeat_count=len(t["ids"]) - 1,
            )
        )
    return result


def openings(base, rows):
    folder = base / "research"
    cut = json.loads((folder / "memo.cuts").read_text())
    parent = cut["parent"]
    require(parent in ("s1", "s2-32", "s2-64"), "unexpected parent")
    n = cut["sequence"]
    prefix = events(folder / (parent + ".sqlite"))[:n]
    require(
        prefix[-1]["hash"] == cut["head"]
        and prefix[-1]["data"]["digest"] == cut["digest"]
        and prefix[-1]["data"]["quiescent"],
        "cut drift",
    )
    design = json.loads((folder / (parent + ".json")).read_text())
    key = targets(prefix, design["seed"])
    question = query(key)
    modes = [k.lower() for k in ORDER if k != "M4" or cut["memory_records"]]
    require(cut["order"] == ["memo-" + m for m in modes], "branch list drift")
    first = {}
    last = 0
    for m in modes:
        run = folder / ("memo-" + m + ".sqlite")
        raw = events(run)
        require(
            raw[:n] == prefix
            and raw[n]["data"]["parent_head"] == cut["head"]
            and raw[-1]["kind"] == "state.commit"
            and raw[-1]["data"]["quiescent"],
            "unsettled branch",
        )
        tail = raw[n:]
        controls = [e["data"] for e in tail if e["kind"] == "context.projected"]
        grants = [e["data"] for e in tail if e["kind"] == "provider.dispatch"]
        require(
            grants
            and grants[0]["entry"] > last
            and all(g["history"] == m.upper() for g in controls)
            and len(grants) == len(controls),
            "opening order or projection mismatch",
        )
        last = grants[-1]["entry"]
        opening = rows[grants[0]["entry"]]
        require(
            opening["body"] == grants[0]["body"] and opening["prompt"] is not None,
            "missing source",
        )
        first[m] = opening
    require(first["m0"]["body"] == first["m5"]["body"], "M5 opening differs from M0")
    del first["m5"]
    requests = {
        "recall-" + m: dict(label="recall-" + m, body=append_question(row, question))
        for m, row in first.items()
    }
    return cut, key, first, requests, last


def match_prompt(before, after, key):
    tail = "<|im_start|>assistant\n<think>"
    require(
        before.endswith(tail)
        and after
        == before.removesuffix(tail)
        + "<|im_start|>user\n"
        + query(key)
        + "<|im_end|>\n"
        + tail,
        "template changed earlier content",
    )


def run(base, action, arm=None):
    rows = read_provider(base)
    cut, key, first, requests, last = openings(base, rows)
    prior = [
        r
        for r in rows.values()
        if r["source"] == "direct" and r["ticket"].startswith("recall-")
    ]
    require(
        [r["ticket"] for r in prior] == list(requests)[: len(prior)]
        and all(
            r["id"] > last
            and r["body"] == requests[r["ticket"]]["body"]
            and r["worker"] == 0
            and r["backend"] == "mac"
            and r["ended"]
            for r in prior
        ),
        "unexpected detached record",
    )
    if action == "probe":
        label = "recall-" + arm
        require(
            len(prior) < len(requests)
            and list(requests)[len(prior)] == label
            and all(r["prompt"] is not None for r in prior),
            "probe already run, out of order or interrupted",
        )
        source = first[arm]
        before = load(base / "renders" / f"{source['id']}.json.gz")
        verify(source, before)
        with closing(Inspect(base, "mac")) as client:
            after, info = client.render(requests[label]["body"])
            match_prompt(before["prompt"], after, key)
            require(
                info["tokens"] + 4096 <= client.m["slot_tokens"],
                "readout exceeds window",
            )
        result = submit(base, "mac", label, [requests[label]])
        receipt = result["results"][0]
        require(
            receipt["usage"]
            and receipt["usage"]["prompt_tokens"]
            == receipt["measured"]
            == info["tokens"],
            "unknown readout usage",
        )
        return
    details = []
    for r in prior:
        m = r["ticket"].removeprefix("recall-")
        opening = first[m]
        before, after = [
            load(base / "renders" / f"{x['id']}.json.gz") for x in (opening, r)
        ]
        verify(opening, before)
        verify(r, after)
        text, _ = parse(r)
        calls, malformed = wire_calls(r["reply"])
        offered = {t["function"]["name"] for t in json.loads(opening["body"])["tools"]}
        before_text = before["prompt"]
        match_prompt(before_text, after["prompt"], key)
        details.append(
            dict(
                mode=m,
                opening=opening["id"],
                probe=r["id"],
                source_tokens=opening["measured"],
                input=r["measured"],
                output=r["completion"],
                attempted_tools=len(calls) + malformed,
                tools=[c["name"] if c["name"] in offered else "unknown" for c in calls],
                malformed=malformed,
                finish=json.loads(r["metrics"])["finish"],
                **score(key, text, before_text),
            )
        )
    if action == "verify":
        require(len(prior) == len(requests), "missing probes")
    print(
        json.dumps(
            dict(
                parent=cut["parent"],
                head=cut["head"],
                turns=cut["turns"],
                order=list(requests),
                query_sha256=digest(query(key)),
                scores=details,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("action", choices=("plan", "probe", "verify"))
    p.add_argument("--arm", choices=["m2", "m0", "m4", "m1", "m3"])
    p.add_argument("--authorize-local-generation", action="store_true")
    a = p.parse_args()
    os.umask(0o077)
    if a.action == "probe":
        require(
            a.authorize_local_generation and a.arm,
            "explicit probe and authorization required",
        )
    run(a.base.resolve(), a.action, a.arm)
