"""Q6. One synthetic publication, five prospective interventions on response capacity."""

from argparse import ArgumentParser
import json
from pathlib import Path
from series import Series, cli, definition, profile, require, write

ROLES = ["researcher", "manager", "reviewer"]
CASES = {
    "small": (1000, "fixed"),
    "medium": (2048, "fixed"),
    "large": (4096, "fixed"),
    "ordinary": (1000, "retry"),
    "expanded": (1000, "expand"),
}


def protocol():
    roster = [
        dict(
            id="author",
            profile="a",
            group="lab",
            remit="Publish one compact measured claim.",
        ),
        dict(
            id="fellow",
            profile="r",
            reports_to="lead",
            group="lab",
            remit="Find and test rival hypotheses.",
        ),
        dict(
            id="lead",
            profile="m",
            group="lab",
            remit="Plan replication under a scarce discretionary budget.",
        ),
        dict(
            id="judge",
            profile="v",
            group="lab",
            remit="Reproduce externally proposed claims independently.",
        ),
    ]
    profiles = {
        "a": profile(
            "probe claim send",
            "Turn 0 call probe for (1,0), (0,1), (1,1). Turn 1 submit one claim with the "
            "inferred coefficients and those three receipt artifact IDs. Turn 2 send to all, mode steer, "
            "kind observation. Put the exact claim ID and the three measurement IDs in refs. "
            "Text must include coefficients, points and results.",
        ),
        "r": profile(
            "journal claim probe send",
            "Given a peer publication, test the inference as an independent researcher. In this single turn, "
            "record a journal hypothesis on the rival additive model and a distinct journal investigation on "
            "modular validation, around 180 words per entry. Submit a claim from peer evidence, citing the three "
            "measurement IDs only. Request two discriminating probe points. Finally send a short hypothesis to lead.",
        ),
        "m": profile(
            "journal direct send allocate",
            "Decide a replication strategy for the received finding. In this single turn write a journal investigation "
            "and a separate journal note on transfer risks and stopping criteria, each about 200 words. "
            "Allocate 1000 to 3000 regular tokens to fellow from your funds, omitting from. "
            "Direct fellow with a detailed but actionable replication protocol. Notify judge via send kind request.",
        ),
        "v": profile(
            "journal review probe send",
            "Assess the publication with an independent mathematical audit. In one turn record two journal notes of "
            "about 185 words each covering identifiability and error detection. Invoke review on the original claim ID "
            "with the author's exact coefficient vector and a detailed assessment. Propose two new diagnostic probes. "
            "Finally send a concise report of pending validation to lead, kind validation.",
            "reviewer",
        ),
    }
    profiles["m"]["role"] = "manager"
    cfg = definition("Q6", "O2", "S0", roster, profiles, 4, 1, "open")
    cfg["study"]["blind_balances"] = True
    cfg["limits"].update(retries=1, requests=12)
    cfg["allocation"].update(managed=True, transfer_limit=4000)
    return cfg


def prepare(s):
    db = s.create("q6/prefix", protocol())
    for actor in ("fellow", "lead", "judge"):
        cli(db, "signal", "pause", actor)
    s.run(db, "--rounds", 3)
    messages = cli(db, "inspect", "messages")
    claims = cli(db, "inspect", "claims")
    require(
        any(
            m["sender"] == "author"
            and len(m["refs"]) == 4
            and set(claims) & set(m["refs"])
            and len(m["routes"]) == 3
            for m in messages.values()
        ),
        "author did not publish usable evidence",
    )
    cli(db, "signal", "pause", "author")
    for actor in ("fellow", "lead", "judge"):
        cli(db, "signal", "wake", actor)
    s.run(db, "--rounds", 0)
    for name, (cap, mode) in CASES.items():
        spec = db.parent / (name + ".json")
        write(spec, dict(roles={r: cap for r in ROLES}, maximum=4096, recovery=mode))
        cli(db, "branch", spec.with_suffix(".sqlite"), "--allowances", spec)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("case", choices=["prepare", *CASES])
    p.add_argument("--live", action="store_true", required=True)
    args = p.parse_args()
    s = Series(args.base, args.live)
    if args.case == "prepare":
        prepare(s)
    else:
        s.run(s.base / "q6" / (args.case + ".sqlite"))
