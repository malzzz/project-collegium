use super::*;
use crate::{
    communication::{self as mail, Status},
    config::*,
    state::{Fund, Ticket},
};

fn lab() -> World {
    let cfg: Config =
        serde_json::from_str(include_str!("../../../configs/institution.json")).unwrap();
    World::new(cfg, Value::Null, &mut Log::default()).unwrap()
}
fn act(w: &mut World, id: &str, name: &str, args: Value) -> Value {
    let t = Ticket {
        id: "q1".into(),
        actor: id.into(),
        cap: 10000,
        fund: Fund::Regular,
        selected: vec![],
        retrieved: vec![],
    };
    policy::apply(
        w,
        &t,
        &mut Log::default(),
        json!({"call":"x","name":name,"args":args}),
    )
    .unwrap();
    w.check().unwrap();
    w.agents[id].receipts.last().unwrap().clone()
}
fn send(w: &mut World, from: &str, to: &str, key: &str) -> bool {
    act(
        w,
        from,
        "send",
        json!({"key":key,"to":to,"text":"x","kind":"negative"}),
    )["ok"]
        == true
}
#[test]
fn management_cannot_confiscate_or_invent_funds() {
    let mut w = lab();
    let before = serde_json::to_value(&w.agents["a1"].wallet).unwrap();
    for (actor, target, pool, amount) in [
        ("a1", "a2", "regular", 1),
        ("director", "a2", "regular", 10),
        ("lead-a", "b1", "regular", 100),
        ("lead-a", "a1", "personal", 3),
        ("lead-a", "a1", "exploration", 500),
        ("lead-a", "a1", "regular", 20001),
    ] {
        assert_eq!(
            act(
                &mut w,
                actor,
                "allocate",
                json!({"target":target,"amount":amount,"pool":pool})
            )["ok"],
            false
        );
    }
    assert_eq!(
        serde_json::to_value(&w.agents["a1"].wallet).unwrap(),
        before
    );
    assert!(send(&mut w, "lead-a", "a1", "grant"));
    assert_eq!(w.agents["a1"].wallet.regular, before["regular"]);
    assert_eq!(
        act(
            &mut w,
            "lead-a",
            "allocate",
            json!({"target":"a1","amount":10000,"pool":"group"})
        )["ok"],
        true
    );
    assert_eq!(w.agents["a1"].wallet.exploration, 10000);
    assert_eq!(w.agents["a1"].wallet.personal, 10000);
    assert_eq!(
        act(
            &mut w,
            "lead-a",
            "allocate",
            json!({"target":"a2","from":"a1","amount":1000})
        )["ok"],
        true
    );
    assert_eq!(w.agents["a1"].wallet.personal, 10000);
    w.config.allocation.managed = false;
    assert_eq!(
        act(
            &mut w,
            "lead-a",
            "allocate",
            json!({"target":"a2","amount":1})
        )["ok"],
        false
    );
}
#[test]
fn topology_and_duplicate_admission() {
    let mut w = lab();
    w.config.communication.channel = Channel::Isolated;
    assert!(!send(&mut w, "a1", "lead-a", "x"));
    w.config.communication.channel = Channel::Hierarchy;
    assert!(!send(&mut w, "a1", "a2", "x"));
    assert!(send(&mut w, "a1", "lead-a", "x"));
    assert!(send(&mut w, "a1", "lead-a", "x"));
    assert_eq!(w.agents["a1"].sent, 1);
    w.config.communication.channel = Channel::Group;
    assert!(!send(&mut w, "a1", "a2", "x"));
    assert!(send(&mut w, "a1", "a2", "y"));
    assert!(!send(&mut w, "a1", "b2", "z"));
    w.config.communication.channel = Channel::Federated;
    w.config.communication.cross = vec![["a".into(), "b".into()]];
    assert!(send(&mut w, "a1", "b2", "z"));
    assert!(!send(&mut w, "b2", "a1", "z"));
    w.config.communication.channel = Channel::Open;
    assert!(send(&mut w, "b2", "all", "b"));
    assert_eq!(w.messages["m00000004"].routes.len(), 10);
    w.config.limits.messages = 4;
    assert!(!send(&mut w, "b2", "a2", "blocked"));
    assert_eq!(w.messages.len(), 4);
}
#[test]
fn attention_is_bounded_and_passive_mail_requires_explicit_retrieval() {
    let mut w = lab();
    w.config.communication.width = 1;
    for (key, text, mode, p) in [
        ("1", "later", "passive", 10),
        ("2", "first", "deferred", 2),
        ("3", "second", "deferred", 5),
        ("4", "independent", "deferred", 1),
    ] {
        assert_eq!(
            act(
                &mut w,
                "a1",
                "send",
                json!({"key":key,"to":"a2","text":text,"kind":"observation","priority":p,"mode":mode})
            )["ok"],
            true
        );
    }
    let choose = |w: &World, p: Attention| mail::choose(w, "a2", "t", &p, &mut Log::default());
    assert!(choose(&w, Attention::Fifo).is_empty());
    w.round = 1;
    mail::deliver(&mut w, &mut Log::default());
    assert!(choose(&w, Attention::Manual).is_empty());
    assert_eq!(choose(&w, Attention::Fifo), ["m00000002"]);
    assert_eq!(choose(&w, Attention::Priority), ["m00000003"]);
    assert_eq!(choose(&w, Attention::Relevance), ["m00000004"]);
    assert_eq!(
        act(
            &mut w,
            "a2",
            "attend",
            json!({"action":"examine","id":"m00000001"})
        )["ok"],
        true
    );
    assert_eq!(choose(&w, Attention::Manual), ["m00000001"]);
    mail::acknowledge(
        &mut w,
        "a2",
        &["m00000001".into()],
        "t",
        &mut Log::default(),
    );
    for (action, id) in [
        ("forward", "m00000001"),
        ("clarify", "m00000001"),
        ("defer", "m00000002"),
        ("store", "m00000003"),
        ("ignore", "m00000004"),
    ] {
        assert_eq!(
            act(
                &mut w,
                "a2",
                "attend",
                json!({"id":id,"action":action,"target":"a3"})
            )["ok"],
            true
        );
    }
    assert_eq!(w.messages["m00000004"].routes["a2"].status, Status::Ignored);
    assert!(choose(&w, Attention::Fifo).is_empty());
}
#[test]
fn exchange_search_is_selective() {
    let mut w = lab();
    w.config.communication.channel = Channel::Exchange;
    assert!(send(&mut w, "b2", "exchange", "x"));
    assert!(w.messages["m00000001"].routes.is_empty());
    w.round = 1;
    let mut log = Log::default();
    assert_eq!(
        mail::search(&mut w, "a1", "q", "absent", &mut log).unwrap()["requested"],
        json!([])
    );
    assert_eq!(
        mail::search(&mut w, "a1", "q", "x", &mut log).unwrap()["requested"],
        json!(["m00000001"])
    );
    assert_eq!(w.messages["m00000001"].routes.len(), 1);
}

