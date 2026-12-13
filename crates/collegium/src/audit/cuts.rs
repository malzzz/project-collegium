//! Semantic cross-check of the admission cut, beyond checking the event chain.
use crate::{
    engine,
    state::World,
    store::{Event, hash},
};
use eyre::{Result, ensure, eyre};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

pub(super) fn verify(events: &[Event]) -> Result<()> {
    let mut state = Value::Null;
    let mut live = BTreeMap::new();
    let mut queued = BTreeSet::new();
    let mut decisions = BTreeMap::new();
    let mut frozen = BTreeMap::new();
    let mut rendering = BTreeMap::new();
    let mut prices: BTreeMap<&str, &Value> = BTreeMap::new();
    let mut projections = BTreeMap::new();
    let mut confirmed = BTreeSet::new();
    let mut viewed = BTreeSet::new();
    let mut started = BTreeSet::new();
    let mut settled = BTreeSet::new();
    let mut paid = BTreeSet::new();
    let mut responses = BTreeSet::new();
    let mut exposed: BTreeMap<&str, Vec<Value>> = BTreeMap::new();
    let halt = std::cell::Cell::new(false);
    for e in events {
        let d = &e.data;
        let actor = e.actor.as_deref().unwrap_or_default();
        let q = e.cause.as_deref().unwrap_or_default();
        match e.kind.as_str() {
            "scheduler.decision" => {
                ensure!(
                    d["selected"] == actor
                        && d["eligible"].as_array().is_some_and(|v| v
                            .iter()
                            .filter(|x| x["id"] == actor)
                            .count()
                            == 1)
                        && decisions.insert(q, actor).is_none(),
                    "invalid scheduler decision"
                )
            }
            "budget.reserved" => {
                ensure!(
                    decisions.get(q) == Some(&actor) && live.insert(actor, q).is_none(),
                    "double admission or missing selection"
                );
                queued.insert(q);
            }
            "state.commit" => {
                let patch: json_patch::Patch = serde_json::from_value(d["patch"].clone())?;
                json_patch::patch(&mut state, &patch)?;
                let world: World = serde_json::from_value(state.clone())?;
                world.check()?;
                ensure!(
                    d["quiescent"] == live.is_empty() && live.len() == world.pending.len(),
                    "invalid quiescence"
                );
                for t in &world.pending {
                    ensure!(
                        live.get(t.actor.as_str()).copied() == Some(&t.id),
                        "lost reservation"
                    );
                    if queued.remove(t.id.as_str()) {
                        let job = engine::job(&world, t, &halt);
                        if job.input.get("projection").is_some() {
                            ensure!(t.cap == job.model.output + 1, "wrong hold");
                            rendering.insert(t.id.clone(), job.input.clone());
                        }
                        frozen.insert(
                            t.id.clone(),
                            (
                                e.seq,
                                hash(serde_json::to_vec(&job.input)?),
                                job.input["injections"].clone(),
                                job.model.output,
                            ),
                        );
                    }
                    if let Some(price) = prices.get(t.id.as_str()) {
                        ensure!(
                            price["cap"] == t.cap && price["fund"] == json!(t.fund),
                            "different committed reservation"
                        );
                        confirmed.insert(t.id.clone());
                    }
                }
                ensure!(queued.is_empty(), "uncommitted reservation");
            }
            "inference.view" => {
                let (cut, h, _, cap) = frozen.get(q).ok_or_else(|| eyre!("no funded snapshot"))?;
                ensure!(
                    live.get(actor) == Some(&q)
                        && viewed.insert(q)
                        && d["cut"] == *cut
                        && d["input_hash"] == *h
                        && d["output"] == *cap,
                    "admission view mismatch for {q}"
                );
            }
            "worker.started" => {
                ensure!(
                    viewed.contains(q) && live.get(actor) == Some(&q) && started.insert(q),
                    "invalid worker {q}"
                );
            }
            "context.projected" => {
                ensure!(
                    started.contains(q) && projections.insert(q, d).is_none(),
                    "invalid projection"
                );
            }
            "budget.priced" => {
                ensure!(
                    rendering.contains_key(q)
                        && started.contains(q)
                        && prices.insert(q, d).is_none(),
                    "unattributed or duplicate quote"
                );
            }
            "provider.dispatch" => {
                ensure!(
                    started.contains(q) && live.get(actor) == Some(&q),
                    "unfunded dispatch"
                );
                let raw: Value = serde_json::from_str(d["body"].as_str().unwrap_or_default())?;
                let (_, _, injections, output) = &frozen[q];
                let messages = raw["messages"]
                    .as_array()
                    .ok_or_else(|| eyre!("missing messages"))?;
                if let Some(input) = rendering.remove(q) {
                    crate::calibration::check_interface(&input, &raw)?;
                    let checked = crate::calibration::validate_wire(&input, messages)?;
                    let projection = projections
                        .get(q)
                        .ok_or_else(|| eyre!("unrecorded projection"))?;
                    ensure!(
                        confirmed.contains(q)
                            && prices[q]["sha256"] == d["sha256"]
                            && d["input_cap"] == d["measured_input"]
                            && d["measured_input"] == prices[q]["input"]
                            && projection["validated"] == checked
                            && projection["sha256"] == d["sha256"]
                            && projection["history"] == input["projection"]["history"]
                            && projection["from_turn"] == input["projection"]["start"]
                            && projection["retained"]
                                == input["projection"]["past"].as_array().unwrap().len(),
                        "unpriced or invalid history"
                    );
                }
                let items = injections.as_array().unwrap();
                ensure!(
                    raw["max_tokens"] == *output
                        && d["output_cap"] == *output
                        && messages.len() >= items.len()
                        && messages
                            .iter()
                            .rev()
                            .zip(items.iter().rev())
                            .all(|(m, x)| m["role"] == "user" && m["content"] == *x),
                    "dispatched view mismatch"
                );
            }
            "provider.response" => {
                responses.insert(q);
            }
            "message.exposed" | "memory.exposed" => {
                exposed.entry(q).or_default().push(d["rendered"].clone())
            }
            "budget.consumed" => {
                ensure!(live.remove(actor) == Some(q), "settlement actor mismatch");
                rendering.remove(q);
                paid.insert(q);
            }
            "institution.settled" => {
                ensure!(
                    paid.contains(q)
                        && settled.insert(q)
                        && (d["recovered"] == true
                            || frozen.get(q).is_some_and(|f| d["cut"] == f.0)),
                    "wrong settlement cut"
                );
            }
            _ => {}
        }
    }
    for q in responses {
        ensure!(
            frozen
                .get(q)
                .is_some_and(|f| f.2 == json!(exposed.remove(q).unwrap_or_default())),
            "incomplete exposure record {q}"
        );
    }
    ensure!(exposed.is_empty(), "orphan exposure");
    let current: World = serde_json::from_value(state)?;
    ensure!(
        !current.asynchronous() || paid == settled,
        "unsettled async charge"
    );
    Ok(())
}
