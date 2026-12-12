//! Partially observed finite-state system. Truth and scores never enter tool receipts.
use crate::{
    communication::can_read,
    memory::archive,
    state::{Ticket, World},
    store::{Log, hash},
};
use eyre::{Result, ensure, eyre};
use serde_json::{Value, json};
use std::collections::BTreeSet;

#[derive(Debug)]
pub struct AssessmentFault;
impl std::fmt::Display for AssessmentFault {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "invalid measurement certificate")
    }
}

pub const VERSION: &str = "wheel-8-v1";
struct Wheel {
    ring: [u8; 8],
    maps: [[usize; 8]; 2],
}

impl Wheel {
    fn new(seed: u64) -> Self {
        let key = format!("{VERSION}:{seed}");
        let h = hash(format!("{key}:sensor"));
        let sel = usize::from_str_radix(&h[..2], 16).unwrap() % 16;
        let base = if sel >= 8 { b"00011101" } else { b"00010111" };
        let ring = std::array::from_fn(|i| base[(sel + i) % 8] - b'0');
        let maps = [b'A', b'B'].map(|op| {
            let mut states: [usize; 8] = std::array::from_fn(|s| s);
            states.sort_by_cached_key(|s| hash(format!("{key}:{}:{s}", op as char)));
            states
        });
        Self { ring, maps }
    }
    fn observe(&self, word: &str) -> Result<String> {
        ensure!((1..=64).contains(&word.len()), "word length must be 1..64");
        let mut state = 0;
        let mut bits = String::from(char::from(b'0' + self.ring[state]));
        for c in word.bytes() {
            state = match c {
                b'T' => (state + 1) % 8,
                b'A' | b'B' => self.maps[(c - b'A') as usize][state],
                _ => eyre::bail!("unknown operation"),
            };
            bits.push(char::from(b'0' + self.ring[state]));
        }
        Ok(bits)
    }
}

pub fn apply(w: &mut World, t: &Ticket, name: &str, args: &Value, log: &mut Log) -> Result<Value> {
    ensure!(w.config.evaluation == VERSION, "wrong protocol");
    if name == "trajectory" {
        let word = args["word"].as_str().ok_or_else(|| eyre!("missing word"))?;
        let bits = Wheel::new(w.config.seed).observe(word)?;
        let observation = json!({"word":word,"bits":bits});
        let id = archive(w, t, "trajectory", observation.clone(), log)?;
        let receipt = json!({"artifact":id,"trajectory":observation});
        log.record(&t.actor, "experiment.trajectory", &t.id, receipt.clone());
        return Ok(receipt);
    }
    let operation = args["operation"].as_str().unwrap_or("");
    let kind = args["kind"].as_str().unwrap_or("");
    ensure!(
        name == "discover" && matches!(operation, "A" | "B") && matches!(kind, "map" | "exclude"),
        "invalid conjecture"
    );
    let targets: [i8; 8] = serde_json::from_value(args["targets"].clone())?;
    ensure!(
        targets.iter().all(|&v| (-1..=7).contains(&v)) && targets.iter().any(|&v| v >= 0),
        "expected eight entries, -1 means unknown"
    );
    let evidence: Vec<String> = serde_json::from_value(args["evidence"].clone())?;
    ensure!(
        (1..=24).contains(&evidence.len())
            && evidence.iter().all(|key| can_read(w, &t.actor, key)
                && w.artifacts
                    .get(key)
                    .is_some_and(|r| r["name"] == "trajectory"
                        && r["content"].is_object()
                        && r["owner"].is_string())),
        "unavailable trajectory"
    );
    let id = format!("d{:08}", w.claims.len() + 1);
    let content = json!({"operation":operation,"kind":kind,"targets":targets,"evidence":evidence});
    let record = json!({"id":id,"owner":t.actor,"ticket":t.id,"round":w.round,"content":content,
        "hash":hash(serde_json::to_vec(&content)?),"status":"proposed"});
    log.record(&t.actor, "discovery.proposed", &t.id, record.clone());
    w.claims.insert(id.clone(), record);
    if w.config.study.is_some() {
        // No evaluator output is returned to the actor or projected into its context.
        // Grading failure aborts the owning transaction rather than silently retaining the claim.
        let grade = eyre::WrapErr::wrap_err(evaluate(w), AssessmentFault)?;
        let mut counts = json!({"claim":id,"direct":0,"indirect":0,"unsupported_true":0,"false_claims":0,
             "repeated":0,"supported":0,"excluded":0,"refuted":0});
        for r in grade["assessment"]["statements"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|r| r["claim"] == id)
        {
            let category = if r["correct"] == false {
                "false_claims"
            } else if r["witness"] == "unsupported" {
                "unsupported_true"
            } else if r["duplicate"] == true {
                "repeated"
            } else {
                r["witness"].as_str().unwrap()
            };
            counts[category] = json!(counts[category].as_u64().unwrap() + 1);
            if matches!(category, "direct" | "indirect") {
                let key = if r["negative"] == true {
                    "excluded"
                } else {
                    "supported"
                };
                counts[key] = json!(counts[key].as_u64().unwrap() + 1);
            }
            if r["refuted_by_citation"] == true {
                counts["refuted"] = json!(counts["refuted"].as_u64().unwrap() + 1);
            }
        }
        log.record(&t.actor, "discovery.assessed", &t.id, counts);
    }
    Ok(json!({"claim":id,"status":"proposed"}))
}

