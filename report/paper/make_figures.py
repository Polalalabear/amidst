"""Paper figures (.jpg) generated only from report/data/*.csv; diagrams are drawn from fixed text."""
from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "report" / "data"
FIG = ROOT / "report" / "paper" / "figures"

plt.rcParams.update({
    "font.sans-serif": ["Heiti TC", "PingFang TC", "Noto Sans CJK TC", "Microsoft JhengHei", "Arial Unicode MS",
                        "DejaVu Sans"],
    "font.family": "sans-serif", "axes.unicode_minus": False, "font.size": 10,
    "svg.hashsalt": "amidst", "axes.spines.top": False, "axes.spines.right": False,
})
RULE, AGENT, LOCAL, NEUTRAL, GRID = "#2f6db5", "#d0743c", "#6a9f4b", "#8a8a8a", "#dddddd"


def groups() -> list[dict]:
    with open(DATA / "group_results.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def g(rows, exp, grp):
    for r in rows:
        if r["experiment"] == exp and r["group"] == grp:
            return r
    raise KeyError((exp, grp))


def f(x):
    return float(x) if x not in ("", None) else 0.0


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    out = FIG / name
    fig.savefig(out, dpi=200, bbox_inches="tight", pil_kwargs={"quality": 92, "optimize": True})
    plt.close(fig)
    return out


# ------------------------------------------------------------------ diagrams
def box(ax, x, y, w, h, text, color, fs=10, txt="white"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06", fc=color, ec="none"))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", color=txt, fontsize=fs, linespacing=1.4)


def arrow(ax, a, b, color="#444444"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=12, lw=1.2, color=color))


def fig_research_flow():
    fig, ax = plt.subplots(figsize=(10, 2.4))
    ax.set_xlim(0, 10); ax.set_ylim(0, 2.4); ax.axis("off")
    steps = ["問題定義\nQ1–Q5 與可追溯原則", "系統實作\n偵測索引、拓撲圖、\n規則追蹤與換鏡", "評估工具\n困難劇本、凍結輸入、\n共用評分器",
             "預先登記實驗\n規則與 Agent／\n本機模型對照", "分析與結論\n判定、限制、\n後續方向"]
    for i, s in enumerate(steps):
        box(ax, 0.1 + i * 2.0, 0.5, 1.7, 1.4, s, RULE if i < 3 else AGENT, fs=9.5)
        if i:
            arrow(ax, (i * 2.0 - 0.2, 1.2), (i * 2.0 + 0.1, 1.2))
    return save(fig, "fig1_1_research_flow.jpg")


def fig_architecture():
    fig, ax = plt.subplots(figsize=(10, 6.2))
    ax.set_xlim(0, 10); ax.set_ylim(0, 6.4); ax.axis("off")
    box(ax, 0.1, 5.3, 2.5, 0.9, "多鏡頭影像（合成場景）\n8 台鏡頭、320×180、5 Hz", NEUTRAL)
    box(ax, 3.0, 5.3, 3.6, 0.9, "RT-DETR 偵測索引（離線）\n人物框、分數、上半身 HSV 顏色", RULE)
    box(ax, 7.1, 5.3, 2.8, 0.9, "鏡頭拓撲圖\n區域連通＋鏡頭轉移（核准後凍結）", RULE, fs=9.5)
    arrow(ax, (2.6, 5.75), (3.0, 5.75))
    box(ax, 0.1, 3.7, 2.5, 0.9, "使用者問句\n（自然語言）", NEUTRAL)
    box(ax, 3.0, 3.7, 1.9, 0.9, "Q3 問句解析\n→ 結構化查詢", RULE)
    box(ax, 5.3, 3.7, 1.6, 0.9, "Q1 找鏡頭\nQ2 追蹤起點", RULE)
    arrow(ax, (2.6, 4.15), (3.0, 4.15)); arrow(ax, (4.9, 4.15), (5.3, 4.15))
    box(ax, 3.0, 1.9, 4.0, 1.2, "B1 規則追蹤與換鏡（主要方法）\nQ4 逐格判斷：紅色候選＋地面投影＋4 m 閘門\nQ5 失聯時依拓撲圖與決定性排序換鏡", RULE, fs=9.5)
    arrow(ax, (5.1, 5.3), (5.1, 3.1)); arrow(ax, (6.1, 3.7), (6.1, 3.1)); arrow(ax, (7.6, 5.3), (6.9, 3.1))
    box(ax, 7.5, 1.5, 2.4, 1.9, "Agent 決策器\n（對照組，預設關）\nOpenAI API\nQwen 系列（Qwen2.5-VL）\nLaya（laya／Vega）\n付費呼叫經預算守門", AGENT, fs=8.5)
    arrow(ax, (7.5, 2.5), (7.0, 2.5), color=AGENT)
    box(ax, 3.0, 0.2, 4.0, 1.0, "回應與逐步紀錄\n每個答案附來源觀測與雜湊", NEUTRAL)
    arrow(ax, (5.0, 1.9), (5.0, 1.2))
    box(ax, 7.5, 0.2, 2.4, 1.0, "評分端（唯一可讀 GT）\n凍結輸出→共用評分器", "#555555", fs=9)
    arrow(ax, (7.0, 0.7), (7.5, 0.7))
    return save(fig, "fig3_1_architecture.jpg")


