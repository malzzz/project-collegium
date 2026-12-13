//! V4 shares a clock and admission ledger across otherwise separate single-owner
//! institutions. Transactions cover the read of all purses through reservation,
//! never model execution. Older series retain their exclusive file lock.
use super::*;
use rusqlite::{Transaction, TransactionBehavior};

pub const LIMITS: [u64; 4] = [360, 12_000_000, 800_000, 21_600_000];
pub const WALL: u64 = 10_800_000;
pub const MODELS: [&str; 6] = ["stock", "swift", "cap", "lean", "deckard", "inkling"];
pub const STAGES: [(&str, u64); 5] = [
    ("direct", 2),
    ("check", 4),
    ("w660041", 18),
    ("w660047", 18),
    ("w660101", 18),
];
const MODEL_MS: u64 = 3_600_000;
const MODEL_OUTPUT: u64 = 135_000;
const WORLD_OUTPUT: u64 = 40_000;

pub fn validate(c: &crate::config::Config, stage: &str, backend: &str) -> bool {
    if swift::profile(backend) {
        return swift::validate(c, stage, backend);
    }
    let l = &c.limits;
    let q = c.population.first().map(|a| c.model(&a.id));
    MODELS.contains(&backend)
        && c.population.len() == 1
        && l.parallelism == 1
        && l.tools_per_request <= 16
        && l.retries <= 1
        && q.is_some_and(|m| {
            m.llama
                .as_ref()
                .is_some_and(|q| q.inkling == (backend == "inkling"))
        })
        && if inkling::arm(stage).is_some() {
            backend == "inkling" && c.population[0].id == "r0" && inkling::validate(c, stage)
        } else if stage == "check" {
            l.rounds <= 2 && l.requests <= 2 && c.evaluation == "bilinear-101-v1"
        } else {
            STAGES[2..].iter().any(|&(s, _)| s == stage)
                && stage == format!("w{}", c.seed)
                && c.evaluation == crate::wheel::VERSION
                && l.rounds <= 16
                && l.requests <= 18
                && q.is_some_and(|m| m.output == 4096)
        }
}

fn clock() -> Result<(String, u64)> {
    // Linux orchestration only. Keep no host identifier, just a hash of the boot epoch ID.
    let boot = hash(std::fs::read("/proc/sys/kernel/random/boot_id")?);
    let uptime = std::fs::read_to_string("/proc/uptime")?;
    let ms = (uptime
        .split_whitespace()
        .next()
        .ok_or_else(|| eyre::eyre!("missing uptime"))?
        .parse::<f64>()?
        * 1000.)
        .round() as u64;
    Ok((boot, ms))
}

