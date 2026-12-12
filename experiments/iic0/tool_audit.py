"""Compare emitted arguments to the schemas on the actual wire, before and after Pi."""

import json
import os
import subprocess
from pathlib import Path

from controls import compact, require
from diagnostics import wire_calls


def replay(probes):
    proc = subprocess.run(
        ["node", Path(__file__).with_name("schema.mjs")],
        input=compact(probes),
        text=True,
        capture_output=True,
        timeout=120,
        env={"PATH": os.environ["PATH"]},
    )
    require(proc.returncode == 0, "schema replay failed")
    return json.loads(proc.stdout)


def assess(rows, segments, activity):
    output = []
    probes = []
    entries = []
    costs = {r["entry"]: r for r in activity}
    for i in sorted(segments):
        r = rows[i]
        calls, broken = wire_calls(r["reply"])
        tools = json.loads(r["body"])["tools"]
        probes.append(dict(tools=tools, calls=calls))
        entries.append((i, broken))
    for (i, broken), item, verdicts in zip(
        entries, probes, replay(probes), strict=True
    ):
        activity = costs[i]
        failed = bool(activity.get("failed"))
        require(
            failed or (not broken and all(k == "valid" for k in verdicts)),
            "accepted batch failed independent schema replay",
        )
        for pos, (c, verdict) in enumerate(zip(item["calls"], verdicts, strict=True)):
            script = c["args"].get("script")
            known = {t["function"]["name"] for t in item["tools"]}
            output.append(
                dict(
                    run=segments[i],
                    entry=i,
                    position=pos,
                    tool=c["name"] if c["name"] in known else "unknown",
                    check=verdict,
                    discarded=failed,
                    script_bytes=len(script.encode())
                    if isinstance(script, str)
                    else None,
                )
            )
        if broken:
            output.append(
                dict(
                    run=segments[i],
                    entry=i,
                    position=None,
                    tool="unknown",
                    check="malformed",
                    discarded=failed,
                    count=broken,
                )
            )
    return output
