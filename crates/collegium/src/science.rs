//! The seeded apparatus and the experimenter's evaluator live in the broker.
//! The model receives measurements, never a seed or a grading oracle.
use crate::{
    communication::can_read,
    config::Role,
    memory::archive,
    state::{Ticket, World},
    store::{Log, hash},
};
use eyre::{Result, bail, ensure, eyre};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::collections::BTreeSet;

pub const VERSION: &str = "bilinear-101-v1";
fn secret(seed: u64) -> [u64; 3] {
    let digest = Sha256::digest(format!("{VERSION}:{seed}"));
    std::array::from_fn(|i| {
        1 + u64::from_be_bytes(digest[i * 8..i * 8 + 8].try_into().unwrap()) % 100
    })
}
fn observe([a, b, c]: [u64; 3], x: u64, y: u64) -> u64 {
    (a * x + b * y + c * x * y) % 101
}
fn checked(coeff: &Value) -> Result<[u64; 3]> {
    let abc: [u64; 3] = serde_json::from_value(coeff.clone())?;
    ensure!(abc.iter().all(|&v| v < 101), "coefficients outside field");
    Ok(abc)
}
fn matches(truth: [u64; 3], guess: [u64; 3]) -> usize {
    let [a, b, c] = guess;
    (0..101)
        .flat_map(|x| (0..101).map(move |y| (x, y)))
        .filter(|&(x, y)| ((a + c * y) * x + b * y) % 101 == observe(truth, x, y))
        .count()
}
fn measure(w: &mut World, t: &Ticket, args: &Value, log: &mut Log) -> Result<Value> {
    let x = args["x"].as_u64().unwrap_or(101);
    let y = args["y"].as_u64().unwrap_or(101);
    ensure!(x <= 100 && y <= 100, "coordinates outside field");
    let point = json!({"x":x,"y":y,"value":observe(secret(w.config.seed),x,y)});
    let key = archive(w, t, "measurement", point.clone(), log)?;
    let result = json!({"measurement":point,"artifact":key});
    log.record(&t.actor, "experiment.measured", &t.id, result.clone());
    Ok(result)
}
fn propose(w: &mut World, t: &Ticket, args: &Value, log: &mut Log) -> Result<Value> {
    let coeff = checked(&args["coeff"])?;
    let evidence: Vec<String> = serde_json::from_value(args["evidence"].clone())?;
    ensure!(
        evidence.len() <= 32
            && evidence.iter().all(|k| can_read(w, &t.actor, k)
                && w.artifacts
                    .get(k)
                    .is_some_and(|v| v["name"] == "measurement"
                        && v["content"].is_object()
                        && v["owner"].is_string())),
        "unavailable or invalid measurement"
    );
    let id = format!("c{:08}", w.claims.len() + 1);
    let content = json!({"coeff":coeff,"evidence":evidence,"text":args["text"]});
    let claim = json!({"id":id,"content":content,"hash":hash(serde_json::to_vec(&content)?),
        "owner":t.actor,"ticket":t.id,"round":w.round,"status":"proposed","reviews":[]});
    log.record(&t.actor, "claim.proposed", &t.id, claim.clone());
    w.claims.insert(id.clone(), claim);
    Ok(json!({"claim":id,"coeff":coeff,"status":"proposed"}))
}
fn review(w: &mut World, t: &Ticket, args: &Value, log: &mut Log) -> Result<Value> {
    let id = args["claim"].as_str().unwrap_or_default();
    ensure!(
        w.config.profile(&t.actor).role == Role::Reviewer && can_read(w, &t.actor, id),
        "independent review not authorized"
    );
    let claim = w.claims.get(id).ok_or_else(|| eyre!("claim unavailable"))?;
    ensure!(
        claim["owner"] != t.actor && claim["content"]["coeff"] == args["coeff"],
        "review target mismatch"
    );
    ensure!(
        !claim["reviews"]
            .as_array()
            .unwrap()
            .iter()
            .any(|v| v["reviewer"] == t.actor),
        "already reviewed"
    );
    let guess = checked(&args["coeff"])?;
    let truth = secret(w.config.seed);
    let hits = matches(truth, guess);
    let status = if hits == 10201 { "verified" } else { "refuted" };
    let examples:Vec<_>=[(0,1),(1,0),(1,1),(7,29),(51,18)].into_iter().map(|(x,y)|
        json!({"x":x,"y":y,"observed":observe(truth,x,y),"predicted":observe(guess,x,y)})).collect();
    let reproduction =
        json!({"claim":id,"matches":hits,"grid":10201,"examples":examples,"status":status});
    let artifact = archive(w, t, "reproduction", reproduction, log)?;
    let verdict = json!({"claim":id,"reviewer":t.actor,"artifact":artifact,"status":status,"interpretation":args["text"]});
    let claim = w.claims.get_mut(id).unwrap();
    claim["status"] = json!(status);
    claim["reviews"]
        .as_array_mut()
        .unwrap()
        .push(verdict.clone());
    log.record(&t.actor, "claim.reviewed", &t.id, verdict.clone());
    if status == "verified" {
        log.record(&t.actor, "finding.verified", &t.id, verdict.clone());
    }
    Ok(verdict)
}
pub fn apply(w: &mut World, t: &Ticket, name: &str, args: &Value, log: &mut Log) -> Result<Value> {
    ensure!(w.config.evaluation == VERSION, "device not configured");
    match name {
        "probe" => measure(w, t, args, log),
        "claim" => propose(w, t, args, log),
        "review" => review(w, t, args, log),
        _ => bail!("unknown scientific tool"),
    }
}
pub fn evaluate(w: &World) -> Result<Value> {
    if w.config.evaluation == crate::wheel::VERSION {
        return crate::wheel::evaluate(w);
    }
    ensure!(
        w.config.evaluation == VERSION,
        "no evaluator for this protocol"
    );
    let truth = secret(w.config.seed);
    let mut scores = vec![];
    let mut solved = BTreeSet::new();
    let mut first = None;
    for (id, claim) in &w.claims {
        let coeff = checked(&claim["content"]["coeff"])?;
        let hits = matches(truth, coeff);
        let exact = hits == 10201;
        if exact {
            solved.insert(claim["owner"].as_str().unwrap());
            first = Some(first.map_or(claim["round"].as_u64().unwrap(), |r: u64| {
                r.min(claim["round"].as_u64().unwrap())
            }));
        }
        let correct_terms = coeff.iter().zip(truth).filter(|(x, y)| **x == *y).count();
        scores.push(json!({"id":id,"owner":claim["owner"],"round":claim["round"],"exact":exact,
           "correct_terms":correct_terms,"matching_inputs":hits,"review":claim["status"],"coeff":coeff,
           "evidence":claim["content"]["evidence"]}));
    }
    Ok(
        json!({"protocol":VERSION,"domain":10201,"ground_truth":truth,"claims":scores,
        "solved_by":solved,"first_exact_round":first,"verified":w.claims.values().filter(|c|c["status"]=="verified").count(),
        "refuted":w.claims.values().filter(|c|c["status"]=="refuted").count()}),
    )
}
