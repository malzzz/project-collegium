//! Prospective II-C.0 research controls. These settings never change a legacy grant.
use crate::{
    config::Config,
    state::World,
    store::{Log, Store},
    study,
};
use eyre::{Result, ensure, eyre};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::collections::BTreeMap;
use tokio::sync::oneshot;

#[derive(Clone, Copy, Debug, Default, Serialize, Deserialize, PartialEq, Eq, clap::ValueEnum)]
#[value(rename_all = "verbatim")]
pub enum History {
    #[default]
    M0,
    M1,
    M2,
    M3,
    M4,
    M5,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Calibration {
    pub backend: String,
    pub workers: BTreeMap<String, usize>,
    #[serde(default)]
    pub history: History,
    pub social: String,
    pub scaffold: String,
    #[serde(default)]
    pub clarified: bool,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub operation_enum: bool,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub stable_system: bool,
}
impl Calibration {
    pub fn validate(&self, c: &Config) -> Result<()> {
        let study = c.study.as_ref().unwrap();
        ensure!(
            ((matches!(self.backend.as_str(), "mac" | "deep" | "rtx")
                && crate::phase::C0_STAGES
                    .iter()
                    .skip(1)
                    .any(|s| s.0 == study.stage))
                || (crate::phase::screen::validate(c, &study.stage, &self.backend)
                    && self.social == "C0"
                    && self.history == History::M0
                    && self.scaffold == "none"
                    && !self.clarified
                    && self.stable_system))
                && study.schedule == study::Schedule::S1
                && matches!(study.organization.as_str(), "O0" | "O1")
                && study.blind_balances
                && !study.allowances.recommendations
                && c.limits.compact_every == 0
                && !c.allocation.managed,
            "calibration requires a blind, asynchronous independent or peer study"
        );
        ensure!(
            matches!(self.social.as_str(), "C0" | "C1" | "C2")
                && (self.social == "C0") == (study.organization == "O0")
                && matches!(
                    self.scaffold.as_str(),
                    "none" | "method" | "hint" | "procedure"
                )
                && (!self.clarified || study.typed_evidence)
                && (!self.operation_enum || self.clarified),
            "invalid calibration treatment"
        );
        ensure!(
            self.workers.len() == c.population.len()
                && c.population
                    .iter()
                    .all(|m| self.workers.get(&m.id).is_some_and(|i| *i < 4)
                        && c.model(&m.id).llama.is_some()),
            "missing worker placement or unmeasured model"
        );
        Ok(())
    }
}
pub fn get(c: &Config) -> Option<&Calibration> {
    c.study.as_ref().and_then(|s| s.calibration.as_ref())
}

/// A worker may quote a request but only the owner can resize a grant.
/// The oneshot is answered *after* committing the revised reservation.
pub struct Price {
    pub ticket: String,
    pub count: u64,
    pub digest: String,
    pub answer: oneshot::Sender<bool>,
}
pub type Sender = tokio::sync::mpsc::UnboundedSender<Price>;

pub fn price(db: &Store, w: &mut World, before: &mut Value, mut log: Log, p: Price) -> Result<()> {
    if p.answer.is_closed() {
        return Ok(());
    }
    let pos = w
        .pending
        .iter()
        .position(|t| t.id == p.ticket)
        .ok_or_else(|| eyre!("unfunded quote"))?;
    let t = &w.pending[pos];
    let id = &t.actor;
    let output = study::output(w, id);
    ensure!(
        get(&w.config).is_some()
            && p.count > 0
            && p.count <= w.config.model(id).input
            && t.cap == output + 1,
        "invalid quote"
    );
    let extra = p.count - 1;
    let a = w.agents.get_mut(id).unwrap();
    let balance = a.wallet.balance(t.fund);
    let accepted = *balance >= extra && !a.cancelled;
    if accepted {
        *balance -= extra;
        let cap = p.count + output;
        log.record(id,"budget.priced",&t.id,json!({"previous":t.cap,"cap":cap,"input":p.count,"output":output,"fund":t.fund,"sha256":p.digest}));
        w.pending[pos].cap = cap;
    } else {
        log.record(id,"budget.denied",&t.id,json!({"reason":if a.cancelled {"cancelled"}else{"insufficient measured balance"},"input":p.count,"output":output,"fund":t.fund}));
    }
    db.commit(before, w, log)?;
    let _ = p.answer.send(accepted);
    Ok(())
}

pub fn project(c: &Calibration, a: &crate::state::Agent, input: &mut Value) {
    let start = match c.history {
        History::M1 => a.turns.saturating_sub(3),
        History::M2 => a.turns.saturating_sub(8),
        History::M3 | History::M4 => a.extraction_at.unwrap_or(0),
        _ => 0,
    };
    input["projection"] = json!({"history":c.history,"clarified":c.clarified,"start":start,
        "past":a.injections.get(start as usize..).expect("validated history cut")});
    if crate::phase::screen::MODELS.contains(&c.backend.as_str())
        || crate::phase::swift::profile(&c.backend)
    {
        input["projection"]["blind_model"] = json!(true);
    }
    if c.stable_system {
        input["projection"]["stable_system"] = json!(true);
    }
    if c.operation_enum {
        input["projection"]["operation_enum"] = json!(true);
    }
}

fn text(v: &Value) -> String {
    if let Some(s) = v.as_str() {
        return s.into();
    }
    v.as_array()
        .into_iter()
        .flatten()
        .filter_map(|x| x["text"].as_str())
        .collect()
}

/// This manipulation changes the operation field on the wire only. The
/// authoritative set of operations and the certificate stay in wheel::apply.
pub fn check_interface(input: &Value, body: &Value) -> Result<()> {
    let options = input["projection"]["operation_enum"] == true;
    let mut present = false;
    for tool in body["tools"].as_array().into_iter().flatten() {
        let f = &tool["function"];
        if f["name"] == "discover" {
            let values = f["parameters"]["properties"]["operation"].get("enum");
            ensure!(
                !present && values == options.then(|| json!(["A", "B"])).as_ref(),
                "discover interface changed"
            );
            present = true;
        }
    }
    ensure!(!options || present, "missing operation field treatment");
    Ok(())
}

/// Independent transport check against the frozen Pi entries. The local
/// offline audit also joins each historical turn back to its original wire.
pub fn validate_wire(input: &Value, messages: &[Value]) -> Result<usize> {
    let p = &input["projection"];
    let start = p["start"].as_u64().unwrap() as usize;
    let past = p["past"].as_array().unwrap();
    let mut pos = 1;
    ensure!(
        messages.first().is_some_and(|m| m["role"] == "system"
            && text(&m["content"]).contains(input["instruction"].as_str().unwrap())),
        "system instruction missing"
    );
    let entries = input["entries"].as_array().unwrap();
    if p["stable_system"] == true {
        let system = text(&messages[0]["content"]);
        if p["blind_model"] == true {
            ensure!(
                system.contains("model collegium-subject (provider: collegium)")
                    && !system.contains(&format!(
                        "model {} (provider:",
                        input["model"]["id"].as_str().unwrap()
                    )),
                "unblinded subject"
            );
        }
        ensure!(
            system.starts_with(input["instruction"].as_str().unwrap()),
            "unexpected initial order"
        );
        if let Some(s) = entries.iter().find_map(|e| e["message"].get("sections")) {
            let expected = ["preamble", "model", "cwd"]
                .map(|k| s[k].as_str().unwrap_or(""))
                .join("\n\n");
            ensure!(
                s.as_object().is_some_and(|values| values.len() == 3) && system == expected,
                "system sections changed on restore"
            );
        }
    }
    let at = |i: usize| {
        messages
            .get(i)
            .ok_or_else(|| eyre!("short provider history at {i}"))
    };
    if matches!(p["history"].as_str(), Some("M3" | "M4")) && start > 0 {
        let summary = input["compact"]["summary"]
            .as_str()
            .or_else(|| {
                entries
                    .iter()
                    .rev()
                    .find(|e| e["type"] == "compaction")
                    .and_then(|e| e["summary"].as_str())
            })
            .ok_or_else(|| eyre!("missing extract"))?;
        ensure!(
            text(&at(pos)?["content"]).contains(summary),
            "summary drift"
        );
        pos += 1;
    }
    let mut turns = 0;
    for entry in entries.iter().filter(|e| e["type"] == "message") {
        let m = &entry["message"];
        if m["role"] == "system" {
            // Pi folds repeated, empty tool-registration updates into the initial schema.
            ensure!(m["content"] == "", "unexpected system update");
            continue;
        }
        if m["role"] == "user" {
            turns += 1;
        }
        if turns <= start {
            continue;
        }
        let wire = at(pos)?;
        pos += 1;
        match m["role"].as_str() {
            Some("user") => {
                ensure!(
                    wire["role"] == "user" && text(&wire["content"]) == text(&m["content"]),
                    "history state drift"
                );
                let items = past
                    .get(turns - start - 1)
                    .and_then(Value::as_array)
                    .ok_or_else(|| eyre!("missing exposure projection"))?;
                for item in items {
                    let injection = at(pos)?;
                    ensure!(
                        injection["role"] == "user" && injection["content"] == *item,
                        "missing historical injection"
                    );
                    pos += 1;
                }
            }
            Some("assistant") => {
                let blocks = m["content"]
                    .as_array()
                    .ok_or_else(|| eyre!("assistant blocks missing"))?;
                let reasoning = blocks
                    .iter()
                    .filter_map(|b| b["thinking"].as_str())
                    .filter(|s| !s.trim().is_empty())
                    .collect::<Vec<_>>()
                    .join("\n");
                let calls = blocks
                    .iter()
                    .filter(|v| v["type"] == "toolCall")
                    .collect::<Vec<_>>();
                let visible = blocks
                    .iter()
                    .filter_map(|b| b["text"].as_str())
                    .filter(|s| !s.trim().is_empty())
                    .collect::<String>();
                ensure!(
                    wire["role"] == "assistant"
                        && text(&wire["content"]) == visible
                        && wire["reasoning_content"].as_str().unwrap_or_default() == reasoning
                        && wire["tool_calls"].as_array().map_or(0, Vec::len) == calls.len(),
                    "assistant history drift at turn {turns}"
                );
                for (i, item) in calls.iter().enumerate() {
                    let call = &wire["tool_calls"][i];
                    ensure!(
                        call["id"] == item["id"]
                            && call["function"]["name"] == item["name"]
                            && serde_json::from_str::<Value>(
                                call["function"]["arguments"].as_str().unwrap_or_default()
                            )? == item["arguments"],
                        "historical call drift"
                    );
                }
            }
            Some("toolResult") => ensure!(
                wire["role"] == "tool"
                    && wire["tool_call_id"] == m["toolCallId"]
                    && text(&wire["content"]) == text(&m["content"]),
                "staging receipt drift"
            ),
            _ => eyre::bail!("unexpected historical message"),
        }
    }
    ensure!(
        turns == start + past.len()
            && pos + 1 + input["injections"].as_array().unwrap().len() == messages.len()
            && at(pos)?["role"] == "user"
            && text(&at(pos)?["content"]) == input["prompt"],
        "current state or history span drift"
    );
    Ok(pos - 1)
}
