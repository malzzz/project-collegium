"""Remote process entry point in a fresh 0700 folder. No service installation."""

import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys


def main(key):
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    home = Path("/Users/malzzz")
    base = home / "macpro-llama/v1.1.1-tosh"
    binary = base / "build/bin/llama-server"
    root = Path.cwd()
    if (
        Path.home() != home
        or root.stat().st_mode & 0o777 != 0o700
        or not root.name.startswith("collegium-c0-screen-")
    ):
        raise ValueError("private deployment required")
    p = json.loads(Path("manifest.json").read_text())["profiles"][key]
    if hashlib.sha256(binary.read_bytes()).hexdigest() != p["server_sha256"]:
        raise ValueError("wrong engine")
    for part in p["shards"]:
        f = home / part["file"]
        if f.is_symlink() or f.stat().st_size != part["bytes"]:
            raise ValueError("checkpoint changed")
    gpu = p["gpu_index"]
    prefix = "mac" + str(gpu)
    socket = root / (prefix + ".sock")
    if os.path.lexists(socket):
        raise FileExistsError(socket)
    with open(prefix + ".pid", "x") as f:
        print(os.getpid(), file=f)
    args = [
        str(binary),
        "--model",
        str(home / p["shards"][0]["file"]),
        "--alias",
        p["alias"],
        "--host",
        str(socket),
        "--ctx-size",
        str(p["slot_tokens"]),
        "--timeout",
        str(p["deadline_ms"] // 1000),
    ]
    sampler = p["server_defaults"]
    args.extend(["--top-p", str(sampler["top_p"]), "--top-k", str(sampler["top_k"])])
    args += """--cors-origins localhost --offline --no-agent --no-webui --no-mmproj --no-warmup --metrics
       --jinja --reasoning-format deepseek --parallel 1 --no-kv-unified --no-context-shift
       --cache-ram 0 --ctx-checkpoints 8 --split-mode layer --fit off --flash-attn on
       --cache-type-k q8_0 --cache-type-v q8_0 --batch-size 2048 --ubatch-size 128
       --n-gpu-layers all --threads 4 --threads-batch 4 --n-predict 4096
       --temp 1 --min-p 0 --presence-penalty 0 --repeat-penalty 1""".split()
    verbosity = p.get("log_verbosity", 4)
    if verbosity not in (4, 5):
        raise ValueError("unsupported diagnostic level")
    args.extend(["--log-verbosity", str(verbosity)])
    with open(prefix + ".log", "xb") as log:
        os.dup2(log.fileno(), 1)
        os.dup2(log.fileno(), 2)
    # alarm survives exec on this host. Bound a disconnected operator session.
    remaining = int(sys.argv[2])
    if not 1 <= remaining <= 10800:
        raise ValueError("invalid remaining time")
    signal.alarm(remaining)
    os.execve(
        binary,
        args,
        dict(
            HOME=str(home),
            PATH="/usr/bin:/bin",
            GGML_METAL_DEVICE_INDEX=str(gpu),
            TOSH_FA_AMD="1",
        ),
    )


if __name__ == "__main__":
    main(sys.argv[1])
