"""Generate organizational treatments independently of scheduling. No service calls."""

from series import ROOT, definition, profile
import sys

sys.path.append(str(ROOT / "experiments"))
from hidden_wheel import OBJECTIVE, VERSION


def roster(org, researchers=4):
    people = []
    if org in ("O3", "O4"):
        people.append(
            dict(
                id="chair",
                profile="director",
                remit="Coordinate group-level investigations.",
            )
        )
        for group in ("east", "west"):
            people.append(
                dict(
                    id=group + "lead",
                    group=group,
                    profile="manager",
                    reports_to="chair",
                    remit="Coordinate local evidence gathering.",
                )
            )
    elif org == "O2":
        people.append(
            dict(
                id="lead",
                profile="manager",
                group="east",
                remit="Coordinate the whole institution.",
            )
        )
    for i in range(researchers):
        group = "east" if i < 2 else "west"
        p = dict(id=f"r{i}", group=group, profile="scholar", remit="AB"[i % 2])
        if org in ("O3", "O4"):
            p["reports_to"] = group + "lead"
        if org == "O2":
            p["reports_to"] = "lead"
        people.append(p)
    return people


def config(org, schedule, total_control=False):
    people = roster(org, 7 if total_control else 4)
    roles = {
        "scholar": profile(
            "trajectory discover send search retrieve journal",
            "Choose measurements and test the assigned operation. Share results when appropriate and allowed.",
        )
    }
    for name in ("director", "manager"):
        if any(p["profile"] == name for p in people):
            roles[name] = profile(
                "allocate journal send manage",
                "Consider support for neglected work.",
                name,
            )
    channel = dict(
        O0="isolated", O1="open", O2="hierarchy", O3="group", O4="federated"
    )[org]
    cfg = definition(
        "diagnostic",
        org,
        schedule,
        people,
        roles,
        5,
        3,
        channel,
        520000,
        seed=811,
        protocol=VERSION,
        objective=OBJECTIVE,
    )
    cfg["models"]["base"] = dict(
        id="wheel-fixture", input=10240, output=2048, temperature=0
    )
    leads = {
        p["id"]: {"periodic": {"every": 5}} for p in people if p["profile"] != "scholar"
    }
    cfg["study"]["rules"] = dict(cadence=leads, fanout=10, total_routes=48)
    cfg["limits"].update(requests=35, tools_per_request=8)
    cfg["allocation"].update(
        managed=bool(leads),
        transfer_limit=24576,
        personal=12288,
        group=12288 if leads else 0,
        explore_every=2,
    )
    if org == "O4":
        cfg["communication"].update(cross=[["east", "west"]])
    if total_control:
        cfg["name"] += "-total"
    return cfg