#[test]
fn asymmetric_memory_and_private_workspace() {
    use memory::{ArtifactRetrieval, PersistentMemory, Scoped, Workspace};
    let mut w = lab();
    w.config.memory.scopes = vec!["group".into(), "personal".into(), "institution".into()];
    w.config.memory.readers = Some(vec!["a1".into(), "a2".into(), "b1".into()]);
    w.config.memory.writers = Some(vec!["a1".into()]);
    w.config
        .profiles
        .get_mut("researcher")
        .unwrap()
        .tools
        .extend(["remember", "archive", "retrieve"].map(String::from));
    for scope in ["group", "personal", "institution"] {
        let args = json!({"text":"unpublished","scope":scope});
        assert_eq!(act(&mut w, "a1", "remember", args.clone())["ok"], true);
        assert_eq!(act(&mut w, "a2", "remember", args)["ok"], false);
    }
    w.round = 1;
    let count = |w: &World, id: &str| Scoped.retrieve(w, id, None, "unpub").len();
    assert_eq!(count(&w, "a1"), 3);
    assert_eq!(count(&w, "a2"), 2);
    assert_eq!(count(&w, "a3"), 0);
    assert_eq!(count(&w, "b1"), 0);
    w.config.communication.channel = Channel::Open;
    assert_eq!(count(&w, "b1"), 1);
    w.config.memory.scopes.clear();
    assert_eq!(count(&w, "a1"), 0);
    let saved = act(
        &mut w,
        "a1",
        "archive",
        json!({"name":"first","text":"my data"}),
    );
    let key = saved["result"]["id"].as_str().unwrap();
    assert!(Workspace.retrieve(&w, "a2", key).is_err());
    let sent = act(
        &mut w,
        "a1",
        "send",
        json!({"to":"a2","key":"s","refs":[key],"kind":"experiment","text":"experiment"}),
    );
    w.round = 2;
    mail::deliver(&mut w, &mut Log::default());
    assert!(Workspace.retrieve(&w, "a2", key).is_err());
    mail::acknowledge(
        &mut w,
        "a2",
        &[sent["result"]["message"].as_str().unwrap().into()],
        "q",
        &mut Log::default(),
    );
    assert_eq!(
        Workspace.retrieve(&w, "a2", key).unwrap()["content"],
        "my data"
    );
    assert!(Workspace.retrieve(&w, "a3", key).is_err());
}

