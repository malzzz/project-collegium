//! Independent evidence certificate for wheel claims. Only cited sensor
//! strings and the public permutation constraint enter the proof.
use eyre::{Result, ensure};
use serde_json::Value;

#[derive(Debug, Clone, Copy)]
pub struct Certificate {
    possible: [u8; 8],
    direct: u8,
}

impl Certificate {
    pub fn basis(self, i: usize, y: u8, negative: bool) -> &'static str {
        let allowed = self.possible[i];
        let proves = if negative {
            allowed & (1 << y) == 0
        } else {
            allowed == 1 << y
        };
        if !proves {
            "unsupported"
        } else if self.direct & (1 << i) != 0 {
            "direct"
        } else {
            "indirect"
        }
    }
}

// Reachability in the subset DP represents perfect matchings of an 8x8
// bipartite graph. Force one edge to ask if any completion still admits it.
fn feasible(masks: &[u8; 8], i: usize, target: u8) -> bool {
    let mut states = [false; 256];
    states[0] = true;
    for (j, &mask) in masks.iter().enumerate() {
        let permitted = if j == i { mask & (1 << target) } else { mask };
        let mut next = [false; 256];
        for (used, &reached) in states.iter().enumerate() {
            if !reached {
                continue;
            }
            let mut remaining = permitted & !(used as u8);
            while remaining != 0 {
                let bit = 1usize << remaining.trailing_zeros();
                next[used | bit] = true;
                remaining &= remaining - 1;
            }
        }
        states = next;
    }
    states[255]
}

pub fn prove(cited: &[&Value], operation: &str) -> Result<Certificate> {
    let mut masks = [u8::MAX; 8];
    let mut direct = 0;
    let ring = cited.iter().find_map(|v| {
        v["word"]
            .as_str()?
            .starts_with("TTTTTTT")
            .then(|| v["bits"].as_str()?.get(..8))
            .flatten()
    });
    let Some(ring) = ring else {
        return Ok(Certificate {
            possible: masks,
            direct,
        });
    };
    let ring = ring.repeat(2);
    for trace in cited {
        let word = trace["word"].as_str().unwrap_or_default();
        let start = word.bytes().take_while(|&c| c == b'T').count();
        let Some(rest) = word[start..].strip_prefix(operation) else {
            continue;
        };
        let width = 1 + rest.bytes().take(2).take_while(|&c| c == b'T').count();
        let Some(bits) = trace["bits"]
            .as_str()
            .and_then(|b| b.get(start + 1..start + 1 + width))
        else {
            eyre::bail!("short sensor sequence")
        };
        let i = start % 8;
        for target in 0..8 {
            if &ring[target..target + width] != bits {
                masks[i] &= !(1 << target)
            }
        }
        if width == 3 {
            direct |= 1 << i;
        }
    }
    let possible = std::array::from_fn(|i| {
        (0u8..8)
            .filter(|&y| feasible(&masks, i, y))
            .fold(0, |a, v| a | (1 << v))
    });
    ensure!(!possible.contains(&0), "inconsistent cited evidence");
    Ok(Certificate { possible, direct })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    #[test]
    fn missing_item_is_forced_only_after_seven_distinct_observations() -> Result<()> {
        let ring = "00010111".repeat(2);
        let mut data = vec![json!({"word":"TTTTTTT","bits":&ring[..8]})];
        for i in 0..7 {
            let prefix = "T".repeat(i);
            data.push(json!({"word":format!("{prefix}ATT"),"bits":format!("{}{}",&ring[..i+1],&ring[i..i+3])}));
        }
        let cited: Vec<_> = data.iter().collect();
        let partial = prove(&cited[..7], "A")?;
        assert_eq!(partial.basis(7, 7, false), "unsupported");
        assert_eq!(partial.basis(7, 3, true), "indirect");
        let full = prove(&cited, "A")?;
        assert_eq!(full.basis(7, 7, false), "indirect");
        assert_eq!(full.basis(0, 0, false), "direct");
        assert_eq!(prove(&cited, "B")?.basis(7, 7, false), "unsupported");
        Ok(())
    }
}
