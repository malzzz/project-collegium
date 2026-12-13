"""Read integer task counts on the Mac. Never emit payloads, paths or line text."""

import json
import re
import sys
from pathlib import Path

LINE = re.compile(
    r"^\d+\.\d+\.\d+\.\d+ I slot\s+print_timing: id\s+0 \| task (\d+) \|\s+(prompt eval|eval|total) time\s*=\s+[0-9.]+ ms /\s*(\d+) tokens(?:\s|$)"
)
KEY = {"prompt eval": "fresh", "eval": "output", "total": "sum"}


def extract(lines):
    counts = {}
    for s in lines:
        if m := LINE.match(s):
            k = KEY[m[2]]
            record = counts.setdefault(m[1], {})
            if k in record:
                raise ValueError("duplicate task count")
            record[k] = int(m[3])
    return counts


if __name__ == "__main__":
    result = {}
    for name in sys.argv[1:]:
        if not re.fullmatch("deep|mac[0-3]", name):
            raise ValueError("invalid slot")
        with Path(name + ".log").open(errors="replace") as f:
            result[name] = extract(f)
    print(json.dumps(result))
