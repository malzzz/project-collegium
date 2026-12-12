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
    Ok(json!({"claim":id,"status":"proposed"}))
}

pub fn evaluate(w: &World) -> Result<Value> {
    let wheel = Wheel::new(w.config.seed);
    let mut supported = BTreeSet::new();
    let mut exclusions = BTreeSet::new();
    let mut repeated = 0;
    let mut claims = vec![];
    for (id, c) in &w.claims {
        let d = &c["content"];
        let op = d["operation"]
            .as_str()
            .ok_or_else(|| eyre!("missing operation"))?;
        let table = wheel.maps[usize::from(op == "B")];
        let negative = d["kind"] == "exclude";
        let refs: Vec<String> = serde_json::from_value(d["evidence"].clone())?;
        let mut words = BTreeSet::new();
        for key in refs {
            let obs = &w.artifacts[&key]["content"];
            let word = obs["word"].as_str().ok_or_else(|| eyre!("missing word"))?;
            ensure!(wheel.observe(word)? == obs["bits"], "corrupt trace");
            words.insert(word);
        }
        let calibrated = words.iter().any(|s| s.starts_with("TTTTTTT"));
        let mut rows = vec![];
        let targets: [i8; 8] = serde_json::from_value(d["targets"].clone())?;
        for (i, y) in targets.into_iter().enumerate().filter(|(_, y)| *y >= 0) {
            let correct = (table[i] == y as usize) != negative;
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
    Ok(
        json!({"protocol":VERSION,"ground_truth":{"sensor":wheel.ring,"A":wheel.maps[0],"B":wheel.maps[1]},
        "domain":16,"distinct_supported_edges":supported.len(),"distinct_supported_exclusions":exclusions.len(),
        "repeated_supported_statements":repeated,"complete":supported.len()==16,"claims":claims}),
    )
}
