"""Opt-in, bounded, recoverable OTLP delivery outside the research scheduler."""

import argparse
from collections import Counter
from contextlib import closing
from decimal import Decimal
import fcntl
import http.client
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from urllib.parse import urlsplit

from projection import iso, compact, digest, direct, packet, project

ROOT = Path(__file__).resolve().parents[2]
MAX_PACKET = 32
MAX_BYTES = 384 * 1024
ENVIRONMENT = "collegium-qualification"


def values(s):
    return {a["key"]: a["value"]["stringValue"] for a in s["attributes"]}


def key(s):
    return s["traceId"], s["spanId"]


def credentials(path):
    keys = {"LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_BASE_URL"}
    result = {}
    for line in path.read_text().splitlines():
        k, _, v = line.partition("=")
        if k in keys:
            if k in result:
                raise ValueError("duplicate setting")
            result[k] = v.strip().strip("'\"")
    if set(result) != keys or not all(result.values()):
        raise ValueError("incomplete tracing credentials")
    address = urlsplit(result["LANGFUSE_BASE_URL"])
    if (
        address.scheme != "https"
        or address.username
        or address.password
        or not address.hostname
        or address.query
        or address.fragment
        or address.path not in ("", "/")
    ):
        raise ValueError("private HTTPS origin required")
    result["LANGFUSE_HOST"] = result["LANGFUSE_BASE_URL"]
    return address, result


class Langfuse:
    """No network redirects, environment discovery, payload printing or error-body forwarding."""

    def __init__(self, env_file, cli):
        self.address, self.cfg = credentials(env_file)
        self.cli = str(cli.resolve(strict=True))
        projects = self.read("projects", "list")["data"]
        if len(projects) != 1 or projects[0].get("name") != "collegium":
            raise ValueError("wrong Langfuse destination")
        self.project = projects[0]["id"]
        self.environment = ENVIRONMENT
        self.destination = digest(self.address.netloc + "/" + self.project)

    def read(self, *args):
        proc = subprocess.run(
            [self.cli, "api", *args, "--json"],
            capture_output=True,
            check=False,
            timeout=30,
            cwd="/",
            env=dict(PATH=os.environ["PATH"], **self.cfg),
        )
        if proc.returncode:
            raise RuntimeError("Langfuse read failed")
        result = json.loads(proc.stdout)
        if result.get("status") != 200:
            raise RuntimeError("unexpected API status")
        return result["body"]

    def observations(self, session):
        cursor = []
        for _ in range(100):
            data = self.read(
                "observations",
                "list",
                "--session-id",
                session,
                "--environment",
                self.environment,
                "--fields",
                "core,basic,metadata,model,usage,time,trace_context,io",
                "--limit",
                "100",
                *cursor,
            )
            yield from data["data"]
            after = data["meta"].get("cursor")
            if not after:
                return
            cursor = ["--cursor", after]
        raise RuntimeError("readback page bound reached")

    def send(self, body):
        connection = http.client.HTTPSConnection(
            self.address.hostname, self.address.port, timeout=12
        )
        try:
            try:
                connection.connect()
            except OSError:
                return "retry"
            connection.request(
                "POST",
                "/api/public/otel/v1/traces",
                body,
                headers={
                    "Content-Type": "application/json",
                    "x-langfuse-ingestion-version": "4",
                    "langfuse-project-id": self.project,
                    "Authorization": "Bearer " + self.cfg["LANGFUSE_SECRET_KEY"],
                },
            )
            response = connection.getresponse()
            data = response.read(65537)
            if response.status == 429:
                return "retry"
            if 400 <= response.status < 500:
                return "refused"
            if response.status != 200 or len(data) > 65536:
                return "uncertain"
            parsed = json.loads(data or b"{}")
            partial = parsed.get("partialSuccess", {})
            if int(partial.get("rejectedSpans", 0)) > 0 or partial.get("errorMessage"):
                return "uncertain"
            return "sent"
        except (OSError, http.client.HTTPException, ValueError):
            return "uncertain"
        finally:
            connection.close()


