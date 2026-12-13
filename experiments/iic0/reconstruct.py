"""Replay the actual accepted input sequence across cuts and check each local receipt."""

import json
from collections import Counter, defaultdict
from pathlib import Path

from controls import MANIFEST, compact, digest, require
from diagnostics import group, wire_calls
from history_audit import content, load, verify
from meter import parse
from service import common


def check_entry(row, dispatch, bucket, model, profile, manifest=MANIFEST):
    wire = dispatch["data"]
    require(
        row["ticket"] == dispatch["cause"]
        and row["digest"] == wire["sha256"]
        and row["body"] == wire["body"],
        "entry binding",
    )
    body = json.loads(row["body"])
    llama = model["llama"]
    for key in ("seed", "top_k", "top_p", "presence_penalty"):
        require(body[key] == llama[key], "sampling drift")
    require(
        llama["manifest_sha256"] == digest(compact(manifest))
        and body["model"] == model["id"]
        and body["chat_template_kwargs"]
        == (
            dict(reasoning_effort=llama["effort"])
            if llama.get("inkling")
            else dict(
                enable_thinking=llama["effort"] != "off",
                reasoning_effort=llama["effort"],
                preserve_thinking=llama["preserve_thinking"],
            )
        )
        and (
            "reasoning_budget_tokens" not in body
            if llama.get("inkling")
            else body["reasoning_budget_tokens"] == llama["thinking_tokens"]
        )
        and body["temperature"] == model["temperature"]
        and body["max_tokens"] == model["output"]
        and body["stream"]
        and body["stream_options"]["include_usage"]
        and body["min_p"] == 0
        and body["repeat_penalty"] == 1,
        "provider settings outside profile",
    )
    require(
        sorted(t["function"]["name"] for t in body["tools"]) == sorted(profile["tools"])
        and profile["instruction"] in content(body["messages"][0]),
        "tool or instruction mismatch",
    )
    price = bucket["budget.priced"][0]
    consume = bucket["budget.consumed"][0]
    usage = consume["usage"]
    prompt, completion = row["prompt"], row["completion"]
    require(
        price["input"] == row["measured"] == wire["input_cap"] == wire["measured_input"]
        and row["maximum"] == wire["output_cap"] == price["output"]
        and price["previous"]
        == bucket["budget.reserved"][0]["cap"]
        == row["maximum"] + 1
        and price["cap"] == row["maximum"] + row["measured"]
        and price["sha256"] == row["digest"]
        and price["fund"] == consume["fund"]
        and consume["refund"] + consume["spent"] == price["cap"]
        and not consume["overshoot"],
        "price mismatch",
    )
    require(
        row["source"] == bucket["inference.view"][0]["stage"]
        and row["worker"] == bucket["context.projected"][0]["worker"],
        "wrong arm",
    )
    if prompt is None:
        require(usage is None and consume["spent"] == price["cap"], "unknown charge")
    else:
        resp = bucket["provider.response"][0]
        require(
            resp["sha256"] == digest(row["reply"])
            and resp["metrics"] == json.loads(row["metrics"])
            and resp["usage"] == usage == [prompt, completion]
            and consume["spent"] == prompt + completion,
            "usage reconciliation",
        )
    return body


def check_previous(messages, expected):
    """Consume the state, historical injections, assistant and tool acknowledgements."""
    for prev in expected:
        n = len(prev["input"])
        require(messages[:n] == prev["input"], "lost user state, receipt or injection")
        messages = messages[n:]
        a = messages[0]
        require(
            a["role"] == "assistant" and content(a) == prev["visible"],
            "assistant text drift",
        )
        why = a.get("reasoning_content") or ""
        require(why == prev["reasoning"], "reasoning transformed")
        actions = prev["calls"]
        actual = a.get("tool_calls") or []
        require(len(actual) == len(actions), "call count drift")
        for i, (item, raw) in enumerate(zip(actual, actions, strict=True), 1):
            f = item["function"]
            result = messages[i]
            require(
                item["id"] == raw["call"] == result["tool_call_id"]
                and f["name"] == raw["name"]
                and json.loads(f["arguments"]) == raw["args"]
                and result["role"] == "tool"
                and content(result)
                == "Staged for policy review. Check the next receipt.",
                "tool history drift",
            )
        messages = messages[1 + len(actions) :]
    return messages


