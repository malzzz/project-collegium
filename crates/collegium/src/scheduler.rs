//! A single durable owner polls independent SDK workers and isolated scientific
//! jobs. Every launch owns an immutable cut. Only the owner mutates live state.
mod rank;
use crate::{
    audit, communication, computation, engine,
    runtime::{Outcome, Runtime},
    state::{Agent, Ticket, World},
    store::{Log, Store, now},
    study::Schedule,
};
use eyre::{Result, ensure, eyre};
use futures::{FutureExt, StreamExt, future::LocalBoxFuture, stream::FuturesUnordered};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{
    cell::Cell,
    collections::{BTreeMap, VecDeque},
    path::Path,
    time::{Duration, Instant},
};
use tokio::time::{sleep, timeout};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Ready {
    pub since: i64,
    pub admissions: u32,
}

struct Work {
    ticket: Ticket,
    cut: i64,
    view: World,
    outcome: Outcome,
    prepared: VecDeque<Result<Value>>,
    computed: bool,
}
type Jobs<'a> = FuturesUnordered<LocalBoxFuture<'a, Result<Work>>>;

async fn infer(
    db: &Store,
    runtime: &impl Runtime,
    mut view: World,
    cut: i64,
    halt: &Cell<bool>,
    prices: crate::calibration::Sender,
) -> Result<Work> {
    let ticket = view.pending.last().unwrap().clone();
    let mut job = engine::job(&view, &ticket, halt);
    if crate::calibration::get(&view.config).is_some() {
        job.price = Some(prices);
    }
    engine::record_view(db, &view, &job, cut)?;
    let outcome = runtime.execute(db, job).await;
    ensure!(
        !outcome.storage_failure,
        "worker storage failure. Keep the reservation for recovery"
    );
    // A selected publication becomes readable by this actor if its turn
    // succeeds. This private projection is never copied back into the world.
    if outcome.result.is_some() {
        communication::acknowledge(
            &mut view,
            &ticket.actor,
            &ticket.selected,
            &ticket.id,
            &mut Log::default(),
        );
    }
    Ok(Work {
        ticket,
        cut,
        view,
        outcome,
        prepared: VecDeque::new(),
        computed: false,
    })
}

async fn compute(mut work: Work) -> Result<Work> {
    tokio::task::spawn_blocking(move || {
        let t = &work.ticket;
        ensure!(
            work.view
                .config
                .profile(&t.actor)
                .tools
                .iter()
                .any(|s| s == "compute"),
            "unapproved scientific computation"
        );
        for item in work
            .outcome
            .intents
            .iter()
            .filter(|v| v["name"] == "compute")
        {
            let output = computation::prepare(&work.view, t, &item["args"]);
            if let Err(ref error) = output
                && error.downcast_ref::<computation::BoundaryFault>().is_some()
            {
                return Err(eyre!("scientific sandbox unavailable"));
            }
            work.prepared.push_back(output);
        }
        work.computed = true;
        Ok(work)
    })
    .await?
}

fn controls(db: &Store, w: &mut World, log: &mut Log) -> Result<()> {
    for (key, action, id) in db.controls(w.control)? {
        w.control = key;
        log.push(
            id.as_deref(),
            "control.applied",
            None,
            json!({"action":action,"id":key}),
        );
        if matches!(w.status.as_str(), "overrun" | "series_limit") {
            continue;
        }
        match action.as_str() {
            "stop" => w.drain = Some("stopped".into()),
            "suspend" | "drain" => {
                if w.drain.is_none() {
                    w.drain = Some("suspended".into())
                }
            }
            _ => {
                let actor = id.ok_or_else(|| eyre!("control needs actor"))?;
                let a = w
                    .agents
                    .get_mut(&actor)
                    .ok_or_else(|| eyre!("unknown controlled identity"))?;
                match action.as_str() {
                    "cancel" => a.cancelled = true,
                    "pause" => a.suspended = true,
                    "wake" => {
                        a.suspended = false;
                        a.next_round = w.round;
                    }
                    _ => eyre::bail!("unrecognized control"),
                }
            }
        }
    }
    Ok(())
}

fn finish(db: &Store, w: &mut World, before: &mut Value, mut log: Log) -> Result<()> {
    ensure!(w.pending.is_empty(), "cannot close with outstanding work");
    if !matches!(w.status.as_str(), "overrun" | "series_limit")
        && let Some(status) = w.drain.take()
    {
        w.status = status;
    }
    if w.status == "suspended" {
        for (id, a) in &w.agents {
            if !a.inactive() {
                log.push(
                    Some(id),
                    "session.suspended",
                    None,
                    json!({"round":w.round}),
                );
            }
        }
        log.system(
            "study.checkpoint",
            json!({"round":w.round,"requests":w.requests,"watermark":w.control}),
        );
    }
    log.system("run.profiled", db.timing());
    log.system("run.boundary", json!({"round":w.round,"status":w.status}));
    db.commit(before, w, log)?;
    Ok(())
}

