//! OpenAI wire measurements shared by the isolated Pi adapter and direct Q0 tests.
use crate::{
    phase::{DEADLINE, Phase, SLOTS},
    store::hash,
};
use eyre::{Result, ensure, eyre};
use futures::{StreamExt, stream};
use reqwest::{Client, Response};
use serde::Deserialize;
use serde_json::{Value, json};
use std::time::{Duration, Instant};
use tokio::time::timeout;

fn url(port: u16, route: &str) -> String {
    format!("http://127.0.0.1:{port}/{route}")
}

pub fn client(phase: Option<&Phase>) -> Result<Client> {
    client_at(phase, 0)
}
pub fn client_at(phase: Option<&Phase>, worker: usize) -> Result<Client> {
    let mut builder = Client::builder();
    if let Some(p) = phase {
        match p.manifest["transport"].as_str() {
            Some("ssh-unix") => {
                use std::os::unix::fs::{FileTypeExt, PermissionsExt};
                ensure!(worker < p.workers(), "worker outside manifest");
                let key = if worker == 0 {
                    "COLLEGIUM_SOCKET".to_owned()
                } else {
                    format!("COLLEGIUM_SOCKET_{worker}")
                };
                let path =
                    std::env::var_os(key).ok_or_else(|| eyre!("private SSH socket required"))?;
                let meta = std::fs::symlink_metadata(&path)?;
                ensure!(
                    meta.file_type().is_socket() && meta.permissions().mode() & 0o077 == 0,
                    "expected a private socket"
                );
                builder = builder.unix_socket(std::path::PathBuf::from(path));
            }
            Some("loopback") => {}
            _ => eyre::bail!("unknown phase transport"),
        }
    }
    Ok(builder
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .retry(reqwest::retry::never())
        .timeout(Duration::from_millis(phase.map_or(DEADLINE, |p| {
            p.deadline().saturating_sub(if p.c0 { 500 } else { 0 })
        })))
        .build()?)
}

async fn bounded(response: Response, limit: usize) -> Result<Value> {
    ensure!(
        response.status().is_success(),
        "preflight HTTP {}",
        response.status()
    );
    let mut stream = response.bytes_stream();
    let mut bytes = Vec::new();
    while let Some(chunk) = stream.next().await {
        bytes.extend_from_slice(&chunk?);
        ensure!(bytes.len() <= limit, "oversize preflight");
    }
    Ok(serde_json::from_slice(&bytes)?)
}
pub async fn identify(client: &Client, p: &Phase) -> Result<()> {
    let props = bounded(client.get(url(p.port(), "props")).send().await?, 2_097_152).await?;
    let m = &p.manifest;
    ensure!(
        props["model_alias"] == m["alias"]
            && props["default_generation_settings"]["n_ctx"] == m["slot_tokens"]
            && props["total_slots"] == p.slots()
            && (!p.c0 || m["build"].is_null() || props["build_info"] == m["build"])
            && props["build_info"]
                .as_str()
                .unwrap_or("")
                .contains(&m["engine_revision"].as_str().unwrap()[..7])
            && hash(
                props["chat_template"]
                    .as_str()
                    .ok_or_else(|| eyre!("template missing"))?
            ) == m["template_sha256"],
        "provider identity, template or context mismatch"
    );
    Ok(())
}
fn post(client: &Client, port: u16, route: &str, raw: &str) -> reqwest::RequestBuilder {
    client
        .post(url(port, route))
        .header("Content-Type", "application/json")
        .body(raw.to_owned())
}
pub async fn recover(p: &Phase) -> Result<Value> {
    for index in 0..p.workers() {
        let client = client_at(Some(p), index)?;
        identify(&client, p).await?;
        let slots = bounded(client.get(url(p.port(), "slots")).send().await?, 2_097_152).await?;
        ensure!(
            slots.as_array().is_some_and(
                |v| v.len() == p.slots() && v.iter().all(|s| s["is_processing"] == false)
            ),
            "provider still busy or slots unavailable"
        );
        let response = client.get(url(p.port(), "metrics")).send().await?;
        ensure!(response.status().is_success(), "metrics unavailable");
        let mut stream = response.bytes_stream();
        let mut metrics = vec![];
        while let Some(chunk) = stream.next().await {
            metrics.extend_from_slice(&chunk?);
            ensure!(metrics.len() <= 262144, "oversize metrics");
        }
        let text = std::str::from_utf8(&metrics)?;
        for counter in ["llamacpp:requests_processing", "llamacpp:requests_deferred"] {
            let mut values = text
                .lines()
                .filter_map(|l| l.split_once(' '))
                .filter(|(name, _)| *name == counter);
            ensure!(
                values
                    .next()
                    .is_some_and(|(_, v)| v.trim().parse::<f64>() == Ok(0.0))
                    && values.next().is_none(),
                "provider still busy or queue unknown"
            );
        }
    }
    let closed = p.close_expired()?;
    Ok(json!({"closed":closed,"ledger":p.status()?}))
}
pub async fn measure(client: &Client, port: u16, raw: &str) -> Result<u64> {
    ensure!(raw.len() <= 8_388_608, "oversize request");
    let data = bounded(
        post(client, port, "v1/chat/completions/input_tokens", raw)
            .send()
            .await?,
        4096,
    )
    .await?;
    data["input_tokens"]
        .as_u64()
        .filter(|n| *n > 0 && *n <= 2_000_000)
        .ok_or_else(|| eyre!("invalid input token count"))
}

