//! The scheduler grants one request. The trusted broker sees the serialized body,
//! persists it before dispatch and never gives the worker a socket or credential.
use crate::{
    config::Model,
    fixture,
    state::Ticket,
    store::{Store, hash},
};
use eyre::{Result, WrapErr, bail, ensure, eyre};
use futures::StreamExt;
use serde_json::{Value, json};
use std::{
    path::{Path, PathBuf},
    process::Stdio,
    time::{Duration, Instant},
};
use tokio::{
    io::{AsyncBufReadExt, AsyncWriteExt, BufReader},
    process::Command,
};

pub struct Job<'a> {
    pub ticket: &'a Ticket,
    pub halt: &'a std::cell::Cell<bool>,
    pub model: &'a Model,
    pub input: Value,
    pub timeout_ms: u64,
    pub max_tools: usize,
}
#[derive(Debug, Default)]
pub struct Outcome {
    pub sent: bool,
    pub storage_failure: bool,
    pub usage: Option<(u64, u64)>,
    pub result: Option<Value>,
    pub intents: Vec<Value>,
    pub error: Option<String>,
    pub elapsed_ms: u64,
}
pub trait Runtime {
    async fn execute(&self, db: &Store, job: Job<'_>) -> Outcome;
}

pub struct Pi {
    root: PathBuf,
    node: PathBuf,
    client: reqwest::Client,
    pub allow_loopback: bool,
}
impl Pi {
    pub fn new(root: &Path, allow_loopback: bool) -> Result<Self> {
        let root = root.canonicalize()?;
        ensure!(
            root.join("dist/worker.js").is_file(),
            "run npm ci --ignore-scripts && npm run build"
        );
        let node = std::env::split_paths(&std::env::var_os("PATH").unwrap_or_default())
            .map(|p| p.join("node"))
            .find(|p| p.is_file())
            .ok_or_else(|| eyre!("node missing"))?
            .canonicalize()?;
        let client = reqwest::Client::builder()
            .no_proxy()
            .redirect(reqwest::redirect::Policy::none())
            .retry(reqwest::retry::never())
            .build()?;
        Ok(Self {
            node,
            root,
            client,
            allow_loopback,
        })
    }
    pub fn sandbox(&self) -> Command {
        let mut cmd = Command::new("/usr/bin/bwrap");
        cmd.env_clear()
            .args([
                "--unshare-all",
                "--die-with-parent",
                "--new-session",
                "--clearenv",
                "--setenv",
                "HOME",
                "/tmp",
                "--setenv",
                "PI_OFFLINE",
                "1",
                "--setenv",
                "PI_CODING_AGENT_DIR",
                "/tmp/pi",
                "--ro-bind",
                "/usr/lib",
                "/usr/lib",
                "--symlink",
                "usr/lib",
                "/lib",
                "--symlink",
                "usr/lib64",
                "/lib64",
                "--ro-bind",
                "/usr/lib64",
                "/usr/lib64",
                "--ro-bind",
            ])
            .arg(&self.node)
            .args(["/node", "--ro-bind"])
            .arg(self.root.join("node_modules"))
            .args(["/app/node_modules", "--ro-bind"])
            .arg(self.root.join("dist/worker.js"))
            .args([
                "/app/worker.mjs",
                "--tmpfs",
                "/tmp",
                "--dev",
                "/dev",
                "--proc",
                "/proc",
                "--dir",
                "/work",
                "--chdir",
                "/work",
                "--",
                "/node",
                "--max-old-space-size=384",
            ])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .kill_on_drop(true);
        cmd
    }
    async fn provider(&self, port: u16, raw: &str) -> Result<String> {
        ensure!(self.allow_loopback, "loopback not authorized");
        let response = self
            .client
            .post(format!("http://127.0.0.1:{port}/v1/chat/completions"))
            .header("Content-Type", "application/json")
            .body(raw.to_owned())
            .send()
            .await?;
        ensure!(
            response.status().is_success(),
            "provider HTTP {}",
            response.status()
        );
        let mut stream = response.bytes_stream();
        let mut bytes = vec![];
        while let Some(chunk) = stream.next().await {
            bytes.extend_from_slice(&chunk?);
            ensure!(bytes.len() <= 8 * 1024 * 1024, "oversize provider response");
        }
        let body = String::from_utf8(bytes)?;
        ensure!(
            body.lines().any(|l| l.trim() == "data: [DONE]"),
            "truncated provider stream"
        );
        Ok(body)
    }
    async fn request(
        &self,
        db: &Store,
        job: &Job<'_>,
        raw: &str,
        out: &mut Outcome,
    ) -> Result<String> {
        let t = job.ticket;
        ensure!(!out.sent, "duplicate inference");
        ensure!(!job.halt.get(), "dispatch revoked after overrun");
        let body: Value = serde_json::from_str(raw)?;
        let estimate = (raw.len() as u64).div_ceil(4);
        ensure!(
            body["model"] == job.model.id
                && body["stream"] == true
                && body["max_tokens"] == job.model.output
                && estimate <= job.model.input,
            "request outside grant (estimated input {estimate})"
        );
        let names: std::collections::BTreeSet<_> = body["tools"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|v| v["function"]["name"].as_str())
            .collect();
        let expected = job.input["tools"]
            .as_array()
            .unwrap()
            .iter()
            .map(Value::as_str)
            .collect();
        ensure!(names == expected, "provider tool set differs from grant");
        let messages = body["messages"]
            .as_array()
            .ok_or_else(|| eyre!("missing messages"))?;
        let injections = job.input["injections"].as_array().unwrap();
        ensure!(
            injections.len() <= messages.len()
                && injections
                    .iter()
                    .rev()
                    .zip(messages.iter().rev())
                    .all(|(x, m)| m["role"] == "user" && m["content"] == *x),
            "injection drift"
        );
        db.raw(
            &t.actor,
            "provider.dispatch",
            &t.id,
            json!({"body":raw,"sha256":hash(raw),"estimated_input":estimate}),
        )?;
        out.sent = true;
        let sse = match job.model.loopback_port {
            None => fixture::reply(&body, estimate)?,
            Some(port) => self.provider(port, raw).await?,
        };
        out.usage = usage(&sse);
        if out
            .usage
            .is_some_and(|(input, output)| input + output > t.cap)
        {
            job.halt.set(true);
        }
        let mut log = crate::store::Log::default();
        log.record(
            &t.actor,
            "provider.response",
            &t.id,
            json!({"usage":out.usage,"sha256":hash(&sse)}),
        );
        for (i, id) in t.selected.iter().enumerate() {
            log.record(
                &t.actor,
                "message.exposed",
                &t.id,
                json!({"id":id,"rendered":injections[i],
                "position":messages.len()-injections.len()+i,"request_sha256":hash(raw)}),
            );
        }
        for (i, rendered) in t.retrieved.iter().enumerate() {
            log.record(
                &t.actor,
                "memory.exposed",
                &t.id,
                json!({"rendered":rendered,
                "position":messages.len()-t.retrieved.len()+i,"request_sha256":hash(raw)}),
            );
        }
        db.append(log)?;
        Ok(sse)
    }
    async fn invoke(&self, db: &Store, job: &Job<'_>, out: &mut Outcome) -> Result<Value> {
        let t = job.ticket;
        let mut child = self
            .sandbox()
            .arg("/app/worker.mjs")
            .spawn()
            .wrap_err("spawn isolated Pi")?;
        db.raw(&t.actor, "worker.started", &t.id, json!({"pid":child.id()}))?;
        let mut stdin = child.stdin.take().unwrap();
        let mut stdout = BufReader::new(child.stdout.take().unwrap()).lines();
        stdin
            .write_all(format!("{}\n", job.input).as_bytes())
            .await?;
        while let Some(line) = stdout.next_line().await? {
            let msg: Value = serde_json::from_str(&line).wrap_err("worker protocol")?;
            match msg["kind"].as_str().unwrap_or_default() {
                "request" => {
                    let sse = self
                        .request(db, job, msg["body"].as_str().unwrap_or_default(), out)
                        .await?;
                    stdin
                        .write_all(format!("{}\n", json!({"sse":sse})).as_bytes())
                        .await?;
                }
                "tool" => {
                    ensure!(
                        out.sent && out.intents.len() < job.max_tools,
                        "tool grant exceeded"
                    );
                    db.raw(&t.actor, "tool.staged", &t.id, msg["intent"].clone())?;
                    out.intents.push(msg["intent"].clone());
                }
                "complete" => {
                    ensure!(
                        out.sent && msg["count"] == out.intents.len() && msg["entries"].is_array(),
                        "incomplete turn"
                    );
                    ensure!(child.wait().await?.success(), "worker failed on exit");
                    return Ok(msg);
                }
                "failure" => bail!("worker: {}", msg["message"]),
                _ => bail!("unexpected worker frame"),
            }
        }
        bail!("worker lost before completion")
    }
}
fn usage(sse: &str) -> Option<(u64, u64)> {
    sse.lines()
        .rev()
        .filter_map(|l| serde_json::from_str::<Value>(l.strip_prefix("data:")?).ok())
        .find_map(|v| {
            let u = &v["usage"];
            let pair = (
                u["prompt_tokens"].as_u64()?,
                u["completion_tokens"].as_u64()?,
            );
            (pair.0 > 0 && pair.0 <= 1_000_000_000 && pair.1 <= 1_000_000_000).then_some(pair)
        })
}
impl Runtime for Pi {
    async fn execute(&self, db: &Store, job: Job<'_>) -> Outcome {
        let start = Instant::now();
        let mut out = Outcome::default();
        match tokio::time::timeout(
            Duration::from_millis(job.timeout_ms),
            self.invoke(db, &job, &mut out),
        )
        .await
        {
            Ok(Ok(msg)) => out.result = Some(msg),
            Ok(Err(e)) => {
                out.storage_failure = e.downcast_ref::<rusqlite::Error>().is_some();
                out.error = Some(format!("{e:#}"));
            }
            Err(_) => out.error = Some("worker deadline exceeded".into()),
        }
        out.elapsed_ms = start.elapsed().as_millis() as u64;
        if !out.storage_failure
            && let Err(e) = db.raw(
                &job.ticket.actor,
                "worker.finished",
                &job.ticket.id,
                json!({"elapsed_ms":out.elapsed_ms,"ok":out.result.is_some()}),
            )
        {
            out.error = Some(e.to_string());
            out.storage_failure = true;
        }
        out
    }
}
