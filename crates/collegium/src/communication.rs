//! Communication has separate admission, routing, delivery, attention and
//! exposure stages. The transport confirms exposures, never the scheduler.
use crate::{
    config::{Attention, Channel, Config, Map},
    state::World,
    store::{Log, hash, now},
};
use eyre::{Result, bail, ensure};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::cmp::Reverse;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Status {
    Queued,
    Delivered,
    Stored,
    Seen,
    Ignored,
    Withheld,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Route {
    pub status: Status,
    pub ready: u32,
    pub requested: bool,
    pub masked: bool,
    pub substitute: Option<String>,
}
impl Route {
    fn new(ready: u32) -> Self {
        Self {
            status: Status::Queued,
            ready,
            requested: false,
            masked: false,
            substitute: None,
        }
    }
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Message {
    pub id: String,
    pub order: usize,
    pub sender: String,
    pub key: String,
    pub fingerprint: String,
    pub to: String,
    pub kind: String,
    pub mode: String,
    pub priority: u64,
    pub text: String,
    pub refs: Vec<String>,
    pub ticket: String,
    pub at_ms: i64,
    pub round: u32,
    pub routes: Map<Route>,
}
impl Message {
    fn text_for(&self, id: &str) -> &str {
        self.routes[id].substitute.as_deref().unwrap_or(&self.text)
    }
    pub fn render(&self, id: &str) -> String {
        let r = &self.routes[id];
        json!({"mail":self.id,"sender":if r.masked{"anonymous"}else{&self.sender},"kind":self.kind,
            "text":self.text_for(id),"refs":if r.substitute.is_some(){&[][..]}else{&self.refs[..]}})
        .to_string()
    }
}

pub fn linked(c: &Config, from: &str, to: &str) -> bool {
    if from == to {
        return false;
    }
    let a = c.member(from);
    let b = c.member(to);
    let edge = a.reports_to.as_deref() == Some(to) || b.reports_to.as_deref() == Some(from);
    let group = a.group.is_some() && a.group == b.group;
    let cross = c
        .communication
        .cross
        .iter()
        .any(|[x, y]| Some(x) == a.group.as_ref() && Some(y) == b.group.as_ref());
    match c.communication.channel {
        Channel::Isolated => false,
        Channel::Hierarchy => edge,
        Channel::Group | Channel::Exchange => edge || group,
        Channel::Federated => edge || group || cross,
        Channel::Open => true,
    }
}
pub fn can_read(w: &World, id: &str, item: &str) -> bool {
    w.artifacts
        .get(item)
        .or_else(|| w.claims.get(item))
        .is_some_and(|a| {
            a["owner"].is_null()
                || a["owner"] == id
                || w.messages.values().any(|m| {
                    m.refs.iter().any(|r| r == item)
                        && m.routes
                            .get(id)
                            .is_some_and(|r| r.status == Status::Seen && r.substitute.is_none())
                })
        })
}
pub fn publish(
    w: &mut World,
    id: &str,
    ticket: &str,
    args: &Value,
    log: &mut Log,
    direct: bool,
) -> Result<Value> {
    let key = args["key"].as_str().unwrap_or_default();
    let kind = args["kind"].as_str().unwrap_or_default();
    let text = args["text"].as_str().unwrap_or_default();
    let to = args["to"].as_str().unwrap_or_default();
    let mode = args["mode"].as_str().unwrap_or("deferred");
    let priority = args["priority"].as_u64().unwrap_or(0);
    let refs: Vec<String> = if args["refs"].is_null() {
        vec![]
    } else {
        serde_json::from_value(args["refs"].clone())?
    };
    ensure!(
        !key.is_empty() && !text.is_empty() && text.len() <= 8192 && refs.len() <= 32,
        "invalid message"
    );
    ensure!(
        matches!(
            kind,
            "observation"
                | "hypothesis"
                | "negative"
                | "contradiction"
                | "request"
                | "experiment"
                | "validation"
        ) || (direct && kind == "objective"),
        "invalid message kind"
    );
    ensure!(
        matches!(mode, "deferred" | "steer" | "passive"),
        "unknown delivery mode"
    );
    let fingerprint = hash(serde_json::to_vec(args)?);
    if let Some(m) = w.messages.values().find(|m| m.sender == id && m.key == key) {
        ensure!(m.fingerprint == fingerprint, "submission key conflict");
        log.record(id, "message.duplicate", ticket, json!({"id":m.id}));
        return Ok(json!({"message":m.id,"duplicate":true}));
    }
    let c = &w.config;
    ensure!(
        c.communication.channel != Channel::Isolated,
        "communication disabled"
    );
    ensure!(
        w.messages.len() < c.limits.messages as usize && w.agents[id].sent < c.limits.per_sender,
        "publication quota exhausted"
    );
    ensure!(
        refs.iter().all(|r| can_read(w, id, r)),
        "reference unavailable"
    );
    let exchange = to == "exchange";
    if exchange {
        ensure!(
            matches!(
                c.communication.channel,
                Channel::Open | Channel::Exchange | Channel::Federated
            ),
            "exchange disabled"
        );
    }
    let order = w.messages.len() + 1;
    let mid = format!("m{order:08}");
    let mut routes = Map::new();
    let delay = if mode == "deferred" {
        c.communication.delay
    } else {
        0
    };
    for member in &c.population {
        let target = &member.id;
        let same_group = member.group.is_some() && member.group == c.member(id).group;
        if (target == to || to == "all" || (to == "group" && same_group)) && linked(c, id, target) {
            routes.insert(
                target.clone(),
                Route::new(w.round.saturating_add(1).saturating_add(delay)),
            );
        }
    }
    ensure!(exchange || !routes.is_empty(), "no permitted route");
    let m = Message {
        id: mid.clone(),
        order,
        sender: id.into(),
        key: key.into(),
        fingerprint,
        to: to.into(),
        kind: kind.into(),
        mode: mode.into(),
        priority,
        text: text.into(),
        refs,
        ticket: ticket.into(),
        at_ms: now(),
        round: w.round,
        routes,
    };
    log.record(id, "message.published", ticket, json!(m));
    for (recipient, r) in &m.routes {
        log.record(
            recipient,
            "message.routed",
            &mid,
            json!({"ready":r.ready,"sender":id}),
        );
    }
    w.messages.insert(mid.clone(), m);
    w.agents.get_mut(id).unwrap().sent += 1;
    Ok(json!({"message":mid}))
}

pub fn deliver(w: &mut World, log: &mut Log) {
    for m in w.messages.values_mut() {
        for (id, r) in &mut m.routes {
            if r.status == Status::Queued && r.ready <= w.round {
                r.status = if m.mode == "passive" && !r.requested {
                    Status::Stored
                } else {
                    Status::Delivered
                };
                log.record(
                    id,
                    "message.delivered",
                    &m.id,
                    json!({"round":w.round,"status":r.status}),
                );
                if r.status == Status::Stored {
                    log.record(
                        id,
                        "attention.decision",
                        &m.id,
                        json!({"action":"store","reason":"passive"}),
                    );
                }
            }
        }
    }
}

pub struct Candidate<'a> {
    pub id: &'a str,
    pub order: usize,
    pub priority: u64,
    pub immediate: bool,
    pub explicit: bool,
    pub text: &'a str,
}
// A future learned policy only ranks eligible inputs. It cannot expand the
// candidate set, skip the width cap or call the provider on its own.
pub trait AttentionPolicy {
    fn score(&self, candidate: &Candidate<'_>, objective: &str) -> Option<u64>;
}
impl AttentionPolicy for Attention {
    fn score(&self, c: &Candidate<'_>, objective: &str) -> Option<u64> {
        match self {
            Self::Manual if !c.explicit => None,
            Self::Priority => Some(c.priority),
            Self::Relevance => {
                let text = c.text.to_lowercase();
                Some(
                    objective
                        .to_lowercase()
                        .split_whitespace()
                        .filter(|s| s.len() >= 3 && text.contains(s))
                        .count() as u64,
                )
            }
            _ => Some(0),
        }
    }
}
pub fn choose(
    w: &World,
    id: &str,
    ticket: &str,
    policy: &dyn AttentionPolicy,
    log: &mut Log,
) -> Vec<String> {
    let mut ranked = vec![];
    for m in w.messages.values() {
        if let Some(r) = m.routes.get(id).filter(|r| r.status == Status::Delivered) {
            let c = Candidate {
                id: &m.id,
                order: m.order,
                priority: m.priority,
                immediate: m.mode == "steer",
                explicit: r.requested,
                text: m.text_for(id),
            };
            let score = policy.score(&c, &w.agents[id].objective);
            ranked.push((
                Reverse((c.explicit, c.immediate, score)),
                c.order,
                c.id,
                score,
            ));
        }
    }
    ranked.sort_unstable();
    let mut result = vec![];
    for (_, _, mid, score) in ranked {
        let examine = score.is_some() && result.len() < w.config.communication.width;
        log.record(
            id,
            "attention.decision",
            mid,
            json!({"action":if examine{"examine"}else{"defer"},
            "score":score,"ticket":ticket,"policy":w.config.communication.attention}),
        );
        if examine {
            result.push(mid.to_owned());
        }
    }
    result
}
pub fn acknowledge(w: &mut World, id: &str, selected: &[String], ticket: &str, log: &mut Log) {
    for mid in selected {
        let m = w.messages.get_mut(mid).unwrap();
        let r = m.routes.get_mut(id).unwrap();
        r.status = Status::Seen;
        r.requested = false;
        if m.kind == "objective" {
            let text = m.text_for(id);
            w.agents.get_mut(id).unwrap().objective = text.into();
            log.record(
                id,
                "objective.assigned",
                ticket,
                json!({"message":mid,"text":text}),
            );
        }
    }
}
pub fn search(w: &mut World, id: &str, ticket: &str, query: &str, log: &mut Log) -> Result<Value> {
    search_at(w, id, ticket, query, w.round, log)
}
pub fn search_at(
    w: &mut World,
    id: &str,
    ticket: &str,
    query: &str,
    frontier: u32,
    log: &mut Log,
) -> Result<Value> {
    let channel = w.config.communication.channel;
    ensure!(
        matches!(
            channel,
            Channel::Exchange | Channel::Open | Channel::Federated
        ),
        "exchange disabled"
    );
    let mut found = vec![];
    for m in w.messages.values_mut() {
        if m.to != "exchange" || m.sender == id || m.round >= frontier || m.routes.contains_key(id)
        {
            continue;
        }
        if channel == Channel::Federated && !linked(&w.config, &m.sender, id) {
            continue;
        }
        if !m.text.to_lowercase().contains(&query.to_lowercase()) {
            continue;
        }
        let mut route = Route::new(w.round.saturating_add(1));
        route.requested = true;
        m.routes.insert(id.into(), route);
        log.record(
            id,
            "message.routed",
            &m.id,
            json!({"exchange":true,"request":ticket,"ready":w.round.saturating_add(1)}),
        );
        found.push(m.id.clone());
        if found.len() >= w.config.communication.width.max(1) {
            break;
        }
    }
    log.record(
        id,
        "exchange.retrieved",
        ticket,
        json!({"query":query,"ids":found}),
    );
    Ok(json!({"requested":found}))
}
pub fn attend(w: &mut World, id: &str, ticket: &str, args: &Value, log: &mut Log) -> Result<Value> {
    let mid = args["id"].as_str().unwrap_or_default();
    let action = args["action"].as_str().unwrap_or_default();
    let Some(m) = w.messages.get_mut(mid) else {
        bail!("mail unavailable")
    };
    let Some(r) = m.routes.get_mut(id) else {
        bail!("mail unavailable")
    };
    ensure!(
        matches!(r.status, Status::Delivered | Status::Stored | Status::Seen),
        "mail unavailable"
    );
    match action {
        "examine" => {
            r.requested = true;
            r.status = Status::Delivered;
        }
        "defer" => {
            r.status = Status::Queued;
            r.ready = w.round.saturating_add(2);
            r.requested = false;
        }
        "store" => r.status = Status::Stored,
        "ignore" => r.status = Status::Ignored,
        "forward" | "clarify" => {
            ensure!(
                r.status == Status::Seen && w.config.profile(id).tools.iter().any(|t| t == "send"),
                "requires seen mail and send"
            );
            let draft = if action == "clarify" {
                ensure!(!r.masked, "sender unavailable");
                json!({"key":format!("clarify-{mid}"),"kind":"request","to":m.sender,"text":format!("Please clarify {mid}")})
            } else {
                let refs = if r.substitute.is_some() {
                    vec![]
                } else {
                    m.refs.clone()
                };
                json!({"key":format!("forward-{mid}-{}",args["target"]),"kind":"observation","to":args["target"],
                    "text":m.text_for(id),"refs":refs})
            };
            publish(w, id, ticket, &draft, log, false)?;
        }
        _ => bail!("unknown attention action"),
    }
    log.record(
        id,
        "attention.decision",
        mid,
        json!({"action":action,"ticket":ticket,"source":"agent"}),
    );
    Ok(json!({"action":action,"id":mid}))
}
