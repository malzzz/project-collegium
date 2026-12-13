use crate::{
    communication, memory, policy,
    runtime::{Job, Outcome, Runtime},
    state::*,
    store::{Log, Store},
    study::{self, AllowancePolicy},
};
use eyre::{Result, ensure};
use futures::{StreamExt, stream};
use serde_json::json;

pub(crate) fn hold(w: &World, id: &str) -> u64 {
    if crate::calibration::get(&w.config).is_some() {
        study::output(w, id) + 1
    } else {
        study::cap(w, id)
    }
}

pub(crate) fn funding(w: &World, id: &str) -> Option<Fund> {
    let a = &w.agents[id];
    let cap = hold(w, id);
    let cadence = w.config.allocation.explore_every;
    let p = &a.wallet;
    let preferred = cadence != 0 && (a.turns + 1).is_multiple_of(cadence);
    if (preferred || p.regular < cap) && p.exploration >= cap {
        Some(Fund::Exploration)
    } else if (preferred || p.regular < cap) && p.personal >= cap {
        Some(Fund::Personal)
    } else if p.regular >= cap {
        Some(Fund::Regular)
    } else {
        None
    }
}

pub(crate) fn admit(w: &mut World, id: &str, fund: Fund, log: &mut Log) {
    crate::institution::on_admit(w, id, log);
    let out = study::output(w, id);
    let cap = hold(w, id);
    let a = w.agents.get_mut(id).unwrap();
    a.priority = 0;
    let p = &mut a.wallet;
    *p.balance(fund) -= cap;
    w.requests += 1;
    let mut ticket = Ticket {
        id: format!("q{}", w.requests),
        actor: id.to_owned(),
        cap,
        fund,
        selected: vec![],
        retrieved: vec![],
    };
    log.record(
        id,
        "budget.reserved",
        &ticket.id,
        json!({"fund":fund,"cap":cap,"round":w.round,"retry":a.failures}),
    );
    if let Some(stage) = &w.config.study {
        log.record(
            id,
            "allowance.selected",
            &ticket.id,
            json!({"stage":stage.stage,"input":w.config.model(id).input,
                "output":out,"retry":a.failures,"treatment":stage.allowances.recovery}),
        );
    }
    ticket.selected =
        communication::choose(w, id, &ticket.id, &w.config.communication.attention, log);
    ticket.retrieved = memory::context(w, id, &memory::Scoped, &memory::Recent);
    if !ticket.retrieved.is_empty() {
        log.record(
            id,
            "memory.retrieved",
            &ticket.id,
            json!({"via":"context","records":ticket.retrieved}),
        );
    }
    w.pending.push(ticket);
}

fn reserve(w: &mut World, log: &mut Log) {
    communication::deliver(w, log);
    let ids: Vec<_> = w.config.population.iter().map(|p| p.id.clone()).collect();
    let mut eligible = Vec::new();
    for id in &ids {
        let a = &w.agents[id];
        if a.inactive() || a.suspended || a.next_round > w.round || !crate::institution::due(w, id)
        {
            continue;
        }
        if let Some(fund) = funding(w, id) {
            eligible.push((id.clone(), fund));
            if w.config.study.is_some() {
                log.push(
                    Some(id),
                    "agent.ready",
                    None,
                    json!({"round":w.round,"turn":a.turns,"since":crate::store::now()}),
                );
            }
        }
    }
    for id in &ids {
        if w.requests >= w.config.limits.requests {
            break;
        }
        let a = &w.agents[id];
        if a.inactive() || a.suspended || a.next_round > w.round || !crate::institution::due(w, id)
        {
            continue;
        }
        let Some(fund) = funding(w, id) else {
            log.push(
                Some(id),
                "budget.exhausted",
                None,
                json!({"cap":study::cap(w,id),"wallet":a.wallet}),
            );
            w.agents.get_mut(id).unwrap().next_round = w.round + 1;
            continue;
        };
        if w.config.study.is_some() {
            let ticket = format!("q{}", w.requests + 1);
            let options:Vec<_>=eligible.iter().filter(|(other,_)| !w.pending.iter().any(|t|&t.actor==other))
                .map(|(actor,balance)|json!({"id":actor,"fund":balance,"protected":*balance!=Fund::Regular,"wallet":w.agents[actor].wallet,
                    "priority":0,"manager_priority":w.agents[actor].priority,"wait_ms":0,"cost":study::cap(w,actor),"reason":if actor==id{"roster"}else{"roster_queue"}})).collect();
            log.record(id,"scheduler.decision",&ticket,json!({"policy":"S0/1","selected":id,"eligible":options,
             "turn":a.turns,"wait_ms":0,"physical_free":w.config.limits.parallelism.saturating_sub(w.pending.len()),"reason":"roster"}));
        }
        admit(w, id, fund, log);
    }
}

