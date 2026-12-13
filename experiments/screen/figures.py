"""Two static comparisons from the compact release, with the earlier plot style."""

import argparse
import csv
from pathlib import Path
from collections import defaultdict

from panel import WORLDS
from plot import plt, Line2D, MUTED, prepare

NAMES = dict(
    stock="Stock",
    swift="Swift",
    cap="ThinkingCap",
    lean="LeanQwen",
    deckard="Deckard",
    inkling="Inkling Mini",
)
TEAL = "#087a70"
NAVY = "#182f53"
ORANGE = "#bc562a"
PALE = "#b7c7d1"
plt.rcParams["svg.hashsalt"] = "ii-c0-model-screening"


def heading(fig, title, note):
    fig.text(
        0.045,
        0.957,
        "PROJECT COLLEGIUM      /      II-C.0-E      /      WHEEL-8",
        fontsize=10,
        weight="bold",
        color=TEAL,
    )
    fig.text(0.045, 0.91, title, weight="bold", size=19)
    fig.text(0.045, 0.873, note, color=MUTED, size=11)


def plot(folder, private=None):
    def data(name):
        with (folder / (name + ".csv")).open() as f:
            return list(csv.DictReader(f))

    runs = {r["run"]: r for r in data("worlds") if r["panel"] == "primary"}
    rows = defaultdict(list)
    for r in data("curves"):
        rows[r["run"]].append(r)
    fields = [
        ("full_path", "All paths · supplementary", ORANGE),
        ("recoverable", "All measurements · original test", TEAL),
        ("supported", "Filed with support", NAVY),
    ]

    def finish(fig, name):
        svg = folder / (name + ".svg")
        fig.savefig(svg, metadata=dict(Date=None))
        svg.write_text(
            "".join(line.rstrip() + "\n" for line in svg.read_text().splitlines())
        )
        if private:
            fig.savefig(private / (name + ".png"), dpi=105)
        plt.close(fig)

    fig, axs = plt.subplots(6, 2, figsize=(12, 10.7), sharex=True)
    fig.subplots_adjust(
        left=0.175, right=0.965, top=0.77, bottom=0.112, wspace=0.15, hspace=0.31
    )
    heading(
        fig,
        "When did evidence become a supported result?",
        "One line per measure, one investigator per panel. A result enters the record only at settlement.",
    )
    fig.legend(
        [
            Line2D([], [], lw=2.6, color=c, ls=":" if i == 0 else "-")
            for i, (_, _, c) in enumerate(fields)
        ],
        [x[1] for x in fields],
        loc="center left",
        bbox_to_anchor=(0.036, 0.833),
        ncol=3,
        frameon=False,
    )
    for j, seed in enumerate(WORLDS[:2]):
        axs[0, j].set_title(
            f"Device {seed}", loc="left", weight="bold", pad=11, fontsize=12
        )
        for i, (m, label) in enumerate(NAMES.items()):
            name = f"{m}-w{seed}"
            ax = axs[i, j]
            prepare(ax)
            ax.set(
                yticks=[0, 8, 16],
                ylim=(-1.1, 17.4),
                xticks=range(0, 41, 10),
                xlim=(0, 40.8),
            )
            if j == 0:
                ax.text(
                    -0.12,
                    0.50,
                    label,
                    va="center",
                    ha="right",
                    size=11,
                    weight="bold",
                    transform=ax.transAxes,
                )
            w = runs.get(name)
            if w is None or int(w["science_observed"]) == 0:
                ax.text(
                    1,
                    8,
                    "Deadline before first successful turn" if w else "No trajectory",
                    color=MUTED,
                    va="center",
                    size=11,
                )
                continue
            q = [p for p in rows[name] if int(p["unknown_so_far"]) == 0]
            x = [0] + [int(t["output"]) / 1000 for t in q]
            for n, (k, _, color) in enumerate(fields):
                y = [0] + [int(t[k]) for t in q]
                ax.step(
                    x,
                    y,
                    where="post",
                    lw=[2.5, 2.2, 2.7][n],
                    color=color,
                    ls=":" if n == 0 else "-",
                )
            ax.scatter(
                x[-1],
                y[-1],
                color=NAVY,
                s=32,
                marker="o" if w["stop"] == "horizon" else "X",
                zorder=4,
            )
            ax.text(
                40,
                7.5,
                f"{y[-1]} / 16",
                ha="right",
                va="center",
                color=NAVY,
                weight="bold",
                size=9,
                bbox=dict(facecolor="#fffefa", edgecolor="none", pad=1.6),
            )
        axs[-1, j].set_xlabel("Reported completion tokens (thousands)", labelpad=8)
    fig.text(
        0.045,
        0.036,
        "Scale  0–16 transitions. Dots mark the horizon and crosses mark early stops. Darker lines cover coincident values.",
        size=10,
        color=MUTED,
    )
    finish(fig, "discovery")
    fig, ax = plt.subplots(figsize=(12, 8.8))
    fig.subplots_adjust(left=0.212, right=0.93, top=0.774, bottom=0.145)
    heading(
        fig,
        "Where did the time go?",
        "Bars span each institution’s active clock. Symbols mark the first settlement reaching all 16 transitions.",
    )
    handles = [
        Line2D([], [], color=PALE, lw=6),
        Line2D([], [], color=TEAL, marker="o", ls="", ms=8),
        Line2D([], [], color=NAVY, marker="D", ls="", ms=8),
    ]
    fig.legend(
        handles,
        ["Run duration", "Evidence sufficient", "Supported coverage"],
        loc="center left",
        bbox_to_anchor=(0.036, 0.831),
        frameon=False,
        ncol=3,
    )
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#e3e8ea")
    ax.spines.left.set_visible(False)
    limit = max([int(t["active_ms"]) / 60000 for t in runs.values()] + [10])
    ticks = []
    labs = []
    for i, (key, label) in enumerate(NAMES.items()):
        for j, seed in enumerate(WORLDS[:2]):
            y = 16 - i * 3 - j
            ticks.append(y)
            labs.append(f"{label if j == 0 else ''}    {seed}")
            w = runs.get(f"{key}-w{seed}")
            if w is None:
                continue
            total = int(w["active_ms"]) / 60000
            ok = int(w["science_observed"]) > 0
            ax.barh(
                y,
                total,
                color=PALE if w["stop"] == "horizon" else "#e8b79f",
                height=0.33,
            )
            for k, marker, c in (("sufficient", "o", TEAL), ("complete", "D", NAVY)):
                if w[k + "_wall_ms"]:
                    ax.scatter(
                        float(w[k + "_wall_ms"]) / 60000,
                        y,
                        marker=marker,
                        color=c,
                        s=64,
                        zorder=4,
                        edgecolor="white",
                        linewidth=0.8,
                    )
            ax.text(
                total + 0.25,
                y,
                (
                    f"{int(w['reported_output']):,} tokens"
                    + (
                        f" · stopped after {w['turns']} turns"
                        if w["stop"] != "horizon"
                        else ""
                    )
                    if ok
                    else "Deadline · usage unavailable"
                ),
                va="center",
                color=MUTED,
                size=9,
            )
    ax.set(yticks=ticks, yticklabels=labs, xlim=(0, limit * 1.25), ylim=(-1, 17))
    ax.set_xlabel("Active wall time (minutes)", labelpad=10)
    fig.text(
        0.045,
        0.044,
        "Labels show inclusive reported completion. No symbol means the milestone was unobserved. Each device is a matched case.",
        color=MUTED,
        size=10,
    )
    finish(fig, "timing")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--preview", type=Path)
    a = p.parse_args()
    plot(a.folder, a.preview)
