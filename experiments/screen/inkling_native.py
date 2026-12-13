"""Read only numeric decoder events from the pinned, single-slot private log."""

from collections import defaultdict, Counter
import re

from panel import require, digest, compact

LINE = re.compile(rb"^[0-9.]+ D slot +[a-z_]+: id +0 \| task (\d+) \| (.*)")
TOKEN = re.compile(rb"n_gen = (\d+), n_remaining = (-?\d+), next token: +(-?\d+)")
FINISH = re.compile(rb"stopped by (limit|EOS)\b")


def tasks(lines):
    """One sample per position, requiring continuity even on a length stop."""
    samples = defaultdict(list)
    reasons = defaultdict(list)
    for line in lines:
        m = LINE.match(line)
        if m is None:
            continue
        task = int(m[1])
        piece = TOKEN.match(m[2])
        if piece:
            pos, remaining, token = map(int, piece.groups())
            require(pos == len(samples[task]) + 1, "nonconsecutive native log")
            samples[task].append((remaining, token))
        if end := FINISH.match(m[2]):
            reasons[task].append(end[1].decode())
    return samples, reasons


def sections(ids, labels, eos):
    """One-based offsets. Payload excludes the boundary tokens and a terminal EOG."""
    mapping = {ids[0]: k for k, ids in labels.items()}
    require(
        len(mapping) == 5 and all(len(v) == 1 for v in labels.values()),
        "ambiguous delimiter",
    )
    events = []
    spans = []
    start = None
    payload = None
    malformed = False
    for i, n in enumerate(ids, 1):
        if n not in mapping:
            continue
        marker = mapping[n]
        events.append([i, marker])
        if marker == "message_model":
            malformed |= start is not None
            start = i
            payload = None
        elif marker == "end_message":
            if start is None or payload is None:
                malformed = True
            else:
                spans.append(
                    dict(
                        header=start,
                        kind=payload[0],
                        marker=payload[1],
                        end=i,
                        interior=i - payload[1] - 1,
                    )
                )
            start = None
            payload = None
        else:
            malformed |= start is None or payload is not None
            payload = (marker, i)
    if start is not None:
        if payload is not None:
            spans.append(
                dict(
                    header=start,
                    kind=payload[0],
                    marker=payload[1],
                    end=None,
                    interior=max(0, len(ids) - payload[1] - int(eos)),
                )
            )
        else:
            malformed = True
    return events, spans, malformed


def classify(sampled, stops, labels, row, finish, parsed, broken, visible):
    cap = row["maximum"]
    n = row["completion"]
    require(
        len(sampled) == n and all(cap - i == k for i, (k, _) in enumerate(sampled, 1)),
        "native log and remaining budget differ",
    )
    require(
        stops in (["EOS"], ["limit"], ["limit", "EOS"]),
        "missing or ambiguous server stop",
    )
    eos = "EOS" in stops
    require(
        (finish == "length") == (not eos) and ("limit" not in stops or n == cap),
        "API and slot finish disagreement",
    )
    ids = [t for _, t in sampled]
    markers, spans, malformed = sections(ids, labels, eos)
    thought = [s for s in spans if s["kind"] == "content_thinking"]
    tools = [s for s in spans if s["kind"] == "content_invoke_tool_json"]
    text = [s for s in spans if s["kind"] == "content_text"]
    closed = sum(x["end"] is not None for x in tools)
    last = spans[-1] if spans else None
    closed_thought = bool(thought) and all(t["end"] is not None for t in thought)
    if malformed:
        end = "ambiguous_markers"
    elif last and last["end"] is None:
        end = {
            "content_thinking": "open_reasoning",
            "content_text": "open_visible",
            "content_invoke_tool_json": "open_tool",
        }[last["kind"]]
    elif closed != parsed or broken or (bool(text) != bool(visible)):
        end = "parser_or_format_disagreement"
    elif tools:
        end = "closed_tool"
    elif text:
        end = "closed_visible"
    else:
        end = "closed_without_answer"
    # Descriptive within-block repetition only. Counting overlapping windows
    # avoids inferring a termination cause from a long answer.
    windows = Counter()
    for span in thought:
        start = span["marker"]
        content = ids[start : start + span["interior"]]
        windows.update(tuple(content[i : i + 64]) for i in range(len(content) - 63))
    return dict(
        interior_windows_64=sum(windows.values()),
        repeated_windows_64=sum(windows.values()) - len(windows),
        sample_sha256=digest(compact(ids)),
        server_stop="+".join(stops),
        status=end,
        markers=markers,
        blocks=spans,
        reasoning_closed=closed_thought if thought else None,
        last_reasoning_end=thought[-1]["end"] if thought else None,
        thinking_interior=sum(t["interior"] for t in thought)
        if not malformed
        else None,
        closed_calls=closed,
        native_actions=len(tools),
        text_blocks=len(text),
        parsed_action=bool(parsed),
        eog_id=ids[-1] if eos else None,
    )


def agreement(x, y):
    """Exact token prefix before the first difference, including native control tokens."""
    return next(
        (n for n, (a, b) in enumerate(zip(x, y)) if a[1] != b[1]), min(len(x), len(y))
    )
