//! Authority is evaluated against the immutable roster and current ledger.
//! Model text and staging acknowledgements never grant resources.
use crate::{
    communication,
    config::{Channel, Role},
    state::{Ticket, World},
    store::Log,
};
use eyre::{Result, bail, ensure};
use serde_json::{Value, json};

pub fn supervision(w: &World, id: &str) -> Value {
    let m = w.config.member(id);
    let reports:Vec<_>=w.config.population.iter().filter(|p| w.config.communication.channel!=Channel::Isolated && p.reports_to.as_deref()==Some(id))
        .map(|p|{
            let a=&w.agents[&p.id];
            json!({"id":p.id,"group":p.group,"role":w.config.profile(&p.id).role,"turns":a.turns,
                "suspended":a.suspended,"cancelled":a.cancelled,"spent":a.wallet.spent,"regular":a.wallet.regular,
                "grant":crate::study::cap(w,&p.id),"published":a.sent})
        }).collect();
    let contacts: Vec<_> = w
        .config
        .population
        .iter()
        .filter(|p| communication::linked(&w.config, id, &p.id))
        .map(|p| json!({"id":p.id,"group":p.group,"role":w.config.profile(&p.id).role}))
        .collect();
    let mail: Vec<_> = w
        .messages
        .values()
        .filter(|m| {
            m.routes.get(id).is_some_and(|r| {
                matches!(
                    r.status,
                    communication::Status::Delivered | communication::Status::Stored
                )
            })
        })
        .map(|m| m.id.clone())
        .collect();
    json!({"manager":m.reports_to,"group":m.group,"reports":reports,"contacts":contacts,
        "mailbox":mail,"channel":w.config.communication.channel,"managed":w.config.allocation.managed})
}
fn report(w: &World, boss: &str, target: &str) -> bool {
    w.agents
        .get(target)
        .is_some_and(|a| w.config.study.is_none() || !a.inactive())
        && w.config.profile(boss).role.leads()
        && w.config.member(target).reports_to.as_deref() == Some(boss)
}
fn allocate(w: &mut World, t: &Ticket, args: &Value, log: &mut Log) -> Result<Value> {
    let id = &t.actor;
    let target = args["target"].as_str().unwrap_or_default();
    let source = args["from"].as_str().unwrap_or(id);
    let pool = args["pool"].as_str().unwrap_or("regular");
    let amount = args["amount"].as_u64().unwrap_or_default();
    let policy = &w.config.allocation;
    ensure!(
        policy.managed
            && w.config.communication.channel != Channel::Isolated
            && report(w, id, target),
        "not authorized"
    );
    ensure!(
        amount > 0
            && amount
                <= policy
                    .transfer_limit
                    .saturating_sub(w.agents[id].wallet.transferred),
        "transfer limit"
    );
    ensure!(
        source != target && (source == id || report(w, id, source)),
        "invalid transfer source"
    );
    match pool {
        "regular" => {
            ensure!(
                w.agents[source].wallet.regular >= amount,
                "insufficient free funds"
            );
            w.agents.get_mut(source).unwrap().wallet.regular -= amount;
            w.agents.get_mut(target).unwrap().wallet.regular += amount;
        }
        "group" => {
            ensure!(
                source == id
                    && w.config.profile(id).role == Role::Manager
                    && w.config.profile(target).role == Role::Researcher
                    && w.config.member(id).group.is_some()
                    && w.config.member(id).group == w.config.member(target).group,
                "not a group allocation"
            );
            ensure!(
                w.agents[id].wallet.pool >= amount,
                "insufficient exploration pool"
            );
            w.agents.get_mut(id).unwrap().wallet.pool -= amount;
            w.agents.get_mut(target).unwrap().wallet.exploration += amount;
        }
        _ => bail!("protected or unknown pool"),
    }
    w.agents.get_mut(id).unwrap().wallet.transferred += amount;
    let receipt = json!({"from":source,"target":target,"amount":amount,"pool":pool});
    log.record(id, "budget.transferred", &t.id, receipt.clone());
    Ok(receipt)
}
fn journal(w: &mut World, t: &Ticket, args: &Value, log: &mut Log) -> Result<Value> {
    let id = &t.actor;
    let a = w.agents.get_mut(id).unwrap();
    let kind = args["kind"].as_str().unwrap_or_default();
    let event = match kind {
        "hypothesis" => "hypothesis.created",
        "revision" => "hypothesis.revised",
        "investigation" => "direction.changed",
        "abandoned" => "investigation.abandoned",
        "question" => "question.opened",
        "observation" => "observation.recorded",
        "note" => "note.recorded",
        "objective" => "objective.proposed",
        _ => bail!("unknown journal kind"),
    };
    if kind == "revision" || kind == "abandoned" || !args["ref"].is_null() {
        ensure!(
            a.journal.iter().any(|n| n["id"] == args["ref"]),
            "missing journal reference"
        );
    }
    let note =
        json!({"id":format!("n{}",a.journal.len()+1),"entry":args,"ticket":t.id,"round":w.round});
    a.journal.push(note.clone());
    log.record(id, event, &t.id, note.clone());
    Ok(note)
}
fn execute(w: &mut World, t: &Ticket, name: &str, args: &Value, log: &mut Log) -> Result<Value> {
    let id = &t.actor;
    ensure!(
        w.config.profile(id).tools.iter().any(|tool| tool == name),
        "tool disabled"
    );
    match name {
        "manage" => crate::institution::manage(w, t, args, log),
        "relate" => crate::institution::relate(w, t, args, log),
        "journal" => journal(w, t, args, log),
        "trajectory" | "discover" => crate::wheel::apply(w, t, name, args, log),
        "allowance" => crate::study::recommend(w, t, args, log),
        "compute" => crate::computation::compute(w, t, args, log),
        "probe" | "claim" | "review" => crate::science::apply(w, t, name, args, log),
        "remember" | "recall" | "archive" | "retrieve" => {
            crate::memory::apply(w, t, name, args, log)
        }
        "allocate" => allocate(w, t, args, log),
        "send" => communication::publish(w, id, &t.id, args, log, false),
        "attend" => communication::attend(w, id, &t.id, args, log),
        "search" => communication::search(
            w,
            id,
            &t.id,
            args["query"].as_str().unwrap_or_default(),
            log,
        ),
        "direct" => {
            let target = args["target"].as_str().unwrap_or_default();
            ensure!(report(w, id, target), "not a direct report");
            let msg = json!({"to":target,"kind":"objective","text":args["text"],"mode":"steer","priority":1000,
                "key":format!("direction-{}-{target}",t.id)});
            communication::publish(w, id, &t.id, &msg, log, true)
        }
        "rest" => {
            let count = args["rounds"]
                .as_u64()
                .unwrap_or(0)
                .min(w.config.limits.rounds as u64) as u32;
            let wake = w.round.saturating_add(count).saturating_add(1);
            w.agents.get_mut(id).unwrap().next_round = wake;
            log.record(id, "agent.resting", &t.id, json!({"until":wake}));
            Ok(json!({"until":wake}))
        }
        _ => bail!("unavailable tool"),
    }
}
/// Freeze read access. Only the owner's live copy can perform writes.
fn checked_effect(
    w: &mut World,
    t: &Ticket,
    log: &mut Log,
    intent: &Value,
    view: &mut World,
    computed: Option<Result<Value>>,
) -> Result<Value> {
    let name = intent["name"].as_str().unwrap_or_default();
    ensure!(
        view.config
            .profile(&t.actor)
            .tools
            .iter()
            .any(|v| v == name),
        "tool disabled in view"
    );
    let args = &intent["args"];
    let id = &t.actor;
    if name == "compute" {
        let output = if let Some(result) = computed {
            result?
        } else {
            ensure!(!view.asynchronous(), "missing prepared result");
            crate::computation::prepare(view, t, args)?
        };
        return crate::computation::commit(w, t, output, log);
    }
    if matches!(name, "recall" | "retrieve") {
        return crate::memory::apply(view, t, name, args, log);
    }
    if name == "search" {
        return communication::search_at(
            w,
            id,
            &t.id,
            args["query"].as_str().unwrap_or_default(),
            view.round,
            log,
        );
    }
    if let Some(circle) = args["to"].as_str().and_then(|v| v.strip_prefix("circle:")) {
        ensure!(
            w.governance.circles.get(circle) == view.governance.circles.get(circle),
            "stale circle"
        );
    }
    if name == "relate" {
        if let Some(g) = args["circle"].as_str() {
            ensure!(
                view.governance.circles.get(g) == w.governance.circles.get(g),
                "stale membership"
            );
        }
        if let Some(mid) = args["proposal"].as_str() {
            ensure!(
                view.governance.proposals.contains_key(mid),
                "proposal absent at admission"
            );
        }
    }
    if name == "attend" {
        let key = args["id"].as_str().unwrap_or_default();
        ensure!(
            view.messages
                .get(key)
                .and_then(|m| m.routes.get(id))
                .is_some_and(|r| matches!(
                    r.status,
                    communication::Status::Delivered
                        | communication::Status::Stored
                        | communication::Status::Seen
                )),
            "mail absent at admission"
        );
    }
    for field in ["refs", "evidence", "methods"] {
        for value in args[field].as_array().into_iter().flatten() {
            ensure!(
                communication::can_read(view, id, value.as_str().unwrap_or_default()),
                "reference absent at admission"
            );
        }
    }
    if name == "review" {
        ensure!(
            communication::can_read(view, id, args["claim"].as_str().unwrap_or_default()),
            "claim absent at admission"
        );
    }
    execute(w, t, name, args, log)
}

