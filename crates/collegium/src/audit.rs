//! Cross-check independent semantic records against the event-sourced projection.
mod cuts;
use crate::{
    state::World,
    store::{Event, Store, hash},
};
use eyre::{Result, ensure, eyre};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    io::{BufRead, BufReader},
    path::Path,
};

pub fn load(path: &Path) -> Result<Vec<Event>> {
    let file = BufReader::new(std::fs::File::open(path)?);
    let mut events = vec![];
    let mut previous = String::new();
    for line in file.lines() {
        let e: Event = serde_json::from_str(&line?)?;
        ensure!(
            e.seq == events.len() as i64 + 1 && e.previous == previous && e.digest()? == e.hash,
            "broken event chain at {}",
            e.seq
        );
        previous = e.hash.clone();
        events.push(e);
    }
    Ok(events)
}
pub fn verify(events: &[Event]) -> Result<World> {
    let w = Store::project(events)?;
    if w.config.study.is_some() {
        cuts::verify(events)?;
    }
    let mut grants = BTreeMap::new();
    let mut wires = BTreeMap::new();
    let mut charged = BTreeSet::new();
    let mut spent = BTreeMap::new();
    let mut deliveries = BTreeSet::new();
    let mut examined = BTreeSet::new();
    let mut exposures = BTreeSet::new();
    let mut provider = BTreeMap::new();
    let mut entries = BTreeSet::new();
    let mut measurements = BTreeMap::new();
    for e in events {
        let actor = e.actor.as_deref().unwrap_or_default();
        let id = e.cause.as_deref().unwrap_or_default();
        let d = &e.data;
        match e.kind.as_str() {
            "budget.reserved" => ensure!(
                grants.insert(id, (actor, d["cap"].as_u64())).is_none(),
                "reused grant {id}"
            ),
            "provider.measured" => ensure!(
                measurements.insert(id, e).is_none(),
                "duplicate measurement"
            ),
            "budget.priced" => {
                let measurement = measurements
                    .get(id)
                    .ok_or_else(|| eyre!("no measurement"))?;
                let (owner, previous) =
                    grants.get_mut(id).ok_or_else(|| eyre!("unfunded quote"))?;
                ensure!(
                    *owner == actor
                        && *previous == d["previous"].as_u64()
                        && measurement.data["input"] == d["input"]
                        && measurement.data["sha256"] == d["sha256"]
                        && d["output"].as_u64().and_then(|n| n.checked_add(1)) == *previous
                        && d["input"]
                            .as_u64()
                            .and_then(|n| n.checked_add(d["output"].as_u64()?))
                            == d["cap"].as_u64(),
                    "invalid price"
                );
                *previous = d["cap"].as_u64();
            }
            "provider.dispatch" => {
                ensure!(
                    grants.get(id).is_some_and(|(a, _)| *a == actor),
                    "dispatch without matching reservation"
                );
                if let Some(entry) = d["entry"].as_i64() {
                    let count = measurements
                        .get(id)
                        .ok_or_else(|| eyre!("unmeasured live dispatch"))?;
                    ensure!(
                        entries.insert(entry)
                            && count.actor == e.actor
                            && count.data["sha256"] == d["sha256"]
                            && count.data["input"] == d["measured_input"]
                            && d["measured_input"].as_u64() <= d["input_cap"].as_u64()
                            && d["input_cap"]
                                .as_u64()
                                .and_then(|n| n.checked_add(d["output_cap"].as_u64()?))
                                == grants[id].1,
                        "invalid measured dispatch"
                    );
                }
                let raw = d["body"].as_str().ok_or_else(|| eyre!("missing body"))?;
                ensure!(
                    hash(raw) == d["sha256"] && wires.insert(id, e).is_none(),
                    "duplicate or corrupt request {id}"
                );
            }
            "provider.response" => ensure!(
                wires
                    .get(id)
                    .is_some_and(|r| r.actor == e.actor && r.data["entry"] == d["entry"])
                    && provider.insert(id, e).is_none(),
                "unmatched response"
            ),
            "budget.consumed" => {
                let &(who, Some(cap)) = grants.get(id).ok_or_else(|| eyre!("missing grant"))?
                else {
                    eyre::bail!("missing cap")
                };
                ensure!(
                    actor == who && charged.insert(id),
                    "duplicate or misattributed charge"
                );
                let n = d["spent"].as_u64().ok_or_else(|| eyre!("invalid debit"))?;
                ensure!(
                    d["refund"] == cap.saturating_sub(n) && d["overshoot"] == n.saturating_sub(cap),
                    "charge does not reconcile"
                );
                let usage = provider.get(id).map_or(&Value::Null, |r| &r.data["usage"]);
                let debit = if usage.is_null() {
                    if wires.contains_key(id) { cap } else { 0 }
                } else {
                    usage[0]
                        .as_u64()
                        .and_then(|i| i.checked_add(usage[1].as_u64()?))
                        .ok_or_else(|| eyre!("invalid usage"))?
                };
                ensure!(
                    *usage == d["usage"] && n == debit,
                    "usage does not reconcile"
                );
                *spent.entry(actor).or_insert(0u64) += n;
            }
            "message.delivered" => {
                deliveries.insert((actor, id));
            }
            "attention.decision" if d["action"] == "examine" && d["score"].is_number() => {
                ensure!(
                    deliveries.contains(&(actor, id)),
                    "selection without delivery"
                );
                examined.insert((actor, id, d["ticket"].as_str().unwrap_or_default()));
            }
            "message.exposed" | "memory.exposed" => {
                let dispatch = wires.get(id).ok_or_else(|| eyre!("missing request"))?;
                let body: Value = serde_json::from_str(dispatch.data["body"].as_str().unwrap())?;
                let pos = d["position"]
                    .as_u64()
                    .ok_or_else(|| eyre!("missing exposure position"))?
                    as usize;
                ensure!(
                    provider.contains_key(id)
                        && dispatch.actor == e.actor
                        && dispatch.data["sha256"] == d["request_sha256"]
                        && body["messages"][pos]["content"] == d["rendered"],
                    "wire mismatch for {id}"
                );
                if e.kind == "message.exposed" {
                    let message = d["id"].as_str().ok_or_else(|| eyre!("missing message"))?;
                    ensure!(
                        examined.contains(&(actor, message, id))
                            && exposures.insert((actor, message, id)),
                        "invalid exposure"
                    );
                }
            }
            "agent.response" => {
                ensure!(
                    provider.contains_key(id) && charged.contains(id),
                    "orphan response"
                );
                for m in d["exposures"]
                    .as_array()
                    .ok_or_else(|| eyre!("missing exposure list"))?
                {
                    ensure!(
                        exposures.contains(&(actor, m.as_str().unwrap_or_default(), id)),
                        "response lacks exposure"
                    );
                }
            }
            _ => (),
        }
    }
    ensure!(
        grants.len() == w.requests as usize && grants.len() == charged.len() + w.pending.len(),
        "reservation mismatch"
    );
    for (id, a) in &w.agents {
        ensure!(
            a.wallet.spent == spent.get(id.as_str()).copied().unwrap_or(0),
            "charge mismatch for {id}"
        );
    }
    for item in w.artifacts.values() {
        ensure!(
            item["hash"] == hash(serde_json::to_vec(&item["content"])?),
            "artifact digest mismatch"
        );
    }
    Ok(w)
}
pub fn trace(events: &[Event], key: &str) -> Result<Value> {
    let mut ids = BTreeSet::from([key]);
    for e in events {
        if e.kind == "message.published" && e.data["id"] == key {
            ids.insert(e.cause.as_deref().unwrap());
        }
        if e.kind == "message.exposed" && e.data["id"] == key {
            ids.insert(e.cause.as_deref().unwrap());
        }
    }
    let rows: Vec<_> = events
        .iter()
        .filter(|e| e.cause.as_deref().is_some_and(|id| ids.contains(id)))
        .collect();
    ensure!(!rows.is_empty(), "unknown message or request");
    Ok(json!(rows))
}
