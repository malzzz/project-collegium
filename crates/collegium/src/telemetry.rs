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
