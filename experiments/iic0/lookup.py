"""Synthetic series polling cost. No campaign files or endpoints are opened."""

import json
import sqlite3
import statistics
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

AGGREGATE = """SELECT count(*),coalesce(sum(max(measured,coalesce(prompt,measured))),0),
coalesce(sum(coalesce(completion,maximum)),0),coalesce(sum(CASE WHEN completion IS NULL THEN deadline ELSE max(ended-started,1) END),0),
coalesce(sum(overrun),0),count(*)-count(ended) FROM entries"""
COVER = "CREATE INDEX metering ON entries(source,worker,ended,measured,prompt,completion,maximum,deadline,started,overrun)"


def test(cx):
    times = []
    for _ in range(25):
        start = time.perf_counter_ns()
        row = cx.execute(AGGREGATE).fetchone()
        times.append((time.perf_counter_ns() - start) // 1000)
    plan = cx.execute("EXPLAIN QUERY PLAN " + AGGREGATE).fetchone()[3]
    return dict(
        rows=row[0],
        aggregate=row,
        median_us=statistics.median(times),
        p95_us=sorted(times)[23],
        plan=plan,
    )


def run():
    evidence = []
    with (
        TemporaryDirectory(dir=".") as d,
        closing(sqlite3.connect(Path(d) / "lookup.sqlite")) as cx,
    ):
        cx.execute(
            """CREATE TABLE entries(id INTEGER PRIMARY KEY, started INTEGER NOT NULL, source TEXT NOT NULL, ticket TEXT NOT NULL, body TEXT NOT NULL, digest TEXT NOT NULL, measured INTEGER NOT NULL, maximum INTEGER NOT NULL, deadline INTEGER NOT NULL, ended INTEGER, metrics TEXT, reply TEXT, prompt INTEGER, completion INTEGER, status TEXT, overrun INTEGER,backend TEXT,worker INTEGER,session INTEGER)"""
        )
        for n in (32, 128, 256):
            with cx:
                for _ in range(
                    cx.execute("select count(*) from entries").fetchone()[0], n
                ):
                    cx.execute(
                        "insert into entries values (NULL,10,'calibration','q',zeroblob(65000),'a',15000,4096,900000,22000,'{}',zeroblob(280000),15000,900,'ok',0,'mac',1,1)"
                    )
            evidence.append(test(cx))
        cx.execute(COVER)
        evidence.append(test(cx))
        if evidence[-1]["aggregate"] != evidence[-2]["aggregate"]:
            raise ValueError("meter changed")
    return evidence


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