fn checkpoint(db: &Store, key: i64) -> Result<Option<Value>> {
    let events = db.events(None)?;
    let Some(last) = events.last() else {
        return Ok(None);
    };
    if last.kind != "state.commit" || last.data["quiescent"] != true {
        return Ok(None);
    }
    let w = audit::verify(&events)?;
    if w.control < key || w.drain.is_some() {
        return Ok(None);
    }
    ensure!(
        w.status == "suspended" && w.pending.is_empty(),
        "drain superseded by terminal condition"
    );
    Ok(Some(
        json!({"sequence":last.seq,"hash":last.hash,"state":last.data["digest"],"control":key,"status":w.status}),
    ))
}

pub async fn drain(path: &Path, wait_ms: u64) -> Result<Value> {
    let db = Store::open(path)?;
    let mut w = db.replay(None)?;
    ensure!(
        w.asynchronous() && matches!(w.status.as_str(), "created" | "running" | "suspended"),
        "requires an active or resumable asynchronous study"
    );
    let key = db.signal("drain", None)?;
    let started = Instant::now();
    loop {
        if let Some(receipt) = checkpoint(&db, key)? {
            return Ok(receipt);
        }
        if let Ok(_guard) = Store::lock(path) {
            w = db.replay(None)?;
            ensure!(
                w.pending.is_empty(),
                "owner interrupted. Resume with original ledger to reconcile pending grants"
            );
            ensure!(
                matches!(w.status.as_str(), "created" | "running" | "suspended"),
                "study terminated before drain"
            );
            if w.control < key {
                let mut before = serde_json::to_value(&w)?;
                let mut log = Log::default();
                controls(&db, &mut w, &mut log)?;
                finish(&db, &mut w, &mut before, log)?;
            }
            return checkpoint(&db, key)?.ok_or_else(|| eyre!("drain incomplete"));
        }
        ensure!(
            started.elapsed() < Duration::from_millis(wait_ms),
            "drain timed out. Request still queued"
        );
        sleep(Duration::from_millis(80)).await;
    }
}

fn advance_or_close(w: &mut World, until: &BTreeMap<String, u32>, log: &mut Log) -> bool {
    let horizon = w.config.limits.rounds;
    let runnable = |id: &str, a: &Agent| {
        !a.inactive() && !a.suspended && a.turns < until[id] && engine::funding(w, id).is_some()
    };
    let next = w
        .agents
        .iter()
        .filter(|(id, a)| runnable(id, a) && a.next_round > w.round)
        .map(|(_, a)| a.next_round)
        .min();
    let mail = w
        .messages
        .values()
        .flat_map(|m| m.routes.iter())
        .filter(|(id, r)| {
            r.status == communication::Status::Queued
                && r.ready > w.round
                && runnable(id, &w.agents[*id])
        })
        .map(|(_, r)| r.ready)
        .min();
    if let Some(tick) = next.into_iter().chain(mail).min() {
        log.system("scheduler.idle", json!({"from":w.round,"until":tick}));
        w.round = tick;
        return true;
    }
    w.status =
        if w.agents.values().all(|a| a.failed) {
            "failed"
        } else if w.agents.values().all(Agent::inactive) {
            "inactive"
        } else if w
            .agents
            .values()
            .all(|a| a.inactive() || a.turns >= horizon)
        {
            "limit"
        } else if w.agents.iter().any(|(id, a)| {
            !a.inactive() && a.turns < horizon && (a.suspended || a.turns >= until[id])
        }) {
            "suspended"
        } else if w
            .agents
            .iter()
            .any(|(id, a)| runnable(id, a) && !crate::institution::due(w, id))
        {
            "quiescent"
        } else {
            "exhausted"
        }
        .into();
    false
}

