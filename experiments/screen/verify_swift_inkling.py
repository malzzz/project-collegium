"""Independent release arithmetic. Standard library only, no credentials or provider."""

import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "docs/qualification/data/swift-inkling"


def require(check, where):
    if not check:
        raise ValueError(where)


def check(folder=DATA):
    def read(name):
        return json.loads((folder / (name + ".json")).read_text())

    def table(name):
        with (folder / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    def indexed(name):
        records = table(name)
        by = {int(r["entry"]): r for r in records}
        require(len(by) == len(records), name + " duplicate")
        return by

    plan = json.loads((ROOT / "deploy/mac/screen/swift-inkling.json").read_text())
    pin = hashlib.sha256(
        json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    audit = read("accounting")
    end = audit["seal"]
    cut = read("boundary")
    require(
        all(cut[k] == v for k, v in plan["parent"].items())
        and [
            cut[k]
            for k in (
                "sequence",
                "unique_measurements",
                "identifiable",
                "compatible_pairs",
                "supported",
                "pending_receipts",
                "completion",
            )
        ]
        == [141, 17, 16, 1, 0, 16, 4987],
        "prefix",
    )
    require(
        end["manifest_sha256"] == pin
        and end["closed"]
        and end["series"] == plan["series"]
        and end["wall_limit_ms"] == 5400000
        and end["limits"] == [112, 8000000, 320000, 18000000]
        and audit["closure_ms"] - audit["origin_ms"]
        == end["wall_ms"]
        <= end["wall_limit_ms"]
        and not any(
            end[k] for k in ("unknown", "active", "pending", "overspent_attempts")
        ),
        "closure",
    )
    records = indexed("attempts")
    booking = indexed("reservations")
    calls = indexed("service")
    renders = indexed("renders")
    native = {r["entry"]: r for r in read("native")}
    require(
        set(records)
        == set(booking)
        == set(renders)
        == set(native)
        == set(calls)
        == set(range(25, 25 + end["charged"][0])),
        "coverage",
    )
    grouped = defaultdict(list)
    totals = [0] * 4
    earned = defaultdict(set)
    statements = defaultdict(list)
    for c in table("statements"):
        statements[int(c["entry"])].append(c)
    prev = []
    exposure = Counter()
    for i, p in records.items():
        stage = p["stage"]
        k = plan["openings"][stage]
        profile = plan["profiles"][k["backend"]]
        first = not grouped[stage]
        b, v, r, n = booking[i], calls[i], renders[i], native[i]
        x, y = int(p["context"]), int(p["generated"])
        duration = int(b["end_ms"]) - int(b["start_ms"])
        require(
            p["ticket"] == b["grant"]
            and v["stage"] == r["stage"] == n["stage"] == b["stage"] == stage
            and profile["gpu_index"] == int(b["gpu"]) == int(v["device"])
            and v["model"] == k["backend"]
            and b["stage"] == p["stage"],
            "identity",
        )
        require(
            x
            == int(r["tokens"])
            == int(v["measured"])
            == int(v["cached"]) + int(v["fresh"])
            and int(p["new_input"]) == int(v["fresh"])
            and int(v["completion"]) == y <= 8192
            and int(p["reserved"])
            == int(p["debit"]) + int(p["refund"])
            == x + 8192
            <= 131072
            and int(p["debit"]) == x + y
            and int(p["charged_ms"]) == int(v["elapsed_ms"]) == duration
            and 0 < duration <= int(v["reserved_ms"]) == 610000
            and int(b["start_ms"]) + 730000 <= 5400000
            and r["request"] == p["request_hash"]
            and not int(v["truncated"]),
            "settled charge",
        )
        if first:
            require(
                int(v["cached"]) == 0 and r["request"] == k["sha256"], "cold opening"
            )
            if stage.startswith("H"):
                require(
                    r["token_sha256"] == cut["opening_tokens_sha256"]
                    and int(p["receipts"]) == 16,
                    "stock exposure",
                )
        active = [j for j in prev if int(booking[j]["end_ms"]) > int(b["start_ms"])]
        require(
            1 + len(active) == int(b["active"]) <= 4
            and all(booking[j]["gpu"] != b["gpu"] for j in active),
            "slot",
        )
        expected = [
            totals[0] + 1,
            totals[1] + x,
            totals[2] + 8192 + sum(8192 - int(records[j]["generated"]) for j in active),
            totals[3]
            + 610000
            + sum(610000 - int(records[j]["charged_ms"]) for j in active),
        ]
        require(
            all(u <= w for u, w in zip(expected, end["limits"], strict=True))
            and expected[1:]
            == [
                int(b[z]) for z in ("input_reserved", "output_reserved", "ms_reserved")
            ],
            "overlap price",
        )
        arm = grouped[stage]
        require(
            sum(int(q["generated"]) for q in arm) + 8192
            == int(b["world_reserved"])
            <= k["output"]
            and len(arm) < k["attempts"]
            and int(p["retained"]) == exposure[stage] + (3 if stage[0] in "HM" else 0),
            "arm ceiling",
        )
        require(
            n["task"] == int(v["task"])
            and n["status"] == p["terminal"]
            and (p["finish"] == "length") == ("EOS" not in n["server_stop"]),
            "native join",
        )
        thoughts = [s for s in n["blocks"] if s["kind"] == "content_thinking"]
        if p["thought"]:
            require(
                sum(s["interior"] for s in thoughts)
                == int(p["thought"])
                == n["thinking_interior"]
                <= y
                and len(thoughts) == int(p["blocks"])
                and all(
                    1 <= s["header"] < s["marker"] <= y
                    and (
                        s["end"] is None or s["end"] - s["marker"] - 1 == s["interior"]
                    )
                    for s in thoughts
                ),
                "interior",
            )
        ok = int(p["accepted"])
        require(
            (
                ok
                and int(p["committed"]) + int(p["denied"])
                == int(p["parsed"])
                == int(p["staged"])
                and not int(p["broken"])
            )
            or (
                not ok
                and not int(p["committed"])
                and not int(p["denied"])
                and int(p["failed_charge"]) == y
            ),
            "atomic admission",
        )
        for c in statements[i]:
            require(c["run"] == stage, "claim arm")
            if (
                int(c["correct"])
                and not int(c["negative"])
                and c["primary"] in ("direct", "indirect")
            ):
                require(int(c["full_path"]), "certificate")
                earned[stage].add((c["operation"], c["source"]))
        if stage[0] != "K":
            require(
                len(earned[stage])
                == int(p["supported"])
                <= int(p["acquired"])
                <= int(p["complete_path"])
                <= 16,
                "grade",
            )
        arm.append(p)
        exposure[stage] += ok
        require(
            exposure[stage] == int(p["turn"]) and len(arm) == int(p["attempt"]), "step"
        )
        for k1, k2 in (
            ("generated", "output"),
            ("charged_ms", "occupancy_ms"),
            ("context", "logical"),
            ("new_input", "fresh"),
            ("thought", "thinking"),
        ):
            if p[k2]:
                require(sum(int(z[k1]) for z in arm) == int(p[k2]), "curve " + k2)
        prev.append(i)
        totals = [a + c for a, c in zip(totals, [1, x, y, duration], strict=True)]
    require(totals == end["charged"] and totals[:3] == end["observed"], "bill")
    require(
        set(grouped) == set(plan["openings"])
        and all(r["receipt"] == "1" for r in table("checks"))
        and sum(int(p["committed"]) for p in records.values())
        == len(table("tool_schema"))
        and all(
            r["check"] == "valid" and r["discarded"] == "0"
            for r in table("tool_schema")
        ),
        "receipt or tool cross-check",
    )
    require(
        sum(int(p["new_input"]) for p in records.values()) == audit["total"]["fresh"]
        and audit["total"]["fresh"] + audit["total"]["cached"] == totals[1]
        and audit["peak"] == max(int(p["active"]) for p in booking.values())
        and all(p["sampled_slot"] == "1" for p in calls.values()),
        "cache and active slots",
    )
    jobs = {int(j["entry"]): j for j in table("computations")}
    require(
        len(jobs) == sum(r["tool"] == "compute" for r in table("tool_schema"))
        and all(
            r["outputs_matched"] == r["environment_matched"] == "1"
            for r in jobs.values()
        ),
        "job replay",
    )
    for item in table("effort"):
        s = item["stage"]
        opening = grouped[s][0]
        j = jobs[int(item["entry"])]
        require(
            opening["entry"] == item["entry"]
            and opening["generated"] == item["output"]
            and item["effort"] == plan["openings"][s]["effort"]
            and int(item["seed"]) == plan["openings"][s]["seed"]
            and item["checked_correct"] == j["checked_correct"]
            and item["exit_code"] == j["exit_code"],
            "effort comparison",
        )
    for pair in table("matched"):
        if int(pair["attempt"]) == 1:
            require(
                int(pair["same_other_bytes"]) == int(pair["same_messages_tools"]) == 1
                and int(pair["same_render"])
                == int(pair["same_tokens"])
                == int(pair["right"][0] != "M"),
                "contrast",
            )
    for r in table("landmarks"):
        curve = grouped[r["stage"]]
        axis = r["axis"]
        n = int(r["target"])
        reached = int(curve[-1][axis]) >= n
        candidates = [z for z in curve if int(z[axis]) <= n and reached]
        point = (
            next(
                (z for z in candidates if int(z["turn"]) == n and z["accepted"] == "1"),
                None,
            )
            if axis == "turn"
            else (candidates[-1] if candidates else None)
        )
        require(
            int(r["reached"]) == int(reached)
            and all(
                r[k] == (point[k] if point else "")
                for k in ("entry", "output", "turn", "supported", "acquired")
            ),
            "longitudinal observation",
        )
    require(
        {"A0", "A1", "A2", "A3"} <= set(grouped)
        and ("M0" in grouped) == ("M1" in grouped),
        "paired arms",
    )
    for name in ("fresh", "history", "maximum"):
        if not (folder / (name + ".csv")).exists():
            continue
        for a in table(name):
            stage = a["stage"]
            points = grouped[stage]
            prefix = 0 if name == "fresh" else 4987
            last = points[-1]
            require(
                int(a["prior_output"]) == prefix
                and a["turns"] == last["turn"]
                and int(a["calls"]) == len(points)
                and all(
                    a[k] == last[k]
                    for k in (
                        "supported",
                        "output",
                        "occupancy_ms",
                        "thinking",
                        "cached",
                        "fresh",
                        "logical",
                    )
                ),
                "endpoint",
            )
            done = next((p for p in points if int(p["supported"]) == 16), None)
            require(
                a["full_output"] == (done["output"] if done else "")
                and a["full_with_prefix"]
                == (str(int(done["output"]) + prefix) if done else ""),
                "discovery",
            )
            if name == "history":
                require(
                    sum(int(p["after"]) * int(p["accepted"]) for p in points) <= 1,
                    "post-solution horizon",
                )
            if name == "maximum":
                require(len(points) == 1, "diagnostic horizon")
    for row in table("cohorts"):
        cases = [t for t in table(row["suite"]) if t["model"] == row["model"]]
        require(
            len(cases) == int(row["arms"])
            and all(
                sum(int(t[k]) for t in cases) == int(row[k])
                for k in (
                    "turns",
                    "supported",
                    "output",
                    "logical",
                    "thinking",
                    "occupancy_ms",
                    "after_output",
                    "full_output",
                    "full_thinking",
                )
            )
            and int(row["full_output"]) + int(row["after_output"]) == int(row["output"])
            and int(row["full_thinking"]) + int(row["other_positions_to_full"])
            == int(row["full_output"]),
            "cohort costs",
        )
    trace = audit["trace"]
    require(
        trace["expected"] == trace["seen"] == trace["delivery_attempts"]
        and trace["generations"] == len(records)
        and trace["local_usage"] == trace["observed_usage"] == totals[1:3]
        and not any(
            trace[k] for k in ("missing", "unexpected", "duplicates", "mismatch")
        ),
        "delivery",
    )
    return dict(arms=len(grouped), charged=totals, observations=trace["seen"])


if __name__ == "__main__":
    print(json.dumps(check()))