pub(super) fn setup(db: &Connection) -> Result<()> {
    db.execute_batch("
        CREATE TABLE origin(started INTEGER NOT NULL, boot TEXT NOT NULL, tick INTEGER NOT NULL);
        CREATE TRIGGER fixed_origin BEFORE UPDATE ON origin BEGIN SELECT RAISE(ABORT,'immutable'); END;
        CREATE TRIGGER retain_origin BEFORE DELETE ON origin BEGIN SELECT RAISE(ABORT,'immutable'); END;
        CREATE TRIGGER fixed_closure BEFORE UPDATE ON closure BEGIN SELECT RAISE(ABORT,'immutable'); END;
        ALTER TABLE sessions ADD COLUMN gpu INTEGER;
        CREATE UNIQUE INDEX exclusive_gpu ON sessions(gpu) WHERE ended IS NULL;
        CREATE UNIQUE INDEX exclusive_model ON sessions(backend) WHERE ended IS NULL;
        CREATE UNIQUE INDEX exclusive_grant ON entries(backend) WHERE ended IS NULL;
        CREATE INDEX screen_meter ON entries(backend,source,ended,completion,maximum,deadline,started);
        CREATE INDEX metering ON entries(source,worker,ended,measured,prompt,completion,maximum,deadline,started,overrun);
    ")?;
    let (boot, tick) = clock()?;
    db.execute(
        "INSERT INTO origin VALUES(?,?,?)",
        params![now(), boot, tick],
    )?;
    Ok(())
}

impl Phase {
    pub fn init_screen(path: &Path, manifest: Value) -> Result<Value> {
        if manifest["series"] == swift::SERIES {
            ensure!(
                manifest == *swift::PLAN,
                "unregistered Swift Inkling profile"
            );
            return Self::create(path, manifest, 6);
        }
        if manifest["series"] == inkling::SERIES {
            ensure!(
                manifest == *inkling::PLAN,
                "unexpected Inkling diagnostic profile"
            );
            return Self::create(path, manifest, 5);
        }
        ensure!(
            manifest["series"] == "II-C.0-E",
            "expected screening series"
        );
        let profiles = manifest["profiles"]
            .as_object()
            .ok_or_else(|| eyre::eyre!("profiles missing"))?;
        ensure!(!profiles.is_empty(), "empty screening set");
        for (key, m) in profiles {
            Self::validate(m)?;
            ensure!(
                MODELS.contains(&key.as_str())
                    && m["workers"] == 1
                    && m["slots"] == 1
                    && m["gpu_index"].as_u64().is_some_and(|i| i < 4)
                    && m["deadline_ms"]
                        .as_u64()
                        .is_some_and(|d| (1000..=240_000).contains(&d))
                    && (m["transport"] == "ssh-unix"
                        || (m["alias"] == "synthetic" && m["transport"] == "loopback")),
                "invalid screening profile"
            );
        }
        Self::create(path, manifest, 4)
    }
    pub(super) fn screen_tx(&self) -> Result<Option<Transaction<'_>>> {
        Ok(if self.screen {
            Some(Transaction::new_unchecked(
                &self.db,
                TransactionBehavior::Immediate,
            )?)
        } else {
            None
        })
    }
    pub(super) fn elapsed(&self) -> Result<u64> {
        let (start, first_boot, first_tick, ended): (u64, String, u64, Option<u64>) =
            self.db.query_row(
                "SELECT started,boot,tick,(SELECT ended FROM closure) FROM origin",
                [],
                |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)),
            )?;
        if let Some(end) = ended {
            return Ok(end.saturating_sub(start));
        }
        let (boot, tick) = clock()?;
        let current = u64::try_from(now())?;
        ensure!(
            boot == first_boot && tick >= first_tick && current >= start,
            "campaign clock discontinuity"
        );
        Ok((tick - first_tick).max(current - start))
    }
    pub(super) fn screen_begin(&mut self) -> Result<()> {
        let tx = self.screen_tx()?.unwrap();
        ensure!(
            !self.backend.is_empty()
                && self.session.is_none()
                && self.active()? < 4
                && self.wall_ready()?
                && self.pending_here()? == 0,
            "busy or expired screening session"
        );
        let start = Instant::now();
        self.db.execute(
            "INSERT INTO sessions(backend,started,gpu) VALUES(?,?,?)",
            params![self.backend, now(), self.manifest["gpu_index"].as_u64()],
        )?;
        let session = self.db.last_insert_rowid();
        tx.commit()?;
        self.session = Some((session, start));
        Ok(())
    }
    pub(super) fn pending_here(&self) -> Result<u64> {
        Ok(self.db.query_row(
            "SELECT count(*) FROM entries WHERE ended IS NULL AND backend=?",
            [&self.backend],
            |r| r.get(0),
        )?)
    }
    pub(super) fn screen_fit(&self, source: &str, input: u64, output: u64) -> Result<bool> {
        if self.swift {
            return self.swift_fit(source, input, output);
        }
        if self.budget {
            return self.budget_fit(source, input, output);
        }
        let Some(&(_, attempts)) = STAGES.iter().find(|(s, _)| *s == source) else {
            return Ok(false);
        };
        let (calls,local,tokens,ms):(u64,u64,u64,u64)=self.db.query_row(
            "SELECT coalesce(sum(source=?1),0),coalesce(sum(CASE WHEN source=?1 THEN coalesce(completion,maximum) ELSE 0 END),0),
             coalesce(sum(coalesce(completion,maximum)),0),
             coalesce(sum(CASE WHEN completion IS NULL THEN deadline ELSE max(ended-started,1) END),0)
             FROM entries WHERE backend=?2",params![source,self.backend],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?)))?;
        Ok(calls < attempts
            && (1..=4096).contains(&output)
            && input.saturating_add(output) <= self.context()
            && tokens + output <= MODEL_OUTPUT
            && ms + self.deadline() <= MODEL_MS
            && (!source.starts_with('w') || (output == 4096 && local + output <= WORLD_OUTPUT)))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn init(path: &Path) -> Result<()> {
        let m = serde_json::from_str(include_str!("../../../../deploy/mac/screen/manifest.json"))?;
        let v = Phase::init_screen(path, m)?;
        assert_eq!(v["limits"], json!(LIMITS));
        assert_eq!(v["wall_limit_ms"], WALL);
        Ok(())
    }
    fn enter(path: &Path, key: &str) -> Result<Phase> {
        let mut p = Phase::open(path)?;
        p.select(Some(key))?;
        p.begin()?;
        Ok(p)
    }
    #[test]
    fn independent_sessions_and_exclusive_recovery() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("screen");
        init(&path)?;
        let mut p = enter(&path, "swift")?;
        assert!(enter(&path, "swift").is_err());
        assert!(enter(&path, "lean").is_err()); // shares GPU 1
        assert!(Phase::open_for_recovery(&path).is_err());
        let mut b = enter(&path, "cap")?;
        let id = p.reserve("w660041", "q1", "{}", 2, 4096)?;
        let other = b.reserve("w660041", "q1", "{}", 2, 4096)?;
        assert!(p.finish(other, "", &Value::Null, None, "lost").is_err());
        assert!(p.reserve("w660047", "q", "{}", 2, 4096).is_err());
        assert!(p.seal().is_err());
        assert_eq!(b.status()?["pending"], 2);
        b.finish(other, "", &Value::Null, Some((2, 124)), "ok")?;
        b.end()?;
        drop(b);
        assert!(p.end().is_err());
        p.db.execute(
            "UPDATE entries SET started=started-deadline-1 WHERE id=?",
            [id],
        )?;
        drop(p);
        let mut q = Phase::open_for_recovery(&path)?;
        q.select(Some("swift"))?;
        assert!(enter(&path, "stock").is_err());
        let before = q.status()?;
        assert_eq!(q.close_expired()?, 1);
        let v = q.seal()?;
        assert_eq!(v["charged"], before["charged"]);
        assert_eq!(v["charged"][2], 4096 + 124);
        assert!(q.begin().is_err());
        Ok(())
    }
    #[test]
    fn independent_completion_and_occupancy_purses() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("screen");
        init(&path)?;
        let mut p = enter(&path, "swift")?;
        for s in ["w660041", "w660047", "w660101"] {
            for _ in 0..9 {
                let i = p.reserve(s, "q", "{}", 1000, 4096)?;
                p.finish(i, "", &Value::Null, Some((1000, 4096)), "ok")?;
            }
            assert!(!p.can_admit(s)?);
            assert!(p.reserve(s, "q", "{}", 1000, 4096).is_err());
            assert!(p.reserve(s, "q", "{}", 1000, 100).is_err());
        }
        for s in ["check", "check", "check", "check", "direct"] {
            let i = p.reserve(s, "q", "{}", 1000, 4096)?;
            p.finish(i, "", &Value::Null, Some((1000, 4096)), "ok")?;
        }
        assert!(p.reserve("direct", "d", "{}", 10, 4096).is_err()); // model cap
        assert!(p.reserve("check", "q", "{}", 1000, 4).is_err()); // stage cap
        p.end()?;
        let q = enter(&path, "stock")?;
        for j in 0..15 {
            let i = q.reserve(
                if j < 9 { "w660041" } else { "w660047" },
                "q",
                "{}",
                10,
                4096,
            )?;
            q.finish(i, "", &Value::Null, None, "failed")?;
        }
        assert!(!q.can_admit("w660101")?);
        assert!(q.reserve("direct", "d", "{}", 10, 8).is_err());
        assert!(enter(&path, "cap")?.can_admit("w660041")?);
        Ok(())
    }
    #[test]
    fn parallel_admissions_and_elapsed_clock() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("screen");
        init(&path)?;
        let p = Phase::open(&path)?;
        // Simulate a nearly exhausted prompt limit, then compete for the last slot.
        for _ in 0..11 {
            p.db.execute("INSERT INTO entries(started,ended,source,ticket,body,digest,measured,maximum,deadline,prompt,completion) VALUES(1,2,'mock','q','','',1000000,1,1,1000000,1)",[])?;
        }
        p.db.execute("INSERT INTO entries(started,ended,source,ticket,body,digest,measured,maximum,deadline,prompt,completion) VALUES(1,2,'mock','q','','',900000,1,1,900000,1)",[])?;
        let gate = std::sync::Barrier::new(4);
        std::thread::scope(|s| {
            let jobs = ["stock", "cap", "swift", "inkling"];
            let jobs = jobs.map(|key| {
                let path = &path;
                let gate = &gate;
                s.spawn(move || {
                    let q = enter(path, key).unwrap();
                    gate.wait();
                    if let Ok(id) = q.reserve("w660041", "q", "{}", 100000, 4096) {
                        q.finish(id, "", &Value::Null, Some((100000, 1)), "ok")
                            .unwrap();
                        1
                    } else {
                        0
                    }
                })
            });
            assert_eq!(jobs.into_iter().map(|h| h.join().unwrap()).sum::<u32>(), 1);
        });
        assert_eq!(p.status()?["charged"][1], 12_000_000);
        p.db.execute_batch(
            "DROP TRIGGER fixed_origin; UPDATE origin SET started=started-10800000",
        )?;
        assert!(enter(&path, "stock").is_err());
        assert!(p.wall_ms()? >= WALL);
        Ok(())
    }
}
