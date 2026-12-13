"""Regenerate E.2 plots using the redacted settlement table only."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

from panel import ROOT
from plot import plt, prepare, Line2D, INK, MUTED
from matplotlib.ticker import MaxNLocator

STOCK = "#26538b"
SWIFT = "#b84f24"
TEAL = "#006859"


def save(fig, folder, name, png):
    dest = folder / (name + ".svg")
    fig.savefig(dest, metadata={"Date": None})
    dest.write_text("".join(s.rstrip() + "\n" for s in dest.read_text().splitlines()))
    if png:
        fig.savefig(png / (name + ".png"), dpi=110)
    plt.close(fig)


def fresh(folder, series, png):
    axes_spec = [
        ("output", "acquired", "Identifiable", "Completion tokens", 1),
        ("output", "supported", "Supported", "Completion tokens", 1),
        ("occupancy_ms", "supported", "Supported", "Provider seconds", 1000),
        ("thinking", "supported", "Supported", "Thinking positions", 1),
        ("context", "supported", "Supported", "Prompt positions", 1),
    ]
    fig, grid = plt.subplots(5, 2, figsize=(12, 10.3))
    fig.subplots_adjust(
        left=0.226, right=0.97, top=0.825, bottom=0.103, wspace=0.18, hspace=0.51
    )
    fig.text(
        0.04,
        0.954,
        "COLLEGIUM   /   II-C.0-E.2      •      FRESH INVESTIGATIONS",
        weight="bold",
        size=10,
        color=TEAL,
    )
    fig.text(
        0.04, 0.909, "From measurement to supported filing", weight="bold", size=21
    )
    handles = [
        Line2D([], [], marker=m, color=c, ls=l, label=label, ms=5, lw=2)
        for m, c, l, label in [("o", STOCK, "-", "Stock"), ("D", SWIFT, "--", "Swift")]
    ]
    fig.legend(
        handles=handles,
        loc="upper right",
        bbox_to_anchor=(0.978, 0.934),
        ncol=2,
        frameon=False,
    )
    for col, (stock, swift, label) in enumerate(
        [
            ("A0", "A1", "A   /   2694666390    ·    seed 1719"),
            ("A3", "A2", "B   /   4246166371    ·    seed 1721"),
        ]
    ):
        grid[0, col].set_title(label, weight="bold", loc="left", size=12, pad=14)
        for row, (x, y, title, cost, scale) in enumerate(axes_spec):
            ax = grid[row, col]
            prepare(ax)
            ax.set_yticks([0, 8, 16])
            ax.set_ylim(-1.5, 17.5)
            if not col:
                box = ax.get_position()
                pos = (box.y0 + box.y1) / 2
                fig.text(0.04, pos + 0.011, title, size=12, weight="bold")
                fig.text(0.04, pos - 0.013, cost, size=10, color=MUTED)
            peak = max(
                int(r[x])
                for arm in ("A0", "A1", "A2", "A3")
                for r in series[arm]
                if r[x]
            )
            ax.set_xlim(0, peak * 1.05 / scale)
            ax.xaxis.set_major_locator(MaxNLocator(5, steps=[1, 2, 2.5, 5, 10]))
            ax.xaxis.set_major_formatter("{x:,.0f}")
            for arm, c, m, ls in ((stock, STOCK, "o", "-"), (swift, SWIFT, "D", "--")):
                items = [r for r in series[arm] if r[x]]
                # Context is the prompt sent on the attempt. Avoid projecting
                # an outcome into an earlier request or extrapolating endpoints.
                xx = [int(r[x]) / scale for r in items]
                yy = [int(r[y]) for r in items]
                ax.step([0] + xx, [0] + yy, where="post", color=c, lw=2, ls=ls)
                ax.scatter(
                    xx,
                    yy,
                    marker=m,
                    edgecolors=c,
                    facecolors="#fffefa",
                    s=19,
                    lw=1.3,
                    zorder=4,
                )
                for u, v, r in zip(xx, yy, items, strict=True):
                    if r["accepted"] == "0":
                        ax.scatter(u, v, marker="x", s=35, color=INK, zorder=5)
    fig.text(
        0.04,
        0.041,
        "Each point is a settlement. Steps stop at the last observation. The vertical scale counts transitions out of 16.",
        size=10,
        color=MUTED,
    )
    fig.text(
        0.04,
        0.021,
        "Costs accumulate except in the last row, which uses each request’s prompt length. Thinking positions exclude native delimiters.",
        size=9.6,
        color=MUTED,
    )
    save(fig, folder, "fresh", png)


def expenditure(folder, series, png):
    """Disjoint pieces of the same inclusive bill on the two fresh worlds."""
    fig, ax = plt.subplots(figsize=(11.8, 5.5))
    fig.subplots_adjust(left=0.168, right=0.89, top=0.714, bottom=0.205)
    fig.text(
        0.04,
        0.93,
        "COLLEGIUM   /   II-C.0-E.2      •      FRESH INVESTIGATIONS",
        weight="bold",
        color=TEAL,
    )
    fig.text(0.04, 0.837, "Where the completion tokens went", weight="bold", size=20)
    blocks = [
        ("#244a6c", "Through sufficient evidence"),
        ("#147968", "From evidence to filing"),
        ("#efd9ad", "After filing"),
    ]
    fig.legend(
        handles=[Line2D([], [], color=c, lw=10, label=s) for c, s in blocks],
        loc="center left",
        bbox_to_anchor=(0.04, 0.77),
        frameon=False,
        ncol=3,
        fontsize=10,
    )
    order = ["A0", "A1", "A3", "A2"]
    for j, stage in enumerate(order):
        rows = series[stage]
        sufficient = next(int(r["output"]) for r in rows if int(r["acquired"]) == 16)
        complete = next(int(r["output"]) for r in rows if int(r["supported"]) == 16)
        total = int(rows[-1]["output"])
        y = 3 - j
        label = (
            ("A" if j < 2 else "B") + "   /   " + ("Stock" if j % 2 == 0 else "Swift")
        )
        ax.text(
            -0.024,
            y,
            label,
            va="center",
            ha="right",
            transform=ax.get_yaxis_transform(),
            weight="bold",
            size=11,
        )
        for pos, (a, b) in enumerate(
            ((0, sufficient), (sufficient, complete), (complete, total))
        ):
            ax.barh(y, b - a, left=a, color=blocks[pos][0], height=0.56)
            if b - a > 1900:
                ax.text(
                    (a + b) / 2,
                    y,
                    f"{b - a:,}",
                    va="center",
                    ha="center",
                    size=10,
                    weight="bold",
                    color=INK if pos == 2 else "white",
                )
            else:
                ax.text(
                    (a + b) / 2,
                    y + 0.31,
                    f"{b - a:,}",
                    va="bottom",
                    ha="center",
                    size=9,
                    color=INK,
                )
        ax.text(total + 340, y, f"{total:,}", weight="bold", va="center", size=11)
    ax.set_xlim(0, 30000)
    ax.set_ylim(-0.65, 3.58)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#e2e7e5")
    ax.axhline(1.5, lw=1, color="#d7dfde")
    ax.xaxis.set_major_formatter("{x:,.0f}")
    ax.set_xlabel(
        "Completion tokens across 16 successful opportunities",
        labelpad=10,
        weight="bold",
    )
    fig.text(
        0.04,
        0.044,
        "All four filed 16 supported transitions. The endpoint includes exploratory checks, record keeping and repeated responses.",
        color=MUTED,
        size=10,
    )
    save(fig, folder, "expenditure", png)


def historical(folder, series, png):
    fig, ax = plt.subplots(figsize=(11.8, 5.9))
    fig.subplots_adjust(left=0.23, right=0.78, top=0.755, bottom=0.184)
    fig.text(
        0.04,
        0.93,
        "COLLEGIUM   /   II-C.0-E.2      •      SHARED STOCK HISTORY",
        weight="bold",
        color=TEAL,
    )
    fig.text(
        0.04, 0.844, "Interpreting the same 17 measurements", size=20, weight="bold"
    )
    order = [k for k in ("H0", "H1", "H2", "H3", "M0", "M1") if series.get(k)]
    xmax = max(int(p["output"]) for k in order for p in series[k] if p["output"])
    ax.set_xlim(0, 1.05 * xmax)
    ax.set_ylim(-0.63, len(order) - 0.37)
    ax.spines["left"].set_visible(False)
    ax.set_yticks([])
    ax.grid(axis="x", color="#d7dfde")
    ax.set_axisbelow(True)
    ax.xaxis.set_major_formatter("{x:,.0f}")
    ax.xaxis.set_major_locator(MaxNLocator(6, integer=True))
    for n, arm in enumerate(order):
        y = len(order) - 1 - n
        stock = arm in ("H0", "H2")
        color = STOCK if stock else SWIFT
        suffix = "max" if arm[0] == "M" else "high"
        seed = 1719 if arm in ("H0", "H1", "M0") else 1721
        label = "Stock" if stock else "Swift"
        ax.text(
            -0.03,
            y,
            f"{arm}   {label}   {seed}   {suffix}",
            ha="right",
            va="center",
            weight="bold",
            color=color,
            transform=ax.get_yaxis_transform(),
        )
        rows = series[arm]
        for r in rows:
            if not r["output"]:
                continue
            width = int(r["generated"])
            start = int(r["output"]) - width
            ax.barh(
                y,
                width,
                height=0.43,
                left=start,
                color=color if r["after"] == "0" else "#cbd6db",
                edgecolor="#fffefa",
                linewidth=1.6,
            )
            if r["accepted"] == "0":
                ax.plot(start + width, y, marker="x", ms=9, color=INK)
        full = next((int(p["output"]) for p in rows if p["supported"] == "16"), None)
        if full is not None:
            ax.plot(full, y, marker="D", ms=8, color=TEAL, markeredgecolor="white")
        end = int(rows[-1]["output"])
        detail = f"Filed at {full:,}" if full else f"{rows[-1]['supported']} / 16 filed"
        if arm.startswith("M"):
            detail = "Single opening"
        ax.text(
            1.025,
            y + 0.102,
            detail,
            transform=ax.get_yaxis_transform(),
            va="center",
            size=10,
            weight="bold",
        )
        ax.text(
            1.025,
            y - 0.185,
            f"{end:,} total",
            color=MUTED,
            transform=ax.get_yaxis_transform(),
            va="center",
            size=9.5,
        )
        if n in (1, 3) and y:
            ax.axhline(y - 0.5, color="#d7dfde", lw=1)
    ax.set_xlabel("New completion tokens from event 141", labelpad=10, weight="bold")
    fig.text(
        0.04,
        0.071,
        "Each segment is one request. Diamonds mark complete supported filing. Gray shows work after filing.",
        size=10,
        color=MUTED,
    )
    fig.text(
        0.04,
        0.032,
        "All arms inherit 4,987 completion tokens. Maximum-effort openings stop after one request by design.",
        size=10,
        color=MUTED,
    )
    save(fig, folder, "substitution", png)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "folder",
        type=Path,
        nargs="?",
        default=ROOT / "docs/qualification/data/swift-inkling",
    )
    p.add_argument("--png", type=Path)
    args = p.parse_args()
    series = defaultdict(list)
    with (args.folder / "attempts.csv").open() as f:
        for r in csv.DictReader(f):
            series[r["stage"]].append(r)
    fresh(args.folder, series, args.png)
    expenditure(args.folder, series, args.png)
    if series.get("H0"):
        historical(args.folder, series, args.png)
