"""Non-generating render checks and operator-only bounded direct calibration."""

import argparse
import http.client
import json
import os
import socket
import sqlite3
import stat
import subprocess
import time
from contextlib import closing
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = json.loads((ROOT / "deploy/mac/manifest.json").read_text())
PROFILES = MANIFEST["profiles"]
LEDGER = "phase.sqlite"
DEPTHS = (8, 32, 64, 128, 256, 512, 1024)


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(data):
    return sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def save(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def cli(db, *args, env=None):
    return json.loads(
        subprocess.check_output(
            [os.environ["COLLEGIUM_BIN"], "--db", db, *map(str, args)],
            env=env,
            cwd=ROOT,
        )
    )


def status(base):
    require(
        base.name == "phase-iic0"
        and (base / LEDGER).is_file()
        and not (base / LEDGER).is_symlink(),
        "fresh designated II-C.0 series required",
    )
    s = cli(base / LEDGER, "phase-status")
    require(
        s.get("series") == "II-C.0"
        and s["manifest_sha256"] == digest(compact(MANIFEST))
        and not any(
            s[x] for x in ("pending", "active", "closed", "overspent_attempts")
        ),
        "stop and inspect series",
    )
    return s


def path_for(base, backend, worker=0, *, profiles=PROFILES):
    require(
        backend in profiles and 0 <= worker < profiles[backend]["workers"],
        "unknown placement",
    )
    return (
        base
        / "transport"
        / ((f"mac{worker}" if backend == "mac" else backend) + ".sock")
    )


def child_env(base, backend):
    return dict(
        PATH=os.environ["PATH"],
        COLLEGIUM_ROOT=str(ROOT),
        **{
            "COLLEGIUM_SOCKET" + (f"_{i}" if i else ""): str(path_for(base, backend, i))
            for i in range(PROFILES[backend]["workers"])
        },
    )


class Inspect(http.client.HTTPConnection):
    """Only non-generating, fixed socket requests. Generations must use the Rust CLI."""

    def __init__(self, base, backend, worker=0, *, profiles=PROFILES):
        super().__init__("localhost", timeout=120)
        path = path_for(base, backend, worker, profiles=profiles)
        info = path.lstat()
        require(
            stat.S_ISSOCK(info.st_mode)
            and info.st_uid == os.getuid()
            and not info.st_mode & 0o077,
            "private socket required",
        )
        self.path = str(path)
        self.m = profiles[backend]
        self.props = self.get("/props")
        props = self.props
        require(
            props["build_info"] == self.m["build"]
            and props["model_alias"] == self.m["alias"]
            and props["total_slots"] == self.m["slots"]
            and props["default_generation_settings"]["n_ctx"] == self.m["slot_tokens"]
            and digest(props["chat_template"]) == self.m["template_sha256"],
            "provider mismatch",
        )

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)

    def get(self, route, body=None, expected=200):
        require(
            route
            in (
                "/props",
                "/metrics",
                "/slots",
                "/health",
                "/apply-template",
                "/tokenize",
                "/v1/chat/completions/input_tokens",
            ),
            "generation forbidden",
        )
        data = (
            None
            if body is None
            else (body if isinstance(body, str) else compact(body)).encode()
        )
        self.request(
            "GET" if body is None else "POST",
            route,
            data,
            {"Content-Type": "application/json"},
        )
        r = self.getresponse()
        raw = r.read(32 * 1024 * 1024)
        require(r.status == expected, f"unexpected status {r.status} for {route}")
        return raw.decode() if route == "/metrics" else json.loads(raw)

    def counters(self):
        return {
            line.split()[0].split(":")[1]: float(line.split()[1])
            for line in self.get("/metrics").splitlines()
            if line.startswith("llamacpp:")
            and ("_total " in line or "requests_" in line)
        }

    def count(self, body):
        return self.get("/v1/chat/completions/input_tokens", body)["input_tokens"]

    def tokenize(self, text):
        return self.get(
            "/tokenize", dict(content=text, parse_special=True, add_special=True)
        )["tokens"]

    def render(self, body):
        start = time.monotonic()
        prompt = self.get("/apply-template", body)["prompt"]
        elapsed = time.monotonic() - start
        ids = self.tokenize(prompt)
        n = self.count(body)
        require(n == len(ids), "template and tokenizer disagree")
        return prompt, dict(
            prompt_sha256=digest(prompt),
            token_sha256=digest(compact(ids)),
            tokens=n,
            render_ms=round(elapsed * 1000, 3),
        )