pub fn apply(w: &mut World, t: &Ticket, log: &mut Log, intent: Value) -> Result<()> {
    apply_at(w, t, log, intent, None, None)
}

pub fn apply_at(
    w: &mut World,
    t: &Ticket,
    log: &mut Log,
    intent: Value,
    view: Option<&mut World>,
    computed: Option<Result<Value>>,
) -> Result<()> {
    let name = intent["name"].as_str().unwrap_or_default();
    let id = &t.actor;
    let effect = if let Some(view) = view {
        checked_effect(w, t, log, &intent, view, computed)
    } else {
        execute(w, t, name, &intent["args"], log)
    };
    let receipt = match effect {
        Ok(result) => json!({"tool":name,"call":intent["call"],"ok":true,"result":result}),
        Err(e)
            if e.downcast_ref::<crate::computation::BoundaryFault>()
                .is_some()
                || e.downcast_ref::<crate::wheel::AssessmentFault>().is_some() =>
        {
            return Err(e);
        }
        Err(e) => {
            let kind = match name {
                "allocate" => "budget.denied",
                "send" | "direct" => "message.denied",
                _ => "policy.denied",
            };
            log.record(
                id,
                kind,
                &t.id,
                json!({"intent":intent,"reason":e.to_string()}),
            );
            json!({"tool":name,"call":intent["call"],"ok":false,"error":e.to_string()})
        }
    };
    if w.config.study.is_some() && w.config.profile(id).role.leads() {
        let args = &intent["args"];
        let target = if args["to"].is_string() {
            &args["to"]
        } else {
            &args["target"]
        };
        let data = json!({"tool":name,"action":args["action"],"target":target,"ok":receipt["ok"],"call":intent["call"],
            "redundant":receipt["result"]["redundant"]==true||receipt["result"]["duplicate"]==true,
            "message":receipt["result"]["message"],"reason":args["reason"],"amount":args["amount"]});
        log.record(id, "management.decision", &t.id, data);
    }
    log.record(
        id,
        if receipt["ok"] == true {
            "tool.executed"
        } else {
            "tool.denied"
        },
        &t.id,
        receipt.clone(),
    );
    w.agents.get_mut(id).unwrap().receipts.push(receipt);
    Ok(())
}
