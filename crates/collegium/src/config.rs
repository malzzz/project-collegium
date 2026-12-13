use eyre::{Result, ensure};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};

pub type Map<T> = BTreeMap<String, T>;

#[derive(Debug, Serialize, Deserialize, Copy, Clone, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Role {
    Director,
    Manager,
    Researcher,
    Reviewer,
}
impl Role {
    pub fn leads(self) -> bool {
        matches!(self, Self::Director | Self::Manager)
    }
}

#[derive(Debug, Serialize, Deserialize, Clone)]
#[serde(deny_unknown_fields)]
pub struct Profile {
    pub role: Role,
    pub instruction: String,
    pub tools: Vec<String>,
    pub model: String,
}
#[derive(Debug, Serialize, Deserialize, Clone)]
#[serde(deny_unknown_fields)]
pub struct Member {
    pub id: String,
    pub profile: String,
    pub group: Option<String>,
    pub reports_to: Option<String>,
    pub remit: String,
    pub model: Option<String>,
}
#[derive(Debug, Serialize, Deserialize, Clone)]
#[serde(deny_unknown_fields)]
pub struct Llama {
    pub manifest_sha256: String,
    pub effort: String,
    pub thinking_tokens: u64,
    pub preserve_thinking: bool,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub inkling: bool,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub disable_cache: bool,
    pub seed: u32,
    pub top_p: f64,
    pub top_k: u32,
    pub presence_penalty: f64,
}
#[derive(Debug, Serialize, Deserialize, Clone)]
#[serde(deny_unknown_fields)]
pub struct Model {
    pub id: String,
    pub input: u64,
    pub output: u64,
    pub temperature: f64,
    pub loopback_port: Option<u16>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub llama: Option<Llama>,
}
impl Model {
    pub fn cap(&self) -> u64 {
        self.input + self.output
    }
}
#[derive(Debug, Serialize, Deserialize, Clone)]
#[serde(deny_unknown_fields)]
pub struct Limits {
    pub rounds: u32,
    pub requests: u32,
    pub parallelism: usize,
    pub timeout_ms: u64,
    pub retries: u32,
    pub total_tokens: u64,
    pub tools_per_request: usize,
    pub compact_every: u32,
    pub messages: u32,
    pub per_sender: u32,
}
#[derive(Debug, Serialize, Deserialize, Clone, Copy, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Channel {
    Isolated,
    Hierarchy,
    Group,
    Open,
    Exchange,
    Federated,
}
#[derive(Debug, Serialize, Deserialize, Clone, Copy, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum Attention {
    Fifo,
    Priority,
    Relevance,
    Manual,
}
#[derive(Debug, Serialize, Deserialize, Clone)]
#[serde(deny_unknown_fields)]
pub struct Communication {
    pub channel: Channel,
    pub cross: Vec<[String; 2]>,
    pub attention: Attention,
    pub width: usize,
    pub delay: u32,
}
#[derive(Debug, Serialize, Deserialize, Clone)]
#[serde(deny_unknown_fields)]
pub struct Allocation {
    pub managed: bool,
    pub transfer_limit: u64,
    pub personal: u64,
    pub group: u64,
    pub explore_every: u32,
}
#[derive(Debug, Serialize, Deserialize, Clone)]
#[serde(deny_unknown_fields)]
pub struct Memory {
    pub scopes: Vec<String>,
    pub readers: Option<Vec<String>>,
    pub writers: Option<Vec<String>>,
    pub consolidate: bool,
    pub context: usize,
}
#[derive(Debug, Serialize, Deserialize, Clone)]
#[serde(deny_unknown_fields)]
pub struct Config {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub study: Option<crate::study::Study>,
    pub name: String,
    pub objective: String,
    pub seed: u64,
    pub evaluation: String,
    pub profiles: Map<Profile>,
    pub population: Vec<Member>,
    pub models: Map<Model>,
    pub limits: Limits,
    pub communication: Communication,
    pub allocation: Allocation,
    pub memory: Memory,
    pub initial: Map<Value>,
}
pub const TOOLS: &[&str] = &[
    "journal",
    "probe",
    "claim",
    "review",
    "send",
    "allocate",
    "direct",
    "remember",
    "recall",
    "retrieve",
    "archive",
    "attend",
    "search",
    "rest",
    "manage",
    "relate",
    "allowance",
    "compute",
    "trajectory",
    "discover",
];
pub fn valid_id(s: &str) -> bool {
    !s.is_empty()
        && s.len() <= 64
        && s.bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"_-".contains(&c))
}
impl Config {
    pub fn member(&self, id: &str) -> &Member {
        self.population
            .iter()
            .find(|p| p.id == id)
            .expect("validated member")
    }
    pub fn profile(&self, id: &str) -> &Profile {
        &self.profiles[&self.member(id).profile]
    }
    pub fn model(&self, id: &str) -> &Model {
        &self.models[self
            .member(id)
            .model
            .as_ref()
            .unwrap_or(&self.profile(id).model)]
    }
    pub fn validate(&self) -> Result<()> {
        let l = &self.limits;
        ensure!(
            !self.population.is_empty() && self.population.len() <= 4096,
            "invalid population"
        );
        ensure!(
            !self.name.is_empty() && !self.objective.is_empty() && !self.evaluation.is_empty(),
            "missing protocol"
        );
        ensure!(
            (1..=1_000_000).contains(&l.rounds)
                && (1..=10_000_000).contains(&l.requests)
                && (1..=128).contains(&l.parallelism)
                && (10..=3_600_000).contains(&l.timeout_ms)
                && (1..=64).contains(&l.tools_per_request)
                && l.retries < 1000
                && (1..=1_000_000_000_000).contains(&l.total_tokens),
            "invalid execution limits"
        );
        for m in self.models.values() {
            if let Some(llama) = &m.llama {
                ensure!(
                    m.loopback_port.is_some()
                        && l.parallelism <= crate::phase::SLOTS
                        && l.timeout_ms
                            <= if crate::calibration::get(self).is_some() {
                                3_600_000
                            } else {
                                crate::phase::DEADLINE
                            }
                        && m.output
                            <= if crate::calibration::get(self).is_some() {
                                16384
                            } else if self.study.is_some() {
                                4096
                            } else {
                                1536
                            }
                        && llama.manifest_sha256.len() == 64
                        && llama.manifest_sha256.bytes().all(|x| x.is_ascii_hexdigit())
                        && if llama.inkling {
                            crate::calibration::get(self).is_some_and(|c| {
                                (c.backend == "inkling" && llama.effort == "high")
                                    || crate::phase::swift::profile(&c.backend)
                            }) && llama.thinking_tokens == 0
                                && llama.preserve_thinking
                        } else {
                            matches!(llama.effort.as_str(), "low" | "high" | "xhigh" | "off")
                                && (llama.effort == "off") == (llama.thinking_tokens == 0)
                        }
                        && llama.thinking_tokens < m.output
                        && (0.01..=1.0).contains(&llama.top_p)
                        // llama.cpp treats zero as disabling the filter. This option is
                        // qualified only for the explicit Inkling screening profile.
                        && (llama.top_k <= 512 && (llama.top_k != 0 || llama.inkling))
                        && (-2.0..=2.0).contains(&llama.presence_penalty),
                    "invalid measured model configuration"
                );
            }
            ensure!(
                !m.id.is_empty()
                    && m.id.len() <= 256
                    && (1..=10_000_000).contains(&m.input)
                    && (1..=1_000_000).contains(&m.output)
                    && (0.0..=2.0).contains(&m.temperature)
                    && m.loopback_port != Some(0),
                "invalid model parameters"
            );
        }
        let a = &self.allocation;
        ensure!(
            a.group <= l.total_tokens
                && a.personal <= l.total_tokens
                && a.transfer_limit <= l.total_tokens,
            "invalid grant"
        );
        ensure!(
            a.explore_every > 0 || a.personal + a.group == 0,
            "protected budgets need exploration slots"
        );
        ensure!(
            a.group == 0 || a.managed,
            "protected group pool needs a manager"
        );
        let ids: BTreeSet<_> = self.population.iter().map(|m| m.id.as_str()).collect();
        ensure!(ids.len() == self.population.len(), "duplicate member");
        for (name, p) in &self.profiles {
            ensure!(
                self.models.contains_key(&p.model) && !p.instruction.is_empty(),
                "invalid profile {name}"
            );
            ensure!(
                p.tools.iter().all(|t| TOOLS.contains(&t.as_str()))
                    && p.tools.iter().collect::<BTreeSet<_>>().len() == p.tools.len(),
                "invalid tools for {name}"
            );
        }
        for m in &self.population {
            ensure!(
                valid_id(&m.id) && !["all", "exchange", "group"].contains(&m.id.as_str()),
                "invalid agent id"
            );
            ensure!(
                self.profiles.contains_key(&m.profile)
                    && m.model
                        .as_ref()
                        .is_none_or(|id| self.models.contains_key(id)),
                "unknown profile/model"
            );
            ensure!(
                m.group.as_ref().is_none_or(|g| valid_id(g)),
                "invalid group"
            );
        }
        let members: BTreeMap<_, _> = self.population.iter().map(|m| (&m.id, m)).collect();
        let mut validated = BTreeSet::new();
        for m in &self.population {
            let mut seen = BTreeSet::new();
            let mut cursor = m;
            while !validated.contains(&cursor.id) {
                ensure!(seen.insert(&cursor.id), "cyclic reporting chain");
                let Some(boss) = &cursor.reports_to else {
                    break;
                };
                let Some(next) = members.get(boss) else {
                    eyre::bail!("unknown manager")
                };
                ensure!(self.profiles[&next.profile].role.leads(), "invalid manager");
                cursor = next;
            }
            validated.extend(seen);
        }
        let groups: BTreeSet<_> = self
            .population
            .iter()
            .filter_map(|m| m.group.as_ref())
            .collect();
        ensure!(
            self.communication
                .cross
                .iter()
                .flatten()
                .all(|g| groups.contains(g)),
            "unknown group link"
        );
        if let Some(study) = &self.study {
            study.validate(self)?;
        }
        let mem = &self.memory;
        ensure!(
            mem.scopes
                .iter()
                .all(|s| matches!(s.as_str(), "personal" | "group" | "institution"))
                && mem
                    .readers
                    .iter()
                    .chain(&mem.writers)
                    .flatten()
                    .all(|id| ids.contains(id.as_str())),
            "invalid memory policy"
        );
        ensure!(
            self.initial.keys().all(|key| valid_id(key)),
            "invalid initial artifact id"
        );
        Ok(())
    }
}
