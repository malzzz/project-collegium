//! A branch keeps the verified prefix and applies only prospective changes.
use crate::{
    communication::Status,
    state::World,
    store::{Event, Log, Store},
};
use eyre::{Result, ensure, eyre};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{collections::BTreeSet, path::Path};

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct Intervention {
    pub message: String,
    pub recipient: String,
    #[serde(flatten)]
    pub change: Change,
}
#[derive(Debug, Serialize, Deserialize, Clone)]
#[serde(tag = "action", rename_all = "snake_case", deny_unknown_fields)]
pub enum Change {
    Withhold,
    Delay { rounds: u32 },
    Replace { text: String },
    Summarize { text: String },
    Mask,
}
pub fn checkpoints(events: &[Event]) -> Value {
    json!(events.iter().filter(|e|e.kind=="state.commit" && e.data["quiescent"]==true)
        .map(|e|json!({"sequence":e.seq,"round":e.data["round"],"hash":e.hash,"state":e.data["digest"]})).collect::<Vec<_>>())
}
fn change(w: &mut World, history: &[Event], edit: &Intervention, log: &mut Log) -> Result<()> {
    let id = &edit.recipient;
    let mid = &edit.message;
    let m = w
        .messages
        .get_mut(mid)
        .ok_or_else(|| eyre!("unknown publication"))?;
    let route = m
        .routes
        .get_mut(id)
        .ok_or_else(|| eyre!("no route for this recipient"))?;
    ensure!(
        matches!(
            route.status,
            Status::Stored | Status::Delivered | Status::Queued
        ),
        "route already resolved"
    );
    // A lost provider response cannot establish non-exposure.
    let decisions: BTreeSet<_> = history
        .iter()
        .filter(|e| {
            e.kind == "attention.decision"
                && e.actor.as_ref() == Some(id)
                && e.cause.as_ref() == Some(mid)
                && e.data["action"] == "examine"
        })
        .filter_map(|e| e.data["ticket"].as_str())
        .collect();
    ensure!(
        !history.iter().any(|e| e.kind == "provider.dispatch"
            && e.cause.as_deref().is_some_and(|q| decisions.contains(q))),
        "possible previous exposure, branch earlier"
    );
    match &edit.change {
        Change::Withhold => route.status = Status::Withheld,
        Change::Delay { rounds } => {
            ensure!(*rounds > 0, "delay must be positive");
            route.ready = route.ready.max(w.round).saturating_add(*rounds);
            route.status = Status::Queued;
        }
        Change::Replace { text } | Change::Summarize { text } => {
            ensure!(
                !text.is_empty() && text.len() <= 8192,
                "invalid replacement"
            );
            route.substitute = Some(text.clone());
        }
        Change::Mask => route.masked = true,
    }
    log.record(id, "intervention.applied", mid, json!(edit));
    Ok(())
}
pub struct Treatment {
    pub allowances: Option<crate::study::Allowances>,
    pub stage: Option<String>,
    pub typed_evidence: bool,
    pub history: Option<crate::calibration::History>,
    pub clarified: bool,
    pub operation_enum: bool,
}
pub fn fork(
    db: &Store,
    path: &Path,
    at: Option<i64>,
    edits: Vec<Intervention>,
    sample: u64,
    treatment: Treatment,
) -> Result<Value> {
    let Treatment {
        allowances,
        stage,
        typed_evidence,
        history: history_policy,
        clarified,
        operation_enum,
    } = treatment;
    let history = db.events(at)?;
    let head = history.last().ok_or_else(|| eyre!("empty history"))?;
    ensure!(
        at.is_none_or(|n| n == head.seq)
            && head.kind == "state.commit"
            && head.data["quiescent"] == true,
        "a quiescent state.commit is required"
    );
    let mut w = Store::project(&history)?;
    ensure!(
        w.pending.is_empty()
            && w.drain.is_none()
            && matches!(w.status.as_str(), "created" | "suspended" | "running"),
        "select an earlier, resumable checkpoint"
    );
    let mut before = serde_json::to_value(&w)?;
    let mut log = Log::default();
    let mut lineage = json!({"sequence":head.seq,"parent_head":head.hash,"base_digest":head.data["digest"],
        "sample":sample,"edits":edits,"parent_control_watermark":w.control});
    if crate::calibration::get(&w.config).is_some() {
        for (id, a) in &w.agents {
            lineage["base_turns"][id] = json!(a.turns);
        }
    }
    log.system("branch.created", lineage.clone());
    if allowances.is_some()
        || stage.is_some()
        || typed_evidence
        || history_policy.is_some()
        || clarified
        || operation_enum
    {
        if let Some(ref key) = stage
            && (crate::phase::inkling::arm(key).is_some() || crate::phase::swift::inherited(key))
        {
            ensure!(
                allowances.is_none()
                    && !typed_evidence
                    && history_policy.is_none()
                    && !clarified
                    && !operation_enum,
                "cannot combine diagnostic treatments"
            );
            if crate::phase::swift::inherited(key) {
                crate::phase::swift::apply(&mut w, &lineage, key)?;
            } else {
                crate::phase::inkling::apply(&mut w, &lineage, key)?;
            }
        }
        let study = w
            .config
            .study
            .as_mut()
            .ok_or_else(|| eyre::eyre!("requires a study"))?;
        if let Some(stage) = stage {
            study.stage = stage;
        }
        if typed_evidence {
            study.typed_evidence = true;
        }
        if clarified || operation_enum || history_policy.is_some() {
            use crate::calibration::History;
            let c = study
                .calibration
                .as_mut()
                .ok_or_else(|| eyre!("not a calibration study"))?;
            if clarified {
                c.clarified = true;
                study.typed_evidence = true;
            }
            if operation_enum {
                c.operation_enum = true;
            }
            if let Some(mode) = history_policy {
                ensure!(
                    c.history == History::M0,
                    "intervene from a full-history prefix"
                );
                c.history = mode;
                if matches!(mode, History::M3 | History::M4) {
                    for a in w.agents.values_mut() {
                        ensure!(a.turns > 0, "empty extraction");
                        a.extraction_at = Some(a.turns);
                    }
                }
            }
        }
        if let Some(policy) = allowances {
            ensure!(
                w.agents.values().all(|a| a.next_output.is_none()),
                "outstanding allowance"
            );
            study.allowances = policy;
        }
        w.config.validate()?;
        let mut treatment = json!({"study":w.config.study,"config_hash":crate::store::hash(serde_json::to_vec(&w.config)?)});
        if w.config.study.as_ref().is_some_and(|s| {
            crate::phase::inkling::arm(&s.stage).is_some()
                || crate::phase::swift::inherited(&s.stage)
        }) {
            // Preserve the original struct hash and also bind the sorted JSON view
            // replayed by the independent auditor across the ledger boundary.
            treatment["projection_sha256"] = json!(crate::store::hash(
                serde_json::to_value(&w.config)?.to_string()
            ));
            treatment["manifest_sha256"] =
                json!(w.config.model("r0").llama.as_ref().unwrap().manifest_sha256);
        }
        if crate::phase::swift::inherited(&w.config.study.as_ref().unwrap().stage) {
            treatment["inherited_model"] = before["config"]["models"]["subject"]["id"].clone();
            treatment["prospective_model"] = json!(w.config.model("r0").id);
        }
        log.system("treatment.changed", treatment);
    }
    for edit in &edits {
        change(&mut w, &history, edit, &mut log)?;
    }
    // Control requests are external operator input. The new branch starts
    // with an empty command queue and inherits all applied controls.
    w.control = 0;
    w.lineage = lineage.clone();
    let dst = Store::create(path)?;
    // The destination must never become a runnable, unedited prefix if
    // power is lost between copying the history and recording the plan.
    let len = history.len();
    let mut combined = Log(history);
    combined.0.extend(log.0);
    let sequence = dst.commit(&mut before, &w, combined)?;
    ensure!(
        dst.events(Some(len as i64))?.last().unwrap().hash == lineage["parent_head"],
        "history copy failed"
    );
    Ok(json!({"lineage":lineage,"checkpoint":sequence}))
}