def fig_tracking_flow():
    fig, ax = plt.subplots(figsize=(10, 6.6))
    ax.set_xlim(0, 10); ax.set_ylim(0, 6.8); ax.axis("off")
    box(ax, 3.3, 6.0, 3.4, 0.6, "每個 tick（0.2 s）讀入各鏡頭偵測", NEUTRAL)
    box(ax, 3.3, 5.0, 3.4, 0.7, "保留紅色候選，投影到地面座標", RULE)
    box(ax, 3.3, 3.9, 3.4, 0.8, "估計位置 4 m 內有候選？", RULE)
    box(ax, 0.2, 2.6, 3.2, 0.9, "選最近的候選，更新位置\n失聯計數歸零", RULE)
    box(ax, 6.6, 2.6, 3.2, 0.9, "失聯計數＋1\n達門檻 → LOST 狀態", RULE)
    box(ax, 0.2, 1.1, 3.2, 1.0, "目前鏡頭連續看不到目標？\n是 → 切到看得到目標中\n框最大的鏡頭（SWITCH）", RULE, fs=9)
    box(ax, 6.6, 1.1, 3.2, 1.0, "LOST 後任一鏡頭重新出現\n閘門內紅色候選即接回\n（REACQUIRE）；拓撲排序另行記錄", RULE, fs=9)
    box(ax, 3.5, 0.05, 3.0, 0.8, "交接點（LOST／SWITCH／AMBIGUOUS）\n對照組在此詢問 Agent", AGENT, fs=9)
    arrow(ax, (5, 6.0), (5, 5.7)); arrow(ax, (5, 5.0), (5, 4.7))
    arrow(ax, (3.6, 4.1), (1.8, 3.5)); ax.text(2.3, 3.95, "是", fontsize=10)
    arrow(ax, (6.4, 4.1), (8.2, 3.5)); ax.text(7.5, 3.95, "否", fontsize=10)
    arrow(ax, (1.8, 2.6), (1.8, 2.1)); arrow(ax, (8.2, 2.6), (8.2, 2.1))
    arrow(ax, (3.4, 1.3), (3.9, 0.85), color=AGENT); arrow(ax, (6.6, 1.3), (6.1, 0.85), color=AGENT)
    return save(fig, "fig3_2_tracking_flow.jpg")