def request(text, effort="off", budget=0, maximum=128, stream=True, **extra):
    body = dict(
        model=PROFILES["mac"]["alias"],
        messages=[dict(role="user", content=text)],
        temperature=1,
        top_k=20,
        top_p=0.95,
        min_p=0,
        presence_penalty=0,
        repeat_penalty=1,
        max_tokens=maximum,
        stream=stream,
        cache_prompt=True,
        seed=1719,
        chat_template_kwargs=dict(
            reasoning_effort=effort,
            enable_thinking=effort != "off",
            preserve_thinking=True,
        ),
        reasoning_budget_tokens=budget,
        **extra,
    )
    if stream:
        body["stream_options"] = dict(include_usage=True)
    return body


def function(name, fields):
    return dict(
        type="function",
        function=dict(
            name=name,
            description="Record the requested values in the named fields.",
            parameters=dict(
                type="object",
                properties={k: dict(type="string") for k in fields},
                required=fields,
                additionalProperties=False,
            ),
        ),
    )


def short_cases():
    text = "Independently verify the smallest positive integer x such that 43*x = 1 (mod 127). End with a single JSON object with integer key x and integer product 43*x under key product."
    tool = request(
        "Call alpha with label 'violet' and beta with label 'cobalt' together, using exactly two tool calls.",
        "low",
        316,
        768,
        tools=[function("alpha", ["label"]), function("beta", ["label"])],
        parallel_tool_calls=True,
    )
    yield (
        "unicode",
        request(
            '按升序排列数字 31, 2, 13。 Return JSON only, key values. Example input format {"z":"Δ∑ ∫ x² dx","code":"sorted(xs)"}.',
            stream=False,
        ),
    )
    yield "tools", tool
    for effort in ("low", "high", "xhigh"):
        yield effort, request(text, effort, 768, 1536)
    yield "low316", request(text, "low", 316, 1536)
    yield "off", request(text, maximum=1536)
    yield "length", request(text, "high", 4, 8)


def keys(k):
    return [(f"R{k:04d}{c}", digest(f"c0-6917-{k}-{c}")[:8]) for c in "ABC"]


def long_case(k):
    """Nested, deterministic stream of records with keyed early/middle/late lookups."""
    head = "Read the following sensor archive. Lookup values must be copied exactly including leading zeroes.\n"
    markers = []
    for d in DEPTHS:
        pairs = keys(d)
        for pos, (name, v) in zip(
            (k_offset(d), d * 512, d * 1024 - 620), pairs, strict=True
        ):
            markers.append((pos, f"Record {name} value {v}.\n"))
    body = head
    # The filler is a repeated, low-information record. Varying marker positions
    # keep the archive prefix identical across depths. No prior answers are appended.
    cursor = 0
    for pos, item in sorted(markers):
        if pos > k * 1024 - 500:
            break
        length = (pos - cursor) // 8
        body += " normal steady dry quiet still stable uniform calm" * length
        body += "\n" + item
        cursor += length * 8 + 15
    names = [x[0] for x in keys(k)]
    return request(
        body
        + "\nUse the record_values tool once. Set early, middle, late respectively to the exact values recorded for "
        + ", ".join(names)
        + ".",
        maximum=192,
        tools=[function("record_values", ["early", "middle", "late"])],
    )


def k_offset(d):
    return d * 32 + 19


