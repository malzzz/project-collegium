mod audit;
mod branch;
mod fixture_lab;
mod memory;
mod science;
mod telemetry;
use memory::Consolidator;
mod communication;
mod config;
mod engine;
mod fixture;
mod policy;
mod runtime;
mod state;
mod store;
use clap::{Parser, Subcommand, ValueEnum};
use eyre::{Result, ensure};
use serde_json::{Value, json};
use state::World;
use std::{fs, path::PathBuf};
use store::{Log, Store, hash};

#[derive(Parser)]
#[command(version, about = "Run a bounded synthetic Pi research institution")]
struct Cli {
    #[arg(long, global = true, default_value = "runs/local.sqlite")]
    db: PathBuf,
    #[command(subcommand)]
    command: Action,
}
#[derive(Subcommand)]
enum Action {
    Create {
        config: PathBuf,
    },
    #[command(alias = "resume", alias = "start")]
    Run {
        #[arg(long)]
        rounds: Option<u32>,
        #[arg(long)]
        allow_loopback: bool,
    },
    Inspect {
        #[arg(default_value = "summary")]
        view: String,
        agent: Option<String>,
    },
    Signal {
        action: Control,
        agent: Option<String>,
    },
    /// Extract recent private notes without an inference call.
    Consolidate,
    /// Assign a declared model at a suspended or initial boundary.
    Assign {
        agent: String,
        model: String,
    },
    Export {
        #[arg(long)]
        otlp: bool,
    },
    /// List valid transaction boundaries (choose a nonterminal one).
    Checkpoints,
    /// Grade claims against the entire generated device domain.
    Evaluate,
    /// Copy a verified prefix. Repeat --edit for each JSON intervention.
    Branch {
        destination: PathBuf,
        #[arg(long)]
        at: Option<i64>,
        #[arg(long, default_value_t = 0)]
        sample: u64,
        #[arg(long)]
        edit: Vec<String>,
    },
    Verify {
        #[arg(long)]
        input: Option<PathBuf>,
    },
    Trace {
        key: String,
    },
}
#[derive(Clone, ValueEnum, Debug)]
enum Control {
    Suspend,
    Stop,
    Pause,
    Cancel,
    Wake,
}
fn summary(w: &World) -> Value {
    json!({"name":w.config.name,"status":w.status,"round":w.round,"requests":w.requests,
       "failed_agents":w.agents.iter().filter(|(_,a)|a.failed).map(|(id,_)|id).collect::<Vec<_>>(),
       "spent":w.agents.values().map(|a|a.wallet.spent).sum::<u64>(),"agents":w.agents.len(),
       "turns":w.agents.values().map(|a|a.turns).sum::<u32>(),"pending":w.pending.len(),
       "messages":w.messages.len(),"claims":w.claims.len(),"artifacts":w.artifacts.len()})
}
fn root() -> PathBuf {
    std::env::var_os("COLLEGIUM_ROOT")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../.."))
}
fn provenance() -> Result<Value> {
    Ok(json!({"version":env!("CARGO_PKG_VERSION"),
        "os":std::env::consts::OS,"arch":std::env::consts::ARCH,
        "binary":hash(fs::read(std::env::current_exe()?)?),
        "worker":hash(fs::read(root().join("dist/worker.js"))?),
        "cargo":hash(include_bytes!("../../../Cargo.lock")),
        "npm":hash(fs::read(root().join("package-lock.json"))?),
        "pi":"1.10.0"}))
}
#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<()> {
    let cli = Cli::parse();
    let path = &cli.db;
    let result = match cli.command {
        Action::Create { config } => {
            let mut log = Log::default();
            let w = World::new(
                serde_json::from_slice(&fs::read(config)?)?,
                provenance()?,
                &mut log,
            )?;
            let db = Store::create(path)?;
            db.commit(&mut Value::Null, &w, log)?;
            summary(&w)
        }
        Action::Run {
            rounds,
            allow_loopback,
        } => {
            let _guard = Store::lock(path)?;
            let db = Store::open(path)?;
            let w = db.replay(None)?;
            ensure!(
                allow_loopback || w.config.models.values().all(|m| m.loopback_port.is_none()),
                "local inference requires --allow-loopback"
            );
            let pi = runtime::Pi::new(&root(), allow_loopback)?;
            summary(&engine::run(&db, &pi, rounds).await?)
        }
        action @ (Action::Consolidate | Action::Assign { .. }) => {
            let _guard = Store::lock(path)?;
            let db = Store::open(path)?;
            let mut w = db.replay(None)?;
            ensure!(
                w.pending.is_empty() && matches!(w.status.as_str(), "created" | "suspended"),
                "requires a stopped, resumable boundary"
            );
            let mut before = serde_json::to_value(&w)?;
            let mut log = Log::default();
            let value = if let Action::Assign { agent, model } = action {
                ensure!(
                    w.agents.contains_key(&agent) && w.config.models.contains_key(&model),
                    "unknown member or model"
                );
                let old = w.config.model(&agent).clone();
                w.config
                    .population
                    .iter_mut()
                    .find(|m| m.id == agent)
                    .unwrap()
                    .model = Some(model);
                let data = json!({"previous":old,"model":w.config.model(&agent),"config_hash":hash(serde_json::to_vec(&w.config)?)});
                log.push(Some(&agent), "model.changed", None, data.clone());
                data
            } else {
                json!({"consolidated":memory::Extractive.consolidate(&mut w,&mut log)?})
            };
            db.commit(&mut before, &w, log)?;
            value
        }
        Action::Signal { action, agent } => {
            let db = Store::open(path)?;
            let w = db.replay(None)?;
            ensure!(
                match action {
                    Control::Suspend | Control::Stop => agent.is_none(),
                    _ => agent.as_ref().is_some_and(|id| w.agents.contains_key(id)),
                },
                "invalid control target"
            );
            json!({"queued":db.signal(&format!("{action:?}").to_lowercase(),agent.as_deref())?})
        }
        Action::Inspect { view, agent } => {
            let w = Store::open(path)?.replay(None)?;
            match view.as_str() {
                "summary" => summary(&w),
                "budget" => json!(
                    w.agents
                        .iter()
                        .map(|(k, a)| (k, &a.wallet))
                        .collect::<std::collections::BTreeMap<_, _>>()
                ),
                "agent" => json!(
                    w.agents
                        .get(&agent.unwrap_or_default())
                        .ok_or_else(|| eyre::eyre!("unknown agent"))?
                ),
                "state" => json!(w),
                _ => serde_json::to_value(w)?
                    .get(view)
                    .cloned()
                    .ok_or_else(|| eyre::eyre!("unknown view"))?,
            }
        }
        Action::Export { otlp: true } => telemetry::project(&Store::open(path)?.events(None)?)?,
        Action::Export { otlp: false } => {
            for e in Store::open(path)?.events(None)? {
                println!("{}", serde_json::to_string(&e)?);
            }
            return Ok(());
        }
        Action::Evaluate => science::evaluate(&Store::open(path)?.replay(None)?)?,
        Action::Checkpoints => branch::checkpoints(&Store::open(path)?.events(None)?),
        Action::Branch {
            destination,
            at,
            edit,
            sample,
        } => {
            let edits = edit
                .iter()
                .map(|s| serde_json::from_str(s))
                .collect::<serde_json::Result<Vec<_>>>()?;
            branch::fork(&Store::open(path)?, &destination, at, edits, sample)?
        }
        Action::Trace { key } => audit::trace(&Store::open(path)?.events(None)?, &key)?,
        Action::Verify { input } => {
            let events = if let Some(input) = input {
                audit::load(&input)?
            } else {
                Store::open(path)?.events(None)?
            };
            let w = audit::verify(&events)?;
            json!({"verified":events.len(),"hash":events.last().unwrap().hash,"summary":summary(&w)})
        }
    };
    println!("{}", serde_json::to_string_pretty(&result)?);
    Ok(())
}

#[cfg(test)]
mod tests;