# ------------------------------------------------------------------ data charts
def fig_hard_groups(rows):
    items = [("E3", "B1", "B1 規則", RULE), ("E3", "B2", "B2 規則＋空間排序", RULE),
             ("E3", "A1", "A1 Agent（無場景）", AGENT), ("E3", "A2", "A2 Agent＋場景", AGENT),
             ("E5", "AO", "AO 開放 Agent", AGENT), ("E5", "AO-L", "AO-L 模擬即時", AGENT),
             ("E5", "AO-L_zero_latency", "AO-L 延遲歸零（近似）", "#e8a87c")]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8))
    labels = [i[2] for i in items]; colors = [i[3] for i in items]
    for ax, key, title in zip(axes, ("follow_rate", "wrong_person_s", "lost_s"), ("跟對時間比例", "錯人秒（s）", "失聯秒（s）")):
        vals = [f(g(rows, e, k)[key]) for e, k, *_ in items]
        ax.barh(range(len(items)), vals, color=colors)
        ax.set_yticks(range(len(items)), labels if ax is axes[0] else [""] * len(items))
        ax.invert_yaxis(); ax.set_title(title); ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
        for i, v in enumerate(vals):
            ax.text(v, i, f" {v:.3f}" if key == "follow_rate" else f" {v:.1f}", va="center", fontsize=8)
    fig.tight_layout()
    return save(fig, "fig4_1_hard_scenario_groups.jpg")


def fig_e6(rows):
    items = [("B1", "B1 規則", RULE), ("AO_ORIG", "原版 Agent", AGENT), ("DEANCHOR", "去錨定", AGENT),
             ("DEANCHOR_HIST_SUM", "去錨定＋歷史＋摘要", AGENT), ("NO_IMAGE", "消融：無影像", "#e8a87c"),
             ("NO_SPATIAL", "消融：無空間", "#e8a87c")]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
    for ax, key, title in zip(axes, ("follow_rate", "wrong_person_s", "blind_false_lock_s"),
                              ("跟對時間比例", "錯人秒（s）", "盲區誤鎖秒（s）")):
        vals = [f(g(rows, "E6", k)[key]) for k, *_ in items]
        ax.barh(range(len(items)), vals, color=[c for *_, c in items])
        ax.set_yticks(range(len(items)), [l for _, l, _ in items] if ax is axes[0] else [""] * len(items))
        ax.invert_yaxis(); ax.set_title(title); ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
        for i, v in enumerate(vals):
            ax.text(v, i, f" {v:.3f}" if key == "follow_rate" else f" {v:.1f}", va="center", fontsize=8)
    fig.tight_layout()
    return save(fig, "fig4_2_deanchor_groups.jpg")


def fig_e7(rows):
    items = [("B1", "B1 規則"), ("AO-L", "雲端 Agent 模擬即時"), ("laya_text", "laya（文字）"), ("laya_typed", "laya（typed）")]
    fig, ax = plt.subplots(figsize=(8.5, 3.2))
    cam = [f(g(rows, "E7", k)["wrong_camera_s"]) for k, _ in items]
    tot = [f(g(rows, "E7", k)["wrong_person_s"]) for k, _ in items]
    other = [t - c for t, c in zip(tot, cam)]
    y = range(len(items))
    ax.barh(y, cam, color=AGENT, label="錯鏡頭秒")
    ax.barh(y, other, left=cam, color="#f0c09c", label="鏡頭對、人錯秒")
    for i, t in enumerate(tot):
        ax.text(t, i, f" 合計 {t:.1f} s", va="center", fontsize=8)
    ax.set_yticks(list(y), [l for _, l in items]); ax.invert_yaxis()
    ax.set_xlabel("秒（16 段合計）"); ax.legend(frameon=False, loc="lower right"); ax.grid(axis="x", color=GRID)
    ax.set_axisbelow(True)
    fig.tight_layout()
    return save(fig, "fig4_3_local_decider_errors.jpg")


