mod audit;
mod branch;
mod calibration;
mod communication;
mod computation;
mod config;
mod engine;
mod evidence_support;
mod fixture;
mod fixture_lab;
mod fixture_wheel;
mod institution;
mod memory;
mod phase;
mod policy;
mod provider;
mod runtime;
mod scheduler;
mod science;
mod state;
mod store;
mod study;
mod telemetry;
mod wheel;
use clap::{Parser, Subcommand, ValueEnum};
use eyre::{Result, ensure};
use memory::Consolidator;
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
    /// Check the installed Pi versions, sandbox and worker protocol without inference.
    Doctor,
    /// Render a fresh opening or registered continuation without dispatch. Private, like a full export.
    Preview,
    /// Create a separate qualification ledger once, outside experiment branches.
    PhaseInit {
        manifest: PathBuf,
        #[arg(long)]
        ii_b: bool,
        #[arg(long, conflicts_with = "ii_b")]
        ii_c0: bool,
        #[arg(long, conflicts_with_all = ["ii_c0","ii_b"])]
        screen: bool,
    },
    /// Permanently close an inactive II-C.0 series.
    PhaseSeal,
    /// Show conservative cumulative trained-model admission and observed usage.
    PhaseStatus,
    /// Retain uncertain charges but free expired slots after checking the server is idle.
    PhaseRecover {
        #[arg(long)]
        backend: Option<String>,
        #[arg(long)]
        allow_loopback: bool,
    },
    /// Explicit direct HTTP controls. Use --db for the shared phase ledger.
    ProviderProbe {
        batch: PathBuf,
        #[arg(long)]
        backend: Option<String>,
        #[arg(long, default_value_t = 1)]
        slots: usize,
        #[arg(long)]
        allow_loopback: bool,
    },
    /// Validate a definition and initialize a new, exclusive experiment database.
    Create { config: PathBuf },
    /// Execute until suspension or the first terminal limit.
    #[command(visible_aliases = ["resume","start"])]
    Run {
        #[arg(long)]
        rounds: Option<u32>,
        /// Allow explicitly configured unauthenticated 127.0.0.1 inference.
        #[arg(long)]
        allow_loopback: bool,
        /// Required for measured model profiles. Shared by all runs and forks.
        #[arg(long)]
        phase: Option<PathBuf>,
    },
    /// Show summary, agent ID, agents, budget, usage, pending, messages, artifacts, claims, memories, config or state.
    Inspect {
        #[arg(default_value = "summary")]
        view: String,
        agent: Option<String>,
    },
    /// Queue a boundary control. Pause, wake and cancel require an agent id.
    Signal {
        action: Control,
        agent: Option<String>,
    },
    /// Stop new async admissions, wait for authorized work, return a verified checkpoint.
    Drain {
        #[arg(long, default_value_t = 120_000)]
        wait_ms: u64,
    },
    /// Extract recent private notes without an inference call.
    Consolidate,
    /// Assign a declared model at a suspended or initial boundary.
    Assign { agent: String, model: String },
    /// Write full event JSONL, or an offline OTLP JSON projection without message text.
    Export {
        #[arg(long)]
        otlp: bool,
    },
    /// List valid transaction boundaries (choose a nonterminal one).
    Checkpoints,
    /// Grade claims against the entire generated device domain.
    Evaluate,
    /// Execute one recorded synthetic Python artifact again without changing history.
    Reproduce { artifact: String },
    /// Copy a verified prefix. Repeat --edit for each JSON intervention.
    Branch {
        destination: PathBuf,
        #[arg(long)]
        at: Option<i64>,
        #[arg(long, default_value_t = 0)]
        sample: u64,
        #[arg(long)]
        edit: Vec<String>,
        /// Optional prospective completion policy file for a matched II-B treatment.
        #[arg(long)]
        allowances: Option<PathBuf>,
        /// Count a new series stage without charging the historical prefix.
        #[arg(long)]
        stage: Option<String>,
        /// Admit separately checked supplementary computation references on a wheel branch.
        #[arg(long)]
        typed_evidence: bool,
        /// Prospective eligible-history projection, preserving the authoritative prefix.
        #[arg(long)]
        history: Option<calibration::History>,
        /// Clarified discover schema. This does not change the evidence predicate.
        #[arg(long)]
        clarified: bool,
        /// In the clarified interface, list the existing A and B choices in the operation field.
        #[arg(long)]
        operation_enum: bool,
    },
    /// Verify the chain, replay projections and reconcile charges and exposures.
    Verify {
        #[arg(long)]
        input: Option<PathBuf>,
    },
    /// Inspect the linked evidence for one message (m...) or request (q...).
    Trace { key: String },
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
    let npm = fs::read(root().join("package-lock.json"))?;
    let lock: Value = serde_json::from_slice(&npm)?;
    let mut versions = serde_json::Map::new();
    for package in ["pi-coding-agent", "pi-ai", "pi-schema"] {
        let path = format!("node_modules/@earendil-works/{package}");
        let spec: Value =
            serde_json::from_slice(&fs::read(root().join(&path).join("package.json"))?)?;
        ensure!(
            spec["version"].is_string() && spec["version"] == lock["packages"][&path]["version"],
            "Pi installation differs from lock file"
        );
        versions.insert(package.to_string(), spec["version"].clone());
    }
    Ok(json!({"version":env!("CARGO_PKG_VERSION"),
        "os":std::env::consts::OS,"arch":std::env::consts::ARCH,
        "binary":hash(fs::read(std::env::current_exe()?)?),
        "worker":hash(fs::read(root().join("dist/worker.js"))?),
        "cargo":hash(include_bytes!("../../../Cargo.lock")),
        "npm":hash(npm),"pi":versions,"sqlite":rusqlite::version()}))
}
#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<()> {
    let cli = Cli::parse();
    let path = &cli.db;
    let result = match cli.command {
        Action::PhaseInit {
            manifest,
            ii_b,
            ii_c0,
            screen,
        } => {
            let manifest = serde_json::from_slice(&fs::read(manifest)?)?;
            if screen {
                phase::Phase::init_screen(path, manifest)?
            } else if ii_c0 {
                phase::Phase::init_c0(path, manifest)?
            } else {
                phase::Phase::init(path, manifest, ii_b)?
            }
        }
        Action::PhaseSeal => phase::Phase::open(path)?.seal()?,
        Action::PhaseRecover {
            allow_loopback,
            backend,
        } => {
            ensure!(allow_loopback, "phase recovery requires --allow-loopback");
            let mut p = phase::Phase::open_for_recovery(path)?;
            p.select(backend.as_deref())?;
            provider::recover(&p).await?
        }
        Action::PhaseStatus => phase::Phase::open(path)?.status()?,
        Action::ProviderProbe {
            batch,
            backend,
            slots,
            allow_loopback,
        } => {
            ensure!(allow_loopback, "direct probe requires --allow-loopback");
            let cases = serde_json::from_slice(&fs::read(batch)?)?;
            let mut p = phase::Phase::open(path)?;
            p.select(backend.as_deref())?;
            p.begin()?;
            let mut result = provider::probes(&p, cases, slots).await?;
            p.end()?;
            result["ledger"] = p.status()?;
            result
        }
        Action::Preview => {
            engine::preview(
                Store::open(path)?.replay(None)?,
                &runtime::Pi::new(&root(), false)?,
            )
            .await?
        }
        Action::Doctor => {
            let pi = runtime::Pi::new(&root(), false)?;
            let result = tokio::time::timeout(
                std::time::Duration::from_secs(15),
                pi.sandbox().args(["/app/worker.mjs", "--doctor"]).output(),
            )
            .await??;
            ensure!(
                result.status.success(),
                "sandboxed worker initialization failed"
            );
            let report: Value = serde_json::from_slice(&result.stdout)?;
            let mut expected = config::TOOLS.to_vec();
            expected.sort_unstable();
            ensure!(
                report["tools"] == json!(expected)
                    && report["session"] == true
                    && report["offline"] == true
                    && report["cwd"] == "/work",
                "worker protocol mismatch"
            );
            json!({"sandbox":report,"provenance":provenance()?})
        }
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
            phase,
            allow_loopback,
        } => {
            let _guard = Store::lock(path)?;
            let db = Store::open(path)?;
            let w = db.replay(None)?;
            ensure!(
                allow_loopback || w.config.models.values().all(|m| m.loopback_port.is_none()),
                "local inference requires --allow-loopback"
            );
            let mut pi = runtime::Pi::new(&root(), allow_loopback)?;
            if w.config.models.values().any(|m| m.llama.is_some()) {
                let p = phase::Phase::open(
                    &phase.ok_or_else(|| eyre::eyre!("measured profile requires --phase"))?,
                )?;
                if p.budget
                    || (p.swift
                        && w.config
                            .study
                            .as_ref()
                            .is_some_and(|s| phase::swift::inherited(&s.stage)))
                {
                    ensure!(
                        phase::inkling::matched(&w.lineage),
                        "unmatched diagnostic lineage"
                    );
                }
                pi.bind_phase(p, &w.config).await?;
            } else {
                ensure!(phase.is_none(), "phase ledger requires a measured profile");
            }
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
        Action::Drain { wait_ms } => scheduler::drain(path, wait_ms).await?,
        Action::Signal { action, agent } => {
            let db = Store::open(path)?;
            let w = db.replay(None)?;
            ensure!(
                matches!(w.status.as_str(), "created" | "suspended" | "running"),
                "run is terminal"
            );
            ensure!(
                match action {
                    Control::Suspend | Control::Stop => agent.is_none(),
                    _ => agent.as_ref().is_some_and(|id| w.agents.contains_key(id)),
                },
                "invalid control target"
            );
            json!({"queued":db.signal(&format!("{action:?}").to_lowercase(),agent.as_deref())?})
        }
        Action::Inspect { ref view, .. } if view == "usage" => {
            telemetry::usage(&Store::open(path)?.events(None)?)?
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
        Action::Reproduce { artifact } => {
            let w = audit::verify(&Store::open(path)?.events(None)?)?;
            computation::reproduce(&w, &artifact)?
        }
        Action::Evaluate => science::evaluate(&Store::open(path)?.replay(None)?)?,
        Action::Checkpoints => branch::checkpoints(&Store::open(path)?.events(None)?),
        Action::Branch {
            destination,
            at,
            edit,
            allowances,
            stage,
            typed_evidence,
            history,
            clarified,
            operation_enum,
            sample,
        } => {
            let edits = edit
                .iter()
                .map(|s| serde_json::from_str(s))
                .collect::<serde_json::Result<Vec<_>>>()?;
            let treatment = allowances
                .map(|file| -> Result<_> { Ok(serde_json::from_slice(&fs::read(file)?)?) })
                .transpose()?;
            branch::fork(
                &Store::open(path)?,
                &destination,
                at,
                edits,
                sample,
                branch::Treatment {
                    allowances: treatment,
                    stage,
                    typed_evidence,
                    history,
                    clarified,
                    operation_enum,
                },
            )?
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