pub(crate) fn job<'a>(w: &'a World, t: &'a Ticket, halt: &'a std::cell::Cell<bool>) -> Job<'a> {
    let started = std::time::Instant::now();
    let id = &t.actor;
    let a = &w.agents[id];
    let profile = w.config.profile(id);
    let mut model = w.config.model(id).clone();
    model.output = study::output(w, id);
    // An unrelated trajectory or sibling cannot supply a warm prefix to
    // the first request. The server still has to confirm zero cache reads.
    if crate::calibration::get(&w.config).is_some()
        && (a.turns == 0 || w.lineage["base_turns"][id] == a.turns)
        && let Some(q) = &mut model.llama
    {
        q.disable_cache = true;
    }
    let l = &w.config.limits;
    let mut prompt = json!({"agent":id,"role":profile.role,"turn":a.turns,"round":w.round,
        "protocol":w.config.evaluation,"objective":w.config.objective,"assigned":a.objective,"fund":t.fund,
        "workspace":memory::index(w,id),"receipts":a.receipts,"available":a.wallet,"institution":policy::supervision(w,id),
        "purpose":if t.fund==Fund::Regular{"research"}else{"protected independent exploration"}});
    if w.config.study.as_ref().is_some_and(|s| s.blind_balances) {
        prompt.as_object_mut().unwrap().remove("available");
        for report in prompt["institution"]["reports"].as_array_mut().unwrap() {
            let r = report.as_object_mut().unwrap();
            for k in ["regular", "grant", "spent"] {
                r.remove(k);
            }
        }
    }
    if crate::institution::rules(&w.config).is_some_and(|r| r.social_actions > 0) {
        prompt["circles"] = crate::institution::memberships(w, id);
    }
    let mut input = json!({"tools":profile.tools,"entries":a.entries,"model":model,
        "instruction":profile.instruction,"prompt":prompt.to_string(),"injections":t.selected.iter().map(|mid|w.messages[mid].render(id)).chain(t.retrieved.iter().cloned()).collect::<Vec<_>>()});
    if let Some(c) = crate::calibration::get(&w.config) {
        crate::calibration::project(c, a, &mut input);
    }
    if (l.compact_every > 0 && a.turns > 0 && a.turns.is_multiple_of(l.compact_every))
        || a.extraction_at == Some(a.turns)
    {
        input["compact"] = json!({"summary":format!("Recent personal journal: {}",serde_json::to_string(&a.journal.iter().rev().take(3).collect::<Vec<_>>()).unwrap()),"tokens":a.last_input});
    }
    Job {
        price: None,
        worker: crate::calibration::get(&w.config).map_or(0, |s| s.workers[id]),
        prepare_us: crate::provider::micros(started),
        ticket: t,
        halt,
        model,
        input,
        timeout_ms: l.timeout_ms,
        max_tools: l.tools_per_request,
    }
}
pub async fn preview(mut w: World, pi: &crate::runtime::Pi) -> Result<serde_json::Value> {
    ensure!(
        w.pending.is_empty()
            && ((w.status == "created" && w.requests == 0)
                || (w.requests == 3
                    && crate::phase::inkling::matched(&w.lineage)
                    && w.config
                        .study
                        .as_ref()
                        .is_some_and(|s| crate::phase::inkling::arm(&s.stage).is_some()
                            || crate::phase::swift::inherited(&s.stage)))),
        "preview requires a fresh run or registered continuation"
    );
    reserve(&mut w, &mut Log::default());
    let mut result = Vec::new();
    let halt = std::cell::Cell::new(false);
    for ticket in &w.pending {
        let req = job(&w, ticket, &halt);
        let raw = tokio::time::timeout(
            std::time::Duration::from_millis(req.timeout_ms),
            pi.preview(req.input),
        )
        .await??;
        result.push(json!({"label":ticket.actor,"body":raw}));
    }
    Ok(json!(result))
}