def fig_e8_single():
    with open(DATA / "e8_single_point.csv", encoding="utf-8") as fh:
        sp = list(csv.DictReader(fh))
    levels = ["L0", "L0c", "L1", "L2", "L3", "L4"]
    fig, ax = plt.subplots(figsize=(8.5, 3.8))
    styles = {"laya_text": (LOCAL, "o"), "laya_typed": ("#2e7d32", "s"), "Qwen 3B": ("#9c6ade", "^"),
              "Qwen 7B": ("#5e35b1", "D")}
    for m, (c, mk) in styles.items():
        xs, ys = [], []
        for i, lv in enumerate(levels):
            r = next((r for r in sp if r["model"] == m and r["level"] == lv and r["scoring"].startswith("E8 Mac")), None)
            if r and r["correct_majority"] != "":
                xs.append(i); ys.append(float(r["correct_majority"]))
        ax.plot(xs, ys, marker=mk, color=c, label=m)
    for name, ls in (("B1 (KEEP)", "-"), ("FIRST_RED", ":"), ("NEAREST_RED", "--")):
        v = float(next(r for r in sp if r["model"] == name)["correct_majority"])
        ax.axhline(v, color=RULE, ls=ls, lw=1)
        ax.text(5.15, v, f"{name.replace(' (KEEP)', '')} {v:.0f}", va="center", fontsize=8, color=RULE)
    ax.set_xticks(range(len(levels)), levels); ax.set_ylabel("多數決答對點數（/116）")
    ax.set_xlim(-0.3, 6.0); ax.grid(axis="y", color=GRID); ax.legend(frameon=False, ncol=4, loc="lower center")
    fig.tight_layout()
    return save(fig, "fig4_4_info_levels_single_point.jpg")


def fig_e8_closed(rows):
    items = [("B1", "B1 規則"), ("B1+NEAREST_RED", "＋最近紅色"), ("B1+FIRST_RED", "＋第一個紅色"),
             ("B1+laya_text@L2", "＋laya 文字 L2"), ("B1+laya_typed@L2", "＋laya typed L2"),
             ("B1+laya_typed@L2_measured", "＋laya typed L2（實測延遲）"), ("B1+Qwen3B@L2", "＋Qwen 3B L2"),
             ("B1+Qwen7B@L3", "＋Qwen 7B L3")]
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    y = list(range(len(items)))
    cam = [f(g(rows, "E8", k)["wrong_camera_s"]) for k, _ in items]
    wp = [f(g(rows, "E8", k)["wrong_person_s"]) for k, _ in items]
    lost = [f(g(rows, "E8", k)["lost_s"]) for k, _ in items]
    fr = [f(g(rows, "E8", k)["follow_rate"]) for k, _ in items]
    ax.barh(y, cam, color=AGENT, label="錯鏡頭秒")
    ax.barh(y, [a - b for a, b in zip(wp, cam)], left=cam, color="#f0c09c", label="鏡頭對、人錯秒")
    ax.barh(y, lost, left=wp, color="#bbbbbb", label="失聯秒")
    for i in y:
        ax.text(wp[i] + lost[i], i, f"  跟對時間比例 {fr[i]*100:.1f}%", va="center", fontsize=8)
    ax.set_yticks(y, [l for _, l in items]); ax.invert_yaxis(); ax.set_xlabel("秒（28 段合計）")
    ax.legend(frameon=False, loc="upper right"); ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
    ax.set_xlim(0, max(a + b for a, b in zip(wp, lost)) * 1.3)
    fig.tight_layout()
    return save(fig, "fig4_5_info_levels_closed_loop.jpg")


def fig_summary(rows):
    pairs = [("困難劇本：依附整合\n（A2 − B1）", "E3", "A2", "B1"), ("困難劇本：開放 Agent\n（AO − B1）", "E5", "AO", "B1"),
             ("模擬即時\n（AO-L − B1）", "E5", "AO-L", "B1"),
             ("去錨定新劇本\n（選定組 − B1）", "E6", "DEANCHOR_HIST_SUM", "B1"),
             ("本機決策器\n（laya typed − B1）", "E7", "laya_typed", "B1"),
             ("資訊分級閉迴路\n（laya typed L2 − B1）", "E8", "B1+laya_typed@L2", "B1"),
             ("視覺輪巡 3 段\n（Vega − 同時點 B1）", "E8_VEGA", "VEGA", "B1")]
    d = []
    for _, e, a, b in pairs:
        base = rows if e != "E5" else rows
        bg = g(base, "E3", "B1") if e == "E5" else g(base, e, b)
        d.append((f(g(base, e, a)["follow_rate"]) - f(bg["follow_rate"])) * 100)
    fig, ax = plt.subplots(figsize=(10, 3.6))
    ax.bar(range(len(d)), d, color=[AGENT if v < 0 else RULE for v in d])
    ax.axhline(0, color="#333333", lw=0.8)
    for i, v in enumerate(d):
        ax.text(i, v, f"{v:+.1f}", ha="center", va="top" if v < 0 else "bottom", fontsize=9)
    ax.set_xticks(range(len(d)), [p[0] for p in pairs], fontsize=8.5)
    ax.set_ylabel("跟對時間比例差（百分點）"); ax.grid(axis="y", color=GRID); ax.set_axisbelow(True)
    fig.tight_layout()
    return save(fig, "fig4_8_summary_follow_rate_gap.jpg")