pub async fn run(
    db: &Store,
    runtime: &impl Runtime,
    mut w: World,
    rounds: Option<u32>,
) -> Result<World> {
    ensure!(
        matches!(w.status.as_str(), "created" | "running" | "suspended")
            || (matches!(w.status.as_str(), "overrun" | "series_limit") && !w.pending.is_empty()),
        "run is terminal"
    );
    let mut before = serde_json::to_value(&w)?;
    let mut log = Log::default();
    log.system(
        "run.started",
        json!({"from":w.status,"provenance":crate::provenance()?}),
    );
    if !matches!(w.status.as_str(), "overrun" | "series_limit") {
        w.status = "running".into();
    }
    for (id, a) in &w.agents {
        if !a.entries.is_empty() && !a.inactive() && !a.suspended {
            log.push(Some(id), "session.resumed", None, json!({"round":w.round}));
        }
    }
    controls(db, &mut w, &mut log)?;
    if !w.pending.is_empty() {
        let lost = engine::interrupted(&w, &db.events(None)?);
        for (t, out) in std::mem::take(&mut w.pending).into_iter().zip(lost) {
            let actor = t.actor.clone();
            let ticket = t.id.clone();
            engine::settle_one(&mut w, t, out, &mut log, None, Default::default())?;
            log.record(
                &actor,
                "institution.settled",
                &ticket,
                json!({"round":w.round,"recovered":true}),
            );
            w.round = w.round.saturating_add(1);
        }
        log.system("run.recovered", json!({"scope":"pending_only"}));
        db.commit(&mut before, &w, std::mem::take(&mut log))?;
    }
    let until: BTreeMap<_, _> = w
        .agents
        .iter()
        .map(|(id, a)| {
            (
                id.clone(),
                w.config
                    .limits
                    .rounds
                    .min(a.turns.saturating_add(rounds.unwrap_or(u32::MAX))),
            )
        })
        .collect();
    let slots = w.config.limits.parallelism;
    let policy = w.config.study.as_ref().unwrap().schedule;
    let halt = Cell::new(false);
    let mut jobs = Jobs::new();
    let (prices, mut quotes) = tokio::sync::mpsc::unbounded_channel();
    let mut active = 0;
    loop {
        controls(db, &mut w, &mut log)?;
        let capacity = runtime.can_admit()?;
        if !capacity && jobs.is_empty() && w.status == "running" && w.drain.is_none() {
            w.status = "series_limit".into();
            log.system("series.exhausted", json!({"requests":w.requests}));
        }
        let closing = !capacity
            || w.drain.is_some()
            || matches!(w.status.as_str(), "overrun" | "series_limit")
            || halt.get()
            || w.requests >= w.config.limits.requests;
        if !closing {
            communication::deliver(&mut w, &mut log);
            let ready = rank::collect(&mut w, &until, &mut log);
            if !ready.is_empty() && active < slots && jobs.len() < 2 * slots {
                rank::grant(&mut w, &ready, active, &mut log, &policy)?;
                let cut = db.commit(&mut before, &w, std::mem::take(&mut log))?;
                let copy = Instant::now();
                let view = w.clone();
                if crate::calibration::get(&w.config).is_some() {
                    let t = w.pending.last().unwrap();
                    db.raw(
                        &t.actor,
                        "view.copied",
                        &t.id,
                        json!({"elapsed_us":crate::provider::micros(copy)}),
                    )?;
                }
                jobs.push(infer(db, runtime, view, cut, &halt, prices.clone()).boxed_local());
                active += 1;
                continue;
            }
            if jobs.is_empty() && advance_or_close(&mut w, &until, &mut log) {
                continue;
            }
        }
        if jobs.is_empty() {
            if w.status == "running" && w.drain.is_none() {
                w.status = "limit".into();
            }
            finish(db, &mut w, &mut before, log)?;
            return Ok(w);
        }
        if !log.0.is_empty() {
            db.commit(&mut before, &w, std::mem::take(&mut log))?;
        }
        // Poll durable control requests even if no worker has finished.
        let done = tokio::select! {
            Some(p)=quotes.recv()=>{
                if !p.answer.is_closed(){
                    controls(db,&mut w,&mut log)?;
                    crate::calibration::price(db,&mut w,&mut before,std::mem::take(&mut log),p)?;
                }
                continue;
            }
            result=timeout(Duration::from_millis(25),jobs.next())=>{
                let Ok(Some(done))=result else {continue;};
                done
            }
        };
        let mut done = done?;
        controls(db, &mut w, &mut log)?;
        let id = &done.ticket.actor;
        let key = &done.ticket.id;
        if !done.computed {
            active -= 1;
            if done.outcome.result.is_some()
                && !w.agents[id].cancelled
                && done.outcome.intents.iter().any(|v| v["name"] == "compute")
            {
                log.record(id, "science.started", key, json!({"cut":done.cut}));
                db.commit(&mut before, &w, std::mem::take(&mut log))?;
                jobs.push(compute(done).boxed_local());
                continue;
            }
        } else {
            log.record(
                id,
                "science.finished",
                key,
                json!({"count":done.prepared.len()}),
            );
        }
        let position = w
            .pending
            .iter()
            .position(|t| t.id == *key && t.actor == *id)
            .ok_or_else(|| eyre!("missing ticket"))?;
        let ticket = w.pending.remove(position);
        let age = w.round.saturating_sub(done.view.round);
        let charge_time = now();
        engine::settle_one(
            &mut w,
            ticket,
            done.outcome,
            &mut log,
            Some(&mut done.view),
            done.prepared,
        )?;
        log.record(id,"institution.settled",key,json!({"round":w.round,"cut":done.cut,"age":age,"settled_ms":charge_time,"active":active}));
        w.round = w.round.saturating_add(1);
        db.commit(&mut before, &w, std::mem::take(&mut log))?;
    }
}
