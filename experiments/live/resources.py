"""Finite sampler for the authorized user unit only. Use over SSH on the inference host."""

import json
import os
import subprocess
import sys
import time

duration = int(sys.argv[1])
if not 1 <= duration <= 300:
    raise SystemExit("duration must be between 1 and 300 s")


def query(*args):
    return subprocess.check_output(args, text=True, timeout=3).strip()


pid = int(
    query("systemctl", "--user", "show", "-p", "MainPID", "--value", "collegium-qwen4")
)
socket = os.path.join(os.environ["XDG_RUNTIME_DIR"], "collegium-qwen4/server.sock")
start = time.monotonic()
while time.monotonic() - start < duration:
    with open(f"/proc/{pid}/status") as f:
        record = {
            s.split(":")[0]: int(s.split()[1])
            for s in f
            if s.startswith(("VmRSS:", "VmHWM:", "VmSwap:"))
        }
    gpu = query(
        "nvidia-smi",
        "--query-gpu=memory.used,utilization.gpu",
        "--format=csv,noheader,nounits",
    )
    record["gpu_mib"], record["gpu_pct"] = map(int, gpu.split(","))
    raw = query(
        "curl",
        "-fsS",
        "--max-time",
        "2",
        "--unix-socket",
        socket,
        "http://localhost/metrics",
    )
    metrics = {
        line.split()[0].removeprefix("llamacpp:"): float(line.split()[1])
        for line in raw.splitlines()
        if line.startswith("llamacpp:")
    }
    for k in (
        "requests_processing",
        "requests_deferred",
        "prompt_tokens_total",
        "tokens_predicted_total",
        "prompt_tokens_cached_total",
    ):
        record[k] = metrics[k]
    if record["requests_processing"] >= 4:
        record["slot_check"] = int(
            query(
                "curl",
                "-sS",
                "-o",
                "/dev/null",
                "-w",
                "%{response_code}",
                "--unix-socket",
                socket,
                "http://localhost/slots?fail_on_no_slot=1",
            )
        )
    record["at_ms"] = time.time_ns() // 1_000_000
    print(json.dumps(record), flush=True)
    time.sleep(0.2)