#[derive(Default)]
pub struct Reply {
    pub body: String,
    pub info: Value,
    pub usage: Option<(u64, u64)>,
    pub ok: bool,
}
fn pair(u: &Value) -> Option<(u64, u64)> {
    let (a, b) = (
        u["prompt_tokens"].as_u64()?,
        u["completion_tokens"].as_u64()?,
    );
    (a > 0
        && a <= 1_000_000_000
        && b <= 1_000_000_000
        && (u["total_tokens"].is_null() || u["total_tokens"] == a + b)
        && (u["prompt_tokens_details"]["cached_tokens"].is_null()
            || u["prompt_tokens_details"]["cached_tokens"].as_u64()? <= a)
        && (u["completion_tokens_details"]["reasoning_tokens"].is_null()
            || u["completion_tokens_details"]["reasoning_tokens"].as_u64()? <= b))
        .then_some((a, b))
}

#[derive(Default)]
struct Readout {
    seen: bool,
    done: bool,
    conflict: bool,
    usage: Value,
    timings: Value,
    first: Option<u64>,
    reasoning_bytes: usize,
    visible_bytes: usize,
    finish: Value,
    provider_id: Value,
}
impl Readout {
    fn parse(&mut self, payload: &str, at: u64, streaming: bool) -> Result<()> {
        ensure!(!self.done, "data after stream closure");
        if payload == "[DONE]" {
            self.done = true;
            return Ok(());
        }
        let v: Value = serde_json::from_str(payload)?;
        ensure!(
            v["error"].is_null() && v["choices"].is_array(),
            "provider error event"
        );
        if v["id"].is_string() {
            self.provider_id = v["id"].clone()
        }
        if v["usage"].is_object() {
            self.conflict |= self.usage.is_object() && self.usage != v["usage"];
            self.usage = v["usage"].clone()
        }
        if v["timings"].is_object() {
            self.timings = v["timings"].clone()
        }
        let choice = &v["choices"][0];
        if !choice.is_null() {
            self.seen = true
        }
        if choice["finish_reason"].is_string() {
            self.finish = choice["finish_reason"].clone()
        }
        let delta = &choice[if streaming { "delta" } else { "message" }];
        let reason = delta["reasoning_content"]
            .as_str()
            .or_else(|| delta["reasoning"].as_str())
            .unwrap_or("");
        let text = delta["content"].as_str().unwrap_or("");
        self.reasoning_bytes += reason.len();
        self.visible_bytes += text.len();
        if streaming
            && (!reason.is_empty()
                || !text.is_empty()
                || delta["tool_calls"]
                    .as_array()
                    .is_some_and(|v| !v.is_empty()))
        {
            self.first.get_or_insert(at);
        }
        Ok(())
    }
    fn info(&self) -> Value {
        json!({"provider_id":self.provider_id,"usage":self.usage,"usage_conflict":self.conflict,
            "timings":self.timings,"ttft_us":self.first,"reasoning_bytes":self.reasoning_bytes,
            "visible_bytes":self.visible_bytes,"finish":self.finish})
    }
}
pub fn micros(start: Instant) -> u64 {
    start.elapsed().as_micros() as u64
}

