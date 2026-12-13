//! II-C.0-E.2. Each arm has one pinned worker, an immutable opening and its
//! own allowance. Reuse the screening clock and atomic reservation transaction.
use super::*;
use crate::{config::Config, state::World};
use std::sync::LazyLock;

pub const SERIES: &str = "II-C.0-E.2";
pub const LIMITS: [u64; 4] = [112, 8_000_000, 320_000, 18_000_000];
pub const WALL: u64 = 5_400_000;
pub const CAP: u64 = 8192;
pub static PLAN: LazyLock<Value> = LazyLock::new(|| {
    serde_json::from_str(include_str!(
        "../../../../deploy/mac/screen/swift-inkling.json"
    ))
    .expect("registered Inkling panel")
});
static PIN: LazyLock<String> = LazyLock::new(|| hash(PLAN.to_string()));
pub fn profile(key: &str) -> bool {
    PLAN["profiles"][key].is_object()
}
pub fn inherited(stage: &str) -> bool {
    stage.starts_with(['H', 'M']) && PLAN["openings"][stage].is_object()
}
pub fn stage_limit(stage: &str) -> u64 {
    PLAN["openings"][stage]["attempts"]
        .as_u64()
        .unwrap_or_default()
}

pub fn apply(w: &mut World, lineage: &Value, stage: &str) -> Result<()> {
    ensure!(
        inherited(stage) && inkling::matched(lineage),
        "wrong historical cut"
    );
    let arm = &PLAN["openings"][stage];
    let key = arm["backend"].as_str().unwrap();
    let cfg = &mut w.config;
    let study = cfg.study.as_mut().unwrap();
    study.calibration.as_mut().unwrap().backend = key.into();
    // The inherited entries, published state, pending receipts and wallet are unchanged.
    let model = cfg.models.get_mut("subject").unwrap();
    model.id = PLAN["profiles"][key]["alias"].as_str().unwrap().into();
    model.input = 131_072 - CAP;
    model.output = CAP;
    let llama = model.llama.as_mut().unwrap();
    llama.manifest_sha256 = PIN.clone();
    llama.seed = serde_json::from_value(arm["seed"].clone())?;
    llama.effort = arm["effort"].as_str().unwrap().into();
    cfg.limits.timeout_ms = 600_000;
    let single = stage.starts_with('M');
    cfg.limits.requests = if single { 4 } else { 8 };
    cfg.limits.rounds = if single { 4 } else { 7 };
    cfg.limits.retries = u32::from(!single);
    Ok(())
}

pub fn validate(c: &Config, stage: &str, backend: &str) -> bool {
    let arm = &PLAN["openings"][stage];
    let l = &c.limits;
    let s = c.study.as_ref().unwrap();
    let treatment = match stage.as_bytes().first() {
        Some(b'K') => (2, 2, 0, "bilinear-101-v1"),
        Some(b'A') => (18, 16, 1, crate::wheel::VERSION),
        Some(b'H') => (8, 7, 1, crate::wheel::VERSION),
        Some(b'M') => (4, 4, 0, crate::wheel::VERSION),
        _ => return false,
    };
    profile(backend)
        && arm["backend"] == backend
        && arm["world"] == c.seed
        && (l.requests, l.rounds, l.retries, c.evaluation.as_str()) == treatment
        && l.timeout_ms == 600_000
        && l.parallelism == 1
        && l.tools_per_request == 16
        && c.population.len() == 1
        && c.population[0].id == "r0"
        && c.models.len() == 1
        && c.profiles.len() == 1
        && !s.typed_evidence
        && s.organization == "O0"
        && s.allowances.agents.is_empty()
        && s.allowances.roles.is_empty()
        && s.allowances.recovery == crate::study::Recovery::Retry
        && c.models.get("subject").is_some_and(|m| {
            PLAN["profiles"][backend]["alias"] == m.id
                && m.input == 122_880
                && m.output == CAP
                && m.temperature == 1.
                && m.llama.as_ref().is_some_and(|q| {
                    q.inkling
                        && !q.disable_cache
                        && q.manifest_sha256 == *PIN
                        && q.top_p == 0.95
                        && q.top_k == 20
                        && q.presence_penalty == 0.
                        && arm["effort"] == q.effort
                        && arm["seed"] == q.seed
                })
        })
}

