//! Offline OTLP/HTTP JSON projection. No prompt, completion, personal memory,
//! provider headers, arbitrary exception strings or tool arguments are exported.
use crate::store::{Event, hash};
use eyre::{Result, ensure};
use serde_json::{Value, json};
use std::collections::BTreeMap;

fn attr(key: &str, value: &str) -> Value {
    json!({"key":key,"value":{"stringValue":value}})
}
fn number(key: &str, value: &Value) -> Value {
    json!({"key":key,"value":{"intValue":value.to_string()}})
}
fn nanos(ms: i64) -> String {
    (ms as i128 * 1_000_000).to_string()
}

pub fn project(events: &[Event]) -> Result<Value> {
    ensure!(!events.is_empty(), "empty experiment");
    let run = &events[0].hash[..32];
    let mut spans = vec![];
    let mut links = BTreeMap::new();
    for e in events {
        if let Some(key) = e.cause.as_deref() {
            links.insert((key, e.kind.as_str()), e);
        }
    }
    for e in events.iter().filter(|e| e.kind == "provider.dispatch") {
        let q = e.cause.as_deref().unwrap();
        let Some(charge) = links.get(&(q, "budget.consumed")) else {
            continue;
        };
        let response = links.get(&(q, "provider.response"));
        let start = links
            .get(&(q, "budget.reserved"))
            .map_or(e.at_ms, |r| r.at_ms);
        let end = charge.at_ms.max(e.at_ms);
        let trace = &e.hash[..32];
        let span = &hash(format!("{trace}-execution"))[..16];
        let body: Value = serde_json::from_str(e.data["body"].as_str().unwrap())?;
        let actor = &hash(e.actor.as_deref().unwrap_or_default())[..16];
        let code = if links.contains_key(&(q, "attempt.failed")) {
            2
        } else {
            1
        };
        let common = vec![
            attr("langfuse.session.id", run),
            attr("collegium.actor_hash", actor),
            attr("collegium.ticket", q),
        ];
        let mut root = common.clone();
        root.push(attr("langfuse.observation.type", "agent"));
        root.push(number("collegium.debit", &charge.data["spent"]));
        spans.push(json!({"traceId":trace,"spanId":span,"name":"collegium.attempt","kind":1,
            "startTimeUnixNano":nanos(start.min(e.at_ms)),"endTimeUnixNano":nanos(end),"attributes":root,"status":{"code":code}}));
        let mut attrs = common;
        attrs.push(attr("langfuse.observation.type", "generation"));
        attrs.push(attr(
            "gen_ai.request.model",
            body["model"].as_str().unwrap_or_default(),
        ));
        attrs.push(attr(
            "collegium.usage_source",
            charge.data["source"].as_str().unwrap_or_default(),
        ));
        if let Some(pair) = charge.data["usage"].as_array() {
            attrs.push(number("gen_ai.usage.input_tokens", &pair[0]));
            attrs.push(number("gen_ai.usage.output_tokens", &pair[1]));
        }
        spans.push(json!({"traceId":trace,"spanId":&e.hash[32..48],"parentSpanId":span,
            "name":"pi.chat","kind":3,"startTimeUnixNano":nanos(e.at_ms),
            "endTimeUnixNano":nanos(response.map_or(end,|r|r.at_ms.max(e.at_ms))),"attributes":attrs,
            "status":{"code":if response.is_some(){1}else{2}}}));
    }
    Ok(
        json!({"resourceSpans":[{"resource":{"attributes":[attr("service.name","collegium")]},
        "scopeSpans":[{"scope":{"name":"collegium.offline","version":env!("CARGO_PKG_VERSION")},"spans":spans}]}]}),
    )
}

/// These are overlapping attribution dimensions. A manager responding to mail
/// during a retry has one debit and appears in three slices.
pub fn usage(events: &[Event]) -> Result<Value> {
    use crate::config::Map;
    use std::collections::BTreeSet;
    let mut retries = BTreeSet::new();
    let mut communication = BTreeSet::new();
    let mut failed = BTreeSet::new();
    let mut roles = BTreeMap::new();
    let mut actors: Map<u64> = Map::new();
    let mut sources: Map<u64> = Map::new();
    let mut funds: Map<u64> = Map::new();
    let mut slices: Map<u64> = Map::new();
    let mut total = 0u64;
    let mut by_role: Map<u64> = Map::new();
    let mut pending = BTreeMap::new();
    let mut tokens: Map<[u64; 2]> = Map::new();
    for e in events {
        let key = e.cause.as_deref().unwrap_or_default();
        match e.kind.as_str() {
            "agent.created" => {
                roles.insert(
                    e.actor.as_deref().unwrap(),
                    e.data["role"].as_str().unwrap(),
                );
            }
            "budget.reserved" => {
                pending.insert(key, e.data["cap"].as_u64().unwrap());
                if e.data["retry"].as_u64().unwrap_or_default() > 0 {
                    retries.insert(key);
                }
            }
            "tool.staged"
                if matches!(
                    e.data["name"].as_str(),
                    Some("send" | "direct" | "attend" | "search")
                ) =>
            {
                communication.insert(key);
            }
            "message.exposed" => {
                communication.insert(key);
            }
            "attempt.failed" => {
                failed.insert(key);
            }
            _ => (),
        }
    }
    for e in events.iter().filter(|e| e.kind == "budget.consumed") {
        let q = e.cause.as_deref().unwrap();
        let id = e.actor.as_deref().unwrap();
        let role = roles[id];
        let source = e.data["source"].as_str().unwrap();
        let n = e.data["spent"].as_u64().unwrap();
        total += n;
        pending.remove(q);
        *actors.entry(id.into()).or_default() += n;
        *by_role.entry(role.into()).or_default() += n;
        *sources.entry(source.into()).or_default() += n;
        *funds
            .entry(e.data["fund"].as_str().unwrap().into())
            .or_default() += n;
        for (name, applies) in [
            ("management", matches!(role, "director" | "manager")),
            ("communication", communication.contains(q)),
            ("retry", retries.contains(q)),
            ("failed", failed.contains(q)),
        ] {
            *slices.entry(name.into()).or_default() += if applies { n } else { 0 };
        }
        if let Some(pair) = e.data["usage"].as_array() {
            let counts = tokens.entry(source.into()).or_default();
            counts[0] += pair[0].as_u64().unwrap();
            counts[1] += pair[1].as_u64().unwrap();
        }
    }
    Ok(
        json!({"spent":total,"outstanding":pending,"by_actor":actors,"by_role":by_role,"by_source":sources,
              "by_fund":funds,"input_output_by_source":tokens,"overlapping_debits":slices,"compaction_inference":0}),
    )
}
