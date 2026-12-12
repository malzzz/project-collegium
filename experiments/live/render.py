"""Check template inclusion and BPE lengths on the pinned model. No generation route."""

from collections import Counter
import argparse
import http.client
import json
import os
from pathlib import Path
import socket
import stat

from evidence import canonical, chain, design, digest, provider_rows, require


class LocalHTTP(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=10)
        st = path.lstat()
        require(
            stat.S_ISSOCK(st.st_mode)
            and st.st_uid == os.getuid()
            and st.st_mode & 0o077 == 0,
            "expected private socket",
        )
        self.path = str(path)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)

    def get(self, path, body=None):
        require(
            path in ("/apply-template", "/tokenize", "/metrics", "/props"),
            "non-render endpoint",
        )
        self.request(
            "GET" if body is None else "POST",
            path,
            None if body is None else body.encode(),
            headers={"Content-Type": "application/json"},
        )
        response = self.getresponse()
        require(response.status == 200, "missing template response")
        data = response.read(4 * 1024 * 1024)
        return data.decode() if path == "/metrics" else json.loads(data)

    def counters(self):
        return {
            line.split()[0]: line.split()[1]
            for line in self.get("/metrics").splitlines()
            if line.startswith("llamacpp:") and "_total " in line
        }


def check(base, provider):
    props = provider.get("/props")
    manifest = design.MANIFEST
    require(
        props["model_alias"] == manifest["alias"]
        and props["build_info"] == manifest["build"]
        and digest(props["chat_template"]) == manifest["template_sha256"],
        "wrong provider",
    )
    before = provider.counters()
    rows, _, _, _ = provider_rows(base)
    bodies = {}
    effort = Counter()
    cache = {}
    for i, row in rows.items():
        rendered = provider.get("/apply-template", row["body"])["prompt"]
        tokens = provider.get(
            "/tokenize",
            canonical(dict(content=rendered, add_special=True, parse_special=True)),
        )["tokens"]
        bodies[i] = rendered
        cache[i] = dict(
            input=row["digest"],
            render=digest(rendered),
            token_ids=digest(canonical(tokens)),
            tokenized=len(tokens),
            preflight=row["measured"],
        )
        if rendered.endswith("<think></think>"):
            effort["closed"] += 1
        elif rendered.endswith("<think>"):
            effort["open"] += 1
        else:
            effort["other"] += 1
    counts = Counter()
    positions = []
    for path in sorted((base / "research").glob("*.sqlite")):
        events, _ = chain(path)
        dispatch = {
            e["cause"]: e["data"] for e in events if e["kind"] == "provider.dispatch"
        }
        for e in events:
            if e["kind"] not in ("memory.exposed", "message.exposed"):
                continue
            idx = dispatch[e["cause"]]["entry"]
            text = e["data"]["rendered"]
            pos = bodies[idx].rfind(text)
            positions.append((idx, e["hash"], pos))
            counts[e["kind"]] += 1
            if pos < 0:
                counts["missing"] += 1
    test = json.loads(rows[13]["body"])
    test.pop("reasoning_budget_tokens")
    test.pop("chat_template_kwargs")
    probes = {}
    for level in ("default", "low", "high", "off"):
        if level != "default":
            test["chat_template_kwargs"] = dict(
                enable_thinking=level != "off",
                reasoning_effort=level,
                preserve_thinking=True,
            )
        rendered = provider.get("/apply-template", canonical(test))["prompt"]
        probes[level] = {
            "sha256": digest(rendered),
            "opens_thinking": rendered.endswith("<think>"),
            "closes_thinking": rendered.endswith("<think></think>"),
            "explicit_effort": next(
                (
                    x
                    for x in ("low", "high")
                    if "Reasoning effort is set to " + x in rendered
                ),
                None,
            ),
        }
    require(provider.counters() == before, "generation counters changed")
    result = dict(
        requests=len(rows),
        different_lengths=[
            i for i, v in cache.items() if v["tokenized"] != v["preflight"]
        ],
        render_digest=digest(canonical(cache)),
        exposures=counts,
        position_digest=digest(canonical(positions)),
        template_endings=effort,
        probe=probes,
        counters_unchanged=True,
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("--authorize-render", action="store_true", required=True)
    opts = parser.parse_args()
    conn = LocalHTTP(Path(os.environ["COLLEGIUM_SOCKET"]))
    try:
        result = check(opts.base.resolve(), conn)
        print(json.dumps(result, indent=2))
        if result["different_lengths"] or result["exposures"]["missing"]:
            raise SystemExit(1)
    finally:
        conn.close()