class Outbox:
    """Committed logs are the queue. Persist a delivery journal, never a second content store."""

    def __init__(self, db, client):
        self.db, self.client = db, client
        db.execute("PRAGMA synchronous=FULL")
        db.execute("""CREATE TABLE IF NOT EXISTS ack(
            destination TEXT, trace TEXT, span TEXT, fingerprint TEXT, status TEXT, attempts INTEGER,
            PRIMARY KEY(destination,trace,span))""")

    def ids(self, s):
        return (self.client.destination, *key(s))

    def state(self, s):
        row = self.db.execute(
            "SELECT fingerprint,status FROM ack WHERE destination=? AND trace=? AND span=?",
            self.ids(s),
        ).fetchone()
        if row and row[0] != digest(compact(s), 64):
            raise ValueError("projection changed for an existing observation")
        return row[1] if row else None

    def mark(self, spans, status, attempt=0):
        with self.db:
            self.db.executemany(
                """INSERT INTO ack VALUES (?,?,?,?,?,?)
                ON CONFLICT(destination,trace,span) DO UPDATE SET
                status=excluded.status, attempts=ack.attempts+excluded.attempts""",
                (
                    (*self.ids(s), digest(compact(s), 64), status, attempt)
                    for s in spans
                ),
            )

    def publish(self, spans, max_batches=256, simulate_lost_ack=False):
        counts = Counter()
        batch = []
        batches = 0
        size = 0

        def flush():
            payload = compact(packet(batch)).encode()
            if len(payload) > MAX_BYTES:
                raise ValueError("oversize telemetry packet")
            for i in range(3):
                self.mark(batch, "uncertain", 1)
                result = self.client.send(payload)
                if result == "sent" and simulate_lost_ack:
                    result = "uncertain"
                self.mark(batch, result)
                if result != "retry":
                    break
                if i < 2:
                    time.sleep(0.1 * (2**i))
            counts[result] += len(batch)
            return result == "sent"

        batch_keys = set()
        for s in spans:
            if key(s) in batch_keys:
                counts["skipped_pending"] += 1
                continue
            previous = self.state(s)
            if previous in ("sent", "verified", "uncertain"):
                counts["skipped_" + previous] += 1
                continue
            delta = len(compact(s).encode()) + 1
            if batch and (len(batch) >= MAX_PACKET or size + delta > MAX_BYTES - 1024):
                batches += 1
                if not flush() or batches >= max_batches:
                    counts["deferred"] += 1
                    return dict(counts)
                batch = []
                batch_keys.clear()
                size = 0
            batch_keys.add(key(s))
            batch.append(s)
            size += delta
        if batch:
            flush()
        return dict(counts)

    def readback(self, spans, strict=False):
        expected = {key(s): s for s in spans}
        sessions = {values(s)["langfuse.session.id"] for s in expected.values()}
        rows = {}
        duplicates = []
        unexpected = 0
        for session in sessions:
            for item in self.client.observations(session):
                oid = (item["traceId"], item["id"])
                if oid not in expected:
                    unexpected += 1
                    continue
                if oid in rows:
                    duplicates.append(oid)
                rows[oid] = item
        report = compare(expected, rows)
        report["duplicates"] = len(duplicates)
        report["unexpected"] = unexpected
        if not (
            duplicates
            or report["mismatch"]
            or report["missing"]
            or (strict and unexpected)
        ):
            # A lost acknowledgement is resolved by evidence of presence, never a blind replay.
            for s in expected.values():
                self.state(s)
            self.mark(expected.values(), "verified")
        return report