def vega_cases() -> list[dict]:
    with open(DATA / "e8_vega_per_case.csv", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def datapack() -> dict:
    import json
    return json.loads((DATA / "datapack.json").read_text(encoding="utf-8"))["values"]


SEG_LABEL = {"E3-C1": "困難劇本 C1", "E3-C2": "困難劇本 C2", "E6-S03": "新劇本 S03", "合計（3 段）": "3 段合計"}


def fig_vega_cases():
    rows = vega_cases()
    segs = [r["segment"] for r in rows if r["group"] == "B1_1HZ"]
    pick = lambda seg, grp, k: f(next(r for r in rows if r["segment"] == seg and r["group"] == grp)[k])  # noqa: E731
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    y = list(range(len(segs)))
    for ax, key, title, fmt in ((axes[0], "follow_rate", "跟對時間比例（1 Hz，目標可見樣本）", "{:.2f}"),
                                (axes[1], "wrong_camera_s", "錯鏡秒（1 Hz，每樣本 1 s）", "{:.0f}")):
        b1 = [pick(s, "B1_1HZ", key) for s in segs]
        vg = [pick(s, "VEGA_1HZ", key) for s in segs]
        ax.barh([i - 0.2 for i in y], b1, height=0.38, color=RULE, label="B1（同時點）")
        ax.barh([i + 0.2 for i in y], vg, height=0.38, color=LOCAL, label="Vega 視覺輪巡")
        for i in y:
            ax.text(b1[i], i - 0.2, " " + fmt.format(b1[i]), va="center", fontsize=8)
            ax.text(vg[i], i + 0.2, " " + fmt.format(vg[i]), va="center", fontsize=8)
        ax.set_yticks(y, [SEG_LABEL.get(s, s) for s in segs]); ax.invert_yaxis()
        ax.set_title(title, fontsize=10, loc="left"); ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
        ax.set_xlim(0, max(b1 + vg) * 1.2)
    axes[0].legend(frameon=False, loc="lower right", fontsize=8)
    fig.tight_layout()
    return save(fig, "fig4_6_vega_cases.jpg")


def fig_vega_choice_latency():
    v = datapack()
    val = lambda k: float(v[k]["value"])  # noqa: E731
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), gridspec_kw={"width_ratios": [1, 1.25]})
    ax = axes[0]
    n = int(val("E8_VEGA.choice.rounds_2plus"))
    items = [("永遠選第一個框", val("E8_VEGA.choice.always_first_option_hits"), NEUTRAL),
             ("倒序探針的選擇", val("E8_VEGA.choice.probe_choice_hits"), "#a5c88f"),
             ("Vega 的選擇", val("E8_VEGA.choice.vega_choice_hits"), LOCAL),
             ("均勻隨機期望值", val("E8_VEGA.choice.uniform_random_expected_hits"), "#cccccc")]
    ax.barh(range(len(items)), [x for _, x, _ in items], color=[c for _, _, c in items])
    for i, (_, x, _) in enumerate(items):
        ax.text(x, i, f" {x:g}", va="center", fontsize=8)
    ax.set_yticks(range(len(items)), [l for l, _, _ in items]); ax.invert_yaxis()
    ax.set_xlim(0, n); ax.set_xlabel(f"命中輪數（2 個以上候選的 {n} 輪，答案未套用）")
    ax.set_title("選人能力（開環診斷）", fontsize=10, loc="left", pad=16); ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
    ax = axes[1]
    lat = [("RT-DETR 偵測端 p95", val("E8_VEGA.latency.detector_side_warm_p95_s"), RULE),
           ("拼圖與題目 p95", val("E8_VEGA.latency.mosaic_warm_p95_s"), NEUTRAL),
           ("Vega 呼叫 p95", val("E8_VEGA.latency.vega_call_warm_p95_s"), LOCAL),
           ("端到端 p50", val("E8_VEGA.latency.end_to_end_warm_p50_s"), "#555555"),
           ("端到端 p95", val("E8_VEGA.latency.end_to_end_warm_p95_s"), "#333333")]
    ax.barh(range(len(lat)), [x for _, x, _ in lat], color=[c for _, _, c in lat])
    for i, (_, x, _) in enumerate(lat):
        ax.text(x, i, f" {x:.3f} s", va="center", fontsize=8)
    period = val("E8_VEGA.latency.candidate_period_s")
    tr = ax.get_xaxis_transform()
    ax.axvline(period, color=AGENT, ls="--", lw=1)
    ax.text(period, 1.01, f"候選週期 {period:g} s", color=AGENT, fontsize=8, ha="center", transform=tr)
    ax.axvline(1.0, color="#c62828", ls=":", lw=1)
    ax.text(1.0, 1.01, "門檻 1 s", color="#c62828", fontsize=8, ha="center", transform=tr)
    ax.set_yticks(range(len(lat)), [l for l, _, _ in lat]); ax.invert_yaxis(); ax.set_xlim(0, 1.15)
    ax.set_xlabel("秒（暖機）"); ax.set_title("管線延遲（同一張 GPU 執行偵測與 Vega）", fontsize=10, loc="left", pad=16)
    ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
    fig.tight_layout()
    return save(fig, "fig4_7_vega_choice_latency.jpg")