def depth(client, k):
    body = long_case(k)
    target = k * 1024 - 256
    n = client.count(body)
    text = body["messages"][0]["content"]
    stem, end = text.rsplit("\nUse the record_values", 1)
    require(abs(n - target) < max(1024, target // 8), "filler tokenization changed")
    if n > target:
        # Remove only complete padding elements before the last marker.
        stem, marker = stem.rsplit("\nRecord ", 1)
        tail = " normal steady dry quiet still stable uniform calm"
        while n > target and stem.endswith(tail):
            stem = stem[: -len(tail)]
            n -= 8
        stem += "\nRecord " + marker
    require(n <= target, "insufficient terminal padding")
    body["messages"][0]["content"] = (
        stem + " z" * (target - n) + "\nUse the record_values" + end
    )
    prompt, r = client.render(body)
    r["positions"] = [
        len(client.tokenize(prompt[: prompt.index(name)])) for name, _ in keys(k)
    ]
    r["requested_k"] = k
    r["request_sha256"] = digest(compact(body))
    require(
        r["tokens"] + body["max_tokens"] <= min(k * 1024, client.m["slot_tokens"])
        and max(r["positions"]) > 0.8 * r["tokens"],
        "depth outside bound",
    )
    return body, r


def effort_check(base, backend):
    with closing(Inspect(base, backend)) as c:
        before = c.counters()
        response = {}
        for effort in ("low", "medium", "high", "xhigh", "default", "off"):
            body = request("How many?", effort, 316)
            if effort == "default":
                del body["chat_template_kwargs"], body["reasoning_budget_tokens"]
            c.request(
                "POST",
                "/apply-template",
                compact(body).encode(),
                {"Content-Type": "application/json"},
            )
            res = c.getresponse()
            raw = json.loads(res.read())
            response[effort] = dict(
                status=res.status,
                render=digest(raw["prompt"]) if "prompt" in raw else None,
            )
        require(before == c.counters(), "render generation drift")
        save(base / "private" / f"efforts-{backend}.json", response)
        print(compact(response))


def preflight(base, backend, depths):
    with closing(Inspect(base, backend)) as c:
        before = c.counters()
        caps = c.props["chat_template_caps"]
        probe = dict(
            backend=backend,
            before=before,
            levels=caps["reasoning_effort_levels"],
            rejected=caps["reasoning_effort_rejected"],
            short={},
            history=[],
            depth=[],
        )
        for name, b in short_cases():
            _, probe["short"][name] = c.render(b)
        for keep in (True, False):
            b = request("Repeat the earlier value.", "low", 316, 768)
            b["chat_template_kwargs"]["preserve_thinking"] = keep
            b["messages"][:0] = [
                dict(role="user", content="What is 9+5?"),
                dict(
                    role="assistant",
                    content="14",
                    reasoning_content="historical-why-97",
                ),
            ]
            prompt, r = c.render(b)
            probe["history"].append(
                dict(preserve=keep, found="historical-why-97" in prompt, **r)
            )
        for k in depths:
            _, r = depth(c, k)
            probe["depth"].append(r)
            print(compact(r), flush=True)
        require(before == c.counters(), "generation counters changed")
        save(base / "private" / f"preflight-{backend}.json", probe)


def submit(base, backend, label, cases, slots=1):
    old = status(base)
    path = base / "private" / (label + ".json")
    require(not path.exists(), "duplicate label")
    with closing(sqlite3.connect(f"file:{base / LEDGER}?mode=ro", uri=True)) as db:
        require(
            all(
                not db.execute(
                    "SELECT 1 FROM entries WHERE source='direct' AND ticket=? AND backend=?",
                    (case["label"], backend),
                ).fetchone()
                for case in cases
            ),
            "duplicate controls",
        )
    workers = sorted({case.get("worker", 0) for case in cases})
    with_clients = {i: Inspect(base, backend, i) for i in workers}
    try:
        before = {i: c.counters() for i, c in with_clients.items()}
        require(
            all(
                x["requests_processing"] == x["requests_deferred"] == 0
                for x in before.values()
            ),
            "server not idle",
        )
        batch = base / "private" / (label + "-request.json")
        save(batch, cases)
        result = cli(
            base / LEDGER,
            "provider-probe",
            batch,
            "--backend",
            backend,
            "--allow-loopback",
            "--slots",
            slots,
            env=child_env(base, backend),
        )
        new = status(base)
        # Long generations can outlast the inspection connection keepalive.
        for c in with_clients.values():
            c.close()
        after = {i: c.counters() for i, c in with_clients.items()}
        save(path, dict(before=before, after=after, **result))
        require(
            new["charged"][0] - old["charged"][0] == len(cases), "lost provider grant"
        )
        for r in sorted(result["results"], key=lambda row: row["entry"]):
            print(
                r["entry"],
                r["label"],
                r["http"],
                r["finish"],
                r["measured"],
                (r["usage"] or {}).get("completion_tokens"),
                r["elapsed_us"] // 1000,
                flush=True,
            )
        return result
    finally:
        for c in with_clients.values():
            c.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("backend", choices=PROFILES)
    p.add_argument(
        "action",
        choices=[
            "render",
            "effort",
            "short",
            "depth",
            "parallel",
            "cancel",
            "oversize",
        ],
    )
    p.add_argument("items", nargs="*")
    p.add_argument("--authorize-local-generation", action="store_true")
    args = p.parse_args()
    os.umask(0o077)
    b = args.base.resolve()
    m = args.backend
    if args.action == "effort":
        return effort_check(b, m)
    if args.action == "render":
        return preflight(b, m, [int(x) for x in args.items])
    require(args.authorize_local_generation, "generation requires authorization")
    status(b)
    label = "-".join([m, args.action] + args.items)

    def probe(name, body, **kw):
        return dict(label=name, body=compact(body), **kw)

    if args.action == "short":
        data = dict(short_cases())
        cases = [probe(x, data[x]) for x in args.items]
    elif args.action == "depth":
        k = int(args.items[0])
        require(k in DEPTHS, "invalid depth")
        with closing(Inspect(b, m)) as c:
            body, r = depth(c, k)
            prior = json.loads((b / "private" / f"preflight-{m}.json").read_text())
            require(
                any(d["request_sha256"] == r["request_sha256"] for d in prior["depth"]),
                "unqualified depth",
            )
        if len(args.items) == 1:
            cases = [probe(f"depth-{k}", body)]
        else:
            n = int(args.items[1])
            require(n in (1, 2, 4) and m == "mac", "invalid depth placement")
            # The 8 Ki token controls start cold at every concurrency. The
            # later depth sweep intentionally extends the cached prefix.
            body["cache_prompt"] = k != 8
            cases = [probe(f"depth-{k}-{n}-{i}", body, worker=i) for i in range(n)]
    elif args.action == "parallel":
        n = int(args.items[0])
        require(n in (1, 2, 4) and m == "mac", "invalid placement")
        cases = [
            probe(
                f"parallel-{n}-{i}",
                dict(dict(short_cases())["low316"], cache_prompt=False),
                worker=i,
            )
            for i in range(n)
        ]
    elif args.action == "cancel":
        cases = [
            probe(
                "cancel",
                request("Print the first 100 square numbers.", "high", 116, 256),
                cancel=True,
            )
        ]
    else:
        cases = [
            probe(
                "oversize",
                request(" x" * (PROFILES[m]["slot_tokens"] + 2), maximum=4),
                reject_context=True,
            )
        ]
    result = submit(
        b, m, label, cases, len(cases) if args.action in ("parallel", "depth") else 1
    )
    if args.action not in ("cancel", "oversize"):
        require(
            all(
                r["usage"] and r["usage"]["prompt_tokens"] == r["measured"]
                for r in result["results"]
            ),
            "unknown usage",
        )


if __name__ == "__main__":
    main()