pub async fn send(client: &Client, port: u16, raw: &str, streaming: bool, cancel: bool) -> Reply {
    let start = Instant::now();
    let mut read = Readout::default();
    let mut bytes = vec![];
    let mut http = None;
    let mut headers = None;
    let mut first_byte = None;
    let result: Result<()> = async {
        let response = post(client, port, "v1/chat/completions", raw)
            .send()
            .await?;
        http = Some(response.status().as_u16());
        headers = Some(micros(start));
        ensure!(response.status().is_success(), "HTTP {}", response.status());
        let mut stream = response.bytes_stream();
        let mut offset = 0;
        while let Some(chunk) = stream.next().await {
            let chunk = chunk?;
            let at = micros(start);
            first_byte.get_or_insert(at);
            bytes.extend_from_slice(&chunk);
            ensure!(bytes.len() <= 8 * 1024 * 1024, "oversize provider response");
            if streaming {
                while let Some(pos) = bytes[offset..].iter().position(|&b| b == b'\n') {
                    let line = std::str::from_utf8(&bytes[offset..offset + pos])?;
                    offset += pos + 1;
                    if let Some(data) = line.strip_prefix("data:") {
                        read.parse(data.trim(), at, true)?;
                        ensure!(!cancel || read.first.is_none(), "controlled cancellation");
                    }
                }
            }
        }
        if !streaming {
            read.parse(std::str::from_utf8(&bytes)?, micros(start), false)?;
        }
        ensure!(
            (!streaming || (read.done && bytes[offset..].iter().all(u8::is_ascii_whitespace)))
                && read.seen,
            "truncated provider stream"
        );
        Ok(())
    }
    .await;
    let duration = micros(start);
    let mut info = read.info();
    info["http"] = json!(http);
    info["elapsed_us"] = json!(duration);
    info["headers_us"] = json!(headers);
    info["first_byte_us"] = json!(first_byte);
    info["bytes"] = json!(bytes.len());
    info["sha256"] = json!(hash(&bytes));
    info["error"] = json!(result.as_ref().err().map(|e| e.to_string()));
    let usage = if result.is_ok() && !read.conflict {
        pair(&read.usage)
    } else {
        None
    };
    Reply {
        body: String::from_utf8_lossy(&bytes).into_owned(),
        info,
        usage,
        ok: result.is_ok(),
    }
}