impl Phase {
    pub(super) fn swift_fit(&self, stage: &str, input: u64, output: u64) -> Result<bool> {
        let arm = &PLAN["openings"][stage];
        let used: u64 = self.db.query_row(
            "SELECT coalesce(sum(coalesce(completion,maximum)),0) FROM entries WHERE source=?",
            [stage],
            |r| r.get(0),
        )?;
        Ok(arm["backend"] == self.backend
            && output == CAP
            && (1..=122_880).contains(&input)
            && used.saturating_add(output) <= arm["output"].as_u64().unwrap_or_default())
    }
    pub(super) fn swift_entry(&self, stage: &str, ticket: &str, raw: &str) -> Result<u64> {
        let n = self.count(stage)?;
        let first = if inherited(stage) { 4 } else { 1 };
        ensure!(
            ticket == format!("q{}", first + n),
            "duplicate or out-of-order panel grant"
        );
        let arm = &PLAN["openings"][stage];
        if n == 0 {
            ensure!(arm["sha256"] == hash(raw), "opening drift");
        }
        let body: Value = serde_json::from_str(raw)?;
        ensure!(
            body["seed"] == arm["seed"]
                && body["model"] == self.manifest["alias"]
                && body["chat_template_kwargs"] == json!({"reasoning_effort":arm["effort"]})
                && body["max_tokens"] == CAP
                && body.get("reasoning_budget_tokens").is_none(),
            "wrong panel assignment"
        );
        // Keep the registered ancestor's entry space disjoint from every new entry.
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
    fn bound_stage_worker_order_and_charges() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("comparison");
        let mut bad = PLAN.clone();
        bad["openings"]["A0"]["output"] = json!(48_001);
        assert!(Phase::init_screen(&path, bad).is_err());
        let start = Phase::init_screen(&path, PLAN.clone())?;
        assert_eq!(start["limits"], json!(LIMITS));
        assert_eq!(start["wall_limit_ms"], WALL);
        let mut p = Phase::open(&path)?;
        p.select(Some("swift1"))?;
        p.begin()?;
        for name in ["H0", "A0", "M1", "B0", "direct", "w660047", "unknown"] {
            assert!(!p.can_admit(name)?);
        }
        assert!(p.can_admit("H1")?);
        assert!(p.reserve("H1", "q4", "{}", 10_682, CAP).is_err());
        assert!(p.reserve("A1", "q1", "{}", 1_884, CAP).is_err());
        assert_eq!(p.totals()?.0, [0; 4]);
        // Private opening bodies never enter fixtures. Seed one already charged grant.
        p.db.execute("INSERT INTO entries(id,started,source,ticket,body,digest,measured,maximum,deadline,ended,prompt,completion,backend,worker,session,overrun)
          VALUES(25,0,'H1','q4','{}','fixture',10682,8192,610000,20,10682,8192,'swift1',0,1,0)",[])?;
        let body = json!({"model":p.manifest["alias"],"seed":1719,"max_tokens":CAP,
            "chat_template_kwargs":{"reasoning_effort":"high"}});
        let raw = body.to_string();
        for k in ["seed", "max_tokens", "model", "chat_template_kwargs"] {
            let mut wrong = body.clone();
            wrong[k] = json!(null);
            assert!(
                p.reserve("H1", "q5", &wrong.to_string(), 12_000, CAP)
                    .is_err()
            );
        }
        assert!(p.reserve("H1", "q6", &raw, 12_000, CAP).is_err());
        assert!(p.reserve("H1", "q5", &raw, 122_881, CAP).is_err());
        assert!(p.reserve("H1", "q5", &raw, 12_000, 4096).is_err());
        let id = p.reserve("H1", "q5", &raw, 12_000, CAP)?;
        assert_eq!(id, 26);
        assert!(p.reserve("H1", "q6", &raw, 12_000, CAP).is_err());
        p.finish(id, "", &Value::Null, None, "lost")?;
        assert_eq!(p.totals()?.0, [2, 22_682, 16_384, 610_020]);
        let id = p.reserve("H1", "q6", &raw, 12_000, CAP)?;
        p.finish(id, "", &Value::Null, Some((12_000, 1)), "ok")?;
        assert!(!p.can_admit("H1")?); // a full 8192 no longer fits
        assert!(p.can_admit("A1")?);
        assert!(p.can_admit("M0")?);
        assert!(p.reserve("H1", "q7", &raw, 12_000, CAP).is_err());
        p.end()?;
        p.db.execute_batch("DROP TRIGGER fixed_origin; UPDATE origin SET started=started-4670001")?;
        assert!(p.begin().is_err());
        assert_eq!(p.seal()?["unknown"], 1);
        assert!(p.begin().is_err());
        Ok(())
    }
}
