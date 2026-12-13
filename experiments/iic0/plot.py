"""Optional publication figures. Use the isolated analyst environment with Matplotlib."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from treatments import LEVELS, WORLDS

COLORS = ["#19629b", "#007364", "#a64a21"]
INK = "#142d3b"
MUTED = "#475d68"
plt.rcParams.update(
    {
        "svg.hashsalt": "collegium-c0",
        "svg.fonttype": "none",
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "text.color": INK,
        "axes.labelcolor": MUTED,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "figure.facecolor": "#fffefa",
        "axes.facecolor": "#fffefa",
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.edgecolor": "#bccbcf",
        "xtick.major.size": 3,
        "ytick.major.size": 0,
    }
)


def data(folder):
    with (folder / "curves.csv").open() as src:
        by = defaultdict(list)
        for row in csv.DictReader(src):
            by[row["run"]].append(row)
    return by


def prepare(ax):
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#e2e7e5")
    ax.set_ylim(-0.8, 17)
    ax.set_yticks([0, 4, 8, 12, 16])
    ax.set_xlim(left=0)
    ax.tick_params(labelsize=9, pad=6)


def pilot(df):
    fig, axes = plt.subplots(3, 2, figsize=(11.6, 8.8), sharex="col")
    fig.subplots_adjust(
        left=0.14, right=0.965, bottom=0.14, top=0.80, wspace=0.17, hspace=0.31
    )
    fig.text(
        0.045,
        0.947,
        "PROJECT COLLEGIUM     /     II-C.0     /     WHEEL-8",
        size=10,
        color="#007364",
        weight="bold",
    )
    fig.text(
        0.045,
        0.901,
        "When did researchers file supported results?",
        weight="bold",
        size=19,
    )
    fig.text(
        0.045,
        0.867,
        "Each line follows one researcher. Each row holds the device fixed across three template efforts.",
        size=11,
        color=MUTED,
    )
    names = [f"w{w}-{e}" for w in WORLDS for e in LEVELS]
    selected = [r for k in names for r in df.get(k, [])]
    if not selected:
        raise ValueError("no primary data")
    markers = ["o", "s", "^"]
    styles = ["solid", "dashed", "dotted"]
    handles = [
        Line2D([0], [0], lw=2, marker=m, markersize=5, color=c, ls=l, label=e)
        for m, c, l, e in zip(markers, COLORS, styles, LEVELS, strict=True)
    ]
    fig.legend(
        handles=handles,
        ncol=3,
        bbox_to_anchor=(0.96, 0.965),
        loc="upper right",
        frameon=False,
    )
    for i, w in enumerate(WORLDS):
        for j, (axis, denominator, title) in enumerate(
            [
                ("output", 1000, "Reported completion tokens (thousands)"),
                ("wall_ms", 60000, "Active controller minutes"),
            ]
        ):
            ax = axes[i, j]
            prepare(ax)
            ax.set_xlim(0, 1.065 * max(int(r[axis]) / denominator for r in selected))
            if i == 0:
                ax.set_title(title, pad=10, loc="left", fontsize=11, weight="bold")
            if j == 0:
                ax.set_ylabel("Supported edges")
            for level, m, c, l in zip(LEVELS, markers, COLORS, styles, strict=True):
                rows = df.get(f"w{w}-{level}", [])
                if not rows:
                    continue
                xx = [0] + [int(r[axis]) / denominator for r in rows]
                yy = [0] + [int(r["supported"]) for r in rows]
                ax.step(xx, yy, where="post", color=c, ls=l, lw=2.25)
                ax.plot(
                    xx[-1],
                    yy[-1],
                    marker=m,
                    c=c,
                    markeredgecolor="#fffefa",
                    markersize=7,
                )
                if int(rows[-1]["turn"]) < 12:
                    ax.annotate(
                        "Technical stop, turn " + rows[-1]["turn"],
                        (xx[-1], yy[-1]),
                        xytext=(0, 19),
                        textcoords="offset points",
                        color=c,
                        fontsize=9,
                        ha="center",
                        arrowprops=dict(arrowstyle="-", color=c, lw=0.8),
                    )
        fig.text(
            0.031,
            axes[i, 0].get_position().y0 + 0.076,
            str(w),
            ha="center",
            va="center",
            rotation=90,
            fontsize=12,
            weight="bold",
        )
    fig.text(
        0.045,
        0.058,
        "Points mark the last dispatched grant. The maximum is 16 distinct supported transitions.",
        size=10,
        color=MUTED,
    )
    fig.text(
        0.045,
        0.031,
        "World 660041, xhigh includes an interruption. Output omits missing usage. Active time excludes the unrecorded gap.",
        size=10,
        color=MUTED,
    )
    return fig


def save(fig, destination):
    fig.savefig(
        destination,
        metadata={"Date": None} if destination.suffix == ".svg" else {},
        dpi=130,
    )
    plt.close(fig)
    if destination.suffix == ".svg":
        destination.write_text(
            "\n".join(line.rstrip() for line in destination.read_text().splitlines())
            + "\n"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    save(pilot(data(args.folder)), args.file)