#[test]
fn evidence_must_be_available_and_review_independent() {
    let mut w = lab();
    w.config.evaluation = science::VERSION.into();
    w.config
        .profiles
        .get_mut("researcher")
        .unwrap()
        .tools
        .extend(["probe", "claim", "review"].map(String::from));
    let sample = act(&mut w, "a1", "probe", json!({"x":1,"y":0}));
    assert_eq!(
        act(&mut w, "a1", "probe", json!({"x":101,"y":0}))["ok"],
        false
    );
    let draft =
        json!({"coeff":[0,0,0],"text":"unsupported","evidence":[sample["result"]["artifact"]]});
    assert_eq!(act(&mut w, "a2", "claim", draft.clone())["ok"], false);
    let c = act(&mut w, "a1", "claim", draft);
    let claim = &c["result"]["claim"];
    let v = json!({"claim":claim,"coeff":[0,0,0],"text":"accept"});
    assert_eq!(act(&mut w, "a1", "review", v.clone())["ok"], false);
    w.config.profiles.get_mut("researcher").unwrap().role = Role::Reviewer;
    assert_eq!(act(&mut w, "a1", "review", v.clone())["ok"], false);
    assert_eq!(act(&mut w, "a2", "review", v.clone())["ok"], false);
    assert_eq!(w.claims["c00000001"]["status"], "proposed");
    assert_eq!(science::evaluate(&w).unwrap()["claims"][0]["exact"], false);
}

#[tokio::test(flavor = "current_thread")]
async fn disposable_workspaces_do_not_share_files_or_network() {
    let runtime = runtime::Pi::new(&root(), false).unwrap();
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port();
    let external = tempfile::NamedTempFile::new().unwrap();
    for _ in 0..2 {
        let mut isolated = runtime.sandbox();
        let status = isolated
            .args([
                "-e",
                r#"
            const assert = require('node:assert/strict');
            const fs = require('node:fs');
            assert.equal(process.cwd(), '/work');
            assert.equal(process.env.HOME, '/tmp');
            assert.equal(process.env.COLLEGIUM_OUTSIDE, undefined);
            assert(!fs.existsSync(process.argv[1]));
            assert(!fs.existsSync('/home'));
            assert(!fs.existsSync('private'));
            fs.writeFileSync('private','sample');
            assert.throws(() => fs.openSync('/app/worker.mjs','r+'),{code:'EROFS'});
            const socket = require('node:net').connect(Number(process.argv[2]),'127.0.0.1');
            socket.on('connect',()=>process.exit(1));
            socket.on('error',()=>process.exit(0));
            setTimeout(()=>process.exit(2),1000);
        "#,
            ])
            .arg(external.path())
            .arg(port.to_string())
            .env("COLLEGIUM_OUTSIDE", "no inheritance")
            .status()
            .await
            .unwrap();
        assert!(status.success());
    }
}

