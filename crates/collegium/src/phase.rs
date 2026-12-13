//! Single-operator admission across separate runs, direct probes and branch histories.
//! Write reservations first. A dropped future or dead process never frees capacity.
use crate::store::{Store, hash, now};
use eyre::{Result, ensure};
use rusqlite::{Connection, OpenFlags, params};
use serde_json::{Value, json};
use std::{
    fs::{File, OpenOptions},
    os::unix::fs::OpenOptionsExt,
    path::Path,
    time::Instant,
};

pub mod inkling;
pub mod screen;
pub mod swift;

pub const C0_LIMITS: [u64; 4] = [1024, 48_000_000, 1_500_000, 86_400_000];
pub const C0_WALL_MS: u64 = 43_200_000;
pub const C0_STAGES: [(&str, u64); 7] = [
    ("direct", 64),
    ("calibration", 192),
    ("apparatus", 120),
    ("sustained", 168),
    ("history", 100),
    ("community", 240),
    ("reserve", 140),
];
pub const SLOTS: usize = 4;
pub const DEADLINE: u64 = 75_000;
const II_B_LIMITS: [u64; 4] = [256, 2_000_000, 128_000, 14_400_000];
pub const STAGES: [(&str, u64); 7] = [
    ("Q6", 36),
    ("Q7", 12),
    ("Q8", 18),
    ("Q9", 72),
    ("Q10", 30),
    ("Q11", 12),
    ("diagnostic", 76),
];
const LIMITS: [u64; 4] = [128, 2_000_000, 64_000, 10_800_000];

// Dropping the file alone can leave a lock alive through a duplicate file
// descriptor. Release it explicitly after the owning SQLite connection closes.
struct LedgerLock(File);

impl Drop for LedgerLock {
    fn drop(&mut self) {
        if let Err(e) = self.0.unlock() {
            eprintln!("could not explicitly release campaign lock: {e}");
        }
    }
}

pub struct Phase {
    // Field drop order matters here. Phase::drop finishes the session first.
    db: Connection,
    _lock: LedgerLock,
    pub manifest: Value,
    pub fingerprint: String,
    pub iib: bool,
    pub c0: bool,
    pub screen: bool,
    pub budget: bool,
    pub swift: bool,
    pub backend: String,
    session: Option<(i64, Instant)>,
}