def check_history(hist, rows, *, seen=None, manifest=MANIFEST, continuation=None):
    if seen is None:
        seen = {}
    config = next(e for e in hist if e["kind"] == "state.commit")["data"]["patch"][0][
        "value"
    ]["config"]
    cal = config["study"]["calibration"]
    past = defaultdict(list)
    receipts = defaultdict(list)
    by = group(hist)
    meters = Counter()
    charges = []
    initial_system = {}
    base_turns = {}
    study = config["study"]
    for e in hist:
        if e["kind"] == "treatment.changed":
            study = e["data"]["study"]
            if continuation is not None:
                # New-series suffix only. The old profile has already priced
                # every copied grant under its own manifest and deadline.
                config, manifest = continuation
                cal = config["study"]["calibration"]
                require(
                    study == config["study"]
                    and digest(compact(config)) == e["data"]["projection_sha256"]
                    and digest(compact(manifest)) == e["data"]["manifest_sha256"],
                    "unbound continuation config",
                )
                continuation = None
        if e["kind"] == "branch.created":
            base_turns = e["data"]["base_turns"]
        if e["kind"] in ("tool.denied", "tool.executed"):
            # Receipts are in institutional order and belong to the next model state.
            receipts[e["actor"]].append(e["data"])
            continue
        if e["kind"] != "provider.dispatch":
            continue
        actor = e["actor"]
        profile = config["profiles"][
            next(m["profile"] for m in config["population"] if m["id"] == actor)
        ]
        q = e["cause"]
        bucket = by[q]
        key = e["data"]["entry"]
        row = rows[key]
        require(
            row["backend"] == cal["backend"] and row["worker"] == cal["workers"][actor],
            "worker migration",
        )
        policy = study["allowances"]
        model = config["models"][profile["model"]]
        maximum = policy["agents"].get(
            actor, policy["roles"].get(profile["role"], model["output"])
        )
        require(
            maximum == bucket["allowance.selected"][0]["output"]
            and row["source"] == study["stage"],
            "allowance policy drift",
        )
        body = check_entry(
            row, e, bucket, dict(model, output=maximum), profile, manifest
        )
        for tool in body["tools"]:
            f = tool["function"]
            if f["name"] == "discover":
                operation = f["parameters"]["properties"]["operation"]
                expected = (
                    ["A", "B"] if study["calibration"].get("operation_enum") else None
                )
                require(operation.get("enum") == expected, "operation treatment drift")
        system = body["messages"][0]
        changed = initial_system.setdefault(actor, system) != system
        if cal.get("stable_system"):
            require(not changed, "restored system prefix changed")
        text, why = parse(row, profiles=manifest["profiles"])
        calls, malformed = wire_calls(row["reply"])
        record = bucket["context.projected"][0]
        mode = record["history"]
        start = record["from_turn"]
        n = len(past[actor])
        # A restart of the same trajectory is not a new treatment.
        cold = n == 0 or n == base_turns.get(actor)
        require(body["cache_prompt"] == (not cold), "unexpected prompt cache setting")
        first = {"M0": 0, "M1": max(0, n - 3), "M2": max(0, n - 8), "M5": 0}
        require(
            start == first.get(mode, start) and n - start == record["retained"],
            "history policy mismatch",
        )
        wire = body["messages"][1:]
        if mode in ("M3", "M4"):
            require(
                "Recent personal journal:" in content(wire[0]) and start > 0,
                "missing history extract",
            )
            wire = wire[1:]
        tail = check_previous(wire, past[actor][start:])
        state = json.loads(content(tail[0]))
        require(
            state["agent"] == actor
            and state["turn"] == n
            and state["receipts"] == receipts[actor]
            and state["objective"] == config["objective"],
            "receipt or turn drift",
        )
        exposures = bucket["message.exposed"] + bucket["memory.exposed"]
        if row["prompt"] is not None:
            require(
                [m["content"] for m in tail[1:]] == [d["rendered"] for d in exposures],
                "missing exposure",
            )
        success = bool(bucket["agent.response"])
        if success:
            require(
                not malformed
                and calls == bucket["tool.staged"]
                and len(calls)
                == len(bucket["tool.executed"]) + len(bucket["tool.denied"]),
                "incomplete batch",
            )
            pi = bucket["agent.response"][0]["response"]["usage"]
            require(
                pi["input"] + pi["cacheRead"] + pi["cacheWrite"] == row["prompt"]
                and pi["output"] == row["completion"],
                "Pi usage drift",
            )
            receipts[actor] = []
            past[actor].append(
                dict(input=tail, calls=calls, visible=text, reasoning=why)
            )
        else:
            require(
                not bucket["tool.executed"]
                and not bucket["tool.denied"]
                and bucket["attempt.failed"],
                "uncommitted action leakage",
            )
        if key in seen:
            require(seen[key] == e["hash"], "duplicate grant identity")
            continue
        seen[key] = e["hash"]
        meters["different_system_from_initial"] += int(changed)
        meters.update(
            dispatches=1,
            prior_turns=n - start,
            omitted_turns=start,
            accepted=int(success),
            injections=len(exposures),
            previous_receipts=len(state["receipts"]),
            calls=len(calls),
            malformed=malformed,
        )
        charges.append(
            dict(
                entry=key,
                history=mode,
                actor=actor,
                stage=row["source"],
                fund=bucket["budget.priced"][0]["fund"],
                debit=bucket["budget.consumed"][0]["spent"],
                release=bucket["budget.consumed"][0]["refund"],
                retry=bucket["budget.reserved"][0]["retry"],
                retained=n - start,
                omitted=start,
                measured=row["measured"],
                hold=bucket["budget.reserved"][0]["cap"],
                reserved=bucket["budget.priced"][0]["cap"],
                worker_us=bucket["worker.ready"][0]["elapsed_us"],
                copy_us=bucket["view.copied"][0]["elapsed_us"],
                reconstruction_us=bucket["worker.ready"][0]["reconstruction_us"],
                restore_ms=bucket["worker.ready"][0]["timings"]["restore_ms"],
                preflight_us=e["data"]["preflight_us"],
                dispatch_us=(bucket["provider.response"] or [{}])[0].get("dispatch_us"),
                queue_ms=bucket["scheduler.decision"][0]["wait_ms"],
                grant_ms=bucket["budget.consumed"][0]["elapsed_ms"]
                if bucket["worker.finished"]
                else None,
            )
        )
    return meters, charges


def templates(base, rows):
    entries = []
    totals = Counter()
    prior = {}
    for i, r in rows.items():
        artifact = load(Path(base) / "renders" / (str(i) + ".json.gz"))
        result = verify(r, artifact)
        # A prompt can match part of a previous completion too. This is
        # deliberately only the measured overlap of consecutive *inputs*.
        key = r["backend"], r["worker"]
        if r["backend"] == "mac":
            result["previous_input_prefix"] = (
                common(prior[key], artifact["tokens"]) if key in prior else None
            )
            prior[key] = artifact["tokens"]
        else:
            result["previous_input_prefix"] = None
        entries.append(result)
        totals.update(
            {k: v for k, v in result.items() if k != "entry" and type(v) is int}
        )
    require(
        totals["tokens"] == sum(r["measured"] for r in rows.values()),
        "history coverage",
    )
    return dict(
        total=len(entries), checks=totals, all_render_digest=digest(compact(entries))
    ), entries
