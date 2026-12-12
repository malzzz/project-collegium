//! Scripted experimental subject. No World, database, hidden seed or evaluator.
//! All observations below come from a Pi-rendered OpenAI request.
use serde_json::{Value, json};
use std::collections::BTreeMap;

type Call = (&'static str, Value);
fn solve(points: &BTreeMap<(u64, u64), (u64, String)>) -> Option<[u64; 3]> {
    let mut rows: Vec<_> = points
        .iter()
        .map(|(&(x, y), &(v, _))| [x, y, x * y % 101, v])
        .collect();
    for column in 0..3 {
        let pivot = (column..rows.len()).find(|&r| rows[r][column] != 0)?;
        rows.swap(column, pivot);
        let inv = (1..101).find(|a| a * rows[column][column] % 101 == 1)?;
        rows[column].iter_mut().for_each(|v| *v = *v * inv % 101);
        let basis = rows[column];
        for (index, row) in rows.iter_mut().enumerate() {
            if index == column {
                continue;
            }
            let scale = row[column];
            for j in 0..4 {
                row[j] = (row[j] + 101 - scale * basis[j] % 101) % 101;
            }
        }
    }
    if rows.iter().skip(3).any(|r| r[3] != 0) {
        return None;
    }
    Some([rows[0][3], rows[1][3], rows[2][3]])
}
fn sample(v: &Value) -> Option<((u64, u64), (u64, String))> {
    let d = &v["measurement"];
    let x = d["x"].as_u64()?;
    let y = d["y"].as_u64()?;
    let z = d["value"].as_u64()?;
    if [x, y, z].into_iter().any(|n| n > 100) {
        return None;
    }
    Some(((x, y), (z, v["artifact"].as_str()?.to_owned())))
}
fn receipts(p: &Value) -> impl Iterator<Item = &Value> {
    p["receipts"]
        .as_array()
        .into_iter()
        .flatten()
        .filter(|r| r["ok"] == true)
        .map(|r| &r["result"])
}
fn publish(key: &str, to: &Value, kind: &str, packet: &Value, refs: Vec<Value>) -> Call {
    (
        "send",
        json!({"key":key,"to":to,"kind":kind,"text":packet.to_string(),"refs":refs}),
    )
}
pub fn actions(p: &Value, body: &Value) -> Vec<Call> {
    let org = &p["institution"];
    let channel = &org["channel"];
    let turn = p["turn"].as_u64().unwrap();
    let mut calls = vec![];
    let mut points = BTreeMap::new();
    let mut packets = vec![];
    let mut claimed = false;
    let mut reviewed = vec![];
    for m in body["messages"].as_array().unwrap() {
        if m["role"] != "user" {
            continue;
        }
        let Some(s) = m["content"]
            .as_str()
            .or_else(|| m["content"][0]["text"].as_str())
        else {
            continue;
        };
        let Ok(user) = serde_json::from_str::<Value>(s) else {
            continue;
        };
        for r in receipts(&user) {
            if let Some((k, v)) = sample(r) {
                points.insert(k, v);
            }
            if r["status"] == "proposed" && r["coeff"][2].as_u64().is_some_and(|v| v > 0) {
                claimed = true;
            }
            if r["reviewer"].is_string() {
                reviewed.push(r["claim"].clone());
            }
        }
        if user["mail"].is_string()
            && let Some(s) = user["text"].as_str()
            && let Ok(packet) = serde_json::from_str::<Value>(s)
        {
            if let Some((k, v)) = sample(&packet)
                && user["refs"]
                    .as_array()
                    .is_some_and(|v| v.contains(&packet["artifact"]))
            {
                points.entry(k).or_insert(v);
            }
            packets.push(packet);
        }
    }
    if p["role"] == "reviewer" {
        if let Some(claim) = packets
            .iter()
            .find(|m| m["claim"].is_string() && !reviewed.contains(&m["claim"]))
        {
            calls.push(("review",json!({"claim":claim["claim"],"coeff":claim["coeff"],"text":"Reproduce independently on the full grid before accepting."})));
        }
        for r in receipts(p).filter(|r| r["reviewer"].is_string()).take(1) {
            calls.push(publish(
                &format!("verdict-{turn}"),
                &json!("all"),
                "validation",
                r,
                vec![r["artifact"].clone()],
            ));
        }
        return calls;
    }
    if p["role"] != "researcher" {
        if channel == "hierarchy" && p["role"] == "manager" && turn == 2 {
            for (i, packet) in packets
                .iter()
                .filter(|m| m["measurement"].is_object())
                .take(3)
                .enumerate()
            {
                calls.push(publish(
                    &format!("relay-{i}"),
                    &json!("all"),
                    "experiment",
                    packet,
                    vec![packet["artifact"].clone()],
                ));
            }
        }
        return calls;
    }
    let target = match channel.as_str().unwrap() {
        "hierarchy" => org["manager"].clone(),
        "open" => json!("all"),
        _ => json!("group"),
    };
    if turn == 0 {
        let remit = p["assigned"].as_str().unwrap_or_default();
        let (x, y) = if remit.contains("vertical") {
            (0, 1)
        } else if remit.contains("diagonal") {
            (1, 1)
        } else if remit.contains("mixed") {
            (2, 3)
        } else {
            (1, 0)
        };
        calls.push((
            "journal",
            json!({"kind":"hypothesis","text":"Test separability before fitting a mixed term."}),
        ));
        calls.push(("probe", json!({"x":x,"y":y})));
        return calls;
    }
    for r in receipts(p) {
        if let Some(((x, y), (z, key))) = sample(r)
            && turn == 1
        {
            let partial = match (x, y) {
                (1, 0) => [z, 0, 0],
                (0, 1) => [0, z, 0],
                _ => [0, 0, 0],
            };
            calls.push(("claim",json!({"text":"Exploratory separable null, not yet supported.","coeff":partial,"evidence":[key]})));
            if channel != "isolated" {
                let packet =
                    json!({"measurement":r["measurement"],"artifact":key,"origin":org["group"]});
                calls.push(publish(
                    "point",
                    &target,
                    "experiment",
                    &packet,
                    vec![json!(key)],
                ));
                if channel == "federated" || channel == "exchange" {
                    calls.push(publish(
                        "exchange",
                        &json!("exchange"),
                        "experiment",
                        &packet,
                        vec![json!(key)],
                    ));
                }
            }
        }
        if r["status"] == "proposed" && channel != "isolated" {
            calls.push(publish(
                &format!("publish-{turn}"),
                &target,
                "hypothesis",
                r,
                vec![r["claim"].clone()],
            ));
        }
    }
    if turn == 2 && (channel == "federated" || channel == "exchange") {
        let other = if org["group"] == "east" {
            "west"
        } else {
            "east"
        };
        calls.push(("search", json!({"query":format!("\"origin\":\"{other}\"")})));
    }
    if !claimed && let Some(coeff) = solve(&points) {
        let evidence: Vec<_> = points.values().map(|(_, id)| id).collect();
        calls.push(("journal",json!({"kind":"revision","ref":"n1","text":format!("Reject separability if mixed coefficient {} is nonzero",coeff[2])})));
        calls.push(("claim",json!({"text":"Field interpolation from available observations. Needs reproduction.","coeff":coeff,"evidence":evidence})));
    } else if !claimed
        && let Some((x, y)) = [(1, 0), (0, 1), (1, 1), (2, 3)]
            .into_iter()
            .find(|k| !points.contains_key(k))
    {
        calls.push(("probe", json!({"x":x,"y":y})));
    } else if claimed && turn == 4 {
        calls.push(("probe", json!({"x":7,"y":29})));
    } else {
        calls.push(("journal",json!({"kind":"question","text":"Which untested inputs would contradict the candidate?"})));
    }
    calls
}
