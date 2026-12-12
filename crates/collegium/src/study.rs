//! Opt-in treatments. A model's request has no spending authority.
use crate::{
    config::{Config, Map, Role},
    state::{Ticket, World},
    store::Log,
};
use eyre::{Result, ensure};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

#[derive(Default, Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum Schedule {
    #[default]
    S0,
    S1,
    S2,
    S3,
}

#[derive(Default, Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Recovery {
    #[default]
    Fixed,
    Retry,
    Expand,
}

#[derive(Default, Debug, Clone, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Allowances {
    pub roles: Map<u64>,
    pub agents: Map<u64>,
    pub recovery: Recovery,
    pub maximum: Option<u64>,
    pub recommendations: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Study {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub calibration: Option<crate::calibration::Calibration>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub rules: Option<crate::institution::Rules>,
    pub stage: String,
    pub organization: String,
    #[serde(default)]
    pub schedule: Schedule,
    #[serde(default)]
    pub allowances: Allowances,
    #[serde(default)]
    pub blind_balances: bool,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub typed_evidence: bool,
}

pub trait AllowancePolicy {
    fn baseline(&self, c: &Config, id: &str) -> u64;
    fn on_length(&self, current: u64) -> Option<u64>;
}
fn role(r: Role) -> &'static str {
    match r {
        Role::Director => "director",
        Role::Manager => "manager",
        Role::Researcher => "researcher",
        Role::Reviewer => "reviewer",
    }
}
impl AllowancePolicy for Allowances {
    fn baseline(&self, c: &Config, id: &str) -> u64 {
        self.agents
            .get(id)
            .or_else(|| self.roles.get(role(c.profile(id).role)))
            .copied()
            .unwrap_or_else(|| c.model(id).output)
    }
    fn on_length(&self, current: u64) -> Option<u64> {
        match self.recovery {
            Recovery::Fixed => None,
            Recovery::Retry => Some(current),
            Recovery::Expand => self.maximum.filter(|&m| m > current),
        }
    }
}
impl Allowances {
    pub fn ceiling(&self, base: u64) -> u64 {
        self.roles
            .values()
            .chain(self.agents.values())
            .chain(self.maximum.iter())
            .copied()
            .fold(base, u64::max)
    }
}
impl Study {
    pub fn validate(&self, c: &Config) -> Result<()> {
        if let Some(cal) = &self.calibration {
            cal.validate(c)?;
        } else {
            ensure!(
                crate::phase::STAGES.iter().any(|s| s.0 == self.stage),
                "unknown study stage"
            );
        }
        ensure!(
            matches!(self.organization.as_str(), "O0" | "O1" | "O2" | "O3" | "O4"),
            "invalid organization"
        );
        ensure!(
            !self.typed_evidence || c.evaluation == crate::wheel::VERSION,
            "typed evidence requires wheel apparatus"
        );
        if let Some(r) = &self.rules {
            r.validate(c)?;
        }
        if self.organization == "O0" {
            ensure!(
                c.communication.channel == crate::config::Channel::Isolated
                    && c.population
                        .iter()
                        .all(|p| c.profile(&p.id).role == Role::Researcher),
                "O0 requires independent researchers"
            );
        }
        if self.organization == "O1" {
            ensure!(
                c.population.iter().all(|p| !c.profile(&p.id).role.leads()),
                "O1 must be leaderless"
            );
        }
        let a = &self.allowances;
        ensure!(
            a.agents
                .keys()
                .all(|id| c.population.iter().any(|p| p.id == *id))
                && a.roles.keys().all(|k| matches!(
                    k.as_str(),
                    "researcher" | "reviewer" | "manager" | "director"
                )),
            "unknown allowance target"
        );
        ensure!(
            a.maximum.is_some() || (!a.recommendations && a.recovery != Recovery::Expand),
            "explicit allowance ceiling required"
        );
        for model in c.models.values() {
            ensure!(
                model.loopback_port.is_none() || model.llama.is_some(),
                "studies require measured transport"
            );
            let max = a.ceiling(model.output);
            ensure!(
                if self.calibration.is_some() {
                    max <= 16384 && model.input + max <= 1_048_576
                } else {
                    max <= 4096 && model.input + max <= 12288
                },
                "study context overflow"
            );
            let floor = model.llama.as_ref().map_or(0, |q| q.thinking_tokens);
            ensure!(
                a.roles
                    .values()
                    .chain(a.agents.values())
                    .chain(a.maximum.iter())
                    .all(|n| *n > floor),
                "allowance too small"
            );
        }
        for p in &c.population {
            ensure!(
                a.maximum.is_none_or(|max| a.baseline(c, &p.id) <= max),
                "baseline exceeds ceiling"
            )
        }
        Ok(())
    }
}
pub fn output(w: &World, id: &str) -> u64 {
    if let Some(s) = &w.config.study {
        return w.agents[id]
            .next_output
            .unwrap_or_else(|| s.allowances.baseline(&w.config, id));
    }
    w.config.model(id).output
}
pub fn cap(w: &World, id: &str) -> u64 {
    w.config.model(id).input + output(w, id)
}

pub fn recommend(w: &mut World, t: &Ticket, args: &Value, log: &mut Log) -> Result<Value> {
    let id = &t.actor;
    let n = args["tokens"].as_u64().unwrap_or_default();
    let input = w.config.model(id).input;
    ensure!(
        w.config.study.as_ref().is_some_and(
            |s| s.allowances.recommendations && n <= s.allowances.maximum.unwrap_or_default()
        ) && n > t.cap - input,
        "recommendation outside policy"
    );
    let agent = w.agents.get_mut(id).unwrap();
    let p = &agent.wallet;
    ensure!(
        agent.next_output.is_none() && p.regular.max(p.personal).max(p.exploration) >= input + n,
        "unavailable funds or pending request"
    );
    agent.next_output = Some(n);
    let result = json!({"requested":n,"pending_admission":true,"reason":args["reason"]});
    log.record(id, "allowance.recommended", &t.id, result.clone());
    Ok(result)
}
