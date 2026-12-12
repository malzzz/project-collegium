"""Extract only fixed numeric and categorical markers from the dedicated one-slot logs."""

import json
import re
import sys
from pathlib import Path

HEADER = re.compile(r"^(\d+)\.(\d+)\.(\d+)\.(\d+) [IW] (.*)$")
START = re.compile(
    r"slot\s+operator\(\): id\s+0 \| task (\d+) \| new prompt, n_ctx_slot = (\d+), n_keep = (\d+), task.n_tokens = (\d+)$"
)
END = re.compile(
    r"slot\s+release: id\s+0 \| task (\d+) \| stop processing: n_tokens = (\d+), truncated = (\d+)$"
)
CANCEL = re.compile(r"srv\s+stop: cancel task, id_task = (\d+)$")
BUDGET = re.compile(r"activated, budget=(\d+) tokens$")
META = {
    "deactivated (natural end)": "natural",
    "deactivated (the prompt closes the block)": "preclosed",
    "budget exhausted, forcing end sequence": "exhausted",
    "budget exhausted, waiting for UTF-8 completion": "deferred_utf8",
    "UTF-8 complete, now forcing end sequence": "utf8_done",
    "forced sequence complete, done": "forced",
    "budget=0, forcing immediately": "zero",
}


def extract(lines):
    rows = {}
    current = None
    for line in lines:
        m = HEADER.match(line.rstrip())
        if not m:
            continue
        at = ((int(m[1]) * 60 + int(m[2])) * 1000 + int(m[3])) * 1000 + int(m[4])
        text = m[5]
        if text.startswith("cmn  common_reaso: "):
            item = text.split(": ", 1)[1]
            if match := BUDGET.fullmatch(item):
                if current is not None:
                    raise ValueError("overlapping reasoning records")
                current = dict(requested=int(match[1]), start_us=at, markers=[])
            elif current is not None:
                if item in META:
                    current["markers"].append(META[item])
                elif item.startswith("re-activated on new start tag"):
                    current["markers"].append("restarted")
                else:
                    raise ValueError("unclassified reason boundary")
        elif match := START.fullmatch(text):
            task = int(match[1])
            if current is None or task in rows:
                raise ValueError("unexpected slot")
            current.update(
                task=task, slot=int(match[2]), keep=int(match[3]), prompt=int(match[4])
            )
            rows[task] = current
        elif match := CANCEL.fullmatch(text):
            rows[int(match[1])]["cancelled"] = True
        elif match := END.fullmatch(text):
            if not current or current["task"] != int(match[1]):
                raise ValueError("missing release")
            current.update(end_us=at, n_tokens=int(match[2]), truncated=int(match[3]))
            current = None
    return [v for v in rows.values() if "end_us" in v]


if __name__ == "__main__":
    data = {}
    for name in sys.argv[1:]:
        if not re.fullmatch("deep|mac[0-3]", name):
            raise ValueError("invalid slot")
        with Path(name + ".log").open(errors="replace") as f:
            data[name] = extract(f)
    print(json.dumps(data))
