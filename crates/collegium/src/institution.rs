//! Optional rules are separate from role prompts and from the admission ranker.
use crate::{
    communication::{self, Status},
    config::{Config, Map, Role},
    state::{Ticket, World},
    store::Log,
};
use eyre::{Result, ensure, eyre};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::collections::BTreeSet;

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "snake_case", deny_unknown_fields)]
pub enum Cadence {
    Periodic { every: u32 },
    Event,
    Requested,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Rules {
    /// Optional directed communication graph, independent of the reporting forest.
    pub edges: Option<Vec<[String; 2]>>,
    pub fanout: usize,
    pub total_routes: usize,
    pub request_only: bool,
    pub wake_on: Vec<String>,
    pub wakes_per_agent: u32,
    pub cadence: Map<Cadence>,
    pub social_capacity: usize,
    pub circles: usize,
    pub social_actions: u32,
}
impl Default for Rules {
    fn default() -> Self {
        Self {
            edges: None,
            fanout: 32,
            total_routes: 256,
            request_only: false,
            wake_on: vec![],
            wakes_per_agent: 0,
            cadence: Map::new(),
            social_capacity: 0,
            circles: 0,
            social_actions: 0,
        }
    }
}
impl Rules {
    pub fn validate(&self, c: &Config) -> Result<()> {
        let exists = |id: &str| c.population.iter().any(|p| p.id == id);
        if let Some(edges) = &self.edges {
            ensure!(
                edges.iter().all(|[a, b]| a != b && exists(a) && exists(b))
                    && edges.iter().collect::<BTreeSet<_>>().len() == edges.len(),
                "invalid directed graph"
            );
        }
        for (id, rule) in &self.cadence {
            ensure!(
                exists(id)
                    && c.profile(id).role.leads()
                    && !matches!(rule, Cadence::Periodic { every: 0 }),
                "invalid manager cadence"
            );
        }
        ensure!(
            self.fanout <= 4096
                && self.total_routes <= 1_000_000
                && self.wakes_per_agent <= 10_000
                && self.circles <= 1024
                && self.social_capacity <= 128
                && self.social_actions <= 10000,
            "institution limit outside range"
        );
        ensure!(
            self.wake_on.iter().all(|s| matches!(
                s.as_str(),
                "request"
                    | "review_request"
                    | "observation"
                    | "negative"
                    | "objective"
                    | "contradiction"
                    | "collaboration"
            )),
            "unknown wake type"
        );
        Ok(())
    }
}

pub fn rules(c: &Config) -> Option<&Rules> {
    c.study.as_ref()?.rules.as_ref()
}

#[derive(Debug, Default, Clone, PartialEq, Serialize, Deserialize)]
pub struct Governance {
    pub version: u64,
    pub circles: Map<BTreeSet<String>>,
    pub proposals: Map<Proposal>,
    pub actions: Map<u32>,
    pub wakes: Map<u32>,
    pub notified: Map<BTreeSet<String>>,
    pub manager_watermarks: Map<u32>,
}
impl Governance {
    pub fn empty(&self) -> bool {
        self == &Self::default()
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Proposal {
    pub author: String,
    pub target: String,
    pub status: String,
    pub circle: Option<String>,
}

pub fn trigger(w: &World, id: &str) -> Option<(&'static str, u32)> {
    let rule = rules(&w.config)?.cadence.get(id)?;
    let previous = w.governance.manager_watermarks.get(id).copied();
    if w.agents[id].failures > 0 {
        return Some(("retry", previous.unwrap_or(0)));
    }
    match rule {
        Cadence::Periodic { every } => {
            let progress = w
                .agents
                .iter()
                .filter(|(a, _)| w.config.profile(a).role == Role::Researcher)
                .map(|(_, a)| a.turns)
                .sum::<u32>();
            if previous.is_none_or(|old| progress.saturating_sub(old) >= *every) {
                Some(("periodic", progress))
            } else {
                None
            }
        }
        Cadence::Event | Cadence::Requested => {
            let requested = matches!(rule, Cadence::Requested);
            let count = w
                .governance
                .notified
                .get(id)
                .into_iter()
                .flatten()
                .filter(|key| {
                    !requested
                        || matches!(w.messages[*key].kind.as_str(), "request" | "review_request")
                })
                .count() as u32;
            (count > previous.unwrap_or_default())
                .then_some((if requested { "requested" } else { "event" }, count))
        }
    }
}
pub fn due(w: &World, id: &str) -> bool {
    rules(&w.config).is_none_or(|r| !r.cadence.contains_key(id)) || trigger(w, id).is_some()
}

pub fn on_admit(w: &mut World, id: &str, log: &mut Log) {
    if let Some((why, value)) = trigger(w, id) {
        w.governance.manager_watermarks.insert(id.to_owned(), value);
        log.record(
            id,
            "manager.triggered",
            &format!("q{}", w.requests + 1),
            json!({"trigger":why,"count":value}),
        );
    }
}

pub fn manage(w: &mut World, t: &Ticket, args: &Value, log: &mut Log) -> Result<Value> {
    let id = &t.actor;
    let target = args["target"].as_str().unwrap_or_default();
    let operation = args["action"].as_str().unwrap_or_default();
    ensure!(
        w.config.study.is_some()
            && w.config.profile(id).role.leads()
            && w.config.allocation.managed
            && w.agents.get(target).is_some_and(|a| !a.inactive())
            && w.config.member(target).reports_to.as_ref() == Some(id)
            && communication::linked(&w.config, id, target),
        "no managerial authority"
    );
    if operation == "priority" {
        let n = args["priority"]
            .as_u64()
            .ok_or_else(|| eyre!("missing priority"))?;
        ensure!(n <= 3, "priority limit");
        let previous = w.agents[target].priority;
        w.agents.get_mut(target).unwrap().priority = n as u32;
        let result = json!({"action":operation,"target":target,"priority":n,"previous":previous,"redundant":previous==n as u32,
                          "reason":args["reason"]});
        log.record(id, "priority.changed", &t.id, result.clone());
        return Ok(result);
    }
    ensure!(
        matches!(
            operation,
            "continue" | "terminate" | "collaborate" | "review"
        ),
        "unknown recommendation"
    );
    let msg = json!({"key":format!("advice-{}-{operation}-{target}",t.id),"to":target,"kind":"request","mode":"steer",
          "text":format!("Advisory {operation}: {}",args["reason"].as_str().unwrap_or_default())});
    communication::publish(w, id, &t.id, &msg, log, false)
}

/// Social membership never adds a communication edge or creates a formal supervisor.
pub fn memberships(w: &World, id: &str) -> Value {
    json!(
        w.governance
            .circles
            .iter()
            .filter(|(_, members)| members.contains(id))
            .map(|(g, m)| (g.clone(), m))
            .collect::<Map<_>>()
    )
}

fn seen(w: &World, id: &str, mid: &str) -> bool {
    w.messages
        .get(mid)
        .and_then(|m| m.routes.get(id))
        .is_some_and(|r| r.status == Status::Seen && !r.masked && r.substitute.is_none())
}

pub fn relate(w: &mut World, t: &Ticket, args: &Value, log: &mut Log) -> Result<Value> {
    let id = &t.actor;
    let action = args["action"].as_str().unwrap_or_default();
    let target = args["target"].as_str().unwrap_or_default();
    let reason = args["reason"].as_str().unwrap_or_default();
    let circle = args["circle"].as_str();
    let proposal = args["proposal"].as_str().unwrap_or_default();
    let limits = rules(&w.config).ok_or_else(|| eyre!("social treatment disabled"))?;
    let count = w.governance.actions.get(id).copied().unwrap_or(0);
    ensure!(
        count < limits.social_actions && !reason.is_empty(),
        "social quota or missing reason"
    );
    let mut affected = circle.map(str::to_owned);
    let mut message = None;
    let mut recipient = target.to_owned();
    let mut invitation = None;
    let mut member_change = false;
    let mut create = false;
    match action {
        "form" => {
            ensure!(
                w.governance.circles.len() < limits.circles && limits.social_capacity >= 2,
                "group quota"
            );
            affected = Some(format!("g{}", w.governance.circles.len() + 1));
            member_change = true;
        }
        "leave" => {
            ensure!(
                circle.is_some_and(|g| w.governance.circles.get(g).is_some_and(|m| m.contains(id))),
                "no such membership"
            );
            member_change = true;
        }
        "accept" | "decline" => {
            ensure!(seen(w, id, proposal), "proposal not exposed");
            let p = w
                .governance
                .proposals
                .get(proposal)
                .ok_or_else(|| eyre!("missing proposal"))?;
            ensure!(p.target == *id && p.status == "pending", "stale proposal");
            recipient = p.author.clone();
            affected = p.circle.clone();
            invitation = Some(proposal.to_owned());
            if action == "accept"
                && let Some(g) = &p.circle
            {
                let group = &w.governance.circles[g];
                ensure!(
                    group.contains(&p.author)
                        && !group.contains(id)
                        && group.len() < limits.social_capacity
                        && group.iter().all(|m| communication::linked(&w.config, id, m)
                            && communication::linked(&w.config, m, id)),
                    "stale or unauthorized membership"
                );
                member_change = true;
            }
        }
        "propose" => {
            if let Some(g) = circle {
                ensure!(
                    w.governance
                        .circles
                        .get(g)
                        .is_some_and(|members| members.contains(id)
                            && members.len() < limits.social_capacity),
                    "group unavailable"
                );
            }
            ensure!(
                w.agents.contains_key(target) && communication::linked(&w.config, target, id),
                "requires reciprocal permission"
            );
            create = true;
        }
        "advertise" | "request_review" | "recommend" => {}
        _ => eyre::bail!("unknown social action"),
    }
    if !matches!(action, "form" | "leave") {
        ensure!(
            w.config.profile(id).tools.iter().any(|n| n == "send"),
            "send permission required"
        );
        let kind = if action == "request_review" {
            "review_request"
        } else {
            "collaboration"
        };
        let draft = json!({"key":format!("social-{}-{count}",t.id),"to":recipient,"mode":"steer","kind":kind,
                 "text":json!({"action":action,"reason":reason,"circle":affected,"proposal":invitation}).to_string(),
                 "refs":args["refs"]});
        let result = communication::publish(w, id, &t.id, &draft, log, false)?;
        let mid = result["message"].as_str().unwrap().to_owned();
        if create {
            w.governance.proposals.insert(
                mid.clone(),
                Proposal {
                    author: id.clone(),
                    target: recipient.clone(),
                    circle: affected.clone(),
                    status: "pending".into(),
                },
            );
            invitation = Some(mid.clone());
        } else if matches!(action, "accept" | "decline") {
            w.governance.proposals.get_mut(proposal).unwrap().status = action.to_owned();
        }
        message = Some(mid);
    }
    if member_change {
        let members = w
            .governance
            .circles
            .entry(affected.clone().unwrap())
            .or_default();
        if action == "leave" {
            members.remove(id);
        } else {
            members.insert(id.clone());
        }
    }
    w.governance.actions.insert(id.clone(), count + 1);
    w.governance.version += 1;
    let result = json!({"version":w.governance.version,"action":action,"reason":reason,"target":recipient,
        "circle":affected,"proposal":invitation,"message":message});
    log.record(id, "relationship.changed", &t.id, result.clone());
    if member_change {
        log.record(id, "membership.changed", &t.id, result.clone());
    }
    Ok(result)
}