fn settle(w: &mut World, results: Vec<Outcome>, log: &mut Log) -> Result<()> {
    assert_eq!(w.pending.len(), results.len());
    let snapshot = crate::institution::rules(&w.config).map(|_| w.clone());
    for (ticket, outcome) in std::mem::take(&mut w.pending).into_iter().zip(results) {
        let mut view = snapshot.clone();
        if let Some(v) = &mut view {
            communication::acknowledge(
                v,
                &ticket.actor,
                &ticket.selected,
                &ticket.id,
                &mut Log::default(),
            );
        }
        settle_one(w, ticket, outcome, log, view.as_mut(), Default::default())?;
    }
    if w.agents
        .values()
        .all(|a| a.inactive() || a.suspended || a.next_round > w.round)
    {
        w.round += 1;
        log.system("round.closed", json!({"round":w.round}));
    }
    Ok(())
}

pub(crate) fn settle_one(
    w: &mut World,
    t: Ticket,
    mut outcome: Outcome,
    log: &mut Log,
    mut view: Option<&mut World>,
    mut prepared: std::collections::VecDeque<Result<serde_json::Value>>,
) -> Result<()> {
    let id = &t.actor;
    let current = study::output(w, id);
    let a = w.agents.get_mut(id).unwrap();
    let spent = outcome
        .usage
        .map(|(i, o)| i + o)
        .unwrap_or(if outcome.sent { t.cap } else { 0 });
    let overshoot = spent.saturating_sub(t.cap);
    let refund = t.cap.saturating_sub(spent);
    *a.wallet.balance(t.fund) += refund;
    a.wallet.spent += spent;
    a.wallet.overshoot += overshoot;
    let source = if !outcome.sent {
        "undispatched"
    } else if outcome.usage.is_none() {
        "reserved_upper_estimate"
    } else if w.config.model(id).loopback_port.is_none() {
        "fixture_estimate"
    } else {
        "provider_reported"
    };
    log.record(id,"budget.consumed",&t.id,json!({"spent":spent,"fund":t.fund,"source":source,"usage":outcome.usage,
            "refund":refund,"overshoot":overshoot,"elapsed_ms":outcome.elapsed_ms,"communication":!t.selected.is_empty()}));
    if outcome.mismatch {
        log.record(
            id,
            "budget.measurement_mismatch",
            &t.id,
            json!({"reported":outcome.usage,"excess":overshoot}),
        );
    }
    if outcome.series_limit && w.status != "overrun" {
        w.status = "series_limit".into();
    }
    if overshoot > 0 || outcome.mismatch {
        w.status = "overrun".into();
    }
    if a.cancelled {
        log.record(
            id,
            "attempt.failed",
            &t.id,
            json!({"error":"cancelled","retry":false,"staged_discarded":outcome.intents.len()}),
        );
    } else if let Some(mut result) = outcome.result.take() {
        if crate::calibration::get(&w.config).is_some() {
            let injections = t
                .selected
                .iter()
                .map(|mid| w.messages[mid].render(id))
                .chain(t.retrieved.iter().cloned())
                .collect::<Vec<_>>();
            a.injections.push(injections);
        }
        if a.extraction_at == Some(a.turns)
            || (w.config.limits.compact_every != 0
                && a.turns > 0
                && a.turns.is_multiple_of(w.config.limits.compact_every))
        {
            log.record(
                id,
                "context.compacted",
                &t.id,
                json!({"mode":"journal_extract","model_tokens":0}),
            );
        }
        a.entries = serde_json::from_value(result["entries"].take()).unwrap();
        a.last_input = outcome.usage.unwrap_or_default().0;
        a.turns += 1;
        a.failures = 0;
        a.next_output = None;
        a.next_round = w.round.saturating_add(1);
        a.receipts.clear();
        log.record(
            id,
            "agent.response",
            &t.id,
            json!({"response":result,"exposures":t.selected}),
        );
        communication::acknowledge(w, id, &t.selected, &t.id, log);
        for intent in outcome.intents {
            if let Some(ref mut view) = view {
                let ready = if intent["name"] == "compute" {
                    prepared.pop_front()
                } else {
                    None
                };
                policy::apply_at(w, &t, log, intent, Some(view), ready)?;
            } else {
                policy::apply(w, &t, log, intent)?;
            }
        }
    } else {
        a.failures += 1;
        let mut retry = !outcome.series_limit && a.failures <= w.config.limits.retries;
        if outcome.length
            && let Some(s) = &w.config.study
        {
            let next = s.allowances.on_length(current);
            retry &= next.is_some() && !outcome.mismatch;
            if retry {
                a.next_output = next;
            }
            log.record(id,"allowance.limited",&t.id,json!({"previous":current,"next":if retry{next}else{None},"policy":s.allowances.recovery,
                    "discarded_batch":true,"retry":retry}));
        }
        log.record(
            id,
            "attempt.failed",
            &t.id,
            json!({"error":outcome.error,"retry":retry,"staged_discarded":outcome.intents.len()}),
        );
        if !retry {
            a.failed = true;
            log.record(id, "agent.failed", &t.id, json!({}));
        }
    }
    Ok(())
}
pub(crate) fn record_view(db: &Store, w: &World, job: &Job<'_>, cut: i64) -> Result<()> {
    let t = job.ticket;
    let study = w.config.study.as_ref().unwrap();
    db.raw(&t.actor,"inference.view",&t.id,json!({"cut":cut,"input_hash":crate::store::hash(serde_json::to_vec(&job.input)?),
         "turn":w.agents[&t.actor].turns,"stage":study.stage,"organization":study.organization,
         "schedule":study.schedule,"model":job.model.id,"output":job.model.output,
         "selected":t.selected,"memory":t.retrieved.len(),"objective":crate::store::hash(&w.agents[&t.actor].objective)}))
}
/// Refill each physical slot independently. Reorder only at the durable
/// boundary so a slow provider never determines who receives a grant first.
async fn wave(db: &Store, w: &World, runtime: &impl Runtime, cut: i64) -> Result<Vec<Outcome>> {
    let halt = &std::cell::Cell::new(false);
    let mut inflight = stream::iter(w.pending.iter().enumerate().map(|(i, t)| async move {
        let outcome = if halt.get() {
            Outcome {
                error: Some("reservation revoked after overrun".into()),
                ..Default::default()
            }
        } else {
            let job = job(w, t, halt);
            if w.config.study.is_some()
                && let Err(e) = record_view(db, w, &job, cut)
            {
                return (
                    i,
                    Outcome {
                        storage_failure: true,
                        error: Some(e.to_string()),
                        ..Default::default()
                    },
                );
            }
            runtime.execute(db, job).await
        };
        (i, outcome)
    }))
    .buffer_unordered(w.config.limits.parallelism);
    let mut ordered: Vec<_> = (0..w.pending.len()).map(|_| Outcome::default()).collect();
    while let Some((i, outcome)) = inflight.next().await {
        if outcome.storage_failure {
            eyre::bail!("storage failure, wave left pending: {:?}", outcome.error);
        }
        ordered[i] = outcome;
    }
    Ok(ordered)
}

