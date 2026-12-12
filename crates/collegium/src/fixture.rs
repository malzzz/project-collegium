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
    if body["tools"]
        .as_array()
        .is_some_and(|ts| ts.iter().any(|t| t["function"]["name"] == "journal"))
    {
        let turn = prompt["turn"].as_u64().unwrap();
        return vec![(
            "journal",
            json!({"kind":if turn==0{"hypothesis"}else{"note"},"text":format!("Check additive structure, turn {turn}")}),
        )];
    }
    vec![]
}
