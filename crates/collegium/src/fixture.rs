//! Deterministic OpenAI wire fixture. The model's only input is its actual request.
use eyre::{Result, ensure};
use serde_json::{Value, json};

pub fn reply(body: &Value, input: u64) -> Result<String> {
    let prompt = body["messages"]
        .as_array()
        .unwrap()
        .iter()
        .rev()
        .filter_map(|m| m["content"][0]["text"].as_str())
        .find_map(|t| {
            serde_json::from_str::<Value>(t)
                .ok()
                .filter(|m| m["turn"].is_number())
        })
        .ok_or_else(|| eyre::eyre!("missing laboratory prompt"))?;
    let turn = prompt["turn"].as_u64().unwrap();
    let calls = plan(&prompt, body);
    let calls:Vec<_>=calls.into_iter().enumerate().map(|(i,(name,args))|json!({
        "index":i,"id":format!("call{turn}_{i}"),"type":"function","function":{"name":name,"arguments":args.to_string()}
    })).collect();
    let (delta, finish) = if calls.is_empty() {
        (json!({"role":"assistant","content":"Idle"}), "stop")
    } else {
        (json!({"role":"assistant","tool_calls":calls}), "tool_calls")
    };
    let output = (delta.to_string().len() as u64).div_ceil(4);
    ensure!(
        output <= body["max_tokens"].as_u64().unwrap(),
        "fixture output exceeds grant"
    );
    let mut sse = String::new();
    for (delta, reason) in [(delta, None), (json!({}), Some(finish))] {
        let mut chunk = json!({"id":"fixture","object":"chat.completion.chunk","created":1,"model":body["model"],
            "choices":[{"index":0,"delta":delta,"finish_reason":reason}]});
        if reason.is_some() {
            chunk["usage"] = json!({"prompt_tokens":input,"completion_tokens":output,"total_tokens":input+output});
        }
        sse += &format!("data: {chunk}\n\n");
    }
    Ok(sse + "data: [DONE]\n\n")
}
fn plan(prompt: &Value, body: &Value) -> Vec<(&'static str, Value)> {
    let enabled = |name: &str| {
        body["tools"]
            .as_array()
            .is_some_and(|ts| ts.iter().any(|tool| tool["function"]["name"] == name))
    };
    let turn = prompt["turn"].as_u64().unwrap();
    let org = &prompt["institution"];
    let mut calls = vec![];
    if turn == 0
        && let Some(report) = org["reports"][0]["id"].as_str()
    {
        if enabled("allocate") && org["managed"] == true {
            let group = prompt["role"] == "manager"
                && prompt["available"]["pool"].as_u64().unwrap_or(0) > 0;
            calls.push(("allocate",json!({"target":report,"amount":if group{org["reports"][0]["grant"].as_u64().unwrap()}else{1000},
                      "pool":if group{"group"}else{"regular"}})));
        }
        if enabled("direct") {
            calls.push((
                "direct",
                json!({"target":report,"text":"Test interaction effects independently."}),
            ));
        }
    }
    if prompt["protocol"] == crate::wheel::VERSION && prompt["role"] == "researcher" {
        return crate::fixture_wheel::actions(prompt, body)
            .into_iter()
            .filter(|(name, _)| enabled(name))
            .collect();
    }
    if prompt["protocol"] == "kernel-control" && enabled("compute") {
        return vec![(
            "compute",
            json!({"script":"print(np.sum(inputs['sample']), int(sp.factorial(4)), random.randint(1,99))","artifacts":["sample"],"seed":42}),
        )];
    }
    if prompt["protocol"] == "bilinear-101-v1" {
        let extra = crate::fixture_lab::actions(prompt, body);
        calls.extend(extra.into_iter().filter(|(name, _)| enabled(name)));
        if prompt["role"] == "researcher" || prompt["role"] == "reviewer" {
            return calls;
        }
    }
    if enabled("journal") {
        let mail = body["messages"]
            .as_array()
            .unwrap()
            .iter()
            .rev()
            .take_while(|m| m["content"].is_string())
            .filter_map(|m| m["content"].as_str())
            .collect::<Vec<_>>();
        let text = if mail.is_empty() {
            format!("Check additive structure, turn {turn}")
        } else {
            format!("Reconsider after {}", mail[0])
        };
        calls.push(("journal",json!({"kind":if turn==0{"hypothesis"}else{"note"},"text":text.chars().take(1500).collect::<String>()})));
    }
    if turn == 0
        && prompt["role"] == "researcher"
        && enabled("send")
        && org["channel"] != "isolated"
    {
        let to = if org["channel"] == "hierarchy" {
            org["manager"].clone()
        } else {
            json!("group")
        };
        calls.push(("send",json!({"key":"proposal","to":to,"kind":"hypothesis","text":"The sum may need a mixed term."})));
    }
    if enabled("remember") {
        calls.push(("remember",json!({"scope":"personal","text":format!("private-{}-{turn}",prompt["agent"].as_str().unwrap())})));
    }
    if enabled("archive") && turn == 0 {
        calls.push(("archive", json!({"name":"notebook","text":"unpublished"})));
    }
    if turn > 0
        && enabled("retrieve")
        && let Some(key) = prompt["workspace"][0]["id"].as_str()
    {
        calls.push(("retrieve", json!({"id":key})));
    }
    calls
}
