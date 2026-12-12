//! Memory records are immutable, scoped and independently switchable. The
//! authorization check happens before ranking. No global store is required.
use crate::{
    communication::{can_read, linked},
    state::{Ticket, World},
    store::{Log, hash},
};
use eyre::{Result, ensure, eyre};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Record {
    pub id: String,
    pub owner: String,
    pub scope: String,
    pub text: String,
    pub round: u32,
    pub sources: Vec<String>,
}
impl Record {
    pub fn render(&self) -> String {
        json!({"memory":self.id,"scope":self.scope,"author":self.owner,"text":self.text})
            .to_string()
    }
}

pub trait PersistentMemory {
    fn store(
        &self,
        w: &mut World,
        t: &Ticket,
        scope: &str,
        text: &str,
        log: &mut Log,
    ) -> Result<Value>;
    fn retrieve<'a>(
        &self,
        w: &'a World,
        reader: &str,
        scope: Option<&str>,
        query: &str,
    ) -> Vec<&'a Record>;
}
pub trait ContextRetrieval {
    fn select(&self, eligible: Vec<&Record>, limit: usize) -> Vec<String>;
}
pub trait Consolidator {
    fn consolidate(&self, w: &mut World, log: &mut Log) -> Result<usize>;
}
pub trait ArtifactRetrieval {
    fn retrieve(&self, w: &World, reader: &str, key: &str) -> Result<Value>;
}

pub struct Scoped;
pub struct Recent;
pub struct Extractive;
pub struct Workspace;

fn permitted(w: &World, id: &str, scope: &str, write: bool) -> bool {
    let policy = &w.config.memory;
    let list = if write {
        &policy.writers
    } else {
        &policy.readers
    };
    list.as_ref().is_none_or(|xs| xs.iter().any(|x| x == id))
        && policy.scopes.iter().any(|s| s == scope)
        && (scope != "group" || w.config.member(id).group.is_some())
}
impl PersistentMemory for Scoped {
    fn store(
        &self,
        w: &mut World,
        t: &Ticket,
        scope: &str,
        text: &str,
        log: &mut Log,
    ) -> Result<Value> {
        ensure!(permitted(w, &t.actor, scope, true), "memory write disabled");
        let record = Record {
            id: format!("mem{}", w.memories.len() + 1),
            owner: t.actor.clone(),
            scope: scope.into(),
            text: text.into(),
            round: w.round,
            sources: vec![],
        };
        log.record(&t.actor, "memory.written", &t.id, json!(record));
        let result = json!({"id":record.id});
        w.memories.push(record);
        Ok(result)
    }
    fn retrieve<'a>(
        &self,
        w: &'a World,
        reader: &str,
        scope: Option<&str>,
        query: &str,
    ) -> Vec<&'a Record> {
        let query = query.to_lowercase();
        w.memories
            .iter()
            .rev()
            .filter(|r| {
                if !permitted(w, reader, &r.scope, false) || scope.is_some_and(|s| r.scope != s) {
                    return false;
                }
                if r.owner != reader {
                    if !linked(&w.config, &r.owner, reader)
                        || r.scope == "personal"
                        || r.round >= w.round
                    {
                        return false;
                    }
                    if r.scope == "group"
                        && w.config.member(&r.owner).group != w.config.member(reader).group
                    {
                        return false;
                    }
                }
                r.text.to_lowercase().contains(&query)
            })
            .collect()
    }
}
impl ContextRetrieval for Recent {
    fn select(&self, eligible: Vec<&Record>, limit: usize) -> Vec<String> {
        eligible
            .into_iter()
            .take(limit)
            .map(|r| r.render())
            .collect()
    }
}
pub fn context(
    w: &World,
    id: &str,
    backend: &dyn PersistentMemory,
    selector: &dyn ContextRetrieval,
) -> Vec<String> {
    let limit = match crate::calibration::get(&w.config).map(|c| c.history) {
        Some(crate::calibration::History::M4) | None => w.config.memory.context,
        Some(_) => 0,
    };
    if limit == 0 {
        return vec![];
    }
    selector.select(backend.retrieve(w, id, None, ""), limit)
}
impl Consolidator for Extractive {
    fn consolidate(&self, w: &mut World, log: &mut Log) -> Result<usize> {
        ensure!(
            w.config.memory.consolidate,
            "offline consolidation disabled"
        );
        let mut count = 0;
        for owner in w.agents.keys() {
            if !permitted(w, owner, "personal", true) || !permitted(w, owner, "personal", false) {
                continue;
            }
            let original = w
                .memories
                .iter()
                .rev()
                .filter(|r| r.owner == *owner && r.scope == "personal");
            let records: Vec<_> = original
                .take_while(|r| r.sources.is_empty())
                .take(8)
                .collect();
            if records.len() < 2 {
                continue;
            }
            let sources = records.iter().map(|r| r.id.clone()).collect();
            let text = records
                .iter()
                .take(8)
                .map(|r| r.text.chars().take(140).collect::<String>())
                .collect::<Vec<_>>()
                .join("\n");
            let record = Record {
                id: format!("mem{}", w.memories.len() + 1),
                owner: owner.clone(),
                scope: "personal".into(),
                text,
                round: w.round,
                sources,
            };
            log.push(
                Some(owner),
                "memory.consolidated",
                None,
                json!({"record":record,"model_tokens":0}),
            );
            w.memories.push(record);
            count += 1;
        }
        Ok(count)
    }
}

