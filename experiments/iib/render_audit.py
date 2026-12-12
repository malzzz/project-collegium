"""Opt-in, private render audit. Only uses the non-generating allowlist from II-A."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import hashlib
import json
import os
import sys

from series import ROOT, MANIFEST, require
from q6_report import events, read_provider

sys.path.append(str(ROOT / "experiments/live"))
from render import LocalHTTP


def sha(data):
    return hashlib.sha256(data.encode()).hexdigest()


def audit(base, client):
    props = client.get("/props")
    require(
        props["build_info"] == MANIFEST["build"]
        and props["model_alias"] == MANIFEST["alias"]
        and sha(props["chat_template"]) == MANIFEST["template_sha256"],
        "deployment mismatch",
    )
    rows = read_provider(base)
    before = client.counters()
    exposures = {}
    for sub in ("q6", "research"):
        for db in sorted((base / sub).glob("*.sqlite")):
            history = events(db)
            entries = {
                e["cause"]: e["data"]["entry"]
                for e in history
                if e["kind"] == "provider.dispatch"
            }
            for e in history:
                if e["kind"] in ("message.exposed", "memory.exposed"):
                    exposures[e["hash"]] = (
                        entries[e["cause"]],
                        e["data"]["rendered"],
                        e["kind"],
                    )
    evidence = []
    counts = Counter()
    for i, r in rows.items():
        prompt = client.get("/apply-template", r["body"])["prompt"]
        ids = client.get(
            "/tokenize",
            json.dumps(dict(content=prompt, add_special=True, parse_special=True)),
        )["tokens"]
        require(len(ids) == r["measured"] == r["prompt"], "render mismatch")
        locations = []
        for h, (entry, text, kind) in sorted(exposures.items()):
            if entry != i:
                continue
            pos = prompt.rfind(text)
            require(pos >= 0, f"injection missing in {i}")
            counts[kind] += 1
            locations.append((h, pos))
        evidence.append((i, sha(prompt), sha(json.dumps(ids)), locations))
    require(
        sum(counts.values()) == len(exposures) and client.counters() == before,
        "coverage or occupancy mismatch",
    )
    return dict(
        requests=len(evidence),
        length_mismatches=0,
        located=counts,
        missed=0,
        unchanged_counters=True,
        locations_and_tokens_sha256=sha(json.dumps(evidence)),
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--authorize-render", action="store_true", required=True)
    args = p.parse_args()
    client = LocalHTTP(Path(os.environ["COLLEGIUM_SOCKET"]))
    try:
        print(json.dumps(audit(args.base.resolve(), client), indent=2))
    finally:
        client.close()
