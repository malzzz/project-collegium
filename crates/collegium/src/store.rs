//! Single-writer event log. A committed state delta closes each atomic transition.
use crate::state::World;
use eyre::{Result, ensure, eyre};
use rusqlite::{Connection, params};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    cell::Cell,
    fs::{File, OpenOptions},
    path::Path,
    time::{Duration, SystemTime, UNIX_EPOCH},
};

pub fn hash(bytes: impl AsRef<[u8]>) -> String {
    hex::encode(Sha256::digest(bytes))
}
pub fn now() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_millis() as i64
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Event {
    pub seq: i64,
    pub at_ms: i64,
    pub actor: Option<String>,
    pub kind: String,
    pub cause: Option<String>,
    pub data: Value,
    pub previous: String,
    pub hash: String,
}
impl Event {
    pub fn digest(&self) -> Result<String> {
        Ok(hash(serde_json::to_vec(&(
            self.seq,
            self.at_ms,
            &self.actor,
            &self.kind,
            &self.cause,
            &self.data,
            &self.previous,
        ))?))
    }
}
#[derive(Default)]
pub struct Log(pub Vec<Event>);
impl Log {
    pub fn push(&mut self, actor: Option<&str>, kind: &str, cause: Option<&str>, data: Value) {
        self.0.push(Event {
            seq: 0,
            at_ms: now(),
            actor: actor.map(str::to_owned),
            kind: kind.into(),
            cause: cause.map(str::to_owned),
            data,
            previous: String::new(),
            hash: String::new(),
        })
    }
    pub fn system(&mut self, kind: &str, data: Value) {
        self.push(None, kind, None, data)
    }
    pub fn record(&mut self, agent: &str, kind: &str, cause: &str, data: Value) {
        self.push(Some(agent), kind, Some(cause), data)
    }
}
pub struct Store {
    db: Connection,
    writes: Cell<(u64, u64)>,
    delta_us: Cell<u64>,
}
impl Store {
    pub fn create(path: &Path) -> Result<Self> {
        if let Some(parent) = path.parent() {
            std::fs::create_dir_all(parent)?;
        }
        use std::os::unix::fs::OpenOptionsExt;
        OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(path)?;
        let db = Connection::open(path)?;
        db.pragma_update(None, "journal_mode", "WAL")?;
        db.execute_batch(include_str!("../../../migrations/001.sql"))?;
        Self::configure(db)
    }
    pub fn open(path: &Path) -> Result<Self> {
        Self::configure(Connection::open_with_flags(
            path,
            rusqlite::OpenFlags::SQLITE_OPEN_READ_WRITE,
        )?)
    }
    fn configure(db: Connection) -> Result<Self> {
        db.busy_timeout(Duration::from_secs(3))?;
        db.execute_batch("PRAGMA synchronous=FULL;PRAGMA recursive_triggers=ON;")?;
        ensure!(
            db.query_row("PRAGMA user_version", [], |r| r.get::<_, i64>(0))? == 1,
            "unsupported store"
        );
        Ok(Self {
            db,
            writes: Cell::default(),
            delta_us: Cell::default(),
        })
    }
    pub fn lock(path: &Path) -> Result<File> {
        let f = File::open(path)?;
        f.try_lock().map_err(|e| eyre!("writer busy: {e}"))?;
        Ok(f)
    }
    pub fn timing(&self) -> Value {
        let (ops, write_us) = self.writes.get();
        json!({"write_count":ops,"write_us":write_us,"projection_us":self.delta_us.get()})
    }
    pub fn append(&self, log: Log) -> Result<i64> {
        let start = std::time::Instant::now();
        let tx = self.db.unchecked_transaction()?;
        let (mut seq, mut prev): (i64, String) = tx.query_row(
            "SELECT coalesce(max(seq),0),coalesce(hash,'') FROM event",
            [],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )?;
        for mut e in log.0 {
            seq += 1;
            e.seq = seq;
            e.previous = prev;
            e.hash = e.digest()?;
            tx.execute(
                "INSERT INTO event VALUES(?,?,?,?,?,?,?,?)",
                params![
                    seq,
                    e.at_ms,
                    e.actor,
                    e.kind,
                    e.cause,
                    e.data.to_string(),
                    e.previous,
                    e.hash
                ],
            )?;
            prev = e.hash;
        }
        tx.commit()?;
        let (ops, total) = self.writes.get();
        self.writes
            .set((ops + 1, total + start.elapsed().as_micros() as u64));
        Ok(seq)
    }
    pub fn raw(&self, id: &str, kind: &str, cause: &str, data: Value) -> Result<()> {
        let mut log = Log::default();
        log.record(id, kind, cause, data);
        self.append(log)?;
        Ok(())
    }
    pub fn commit(&self, before: &mut Value, w: &World, mut log: Log) -> Result<i64> {
        let start = std::time::Instant::now();
        w.check()?;
        let value = serde_json::to_value(w)?;
        let patch = json_patch::diff(before, &value);
        log.system(
            "state.commit",
            json!({"round":w.round,"quiescent":w.pending.is_empty(),"patch":patch,
            "digest":hash(serde_json::to_vec(&value)?)}),
        );
        self.delta_us
            .set(self.delta_us.get() + start.elapsed().as_micros() as u64);
        let seq = self.append(log)?;
        *before = value;
        Ok(seq)
    }
    pub fn events(&self, through: Option<i64>) -> Result<Vec<Event>> {
        let mut q = self
            .db
            .prepare("SELECT * FROM event WHERE seq<=? ORDER BY seq")?;
        let mut rows = q.query([through.unwrap_or(i64::MAX)])?;
        let mut events = Vec::new();
        let mut previous = String::new();
        while let Some(r) = rows.next()? {
            let e = Event {
                seq: r.get(0)?,
                at_ms: r.get(1)?,
                actor: r.get(2)?,
                kind: r.get(3)?,
                cause: r.get(4)?,
                data: serde_json::from_str(&r.get::<_, String>(5)?)?,
                previous: r.get(6)?,
                hash: r.get(7)?,
            };
            ensure!(
                e.seq == events.len() as i64 + 1 && e.previous == previous && e.digest()? == e.hash,
                "broken event chain at {}",
                e.seq
            );
            previous = e.hash.clone();
            events.push(e);
        }
        Ok(events)
    }
    pub fn replay(&self, through: Option<i64>) -> Result<World> {
        let events = self.events(through)?;
        if let Some(n) = through {
            ensure!(
                events
                    .last()
                    .is_some_and(|e| e.seq == n && e.kind == "state.commit"),
                "select a committed boundary"
            );
        }
        Self::project(&events)
    }
    pub fn project(events: &[Event]) -> Result<World> {
        let mut state = Value::Null;
        for e in events.iter().filter(|e| e.kind == "state.commit") {
            let patch: json_patch::Patch = serde_json::from_value(e.data["patch"].clone())?;
            json_patch::patch(&mut state, &patch)?;
            ensure!(
                e.data["digest"] == hash(serde_json::to_vec(&state)?),
                "projection mismatch at {}",
                e.seq
            );
        }
        let w: World = serde_json::from_value(state)?;
        w.check()?;
        Ok(w)
    }
    pub fn signal(&self, action: &str, id: Option<&str>) -> Result<i64> {
        self.db.execute(
            "INSERT INTO control(action,agent) VALUES(?,?)",
            params![action, id],
        )?;
        Ok(self.db.last_insert_rowid())
    }
    pub fn controls(&self, after: i64) -> Result<Vec<(i64, String, Option<String>)>> {
        Ok(self
            .db
            .prepare("SELECT id, action, agent FROM control WHERE id>? ORDER BY id")?
            .query_map([after], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))?
            .collect::<rusqlite::Result<Vec<_>>>()?)
    }
}
