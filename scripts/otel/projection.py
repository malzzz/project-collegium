"""Content-minimal Langfuse v4 projection. All projection inputs stay local."""

from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
import sqlite3
from contextlib import closing

C0_EVENTS = {"context.projected", "budget.priced", "view.copied"}
IIB_EVENTS = set(
    """
scheduler.decision agent.ready inference.view allowance.selected allowance.limited allowance.recommended
treatment.changed worker.started institution.settled scheduler.idle study.checkpoint management.decision
priority.changed priority.denied message.wake message.fanout manager.triggered relationship.changed
derivation.cited discovery.assessed series.denied series.exhausted message.route_denied agent.deferred relationship.denied membership.changed intervention.applied science.started science.finished
""".split()
)
EVENTS = set(
    """
agent.created agent.failed agent.response agent.resting artifact.created artifact.retrieved
attempt.failed attention.decision branch.created budget.allocated budget.consumed budget.denied
budget.exhausted budget.measurement_mismatch budget.reserved budget.transferred claim.proposed
claim.reviewed context.compacted control.applied direction.changed exchange.retrieved
experiment.computed experiment.created experiment.measured finding.verified hypothesis.created
hypothesis.revised intervention.applied investigation.abandoned memory.consolidated memory.exposed
memory.retrieved memory.written message.delivered message.denied message.duplicate message.exposed
message.published message.routed model.changed model.selected note.recorded objective.assigned
objective.proposed observation.recorded policy.denied question.opened round.closed round.idle
run.boundary run.recovered run.started session.resumed session.suspended tool.denied tool.executed
tool.staged worker.finished provider.measured experiment.trajectory discovery.proposed
""".split()
)
TYPES = {
    "discovery.assessed": "evaluator",
    "tool.executed": "tool",
    "tool.denied": "tool",
    "claim.reviewed": "evaluator",
    "memory.retrieved": "retriever",
    "artifact.retrieved": "retriever",
}
CATEGORIES = set(
    """director researcher manager reviewer regular exploration personal group proposed verified refuted
examine defer store clarify forward ignore withhold delay mask replace summarize
provider_reported fixture_estimate reserved_upper_estimate undispatched tool_calls length stop
journal compute probe claim review send allocate direct remember recall archive retrieve attend search rest
trajectory discover exited failed timeout output_limit off low high xhigh""".split()
)


