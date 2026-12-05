#!/usr/bin/env python3
"""Generate clean, conclusion-first data charts for #910 (Agent x Re-ID ablation)
and #911/#912 (N6 S3 trigger matrix + Mac M3 Re-ID latency vs Cloud VLM).

Outputs into report/figures/ (SVG stripped of trailing whitespace + 300 DPI PNG):
  - fig_ablation_ae.svg / .png
  - fig_n6s3_and_reid_lat.svg / .png
"""
from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parent

plt.rcParams["font.sans-serif"] = ["PingFang TC", "Heiti TC", "STHeiti", "Arial Unicode MS", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def _save(fig: plt.Figure, stem: str) -> None:
    svg_path = OUT / f"{stem}.svg"
    png_path = OUT / f"{stem}.png"
    fig.savefig(svg_path, format="svg", bbox_inches="tight", facecolor="white")
    fig.savefig(png_path, format="png", dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    # Strip trailing whitespace from SVG so git diff --check passes cleanly
    txt = svg_path.read_text(encoding="utf-8")
    svg_path.write_text("\n".join(line.rstrip() for line in txt.splitlines()) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {svg_path.name} and {png_path.name}")


def build_ablation_ae() -> None:
    """#910: Left = Follow rate vs Wrong+Blind FL across B1/A0/A1/A2/A3; Right = 203 discordant cloud overrides."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.2), gridspec_kw={"width_ratios": [1.35, 1.0]})

    labels = ["B1\n規則基準", "A0\nN1 骨架", "A2\n+雲端 VLM", "A1\n+本機 Re-ID", "A3 (N3-L)\nRe-ID+雲端"]
    follow = [75.34, 42.20, 51.54, 66.28, 68.11]
    err_s = [247.4, 138.6, 116.2, 155.6, 98.8]
    x = np.arange(len(labels))
    w = 0.36

    b1 = ax1.bar(x - w / 2, follow, w, color=["#64748b", "#94a3b8", "#f97316", "#0d9488", "#2563eb"], label="跟對率 (%) ↑")
    ax1.set_ylim(0, 95)
    ax1.set_ylabel("跟對率 (%)", fontsize=11, fontweight="bold", color="#1e293b")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=10)
    ax1.axhline(73.34, color="#dc2626", linestyle="--", linewidth=1.2, alpha=0.75, label="C3 門檻 (73.34%)")
    ax1.grid(axis="y", linestyle=":", alpha=0.45)

    ax1r = ax1.twinx()
    b2 = ax1r.bar(x + w / 2, err_s, w, color="#fecaca", edgecolor="#dc2626", linewidth=1.3, hatch="///", label="錯人＋盲區誤鎖 (s) ↓")
    ax1r.set_ylim(0, 300)
    ax1r.set_ylabel("錯人＋盲區誤鎖 (秒)", fontsize=11, fontweight="bold", color="#991b1b")

    for rect, v in zip(b1, follow):
        ax1.text(rect.get_x() + rect.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", va="bottom", fontsize=9, fontweight="bold", color="#0f172a")
    for rect, v in zip(b2, err_s):
        ax1r.text(rect.get_x() + rect.get_width() / 2, v + 5, f"{v:.0f}s", ha="center", va="bottom", fontsize=9, fontweight="bold", color="#991b1b")

    ax1.set_title("A. 獨立貢獻消融（τ=0.5，28 段）：Re-ID 拉覆蓋、雲端降誤鎖", fontsize=12, fontweight="bold", pad=12)
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax1r.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8.5, frameon=True)

    # Panel B: Counterfactual impact of 203 discordant cloud overrides vs 867 all overrides
    cats = ["跟對率變化\n(百分點 ↑)", "錯人減少\n(秒 ↓)", "盲區誤鎖減少\n(秒 ↓)", "失聯減少\n(秒 ↓)"]
    all_ov = [2.17, 33.4, 27.8, -9.8]
    disc_ov = [4.64, 28.6, 21.6, 22.0]
    y = np.arange(len(cats))
    h = 0.34
    ax2.barh(y - h / 2, all_ov, h, color="#93c5fd", edgecolor="#2563eb", label="全部 867 筆雲端覆寫")
    ax2.barh(y + h / 2, disc_ov, h, color="#2563eb", label="203 筆與本機相反之覆寫")
    ax2.axvline(0, color="#334155", linewidth=1.2)
    ax2.set_yticks(y)
    ax2.set_yticklabels(cats, fontsize=10)
    ax2.invert_yaxis()
    ax2.set_xlabel("淨改善量（正值＝變好）", fontsize=10.5, fontweight="bold")
    ax2.set_xlim(-16, 44)
    ax2.grid(axis="x", linestyle=":", alpha=0.45)
    for i, (v1, v2) in enumerate(zip(all_ov, disc_ov)):
        ax2.text(v1 + (1.0 if v1 >= 0 else -1.0), i - h / 2, f"{v1:+.1f}", va="center", ha="left" if v1 >= 0 else "right", fontsize=9, color="#1e40af")
        ax2.text(v2 + 1.0, i + h / 2, f"{v2:+.1f}", va="center", ha="left", fontsize=9, fontweight="bold", color="#1e3a8a")
    ax2.set_title("B. N3-L 雲端覆寫反事實淨效益（A3 − 移除該組）", fontsize=12, fontweight="bold", pad=12)
    ax2.legend(loc="lower right", fontsize=8.5, frameon=True)

    fig.suptitle("#910 實驗 A＋E：本機 Re-ID（+24.1 pp）與雲端 Agent（顯著降錯 −56.8 s*）明確互補（0 USD，探索性）", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    _save(fig, "fig_ablation_ae")


def build_n6s3_and_reid_lat() -> None:
    """Left = #912 N6 S3 2x4 error comparison; Right = #911 Mac M3 OSNet latency vs Cloud VLM (log scale)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.2), gridspec_kw={"width_ratios": [1.25, 1.0]})

    groups = ["B1\n基準", "全部觸發\n+OSNet", "全部觸發\n+屬性+OSNet", "S3 歧義\n+OSNet", "S3 歧義\n+屬性+OSNet"]
    wrong_s = [130.2, 105.8, 96.4, 56.6, 65.0]
    blind_s = [117.2, 169.0, 190.0, 90.8, 105.2]
    follow = [75.3, 82.6, 83.7, 75.3, 77.8]
    x = np.arange(len(groups))

    p1 = ax1.bar(x, wrong_s, 0.52, color="#f97316", label="錯人秒 (s)")
    p2 = ax1.bar(x, blind_s, 0.52, bottom=wrong_s, color="#dc2626", alpha=0.82, label="盲區誤鎖秒 (s)")
    ax1.axhline(247.4, color="#334155", linestyle="--", linewidth=1.2, label="B1 合計錯誤 (247.4 s)")
    ax1.set_ylim(0, 345)
    ax1.set_xticks(x)
    ax1.set_xticklabels(groups, fontsize=9.5)
    ax1.set_ylabel("錯誤鎖定總秒數 (秒) ↓", fontsize=11, fontweight="bold")
    ax1.grid(axis="y", linestyle=":", alpha=0.45)

    for i, (w_v, b_v, f_v) in enumerate(zip(wrong_s, blind_s, follow)):
        tot = w_v + b_v
        ax1.text(i, tot + 6, f"{tot:.1f}s\n(跟對 {f_v:.1f}%)", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#0f172a")

    ax1.set_title("A. #912 B1 路徑介入時機：S3 僅歧義大幅抑制盲區誤鎖", fontsize=11.8, fontweight="bold", pad=12)
    ax1.legend(loc="upper right", fontsize=8.5, frameon=True)

    # Panel B: Latency comparison (log scale, ms)
    stages = ["本機 OSNet\n1 候選 (Mac M3)", "本機 OSNet\n3 候選 (Mac M3)", "本機 Vega 0.8B\n(Colab L4)", "本機 Qwen 7B\n(Colab L4)", "雲端 VLM (N5)\ngpt-6.1-terra"]
    p50_ms = [90.9, 238.8, 489.0, 2140.0, 8100.0]
    p95_ms = [139.2, 330.8, 510.0, 2200.0, 17200.0]
    y = np.arange(len(stages))
    h = 0.34

    ax2.barh(y - h / 2, p50_ms, h, color=["#0d9488", "#0d9488", "#94a3b8", "#94a3b8", "#ea580c"], label="p50 延遲 (ms)")
    ax2.barh(y + h / 2, p95_ms, h, color=["#99f6e4", "#99f6e4", "#cbd5e1", "#cbd5e1", "#fdba74"], edgecolor="#334155", linewidth=0.8, label="p95 延遲 (ms)")
    ax2.set_xscale("log")
    ax2.set_xlim(30, 45000)
    ax2.axvline(200, color="#0f766e", linestyle="--", linewidth=1.2, label="5 Hz 單格門檻 (200 ms)")
    ax2.set_yticks(y)
    ax2.set_yticklabels(stages, fontsize=9.5)
    ax2.invert_yaxis()
    ax2.set_xlabel("端到端延遲（毫秒，對數刻度）↓", fontsize=10.5, fontweight="bold")
    ax2.grid(axis="x", which="both", linestyle=":", alpha=0.4)
    for i, (v50, v95) in enumerate(zip(p50_ms, p95_ms)):
        ax2.text(v95 * 1.12, i, f"p50 {v50:.0f} / p95 {v95:.0f} ms", va="center", ha="left", fontsize=8.5, fontweight="bold", color="#1e293b")
    ax2.set_title("B. #911 延遲量級對比：Mac M3 本機 Re-ID 快雲端 34–89×", fontsize=11.8, fontweight="bold", pad=12)
    ax2.legend(loc="lower right", fontsize=8.2, frameon=True)

    fig.suptitle("#912 介入時機敏感度（改善集中於 3–4/16 家族）與 #911 本機 Re-ID 實測延遲對比（0 USD）", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    _save(fig, "fig_n6s3_and_reid_lat")


def main() -> None:
    build_ablation_ae()
    build_n6s3_and_reid_lat()


if __name__ == "__main__":
    main()
