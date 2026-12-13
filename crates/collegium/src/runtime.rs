//! The scheduler grants one request. The trusted broker sees the serialized body,
//! persists it before dispatch and never gives the worker a socket or credential.
use crate::{
    config::Model,
    fixture,
    phase::Phase,
    provider,
    state::Ticket,
    store::{Store, hash},
};
use eyre::{Result, WrapErr, bail, ensure, eyre};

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
    pub price: Option<crate::calibration::Sender>,
    pub worker: usize,
    pub ticket: &'a Ticket,
    pub halt: &'a std::cell::Cell<bool>,
    pub model: Model,
    pub input: Value,
    pub prepare_us: u64,
    pub timeout_ms: u64,
    pub max_tools: usize,
}
#[derive(Debug, Default)]
pub struct Outcome {
    pub sent: bool,
    pub series_limit: bool,
    pub length: bool,
    pub mismatch: bool,
    pub storage_failure: bool,
    pub usage: Option<(u64, u64)>,
    pub result: Option<Value>,
    pub intents: Vec<Value>,
    pub error: Option<String>,
    pub elapsed_ms: u64,
}
pub trait Runtime {
    fn can_admit(&self) -> Result<bool> {
        Ok(true)
    }
    async fn execute(&self, db: &Store, job: Job<'_>) -> Outcome;
}

pub struct Pi {
    root: PathBuf,
    node: PathBuf,
    clients: std::collections::BTreeMap<usize, reqwest::Client>,
    pub allow_loopback: bool,
    phase: Option<Phase>,
    stage: String,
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
        let client = provider::client(None)?;
        Ok(Self {
            node,
            root,
            clients: [(0, client)].into(),
            allow_loopback,
            phase: None,
            stage: "institution".to_string(),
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
    /// Render the first fetch in a disposable SDK session. The socket gate
    /// remains closed and no result or provisional state is ever committed.
    pub async fn preview(&self, input: Value) -> Result<String> {
        ensure!(!self.allow_loopback, "preview requires offline runtime");
        let mut child = self.sandbox().arg("/app/worker.mjs").spawn()?;
        let mut stdin = child.stdin.take().unwrap();
        stdin.write_all(format!("{}\n", input).as_bytes()).await?;
        let mut reader = BufReader::new(child.stdout.take().unwrap()).lines();
        let line = reader
            .next_line()
            .await?
            .ok_or_else(|| eyre!("preview worker lost"))?;
        let _ = child.kill().await;
        let frame: Value = serde_json::from_str(&line)?;
        ensure!(frame["kind"] == "request", "worker did not render");
        Ok(frame["body"]
            .as_str()
            .ok_or_else(|| eyre!("missing body"))?
            .to_owned())
    }
    pub async fn bind_phase(&mut self, mut p: Phase, config: &crate::config::Config) -> Result<()> {
        ensure!(self.allow_loopback, "loopback disabled");
        let calibration = crate::calibration::get(config);
        ensure!(
            p.c0 == calibration.is_some() && (p.iib || p.c0) == config.study.is_some(),
            "study and phase series mismatch"
        );
        p.select(calibration.map(|c| c.backend.as_str()))?;
        if let Some(c) = calibration {
            ensure!(
                config.limits.timeout_ms <= p.deadline(),
                "worker deadline exceeds reservation"
            );
            let mut per_worker = std::collections::BTreeMap::new();
            for &worker in c.workers.values() {
                let count = per_worker.entry(worker).or_insert(0usize);
                *count += 1;
                ensure!(
                    worker < p.workers() && (*count).min(config.limits.parallelism) <= p.slots(),
                    "worker capacity exceeded"
                );
            }
        }
        for m in config.models.values().filter(|m| m.loopback_port.is_some()) {
            let opts = m
                .llama
                .as_ref()
                .ok_or_else(|| eyre!("unmeasured profile in live run"))?;
            ensure!(
                opts.manifest_sha256 == p.fingerprint
                    && m.loopback_port == Some(p.port())
                    && m.id == p.manifest["alias"]
                    && m.cap() <= p.context(),
                "model does not match pinned deployment"
            );
        }

        if let Some(study) = &config.study {
            self.stage = study.stage.clone();
            for member in &config.population {
                let m = config.model(&member.id);
                ensure!(
                    m.input + study.allowances.ceiling(m.output) <= p.context(),
                    "study capacity exceeds slot"
                );
            }
        }
        p.check_slots(config.limits.parallelism)?;
        p.begin()?;
        self.clients.clear();
        for member in &config.population {
            let worker = calibration.map_or(0, |c| c.workers[&member.id]);
            if let std::collections::btree_map::Entry::Vacant(slot) = self.clients.entry(worker) {
                let client = provider::client_at(Some(&p), worker)?;
                provider::identify(&client, &p).await?;
                slot.insert(client);
            }
        }
        self.phase = Some(p);
        Ok(())
    }
    async fn request(
        &self,
        db: &Store,
        job: &Job<'_>,
        raw: &str,
        out: &mut Outcome,
    ) -> Result<String> {
        let t = job.ticket;
        let client = self
            .clients
            .get(&job.worker)
            .ok_or_else(|| eyre!("unknown provider worker"))?;
        let mut grant = t.cap;
        let mut input_cap = job.model.input;
        ensure!(!out.sent, "duplicate inference");
        ensure!(!job.halt.get(), "dispatch revoked after overrun");
        let body: Value = serde_json::from_str(raw)?;
        let estimate = (raw.len() as u64).div_ceil(4);
        ensure!(
            body["model"] == job.model.id
                && body["stream"] == true
                && body["max_tokens"] == job.model.output
                && (job.model.llama.is_some() || estimate <= job.model.input),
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
        if let Some(c) = job.input.get("projection") {
            crate::calibration::check_interface(&job.input, &body)?;
            let validated = crate::calibration::validate_wire(&job.input, messages)?;
            db.raw(&t.actor,"context.projected",&t.id,json!({"history":c["history"],"from_turn":c["start"],"retained":c["past"].as_array().unwrap().len(),"worker":job.worker,
            "validated":validated,"sha256":hash(raw)}))?;
        }
        let prep = Instant::now();
        let mut measured = None;
        let mut entry = None;
        if let Some(q) = &job.model.llama {
            let p = self
                .phase
                .as_ref()
                .ok_or_else(|| eyre!("missing phase grant"))?;
            let opts = &body["chat_template_kwargs"];
            ensure!(
                body["temperature"] == job.model.temperature
                    && body["stream_options"]["include_usage"] == true
                    && body["top_p"] == q.top_p
                    && body["presence_penalty"] == q.presence_penalty
                    && body["top_k"] == q.top_k
                    && body["seed"] == q.seed
                    && body["min_p"] == 0
                    && body["repeat_penalty"] == 1
                    && body["cache_prompt"] == !q.disable_cache
                    && body["reasoning_effort"].is_null()
                    && if q.inkling {
                        p.screen
                            && (p.backend == "inkling" || p.swift)
                            && body.get("reasoning_budget_tokens").is_none()
                            && *opts == json!({"reasoning_effort":q.effort})
                    } else {
                        body["reasoning_budget_tokens"] == q.thinking_tokens
                            && opts["reasoning_effort"] == q.effort
                            && opts["preserve_thinking"] == q.preserve_thinking
                            && opts["enable_thinking"] == (q.effort != "off")
                    }
                    && body.as_object().unwrap().keys().all(|k| matches!(
                        k.as_str(),
                        "model"
                            | "messages"
                            | "tools"
                            | "tool_choice"
                            | "parallel_tool_calls"
                            | "stream"
                            | "stream_options"
                            | "max_tokens"
                            | "temperature"
                            | "top_p"
                            | "top_k"
                            | "min_p"
                            | "presence_penalty"
                            | "repeat_penalty"
                            | "seed"
                            | "reasoning_budget_tokens"
                            | "chat_template_kwargs"
                            | "cache_prompt"
                            | "store"
                    )),
                "sampling outside grant"
            );
            let count = provider::measure(client, p.port(), raw).await?;
            measured = Some(count);
            db.raw(
                &t.actor,
                "provider.measured",
                &t.id,
                json!({"input":count,"maximum":job.model.input,
                "sha256":hash(raw),"estimated":estimate,"elapsed_us":provider::micros(prep)}),
            )?;
            ensure!(
                count <= job.model.input && count + job.model.output <= p.context(),
                "measured input outside grant"
            );
            if p.c0 {
                let (answer, approved) = tokio::sync::oneshot::channel();
                job.price
                    .as_ref()
                    .ok_or_else(|| eyre!("price authority unavailable"))?
                    .send(crate::calibration::Price {
                        ticket: t.id.clone(),
                        count,
                        digest: hash(raw),
                        answer,
                    })
                    .map_err(|_| eyre!("unavailable owner"))?;
                ensure!(approved.await?, "measured reservation denied");
                input_cap = count;
                grant = count + job.model.output;
            }
            ensure!(!job.halt.get(), "dispatch revoked");
            match p.reserve_at(&self.stage, &t.id, raw, count, job.model.output, job.worker) {
                Ok(key) => entry = Some(key),
                Err(err) if (p.iib || p.c0) && err.downcast_ref::<rusqlite::Error>().is_none() => {
                    out.series_limit = true;
                    job.halt.set(true);
                    db.raw(
                        &t.actor,
                        "series.denied",
                        &t.id,
                        json!({"stage":self.stage,"output":job.model.output,"input":count}),
                    )?;
                    return Err(err);
                }
                Err(err) => return Err(err),
            }
        }
        let preflight_us = provider::micros(prep);
        let txn = Instant::now();
        db.raw(
            &t.actor,"provider.dispatch",&t.id,
            json!({"body":raw,"sha256":hash(raw),"estimated_input":estimate,"measured_input":measured,
                "entry":entry,"preflight_us":preflight_us,"input_cap":input_cap,"output_cap":job.model.output}),
        )?;
        let dispatch_us = provider::micros(txn);
        out.sent = true;
        let mut info = Value::Null;
        let sse = match job.model.loopback_port {
            None => {
                let sse = fixture::reply(&body, estimate)?;
                out.usage = usage(&sse);
                sse
            }
            Some(port) => {
                ensure!(self.allow_loopback, "loopback not authorized");
                let reply = provider::send(client, port, raw, true, false).await;
                info = reply.info;
                out.usage = reply.usage;
                if let (Some(p), Some(id)) = (&self.phase, entry) {
                    p.finish(
                        id,
                        &reply.body,
                        &info,
                        out.usage,
                        if reply.ok { "ok" } else { "failed" },
                    )?;
                }
                if !reply.ok {
                    db.raw(
                        &t.actor,
                        "provider.failed",
                        &t.id,
                        json!({"metrics":info,"entry":entry}),
                    )?;
                    bail!("provider failed: {}", info["error"]);
                }
                reply.body
            }
        };
        let mismatch = out.usage.is_some_and(|(i, o)| {
            i + o > grant || measured.is_some_and(|n| i != n || o > job.model.output)
        });
        out.length = info["finish"] == "length";
        out.mismatch = mismatch;
        if mismatch {
            job.halt.set(true);
        }
        let mut log = crate::store::Log::default();
        log.record(&t.actor,"provider.response",&t.id,json!({"usage":out.usage,
            "sha256":hash(&sse),"metrics":info,"dispatch_us":dispatch_us,"mismatch":mismatch,"entry":entry}));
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
        if measured.is_some() {
            ensure!(!mismatch, "measured-provider mismatch");
            ensure!(out.usage.is_some(), "unknown provider usage");
            ensure!(
                matches!(info["finish"].as_str(), Some("stop" | "tool_calls")),
                "incomplete finish reason"
            );
        }
        Ok(sse)
    }
    async fn invoke(&self, db: &Store, job: &Job<'_>, out: &mut Outcome) -> Result<Value> {
        let t = job.ticket;
        let started = Instant::now();
        let mut cmd = self.sandbox();
        cmd.arg("/app/worker.mjs");
        if job.model.llama.is_some() {
            // Fetch sees no bytes while Rust collects and validates the whole
            // SSE response. A shorter SDK timer would abort a valid grant.
            cmd.arg(format!("--provider-timeout-ms={}", job.timeout_ms));
        }
        let mut child = cmd.spawn().wrap_err("spawn isolated Pi")?;
        db.raw(&t.actor, "worker.started", &t.id, json!({"pid":child.id()}))?;
        let mut stdin = child.stdin.take().unwrap();
        let mut expected_calls = None;
        let mut stdout = BufReader::new(child.stdout.take().unwrap()).lines();
        stdin
            .write_all(format!("{}\n", job.input).as_bytes())
            .await?;
        while let Some(line) = stdout.next_line().await? {
            let msg: Value = serde_json::from_str(&line).wrap_err("worker protocol")?;
            match msg["kind"].as_str().unwrap_or_default() {
                "request" => {
                    if job.model.llama.is_some() {
                        db.raw(&t.actor,"worker.ready",&t.id,json!({"elapsed_us":provider::micros(started),"timings":msg["timings"],"reconstruction_us":job.prepare_us}))?;
                    }
                    let sse = self
                        .request(db, job, msg["body"].as_str().unwrap_or_default(), out)
                        .await?;
                    if job.model.llama.is_some() {
                        expected_calls = Some(provider::calls(&sse)?);
                    }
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
                    if let Some(calls) = &expected_calls {
                        ensure!(
                            calls == &out.intents,
                            "tool batch differs from serialized arguments"
                        );
                    }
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
    fn can_admit(&self) -> Result<bool> {
        self.phase
            .as_ref()
            .map_or(Ok(true), |p| p.can_admit(&self.stage))
    }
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
