"""Render the compact settlement table. Zero-height trajectories remain visible."""

import argparse
import csv
import json
from pathlib import Path
from math import ceil

from panel import ROOT
from plot import plt, MUTED, prepare


def draw(folder, png=None):
    with (folder / "attempts.csv").open() as f:
        points = list(csv.DictReader(f))
    receipts = json.loads((folder / "boundary.json").read_text())["verified_entries"]
    prefix = sum(x["output"] for x in receipts[:3])
    historical = [(sum(r["output"] for r in receipts[:j]), 0, True) for j in (4, 5)]
    data = {"Historical": historical}
    for p in points:
        data.setdefault(p["arm"], []).append(
            (int(p["with_prefix"]), int(p["supported"]), not int(p["accepted"]))
        )
    labels = [k for k in ("Historical", "B0", "B1", "B0-R", "B1-R") if k in data]
    end = max(pts[-1][0] for pts in data.values())
    step = 2000 if end <= 18000 else 4000
    xmax = ceil(end / step) * step
    teal, navy, old = "#007065", "#21487d", "#a04b22"
    fig, axes = plt.subplots(
        len(labels), 1, sharex=True, figsize=(11.4, 2.9 + len(labels) * 0.95)
    )
    fig.subplots_adjust(left=0.225, right=0.815, top=0.786, bottom=0.16, hspace=0.37)
    fig.text(
        0.042,
        0.936,
        "INKLING 2 MINI     /     IQ4_NL      •      WHEEL 660047",
        weight="bold",
        color=teal,
        size=10,
    )
    fig.text(
        0.042,
        0.874,
        "Supported transitions by cumulative completion tokens",
        size=18,
        weight="bold",
    )
    fig.text(
        0.042,
        0.826,
        f"One researcher through turn 3. Each continuation starts after the same {prefix:,} tokens and 17 measurements.",
        color=MUTED,
        size=10.5,
    )
    for ax, k in zip(axes, labels, strict=True):
        color = old if k == "Historical" else (teal if k.startswith("B0") else navy)
        entries = data[k]
        prepare(ax)
        ax.set(
            xlim=(0, xmax),
            ylim=(-3, 19),
            yticks=[0, 16],
            xticks=range(0, xmax + 1, step),
        )
        ax.xaxis.set_major_formatter("{x:,.0f}")
        ax.axvspan(0, prefix, color="#eef0ed", zorder=0)
        ax.axvline(prefix, color="#829594", ls="--", lw=1)
        ax.plot([0, prefix], [0, 0], lw=2, color="#829594")
        ax.step(
            [prefix] + [p[0] for p in entries],
            [0] + [p[1] for p in entries],
            where="post",
            lw=2.5,
            color=color,
        )
        for x, y, bad in entries:
            ax.scatter(
                x,
                y,
                marker="x" if bad else "o",
                s=46 if bad else 30,
                facecolor=color,
                edgecolors=None,
                zorder=4,
            )
        first = next((x for x, y, _ in entries if y == 16), None)
        cap = 8192 if k.startswith("B1") else 4096
        ax.text(
            -0.305,
            0.62,
            f"{k}  ·  {cap:,}",
            transform=ax.transAxes,
            weight="bold",
            size=11,
            color=color,
        )
        detail = (
            "Warm · seed 1719"
            if k == "Historical"
            else ("Cold · seed 1721" if k.endswith("-R") else "Cold · seed 1719")
        )
        ax.text(-0.305, 0.21, detail, transform=ax.transAxes, color=MUTED, size=9.5)
        ax.text(
            1.035,
            0.6,
            f"{entries[-1][1]} / 16",
            transform=ax.transAxes,
            color=color,
            size=12,
            weight="bold",
        )
        label = f"Filed at {first:,}" if first else f"End at {entries[-1][0]:,}"
        ax.text(1.035, 0.18, label, transform=ax.transAxes, size=9.5, color=MUTED)
    axes[-1].set_xlabel(
        "Inclusive completion tokens, including the shared prefix",
        labelpad=10,
        weight="bold",
    )
    fig.text(
        0.042,
        0.034,
        "Dots mark accepted responses. Crosses mark failed attempts. The seed 1721 arms end after one request.",
        size=9.5,
        color=MUTED,
    )
    path = folder / "discovery.svg"
    fig.savefig(path, metadata=dict(Date=None))
    path.write_text(
        "".join(line.rstrip() + "\n" for line in path.read_text().splitlines())
    )
    if png:
        fig.savefig(png, dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "folder",
        type=Path,
        nargs="?",
        default=ROOT / "docs/qualification/data/inkling-budget",
    )
    args.add_argument("--png", type=Path)
    o = args.parse_args()
    draw(o.folder, o.png)
