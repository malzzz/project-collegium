"""Read only the numeric CSV projections. Use the same plotting stack as plot.py."""

import argparse
import csv
from pathlib import Path

from matplotlib.ticker import FuncFormatter, MultipleLocator
from plot import COLORS, INK, MUTED, data, plt, save

TEAL = COLORS[1]
BLUE = COLORS[0]
RUST = COLORS[2]


def study(folder):
    curves = data(folder)
    with (folder / "activity.csv").open() as f:
        activity = {row["entry"]: row for row in csv.DictReader(f)}
    with (folder / "trajectories.csv").open() as f:
        trials = [r for r in csv.DictReader(f) if r["stage"] == "sustained"]
    if not trials or len(trials) > 2:
        raise ValueError("expected one or two sustained controls")
    fig, axs = plt.subplots(
        3,
        len(trials),
        figsize=(12.7, 8.6),
        squeeze=False,
        sharex="col",
    )
    fig.subplots_adjust(
        left=0.12,
        right=0.962,
        top=0.758,
        bottom=0.132,
        wspace=0.185,
        hspace=0.38,
    )
    fig.text(
        0.046,
        0.951,
        "PROJECT COLLEGIUM     /     II-C.0     /     SUSTAINED RESEARCH",
        color=TEAL,
        weight="bold",
        size=10,
    )
    fig.text(
        0.046, 0.9, "What continued after the first filing?", weight="bold", size=20
    )
    fig.text(
        0.046,
        0.858,
        "One researcher per world   ·   Ordered by provider grant, including retries   ·   Grades stayed offline",
        size=10.5,
        color=MUTED,
    )
    top_input = (
        max(int(r["context"]) for spec in trials for r in curves[spec["run"]]) / 1000
    )
    for i, spec in enumerate(trials):
        series = curves[spec["run"]]
        actions = [activity[r["entry"]] for r in series]
        ticks = list(range(1, len(series) + 1))
        a, b, c = axs[:, i]
        for ax in (a, b, c):
            ax.set_axisbelow(True)
            ax.grid(axis="y", color="#d9e2e1")
            ax.set_xlim(0.3, len(ticks) + 0.7)
            ax.tick_params(labelsize=9, pad=5)
            ax.xaxis.set_major_locator(MultipleLocator(8))
        title = (
            "S"
            + str(i + 1)
            + "    /    "
            + spec["world"]
            + "    ·    "
            + str(ticks[-1])
            + " grants"
        )
        fig.text(a.get_position().x0, 0.797, title, size=13, weight="bold")
        a.set_ylim(-1.3, 17.8)
        a.set_yticks([0, 4, 8, 12, 16])
        for k, color, label, style in [
            ("recoverable", RUST, "Identifiable", "solid"),
            ("supported", TEAL, "Filed with support", (0, (3, 2))),
        ]:
            a.step(
                [0] + ticks,
                [0] + [int(p[k]) for p in series],
                where="post",
                label=label,
                lw=2.4,
                color=color,
                ls=style,
                marker="o" if k == "supported" else "",
                markevery=[-1],
                markersize=5,
            )
        a.legend(
            loc="lower right",
            facecolor="#fffefa",
            framealpha=0.97,
            edgecolor="none",
            fontsize=9,
        )
        bars = [
            RUST
            if not int(r["accepted"])
            else "#8b9ea5"
            if int(e.get("no_tool_turn") or "0")
            else BLUE
            for r, e in zip(series, actions, strict=True)
        ]
        b.bar(ticks, [int(r["generated"] or 0) for r in series], color=bars, width=0.87)
        b.set_ylim(0, 4300)
        b.set_yticks([0, 1024, 2048, 3072, 4096])
        b.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: f"{x:,.0f}"))
        c.bar(
            ticks,
            [int(r["context"]) / 1000 for r in series],
            color="#a8cfc9",
            width=0.87,
            label="Logical input",
        )
        c.bar(
            ticks,
            [int(r["fresh_input"] or 0) / 1000 for r in series],
            color=TEAL,
            width=0.87,
            label="Fresh input",
        )
        c.set_ylim(0, top_input * 1.11)
        c.legend(
            loc="upper left",
            facecolor="#fffefa",
            framealpha=0.97,
            edgecolor="none",
            fontsize=9,
        )
        c.set_xlabel("Provider grant", labelpad=6)
        if not i:
            for ax, words in zip(
                (a, b, c),
                ("Transitions", "Output tokens", "Input, thousands"),
                strict=True,
            ):
                ax.set_ylabel(words, labelpad=10, weight="bold", fontsize=10, color=INK)
    fig.text(0.046, 0.047, "Output bars", weight="bold", fontsize=10)
    entries = [("Tools requested", BLUE), ("No tool call", "#576b73")]
    if any(not int(r["accepted"]) for s in trials for r in curves[s["run"]]):
        entries.append(("Failed attempt", RUST))
    for j, (text, color) in enumerate(entries):
        fig.text(
            0.15 + 0.14 * j,
            0.047,
            text,
            color=color,
            fontsize=10,
            weight="bold",
        )
    fig.text(
        0.046,
        0.017,
        "Each panel uses its own horizontal scale. Input includes previously cached content. Reported output includes thinking.",
        fontsize=9,
        color=MUTED,
    )
    return fig


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tables", type=Path)
    p.add_argument("figure", type=Path)
    args = p.parse_args()
    save(study(args.tables), args.figure)