pub async fn run(db: &Store, runtime: &impl Runtime, rounds: Option<u32>) -> Result<World> {
    let mut w = db.replay(None)?;
    if w.asynchronous() {
        return crate::scheduler::run(db, runtime, w, rounds).await;
    }
    ensure!(
        matches!(w.status.as_str(), "created" | "suspended" | "running"),
        "run is terminal"
    );
    let mut before = serde_json::to_value(&w)?;
    let mut log = Log::default();
    log.system(
        "run.started",
        json!({"from":w.status,"provenance":crate::provenance()?}),
    );
    for (id, a) in &w.agents {
        if !a.entries.is_empty() && !a.inactive() && !a.suspended {
            log.push(Some(id), "session.resumed", None, json!({"round":w.round}));
        }
    }
    w.status = "running".into();
    if !w.pending.is_empty() {
        let events = db.events(None)?;
        let lost = interrupted(&w, &events);
        settle(&mut w, lost, &mut log)?;
        log.system("run.recovered", json!({}));
    }
    let until = w.round.saturating_add(rounds.unwrap_or(u32::MAX));

    loop {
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
                "suspend" => w.status = "suspended".into(),
                "stop" => w.status = "stopped".into(),
                _ => {
                    if let Some(a) = id.and_then(|s| w.agents.get_mut(&s)) {
                        match action.as_str() {
                            "cancel" => a.cancelled = true,
                            "pause" => a.suspended = true,
                            "wake" => a.suspended = false,
                            _ => eyre::bail!("invalid persisted control"),
                        }
                    }
                }
            }
        }
        if w.status == "running" {
            if w.agents.values().all(|a| a.failed) {
                w.status = "failed".into();
            } else if w.round >= w.config.limits.rounds || w.requests >= w.config.limits.requests {
                w.status = "limit".into();
            } else if w.agents.values().all(Agent::inactive) {
                w.status = "inactive".into();
            } else if w.round >= until || w.agents.values().all(|a| a.inactive() || a.suspended) {
                w.status = "suspended".into();
            }
        }
        if w.status == "running" && !runtime.can_admit()? {
            w.status = "series_limit".into();
            log.system("series.exhausted", json!({"requests":w.requests}));
        }
        if w.status != "running" {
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
            }
            if w.config.models.values().any(|m| m.llama.is_some()) {
                log.system("run.profiled", db.timing());
            }
            log.system("run.boundary", json!({"status":w.status,"round":w.round}));
            db.commit(&mut before, &w, log)?;
            return Ok(w);
        }
        reserve(&mut w, &mut log);
        if w.pending.is_empty() {
            let next = w
                .agents
                .iter()
                .filter(|(id, a)| {
                    let p = &a.wallet;
                    !a.inactive()
                        && !a.suspended
                        && a.next_round > w.round
                        && p.regular.max(p.personal).max(p.exploration) >= study::cap(&w, id)
                })
                .map(|(_, a)| a.next_round)
                .min();
            let mail = w.config.study.as_ref().and_then(|_| {
                w.messages
                    .values()
                    .flat_map(|m| m.routes.values())
                    .filter(|r| r.status == communication::Status::Queued && r.ready > w.round)
                    .map(|r| r.ready)
                    .min()
            });
            if let Some(n) = next.into_iter().chain(mail).min() {
                let resume = n.min(until).min(w.config.limits.rounds);
                log.system("round.idle", json!({"from":w.round,"until":resume}));
                w.round = resume;
            } else if w
                .config
                .population
                .iter()
                .any(|p| !crate::institution::due(&w, &p.id) && funding(&w, &p.id).is_some())
            {
                w.status = "quiescent".into();
            } else {
                w.status = "exhausted".into();
            }
            continue;
        }
        let cut = db.commit(&mut before, &w, std::mem::take(&mut log))?;
        let results = wave(db, &w, runtime, cut).await?;
        settle(&mut w, results, &mut log)?;
        db.commit(&mut before, &w, std::mem::take(&mut log))?;
    }
}

