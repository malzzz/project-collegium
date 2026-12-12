//! Scripted decoder. Observations come only from the request and its exposed mail.
use serde_json::{Value, json};
use std::collections::BTreeMap;

pub fn actions(prompt: &Value, body: &Value) -> Vec<(&'static str, Value)> {
    let mut samples = BTreeMap::new();
    let mut mail = None;
    for msg in body["messages"].as_array().unwrap() {
        if msg["role"] != "user" {
            continue;
        }
        let Some(text) = msg["content"]
            .as_str()
            .or_else(|| msg["content"][0]["text"].as_str())
        else {
            continue;
        };
        let Ok(x) = serde_json::from_str::<Value>(text) else {
            continue;
        };
        for r in x["receipts"].as_array().into_iter().flatten() {
            let v = &r["result"];
            if let (Some(word), Some(bits), Some(id)) = (
                v["trajectory"]["word"].as_str(),
                v["trajectory"]["bits"].as_str(),
                v["artifact"].as_str(),
            ) {
                samples.insert(word.to_string(), (bits.to_string(), id.to_string()));
            }
        }
        if x["mail"].is_string() {
            mail = Some(x);
        }
    }
    let op = if prompt["assigned"] == "A" { "A" } else { "B" };
    let turn = prompt["turn"].as_u64().unwrap();
    let mut calls = vec![];
    let trial = |word: String| ("trajectory", json!({"word":word}));
    if turn == 0 {
        calls.push(trial("T".repeat(7)))
    }
    if turn == 1 || turn == 2 {
        let Some((ring, _)) = samples.get("TTTTTTT") else {
            return calls;
        };
        let extended = ring.repeat(2);
        let mut targets = [-1i8; 8];
        let refs: Vec<_> = samples.values().map(|(_, id)| id).collect();
        for (i, y) in targets.iter_mut().enumerate() {
            if let Some((bits, _)) = samples.get(&format!("{}{op}TT", "T".repeat(i)))
                && let Some(triple) = bits.get(i + 1..i + 4)
                && let Some(index) = extended.find(triple)
            {
                *y = index as i8;
            }
        }
        calls.push((
            "discover",
            json!({"operation":op,"targets":targets,"kind":"map","evidence":refs}),
        ));
        if turn == 1 {
            let excluded = targets.map(|v| if v < 0 { v } else { (v + 1) % 8 });
            calls.push((
                "discover",
                json!({"operation":op,"targets":excluded,"kind":"exclude","evidence":refs}),
            ));
        } else if prompt["institution"]["channel"] != "isolated" {
            let packet = json!({"operation":op,"targets":targets});
            calls.push(("send",json!({"key":"table","to":"group","kind":"observation","refs":refs,"text":packet.to_string()})));
        }
    }
    if turn < 2 {
        for i in 0..4 {
            calls.push(trial(format!(
                "{}{op}TT",
                "T".repeat(turn as usize * 4 + i)
            )));
        }
    }
    if turn == 3 {
        if let Some(m) = mail
            && let Ok(packet) = serde_json::from_str::<Value>(m["text"].as_str().unwrap_or(""))
        {
            calls.push(("discover",json!({"operation":packet["operation"],"targets":packet["targets"],"kind":"map","evidence":m["refs"]})));
        }
        calls.push(trial("ATBTAB".to_string()));
    }
    calls
}