impl Phase {
    fn validate(manifest: &Value) -> Result<()> {
        ensure!(
            manifest["alias"].is_string()
                && manifest["port"]
                    .as_u64()
                    .is_some_and(|x| (1..=65535).contains(&x))
                && manifest["slot_tokens"]
                    .as_u64()
                    .is_some_and(|x| (256..=1_048_576).contains(&x))
                && ["engine_revision", "weights_revision", "template_sha256"]
                    .iter()
                    .all(|k| {
                        manifest[k].as_str().is_some_and(|s| {
                            s.len() >= 12 && s.bytes().all(|b| b.is_ascii_hexdigit())
                        })
                    }),
            "invalid model manifest"
        );
        Ok(())
    }
    pub fn init(path: &Path, manifest: Value, iib: bool) -> Result<Value> {
        Self::validate(&manifest)?;
        ensure!(manifest["series"].is_null(), "use explicit series flag");
        Self::create(path, manifest, if iib { 2 } else { 0 })
    }
    pub fn init_c0(path: &Path, manifest: Value) -> Result<Value> {
        ensure!(
            manifest["series"] == "II-C.0",
            "expected II-C.0 deployment set"
        );
        let profiles = manifest["profiles"]
            .as_object()
            .ok_or_else(|| eyre::eyre!("profiles missing"))?;
        ensure!(!profiles.is_empty(), "empty deployment set");
        for (key, m) in profiles {
            Self::validate(m)?;
            let slots = m["slots"].as_u64().unwrap_or(0);
            let workers = m["workers"].as_u64().unwrap_or(0);
            let deadline = m["deadline_ms"].as_u64().unwrap_or(0);
            let bound = match key.as_str() {
                "mac" => 900_000,
                "deep" => 3_600_000,
                "rtx" => DEADLINE,
                _ => eyre::bail!("unknown backend"),
            };
            ensure!(
                (1..=4).contains(&slots)
                    && (1..=4).contains(&workers)
                    && workers * slots <= 4
                    && (1000..=bound).contains(&deadline)
                    && (m["transport"] == "ssh-unix"
                        || (m["transport"] == "loopback" && m["alias"] == "synthetic")),
                "invalid calibration backend"
            );
        }
        Self::create(path, manifest, 3)
    }
    fn create(path: &Path, manifest: Value, version: u64) -> Result<Value> {
        OpenOptions::new()
            .create_new(true)
            .write(true)
            .mode(0o600)
            .open(path)?;
        let db = Connection::open(path)?;
        db.execute_batch("PRAGMA synchronous=FULL;
        CREATE TABLE deployment(manifest TEXT NOT NULL);
        CREATE TABLE entries(id INTEGER PRIMARY KEY, started INTEGER NOT NULL, source TEXT NOT NULL,
            ticket TEXT NOT NULL, body TEXT NOT NULL, digest TEXT NOT NULL, measured INTEGER NOT NULL,
            maximum INTEGER NOT NULL, deadline INTEGER NOT NULL, ended INTEGER, metrics TEXT, reply TEXT,
            prompt INTEGER, completion INTEGER, status TEXT, overrun INTEGER);
        CREATE TRIGGER frozen BEFORE UPDATE ON entries WHEN old.ended IS NOT NULL BEGIN SELECT RAISE(ABORT,'immutable'); END;
        CREATE TRIGGER retained BEFORE DELETE ON entries BEGIN SELECT RAISE(ABORT,'immutable'); END;")?;
        db.pragma_update(None, "user_version", version)?;
        if version >= 3 {
            db.execute_batch("
            CREATE TABLE sessions(id INTEGER PRIMARY KEY, backend TEXT NOT NULL, started INTEGER NOT NULL, ended INTEGER);
            ALTER TABLE entries ADD COLUMN backend TEXT;
            ALTER TABLE entries ADD COLUMN worker INTEGER;
            ALTER TABLE entries ADD COLUMN session INTEGER;
            CREATE TRIGGER frozen_session BEFORE UPDATE ON sessions WHEN old.ended IS NOT NULL BEGIN SELECT RAISE(ABORT,'immutable'); END;
            CREATE TRIGGER retain_session BEFORE DELETE ON sessions BEGIN SELECT RAISE(ABORT,'immutable'); END;
            CREATE TRIGGER frozen_deployment BEFORE UPDATE ON deployment BEGIN SELECT RAISE(ABORT,'immutable'); END;
            CREATE TRIGGER retain_deployment BEFORE DELETE ON deployment BEGIN SELECT RAISE(ABORT,'immutable'); END;
            CREATE TABLE closure(ended INTEGER PRIMARY KEY);
            CREATE TRIGGER forbid_generation BEFORE INSERT ON entries WHEN EXISTS(SELECT 1 FROM closure) BEGIN SELECT RAISE(ABORT,'series closed'); END;
            CREATE TRIGGER retain_closure BEFORE DELETE ON closure BEGIN SELECT RAISE(ABORT,'immutable'); END;")?;
        }
        if version >= 4 {
            screen::setup(&db)?;
        }
        db.execute("INSERT INTO deployment VALUES (?)", [manifest.to_string()])?;
        drop(db);
        Self::open(path)?.status()
    }
    pub fn open(path: &Path) -> Result<Self> {
        Self::load(path, false)
    }
    pub fn open_for_recovery(path: &Path) -> Result<Self> {
        Self::load(path, true)
    }
    fn load(path: &Path, exclusive: bool) -> Result<Self> {
        let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_WRITE)?;
        db.execute_batch("PRAGMA synchronous=FULL;")?;
        let manifest: String =
            db.query_row("SELECT manifest FROM deployment", [], |row| row.get(0))?;
        let version: i64 = db.pragma_query_value(None, "user_version", |row| row.get(0))?;
        ensure!(matches!(version, 0 | 2..=6), "unknown series");
        if version == 6 {
            ensure!(manifest == swift::PLAN.to_string(), "unknown Swift panel");
        }
        if version == 5 {
            ensure!(
                manifest == inkling::PLAN.to_string(),
                "changed continuation manifest"
            );
        }
        let lock = if version >= 4 && !exclusive {
            let f = File::open(path)?;
            f.try_lock_shared()
                .map_err(|e| eyre::eyre!("ledger recovery busy: {e}"))?;
            f
        } else {
            Store::lock(path)?
        };
        Ok(Self {
            iib: version == 2,
            c0: version >= 3,
            screen: version >= 4,
            budget: version == 5,
            swift: version == 6,
            backend: String::new(),
            session: None,
            db,
            _lock: LedgerLock(lock),
            fingerprint: hash(&manifest),
            manifest: serde_json::from_str(&manifest)?,
        })
    }
    fn limits(&self) -> [u64; 4] {
        if self.swift {
            swift::LIMITS
        } else if self.budget {
            inkling::LIMITS
        } else if self.screen {
            screen::LIMITS
        } else if self.c0 {
            C0_LIMITS
        } else if self.iib {
            II_B_LIMITS
        } else {
            LIMITS
        }
    }
    fn stage_limit(&self, stage: &str) -> u64 {
        if self.swift {
            return swift::stage_limit(stage);
        }
        if self.budget {
            return inkling::STAGES
                .iter()
                .find(|s| s.0 == stage)
                .map_or(0, |s| s.1);
        }
        if self.screen {
            return screen::STAGES
                .iter()
                .find(|s| s.0 == stage)
                .map_or(0, |s| s.1 * 6);
        }
        let stages = if self.c0 { &C0_STAGES } else { &STAGES };
        stages.iter().find(|s| s.0 == stage).map_or(0, |s| s.1)
    }
    pub fn slots(&self) -> usize {
        if self.c0 {
            self.manifest["slots"].as_u64().unwrap_or(0) as usize
        } else {
            SLOTS
        }
    }
    pub fn workers(&self) -> usize {
        if self.c0 {
            self.manifest["workers"].as_u64().unwrap_or(0) as usize
        } else {
            1
        }
    }
    pub fn deadline(&self) -> u64 {
        if self.c0 {
            self.manifest["deadline_ms"].as_u64().unwrap_or(0)
        } else {
            DEADLINE
        }
    }
    pub fn select(&mut self, backend: Option<&str>) -> Result<()> {
        if !self.c0 {
            ensure!(backend.is_none(), "backend selection requires II-C.0");
            return Ok(());
        }
        let key = backend.ok_or_else(|| eyre::eyre!("explicit backend required"))?;
        ensure!(
            self.backend.is_empty() && self.manifest["profiles"][key].is_object(),
            "unknown or changed backend"
        );
        self.manifest = self.manifest["profiles"][key].take();
        self.backend = key.into();
        Ok(())
    }
    fn closed(&self) -> Result<bool> {
        Ok(self
            .db
            .query_row("SELECT EXISTS(SELECT 1 FROM closure)", [], |r| r.get(0))?)
    }
    pub fn seal(&self) -> Result<Value> {
        let tx = self.screen_tx()?;
        ensure!(
            self.c0 && !self.closed()? && self.totals()?.2 == 0 && self.active()? == 0,
            "series unavailable or unsettled"
        );
        let mut end = now();
        if self.screen {
            let start: u64 = self
                .db
                .query_row("SELECT started FROM origin", [], |r| r.get(0))?;
            end = end.max(i64::try_from(start + self.elapsed()?)?);
        }
        self.db.execute("INSERT INTO closure VALUES(?)", [end])?;
        if let Some(t) = tx {
            t.commit()?;
        }
        self.status()
    }
    fn active(&self) -> Result<u64> {
        Ok(self.db.query_row(
            "SELECT count(*) FROM sessions WHERE ended IS NULL",
            [],
            |r| r.get(0),
        )?)
    }
    fn wall_ms(&self) -> Result<u64> {
        if self.screen {
            return self.elapsed();
        }
        let monotonic = self
            .session
            .map_or(0, |(_, s)| s.elapsed().as_millis() as u64);
        Ok(self.db.query_row("SELECT coalesce(sum(CASE WHEN ended IS NULL THEN max(?-started,?,1) ELSE max(ended-started,1) END),0) FROM sessions",params![now(),monotonic],|r|r.get(0))?)
    }
    fn wall_limit(&self) -> u64 {
        if self.swift {
            swift::WALL
        } else if self.budget {
            inkling::WALL
        } else if self.screen {
            screen::WALL
        } else {
            C0_WALL_MS
        }
    }
    fn wall_ready(&self) -> Result<bool> {
        Ok(!self.c0
            || (!self.closed()?
                && self
                    .wall_ms()?
                    .saturating_add(self.deadline() + if self.swift { 120_000 } else { 30_000 })
                    <= self.wall_limit()))
    }
    pub fn begin(&mut self) -> Result<()> {
        if self.screen {
            return self.screen_begin();
        }
        if self.c0 {
            ensure!(
                !self.backend.is_empty()
                    && self.session.is_none()
                    && self.active()? == 0
                    && self.totals()?.2 == 0,
                "active or interrupted calibration. Check service before recovery"
            );
            ensure!(self.wall_ready()?, "active wall limit or closed campaign");
            // Only new v3 invocations. Old ledgers and existing entry rows are untouched.
            // SQLite otherwise reads overflow pages containing the full prompts and SSEs
            // on each scheduler poll to reach the usage fields after them.
            let start = Instant::now();
            let started_ms = now();
            self.db.execute_batch(
                "CREATE INDEX IF NOT EXISTS metering ON entries(
                source,worker,ended,measured,prompt,completion,maximum,deadline,started,overrun
            );",
            )?;
            self.db.execute(
                "INSERT INTO sessions(backend,started) VALUES (?,?)",
                params![self.backend, started_ms],
            )?;
            self.session = Some((self.db.last_insert_rowid(), start));
        }
        Ok(())
    }
    pub fn end(&mut self) -> Result<()> {
        if let Some((id, start)) = self.session {
            ensure!(
                if self.screen {
                    self.pending_here()? == 0
                } else {
                    self.totals()?.2 == 0
                },
                "unsettled provider request, check service"
            );
            ensure!(self.db.execute("UPDATE sessions SET ended=max(?,started+?,started+1) WHERE id=? AND ended IS NULL",params![now(),start.elapsed().as_millis() as u64,id])?==1,"invalid session");
            self.session = None;
        }
        Ok(())
    }
    fn count(&self, stage: &str) -> Result<u64> {
        Ok(self.db.query_row(
            "SELECT count(*) FROM entries WHERE source=?",
            [stage],
            |r| r.get(0),
        )?)
    }
    pub fn port(&self) -> u16 {
        self.manifest["port"].as_u64().unwrap() as u16
    }
    pub fn context(&self) -> u64 {
        self.manifest["slot_tokens"].as_u64().unwrap()
    }
    fn totals(&self) -> Result<([u64; 4], u64, u64)> {
        // Time is cumulative request occupancy (overlapping requests each count).
        // Leave a full deadline on missing end records or uncertain disconnects.
        Ok(self.db.query_row("SELECT count(*),coalesce(sum(max(measured,coalesce(prompt,measured))),0),
            coalesce(sum(coalesce(completion,maximum)),0),
            coalesce(sum(CASE WHEN completion IS NULL THEN deadline ELSE max(ended-started,1) END),0),
            coalesce(sum(overrun),0),count(*)-count(ended) FROM entries",[],|r|
            Ok(([r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?],r.get(4)?,r.get(5)?)))?)
    }
    pub fn check_slots(&self, slots: usize) -> Result<()> {
        let (_, _, pending) = self.totals()?;
        ensure!(
            slots <= self.slots() * self.workers() && pending + slots as u64 <= SLOTS as u64,
            "pending phase slots would block the run. Inspect phase-status and use phase-recover after expiry"
        );
        Ok(())
    }
    /// Called under the exclusive phase lock after checking an idle deployment.
    /// Neither timeout, token nor attempt charges are released.
    pub fn close_expired(&self) -> Result<usize> {
        let at = now();
        if self.screen {
            // Called only with an exclusive recovery handle after this service was checked.
            let tx = self.db.unchecked_transaction()?;
            let pending:u64=tx.query_row("SELECT count(*) FROM entries WHERE backend=? AND ended IS NULL AND started+deadline>?",params![self.backend,at],|r|r.get(0))?;
            ensure!(pending == 0, "unexpired screening grant");
            let count=tx.execute("UPDATE entries SET ended=started+deadline,status='lost',reply='',metrics=?,overrun=0 WHERE ended IS NULL AND backend=?",
                params![json!({"error":"lost before settlement","recovered_ms":at,"sha256":hash("")}).to_string(),self.backend])?;
            tx.execute(
                "UPDATE sessions SET ended=max(?,started+1) WHERE ended IS NULL AND backend=?",
                params![at, self.backend],
            )?;
            tx.commit()?;
            return Ok(count);
        }
        let before = self.totals()?.0;
        let tx = self.db.unchecked_transaction()?;
        let active: i64 = tx.query_row(
            "SELECT count(*) FROM entries WHERE ended IS NULL AND started+deadline>?",
            [at],
            |r| r.get(0),
        )?;
        ensure!(active == 0, "phase request deadline has not expired");
        let count=tx.execute("UPDATE entries SET ended=started+deadline, status='lost', reply='', metrics=?, overrun=0
            WHERE ended IS NULL AND prompt IS NULL AND completion IS NULL", [json!({"error":"lost before settlement","recovered_ms":at,"sha256":hash("")}).to_string()])?;
        ensure!(
            self.totals()?.0 == before,
            "recovery changed the phase debit"
        );
        if self.c0 {
            ensure!(
                tx.query_row(
                    "SELECT count(*) FROM sessions WHERE ended IS NULL AND backend!=?",
                    [&self.backend],
                    |r| r.get::<_, u64>(0)
                )? == 0,
                "wrong backend for recovery"
            );
            tx.execute(
                "UPDATE sessions SET ended=max(?,started+1) WHERE ended IS NULL",
                [at],
            )?;
        }
        tx.commit()?;
        Ok(count)
    }
    /// This early check avoids launching another worker after a hard stop.
    /// The serialized reservation below is still mandatory for concurrent slots.
    pub fn can_admit(&self, stage: &str) -> Result<bool> {
        if !self.iib && !self.c0 {
            return Ok(true);
        }
        let limit = self.stage_limit(stage);
        let cap = if self.swift {
            swift::CAP
        } else {
            inkling::arm(stage).unwrap_or(4096)
        };
        let (used, excess, _) = self.totals()?;
        Ok(excess == 0
            && (!self.screen || self.screen_fit(stage, 1, cap)?)
            && self.count(stage)? < limit
            && used.iter().zip(self.limits()).all(|(n, max)| *n < max)
            && used[3] + self.deadline() <= self.limits()[3]
            && self.wall_ready()?)
    }
    pub fn status(&self) -> Result<Value> {
        let (spent, excess, pending) = self.totals()?;
        let observed: [u64; 3] = self.db.query_row(
            "SELECT count(prompt),coalesce(sum(prompt),0),coalesce(sum(completion),0) FROM entries",
            [],
            |r| Ok([r.get(0)?, r.get(1)?, r.get(2)?]),
        )?;
        let mut status = json!({"manifest_sha256":self.fingerprint,"dimensions":["attempts","input","output","request_ms"],
            "limits":self.limits(),"charged":spent,"observed":observed,"unknown":spent[0]-observed[0],"overspent_attempts":excess,"pending":pending});
        if self.iib {
            status["series"] = json!("II-B");
            for (stage, limit) in STAGES {
                status["stages"][stage] = json!({"used":self.count(stage)?,"cap":limit});
            }
        }
        if self.c0 {
            status["series"] = json!(if self.swift {
                swift::SERIES
            } else if self.budget {
                inkling::SERIES
            } else if self.screen {
                "II-C.0-E"
            } else {
                "II-C.0"
            });
            status["wall_ms"] = json!(self.wall_ms()?);
            status["wall_limit_ms"] = json!(self.wall_limit());
            status["active"] = json!(self.active()?);
            status["closed"] = json!(self.closed()?);
            if self.swift {
                for stage in swift::PLAN["openings"].as_object().unwrap().keys() {
                    status["stages"][stage] =
                        json!({"used":self.count(stage)?,"cap":self.stage_limit(stage)});
                }
                return Ok(status);
            }
            for &(stage, _) in if self.budget {
                inkling::STAGES.as_slice()
            } else if self.screen {
                screen::STAGES.as_slice()
            } else {
                C0_STAGES.as_slice()
            } {
                let limit = self.stage_limit(stage);
                status["stages"][stage] = json!({"used":self.count(stage)?,"cap":limit});
            }
        }
        Ok(status)
    }
    #[cfg(test)]
    fn reserve(
        &self,
        source: &str,
        ticket: &str,
        raw: &str,
        input: u64,
        output: u64,
    ) -> Result<i64> {
        self.reserve_at(source, ticket, raw, input, output, 0)
    }
    pub fn reserve_at(
        &self,
        source: &str,
        ticket: &str,
        raw: &str,
        input: u64,
        output: u64,
        worker: usize,
    ) -> Result<i64> {
        let tx = self.screen_tx()?;
        if self.screen {
            ensure!(
                self.screen_fit(source, input, output)?,
                "screening model or world limit"
            );
        }
        let (spent, excess, pending) = self.totals()?;
        ensure!(
            excess == 0 && pending < SLOTS as u64,
            "phase overrun or no free slots"
        );
        if self.iib || self.c0 {
            let limit = self.stage_limit(source);
            ensure!(
                self.count(source)? < limit,
                "unavailable or exhausted study stage"
            );
            ensure!(
                !spent
                    .iter()
                    .zip(self.limits())
                    .any(|(n, limit)| *n >= limit),
                "phase ceiling reached"
            );
        }
        for ((prev, add), cap) in spent
            .into_iter()
            .zip([1, input, output, self.deadline()])
            .zip(self.limits())
        {
            ensure!(
                add <= cap.saturating_sub(prev) && add > 0,
                "phase admission limit"
            );
        }
        if self.c0 {
            let (session, _) = self
                .session
                .ok_or_else(|| eyre::eyre!("no active campaign invocation"))?;
            let active: usize = if self.screen {
                self.pending_here()? as usize
            } else {
                self.db.query_row(
                    "SELECT count(*) FROM entries WHERE ended IS NULL AND worker=?",
                    [worker],
                    |r| r.get(0),
                )?
            };
            ensure!(
                worker < self.workers() && active < self.slots() && self.wall_ready()?,
                "worker, closure or active wall limit"
            );
            let entry = if self.swift {
                Some(self.swift_entry(source, ticket, raw)?)
            } else if self.budget {
                Some(self.continuation_entry(source, ticket, raw, input)?)
            } else {
                None
            };
            self.db.execute("INSERT INTO entries(id,started,source,ticket,body,digest,measured,maximum,deadline,backend,worker,session) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                params![entry,now(),source,ticket,raw,hash(raw),input,output,self.deadline(),self.backend,worker,session])?;
        } else {
            self.db.execute("INSERT INTO entries(started,source,ticket,body,digest,measured,maximum,deadline) VALUES (?,?,?,?,?,?,?,?)",
            params![now(),source,ticket,raw,hash(raw),input,output,DEADLINE])?;
        }
        if let Some(tx) = tx {
            tx.commit()?;
        }
        Ok(self.db.last_insert_rowid())
    }
    pub fn finish(
        &self,
        id: i64,
        reply: &str,
        metrics: &Value,
        usage: Option<(u64, u64)>,
        status: &str,
    ) -> Result<()> {
        if self.screen {
            let session = self
                .session
                .ok_or_else(|| eyre::eyre!("absent screening owner"))?
                .0;
            ensure!(
                self.db
                    .query_row("SELECT session FROM entries WHERE id=?", [id], |r| r
                        .get::<_, i64>(0))?
                    == session,
                "wrong screening owner"
            );
        }
        let (i, o) = usage.unzip();
        ensure!(
            self.db.execute(
                "UPDATE entries SET ended=?,metrics=?,reply=?,prompt=?,completion=?,status=?,
            overrun=coalesce(? > measured OR ? > maximum OR (? AND ? != measured),0) WHERE id=? AND ended IS NULL",
                params![now(), metrics.to_string(), reply, i, o, status, i, o, self.c0, i, id]
            )? == 1,
            "invalid phase settlement"
        );
        Ok(())
    }
}

impl Drop for Phase {
    fn drop(&mut self) {
        // If SQLite refuses the close or a dispatch is unresolved, the live session
        // remains charged and bars any new session until explicit recovery.
        if let Err(e) = self.end() {
            eprintln!("campaign requires inspection: {e}");
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn separate_stage_and_occupancy_bounds() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let file = dir.path().join("series.sqlite");
        let manifest = json!({"alias":"q","port":1,"slot_tokens":12288,"engine_revision":"a".repeat(40),
            "weights_revision":"b".repeat(40),"template_sha256":"0".repeat(64)});
        Phase::init(&file, manifest, true)?;
        let p = Phase::open(&file)?;
        assert!(p.reserve("unlisted", "q1", "{}", 12, 10).is_err());
        for _ in 0..12 {
            let i = p.reserve("Q7", "q1", "{}", 12, 10)?;
            p.finish(i, "", &Value::Null, None, "lost")?;
        }
        assert!(p.reserve("Q7", "q1", "{}", 12, 10).is_err());
        assert!(p.reserve("Q8", "q1", "{}", 1, 128000).is_err());
        assert!(p.reserve("Q8", "q1", "{}", 2_000_000, 1).is_err());
        for stage in ["Q6", "Q8", "Q9", "Q10", "Q11", "diagnostic"] {
            let n = STAGES.iter().find(|(id, _)| *id == stage).unwrap().1;
            for _ in 0..n {
                if p.status()?["charged"][3] == 14_400_000 {
                    break;
                }
                let i = p.reserve(stage, "q1", "{}", 1, 1)?;
                p.finish(i, "", &Value::Null, None, "lost")?;
            }
        }
        assert_eq!(p.status()?["charged"][0], 192);
        assert!(p.reserve("diagnostic", "q1", "{}", 1, 1).is_err());
        Ok(())
    }

    #[test]
    fn bounds_survive_reopen_and_do_not_refund_lost_responses() -> Result<()> {
        let tmp = tempfile::tempdir()?;
        let path = tmp.path().join("phase.sqlite");
        let m = json!({"alias":"mock","slot_tokens":4096,"port":1234,"engine_revision":"aaaaaaaaaaaa",
            "weights_revision":"000000000000","template_sha256":"ffffffffffff","transport":"loopback"});
        Phase::init(&path, m.clone(), false)?;
        assert!(Phase::init(&path, m, false).is_err());
        let phase = Phase::open(&path)?;
        assert!(Phase::open(&path).is_err());
        assert!(phase.reserve("direct", "x", "{}", 2_000_001, 1).is_err());
        for _ in 0..4 {
            phase.reserve("direct", "x", "{}", 10, 100)?;
        }
        assert!(phase.reserve("direct", "x", "{}", 1, 1).is_err());
        phase.finish(1, "", &Value::Null, Some((10, 2)), "ok")?;
        assert!(
            phase
                .finish(1, "", &Value::Null, Some((10, 2)), "ok")
                .is_err()
        );
        drop(phase);
        let phase = Phase::open(&path)?;
        assert_eq!(phase.status()?["charged"][2], 302);
        assert!(phase.reserve("direct", "x", "{}", 1, 64_000 - 301).is_err());
        for i in 4..128 {
            let id = phase.reserve("institution", "q1", "{}", 10, 3)?;
            assert_eq!(id, i + 1);
            phase.finish(id, "", &Value::Null, None, "failed")?;
        }
        assert!(phase.reserve("direct", "x", "{}", 1, 1).is_err());
        assert_eq!(phase.status()?["charged"][0], 128);
        Ok(())
    }
}

#[cfg(test)]
mod calibration {
    use super::*;
    fn series(dir: &Path) -> Result<Phase> {
        let m: Value = serde_json::from_str(include_str!("../../../deploy/mac/manifest.json"))?;
        let file = dir.join("cap");
        Phase::init_c0(&file, m)?;
        let mut p = Phase::open(&file)?;
        p.select(Some("mac"))?;
        p.begin()?;
        Ok(p)
    }
    #[test]
    fn account_across_profiles_and_seal_once() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("cap");
        let mut p = series(dir.path())?;
        let plan:String=p.db.query_row(
            "EXPLAIN QUERY PLAN SELECT sum(max(measured,coalesce(prompt,measured))),sum(coalesce(completion,maximum)),sum(CASE WHEN completion IS NULL THEN deadline ELSE max(ended-started,1) END),sum(overrun),count(*)-count(ended) FROM entries",[],|r|r.get(3))?;
        assert!(plan.contains("COVERING INDEX metering"), "{plan}");
        for i in 0..4 {
            p.reserve_at("community", "q", "{}", 200_000, 8192, i)?;
        }
        assert!(p.reserve_at("community", "q", "{}", 1, 1, 1).is_err());
        assert!(p.end().is_err());
        for i in 1..=4 {
            p.finish(i, "", &Value::Null, Some((200_000, 14)), "ok")?;
        }
        p.end()?;
        drop(p);
        let mut p = Phase::open(&path)?;
        p.select(Some("rtx"))?;
        p.begin()?;
        assert!(p.reserve("Q6", "unused", "{}", 1, 1).is_err());
        let id = p.reserve("direct", "x", "{}", 10, 128)?;
        p.finish(id, "", &Value::Null, None, "failed")?;
        p.end()?;
        let s = p.seal()?;
        assert_eq!(s["charged"][1], 800_010);
        assert_eq!(s["charged"][2], 184);
        assert!(s["charged"][3].as_u64().unwrap() >= 75_004);
        assert_eq!(s["observed"], json!([4, 800000, 56]));
        assert!(p.begin().is_err());
        assert!(p.seal().is_err());
        Ok(())
    }
    #[test]
    fn cumulative_limits_and_discrepancy_stop() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let p = series(dir.path())?;
        let id = p.reserve("direct", "s", "{}", 2, 1)?;
        assert!(p.reserve("direct", "s", "{}", 2, 1).is_err());
        p.finish(id, "", &Value::Null, Some((2, 1)), "ok")?;
        assert!(p.reserve("direct", "x", "{}", 47_999_999, 2).is_err());
        assert!(p.reserve("direct", "x", "{}", 2, 1_500_000).is_err());
        let id = p.reserve("direct", "s", "{}", 3, 1)?;
        p.finish(id, "", &Value::Null, Some((2, 1)), "ok")?;
        assert!(!p.can_admit("direct")?);
        assert_eq!(p.status()?["overspent_attempts"], 1);
        assert!(p.reserve("calibration", "x", "{}", 1, 1).is_err());
        Ok(())
    }
    #[test]
    fn closed_owner_does_not_depend_on_a_duplicated_handle() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("cap");
        let p = series(dir.path())?;
        // Model the short fork-to-exec interval of an unrelated process in a
        // parallel test. The duplicate is never an owner of the institution.
        let duplicate = p._lock.0.try_clone()?;
        assert!(Phase::open(&path).is_err());
        drop(p);
        let replacement = Phase::open(&path)?;
        drop(duplicate);
        assert!(Phase::open(&path).is_err());
        drop(replacement);
        Ok(())
    }

    #[test]
    fn time_and_loss_are_conservative() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let p = series(dir.path())?;
        let id = p.reserve("direct", "s", "{}", 2, 2)?;
        assert!(p.close_expired().is_err());
        // Simulate an owner dying, then expire the outstanding request.
        drop(p);
        let mut p = Phase::open(&dir.path().join("cap"))?;
        p.select(Some("mac"))?;
        assert!(p.begin().is_err());
        p.db.execute(
            "UPDATE entries SET started=started-deadline-1 WHERE id=?",
            [id],
        )?;
        let charges = p.status()?["charged"].clone();
        assert_eq!(p.close_expired()?, 1);
        assert_eq!(p.status()?["charged"], charges);
        p.begin()?;
        p.db.execute(
            "UPDATE sessions SET started=started-43200000 WHERE ended IS NULL",
            [],
        )?;
        assert!(p.reserve("direct", "s", "{}", 2, 2).is_err());
        assert!(!p.can_admit("community")?);
        Ok(())
    }
}