#[test]
fn definitions_fail_before_any_run() {
    let base = lab().config;
    let mut c = base.clone();
    c.population[0].reports_to = Some("lead-a".into());
    assert!(c.validate().is_err());
    let mut c = base.clone();
    c.population[0].reports_to = Some("missing".into());
    assert!(c.validate().is_err());
    let mut c = base.clone();
    c.population[0].reports_to = Some("lead-b".into());
    c.population
        .iter_mut()
        .find(|m| m.id == "lead-b")
        .unwrap()
        .profile = "undefined".into();
    assert!(c.validate().is_err());
    let mut c = base.clone();
    c.profiles
        .get_mut("researcher")
        .unwrap()
        .tools
        .push("bash".into());
    assert!(c.validate().is_err());
    let mut c = base.clone();
    c.limits.parallelism = 0;
    assert!(c.validate().is_err());
    let mut c = base.clone();
    c.allocation.personal = base.limits.total_tokens;
    assert!(World::new(c, Value::Null, &mut Log::default()).is_err());
    let mut c = base;
    c.population
        .iter_mut()
        .find(|m| m.id == "lead-b")
        .unwrap()
        .reports_to = Some("lead-a".into());
    assert!(c.validate().is_ok());
}
#[test]
fn unsubsidized_hypothesis_and_revision_history() {
    let mut w = lab();
    let a = act(
        &mut w,
        "a1",
        "journal",
        json!({"kind":"hypothesis","text":"new conjecture"}),
    );
    let key = &a["result"]["id"];
    for (kind, text) in [
        ("revision", "restrict scope"),
        ("investigation", "measure"),
        ("abandoned", "inconsistent"),
    ] {
        assert_eq!(
            act(
                &mut w,
                "a1",
                "journal",
                json!({"kind":kind,"ref":key,"text":text})
            )["ok"],
            true
        );
    }
    assert_eq!(w.agents["a1"].journal.len(), 4);
    assert!(w.agents["lead-a"].journal.is_empty());
    assert_eq!(
        act(
            &mut w,
            "a2",
            "journal",
            json!({"kind":"revision","ref":key,"text":"unknown"})
        )["ok"],
        false
    );
    assert_eq!(
        act(
            &mut w,
            "a2",
            "direct",
            json!({"target":"a1","text":"change"})
        )["ok"],
        false
    );
    assert_eq!(
        act(&mut w, "a2", "rest", json!({"rounds":2}))["result"]["until"],
        3
    );
}

#[test]
fn private_computation_requires_authorized_inputs() {
    let mut w = lab();
    w.config
        .profiles
        .get_mut("researcher")
        .unwrap()
        .tools
        .extend(["compute".into(), "archive".into()]);
    let receipt = act(
        &mut w,
        "a1",
        "archive",
        json!({"name":"input","text":"secret"}),
    );
    let id = &receipt["result"]["id"];
    assert!(id.is_string(), "{receipt}");
    let denied = act(
        &mut w,
        "a2",
        "compute",
        json!({"script":"print(inputs)","artifacts":[id]}),
    );
    assert_eq!(denied["error"], "unauthorized input");
    let too_big = act(&mut w, "a1", "compute", json!({"script":"é".repeat(2049)}));
    assert_eq!(too_big["error"], "invalid script size");
}