impl ArtifactRetrieval for Workspace {
    fn retrieve(&self, w: &World, id: &str, key: &str) -> Result<Value> {
        ensure!(can_read(w, id, key), "artifact unavailable");
        let record = w
            .artifacts
            .get(key)
            .or_else(|| w.claims.get(key))
            .ok_or_else(|| eyre!("artifact unavailable"))?;
        // References convey the evidence, never the owner's private workspace.
        Ok(json!({"id":key,"content":record["content"],"hash":record["hash"]}))
    }
}
pub fn archive(
    w: &mut World,
    t: &Ticket,
    name: &str,
    content: Value,
    log: &mut Log,
) -> Result<String> {
    let digest = hash(serde_json::to_vec(&content)?);
    let key = format!(
        "art-{}",
        &hash(serde_json::to_vec(&(&t.id, &t.actor, name, &digest))?)[..24]
    );
    ensure!(!w.config.initial.contains_key(&key), "reserved artifact id");
    if !w.artifacts.contains_key(&key) {
        let record =
            json!({"content":content,"hash":digest,"owner":t.actor,"ticket":t.id,"name":name});
        log.record(
            &t.actor,
            "artifact.created",
            &t.id,
            json!({"id":key,"artifact":record}),
        );
        w.artifacts.insert(key.clone(), record);
    }
    Ok(key)
}
pub fn index(w: &World, id: &str) -> Vec<Value> {
    w.artifacts
        .iter()
        .filter(|(_, v)| v["owner"].is_null() || v["owner"] == id)
        .rev()
        .take(16)
        .map(|(k, v)| json!({"id":k,"name":v["name"]}))
        .collect()
}
pub fn apply(w: &mut World, t: &Ticket, name: &str, args: &Value, log: &mut Log) -> Result<Value> {
    let id = &t.actor;
    let scope = args["scope"].as_str();
    let text = args["text"].as_str().unwrap_or_default();
    match name {
        "remember" => Scoped.store(w, t, scope.unwrap_or_default(), text, log),
        "recall" => {
            ensure!(
                !crate::calibration::get(&w.config)
                    .is_some_and(|c| c.history == crate::calibration::History::M5),
                "context retrieval disabled"
            );
            let records = Scoped.retrieve(w, id, scope, args["query"].as_str().unwrap_or_default());
            let result = json!(records.into_iter().take(8).collect::<Vec<_>>());
            log.record(
                id,
                "memory.retrieved",
                &t.id,
                json!({"via":"tool","query":args,"result":result}),
            );
            Ok(result)
        }
        "archive" => Ok(
            json!({"id":archive(w,t,args["name"].as_str().unwrap_or_default(),json!(text),log)?}),
        ),
        "retrieve" => {
            let result = Workspace.retrieve(w, id, args["id"].as_str().unwrap_or_default())?;
            log.record(id, "artifact.retrieved", &t.id, result.clone());
            Ok(result)
        }
        _ => Err(eyre!("unknown memory tool")),
    }
}
