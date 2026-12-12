//! Bounded ordering over eligible tickets. Ranking never grants authority.
use super::{Ready, Schedule};
use crate::{
    engine::funding,
    state::{Fund, World},
    store::{Log, now},
};
use serde_json::{Value, json};
use std::collections::BTreeMap;

pub(super) struct Candidate {
    id: String,
    fund: Fund,
    age: u32,
    wait_ms: i64,
    priority: u32,
    ordinal: usize,
}

pub(super) trait Ranking {
    fn version(&self) -> &'static str;
    fn select<'a>(&self, pool: &'a [Candidate], index: u32) -> (&'a Candidate, &'static str);
}

impl Ranking for Schedule {
    fn version(&self) -> &'static str {
        match self {
            Self::S0 => "S0/1",
            Self::S1 => "S1/1",
            Self::S2 => "S2/1",
            Self::S3 => "S3/1",
        }
    }
    fn select<'a>(&self, pool: &'a [Candidate], index: u32) -> (&'a Candidate, &'static str) {
        let fifo = |c: &&Candidate| (c.age, std::cmp::Reverse(c.ordinal));
        let oldest = pool.iter().max_by_key(fifo).unwrap();
        match self {
            Schedule::S2 if oldest.age >= 2 * (pool.len() as u32) => (oldest, "aged"),
            Schedule::S2 => (
                pool.iter().max_by_key(|c| (c.priority, fifo(c))).unwrap(),
                "priority",
            ),
            Schedule::S3 if index.is_multiple_of(2) => pool
                .iter()
                .filter(|c| c.fund != Fund::Regular)
                .max_by_key(fifo)
                .map_or((oldest, "fair"), |x| (x, "protected")),
            _ => (oldest, "fair"),
        }
    }
}

pub(super) fn collect(
    w: &mut World,
    until: &BTreeMap<String, u32>,
    log: &mut Log,
) -> Vec<Candidate> {
    let time = now();
    let mut candidates = vec![];
    for (ordinal, member) in w.config.population.iter().enumerate() {
        let id = &member.id;
        let a = &w.agents[id];
        let blocked = !crate::institution::due(w, id)
            || a.inactive()
            || a.suspended
            || a.next_round > w.round
            || a.turns >= until[id]
            || w.pending.iter().any(|t| &t.actor == id);
        let fund = funding(w, id);
        if blocked || fund.is_none() {
            let was_ready = a.ready.is_some();
            if !blocked && !a.unfunded {
                log.push(
                    Some(id),
                    "budget.exhausted",
                    None,
                    json!({"cap":crate::engine::hold(w,id),"wallet":a.wallet}),
                );
                w.agents.get_mut(id).unwrap().unfunded = true;
            }
            if was_ready {
                log.push(
                    Some(id),
                    "agent.deferred",
                    None,
                    json!({"reason":if fund.is_none(){"unfunded"}else{"inactive"}}),
                );
                w.agents.get_mut(id).unwrap().ready = None;
            }
            continue;
        }
        let urgency = w
            .messages
            .values()
            .filter_map(|m| {
                m.routes
                    .get(id)
                    .filter(|r| r.status == crate::communication::Status::Delivered)
                    .map(|r| {
                        if r.requested || m.mode == "steer" {
                            2
                        } else {
                            1
                        }
                    })
            })
            .max()
            .unwrap_or(0);
        let a = w.agents.get_mut(id).unwrap();
        a.unfunded = false;
        let ready = a.ready.get_or_insert_with(|| {
            log.push(
                Some(id),
                "agent.ready",
                None,
                json!({"round":w.round,"turn":a.turns,"since":time,"admissions":w.requests}),
            );
            Ready {
                since: time,
                admissions: w.requests,
            }
        });
        candidates.push(Candidate {
            id: id.clone(),
            fund: fund.unwrap(),
            ordinal,
            age: w.requests - ready.admissions,
            wait_ms: (time - ready.since).max(0),
            priority: urgency + a.priority.min(3),
        });
    }
    candidates
}

pub(super) fn grant(
    w: &mut World,
    pool: &[Candidate],
    active: usize,
    log: &mut Log,
    policy: &impl Ranking,
) -> eyre::Result<()> {
    let (choice, reason) = policy.select(pool, w.requests);
    eyre::ensure!(
        pool.iter().any(|x| std::ptr::eq(x, choice))
            && active < w.config.limits.parallelism
            && w.agents[&choice.id].ready.is_some()
            && funding(w, &choice.id) == Some(choice.fund)
            && !w.pending.iter().any(|t| t.actor == choice.id),
        "ineligible policy selection"
    );
    let ticket = format!("q{}", w.requests + 1);
    let id = &choice.id;
    let options:Vec<Value>=pool.iter().map(|c|json!({
        "id":c.id,"cost":crate::engine::hold(w,&c.id),"wallet":w.agents[&c.id].wallet,"fund":c.fund,
        "protected":c.fund!=Fund::Regular,"priority":c.priority,"age":c.age,"wait_ms":c.wait_ms,
        "reason":if c.id==*id{reason}else{"policy_queue"}
    })).collect();
    log.record(id,"scheduler.decision",&ticket,json!({"policy":policy.version(),
         "selected":id,"eligible":options,"active":active,"physical_free":w.config.limits.parallelism-active,
         "priority":choice.priority,"age":choice.age,"wait_ms":choice.wait_ms,"reason":reason,
         "turn":w.agents[id].turns,"round":w.round}));
    let a = w.agents.get_mut(id).unwrap();
    a.ready = None;
    crate::engine::admit(w, id, choice.fund, log);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn finite_bypass_under_continuous_demand() {
        for policy in [Schedule::S1, Schedule::S2, Schedule::S3] {
            let mut pool: Vec<_> = (0..12)
                .map(|ordinal| Candidate {
                    id: ordinal.to_string(),
                    ordinal,
                    age: 0,
                    wait_ms: 0,
                    priority: if ordinal < 3 { 5 } else { 0 },
                    fund: if ordinal == 11 {
                        Fund::Personal
                    } else {
                        Fund::Regular
                    },
                })
                .collect();
            let mut counts = [0; 12];
            for i in 0..240 {
                let (pick, reason) = policy.select(&pool, i);
                let k = pick.ordinal;
                if policy == Schedule::S3 && i % 2 == 0 {
                    assert_eq!(reason, "protected");
                    assert_eq!(k, 11);
                }
                counts[k] += 1;
                for member in &mut pool {
                    member.age = if member.ordinal == k {
                        0
                    } else {
                        member.age + 1
                    };
                    assert!(member.age <= 36, "{policy:?} starved {}", member.id);
                }
            }
            assert!(counts.iter().all(|v| *v > 0));
            if policy == Schedule::S1 {
                assert_eq!(counts, [20; 12]);
            }
        }
    }
}