def compact(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(x, n=16):
    return sha256(x.encode()).hexdigest()[:n]


def category(x):
    return x if isinstance(x, str) and x in CATEGORIES else None


def number(x):
    return x if type(x) in (int, float) else None


def numeric(d, keys):
    return {k: number(d[k]) for k in keys.split() if number(d.get(k)) is not None}


def identity(x, pattern):
    return x if isinstance(x, str) and re.fullmatch(pattern, x) else None


def attr(key, x):
    return {"key": key, "value": {"stringValue": str(x)}}


def iso(ms):
    return (
        datetime.fromtimestamp(ms / 1000, timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


SCREEN = "ii-c0-model-screening"
SCREEN_BACKEND = r"stock|swift|cap|lean|deckard|inkling"
BUDGET = "inkling-budget"
SWIFT = "swift-inkling"
CALIBRATIONS = ("ii-c0", SCREEN, BUDGET, SWIFT)


def span(
    trace, oid, label, kind, start, end, meta, parent=None, failed=False, attrs=None
):
    extra = attrs or {}
    filtered = {k: v for k, v in meta.items() if v is not None}
    agent = filtered.get("agent", "institution")
    fields = {
        "langfuse.observation.type": kind,
        "langfuse.observation.level": "ERROR" if failed else "DEFAULT",
        "langfuse.session.id": filtered["institution"],
        "langfuse.user.id": agent,
        "langfuse.trace.name": f"collegium/{filtered.get('role', 'system')}/{agent}/{filtered.get('ticket', 'boundary')}",
        "langfuse.environment": "collegium-qualification",
        **extra,
    }
    if filtered.get("phase") in ("ii-b", *CALIBRATIONS):
        fields["langfuse.environment"] = "collegium-" + filtered["phase"]
        fields["langfuse.trace.name"] = (
            filtered["phase"]
            + "/"
            + filtered.get("stage", "study")
            + "/"
            + fields["langfuse.trace.name"]
        )
    fields.update(
        {"langfuse.observation.metadata." + k: v for k, v in filtered.items()}
    )
    result = dict(
        traceId=trace,
        spanId=oid,
        name=label,
        kind=3 if kind == "generation" else 1,
        startTimeUnixNano=str(int(start) * 10**6),
        endTimeUnixNano=str(max(int(end), int(start)) * 10**6),
        status={"code": 2 if failed else 1},
        attributes=[attr(k, v) for k, v in fields.items()],
    )
    if parent:
        result["parentSpanId"] = parent
    return result


def packet(spans):
    return {
        "resourceSpans": [
            {
                "resource": {"attributes": [attr("service.name", "collegium")]},
                "scopeSpans": [
                    {
                        "scope": {"name": "collegium.research", "version": "2a"},
                        "spans": spans,
                    }
                ],
            }
        ]
    }


def generation(
    trace, parent, source, start, end, meta, body, info, usage, failed, manifest
):
    values = dict(meta)
    # The alias is deployment-controlled. Unpinned model strings are never copied.
    alias = body["model"]
    if manifest and alias != manifest["alias"]:
        raise ValueError("unrecognized deployment")
    name = (
        alias
        if manifest
        and re.fullmatch(
            r"collegium-(?:qwen4|" + SCREEN_BACKEND + r")-[a-f0-9]{8}", alias
        )
        else "local-" + digest(alias)
    )
    params = numeric(
        body,
        "temperature top_p top_k min_p presence_penalty repeat_penalty max_tokens seed reasoning_budget_tokens",
    )
    opts = body.get("chat_template_kwargs") or {}
    params["effort"] = category(opts.get("reasoning_effort")) or "unspecified"
    if values.get("phase") == SWIFT:
        effort = identity(opts.get("reasoning_effort"), r"high|max")
        if not effort or effort != (
            "max" if values["stage"].startswith("M") else "high"
        ):
            raise ValueError("wrong native effort")
        params["effort"] = effort
        values["native_effort"] = 0.99 if effort == "max" else 0.9
        values["weight_sha256"] = identity(
            manifest["shards"][0]["sha256"], r"[a-f0-9]{64}"
        )
    if isinstance(opts.get("preserve_thinking"), bool):
        params["preserve_thinking"] = opts["preserve_thinking"]
    extras = {
        "langfuse.observation.model.name": name,
        "langfuse.observation.model.parameters": compact(params),
    }
    values.update(
        numeric(
            info,
            "http elapsed_us headers_us first_byte_us ttft_us reasoning_bytes visible_bytes bytes",
        )
    )
    values["finish"] = category(info.get("finish"))
    if info.get("provider_id"):
        values["provider_request"] = digest(info["provider_id"], 32)
    values.update(
        numeric(
            info.get("timings") or {},
            "prompt_n prompt_ms predicted_ms predicted_n cache_n",
        )
    )
    values.update(status="failed" if failed else "ok")
    if manifest:
        if meta.get("phase") in CALIBRATIONS:
            if meta.get("phase") in (SCREEN, BUDGET, SWIFT):
                values["quant"] = identity(
                    manifest.get("quant"), r"(?:UD-)?Q[48]_K_(?:M|XL)|IQ4_NL"
                )
                values["gpu_index"] = number(manifest.get("gpu_index"))
                values["architecture"] = identity(
                    manifest.get("architecture"), r"inkling2_loop|qwen4exp"
                )
            values["server_sha256"] = identity(
                manifest.get("server_sha256"), r"[0-9a-f]{64}"
            )
            values["model_manifest"] = digest(compact(manifest), 64)
            values["deadline_ms"] = number(manifest.get("deadline_ms"))
        for k in (
            "weights_revision",
            "engine_revision",
            "tokenizer_revision",
            "template_sha256",
        ):
            values[k] = identity(manifest.get(k), r"[0-9a-f]{12,64}")
        values["context_window"] = number(manifest["slot_tokens"])
    if info.get("ttft_us") is not None:
        extras["langfuse.observation.completion_start_time"] = iso(
            start + info["ttft_us"] / 1000
        )
    if usage is not None:
        i, o = usage
        if type(i) != int or type(o) != int or min(i, o) < 0:
            raise ValueError("invalid usage")
        extras["langfuse.observation.usage_details"] = compact(
            dict(input=i, output=o, total=i + o)
        )
        raw = info.get("usage") or {}
        cached = number((raw.get("prompt_tokens_details") or {}).get("cached_tokens"))
        values["cached_input"] = cached
        if cached is not None:
            values["uncached_input"] = i - cached
        values["reasoning_tokens"] = number(
            (raw.get("completion_tokens_details") or {}).get("reasoning_tokens")
        )
    return span(
        trace,
        digest("generation" + source),
        "pi.chat" if parent else "direct.chat",
        "generation",
        start,
        end,
        values,
        parent,
        failed,
        extras,
    )


def event_fields(e, people, details):
    k, d = e["kind"], e["data"]
    meta = {"event": e["hash"], "seq": e["seq"]}
    meta.update(
        numeric(
            d,
            "round retry cap refund spent overshoot amount ready until elapsed_ms elapsed_us input maximum",
        )
    )
    if k in C0_EVENTS:
        meta.update(numeric(d, "previous from_turn retained validated output worker"))
    if k in IIB_EVENTS:
        meta.update(
            numeric(
                d,
                "turn wait_ms age physical_free output previous next cut requested version count admitted started_ms settled_ms slots priority active ready_at",
            )
        )
        if k == "scheduler.decision":
            meta["eligible_count"] = len(d.get("eligible", []))
        if k == "derivation.cited":
            meta["derivation_claim"] = identity(d.get("claim"), r"d\d+")
        if k == "discovery.assessed":
            meta.update(
                numeric(
                    d,
                    "direct indirect unsupported_true false_claims repeated supported excluded refuted",
                )
            )
            meta["validation"] = e["hash"]
        if k == "management.decision":
            meta["tool"] = identity(
                d.get("tool"),
                r"journal|rest|manage|send|direct|allocate|relate|attend|search",
            )
            meta["accepted"] = int(d.get("ok") is True)
            meta["redundant"] = int(d.get("redundant") is True)
            meta["management_mail"] = identity(d.get("message"), r"m\d+")
        if k == "message.wake":
            meta["wake_granted"] = int(d.get("granted") is True)
        for f in ("action", "reason", "trigger", "treatment"):
            if d.get(f) in (
                "admit",
                "deny",
                "request",
                "review",
                "publish",
                "offer",
                "accept",
                "decline",
                "propose",
                "advertise",
                "recommend",
                "form",
                "review_request",
                "request_review",
                "collaborate",
                "terminate",
                "inactive",
                "active",
                "ready",
                "unfunded",
                "leave",
                "join",
                "priority",
                "periodic",
                "event",
                "requested",
                "continue",
                "stop",
                "pause",
                "raise",
                "fair",
                "aged",
                "protected",
                "roster",
                "retry",
                "fixed",
                "expand",
                "arrival",
                "quota",
            ):
                meta[f] = d[f]
        for f in ("relation", "circle", "proposal"):
            if isinstance(d.get(f), str):
                meta[f] = digest(d[f])
    for f in ("action", "status", "fund", "source", "pool"):
        if category(d.get(f)):
            meta[f] = d[f]
    for f in ("sender", "from", "target"):
        if isinstance(d.get(f), str) and d[f] in people:
            meta[f] = people[d[f]]["agent"]
    mid = identity(e.get("cause"), r"m\d+")
    if k.startswith("message."):
        mid = (
            identity(d.get("id"), r"m\d+") or identity(d.get("message"), r"m\d+") or mid
        )
    meta["message"] = mid
    if k == "message.exposed":
        meta.update(exposure=e["hash"], position=number(d.get("position")))
    if k.startswith(("claim.", "finding.", "discovery.")):
        meta["claim"] = identity(d.get("claim", d.get("id")), r"[cd]\d+")
        if k in ("claim.reviewed", "finding.verified"):
            meta["validation"] = e["hash"]
    if k.startswith("tool."):
        meta["tool"] = category(d.get("tool", d.get("name")))
        if d.get("call"):
            meta["call"] = digest(d["call"])
    if k == "experiment.computed":
        meta["termination"] = category(d.get("termination"))
    if k == "artifact.created" or k.startswith(("experiment.", "claim.")):
        meta["artifact"] = identity(
            d.get("id") if k == "artifact.created" else d.get("artifact"),
            r"art-[0-9a-f]{24}",
        )
    if k == "branch.created":
        meta.update(
            checkpoint=number(d["sequence"]),
            base_digest=identity(d["base_digest"], r"[0-9a-f]{64}"),
            sample=number(d["sample"]),
        )
    extra = {}
    # Explicit opt-in for numeric synthetic measurements. Never pass arbitrary text.
    if details and k == "experiment.measured":
        extra["langfuse.observation.output"] = compact(
            numeric(d.get("measurement", {}), "x y value")
        )
    if details and k == "experiment.trajectory":
        trace = d.get("trajectory", {})
        word = identity(trace.get("word"), r"[TAB]{1,64}")
        bits = identity(trace.get("bits"), r"[01]{2,65}")
        if word and bits and len(bits) == len(word) + 1:
            extra["langfuse.observation.input"] = compact({"word": word})
            extra["langfuse.observation.output"] = compact({"bits": bits})
    if details and k in ("claim.proposed", "discovery.proposed"):
        data = d.get("content", {})
        if k == "claim.proposed":
            vector = data.get("coeff")
            if (
                isinstance(vector, list)
                and len(vector) == 3
                and all(type(v) is int and 0 <= v < 101 for v in vector)
            ):
                extra["langfuse.observation.output"] = compact({"coeff": vector})
        else:
            vector = data.get("targets")
            if (
                data.get("kind") in ("map", "exclude")
                and data.get("operation") in ("A", "B")
                and isinstance(vector, list)
                and len(vector) == 8
                and all(type(v) is int and -1 <= v <= 7 for v in vector)
            ):
                extra["langfuse.observation.output"] = compact(
                    {k: data[k] for k in ("operation", "kind", "targets")}
                )
    return meta, extra


def study_meta(study):
    cal = study.get("calibration")
    if cal:
        model = identity(cal.get("backend"), SCREEN_BACKEND)
        return dict(
            phase=SCREEN if model else "ii-c0",
            organization=identity(study.get("organization"), r"O[01]"),
            stage=identity(
                study.get("stage"),
                r"check|w660(?:041|047|101)"
                if model
                else r"calibration|apparatus|sustained|history|community|reserve",
            ),
            schedule=identity(study.get("schedule"), r"S1"),
            backend=model or identity(cal.get("backend"), r"deep|mac|rtx"),
            history=identity(cal.get("history"), r"M[0-5]"),
            scaffold=identity(cal.get("scaffold"), r"none|method|hint|procedure"),
            social=identity(cal.get("social"), r"C[0-2]"),
            interface="operation_enum"
            if cal.get("operation_enum") is True
            else ("clarified" if cal.get("clarified") is True else "original"),
        )
    return dict(
        phase="ii-b",
        organization=identity(study.get("organization"), r"O[0-4]"),
        stage=identity(study.get("stage"), r"Q(?:[6-9]|10|11)|diagnostic"),
        schedule=identity(study.get("schedule"), r"S[0-3]"),
    )


def panel_fields(row, dispatch, charge):
    """Only bounded, verified grant summaries. No raw server or subject strings."""
    if row.get("sha256") != dispatch["sha256"] or row.get("usage") != charge.get(
        "usage"
    ):
        raise ValueError("unbound panel evidence")
    kind = identity(
        row.get("native_terminal"),
        r"open_reasoning|open_visible|open_tool|closed_tool|closed_visible|closed_without_answer|parser_or_format_disagreement|ambiguous_markers|unknown",
    )
    if not kind:
        raise ValueError("invalid native classification")
    fields = {"native_terminal": kind}
    for key, maximum in (
        ("thinking_interior", 8192),
        ("thinking_blocks", 8192),
        ("thinking_closed", 1),
        ("complete_blocks", 8192),
        ("supported_to_date", 16),
        ("identifiable_to_date", 16),
        ("measurements", 16),
        ("denials", 16),
    ):
        value = row.get(key)
        if value is not None:
            if type(value) is not int or not 0 <= value <= maximum:
                raise ValueError("invalid scientific or native count")
            fields[key] = value
    return fields


def project(events, manifest=None, details=False, *, panel=None):
    """One session per family. Prefix events keep their original span IDs on every fork."""
    swift = manifest and manifest.get("series") == "II-C.0-E.2"
    if swift and details:
        raise ValueError("redacted comparison only")
    diagnostic = (manifest and manifest.get("series") == "II-C.0-E.1") or (
        swift and any(e["kind"] == "branch.created" for e in events)
    )
    cut = 0
    if diagnostic:
        parent = manifest["parent"]
        cut = parent["sequence"]
        if (
            details
            or cut != 141
            or len(events) < cut + 3
            or events[cut - 1]["hash"] != parent["head"]
            or events[cut]["kind"] != "branch.created"
            or events[cut]["data"]["parent_head"] != parent["head"]
            or events[cut + 1]["kind"] != "treatment.changed"
            or sum(e["kind"] == "branch.created" for e in events) != 1
        ):
            raise ValueError("unverified Inkling branch or content export")
        arm = events[cut + 1]["data"]["study"]["stage"]
        if swift:
            if (
                not identity(arm, r"H[0-3]|M[01]")
                or events[cut]["data"].get("base_digest") != parent["state"]
            ):
                raise ValueError("unregistered historical substitution")
        elif arm not in ("B0", "B1", "B0-R", "B1-R"):
            raise ValueError("unregistered continuation")
    root = events[0]["hash"]
    if not identity(root, r"[a-f0-9]{64}"):
        raise ValueError("unverified run identifier")
    family = dict(
        institution=root[:32],
        experiment=identity(events[0]["data"]["config_hash"], r"[a-f0-9]{64}"),
        branch=root[:32],
    )
    first = next((e for e in events if e["kind"] == "state.commit"), None)
    initial = (
        first["data"]["patch"][0]["value"]["config"].get("study") if first else None
    )
    included = EVENTS
    if initial:
        family.update(study_meta(initial))
        if swift:
            study = events[cut + 1]["data"]["study"] if diagnostic else initial
            stage = identity(study["stage"], r"[KA][0-3]|H[0-3]|M[01]")
            backend = identity(study["calibration"]["backend"], r"stock[03]|swift[12]")
            if (
                not stage
                or not backend
                or manifest["openings"][stage]["backend"] != backend
                or diagnostic != (stage[0] in "HM")
            ):
                raise ValueError("wrong panel treatment")
            family.update(
                phase=SWIFT,
                stage=stage,
                backend=backend,
                campaign_manifest=digest(compact(manifest), 64),
            )
            if diagnostic:
                family.update(
                    inherited_alias=identity(
                        events[cut + 1]["data"]["inherited_model"],
                        r"collegium-inkling-[0-9a-f]{8}",
                    ),
                    inherited_turns=3,
                )
        included = EVENTS | IIB_EVENTS
        if family["phase"] in CALIBRATIONS:
            included = included | C0_EVENTS
            config = first["data"]["patch"][0]["value"]["config"]
            family.update(
                apparatus=identity(
                    config.get("evaluation"), r"wheel-8-v1|bilinear-101-v1"
                ),
                world_seed=number(config.get("seed")),
                horizon=number(config["limits"]["rounds"]),
                parallelism=number(config["limits"]["parallelism"]),
            )
            if manifest:
                manifest = manifest["profiles"][family["backend"]]
    if diagnostic:
        family.update(
            phase=SWIFT if swift else BUDGET,
            stage=arm,
            parent_cut=cut,
            horizon=4 if arm.endswith("-R") or arm.startswith("M") else 7,
            original_institution=family["institution"],
            institution=digest((SWIFT if swift else BUDGET) + root, 32),
        )
    people = {}
    tickets = defaultdict(list)
    boundaries = []
    outside = []
    for e in events:
        k, d, actor = e["kind"], e["data"], e.get("actor")
        if k == "agent.created":
            people[actor] = dict(
                agent=digest(root + actor),
                role=category(d["role"]),
                group=digest(root + d["member"]["group"])
                if d["member"].get("group")
                else None,
            )
        # Read the original identities, never queue a parent event for export.
        if diagnostic and e["seq"] <= cut:
            continue
        if initial and not diagnostic and k == "treatment.changed":
            family.update(study_meta(d["study"]))
        if k == "branch.created":
            family = {
                **family,
                "parent": family["branch"],
                "parent_head": identity(d["parent_head"], r"[a-f0-9]{64}"),
                "branch": e["hash"][:32],
            }
        if k == "state.commit":
            if outside:
                boundaries.append((e, outside))
                outside = []
            continue
        q = identity(e.get("cause"), r"q\d+") or identity(d.get("ticket"), r"q\d+")
        item = (e, {**family, **people.get(actor, {})})
        if q:
            tickets[q].append(item)
        elif k in included:
            outside.append(item)
    for q, items in tickets.items():
        by = {e["kind"]: e for e, _ in items}
        if "budget.consumed" not in by:
            continue
        grant = by["budget.reserved"]
        settlement = by["budget.consumed"]
        charge = settlement["data"]
        dispatch = by.get("provider.dispatch")
        trace = (dispatch or grant)["hash"][:32]
        parent = digest("attempt" + grant["hash"])
        meta = {
            **next(m for e, m in items if e == grant),
            "ticket": q,
            "grant": grant["hash"],
            "retry": number(grant["data"]["retry"]),
            "fund": category(charge["fund"]),
            "charged": number(charge["spent"]),
            "source": category(charge["source"]),
            "round": number(grant["data"]["round"]),
        }
        if initial:
            chosen = by.get("scheduler.decision", {}).get("data", {})
            cap = by.get("allowance.selected", {}).get("data", {})
            meta.update(
                trajectory=digest(root + grant["actor"], 32),
                scheduler=identity(chosen.get("policy"), r"S[0-3]/[0-9]+"),
                allowance=number(cap.get("output")),
                wait_ms=number(chosen.get("wait_ms")),
                physical_free=number(chosen.get("physical_free")),
                turn=number(chosen.get("turn")),
                admission_cut=number(
                    by.get("inference.view", {}).get("data", {}).get("cut")
                ),
                treatment=identity(cap.get("treatment"), "fixed|retry|expand"),
            )
        if meta.get("phase") in CALIBRATIONS:
            cut = by.get("context.projected", {}).get("data", {})
            meta.update(numeric(cut, "worker retained from_turn"))
            meta["reserved"] = number(
                by.get("budget.priced", {}).get("data", {}).get("cap")
            )
        failed = "attempt.failed" in by
        yield span(
            trace,
            parent,
            "collegium.grant",
            "agent",
            grant["at_ms"],
            max(e["at_ms"] for e, _ in items),
            meta,
            failed=failed,
        )
        if dispatch:
            d = dispatch["data"]
            reply = by.get("provider.response") or by.get("provider.failed")
            info = (reply["data"].get("metrics") if reply else None) or {}
            gen = {
                **meta,
                "dispatch": dispatch["hash"],
                "entry": number(d.get("entry")),
                "measured_input": number(d.get("measured_input")),
                "estimated_input": number(d.get("estimated_input")),
            }
            if swift:
                gen.update(panel_fields(panel[str(d["entry"])], d, charge))
            if meta.get("phase") in CALIBRATIONS and reply is None:
                gen.update(lost_reply=1, timing_basis="through_owner_reconciliation")
            yield generation(
                trace,
                parent,
                dispatch["hash"],
                dispatch["at_ms"],
                (reply or settlement)["at_ms"],
                gen,
                json.loads(d["body"]),
                info,
                charge.get("usage"),
                failed,
                manifest,
            )
        for e, m in items:
            k = e["kind"]
            if k in included:
                fields, extra = event_fields(e, people, details)
                yield span(
                    trace,
                    e["hash"][:16],
                    k,
                    TYPES.get(k, "event"),
                    e["at_ms"],
                    e["at_ms"],
                    {**meta, **m, **fields},
                    parent,
                    failed=k.endswith((".denied", ".failed")),
                    attrs=extra,
                )
    for commit, items in boundaries:
        trace = commit["hash"][:32]
        parent = commit["hash"][32:48]
        meta = {
            k: v for k, v in items[0][1].items() if k not in ("agent", "role", "group")
        }
        yield span(
            trace,
            parent,
            "collegium.boundary",
            "chain",
            items[0][0]["at_ms"],
            commit["at_ms"],
            meta,
        )
        for e, m in items:
            fields, extra = event_fields(e, people, details)
            yield span(
                trace,
                e["hash"][:16],
                e["kind"],
                "event",
                e["at_ms"],
                e["at_ms"],
                {**m, **fields},
                parent,
                failed=e["kind"].endswith((".failed", ".denied")),
                attrs=extra,
            )


def direct(ledger, manifest):
    with closing(
        sqlite3.connect(ledger.resolve().as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.row_factory = sqlite3.Row
        version = db.execute("PRAGMA user_version").fetchone()[0]
        c0 = version in (3, 4)
        extra = ",backend,worker" if c0 else ""
        rows = db.execute(
            "SELECT id,started,ended,body,digest,metrics,prompt,completion,measured,maximum,status"
            + extra
            + " FROM entries WHERE source='direct' ORDER BY id"
        )
        session = None
        for row in rows:
            if session is None:
                session = digest(f"direct-{row['started']}-{row['digest']}", 32)
            if row["ended"] is None:
                continue
            if digest(row["body"], 64) != row["digest"]:
                raise ValueError("direct body digest mismatch")
            seed = session + str(row["id"]) + row["digest"]
            info = json.loads(row["metrics"])
            usage = (
                None if row["prompt"] is None else (row["prompt"], row["completion"])
            )
            meta = dict(
                institution=session,
                branch=session,
                agent="calibration",
                role="direct",
                entry=row["id"],
                measured_input=row["measured"],
                estimated_input=number(info.get("estimated")),
                ticket=f"d{row['id']}",
                source="provider_reported" if usage else "unknown",
                charged=sum(usage) if usage else row["measured"] + row["maximum"],
            )
            deployment = manifest
            if c0:
                backend = identity(
                    row["backend"], SCREEN_BACKEND if version == 4 else r"deep|mac|rtx"
                )
                deployment = manifest["profiles"][backend]
                meta.update(
                    phase=SCREEN if version == 4 else "ii-c0",
                    backend=backend,
                    worker=number(row["worker"]),
                    stage="direct",
                    reserved=row["measured"] + row["maximum"],
                )
            yield generation(
                digest(seed, 32),
                None,
                seed,
                row["started"],
                row["ended"],
                meta,
                json.loads(row["body"]),
                info,
                usage,
                row["status"] != "ok"
                or (c0 and (info.get("finish") == "length" or usage is None)),
                deployment,
            )
