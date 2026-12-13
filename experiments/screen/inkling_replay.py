"""Forensic SDK replay. No model, durable staging, tool execution or ledger mutation."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from inkling_budget import compact, digest, rows, require, content, cli
from diagnostics import wire_calls


def job_at_cut(base, row):
    require(
        row["source"] == "B1-R" and row["ticket"] == "q4", "only the registered repeat"
    )
    cfg = json.loads((base / "research/B1-R.json").read_text())
    cut = cli(base / "exact.sqlite", "inspect", "state")
    a = cut["agents"]["r0"]
    m = cfg["models"]["subject"]
    m["output"] = row["maximum"]
    m["llama"]["disable_cache"] = True
    p = cfg["profiles"]["scholar"]
    return dict(
        entries=a["entries"],
        model=m,
        prompt=content(json.loads(row["body"])["messages"][-1]),
        instruction=p["instruction"],
        tools=p["tools"],
        injections=[],
        projection=dict(
            history="M0",
            clarified=False,
            start=0,
            past=a["injections"],
            stable_system=True,
            blind_model=True,
        ),
    )


def sandbox(root):
    # Match Pi::sandbox. No experiment, model transport, credentials or writable mount.
    return [
        "/usr/bin/bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--setenv",
        "HOME",
        "/tmp",
        "--setenv",
        "PI_OFFLINE",
        "1",
        "--setenv",
        "PI_CODING_AGENT_DIR",
        "/tmp/pi",
        "--ro-bind",
        "/usr/lib",
        "/usr/lib",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--ro-bind",
        "/usr/lib64",
        "/usr/lib64",
        "--ro-bind",
        str(Path(shutil.which("node")).resolve()),
        "/node",
        "--ro-bind",
        str((root / "node_modules").resolve()),
        "/app/node_modules",
        "--ro-bind",
        str(root / "dist/worker.js"),
        "/app/worker.mjs",
        "--tmpfs",
        "/tmp",
        "--dev",
        "/dev",
        "--proc",
        "/proc",
        "--dir",
        "/work",
        "--chdir",
        "/work",
        "--",
        "/node",
        "--max-old-space-size=384",
        "/app/worker.mjs",
    ]


def replay(root, job, body, reply, delay, timeout=None):
    require(0 <= delay <= 360000, "bounded offline test")
    calls, broken = wire_calls(reply)
    require(not broken and len(calls) == 1, "expected one complete captured tool call")
    command = sandbox(root)
    if timeout is not None:
        command.append(f"--provider-timeout-ms={timeout}")
    with subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={},
    ) as proc:
        try:
            proc.stdin.write((compact(job) + "\n").encode())
            proc.stdin.flush()
            first = json.loads(proc.stdout.readline())
            require(
                first.get("kind") == "request" and first["body"] == body,
                "request drift",
            )
            # Model time is simulated by withholding the saved response. The worker
            # has no addressable provider. Collect local frames only, never settle.
            start = time.monotonic()
            time.sleep(delay / 1000)
            actual = round((time.monotonic() - start) * 1000)
            output, _ = proc.communicate(
                (compact(dict(sse=reply)) + "\n").encode(), timeout=30
            )
        finally:
            if proc.poll() is None:
                proc.kill()
    frames = [json.loads(line) for line in output.splitlines()]
    require(
        all(m["kind"] in ("tool", "complete", "failure") for m in frames),
        "unexpected frame",
    )
    proposed = [m["intent"] for m in frames if m["kind"] == "tool"]
    last = frames[-1]
    return dict(
        provider_timeout_ms=timeout,
        request_sha256=digest(body),
        reply_sha256=digest(reply),
        worker_sha256=digest((root / "dist/worker.js").read_bytes()),
        wait_ms=actual,
        requested_ms=delay,
        result=last["kind"],
        missing_finish="Stream ended without finish_reason" in last.get("message", ""),
        proposed=len(proposed),
        exact_call=proposed == calls,
        exit=proc.returncode,
    )


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("worker_root", type=Path)
    p.add_argument("--delay-ms", type=int, default=0)
    p.add_argument("--provider-timeout-ms", type=int)
    a = p.parse_args()
    r = rows(a.base)[33]
    print(
        compact(
            replay(
                a.worker_root.resolve(),
                job_at_cut(a.base, r),
                r["body"],
                r["reply"],
                a.delay_ms,
                a.provider_timeout_ms,
            )
        )
    )
