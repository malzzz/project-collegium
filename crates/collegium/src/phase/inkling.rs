//! Only the registered, hash-pinned historical continuation. Reuse the screening
//! transaction, wall clock, worker lock, price checks and unknown-usage rules.
use super::*;
use crate::{config::Config, state::World};
use std::sync::LazyLock;

pub const SERIES: &str = "II-C.0-E.1";
pub const LIMITS: [u64; 4] = [14, 2_000_000, 80_000, 4_500_000];
pub const WALL: u64 = 4_500_000;
pub const STAGES: [(&str, u64); 4] = [("B0", 5), ("B1", 5), ("B1-R", 1), ("B0-R", 1)];
pub static PLAN: LazyLock<Value> = LazyLock::new(|| {
    serde_json::from_str(include_str!(
        "../../../../deploy/mac/screen/inkling-budget.json"
    ))
    .expect("registered continuation")
});
static PIN: LazyLock<String> = LazyLock::new(|| hash(PLAN.to_string()));

pub fn arm(stage: &str) -> Option<u64> {
    PLAN["openings"][stage]["maximum"].as_u64()
}

pub fn matched(lineage: &Value) -> bool {
    let parent = &PLAN["parent"];
    lineage["parent_head"] == parent["head"]
        && lineage["sequence"] == parent["sequence"]
        && lineage["base_digest"] == parent["state"]
        && lineage["base_turns"]["r0"] == 3
        && lineage["edits"] == json!([])
}

/// Prospective changes are recorded in the same commit as the new branch.
/// Never lower historical balances or rewrite earlier grants.
pub fn apply(w: &mut World, lineage: &Value, stage: &str) -> Result<()> {
    ensure!(matched(lineage), "wrong historical cut");
    let opening = &PLAN["openings"][stage];
    let cfg = &mut w.config;
    let study = cfg.study.as_mut().unwrap();
    study
        .allowances
        .agents
        .insert("r0".into(), arm(stage).unwrap());
    let model = cfg.models.get_mut("subject").unwrap();
    model.input = 131_072 - 8192;
    let llama = model.llama.as_mut().unwrap();
    llama.seed = serde_json::from_value(opening["seed"].clone())?;
    llama.manifest_sha256 = PIN.clone();
    cfg.limits.timeout_ms = 600_000;
    let single = stage.ends_with("-R");
    cfg.limits.requests = if single { 4 } else { 8 };
    cfg.limits.rounds = if single { 4 } else { 7 };
    cfg.limits.retries = u32::from(!single);
    Ok(())
}

pub fn validate(c: &Config, stage: &str) -> bool {
    let Some(cap) = arm(stage) else { return false };
    let l = &c.limits;
    let s = c.study.as_ref().unwrap();
    let single = stage.ends_with("-R");
    let model = c.model("r0");
    c.seed == 660047
        && c.evaluation == crate::wheel::VERSION
        && (l.requests, l.rounds, l.retries) == if single { (4, 4, 0) } else { (8, 7, 1) }
        && l.timeout_ms == 600_000
        && l.tools_per_request == 16
        && s.allowances.agents.get("r0") == Some(&cap)
        && s.allowances.recovery == crate::study::Recovery::Retry
        && model.input == 122_880
        && model.output == 4096
        && model.temperature == 1.
        && model.llama.as_ref().is_some_and(|m| {
            m.inkling
                && m.top_p == 0.95
                && m.top_k == 20
                && m.presence_penalty == 0.
                && m.manifest_sha256 == *PIN
                && PLAN["openings"][stage]["seed"] == m.seed
        })
}

impl Phase {
    pub(super) fn budget_fit(&self, stage: &str, input: u64, output: u64) -> Result<bool> {
        let used: u64 = self.db.query_row(
            "SELECT coalesce(sum(coalesce(completion,maximum)),0) FROM entries WHERE source=?",
            [stage],
            |row| row.get(0),
        )?;
        Ok(self.backend == "inkling"
            && Some(output) == arm(stage)
            && input > 0
            && input <= 122_880
            && used.saturating_add(output) <= 32_768)
    }

