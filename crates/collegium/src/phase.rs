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
};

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

pub struct Phase {
    db: Connection,
    _lock: File,
    pub manifest: Value,
    pub fingerprint: String,
    pub iib: bool,
}

impl Phase {
    pub fn init(path: &Path, manifest: Value, iib: bool) -> Result<Value> {
        ensure!(
            manifest["alias"].is_string()
                && manifest["port"]
                    .as_u64()
                    .is_some_and(|x| (1..=65535).contains(&x))
                && manifest["slot_tokens"]
                    .as_u64()
                    .is_some_and(|x| (256..=1_000_000).contains(&x))
                && ["engine_revision", "weights_revision", "template_sha256"]
                    .iter()
                    .all(|k| {
                        manifest[k].as_str().is_some_and(|s| {
                            s.len() >= 12 && s.bytes().all(|b| b.is_ascii_hexdigit())
                        })
                    }),
            "invalid model manifest"
        );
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
        if iib {
            db.execute_batch("PRAGMA user_version=2;")?;
        }
        db.execute("INSERT INTO deployment VALUES (?)", [manifest.to_string()])?;
        drop(db);
        Self::open(path)?.status()
    }
    pub fn open(path: &Path) -> Result<Self> {
        let lock = Store::lock(path)?;
        let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_WRITE)?;
        db.execute_batch("PRAGMA synchronous=FULL;")?;
        let manifest: String =
            db.query_row("SELECT manifest FROM deployment", [], |row| row.get(0))?;
        let version: i64 = db.pragma_query_value(None, "user_version", |row| row.get(0))?;
        ensure!(version == 0 || version == 2, "unknown series");
        Ok(Self {
            iib: version == 2,
            db,
            _lock: lock,
            fingerprint: hash(&manifest),
            manifest: serde_json::from_str(&manifest)?,
        })
    }
    fn limits(&self) -> [u64; 4] {
        if self.iib { II_B_LIMITS } else { LIMITS }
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
            pending + slots as u64 <= SLOTS as u64,
            "pending phase slots would block the run. Inspect phase-status and use phase-recover after expiry"
        );
        Ok(())
    }
    /// Called under the exclusive phase lock after checking an idle deployment.
    /// Neither timeout, token nor attempt charges are released.
    pub fn close_expired(&self) -> Result<usize> {
        let at = now();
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
        tx.commit()?;
        Ok(count)
    }
    /// This early check avoids launching another worker after a hard stop.
    /// The serialized reservation below is still mandatory for concurrent slots.
    pub fn can_admit(&self, stage: &str) -> Result<bool> {
        if !self.iib {
            return Ok(true);
        }
        let limit = STAGES.iter().find(|s| s.0 == stage).map_or(0, |s| s.1);
        let (used, excess, _) = self.totals()?;
        Ok(excess == 0
            && self.count(stage)? < limit
            && used.iter().zip(self.limits()).all(|(n, max)| *n < max)
            && used[3] + DEADLINE <= self.limits()[3])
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
        Ok(status)
    }
    pub fn reserve(
        &self,
        source: &str,
        ticket: &str,
        raw: &str,
        input: u64,
        output: u64,
    ) -> Result<i64> {
        let (spent, excess, pending) = self.totals()?;
        ensure!(
            excess == 0 && pending < SLOTS as u64,
            "phase overrun or no free slots"
        );
        if self.iib {
            let limit = STAGES.iter().find(|s| s.0 == source).map_or(0, |s| s.1);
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
            .zip([1, input, output, DEADLINE])
            .zip(self.limits())
        {
            ensure!(
                add <= cap.saturating_sub(prev) && add > 0,
                "phase admission limit"
            );
        }
        self.db.execute("INSERT INTO entries(started,source,ticket,body,digest,measured,maximum,deadline) VALUES (?,?,?,?,?,?,?,?)",
            params![now(),source,ticket,raw,hash(raw),input,output,DEADLINE])?;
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
        let (i, o) = usage.unzip();
        ensure!(
            self.db.execute(
                "UPDATE entries SET ended=?,metrics=?,reply=?,prompt=?,completion=?,status=?,
            overrun=coalesce(? > measured OR ? > maximum,0) WHERE id=? AND ended IS NULL",
                params![now(), metrics.to_string(), reply, i, o, status, i, o, id]
            )? == 1,
            "invalid phase settlement"
        );
        Ok(())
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
