"""Render the #965 frozen-score coverage figure."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

ARMS = (
    ("B1", "Baseline"),
    ("N3-L", "N3-L   τ = 0.5"),
    ("929/N3-L-tau0.2", "N3-L   τ = 0.2"),
    ("929/N3-L+DT_softprior-tau0.2", "N3-L + DT   τ = 0.2"),
    ("951/calibrated-tau0.2", "OpenAI calibrated   τ = 0.2"),
    ("951/calibrated-dt-tau0.2", "OpenAI calibrated + DT   τ = 0.2"),
)
LAYERS = (
    ("CORRECT_BOX", "#1E526E", "Correct box"),
    ("CORRECT_POSITION", "#4E8292", "Correct position"),
    ("WRONG_CAMERA", "#794477", "Wrong camera"),
    ("WRONG_PERSON", "#BA6C89", "Wrong person"),
    ("MISLOCALIZED", "#EFADC4", "Mislocalized"),
    ("LOST", "#DC813D", "Lost"),
    ("NO_CORRECT_FROZEN_DETECTION", "#B9AA94", "No matching detection"),
    ("NO_CORRECT_OBSERVATION_MEMBER", "#E2D7C8", "No matching observation member"),
    ("NO_SEED", "#647187", "No seed throughout"),
    ("BEFORE_SEED", "#354252", "Before seed"),
)


def plot(report, prefix):
    matplotlib.rcParams.update(
        {
            "svg.hashsalt": "tracker-coverage-ceiling-965",
            "font.family": "DejaVu Sans",
            "font.size": 11,
        }
    )
    fig = plt.figure(figsize=(13.0, 7.2), facecolor="#F8FAFC")
    grid = fig.add_gridspec(
        1, 2, left=0.245, right=0.955, bottom=0.27, top=0.75, width_ratios=(1.65, 1.0), wspace=0.19
    )
    left = fig.add_subplot(grid[0])
    right = fig.add_subplot(grid[1], sharey=left)
    for ax in (left, right):
        ax.set_facecolor("#F8FAFC")
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.grid(axis="x", color="#E0E5EB", zorder=0)
        ax.tick_params(axis="both", length=0, pad=8, colors="#33465C")
        ax.set_axisbelow(True)
        ax.set_ylim(len(ARMS) - 0.5, -0.5)

    rows = [(label, report["arms"][key]) for key, label in ARMS]
    for y, (_, row) in enumerate(rows):
        current = 0
        for key, color, _ in LAYERS:
            width = 100 * row["visible_funnel"][key] / row["visible_ticks"]
            left.barh(y, width, left=current, color=color, height=0.56)
            current += width
        left.text(
            row["follow_pct"] - 1.4,
            y,
            f"{row['follow_pct']:.2f}%",
            ha="right",
            va="center",
            color="white",
            fontweight="bold",
            fontsize=10,
        )

        ceiling = row["sticky_camera_display_bound_pct"] or row["conditional_display_bound_pct"]
        right.hlines(y, row["follow_pct"], ceiling, color="#9BACB9", linewidth=2.5)
        right.scatter(row["follow_pct"], y, color="#1E526E", s=34, zorder=3)
        right.scatter(ceiling, y, facecolor="#F8FAFC", edgecolor="#1E526E", s=42, zorder=3)
        right.text(ceiling + 1.0, y, f"{ceiling:.2f}%", va="center", fontsize=9, color="#263B50")

    left.set_xlim(0, 100)
    left.set_xticks((0, 25, 50, 75, 100), ("0%", "25%", "50%", "75%", "100%"))
    left.set_yticks(range(len(rows)), labels=[label for label, _ in rows])
    right.set_xlim(60, 103)
    right.set_xticks((60, 70, 80, 90, 100), ("60%", "70%", "80%", "90%", "100%"))
    right.tick_params(labelleft=False)
    left.set_title(
        "Outcome per GT-visible tick", loc="left", color="#182D42", fontweight="bold", pad=13
    )
    right.set_title(
        "Measured  •   Conditional bound  ○",
        loc="left",
        color="#182D42",
        fontweight="bold",
        pad=13,
        fontsize=10.5,
    )
    fig.text(
        0.055,
        0.92,
        "Tracking coverage and the available evidence",
        fontsize=27,
        color="#172B40",
        fontweight="bold",
    )
    fig.text(
        0.055,
        0.863,
        "28 segments · 5,450 GT-visible ticks · 0.2 s per tick · frozen E3/E6 detections",
        fontsize=13,
        color="#465D72",
    )
    handles = [Patch(facecolor=color, label=label) for _, color, label in LAYERS]
    fig.legend(
        handles=handles,
        ncols=5,
        loc="lower left",
        bbox_to_anchor=(0.055, 0.105),
        frameon=False,
        fontsize=9,
        handlelength=1.2,
        columnspacing=1.5,
    )
    fig.text(
        0.055,
        0.06,
        "Baseline bound retains its recorded position-only successes. N3 bounds retain the frozen seed "
        "and camera-selection policy.",
        fontsize=9,
        color="#465D72",
    )
    fig.text(
        0.055,
        0.035,
        "Colored error layers have a matching raw box (Baseline) or observation member (N3). "
        "Blind intervals are excluded.",
        fontsize=9,
        color="#465D72",
    )
    fig.savefig(prefix.with_suffix(".png"), dpi=180)
    svg = prefix.with_suffix(".svg")
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("prefix", type=Path)
    args = parser.parse_args()
    plot(json.loads(args.summary.read_bytes()), args.prefix)


if __name__ == "__main__":
    main()
