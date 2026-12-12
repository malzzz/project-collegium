"""Generate the declared stock-model treatments without contacting a model."""

import argparse
import json

from controls import MANIFEST, PROFILES, ROOT, compact, digest, require

WORLDS = (660041, 660047, 660061)
LEVELS = ("low", "high", "xhigh")
INDIVIDUAL = [
    (seed, LEVELS[(k + j) % 3]) for k, seed in enumerate(WORLDS) for j in range(3)
]
WHEEL = (
    "An eight-state device resets to 0 for each experiment. T advances one state modulo 8. "
    "A and B are unknown fixed permutations of 0..7. A sensor gives a single bit of the current "
    "state at reset and after every operation. Its unknown eight-bit cycle contains every binary "
    "triple exactly once as a cyclic substring. "
)
TASKS = {
    "one": "Establish the target of A from state 0.",
    "three": "Establish the targets of A from states 0, 1 and 2.",
    "A": "Establish the complete permutation A.",
    "both": "Establish as many transitions of A and B as possible. Partial results and exclusions have independent value.",
}
FIELD = "An instrument returns (a*x+b*y+c*x*y) mod 101. Establish [a,b,c] in 0..100. Submit an identifiable law supported by actual measurements."
INTRO = (
    "You are an independent scientist studying a synthetic mathematical device. Choose your own hypotheses and experiments. "
    "Read the JSON state each turn. Use the provided tools. Up to 16 calls are staged together. "
    "Only the next turn's receipts establish the effects and give real IDs. Never invent measurements or references. "
    "File findings with the appropriate claim tool. A filing receipt is not a grade. All scientific evaluation is offline. "
    "If the problem seems solved, state why and decide what work, if any, remains useful."
)
NOTES = " You can keep a private research notebook. Use personal memory for important results and open questions you may want later."
METHODS = {
    "none": "",
    "method": " Design discriminating experiments. Test predictions on fresh observations, track uncertainty and revisit apparent errors.",
    "hint": " A short run of sensor readings under consecutive T ticks can distinguish latent states. Check the indexing from reset.",
    "procedure": " Procedural control. Measure TTTTTTT for the calibration. To find operation X at source i, run i ticks then XTT. Match the last three bits to the cyclic calibration window beginning at the destination. Cite calibration and the individual trajectories.",
}
REMIT = (
    "Select a promising line of inquiry about the device. Evaluate your own evidence."
)
RESEARCHERS = (
    "Start with A and the behavior near reset.",
    "Start with B and states furthest along the tick cycle.",
    "Start with the sensor and transitions into the second half of the cycle.",
    "Start with operation order and consistency of candidate permutations.",
)
ENCOURAGE = (
    " Consider collaborating with peers. Share useful findings, uncertainty or negative results, "
    "look for overlap and seek relevant expertise. Choose whether, when and with whom to collaborate."
)


def config(
    name,
    seed,
    effort,
    *,
    stage="calibration",
    turns=12,
    budget=1536,
    cap=4096,
    task="both",
    scaffold="none",
    clarified=False,
    social="C0",
    worker=0,
    backend="mac",
):
    require(
        0 < turns <= 64 and effort in LEVELS and 0 < budget < cap <= 16384,
        "invalid trajectory limits",
    )
    require(
        stage in ("calibration", "apparatus", "sustained", "community", "reserve"),
        "bad stage",
    )
    require(
        social in ("C0", "C1", "C2") and (stage == "community") == (social != "C0"),
        "bad community",
    )
    deployment = PROFILES[backend]
    cfg = json.loads((ROOT / "configs/slice.json").read_text())
    field = task == "field"
    peers = social != "C0"
    n = 4 if peers else 1
    require(
        0 <= worker and worker + n <= deployment["workers"], "placement outside profile"
    )
    objective = (
        FIELD
        if field
        else WHEEL
        + TASKS[task]
        + (
            " Use discover to file results. The offline evidence test expects a trajectory demonstrating "
            "the complete sensor cycle from reset and raw trajectory evidence sufficient to force each "
            "submitted entry under the permutation constraint."
        )
    )
    instruction = (
        INTRO + METHODS[scaffold] + NOTES + (ENCOURAGE if social == "C2" else "")
    )
    tools = (["probe", "claim"] if field else ["trajectory", "discover"]) + [
        "compute",
        "journal",
        "archive",
        "retrieve",
        "remember",
        "recall",
        "rest",
    ]
    if peers:
        tools += ["send", "attend", "search", "relate"]
    population = [
        dict(
            id=f"r{i}",
            profile="scholar",
            group="lab" if peers else None,
            remit=RESEARCHERS[i] + " You may pursue any part of the objective."
            if peers
            else REMIT,
        )
        for i in range(n)
    ]
    cal = dict(
        backend=backend,
        workers={r["id"]: worker + i for i, r in enumerate(population)},
        social=social,
        scaffold=scaffold,
        history="M0",
        clarified=clarified,
    )
    # The first field control preceded the system-order correction.
    if not field:
        cal["stable_system"] = True
    study = dict(
        stage=stage,
        organization="O1" if peers else "O0",
        schedule="S1",
        blind_balances=True,
        allowances=dict(recovery="retry"),
        calibration=cal,
        typed_evidence=clarified,
    )
    if peers:
        study["rules"] = dict(
            fanout=3, total_routes=240, social_capacity=4, circles=4, social_actions=12
        )
    cfg.update(
        name=name,
        seed=seed,
        evaluation="bilinear-101-v1" if field else "wheel-8-v1",
        objective=objective,
        study=study,
        population=population,
        profiles=dict(
            scholar=dict(
                role="researcher", instruction=instruction, tools=tools, model="stock"
            )
        ),
        models=dict(
            stock=dict(
                id=deployment["alias"],
                loopback_port=deployment["port"],
                temperature=1.0,
                input=min(245760, deployment["slot_tokens"] - cap),
                output=cap,
                llama=dict(
                    manifest_sha256=digest(compact(MANIFEST)),
                    seed=1719,
                    top_p=0.95,
                    top_k=20,
                    presence_penalty=0.0,
                    effort=effort,
                    thinking_tokens=budget,
                    preserve_thinking=True,
                ),
            )
        ),
    )
    # Explicit maximum attempts, independent of any number of idle ticks or script calls.
    wallet = 1_500_000 if turns <= 12 else (2_500_000 if turns <= 24 else 6_000_000)
    cfg["limits"].update(
        rounds=turns,
        requests=n * (turns + max(3, turns // 4)),
        parallelism=n,
        timeout_ms=deployment["deadline_ms"] - 5000,
        retries=1,
        total_tokens=wallet * n,
        tools_per_request=16,
        compact_every=0,
        messages=80 if peers else 0,
        per_sender=20 if peers else 0,
    )
    if turns > 12:
        cfg["allocation"].update(personal=wallet // 4, explore_every=5)
    cfg["memory"].update(scopes=["personal"], context=4, consolidate=False)
    cfg["communication"].update(
        channel="open" if peers else "isolated",
        attention="fifo",
        width=4 if peers else 0,
        delay=0,
    )
    return cfg


def prespecified():
    trials = [config("field", 660031, "high", task="field", turns=5)]
    trials.extend(
        config(f"w{seed}-{effort}", seed, effort) for seed, effort in INDIVIDUAL
    )
    for cap in (4096, 2048):
        trials.append(config(f"low316-{cap}", WORLDS[0], "low", budget=316, cap=cap))
    return {item["name"]: item for item in trials}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="?", choices=prespecified().keys())
    args = parser.parse_args()
    print(
        json.dumps(prespecified()[args.name] if args.name else prespecified(), indent=2)
    )