/// Reassemble deltas independently of Pi. Reject malformed JSON even when
/// an SDK could repair it and refuse silent argument coercion or dropped calls.
pub fn calls(sse: &str) -> Result<Vec<Value>> {
    use std::collections::{BTreeMap, BTreeSet};
    let mut calls: BTreeMap<u64, (String, String, String)> = BTreeMap::new();
    let mut finish = String::new();
    for data in sse
        .lines()
        .filter_map(|l| l.strip_prefix("data:"))
        .map(str::trim)
        .filter(|d| *d != "[DONE]")
    {
        let v: Value = serde_json::from_str(data)?;
        ensure!(
            v["choices"].as_array().is_some_and(|a| a.len() <= 1),
            "unexpected choice count"
        );
        let c = &v["choices"][0];
        if let Some(reason) = c["finish_reason"].as_str() {
            finish = reason.to_owned();
        }
        for part in c["delta"]["tool_calls"].as_array().into_iter().flatten() {
            let i = part["index"]
                .as_u64()
                .ok_or_else(|| eyre!("missing call index"))?;
            let (id, name, args) = calls.entry(i).or_default();
            if let Some(x) = part["id"].as_str() {
                ensure!(id.is_empty() || id == x, "conflicting id");
                *id = x.to_string();
            }
            if let Some(n) = part["function"]["name"].as_str() {
                name.push_str(n)
            }
            if let Some(a) = part["function"]["arguments"].as_str() {
                args.push_str(a)
            }
        }
    }
    ensure!(
        matches!(finish.as_str(), "stop" | "tool_calls") && (finish == "stop") == calls.is_empty(),
        "inconsistent tool finish"
    );
    let mut seen = BTreeSet::new();
    let mut result = Vec::new();
    for (index, (id, name, raw)) in calls {
        let args: Value = serde_json::from_str(&raw)?;
        ensure!(
            index == result.len() as u64
                && !id.is_empty()
                && id.len() <= 256
                && seen.insert(id.clone())
                && !name.is_empty()
                && args.is_object(),
            "invalid call identity or arguments"
        );
        result.push(json!({"call":id,"name":name,"args":args}));
    }
    Ok(result)
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Probe {
    label: String,
    body: String,
    #[serde(default)]
    cancel: bool,
    #[serde(default)]
    reject_context: bool,
    #[serde(default)]
    worker: usize,
}
async fn direct(client: &Client, p: &Phase, test: Probe) -> Result<Value> {
    let body: Value = serde_json::from_str(&test.body)?;
    let max = body["max_tokens"].as_u64().unwrap_or_default();
    let streaming = body["stream"]
        .as_bool()
        .ok_or_else(|| eyre!("explicit stream flag required"))?;
    ensure!(
        body["model"] == p.manifest["alias"]
            && (1..=if p.c0 { 16384 } else { 1536 }).contains(&max)
            && body.as_object().is_some_and(|o| o.keys().all(|k| matches!(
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
                    | "reasoning_effort"
                    | "reasoning_budget_tokens"
                    | "chat_template_kwargs"
                    | "response_format"
                    | "cache_prompt"
                    | "user"
                    | "store"
            )))
            && (!test.cancel || streaming),
        "invalid direct probe parameters"
    );
    let start = Instant::now();
    let n = measure(client, p.port(), &test.body).await?;
    let measured = micros(start);
    ensure!(
        if test.reject_context {
            n > p.context() && max <= 4
        } else {
            n + max <= p.context()
        },
        "context limit"
    );
    let id = p.reserve_at("direct", &test.label, &test.body, n, max, test.worker)?;
    let reply = send(client, p.port(), &test.body, streaming, test.cancel).await;
    let mut data = reply.info;
    data["count_us"] = json!(measured);
    data["label"] = json!(test.label);
    data["entry"] = json!(id);
    data["measured"] = json!(n);
    data["estimated"] = json!(test.body.len().div_ceil(4));
    p.finish(
        id,
        &reply.body,
        &data,
        reply.usage,
        if reply.ok { "ok" } else { "failed" },
    )?;
    Ok(data)
}
pub async fn probes(p: &Phase, cases: Vec<Probe>, slots: usize) -> Result<Value> {
    ensure!(
        (1..=SLOTS).contains(&slots) && (1..=16).contains(&cases.len()),
        "invalid batch size"
    );
    ensure!(!p.iib, "II-B requires institutional grants");
    p.check_slots(slots)?;
    let mut clients = std::collections::BTreeMap::new();
    for case in &cases {
        ensure!(case.worker < p.workers(), "invalid probe worker");
        if let std::collections::btree_map::Entry::Vacant(entry) = clients.entry(case.worker) {
            let client = client_at(Some(p), case.worker)?;
            identify(&client, p).await?;
            entry.insert(client);
        }
    }
    let start = Instant::now();
    let results: Vec<_> = stream::iter(cases.into_iter().map(|case| {
        timeout(
            Duration::from_millis(p.deadline()),
            direct(&clients[&case.worker], p, case),
        )
    }))
    .buffer_unordered(slots)
    .collect()
    .await;
    let observations = results
        .into_iter()
        .map(|r| r?)
        .collect::<Result<Vec<_>>>()?;
    Ok(json!({"batch_us":micros(start),"slots":slots,"results":observations,"ledger":p.status()?}))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn inclusive_and_conflicting_counters() {
        let mut u = json!({"prompt_tokens":400,"completion_tokens":30,"total_tokens":430,
         "prompt_tokens_details":{"cached_tokens":90},"completion_tokens_details":{"reasoning_tokens":25}});
        assert_eq!(pair(&u), Some((400, 30)));
        u["completion_tokens_details"]["reasoning_tokens"] = json!(31);
        assert_eq!(pair(&u), None);
        u["completion_tokens_details"] = Value::Null;
        u["total_tokens"] = json!(420);
        assert_eq!(pair(&u), None);
        assert_eq!(
            pair(&json!({"prompt_tokens":-1,"completion_tokens":2})),
            None
        );
    }
}
