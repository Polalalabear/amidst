#!/usr/bin/env python3
"""Build the P12 and P14 oral-defense figures from the recorded PR #936 and #940 metrics."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import NullLocator, PercentFormatter  # noqa: E402

DEFAULT_OUT_DIR = Path(__file__).resolve().parents[2] / "report" / "figures"
GITHUB = "https://github.com/Polalalabear/amidst"
INK = "#17243a"
MUTED = "#4e6076"
GRID = "#e3e9f0"
AXIS = "#aab8c9"
TEAL = "#00796b"
SLATE = "#415770"
VIOLET = "#6750a4"
BLUE = "#2458a6"
RUST = "#ad482a"

STYLE = {
    "font.family": "DejaVu Sans",
    "font.size": 13,
    "text.color": INK,
    "axes.labelcolor": INK,
    "axes.edgecolor": AXIS,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.axisbelow": True,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "grid.color": GRID,
    "grid.linewidth": 1.0,
    "svg.fonttype": "path",
    "svg.hashsalt": "amidst-oral-12min-942",
    "text.parse_math": False,
}

# PR #936, TRACKER_ROBUSTNESS_LOFO_20261205.md §§1–2. In-sample and B1 error
# percentages and the clip duration are also in PR #940's integrated-v2/summary.json.
DROPOUT_LEVELS = (0, 10, 20)
DROPOUT_SERIES = (
    ("N3-L (τ=0.2)", (76.86, 70.99, 68.50), TEAL, "o", "-", ((0, 13), (0, 16), (0, -16))),
    ("Rule B1", (75.34, 70.06, 59.87), SLATE, "s", (0, (4, 2)), ((0, -18), (-13, -18), (19, 13))),
    (
        "N3-L (τ=0.5)",
        (68.11, 63.76, 59.60),
        VIOLET,
        "^",
        (0, (1, 2)),
        ((0, -18), (0, -18), (0, -19)),
    ),
)
LOFO_ROWS = (
    ("Rule B1", 75.34, 17.53, 247.4),
    ("N3-L in-sample\n(τ=0.2)", 76.86, 11.24, 158.6),
    ("N3-L LOFO\nBlind held-out", 77.80, 12.57, 177.4),
)

# PR #940, PROPB_COLAB_160_HEAD_TO_HEAD_20261205.md §1 and propb-colab-160/summary.json.
VLM_ROWS = (
    ("Vega-U", 0.11, 0.8470, 0.7815),
    ("Qwen", 1.22, 0.8091, 0.9364),
    ("PropB", 2.05, 0.7758, 0.8523),
    ("N5", 7.11, 0.8625, 0.9255),
)
SAME_ROWS = (
    ("OpenAI N5 / PropB", "High-confidence SAME", 0.0, BLUE),
    ("Qwen2.5-VL-7B", "Raw class SAME", 47.5, RUST),
    ("Vega-U 0.8B", "Raw argmax SAME", 100.0, RUST),
)


def _sheet(title: str, subtitle: str, split: float, source: str, scope: str) -> plt.Figure:
    fig = plt.figure(figsize=(16, 9), facecolor="white")
    fig.suptitle(title, x=0.04, y=0.947, ha="left", fontsize=30, fontweight="bold")
    fig.text(0.04, 0.861, subtitle, fontsize=17, color=MUTED)
    fig.add_artist(plt.Line2D([split, split], [0.11, 0.806], transform=fig.transFigure, color=GRID))
    fig.add_artist(plt.Line2D([0.04, 0.96], [0.076, 0.076], transform=fig.transFigure, color=GRID))
    fig.text(0.04, 0.046, source, fontsize=11, color=MUTED)
    fig.text(0.96, 0.046, scope, ha="right", fontsize=11, color=MUTED)
    return fig


def _panel(fig: plt.Figure, x: float, letter: str, heading: str, detail: str) -> None:
    fig.text(x, 0.774, letter, fontsize=18, color=TEAL, fontweight="bold")
    fig.text(x + 0.03, 0.774, heading, fontsize=19, fontweight="bold")
    fig.text(x + 0.03, 0.733, detail, fontsize=13, color=MUTED)


def _robustness_lofo() -> plt.Figure:
    fig = _sheet(
        "N3-L holds up under dropout and on held-out families",
        "At 20% dropout, N3-L (τ=0.2) leads Rule B1 by 8.63 pp. Held-out follow rate is 77.80%.",
        0.51,
        "Evidence  PR #936 (#924) · PR #940 (#939) for full-clip duration",
        "Exploratory synthetic benchmark · Identity UNCONFIRMED",
    )
    _panel(
        fig, 0.04, "A", "Detection dropout curve", "28 segments · same dropout masks across methods"
    )
    _panel(
        fig,
        0.535,
        "B",
        "Leave-one-family-out generalization",
        "16 folds · threshold selected on the other families",
    )

    ax = fig.add_axes((0.088, 0.237, 0.384, 0.407))
    ax.set(xlim=(-2.5, 22.5), ylim=(55, 81), xlabel="Detection dropout", ylabel="Follow rate")
    ax.set_xticks(DROPOUT_LEVELS)
    ax.set_yticks((55, 60, 65, 70, 75, 80))
    ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.grid(axis="y")
    for name, follow_rates, color, marker, line, offsets in DROPOUT_SERIES:
        ax.plot(
            DROPOUT_LEVELS,
            follow_rates,
            color=color,
            marker=marker,
            linestyle=line,
            linewidth=2.8,
            markersize=7,
            label=name,
        )
        for dropout, rate, offset in zip(DROPOUT_LEVELS, follow_rates, offsets, strict=True):
            ax.annotate(
                f"{rate:.2f}%",
                (dropout, rate),
                offset,
                textcoords="offset points",
                ha="center",
                va="center",
                color=color,
                fontsize=13,
                fontweight="bold",
            )
    ax.legend(
        loc="lower left",
        bbox_to_anchor=(-0.03, 1.053),
        ncols=3,
        frameon=False,
        handlelength=1.65,
        columnspacing=1.15,
        fontsize=12,
    )
    fig.text(0.04, 0.145, "Follow rate change from 0% to 20% dropout", fontsize=13, color=MUTED)
    for x, (name, rates, color, *_style) in zip((0.04, 0.206, 0.338), DROPOUT_SERIES, strict=True):
        change = f"{rates[-1] - rates[0]:+.2f}".replace("-", "−")
        fig.text(x, 0.107, f"{name}  {change} pp", color=color, fontsize=12.5, fontweight="bold")

    ax = fig.add_axes((0.663, 0.237, 0.298, 0.407))
    ax.set(xlim=(0, 100), ylim=(-0.49, 2.49))
    ax.set_xticks((0, 25, 50, 75, 100))
    ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.set_yticks((2, 1, 0), [row[0] for row in LOFO_ROWS], fontsize=12.5, color=INK)
    ax.tick_params(axis="y", length=0, pad=9)
    ax.get_yticklabels()[-1].set_fontweight("bold")
    ax.grid(axis="x")
    for y, (_, follow, error, error_s) in zip((2, 1, 0), LOFO_ROWS, strict=True):
        ax.barh(y + 0.145, follow, height=0.225, color=TEAL)
        ax.barh(y - 0.145, error, height=0.225, color=RUST)
        ax.text(follow + 2, y + 0.145, f"{follow:.2f}%", va="center", color=TEAL, weight="bold")
        ax.text(error + 2, y - 0.145, f"{error:.2f}% ({error_s:.1f} s)", va="center", color=RUST)

    fig.text(0.565, 0.676, "●  Follow rate ↑", color=TEAL, fontsize=12.5, fontweight="bold")
    fig.text(0.72, 0.676, "●  Total error ↓", color=RUST, fontsize=12.5, fontweight="bold")
    fig.text(
        0.535,
        0.145,
        "Total error = (wrong-person + blind false-lock time) / 1,411.6 s.",
        fontsize=12.5,
        color=MUTED,
    )
    fig.text(
        0.535,
        0.107,
        "EFFECTIVE on all LOFO checks · No held-out follow-rate loss.",
        fontsize=12.5,
        fontweight="bold",
        color=TEAL,
    )
    return fig


def _vlm_calibration() -> plt.Figure:
    fig = _sheet(
        "Fast VLMs rank pairs well. Raw outputs need calibration.",
        "On the same 160 composite crop pairs, Colab models ran faster and overcalled SAME.",
        0.595,
        "Evidence  PR #940 (#939) · Same input pairs across all four configurations",
        "OpenAI Cloud / Colab NVIDIA L4 · Identity UNCONFIRMED",
    )
    _panel(fig, 0.04, "A", "Latency vs. discrimination", "Higher AUC means better ranking")
    _panel(
        fig,
        0.62,
        "B",
        "False-positive SAME on non-targets",
        "Decision rules used in the benchmark",
    )

    ax = fig.add_axes((0.088, 0.281, 0.471, 0.363))
    ax.set(xscale="log", xlim=(0.073, 12.0), ylim=(0.74, 0.965), ylabel="AUC")
    ax.set_yticks((0.75, 0.80, 0.85, 0.90, 0.95), ["0.75", "0.80", "0.85", "0.90", "0.95"])
    ax.set_xticks([row[1] for row in VLM_ROWS], [f"{s:.2f}\n{name}" for name, s, *_auc in VLM_ROWS])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.tick_params(axis="x", pad=7)
    ax.grid(axis="y")
    for _, latency, auc_a, auc_b in VLM_ROWS:
        ax.vlines(latency, min(auc_a, auc_b), max(auc_a, auc_b), color=AXIS, linewidth=1.4)
        for auc, color, marker in ((auc_a, BLUE, "o"), (auc_b, VIOLET, "D")):
            ax.scatter(latency, auc, color=color, marker=marker, s=63, zorder=3)
            ax.annotate(
                f"{auc:.4f}",
                (latency, auc),
                (0, 12 if auc == max(auc_a, auc_b) else -17),
                textcoords="offset points",
                ha="center",
                va="center",
                color=color,
                fontsize=12.5,
                fontweight="bold",
            )
    fig.text(0.088, 0.676, "●  AUC T vs A", color=BLUE, fontsize=12.5, fontweight="bold")
    fig.text(0.235, 0.676, "◆  AUC T vs B", color=VIOLET, fontsize=12.5, fontweight="bold")
    fig.text(0.324, 0.197, "Median latency (p50, seconds, log scale)", ha="center", fontsize=13)
    fig.text(
        0.04,
        0.144,
        "OpenAI gpt-6.1-terra · N5 high 2× ($0.25) / PropB low 1× ($0.06) per 100 pairs",
        fontsize=12,
        color=MUTED,
    )
    fig.text(
        0.04,
        0.111,
        "Colab L4 · Qwen2.5-VL-7B and Vega-U 0.8B · image 1× ($0.00 per 100 pairs)",
        fontsize=12,
        color=MUTED,
    )

    ax = fig.add_axes((0.624, 0.237, 0.335, 0.407))
    ax.set(xlim=(0, 100), ylim=(-0.42, 2.65))
    ax.set_xticks((0, 25, 50, 75, 100))
    ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.set_yticks([])
    ax.grid(axis="x")
    ax.spines["left"].set_visible(False)
    for y, (name, decision, rate, color) in zip((2, 1, 0), SAME_ROWS, strict=True):
        ax.barh(y, 100, height=0.255, color=GRID)
        ax.barh(y, rate, height=0.255, color=color)
        ax.text(0, y + 0.225, name, fontsize=14, fontweight="bold", va="bottom")
        ax.text(100, y + 0.225, decision, fontsize=12, color=MUTED, ha="right", va="bottom")
        if rate == 0:
            ax.plot(0, y, "o", color=color, markersize=7, clip_on=False)
        if rate == 100:
            ax.text(
                rate - 2, y, f"{rate:.1f}%", ha="right", va="center", weight="bold", color="white"
            )
        else:
            ax.text(rate + 2, y, f"{rate:.1f}%", va="center", color=color, weight="bold")

    fig.text(
        0.62,
        0.145,
        "Vega-U chose SAME on 160/160 pairs.",
        fontsize=13.5,
        color=RUST,
        weight="bold",
    )
    fig.text(
        0.62,
        0.107,
        "Calibrate raw decisions with K-set likelihood ratios.",
        fontsize=12.5,
        color=MUTED,
    )
    return fig


def _save(fig: plt.Figure, base_path: Path, source: str) -> None:
    svg_path = base_path.with_suffix(".svg")
    fig.savefig(svg_path, metadata={"Date": None, "Source": source})
    svg_lines = svg_path.read_text(encoding="utf-8").splitlines()
    cleaned_svg = "\n".join(line.rstrip() for line in svg_lines)
    svg_path.write_text(cleaned_svg + "\n", encoding="utf-8", newline="\n")
    fig.savefig(base_path.with_suffix(".png"), dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    out_dir = parser.parse_args().out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    with plt.style.context("default"), matplotlib.rc_context(STYLE):
        _save(_robustness_lofo(), out_dir / "fig_robustness_lofo_compact", f"{GITHUB}/pull/936")
        _save(_vlm_calibration(), out_dir / "fig_vlm_4way_calibration", f"{GITHUB}/pull/940")


if __name__ == "__main__":
    main()