    pub(super) fn continuation_entry(
        &self,
        stage: &str,
        ticket: &str,
        raw: &str,
        input: u64,
    ) -> Result<u64> {
        let n = self.count(stage)?;
        ensure!(
            ticket == format!("q{}", 4 + n),
            "duplicate or out-of-order continuation"
        );
        if n == 0 {
            ensure!(
                input == 10_682 && PLAN["openings"][stage]["sha256"] == hash(raw),
                "unmatched cold continuation"
            );
        }
        // Keep suffix dispatch IDs disjoint from every entry in the sealed parent.
        let last = PLAN["parent"]["last_ledger_id"].as_u64().unwrap();
        Ok(self
            .db
            .query_row("SELECT coalesce(max(id),?)+1 FROM entries", [last], |r| {
                r.get(0)
            })?)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sealed_parent_and_attempt_bounds() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("meter");
        let mut bad = PLAN.clone();
        bad["profiles"]["inkling"]["deadline_ms"] = json!(900000);
        assert!(Phase::init_screen(&path, bad).is_err());
        let report = Phase::init_screen(&path, PLAN.clone())?;
        assert_eq!(report["limits"], json!(LIMITS));
        assert_eq!(report["wall_limit_ms"], WALL);
        assert_eq!(report["stages"]["B0-R"]["cap"], 1);
        let mut p = Phase::open(&path)?;
        p.select(Some("inkling"))?;
        p.begin()?;
        let mut other = Phase::open(&path)?;
        other.select(Some("inkling"))?;
        assert!(other.begin().is_err());
        assert!(!p.can_admit("w660047")?);
        assert!(!p.can_admit("direct")?);
        assert!(p.can_admit("B1")?);
        assert!(p.reserve("B1", "q4", "{}", 10682, 8192).is_err());
        assert!(p.reserve("B1", "q5", "{}", 10682, 8192).is_err());
        assert_eq!(p.totals()?.0, [0; 4]);
        // A synthetic first charge exercises later grants without committing
        // the private opening in the fixture suite.
        p.db.execute("INSERT INTO entries(id,started,source,ticket,body,digest,measured,maximum,deadline,ended,prompt,completion,backend,worker,session,overrun)
          VALUES(25,0,'B1','q4','{}','fixture',10682,8192,610000,20,10682,8192,'inkling',0,1,0)",[])?;
        assert!(p.reserve("B1", "q5", "{}", 10682, 4096).is_err());
        assert!(p.reserve("B1", "q5", "{}", 122881, 8192).is_err());
        let id = p.reserve("B1", "q5", "{}", 10682, 8192)?;
        assert_eq!(id, 26);
        assert_eq!(p.totals()?.0, [2, 21364, 16384, 610020]);
        assert!(p.reserve("B1", "q6", "{}", 10682, 8192).is_err());
        assert!(p.seal().is_err());
        p.finish(id, "", &Value::Null, None, "lost")?;
        for q in 6..=7 {
            let id = p.reserve("B1", &format!("q{q}"), "{}", 10682, 8192)?;
            p.finish(id, "", &Value::Null, Some((10682, 8192)), "ok")?;
        }
        assert!(!p.can_admit("B1")?);
        assert!(p.reserve("B1", "q8", "{}", 10682, 8192).is_err());
        assert!(p.can_admit("B0")?);
        assert_eq!(p.status()?["unknown"], 1);
        p.end()?;
        p.seal()?;
        assert!(other.begin().is_err());
        Ok(())
    }

    #[test]
    fn cut_is_not_just_a_turn_number() {
        let parent = &PLAN["parent"];
        let mut v = json!({"parent_head":parent["head"],"sequence":141,"base_digest":parent["state"],
            "base_turns":{"r0":3},"edits":[]});
        assert!(matched(&v));
        for field in [
            "base_digest",
            "parent_head",
            "sequence",
            "edits",
            "base_turns",
        ] {
            let backup = v[field].take();
            assert!(!matched(&v));
            v[field] = backup;
        }
    }
}
