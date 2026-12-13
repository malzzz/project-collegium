"""Opt-in re-rendering over an inspection-only socket. No generation endpoints."""

import argparse
import gzip
import json
import os
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

from controls import LEDGER, PROFILES, Inspect, compact, digest, require


def content(m):
    text = m.get("content") or ""
    if isinstance(text, str):
        return text
    return "".join(p["text"] for p in text)


def check_prompt(body, prompt, *, inkling=False):
    """Locate text by role in order, recording formatting transformations.

    The API template renders tool calls as function tags and typed arguments.
    Tool IDs are checked on the wire. The Jinja text does not reproduce IDs.
    """
    pos = 0
    counts = Counter()

    def present(name, s, strip=False):
        nonlocal pos
        if not s or not s.strip():
            return
        start = prompt.find(s, pos)
        if start < 0 and strip:
            s = s.strip()
            start = prompt.find(s, pos)
            if start >= 0:
                counts[name + "_trimmed"] += 1
        if start < 0:
            counts[name + "_missing"] += 1
            return
        pos = start + len(s)
        counts[name] += 1

    for m in body["messages"]:
        if m["role"] == "assistant":
            present("reasoning", m.get("reasoning_content"), True)
        present(m["role"], content(m), m["role"] in ("assistant", "system"))
        for tool in m.get("tool_calls", []):
            f = tool["function"]
            if not inkling:
                present("function", "<function=" + f["name"] + ">")
            params = (
                json.loads(f["arguments"])
                if isinstance(f["arguments"], str)
                else f["arguments"]
            )
            if inkling:
                present(
                    "function",
                    "<|message_model|>" + f["name"] + "<|content_invoke_tool_json|>",
                )
                try:
                    obj, size = json.JSONDecoder().raw_decode(prompt[pos:])
                    pos += size
                except ValueError:
                    obj = {}
                if obj == {"name": f["name"], "args": params}:
                    counts["argument"] += len(params)
                else:
                    counts["argument_missing"] += 1
                continue
            # llama.cpp can reorder JSON object keys on input. Check all fields
            # within this function independently of dict order.
            section = prompt[pos:].split("</function>", 1)[0]
            for name, value in params.items():
                match = re.search(
                    "<parameter=" + re.escape(name) + ">\\n(.*?)\\n</parameter>",
                    section,
                    re.S,
                )
                ok = False
                if match:
                    if isinstance(value, str):
                        ok = match[1] == value
                    else:
                        try:
                            ok = json.loads(match[1]) == value
                        except ValueError:
                            pass
                counts["argument" if ok else "argument_missing"] += 1
    return dict(counts)


def verify(row, artifact, *, profiles=PROFILES):
    m = profiles[row["backend"]]
    ids = artifact["tokens"]
    prompt = artifact["prompt"]
    n = len(ids)
    require(
        artifact["digest"] == row["digest"] == digest(row["body"])
        and artifact["manifest"] == digest(compact(m))
        and artifact["worker"] == row["worker"]
        and n == row["measured"]
        and (row["prompt"] is None or n == row["prompt"]),
        f"render mismatch {row['id']}",
    )
    counts = check_prompt(
        json.loads(row["body"]),
        prompt,
        inkling=(
            row["backend"] == "inkling" or m.get("architecture") == "inkling2_loop"
        ),
    )
    return dict(
        entry=row["id"],
        tokens=n,
        token_sha256=digest(compact(ids)),
        render_sha256=digest(prompt),
        **counts,
    )


def load(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def collect(base, backend, worker, *, profiles=PROFILES):
    out = base / "renders"
    out.mkdir(exist_ok=True)
    count = Counter()
    with (
        closing(Inspect(base, backend, worker, profiles=profiles)) as c,
        closing(
            sqlite3.connect((base / LEDGER).resolve().as_uri() + "?mode=ro", uri=True)
        ) as db,
    ):
        before = c.counters()
        require(
            before["requests_processing"] == before["requests_deferred"] == 0,
            "render on idle service only",
        )
        db.row_factory = sqlite3.Row
        for row in db.execute(
            "SELECT id,worker,backend,body,digest,measured,prompt FROM entries WHERE backend=? AND worker=? AND ended IS NOT NULL ORDER BY id",
            (backend, worker),
        ):
            final = out / (str(row["id"]) + ".json.gz")
            if final.exists():
                continue
            raw = row["body"]
            prompt = c.get("/apply-template", raw)["prompt"]
            ids = c.tokenize(prompt)
            artifact = dict(
                digest=row["digest"],
                manifest=digest(compact(c.m)),
                worker=worker,
                tokens=ids,
                prompt=prompt,
            )
            result = verify(row, artifact, profiles=profiles)
            tmp = final.with_suffix(".part")
            with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=3) as f:
                json.dump(artifact, f, ensure_ascii=False)
            tmp.rename(final)
            count.update(
                {k: v for k, v in result.items() if type(v) is int and k != "entry"}
            )
            count["requests"] += 1
        require(c.counters() == before, "generation counters moved")
    print(json.dumps(dict(backend=backend, worker=worker, totals=count)), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("backend", choices=PROFILES)
    p.add_argument("--authorize-render", action="store_true", required=True)
    p.add_argument("--workers", nargs="+", type=int)
    args = p.parse_args()
    os.umask(0o077)
    for device in args.workers or range(PROFILES[args.backend]["workers"]):
        collect(args.base.resolve(), args.backend, device)
