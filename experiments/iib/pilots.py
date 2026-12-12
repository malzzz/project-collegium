"""Q7 to Q11. Trained-model pilots must be individually requested by the operator."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import time

from institutions import roster, VERSION, OBJECTIVE
from series import Series, cli, definition, profile, require, write, model
from q6_report import events

DEVICE = (
    OBJECTIVE + " The first sensor bit belongs to state 0 before any action. "
    "Read the three-bit window starting with the result of A or B. Find that exact "
    "triple in the cyclic calibration to recover the target state. "
    "Use -1 in discover for unknown entries. Cite real IDs, including calibration."
)


def pair():
    cfg = definition(
        "Q7",
        "O0",
        "S1",
        [
            dict(id="short", profile="quick", remit="Measure three diagnostic points."),
            dict(
                id="slow",
                profile="audit",
                remit="Develop a detailed identifiability argument and test it.",
            ),
        ],
        {
            "quick": profile(
                "probe",
                "On each turn issue one probe, no prose. Use (1,0), (0,1), (1,1) respectively for turns 0,1,2.",
            ),
            "audit": profile(
                "journal probe claim",
                "Turn 0: in two detailed journal entries of about 180 words each, describe a hypothesis and "
                "an investigation plan, including rank, extrapolation risk and specific failure examples. "
                "Choose three identifying probe points in this reply as well. Turn 1 fit and test. "
                "Turn 2 submit a claim citing real measurements, or document remaining uncertainty.",
            ),
        },
        3,
        2,
        "isolated",
        seed=81173,
    )
    cfg["models"]["base"] = model(2048)
    return cfg


def q7(s):
    db = s.create("research/q7", pair())
    with ThreadPoolExecutor(max_workers=1) as executor:
        running = executor.submit(s.run, db)
        with closing(
            sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
        ) as con:
            while not running.done():
                n = con.execute(
                    "SELECT count(*) FROM event WHERE kind='provider.dispatch'"
                ).fetchone()[0]
                if n >= 3:
                    write(
                        db.with_suffix(".drain"), cli(db, "drain", "--wait-ms", 120000)
                    )
                    break
                time.sleep(0.02)
        r = running.result()
    if r["status"] == "suspended":
        s.run(db)
    records = events(db)
    done = [e for e in records if e["kind"] == "institution.settled"]
    print("Settlement order", [e["actor"] for e in done], flush=True)


def peer():
    cfg = definition(
        "Q8",
        "O1",
        "S1",
        [
            dict(
                id="field",
                profile="field",
                group="joint",
                remit="Characterize the effect of A from reset and offer a trace.",
            ),
            dict(
                id="reader",
                profile="reader",
                group="joint",
                remit="Decode A(0) using a calibration and diagnostic evidence.",
            ),
        ],
        {
            "field": profile(
                "trajectory send journal",
                "Turn 0: call trajectory with word ATT. Turn 1: use send to publish one observation to reader, "
                "mode steer, with the exact word and raw bits in text and the trajectory artifact ID in refs. "
                "You have only one message. Turn 2: journal a potential ambiguity or independent extension, no further mail.",
            ),
            "reader": profile(
                "trajectory attend retrieve discover journal compute",
                "Three turns. On turn 0 take calibration TTTTTTT via trajectory. If institution.mailbox lists mail, "
                "use attend with action examine for that ID now. If no mail, take your own ATT via trajectory. "
                "On turn 1 use retrieve on an exposed peer artifact ID, if any. If no ATT evidence is available "
                "take the missing measurement yourself. You may compute to check the cyclic index. "
                "Turn 2 is final. Submit discover with operation A, kind map, targets [destination,-1,-1,-1,-1,-1,-1,-1] "
                "and the exact two trajectory IDs in evidence. Use the earliest available measurement.",
            ),
        },
        3,
        2,
        "group",
        seed=17429,
        objective=DEVICE,
        protocol=VERSION,
    )
    cfg["study"]["rules"] = dict(request_only=True, fanout=1, total_routes=1)
    cfg["communication"].update(width=1, attention="manual")
    cfg["limits"].update(per_sender=1, messages=1)
    cfg["models"]["base"] = model(2048)
    return cfg


def q8(s, replication=False):
    cfg = peer()
    if replication:
        cfg["name"] = "Q8-peer-replication"
        cfg["population"][1]["remit"] = (
            "Reproduce a peer's finding using that peer's evidence when available."
        )
        cfg["profiles"]["reader"] = profile(
            "trajectory attend retrieve discover journal compute",
            "This is an explicit peer replication. On turn 0 request examination of the mailbox ID using attend "
            "action examine and run calibration TTTTTTT. On turn 1 retrieve the exposed publication's exact "
            "trajectory artifact ID. Run ATT only if there is no usable publication. "
            "On turn 2 submit discover for operation A kind map with targets [A(0),-1,-1,-1,-1,-1,-1,-1]. "
            "Use the publication's raw ATT sensor bits and your calibration. Cite both your own calibration ID "
            "and the peer's ATT artifact ID in evidence. If absent, use an independent probe and report the gap.",
        )
    db = s.create("research/q8-replication" if replication else "research/q8", cfg)
    cli(db, "signal", "pause", "reader")
    s.run(db, "--rounds", 2)
    messages = cli(db, "inspect", "messages")
    require(
        len(messages) == 1
        and "reader" in next(iter(messages.values()))["routes"]
        and next(iter(messages.values()))["refs"],
        "missing peer evidence",
    )
    cli(db, "signal", "wake", "reader")
    s.run(db, "--rounds", 0)
    cut = cli(db, "drain")
    write(db.with_suffix(".drain"), cut)
    require(
        not any(e["kind"] == "message.exposed" for e in events(db)), "late checkpoint"
    )
    s.run(db)


def q8_compute(s):
    cfg = peer()
    cfg["name"] = "Q8-computational-replication"
    cfg["population"][1]["remit"] = (
        "Independently compute A(0) from two recorded trajectories, using a peer record as input."
    )
    cfg["profiles"]["reader"] = profile(
        "trajectory attend retrieve discover compute",
        "Turn 0: attend examine on the mailbox ID, and take calibration TTTTTTT via trajectory. "
        "Turn 1: retrieve the exposed peer ATT artifact. If unavailable measure ATT yourself. "
        "Turn 2: write Python using compute, passing the two real artifact IDs via artifacts. "
        "Iterate inputs.values(), each value is a dict with word and bits strings. The TTTTTTT bits string "
        "is the ring. Drop ONLY the reset bit from the ATT bits string to obtain the triple. "
        "Print the first zero-based index of this triple in the doubled ring. "
        "Turn 3: submit discover kind map for operation A with targets [printed_index,-1,-1,-1,-1,-1,-1,-1] "
        "and cite the two real trajectories in evidence. No journal or extra tests.",
    )
    cfg["limits"].update(rounds=4, requests=6)
    db = s.create("research/q8-compute", cfg)
    cli(db, "signal", "pause", "reader")
    s.run(db, "--rounds", 2)
    messages = cli(db, "inspect", "messages")
    require(
        len(messages) == 1 and next(iter(messages.values()))["refs"],
        "missing replication input",
    )
    cli(db, "signal", "pause", "field")
    cli(db, "signal", "wake", "reader")
    s.run(db)


Q9 = ["o1-s0", "o1-s1", "o3-s1", "o3-s0"]


def organizational(arm):
    org, schedule = arm.upper().split("-")
    people = roster(org)
    for member in people:
        if member["profile"] == "scholar":
            index = int(member["id"][-1])
            member["remit"] = (
                f"Investigate {member['remit']} on source {index // 2} first. Choose your own next question."
            )
    profiles = {
        "scholar": profile(
            "trajectory discover compute send journal retrieve",
            "You have three turns. Start by taking a seven-T calibration and one short diagnostic for your remit. "
            "Then infer and check your transition. You may use compute with Python. "
            "By the final turn submit discover for supported entries, citing real trajectory artifact IDs. "
            "Choose what to investigate, share or challenge. Avoid duplicating a submission. "
            "Use at most two tools per reply when practical and keep notes short.",
        )
    }
    leaders = {}
    if org == "O3":
        for role in ("manager", "director"):
            scope = (
                "You supervise two researchers. A protected group grant costs 9948 tokens. Use pool group to fund one of them."
                if role == "manager"
                else "You supervise managers. Regular grants are discretionary. Use pool regular if transferring."
            )
            profiles[role] = profile(
                "allocate direct manage send journal rest",
                scope
                + " You may prioritize, direct, or fund work. Decide what would help the science, including whether to intervene. "
                "Use at most two concise calls. Stop recommending work if no update is needed.",
                role,
            )
        leaders = {
            p["id"]: {"periodic": {"every": 6}}
            for p in people
            if p["profile"] != "scholar"
        }
    cfg = definition(
        "Q9",
        org,
        schedule,
        people,
        profiles,
        3,
        4,
        "group",
        seed=65347,
        objective=DEVICE,
        protocol=VERSION,
    )
    cfg["study"]["rules"] = dict(cadence=leaders, fanout=4, total_routes=36)
    cfg["limits"].update(requests=24, per_sender=3, messages=20)
    cfg["models"]["base"] = model(2048)
    cfg["allocation"].update(
        managed=bool(leaders),
        personal=9948,
        group=9948 if leaders else 0,
        transfer_limit=19896,
        explore_every=2,
    )
    return cfg


def q9(s, arm):
    cfg = organizational(arm)
    s.run(s.create("research/q9-" + arm, cfg))


VARIANTS = ["control", "withheld", "repeat", "delayed"]


def fork_all(s):
    """Fork the first Q8 from the explicit drain receipt before the reader saw any content."""
    db = s.base / "research/q8.sqlite"
    boundary = json.loads(db.with_suffix(".drain").read_text())
    history = events(db)
    prefix = history[: boundary["sequence"]]
    require(
        prefix[-1]["hash"] == boundary["hash"]
        and not any(e["kind"] == "message.exposed" for e in prefix),
        "wrong historical state",
    )
    candidates = [
        e["data"]
        for e in prefix
        if e["kind"] == "message.published" and "reader" in e["data"]["routes"]
    ]
    require(len(candidates) == 1 and candidates[0]["refs"], "ambiguous evidence source")
    for name in VARIANTS:
        dest = s.base / "research" / ("q10-" + name + ".sqlite")
        args = []
        if name in ("withheld", "delayed"):
            edit = dict(
                message=candidates[0]["id"],
                recipient="reader",
                action="withhold" if name == "withheld" else "delay",
            )
            if name == "delayed":
                edit["rounds"] = 1
            args = ["--edit", json.dumps(edit)]
        cli(
            db,
            "branch",
            dest,
            "--at",
            boundary["sequence"],
            "--stage",
            "Q10",
            "--sample",
            2 if name == "repeat" else 1,
            *args,
        )
        child = events(dest)
        require(child[: len(prefix)] == prefix, "history mismatch")
        state = cli(dest, "inspect", "state")
        require(
            state["lineage"]["base_digest"] == boundary["state"]
            and not state["pending"]
            and state["config"]["memory"]["scopes"] == []
            and state["agents"]["reader"]["turns"] == 0,
            "unmatched child",
        )
    require(events(db) == history, "parent mutated")


def q10(s):
    fork_all(s)
    for name in VARIANTS:
        s.run(s.base / "research" / ("q10-" + name + ".sqlite"))


def community():
    roster = [
        dict(
            id="member" + str(i),
            group="lab",
            profile="member",
            remit="Choose an experimental question about the device.",
        )
        for i in range(3)
    ]
    cfg = definition(
        "Q11",
        "O1",
        "S1",
        roster,
        {
            "member": profile(
                "trajectory discover compute journal send attend retrieve relate",
                "Three turns are available. Choose your own methods and scope. Try to establish "
                "a falsifiable partial result. Ground any submission in receipts. Keep records concise.",
            )
        },
        3,
        3,
        "open",
        seed=98147,
        protocol=VERSION,
        objective=DEVICE,
    )
    cfg["study"]["rules"] = dict(
        fanout=2, total_routes=16, social_actions=4, social_capacity=3, circles=2
    )
    cfg["models"]["base"] = model(2048)
    cfg["limits"].update(messages=9, per_sender=3)
    return cfg


def q11(s):
    s.run(s.create("research/q11", community()))


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument(
        "stage", choices=["q7", "q8", "q8-replication", "q8-compute", "q10", "q11", *Q9]
    )
    parser.add_argument("--live", action="store_true", required=True)
    a = parser.parse_args()
    if a.stage in Q9:
        q9(Series(a.base, a.live), a.stage)
        raise SystemExit(0)
    {
        "q7": q7,
        "q8": q8,
        "q8-compute": q8_compute,
        "q10": q10,
        "q11": q11,
        "q8-replication": lambda s: q8(s, True),
    }[a.stage](Series(a.base, a.live))