def compare(expected, rows):
    mismatched = []
    totals = [0, 0]
    source = [0, 0]
    agents = set()
    sessions = set()
    branches = set()
    generations = failed = unknown = 0
    for oid, s in expected.items():
        fields = values(s)
        obs = fields["langfuse.observation.type"]
        usage = json.loads(fields.get("langfuse.observation.usage_details", "{}"))
        if obs == "generation":
            source[0] += usage.get("input", 0)
            source[1] += usage.get("output", 0)
        if oid not in rows:
            continue
        item = rows[oid]
        meta = item.get("metadata") or {}
        bad = []

        def check(key, ok, bad=bad):
            if not ok:
                bad.append(key)

        check("name", item.get("name") == s["name"])
        if fields["langfuse.environment"] in (
            "collegium-ii-b",
            "collegium-ii-c0",
            "collegium-ii-c0-model-screening",
            "collegium-inkling-budget",
            "collegium-swift-inkling",
        ):
            check(
                "environment", item.get("environment") == fields["langfuse.environment"]
            )
        for tag in ("start", "end"):
            check(
                tag,
                item.get(tag + "Time")
                == iso(int(s[tag + "TimeUnixNano"]) // 1_000_000),
            )
        check("type", item.get("type") == obs.upper())
        check("parent", item.get("parentObservationId") == s.get("parentSpanId"))
        check("session", item.get("sessionId") == fields["langfuse.session.id"])
        check("user", item.get("userId") == fields["langfuse.user.id"])
        check("level", item.get("level") == fields["langfuse.observation.level"])
        check("trace", item.get("traceName") == fields["langfuse.trace.name"])
        for port in ("input", "output"):
            approved = fields.get("langfuse.observation." + port)
            actual_port = item.get(port)
            if approved is None:
                check("no-" + port, actual_port is None)
            else:
                check(
                    "details-" + port,
                    actual_port == approved or actual_port == json.loads(approved),
                )
        for k, v in fields.items():
            if k.startswith("langfuse.observation.metadata."):
                tag = k.rsplit(".", 1)[1]
                stored = meta.get(tag)
                same = str(stored) == v
                if tag in ("predicted_ms", "prompt_ms") and type(stored) in (
                    int,
                    float,
                ):
                    # v4 parses JSON scalars, e.g. the string 3086.0 returns as integer 3086.
                    same = Decimal(str(stored)) == Decimal(v)
                check("meta." + tag, same)
        sessions.add(item.get("sessionId"))
        branches.add(meta.get("branch"))
        if obs == "generation":
            generations += 1
            agents.add(item.get("userId"))
            failed += int(item.get("level") == "ERROR")
            unknown += int(not usage)
            check(
                "model", item.get("model") == fields["langfuse.observation.model.name"]
            )
            requested = json.loads(fields["langfuse.observation.model.parameters"])
            # Langfuse v4 represents boolean model parameters as lowercase strings.
            actual_params = item.get("modelParameters") or {}
            expected_params = {
                k: (str(v).lower() if type(v) is bool else v)
                for k, v in requested.items()
            }
            check("parameters", actual_params == expected_params)
            actual = item.get("usageDetails") or {}
            check(
                "usage",
                all(
                    actual.get(k, 0) == usage.get(k, 0)
                    for k in ("input", "output", "total")
                ),
            )
            check("cost", item.get("totalCost") in (None, 0))
            check(
                "ttft",
                item.get("completionStartTime")
                == fields.get("langfuse.observation.completion_start_time"),
            )
            totals[0] += actual.get("input", 0)
            totals[1] += actual.get("output", 0)
        if bad:
            mismatched.append(bad)
    return dict(
        expected=len(expected),
        seen=len(rows),
        traces=len({k[0] for k in rows}),
        sessions=len(sessions),
        missing=len(set(expected) - set(rows)),
        mismatch=len(mismatched),
        mismatch_fields=dict(Counter(k for b in mismatched for k in b)),
        branches=len(branches),
        identities=len(agents),
        generations=generations,
        failed=failed,
        unknown=unknown,
        local_usage=source,
        observed_usage=totals,
        observation_digest=digest(compact(sorted(rows)), 64),
    )


def sources(args):
    ledger = args.phase
    manifest = None
    diagnostic = False
    swift = False
    panel = None
    if ledger:
        with closing(
            sqlite3.connect(ledger.resolve().as_uri() + "?mode=ro", uri=True)
        ) as db:
            manifest = json.loads(
                db.execute("SELECT manifest FROM deployment").fetchone()[0]
            )
            version = db.execute("PRAGMA user_version").fetchone()[0]
            diagnostic, swift = version == 5, version == 6
            if diagnostic or swift:
                name = "swift-inkling" if swift else "inkling-budget"
                plan = json.loads((ROOT / f"deploy/mac/screen/{name}.json").read_text())
                if manifest != plan or args.direct or args.measurements:
                    raise ValueError("unapproved continuation telemetry")
                funded = {
                    k: (arm, q, sha)
                    for k, arm, q, sha in db.execute(
                        "SELECT id,source,ticket,digest FROM entries WHERE ended IS NOT NULL"
                    )
                }
                if swift:
                    if not db.execute("SELECT 1 FROM closure").fetchone():
                        raise ValueError("unsealed comparison")
                    panel = json.loads(
                        (ledger.parent / "verification/generations.json").read_text()
                    )
                    if set(panel) != set(map(str, funded)):
                        raise ValueError("incomplete comparison telemetry")
        if args.direct:
            yield from direct(ledger, manifest)
    for file in args.databases:
        binary = os.environ["COLLEGIUM_BIN"]
        # Use the verified prefix even if an active writer commits between reads.
        check = json.loads(
            subprocess.check_output(
                [binary, "--db", file, "verify"], stderr=subprocess.DEVNULL
            )
        )
        raw = subprocess.check_output(
            [binary, "--db", file, "export"], stderr=subprocess.DEVNULL
        )
        events = list(map(json.loads, raw.splitlines()[: check["verified"]]))
        if events[-1]["hash"] != check["hash"]:
            raise RuntimeError("research head changed")
        if check["summary"]["pending"]:
            # Only closed boundaries are eligible. The next pass can pick up the wave.
            last = max(
                i
                for i, e in enumerate(events)
                if e["kind"] == "state.commit" and e["data"]["quiescent"]
            )
            events = events[: last + 1]
        pins = {
            e["data"]["llama"]["manifest_sha256"]
            for e in events
            if e["kind"] == "model.selected" and e["data"].get("llama")
        }
        if swift and not any(e["kind"] == "branch.created" for e in events):
            if pins != {digest(compact(manifest), 64)}:
                raise ValueError("wrong fresh comparison campaign")
            cut = 0
            stage = next(e for e in events if e["kind"] == "state.commit")["data"][
                "patch"
            ][0]["value"]["config"]["study"]["stage"]
        elif diagnostic or swift:
            cut = manifest["parent"]["sequence"]
            if pins != {manifest["parent"]["manifest_sha256"]} or len(events) < cut + 3:
                raise ValueError("wrong source campaign")
            if events[cut + 1]["data"].get("manifest_sha256") != digest(
                compact(manifest), 64
            ):
                raise ValueError("unverified continuation deployment")
            stage = events[cut + 1]["data"]["study"]["stage"]
        if diagnostic or swift:
            if swift and stage not in {v[0] for v in funded.values()}:
                raise ValueError("unfunded comparison arm")
            for e in events[cut:]:
                if e["kind"] == "provider.dispatch":
                    d = e["data"]
                    if funded.get(d["entry"]) != (stage, e["cause"], d["sha256"]):
                        raise ValueError("unmatched diagnostic grant")
        elif any(
            e["kind"] == "treatment.changed" and "manifest_sha256" in e["data"]
            for e in events
        ):
            raise ValueError("diagnostic needs its own meter")
        elif pins and (manifest is None or pins != {digest(compact(manifest), 64)}):
            raise ValueError("measured telemetry requires the matching phase manifest")
        yield from project(events, manifest, args.measurements, panel=panel)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "push", "reconcile"])
    parser.add_argument("databases", nargs="*", type=Path)
    parser.add_argument("--phase", type=Path)
    parser.add_argument("--direct", action="store_true")
    parser.add_argument(
        "--strict-sessions",
        action="store_true",
        help="Require complete observation sets, including every branch.",
    )
    parser.add_argument(
        "--measurements",
        action="store_true",
        help="Include typed synthetic measurements, trajectories and numeric claim vectors.",
    )
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--cli", type=Path)
    parser.add_argument("--outbox", type=Path)
    parser.add_argument("--cycles", type=int, default=1)
    parser.add_argument(
        "--lose-first-ack", action="store_true", help="Controlled qualification failure"
    )
    args = parser.parse_args()
    os.umask(0o077)
    if not args.databases and not (args.direct and args.phase):
        parser.error("specify research databases or --direct with --phase")
    if args.action == "check":
        ids = Counter(key(s) for s in sources(args))
        print(
            json.dumps(
                dict(observations=len(ids), copied_prefix=sum(ids.values()) - len(ids))
            )
        )
        return 0
    if not args.outbox or not args.cli or not 1 <= args.cycles <= 600:
        parser.error("live actions require --outbox and --cli and 1..600 cycles")
    client = Langfuse(args.env_file, args.cli)
    if args.phase:
        with closing(
            sqlite3.connect(args.phase.resolve().as_uri() + "?mode=ro", uri=True)
        ) as ledger:
            version = ledger.execute("PRAGMA user_version").fetchone()[0]
            if version == 2:
                client.environment = "collegium-ii-b"
            elif version == 3:
                client.environment = "collegium-ii-c0"
            elif version == 4:
                client.environment = "collegium-ii-c0-model-screening"
            elif version == 5:
                client.environment = "collegium-inkling-budget"
            elif version == 6:
                client.environment = "collegium-swift-inkling"
    with args.outbox.open("ab") as file, closing(sqlite3.connect(args.outbox)) as db:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        box = Outbox(db, client)
        bad = False
        for i in range(args.cycles):
            if i:
                time.sleep(2)
            if args.action == "push":
                result = box.publish(
                    sources(args), simulate_lost_ack=args.lose_first_ack and i == 0
                )
                bad = any(
                    k in result
                    for k in (
                        "retry",
                        "uncertain",
                        "refused",
                        "deferred",
                        "skipped_uncertain",
                    )
                )
            else:
                result = box.readback(sources(args), strict=args.strict_sessions)
                bad = any(result[k] for k in ("missing", "mismatch", "duplicates")) or (
                    args.strict_sessions and bool(result["unexpected"])
                )
            print(json.dumps(result, sort_keys=True), flush=True)
            if args.action == "reconcile" and not bad:
                break
            if args.action == "push" and ("refused" in result or "retry" in result):
                break
    return int(bad)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        # Never log error bodies, command arguments, arbitrary headers or config.
        print(
            "Telemetry operation failed ("
            + type(exc).__name__
            + "). Inspect local journal.",
            file=sys.stderr,
        )
        raise SystemExit(2)