def fig_tracking_followup():
    d = datapack()
    arms = [("b1", "規則 B1"), ("attr", "外觀屬性"), ("reid", "預訓練重識別"), ("both", "屬性＋重識別"),
            ("pair", "兩兩比對（信心分級）"), ("oracle", "完美答案（上限）")]
    wp = [float(d[f"trk.closed.{k}.wrong_person_s"]["value"]) for k, _ in arms]
    fl = [float(d[f"trk.closed.{k}.blind_false_lock_s"]["value"]) for k, _ in arms]
    fig, ax = plt.subplots(figsize=(9.5, 3.6))
    y = range(len(arms))
    ax.barh(y, wp, color=AGENT, label="錯人秒（含錯鏡）")
    ax.barh(y, fl, left=wp, color=NEUTRAL, label="盲區誤鎖秒")
    for i in y:
        ax.text(wp[i] + fl[i], i, f"  {wp[i]:.1f} + {fl[i]:.1f}", va="center", fontsize=8.5)
    ax.set_yticks(list(y), [l for _, l in arms]); ax.invert_yaxis(); ax.set_xlabel("秒（28 段合計）")
    ax.legend(frameon=False, loc="lower right"); ax.grid(axis="x", color=GRID); ax.set_axisbelow(True)
    ax.set_xlim(0, max(a + b for a, b in zip(wp, fl)) * 1.25)
    fig.tight_layout()
    return save(fig, "fig4_9_tracking_followup.jpg")


def build_all() -> dict[str, Path]:
    rows = groups()
    return {"research_flow": fig_research_flow(), "architecture": fig_architecture(),
            "tracking_flow": fig_tracking_flow(), "hard_groups": fig_hard_groups(rows), "e6": fig_e6(rows),
            "e7": fig_e7(rows), "e8_single": fig_e8_single(), "e8_closed": fig_e8_closed(rows),
            "vega_cases": fig_vega_cases(), "vega_choice_latency": fig_vega_choice_latency(),
            "summary": fig_summary(rows), "tracking_followup": fig_tracking_followup()}


if __name__ == "__main__":
    for k, v in build_all().items():
        print(k, v.relative_to(ROOT))
