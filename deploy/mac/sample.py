"""Mac-only sampler. Execute in the private launcher directory. No process arguments or logs."""

import json
import plistlib
import re
import subprocess
import sys
import time
from pathlib import Path


def capture(*args):
    return subprocess.check_output(list(args))


def sample():
    gpu = {}
    for item in plistlib.loads(
        capture("ioreg", "-ar", "-c", "IOAccelerator", "-d", "1")
    ):
        stats = item.get("PerformanceStatistics", {})
        key = item["IORegistryEntryID"]
        if "vramFreeBytes" in stats:
            gpu.setdefault(
                key,
                dict(
                    free_mib=round(stats["vramFreeBytes"] / 2**20, 1),
                    busy_pct=stats.get("Device Utilization %"),
                ),
            )
    rss = {}
    for path in Path.cwd().glob("*.pid"):
        if re.fullmatch("mac[0-3]|deep", path.stem):
            pid = path.read_text().strip()
            if pid.isdigit():
                try:
                    data = capture("ps", "-p", pid, "-o", "rss=,comm=").decode().split()
                except subprocess.CalledProcessError:
                    continue
                if data and data[-1].endswith("/llama-server"):
                    rss[path.stem] = round(int(data[0]) / 1024, 1)
    swap = capture("sysctl", "-n", "vm.swapusage").decode()
    return dict(
        at_ms=time.time_ns() // 10**6,
        process_rss_mib=rss,
        gpu_registry_order=list(gpu.values()),
        swap_mib=float(re.search(r"used =\s*([0-9.]+)M", swap)[1]),
    )


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    if not 1 <= count <= 4800:
        raise ValueError("sampler bound")
    for i in range(count):
        if i:
            time.sleep(10)
        obs = sample()
        print(json.dumps(obs), flush=True)
        if not obs["process_rss_mib"]:
            break
