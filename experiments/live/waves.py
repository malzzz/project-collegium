"""Compute idle time at the synchronous barrier from a verified single-attempt run."""

from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median
from evidence import chain


def timings(path):
    events, _ = chain(path)
    per_round = {}
    by_ticket = {}
    finished = set()
    for event in events:
        kind, ticket, ms = event["kind"], event["cause"], event["at_ms"]
        if kind == "budget.reserved":
            reservation = event["data"]
            if reservation["retry"]:
                raise ValueError("retry waves require separate grouping")
            r = reservation["round"]
            wave = per_round.setdefault(r, dict(start=ms, ends=[]))
            by_ticket[ticket] = wave
        elif kind == "worker.finished":
            by_ticket[ticket]["ends"].append(ms)
            finished.add(ticket)
    if set(by_ticket) != finished:
        raise ValueError("missing worker timing")
    result = []
    for i, r in per_round.items():
        ends = r["ends"]
        last = max(ends)
        result.append(
            dict(
                round=i,
                agents=len(ends),
                last_finish_ms=last - r["start"],
                first_to_last_ms=last - min(ends),
                median_wait_ms=median(last - t for t in ends),
            )
        )
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    print(json.dumps(timings(parser.parse_args().path), indent=2))