pub fn evaluate(w: &World) -> Result<Value> {
    let wheel = Wheel::new(w.config.seed);
    let mut supported = BTreeSet::new();
    let mut exclusions = BTreeSet::new();
    let mut repeated = 0;
    let mut claims = vec![];
    let mut assessments = vec![];
    let mut distinct = BTreeSet::new();
    for (id, c) in &w.claims {
        let d = &c["content"];
        let op = d["operation"]
            .as_str()
            .ok_or_else(|| eyre!("missing operation"))?;
        let table = wheel.maps[usize::from(op == "B")];
        let negative = d["kind"] == "exclude";
        let refs: Vec<String> = serde_json::from_value(d["evidence"].clone())?;
        let mut words = BTreeSet::new();
        let mut cited = vec![];
        for key in refs {
            let obs = &w.artifacts[&key]["content"];
            let word = obs["word"].as_str().ok_or_else(|| eyre!("missing word"))?;
            ensure!(wheel.observe(word)? == obs["bits"], "corrupt trace");
            words.insert(word);
            cited.push(obs);
        }
        let proof = w
            .config
            .study
            .as_ref()
            .map(|_| crate::evidence_support::prove(&cited, op))
            .transpose()?;
        let calibrated = words.iter().any(|s| s.starts_with("TTTTTTT"));
        let mut rows = vec![];
        let targets: [i8; 8] = serde_json::from_value(d["targets"].clone())?;
        for (i, y) in targets.into_iter().enumerate().filter(|(_, y)| *y >= 0) {
            let correct = (table[i] == y as usize) != negative;
            if let Some(certificate) = proof {
                let basis = certificate.basis(i, y as u8, negative);
                let refuted = certificate.basis(i, y as u8, !negative) != "unsupported";
                ensure!(
                    (basis == "unsupported" || correct) && (!refuted || !correct),
                    "inconsistent witness"
                );
                let duplicate =
                    correct && basis != "unsupported" && !distinct.insert((op, i, y, negative));
                assessments.push(json!({"claim":id,"owner":c["owner"],"operation":op,"state":i,"target":y,"negative":negative,
                   "correct":correct,"witness":basis,"duplicate":duplicate,"refuted_by_citation":refuted}));
            }
            let pattern = format!("{}{op}TT", "T".repeat(i));
            let witness = calibrated && words.iter().any(|w| w.starts_with(&pattern));
            let mut duplicate = false;
            if correct && witness {
                duplicate = if negative {
                    !exclusions.insert((op, i, y))
                } else {
                    !supported.insert((op, i, y))
                };
                repeated += usize::from(duplicate);
            }
            rows.push(json!({"state":i,"target":y,"correct":correct,"direct_witness":witness,"duplicate":duplicate}));
        }
        claims.push(json!({"id":id,"owner":c["owner"],"round":c["round"],"kind":d["kind"],"operation":op,"entries":rows}));
    }
    let mut result = json!({"protocol":VERSION,"ground_truth":{"sensor":wheel.ring,"A":wheel.maps[0],"B":wheel.maps[1]},
        "domain":16,"distinct_supported_edges":supported.len(),"distinct_supported_exclusions":exclusions.len(),
        "repeated_supported_statements":repeated,"complete":supported.len()==16,"claims":claims});
    if w.config.study.is_some() {
        let positives = distinct.iter().filter(|(_, _, _, n)| !*n).count();
        result["assessment"] = json!({"version":"permutation-1","statements":assessments,"supported":positives,
              "exclusions":distinct.len()-positives,"complete":positives==16});
    }
    Ok(result)
}
