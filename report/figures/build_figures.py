#!/usr/bin/env python3
"""Generate Amidst Q1-Q5 report figures from committed JSON inputs.

Two figure sets are written as SVG by default, with optional PNG and JPG export:
- evidence figures (fig1-fig8) from a unified_analysis_v1 JSON file;
- reader-facing poster/slide/paper figures (fig9-fig12, see poster_figures.py) from
  hard_case_summary_input.json plus, once it exists, report/data/e8_vega_results.json.

Rules enforced:
- Reads ONLY those JSON files (no raw metric recalculation).
- Never imports or modifies scripts/evaluation/.
- Runs headlessly via matplotlib Agg backend.
- Marks PLACEHOLDER/MISSING entries explicitly and preserves UNCONFIRMED identity
  and Colab-vs-demo hardware caveats on every figure.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import poster_figures  # noqa: E402

FIGURES_DIR = Path(__file__).resolve().parent
REPO_ROOT = FIGURES_DIR.parents[1]
DEFAULT_INPUT = FIGURES_DIR / "e6_formal_input.json"
DEFAULT_SUMMARY_INPUT = FIGURES_DIR / "hard_case_summary_input.json"
DEFAULT_VEGA_RESULTS = REPO_ROOT / "report" / "data" / "e8_vega_results.json"

REQUIRED_TOP_LEVEL_KEYS = (
    "schema_version",
    "datapack_manifest_sha256",
    "identity_status",
    "hardware_provenance",
    "sources",
    "five_way_comparison",
    "latency_breakdown",
    "e6_verdict",
)

EXPECTED_SCHEMA_VERSION = "unified_analysis_v1"

PALETTE = {
    "rule": "#1d4ed8",
    "api_ao": "#dc2626",
    "api_aol": "#ea580c",
    "api_zero": "#0d9488",
    "local": "#7c3aed",
    "reference": "#0f766e",
    "placeholder": "#cbd5e1",
    "placeholder_edge": "#64748b",
    "ink": "#0f172a",
    "muted": "#475569",
    "grid": "#e2e8f0",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_unified_analysis(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Input JSON root must be an object.")
    missing = [k for k in REQUIRED_TOP_LEVEL_KEYS if k not in data]
    if missing:
        raise ValueError(f"Missing required unified_analysis_v1 keys: {', '.join(missing)}")
    if data.get("schema_version") != EXPECTED_SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported schema_version: {data.get('schema_version')!r} "
            f"(expected {EXPECTED_SCHEMA_VERSION!r})"
        )
    fw = data.get("five_way_comparison")
    if not isinstance(fw, dict) or not isinstance(fw.get("entries"), list) or not fw["entries"]:
        raise ValueError("five_way_comparison.entries must be a non-empty list.")
    lb = data.get("latency_breakdown")
    if not isinstance(lb, dict) or "aol_zero_latency_approx" not in lb:
        raise ValueError("latency_breakdown.aol_zero_latency_approx is required.")
    return data


def _configure_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": [
                "Microsoft JhengHei",
                "Noto Sans CJK TC",
                "PingFang TC",
                "WenQuanYi Zen Hei",
                "DejaVu Sans",
            ],
            "axes.unicode_minus": False,
            "font.size": 10,
            "axes.titlesize": 11.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 10,
            "axes.edgecolor": "#cbd5e1",
            "axes.linewidth": 0.9,
            "xtick.color": PALETTE["ink"],
            "ytick.color": PALETTE["ink"],
            "text.color": PALETTE["ink"],
            "figure.facecolor": "white",
            "axes.facecolor": "#ffffff",
            "svg.fonttype": "none",
            "svg.hashsalt": "amidst-report",
        }
    )


def _save_fig(fig: plt.Figure, out_dir: Path, stem: str, *, raster: bool) -> list[Path]:
    svg_path = out_dir / f"{stem}.svg"
    fig.savefig(svg_path, format="svg", bbox_inches="tight", metadata={"Date": None})
    # Strip matplotlib's trailing spaces on SVG path lines so git diff --check stays clean
    cleaned_svg = "\n".join(line.rstrip() for line in svg_path.read_text(encoding="utf-8").splitlines()) + "\n"
    svg_path.write_text(cleaned_svg, encoding="utf-8", newline="\n")
    paths = [svg_path]
    if raster:
        png_path = out_dir / f"{stem}.png"
        jpg_path = out_dir / f"{stem}.jpg"
        fig.savefig(png_path, format="png", dpi=200, bbox_inches="tight")
        fig.savefig(jpg_path, format="jpg", dpi=200, bbox_inches="tight", pil_kwargs={"quality": 92})
        paths.extend((png_path, jpg_path))
    plt.close(fig)
    return paths


def _display_group(label: str) -> str:
    """Map the legacy rule identifier in frozen figure inputs to its public name."""
    return re.sub(r"^B1(?=$|[ +_|])", "Baseline", label)


def _entry_by_id(entries: list[dict[str, Any]], party_id: str) -> dict[str, Any] | None:
    for item in entries:
        if item.get("party_id") == party_id:
            return item
    return None


def build_fig1_e3_e5_summary(data: dict[str, Any], out_dir: Path, *, raster: bool = False) -> list[Path]:
    """Fig 1: E3/E5 frozen comparison (Baseline Rule vs API AO offline K=3 vs API AO-L simlive K=1)."""
    entries = data["five_way_comparison"]["entries"]
    selected_ids = ["b1_rule", "api_ao", "api_aol"]
    labels = ["Baseline Rule\n(E3/E5)", "API AO\n(Offline K=3)", "API AO-L\n(SimLive K=1)"]
    colors = [PALETTE["rule"], PALETTE["api_ao"], PALETTE["api_aol"]]

    wrong_s: list[float] = []
    blind_s: list[float] = []
    correct_pct: list[float] = []
    avail_flags: list[bool] = []

    for pid in selected_ids:
        entry = _entry_by_id(entries, pid)
        m = (entry or {}).get("metrics", {})
        is_avail = bool(entry and entry.get("status") == "AVAILABLE")
        avail_flags.append(is_avail)
        wrong_s.append(float(m["wrong_target_s"]) if m.get("wrong_target_s") is not None else 0.0)
        blind_s.append(float(m["blind_lock_s"]) if m.get("blind_lock_s") is not None else 0.0)
        correct_pct.append(
            float(m["correct_rate"]) * 100.0 if m.get("correct_rate") is not None else 0.0
        )

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.8))
    fig.subplots_adjust(wspace=0.28, bottom=0.22, top=0.82)

    # Left panel: Wrong-Target s & Blind-Lock s (lower is better)
    x = np.arange(len(labels))
    w = 0.34
    bars_wp = axes[0].bar(x - w / 2, wrong_s, width=w, color="#dc2626", alpha=0.88, label="Wrong-Target (s)")
    bars_bl = axes[0].bar(x + w / 2, blind_s, width=w, color="#f59e0b", alpha=0.88, label="Blind-Lock (s)")
    axes[0].set_title("Error Duration (16 segments; lower is better)")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels)
    axes[0].set_ylabel("Seconds (s)")
    axes[0].grid(axis="y", color=PALETTE["grid"], linestyle="--", linewidth=0.8)
    axes[0].set_axisbelow(True)
    axes[0].legend(frameon=False, loc="upper right")
    max_s = max(max(wrong_s, default=1.0), max(blind_s, default=1.0), 10.0)
    axes[0].set_ylim(0, max_s * 1.22)
    for bar, ok in zip(bars_wp, avail_flags):
        val = bar.get_height()
        txt = f"{val:.1f}s" if ok else "N/A"
        axes[0].text(bar.get_x() + bar.get_width() / 2, val + max_s * 0.02, txt, ha="center", va="bottom", fontsize=8.5)
    for bar, ok in zip(bars_bl, avail_flags):
        val = bar.get_height()
        txt = f"{val:.1f}s" if ok else "N/A"
        axes[0].text(bar.get_x() + bar.get_width() / 2, val + max_s * 0.02, txt, ha="center", va="bottom", fontsize=8.5)

    # Right panel: Follow / Correct Rate (%) (higher is better)
    bars_cr = axes[1].bar(x, correct_pct, width=0.52, color=colors, alpha=0.9)
    axes[1].set_title("Follow / Correct Rate (higher is better)")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels)
    axes[1].set_ylabel("Correct Rate (%)")
    axes[1].set_ylim(0, 100)
    axes[1].grid(axis="y", color=PALETTE["grid"], linestyle="--", linewidth=0.8)
    axes[1].set_axisbelow(True)
    for bar, ok in zip(bars_cr, avail_flags):
        val = bar.get_height()
        txt = f"{val:.1f}%" if ok else "PLACEHOLDER"
        axes[1].text(bar.get_x() + bar.get_width() / 2, val + 2.2, txt, ha="center", va="bottom", fontsize=9, fontweight="bold")

    fig.suptitle(
        "E3 / E5 Frozen Evaluation Summary: Rule Baseline vs Open Agent (AO / AO-L)",
        fontsize=13,
        fontweight="bold",
        y=0.96,
    )
    fig.text(
        0.5,
        0.05,
        f"Frozen verdicts unchanged — E3: Not Supported | E5: H8a Not Supported, H8b Not Supported, "
        f"H8c Inconclusive, H8d (AO-L, K=1) Not Supported\n"
        f"Identity: {data['identity_status']} | Datapack MANIFEST SHA-256: {data['datapack_manifest_sha256'][:16]}...",
        ha="center",
        va="center",
        fontsize=8.5,
        color=PALETTE["muted"],
    )
    return _save_fig(fig, out_dir, "fig1_e3_e5_summary", raster=raster)


def build_fig2_five_way_comparison(data: dict[str, Any], out_dir: Path, *, raster: bool = False) -> list[Path]:
    """Fig 2: Five-way comparison across reference, rule, API, and local models (PLACEHOLDER slots clearly hatched)."""
    entries = data["five_way_comparison"]["entries"]
    labels = [_display_group(e.get("label", e.get("party_id", "?"))) for e in entries]
    y_pos = np.arange(len(entries))

    fig, ax = plt.subplots(figsize=(11.5, 5.6))
    fig.subplots_adjust(left=0.28, right=0.95, top=0.84, bottom=0.18)

    category_colors = {
        "reference": PALETTE["reference"],
        "rule": PALETTE["rule"],
        "api": PALETTE["api_ao"],
        "local_option": PALETTE["local"],
        "local_vlm": "#6d28d9",
        "local_diffusion": "#9333ea",
    }

    for idx, entry in enumerate(entries):
        status = entry.get("status", "PLACEHOLDER")
        metrics = entry.get("metrics") or {}
        cr = metrics.get("correct_rate")
        pid = entry.get("party_id", "")
        if status == "AVAILABLE" and cr is not None:
            val = float(cr) * 100.0
            color = PALETTE["api_aol"] if pid == "api_aol" else category_colors.get(entry.get("category", ""), PALETTE["rule"])
            if pid == "api_aol_zero_latency":
                color = PALETTE["api_zero"]
            ax.barh(idx, val, height=0.62, color=color, alpha=0.9)
            dp_acc = metrics.get("decision_point_accuracy")
            suffix = f"  (DP acc: {dp_acc * 100:.1f}%)" if dp_acc is not None else ""
            ax.text(val + 1.5, idx, f"{val:.1f}%{suffix}", va="center", ha="left", fontsize=9, fontweight="bold")
        else:
            # Explicit hatched PLACEHOLDER bar so pending #732 slots are unmistakable
            ax.barh(
                idx,
                100.0,
                height=0.62,
                color=PALETTE["placeholder"],
                edgecolor=PALETTE["placeholder_edge"],
                hatch="///",
                alpha=0.45,
                linewidth=0.9,
            )
            tag = entry.get("placeholder_tag") or (
                "PLACEHOLDER" if status == "PLACEHOLDER" else f"{status} (no value)"
            )
            ax.text(50.0, idx, tag, va="center", ha="center", fontsize=8.8, fontweight="bold", color="#334155")

    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=9.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 118)
    ax.set_xlabel("Follow / Correct Rate (%)")
    ax.set_title(
        f"Five-Way Comparison ({data['five_way_comparison'].get('dataset_scope', 'unknown scope')}): "
        "Script Answer / Rule / API / Local Models",
        fontsize=12,
        fontweight="bold",
        pad=12,
    )
    ax.grid(axis="x", color=PALETTE["grid"], linestyle="--", linewidth=0.8)
    ax.set_axisbelow(True)

    e6_text = data.get("e6_verdict", {}).get("verbatim_verdict_text", "PENDING")
    fig.text(
        0.5,
        0.04,
        f"E7 local models are exploratory (Colab Pro GPU latency != local demo latency) | E6 status: {e6_text}\n"
        f"Identity: {data['identity_status']} | Source schema: {data['schema_version']} | "
        f"Datapack SHA-256: {data['datapack_manifest_sha256'][:16]}...",
        ha="center",
        va="center",
        fontsize=8.3,
        color=PALETTE["muted"],
    )
    return _save_fig(fig, out_dir, "fig2_five_way_comparison", raster=raster)


def build_fig3_latency_breakdown(data: dict[str, Any], out_dir: Path, *, raster: bool = False) -> list[Path]:
    """Fig 3: Per-model latency (p50/p95 ms) and AO-L zero-latency approximation diagnostic."""
    lb = data["latency_breakdown"]
    per_model = lb.get("per_model_latency_ms") or []
    approx = lb.get("aol_zero_latency_approx") or {}

    fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.9))
    fig.subplots_adjust(wspace=0.32, bottom=0.22, top=0.82)

    # Left panel: p50 / p95 latency
    ax0 = axes[0]
    if per_model:
        y = np.arange(len(per_model))
        names = [f"{m.get('party_id', '?')}\n({m.get('acceleration', '?')})" for m in per_model]
        max_ms = max(
            [float(m["p95_ms"]) for m in per_model if m.get("p95_ms") is not None]
            + [float(m["p50_ms"]) for m in per_model if m.get("p50_ms") is not None]
            + [12000.0]
        )
        for idx, m in enumerate(per_model):
            p50 = m.get("p50_ms")
            p95 = m.get("p95_ms")
            if p50 is not None and p95 is not None:
                ax0.barh(idx - 0.17, float(p50), height=0.32, color="#2563eb", label="p50 (ms)" if idx == 0 else "")
                ax0.barh(idx + 0.17, float(p95), height=0.32, color="#ef4444", alpha=0.85, label="p95 (ms)" if idx == 0 else "")
                ax0.text(float(p95) + max_ms * 0.02, idx, f"{int(p50)} / {int(p95)} ms", va="center", fontsize=8.2)
            else:
                ax0.barh(
                    idx,
                    max_ms * 0.88,
                    height=0.58,
                    color=PALETTE["placeholder"],
                    edgecolor=PALETTE["placeholder_edge"],
                    hatch="///",
                    alpha=0.45,
                )
                ax0.text(
                    max_ms * 0.44,
                    idx,
                    "PLACEHOLDER (Colab != demo)",
                    va="center",
                    ha="center",
                    fontsize=8.2,
                    fontweight="bold",
                    color="#334155",
                )
        ax0.set_yticks(y)
        ax0.set_yticklabels(names, fontsize=8.8)
        ax0.invert_yaxis()
        ax0.set_xlim(0, max_ms * 1.28)
        ax0.legend(frameon=False, loc="lower right")
    else:
        ax0.text(0.5, 0.5, "No latency entries", ha="center", va="center")
    ax0.set_xlabel("Latency (ms)")
    ax0.set_title("Per-Model Latency (p50 / p95 ms)")
    ax0.grid(axis="x", color=PALETTE["grid"], linestyle="--", linewidth=0.8)
    ax0.set_axisbelow(True)

    # Right panel: AO-L Expired Rate & Zero-Latency Approximation Diagnostic
    ax1 = axes[1]
    actual_cr = approx.get("api_aol_actual_correct_rate")
    zero_cr = approx.get("api_aol_zero_latency_correct_rate")
    exp_rate = approx.get("api_aol_expired_rate")
    exp_calls = approx.get("api_aol_expired_calls")
    tot_calls = approx.get("api_aol_total_calls")

    bar_labels = ["AO-L Actual\nCorrect Rate", "AO-L Zero-Latency\n(APPROXIMATION)", "AO-L Expired\nCall Rate"]
    x1 = np.arange(len(bar_labels))
    vals = [
        float(actual_cr) * 100.0 if actual_cr is not None else None,
        float(zero_cr) * 100.0 if zero_cr is not None else None,
        float(exp_rate) * 100.0 if exp_rate is not None else None,
    ]
    bar_colors = [PALETTE["api_aol"], PALETTE["api_zero"], "#64748b"]

    for i, (v, c) in enumerate(zip(vals, bar_colors)):
        if v is not None:
            ax1.bar(i, v, width=0.52, color=c, alpha=0.9)
            extra = f"\n({exp_calls}/{tot_calls})" if i == 2 and exp_calls is not None and tot_calls is not None else ""
            ax1.text(i, v + 2.5, f"{v:.1f}%{extra}", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
        else:
            ax1.bar(
                i,
                85.0,
                width=0.52,
                color=PALETTE["placeholder"],
                edgecolor=PALETTE["placeholder_edge"],
                hatch="///",
                alpha=0.45,
            )
            ax1.text(i, 42.5, "PLACEHOLDER\n(approx pending)", ha="center", va="center", fontsize=8.2, fontweight="bold", color="#334155")

    ax1.set_xticks(x1)
    ax1.set_xticklabels(bar_labels, fontsize=8.8)
    ax1.set_ylim(0, 105)
    ax1.set_ylabel("Percentage (%)")
    ax1.set_title("AO-L Bottleneck & Zero-Latency Diagnostic")
    ax1.grid(axis="y", color=PALETTE["grid"], linestyle="--", linewidth=0.8)
    ax1.set_axisbelow(True)

    fig.suptitle(
        "Latency Breakdown & AO-L Zero-Latency Diagnostic (Approximation)",
        fontsize=13,
        fontweight="bold",
        y=0.96,
    )
    approx_note = approx.get("approximation_note", "Approximation only; tracker state not re-simulated.")
    fig.text(
        0.5,
        0.05,
        f"APPROXIMATION NOTE: {approx_note}\n"
        f"Hardware note: Colab Pro GPU latency != local demo latency | Identity: {data['identity_status']}",
        ha="center",
        va="center",
        fontsize=8.2,
        color=PALETTE["muted"],
    )
    return _save_fig(fig, out_dir, "fig3_latency_breakdown", raster=raster)


def build_fig8_e6_formal_results(data: dict[str, Any], out_dir: Path, *, raster: bool = False) -> list[Path]:
    """Fig 8: E6 formal results (M=12, N_dp=48): 4 primary arms + 2 exploratory ablations."""
    summary = data["e6_formal_summary"]
    primary = summary["primary_arms"]
    exploratory = summary.get("exploratory_ablations") or []
    arms = primary + exploratory
    n_primary = len(primary)

    labels = [_display_group(a.get("label", a["arm_id"])).replace("_", "\n") for a in arms]
    dp_pct = [float(a["full_track_dp_acc"]) * 100.0 for a in arms]
    follow_pct = [float(a["follow_rate"]) * 100.0 for a in arms]
    wp_s = [float(a["wrong_person_s"]) for a in arms]
    blind_s = [float(a["blind_false_lock_s"]) for a in arms]

    x = np.arange(len(arms))
    w = 0.36

    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.6))
    fig.subplots_adjust(wspace=0.26, bottom=0.26, top=0.80)

    def _shade_exploratory(ax: plt.Axes) -> None:
        if exploratory:
            split_x = n_primary - 0.5
            ax.axvline(split_x, color="#64748b", linestyle="--", linewidth=1.2)
            ax.axvspan(split_x, len(arms) - 0.5, color="#f1f5f9", alpha=0.75, zorder=0)
            y_top = ax.get_ylim()[1]
            ax.text(
                split_x + len(exploratory) / 2.0,
                y_top * 0.94,
                "探索性，不進 Holm\n(Exploratory)",
                ha="center",
                va="top",
                fontsize=8.3,
                fontweight="bold",
                color="#475569",
                bbox={"boxstyle": "round,pad=0.25", "facecolor": "#ffffff", "edgecolor": "#cbd5e1", "alpha": 0.9},
            )

    # Left panel: full_track_dp_acc & follow_rate (%)
    ax0 = axes[0]
    b_dp = ax0.bar(x - w / 2, dp_pct, width=w, color="#1d4ed8", alpha=0.9, label="full_track_dp_acc (%)")
    b_fl = ax0.bar(x + w / 2, follow_pct, width=w, color="#0d9488", alpha=0.88, label="Follow Rate (%)")
    ax0.set_title("Accuracy & Follow Rate (higher is better)\nM=12, N_dp=48 (VISIBLE 43, FULL_BLIND 5)")
    ax0.set_xticks(x)
    ax0.set_xticklabels(labels, fontsize=8.4)
    ax0.set_ylabel("Percentage (%)")
    ax0.set_ylim(0, 105)
    ax0.grid(axis="y", color=PALETTE["grid"], linestyle="--", linewidth=0.8)
    ax0.set_axisbelow(True)
    ax0.legend(frameon=False, loc="upper left", fontsize=8.5)
    _shade_exploratory(ax0)
    for bar_dp, bar_fl in zip(b_dp, b_fl):
        v_dp = bar_dp.get_height()
        v_fl = bar_fl.get_height()
        # Stagger vertical offset slightly when adjacent bar values are close (e.g., 70.8% vs 73.7%)
        dp_off = 1.4
        fl_off = 3.8 if abs(v_dp - v_fl) < 6.0 and v_fl >= v_dp else 1.4
        if abs(v_dp - v_fl) < 6.0 and v_dp > v_fl:
            dp_off = 3.8
        ax0.text(bar_dp.get_x() + bar_dp.get_width() / 2, v_dp + dp_off, f"{v_dp:.1f}%", ha="center", va="bottom", fontsize=7.6)
        ax0.text(bar_fl.get_x() + bar_fl.get_width() / 2, v_fl + fl_off, f"{v_fl:.1f}%", ha="center", va="bottom", fontsize=7.6)

    # Right panel: wrong_person_s & blind_false_lock_s (s)
    ax1 = axes[1]
    b_wp = ax1.bar(x - w / 2, wp_s, width=w, color="#dc2626", alpha=0.88, label="Wrong-Person (s)")
    b_bl = ax1.bar(x + w / 2, blind_s, width=w, color="#f59e0b", alpha=0.88, label="Blind False-Lock (s)")
    ax1.set_title("Error Duration — Absolute Seconds (lower is better)\nWrong-Person (s) & Blind False-Lock (s)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.4)
    ax1.set_ylabel("Seconds (s)")
    max_err = max(max(wp_s, default=1.0), max(blind_s, default=1.0), 10.0)
    ax1.set_ylim(0, max_err * 1.28)
    ax1.grid(axis="y", color=PALETTE["grid"], linestyle="--", linewidth=0.8)
    ax1.set_axisbelow(True)
    ax1.legend(frameon=False, loc="upper left", fontsize=8.5)
    _shade_exploratory(ax1)
    for bar in b_wp:
        v = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, v + max_err * 0.02, f"{v:.1f}s", ha="center", va="bottom", fontsize=7.8)
    for bar in b_bl:
        v = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, v + max_err * 0.02, f"{v:.1f}s", ha="center", va="bottom", fontsize=7.8)

    fig.suptitle(
        "E6 Formal Evaluation Results (M=12, N_dp=48; Primary Arms vs. Exploratory Ablations)",
        fontsize=13,
        fontweight="bold",
        y=0.96,
    )
    fig.text(
        0.5,
        0.065,
        "P1 (DEANCHOR - AO_ORIG)  INCONCLUSIVE（無法判斷） | "
        "P2 (DEANCHOR_HIST_SUM - Baseline)  NOT_SUPPORTED（改良後仍未證實優於現有規則。錯人與誤報增加、召回率與決策點正確率下降）\n"
        "單次配對／S3／S4 未執行或未計算（X12/X13） | "
        "TRUE_DEPARTURE: 樣本中無此分層，不報數字（X2） | "
        f"Identity: {data['identity_status']}",
        ha="center",
        va="center",
        fontsize=8.1,
        color=PALETTE["muted"],
    )
    return _save_fig(fig, out_dir, "fig8_e6_formal_results", raster=raster)


# ---------------------------------------------------------------------------------------------- E8 (#780, optional)
E8_LEVELS = ("L0", "L0c", "L1", "L2", "L3", "L4", "L3F")
E8_MODELS = {"laya_text": "#7c3aed", "laya_typed": "#a855f7", "qwen3b": "#ea580c", "qwen7b": "#dc2626"}
E8_BASELINES = {"FIRST|L0c": "FIRST", "RANDOM|L0c": "RANDOM", "Baseline|L0c": "Baseline (KEEP)", "FIRST_RED|L1": "FIRST_RED",
                "NEAREST_RED|L2": "NEAREST_RED"}


def _e8_footer(fig: plt.Figure, e8: dict[str, Any]) -> None:
    fig.text(0.5, 0.02, f"E8 (#780) conclusion: {e8.get('conclusion')} | Identity: {e8.get('identity_status')} | "
             "Colab GPU latency != local demo latency", ha="center", va="center", fontsize=8.5, color=PALETTE["muted"])


def build_fig4_e8_information_ladder(e8: dict[str, Any], out_dir: Path, *, raster: bool = False) -> list[Path]:
    """Fig 4: Part-1 majority accuracy by information level per model, with the rule baselines as reference lines."""
    acc = {_display_group(k): v for k, v in (e8.get("accuracy") or {}).items()}
    fig, ax = plt.subplots(figsize=(10.5, 5.0))
    fig.subplots_adjust(bottom=0.2, right=0.78)
    x = np.arange(len(E8_LEVELS))
    for model, color in E8_MODELS.items():
        ys = [acc.get(f"{model}|{lv}") for lv in E8_LEVELS]
        pts = [(i, y) for i, y in enumerate(ys) if y is not None]
        if pts:
            ax.plot([p[0] for p in pts], [p[1] * 100 for p in pts], marker="o", color=color, label=model, linewidth=1.8)
    styles = ("--", ":", "-.", (0, (5, 2)), (0, (1, 1)))
    for (key, label), ls in zip(E8_BASELINES.items(), styles):
        if acc.get(key) is not None:
            ax.axhline(acc[key] * 100, color=PALETTE["rule"], linestyle=ls, linewidth=1.0, alpha=0.75, label=f"{label} ({key.split('|')[1]})")
    ax.set_xticks(x)
    ax.set_xticklabels(E8_LEVELS)
    ax.set_xlabel("Information level")
    ax.set_ylabel("Majority accuracy over orders p0/p1/p2 (%)")
    ax.set_ylim(0, 100)
    ax.grid(axis="y", color=PALETTE["grid"], linestyle="--", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=8.5)
    ax.set_title("E8 Part 1: Accuracy by Information Level (Models vs Rule Baselines)")
    _e8_footer(fig, e8)
    return _save_fig(fig, out_dir, "fig4_e8_information_ladder", raster=raster)


def build_fig5_e8_position_bias(e8: dict[str, Any], out_dir: Path, *, raster: bool = False) -> list[Path]:
    """Fig 5: first-option rate (mean over orders) and order agreement per group and level."""
    fo = e8.get("first_option_rate") or {}
    oa = e8.get("order_agreement") or {}
    keys = sorted(oa)
    mean_fo = []
    for k in keys:
        vals = [v for kk, v in fo.items() if kk.rsplit("|", 1)[0] == k and v is not None]
        mean_fo.append(sum(vals) / len(vals) * 100 if vals else 0.0)
    fig, axes = plt.subplots(1, 2, figsize=(12, max(4.0, 0.28 * len(keys) + 1.5)), sharey=True)
    fig.subplots_adjust(wspace=0.08, bottom=0.12)
    y = np.arange(len(keys))
    axes[0].barh(y, mean_fo, color=PALETTE["api_aol"], alpha=0.85)
    axes[0].set_title("First-option rate (mean of p0/p1/p2)")
    axes[0].set_xlim(0, 100)
    axes[0].set_xlabel("%")
    axes[1].barh(y, [(oa[k] or 0) * 100 for k in keys], color=PALETTE["reference"], alpha=0.85)
    axes[1].set_title("Answer agreement across the three orders")
    axes[1].set_xlim(0, 100)
    axes[1].set_xlabel("%")
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(keys, fontsize=8)
    axes[0].invert_yaxis()
    for ax in axes:
        ax.grid(axis="x", color=PALETTE["grid"], linestyle="--", linewidth=0.8)
        ax.set_axisbelow(True)
    fig.suptitle("E8 Part 1: Position Bias and Order Stability", fontsize=12, fontweight="bold")
    _e8_footer(fig, e8)
    return _save_fig(fig, out_dir, "fig5_e8_position_bias", raster=raster)


def build_fig6_e8_part2_errors(e8: dict[str, Any], out_dir: Path, *, raster: bool = False) -> list[Path]:
    """Fig 6: Part-2 closed-loop error seconds split by kind, with follow rate annotated."""
    p2 = e8.get("part2") or {}
    groups = list(p2)
    parts = (("wrong_person_only_s", "Wrong person (same camera)", "#dc2626"), ("wrong_camera_s", "Wrong camera", "#f59e0b"),
             ("false_lock_s", "Blind false lock", "#7c3aed"), ("lost_s", "Lost", "#94a3b8"))
    fig, ax = plt.subplots(figsize=(max(8.0, 1.3 * len(groups) + 3), 5.2))
    fig.subplots_adjust(bottom=0.32)
    x = np.arange(len(groups))
    bottom = np.zeros(len(groups))
    for key, label, color in parts:
        vals = np.array([float(p2[g].get(key) or 0.0) for g in groups])
        ax.bar(x, vals, bottom=bottom, color=color, alpha=0.88, label=label, width=0.6)
        bottom += vals
    for i, g in enumerate(groups):
        fr = p2[g].get("follow_rate")
        ax.text(i, bottom[i] + max(bottom.max(), 1.0) * 0.02, f"follow {fr:.1%}" if fr is not None else "-", ha="center", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels([_display_group(g) for g in groups], rotation=25, ha="right", fontsize=8.5)
    ax.set_ylabel("Seconds (summed over cases)")
    ax.set_ylim(0, max(bottom.max(), 1.0) * 1.18)
    ax.grid(axis="y", color=PALETTE["grid"], linestyle="--", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.set_title("E8 Part 2: Closed-Loop Error Split by Group (lower is better)")
    _e8_footer(fig, e8)
    return _save_fig(fig, out_dir, "fig6_e8_part2_errors", raster=raster)


def build_fig7_e8_early_switch(e8: dict[str, Any], out_dir: Path, *, raster: bool = False) -> list[Path]:
    """Fig 7: seconds each Part-2 group reaches the correct target earlier than Baseline (positive = earlier)."""
    es = e8.get("early_switch_s") or {}
    groups = [g for g in es if (es[g] or {}).get("values")]
    fig, ax = plt.subplots(figsize=(max(7.0, 1.3 * len(groups) + 3), 4.8))
    fig.subplots_adjust(bottom=0.3)
    if groups:
        ax.boxplot([es[g]["values"] for g in groups], widths=0.5, showfliers=False)
        rng = np.random.default_rng(20261128)
        for i, g in enumerate(groups, start=1):
            vals = es[g]["values"]
            ax.scatter(i + rng.uniform(-0.12, 0.12, len(vals)), vals, s=12, color=PALETTE["api_aol"], alpha=0.7, zorder=3)
        ax.set_xticks(range(1, len(groups) + 1))
        ax.set_xticklabels([_display_group(g) for g in groups], rotation=25, ha="right", fontsize=8.5)
    else:
        ax.text(0.5, 0.5, "No switch-timing data", ha="center", va="center", transform=ax.transAxes)
    ax.axhline(0, color=PALETTE["muted"], linewidth=0.9)
    ax.set_ylabel("Seconds earlier than Baseline (positive = earlier)")
    ax.grid(axis="y", color=PALETTE["grid"], linestyle="--", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title("E8 Part 2: Camera-Switch Timing vs Baseline")
    _e8_footer(fig, e8)
    return _save_fig(fig, out_dir, "fig7_e8_early_switch", raster=raster)


def _repo_relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.name


def build_all_figures(
    input_path: Path,
    out_dir: Path,
    summary_path: Path | None = None,
    vega_path: Path = DEFAULT_VEGA_RESULTS,
    *,
    raster: bool = False,
) -> dict[str, Any]:
    """Draw the evidence figures; with ``summary_path`` also the reader-facing set (the CLI default)."""
    if not input_path.is_file():
        raise FileNotFoundError(f"Input JSON not found: {input_path}")
    raw = json.loads(input_path.read_text(encoding="utf-8"))
    data = validate_unified_analysis(raw)

    out_dir.mkdir(parents=True, exist_ok=True)
    _configure_style()

    generated_paths: list[Path] = []
    generated_paths.extend(build_fig1_e3_e5_summary(data, out_dir, raster=raster))
    generated_paths.extend(build_fig2_five_way_comparison(data, out_dir, raster=raster))
    generated_paths.extend(build_fig3_latency_breakdown(data, out_dir, raster=raster))
    if isinstance(data.get("e8"), dict):  # optional E8 (#780) figures, drawn only when the section is present
        for build in (build_fig4_e8_information_ladder, build_fig5_e8_position_bias, build_fig6_e8_part2_errors,
                      build_fig7_e8_early_switch):
            generated_paths.extend(build(data["e8"], out_dir, raster=raster))
    if isinstance(data.get("e6_formal_summary"), dict):
        generated_paths.extend(build_fig8_e6_formal_results(data, out_dir, raster=raster))

    reader_manifest: dict[str, Any] = {}
    if summary_path is not None:
        reader_paths, reader = poster_figures.build_all(summary_path, out_dir, vega_path, raster=raster)
        generated_paths.extend(reader_paths)
        if reader["layout_problems"]:
            listing = "; ".join(f"{k}: {', '.join(v)}" for k, v in reader["layout_problems"].items())
            if reader["reference_font_installed"]:
                raise ValueError(f"poster figure layout problems: {listing}")
            print(f"WARNING: layout not verified without {poster_figures.REFERENCE_FONT}: {listing}", file=sys.stderr)
        reader_manifest = {
            "summary_input_file": _repo_relative(summary_path),
            "summary_input_sha256": sha256_file(summary_path),
            "vega_status": reader["vega_status"],
            "vega_results_sha256": sha256_file(vega_path) if vega_path.is_file() else None,
        }
    rel_input = _repo_relative(input_path)

    manifest = {
        "schema_version": data["schema_version"],
        "input_file": rel_input,
        "input_sha256": sha256_file(input_path),
        "git_commit": data.get("git_commit", "UNKNOWN"),
        "datapack_manifest_sha256": data["datapack_manifest_sha256"],
        "identity_status": data["identity_status"],
        **reader_manifest,
        "figures": [
            {
                "filename": p.name,
                "format": p.suffix.lstrip("."),
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
            }
            for p in generated_paths
        ],
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return manifest


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build Amidst Q1-Q5 report figures from a unified_analysis_v1 JSON file."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="Path to unified_analysis_v1 JSON input.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=FIGURES_DIR,
        help="Directory for generated figures and manifest.json.",
    )
    parser.add_argument(
        "--summary-input",
        type=Path,
        default=DEFAULT_SUMMARY_INPUT,
        help="hard_case_summary_v1 JSON for the poster/slide figures.",
    )
    parser.add_argument(
        "--vega-results",
        type=Path,
        default=DEFAULT_VEGA_RESULTS,
        help="e8_vega_results_v1 JSON; the chart shows a pending row while this file is absent.",
    )
    parser.add_argument("--raster", action="store_true", help="Also export PNG and JPG figures.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        manifest = build_all_figures(args.input, args.out_dir, args.summary_input, args.vega_results, raster=args.raster)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"Generated {len(manifest['figures'])} figure files in {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
