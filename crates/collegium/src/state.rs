use crate::{
    config::*,
    store::{Log, hash},
};
use eyre::{Result, ensure};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

#[derive(Debug, Default, Serialize, Deserialize, Clone)]
pub struct Purse {
    pub regular: u64,
    pub personal: u64,
    pub exploration: u64,
    pub pool: u64,
    pub spent: u64,
    pub overshoot: u64,
    pub transferred: u64,
}
#[derive(Debug, Serialize, Deserialize, Clone, Copy, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Fund {
    Regular,
    Personal,
    Exploration,
}
impl Purse {
    pub fn balance(&mut self, fund: Fund) -> &mut u64 {
        match fund {
            Fund::Regular => &mut self.regular,
            Fund::Personal => &mut self.personal,
            Fund::Exploration => &mut self.exploration,
        }
    }
}
#[derive(Debug, Default, Serialize, Deserialize, Clone)]
pub struct Agent {
    pub turns: u32,
    pub failures: u32,
    pub next_round: u32,
    pub cancelled: bool,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub failed: bool,
    pub suspended: bool,
    pub objective: String,
    pub journal: Vec<Value>,
    pub receipts: Vec<Value>,
    pub entries: Vec<Value>,
    // Pi's context hook does not append transient mail or memory to FileEntry.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub injections: Vec<Vec<String>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub extraction_at: Option<u32>,
    pub wallet: Purse,
    pub sent: u32,
    pub last_input: u64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub next_output: Option<u64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub ready: Option<crate::scheduler::Ready>,
    #[serde(default, skip_serializing_if = "is_zero")]
    pub priority: u32,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub unfunded: bool,
}
fn is_zero(n: &u32) -> bool {
    *n == 0
}
impl Agent {
    pub fn inactive(&self) -> bool {
        self.cancelled || self.failed
    }
}
#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct Ticket {
    pub id: String,
    pub actor: String,
    pub cap: u64,
    pub fund: Fund,
    pub selected: Vec<String>,
    pub retrieved: Vec<String>,
}
#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct World {
    pub config: Config,
    pub status: String,
    pub round: u32,
    pub requests: u32,
    pub agents: Map<Agent>,
    pub pending: Vec<Ticket>,
    pub messages: Map<crate::communication::Message>,
    pub artifacts: Map<Value>,
    pub claims: Map<Value>,
    pub memories: Vec<crate::memory::Record>,
    pub unassigned: u64,
    pub control: i64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub drain: Option<String>,
    #[serde(default, skip_serializing_if = "crate::institution::Governance::empty")]
    pub governance: crate::institution::Governance,
    pub lineage: Value,
    pub provenance: Value,
}
impl World {
    pub fn new(config: Config, provenance: Value, log: &mut Log) -> Result<Self> {
        config.validate()?;
        ensure!(
            !crate::calibration::get(&config).is_some_and(|s| matches!(
                s.history,
                crate::calibration::History::M3 | crate::calibration::History::M4
            )),
            "extraction needs a nonempty branch"
        );
        log.system(
            "experiment.created",
            json!({"config_hash":hash(serde_json::to_vec(&config)?),"provenance":provenance}),
        );
        let mut agents = Map::new();
        let mut left = config.limits.total_tokens;
        let policy = &config.allocation;
        for m in &config.population {
            let p = config.profile(&m.id);
            let mut a = Agent {
                objective: m.remit.clone(),
                ..Default::default()
            };
            if p.role == Role::Researcher {
                a.wallet.personal = policy.personal;
            }
            if p.role == Role::Manager {
                a.wallet.pool = policy.group;
            }
            let protected = a.wallet.personal + a.wallet.pool;
            ensure!(protected <= left, "protected funds exceed total");
            left -= protected;
            agents.insert(m.id.clone(), a);
            log.push(
                Some(&m.id),
                "agent.created",
                None,
                json!({"member":m,"role":p.role}),
            );
            log.push(
                Some(&m.id),
                "model.selected",
                None,
                json!(config.model(&m.id)),
            );
        }
        let share = left / agents.len() as u64;
        for (id, a) in agents.iter_mut() {
            a.wallet.regular = share;
            log.push(Some(id), "budget.allocated", None, json!(a.wallet));
        }
        let mut artifacts = Map::new();
        for (id, value) in &config.initial {
            let artifact =
                json!({"owner":null,"content":value,"hash":hash(serde_json::to_vec(value)?)});
            log.system("artifact.created", json!({"id":id,"artifact":artifact}));
            artifacts.insert(id.clone(), artifact);
        }
        Ok(Self {
            unassigned: left % agents.len() as u64,
            config,
            agents,
            status: "created".into(),
            round: 0,
            requests: 0,
            pending: vec![],
            messages: Map::new(),
            claims: Map::new(),
            memories: vec![],
            artifacts,
            control: 0,
            drain: None,
            governance: Default::default(),
            lineage: Value::Null,
            provenance,
        })
    }
    pub fn asynchronous(&self) -> bool {
        self.config
            .study
            .as_ref()
            .is_some_and(|s| s.schedule != crate::study::Schedule::S0)
    }
    pub fn check(&self) -> Result<()> {
        let mut actors = std::collections::BTreeSet::new();
        for t in &self.pending {
            ensure!(
                self.agents.contains_key(&t.actor)
                    && actors.insert(&t.actor)
                    && if crate::calibration::get(&self.config).is_some() {
                        t.cap > crate::study::output(self, &t.actor)
                            && t.cap <= crate::study::cap(self, &t.actor)
                    } else {
                        t.cap == crate::study::cap(self, &t.actor)
                    }
                    && self.agents[&t.actor].ready.is_none(),
                "invalid pending grant"
            );
        }
        if crate::calibration::get(&self.config).is_some() {
            ensure!(
                self.agents
                    .values()
                    .all(|a| a.turns as usize == a.injections.len()
                        && a.extraction_at.is_none_or(|t| t <= a.turns)),
                "lost exposure history"
            );
        }
        if self.asynchronous() {
            ensure!(
                self.pending.len() <= 2 * self.config.limits.parallelism
                    && self
                        .agents
                        .values()
                        .all(|a| a.turns <= self.config.limits.rounds),
                "asynchronous cap exceeded"
            );
        }
        if let Some(r) = crate::institution::rules(&self.config) {
            let g = &self.governance;
            ensure!(
                g.actions.values().map(|v| *v as u64).sum::<u64>() == g.version
                    && g.actions.values().all(|v| *v <= r.social_actions)
                    && g.circles.len() <= r.circles
                    && g.circles.values().all(|m| m.len() <= r.social_capacity
                        && m.iter().all(|id| self.agents.contains_key(id)))
                    && g.wakes.values().all(|n| *n <= r.wakes_per_agent)
                    && self.messages.values().all(|m| m.routes.len() <= r.fanout)
                    && self
                        .messages
                        .values()
                        .map(|m| m.routes.len())
                        .sum::<usize>()
                        <= r.total_routes,
                "institutional governance invariant"
            );
        }
        let mut total = self.unassigned;
        let mut debt = 0;
        for agent in self.agents.values() {
            let p = &agent.wallet;
            total += p.regular + p.pool + p.personal + p.exploration + p.spent;
            debt += p.overshoot;
        }
        total += self.pending.iter().map(|p| p.cap).sum::<u64>();
        ensure!(
            total == self.config.limits.total_tokens + debt,
            "ledger conservation violated"
        );
        ensure!(
            self.requests <= self.config.limits.requests
                && (self.asynchronous() || self.round <= self.config.limits.rounds),
            "execution limits exceeded"
        );
        Ok(())
    }
}
