"""Offline arithmetic and lineage checks on the compact II-C.0-E.1 evidence."""

from collections import defaultdict
import csv
import json

from panel import ROOT, compact, digest, require

DATA = ROOT / "docs/qualification/data/inkling-budget"


def check(folder=DATA):
    def read(name):
        return json.loads((folder / (name + ".json")).read_text())

    def table(name):
        with (folder / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    pin = json.loads((ROOT / "deploy/mac/screen/inkling-budget.json").read_text())
    boundary = read("boundary")
    require(
        all(boundary[k] == v for k, v in pin["parent"].items())
        and [x["latest_receipts"] for x in boundary["verified_entries"]]
        == [0, 1, 1, 16, 16]
        and sum(r["output"] for r in boundary["verified_entries"][:3]) == 4987
        and (
            boundary["unique_measurements"],
            boundary["compatible_pairs"],
            boundary["identifiable"],
            boundary["supported"],
        )
        == (17, 1, 16, 0),
        "wrong starting evidence",
    )
    bill = read("accounting")
    ledger = bill["seal"]
    require(
        ledger["manifest_sha256"] == digest(compact(pin))
        and ledger["closed"]
        and ledger["limits"] == [14, 2000000, 80000, 4500000]
        and ledger["wall_limit_ms"] == 4500000
        and ledger["wall_ms"] == bill["closure_ms"] - bill["origin_ms"] <= 4500000
        and not any(
            ledger[k] for k in ("unknown", "pending", "active", "overspent_attempts")
        )
        and bill["peak_active"] == 1
        and bill["speculative_drafts"] == 0,
        "meter closure",
    )
    events = table("attempts")
    arms = table("arms")
    slots = read("openings")
    profiles = pin["profiles"]["inkling"]
    requests = slots["checked_requests"]
    native = read("native")
    grouped = defaultdict(list)
    spent = [0] * 4
    scores = defaultdict(int)
    for c in table("filings"):
        scores[int(c["entry"])] += int(c["supported"])
    for i, (step, slot, observation) in enumerate(
        zip(events, requests, native, strict=True), 25
    ):
        key = step["arm"]
        cfg = pin["openings"][key]
        wire = slot["wire"]
        cap = cfg["maximum"]
        x = int(step["input"])
        y = int(step["output"])
        require(
            i == int(step["entry"]) == slot["entry"] == observation["entry"]
            and slot["slot"] == observation["task"]
            and 0 < y <= cap
            and wire["seed"] == cfg["seed"] == int(step["seed"])
            and wire["max_tokens"]
            == slot["active"]["n_predict"]
            == int(step["cap"])
            == cap
            and wire["chat_template_kwargs"] == {"reasoning_effort": "high"}
            and all(
                wire[k] == v and abs(slot["active"][k] - v) < 2e-8
                for k, v in profiles["server_defaults"].items()
                if k != "n_predict"
            )
            and slot["active"]["seed"] == cfg["seed"],
            "wire/profile disagreement",
        )
        require(
            x == int(step["cached"]) + int(step["fresh"])
            and x + cap == int(step["reserved"]) <= 131072
            and cap - y == int(step["refund"])
            and all(
                s + n <= l
                for s, n, l in zip(
                    spent, [1, x, cap, 610000], ledger["limits"], strict=True
                )
            ),
            "admission check",
        )
        if not grouped[key]:
            require(
                x == 10682
                and not wire["cache_prompt"]
                and not int(step["cached"])
                and slot["tokens_sha256"] == boundary["opening_tokens_sha256"]
                and step["request_sha256"] == cfg["sha256"],
                "non-matched opening",
            )
        require(
            step["native"] == observation["status"]
            and all(1 <= pos <= y for pos, label in observation["markers"])
            and (int(step["accepted"]) or int(step["committed"]) == 0),
            "incomplete action",
        )
        grouped[key].append(step)
        require(
            sum(int(s["output"]) for s in grouped[key])
            == int(step["cumulative_new"])
            == int(step["with_prefix"]) - 4987
            and sum(scores[int(s["entry"])] for s in grouped[key])
            == int(step["supported"]),
            "settlement drift",
        )
        spent = [
            s + v
            for s, v in zip(spent, [1, x, y, int(step["occupied_ms"])], strict=True)
        ]
    require(
        spent == ledger["charged"] and spent[:3] == ledger["observed"], "charged totals"
    )
    require(
        [a["arm"] for a in arms]
        == list(grouped)
        == list(pin["openings"])[: (4 if bill["optional_gate"]["allow"] else 2)],
        "unmatched order",
    )
    for arm in arms:
        k = arm["arm"]
        records = grouped[k]
        single = k.endswith("-R")
        require(
            len(records) == int(arm["calls"]) <= (1 if single else 5)
            and int(arm["turns"])
            == sum(int(r["accepted"]) for r in records)
            <= (1 if single else 4)
            and int(arm["output"]) == int(records[-1]["cumulative_new"]) <= 32768
            and int(arm["supported"]) == int(records[-1]["supported"]) <= 16,
            "endpoint",
        )
        for col, n in (("first_output", 1), ("complete_output", 16)):
            observed = next(
                (r["cumulative_new"] for r in records if int(r["supported"]) >= n), ""
            )
            require(observed == arm[col], "milestone mismatch")
    require(
        len({x["render_sha256"] for x in requests if x["entry"] in {25, 29, 33, 34}})
        == 1,
        "rendered openings differ",
    )
    native_by_id = {n["entry"]: n for n in native}
    for pair in slots["pairs"]:
        left, right = [grouped[k][0] for k in pair["arms"]]
        n, m = [native_by_id[int(s["entry"])] for s in (left, right)]
        require(
            pair["only_wire_change"] == "max_tokens"
            and pair["equal_tokens"]
            and pair["equal_render"]
            and pair["cache_n"] == [0, 0]
            and pair["identical_output_ids"]
            == (n["sample_sha256"] == m["sample_sha256"])
            and pair["generated_common_prefix"]
            == min(int(left["output"]), int(right["output"])),
            "sampled prefix drift",
        )
    replay = read("sdk-replay")
    slow = replay["archived-315"]
    repaired = replay["repair-315"]
    failed = grouped["B1-R"][0]
    require(
        len({r["reply_sha256"] for r in replay.values()}) == 1
        and all(
            r["request_sha256"] == failed["request_sha256"] for r in replay.values()
        )
        and slow["requested_ms"]
        == repaired["requested_ms"]
        == int(failed["occupied_ms"])
        and slow["missing_finish"]
        and not slow["exact_call"]
        and repaired["exact_call"]
        and replay["instant"]["exact_call"]
        and int(failed["pi_missing_finish"])
        and not int(failed["staged"])
        and int(failed["discarded"]) == 1,
        "timing replay drift",
    )
    require(
        all(
            int(v["environment_matched"]) and int(v["outputs_matched"])
            for v in table("computations")
        ),
        "sandbox reproduction",
    )
    trace = bill["trace"]
    require(
        trace["generations"] == spent[0]
        and trace["expected"] == trace["seen"]
        and trace["observed_usage"] == trace["local_usage"] == spent[1:3]
        and not any(
            trace[k] for k in ("missing", "duplicates", "mismatch", "unexpected")
        ),
        "trace drift",
    )
    return dict(new_charges=spent, branches=len(arms), observations=trace["seen"])


if __name__ == "__main__":
    print(compact(check()))