pub(crate) fn interrupted(w: &World, events: &[crate::store::Event]) -> Vec<Outcome> {
    w.pending
        .iter()
        .map(|t| Outcome {
            length: events.iter().any(|e| {
                e.kind == "provider.response"
                    && e.cause.as_ref() == Some(&t.id)
                    && e.data["metrics"]["finish"] == "length"
            }),
            series_limit: events
                .iter()
                .any(|e| e.kind == "series.denied" && e.cause.as_ref() == Some(&t.id)),
            sent: events
                .iter()
                .any(|e| e.kind == "provider.dispatch" && e.cause.as_ref() == Some(&t.id)),
            mismatch: events.iter().any(|e| {
                e.kind == "provider.response"
                    && e.cause.as_ref() == Some(&t.id)
                    && e.data["mismatch"] == true
            }),
            usage: events
                .iter()
                .find(|e| e.kind == "provider.response" && e.cause.as_ref() == Some(&t.id))
                .and_then(|e| serde_json::from_value(e.data["usage"].clone()).ok()),
            intents: events
                .iter()
                .filter(|e| e.kind == "tool.staged" && e.cause.as_ref() == Some(&t.id))
                .map(|e| e.data.clone())
                .collect(),
            error: Some("interrupted wave".into()),
            ..Default::default()
        })
        .collect()
}
