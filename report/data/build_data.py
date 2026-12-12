#!/usr/bin/env python3
"""Build the experiment data pack in report/data/ from merged documents on main.

Every number is read from a committed document and checked against its source text:
- table rows are parsed from Markdown tables (path + line number recorded);
- prose numbers are located with an exact text fragment that must appear in the file.
If a fragment or row is missing the build fails, so no number can enter the pack
without a source. GT, raw images and model outputs are never read (only documents).

Usage:  python report/data/build_data.py        (writes report/data/*.csv, *.json)
        python report/data/build_data.py --check (rebuild in memory, fail if files differ)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "report" / "data"

F4 = "docs/operations/F4_E3_REPORT_658.md"
E5 = "docs/operations/E5_REPORT_20261123.md"
RUN732 = "docs/operations/EXP_RUN_732_20261127.md"
E6REC = "docs/evaluation/E6_EXECUTION_RECORD_V1.md"
AGENT_RULE_EVAL = "docs/evaluation/agent-versus-rules/README.md"
E6ANS = AGENT_RULE_EVAL
E7 = "docs/evaluation/E7_LAYA_ANALYSIS_20261128.md"
E8D = "docs/evaluation/E8_DESIGN_V1.md"
E8R = "docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md"
E7SPEC = AGENT_RULE_EVAL
SPEC = "docs/specs/report-delivery/README.md"
PSPEC = "docs/specs/Q1Q5_PRODUCT_SPEC.md"
E3CASES = "docs/operations/e3-corpus/README.md"
E3PRE = "docs/evaluation/E3_PREREGISTRATION_20261122.md"
Q13 = "docs/evaluation/Q1Q3_FUNCTIONAL_20_20261124.md"
VEGA_RESULT = "report/data/e8_vega_results.json"
DELREC = "docs/index/CLEANUP_LEDGER.md"
STAGE0 = "docs/evaluation/TRACKER_FIRST_REDESIGN_20261130.md"
N6DOC = "docs/evaluation/TRACKER_N6_N5_20261130.md"
RELOCK = "docs/engineering/live-relock/README.md"
E8B_LEDGER_ARCHIVE = "local/evidence/api-usage/archived-ledgers/e8b-oai-20261129/r1/ledger/usage.jsonl"  # local-ref-ignore (SHA-256 from the result file)
NAME_E8B = "視覺輪巡換看圖模型補充實驗（單點選人／離線評分，非追蹤閉迴路）"
E8B_ARMS = (("OAI", "OpenAI gpt-6.1-terra"), ("QWEN7B", "Qwen2.5-VL-7B"))
VEGADOC = "docs/operations/e8-visual-patrol/README.md"
FORMAL_FIGURE_INPUT = "report/figures/e6_formal_input.json"

_cache: dict[str, list[str]] = {}
SOURCES: list[dict] = []  # number -> file -> line


def lines(path: str) -> list[str]:
    if path not in _cache:
        _cache[path] = (ROOT / path).read_text(encoding="utf-8").splitlines()
    return _cache[path]


def find(path: str, fragment: str) -> int:
    for i, line in enumerate(lines(path), 1):
        if fragment in line:
            return i
    raise SystemExit(f"SOURCE MISSING: {path!r} has no line containing {fragment!r}")


def cite(key: str, value, path: str, fragment: str, note: str = ""):
    """Record a prose number. `fragment` must appear verbatim in the source line."""
    ln = find(path, fragment)
    SOURCES.append({"key": key, "value": value, "path": path, "line": ln, "evidence": fragment, "note": note})
    return value


_json_cache: dict[str, dict] = {}


def jget(path: str, pointer: str):
    """Value at a JSON pointer (``/a/b/0``) in a committed JSON file."""
    if path not in _json_cache:
        _json_cache[path] = json.loads((ROOT / path).read_text(encoding="utf-8"))
    node = _json_cache[path]
    for part in pointer.strip("/").split("/"):
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def jcite(key: str, path: str, pointer: str, note: str = ""):
    """Record a number read from a JSON file; the source is ``path:pointer``."""
    value = jget(path, pointer)
    SOURCES.append({"key": key, "value": value, "path": path, "line": pointer, "evidence": "JSON pointer",
                    "note": note})
    return value


def vega_complete() -> bool:
    return (ROOT / VEGA_RESULT).exists() and jget(VEGA_RESULT, "/status") == "COMPLETE"


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def row(path: str, first: str, *, after: str | None = None) -> tuple[list[str], int]:
    """Return the cells of the first table row whose first cell equals `first` (after a heading fragment)."""
    start = find(path, after) if after else 0
    for i, line in enumerate(lines(path)[start:], start + 1):
        if line.lstrip().startswith("|"):
            c = cells(line)
            if c and c[0].replace("**", "") == first:
                return c, i
    raise SystemExit(f"ROW MISSING: {path!r} row {first!r} after {after!r}")


def num(s: str):
    s = s.replace("**", "").replace("%", "").strip()
    m = re.match(r"^[−+-]?\d+(?:\.\d+)?", s.replace("−", "-"))
    if not m:
        return None
    v = float(m.group(0).replace("−", "-"))
    return int(v) if re.fullmatch(r"[−+-]?\d+", m.group(0)) else v


def frac(s: str) -> tuple:
    m = re.match(r"^\**(\d+(?:\.\d+)?)/(\d+)", s.replace(" ", ""))
    return (num(m.group(1)), int(m.group(2))) if m else (None, None)


def table_cite(prefix: str, path: str, ln: int, fields: dict):
    for k, v in fields.items():
        if v is not None:
            SOURCES.append({"key": f"{prefix}.{k}", "value": v, "path": path, "line": ln,
                            "evidence": "table row", "note": ""})


# ---------------------------------------------------------------- group results
GROUP_COLS = ["experiment", "experiment_name", "dataset", "group", "group_desc", "status", "n_segments", "k",
              "follow_rate", "wrong_person_s", "wrong_camera_s", "lost_s", "blind_false_lock_s",
              "dp_correct", "dp_total", "top1", "top3", "source_path", "source_line",
              "full_track_dp_acc", "in_holm", "visible_dp_acc", "full_blind_dp_acc", "single_dp_acc",
              "wrong_person_only_s", "visible_s"]
GROUPS: list[dict] = []


def add_group(exp, name, dataset, group, desc, status, path, ln, **v):
    rec = {c: "" for c in GROUP_COLS}
    rec.update(experiment=exp, experiment_name=name, dataset=dataset, group=group, group_desc=desc, status=status,
               source_path=path, source_line=ln)
    rec.update({k: ("" if x is None else x) for k, x in v.items()})
    GROUPS.append(rec)
    table_cite(f"{exp}.{group}", path, ln, {k: x for k, x in v.items() if k not in ("k",)})


HARD16 = "困難劇本 16 段（68 個決策點）"
NAME_E3 = "困難劇本對照實驗（依附整合）"
NAME_E5 = "困難劇本對照實驗（完全開放 Agent）"
NAME_E6 = "去錨定實驗"
NAME_E7 = "本機決策器延遲實驗"
NAME_E8 = "資訊分級公平對照實驗"
NAME_VEGA = "視覺輪巡實驗"


def build_groups():
    desc = {"Baseline": "規則追蹤與換鏡（基準）", "B2": "規則＋空間排序（只改搜尋排序）",
            "A1": "看圖 Agent，無場景資訊（離線，K=3）", "A2": "看圖 Agent＋場景資訊（離線，K=3）",
            "A3": "看圖 Agent＋場景資訊（模擬即時，K=3；9 段）"}
    for g in ("Baseline", "B2", "A1", "A2", "A3"):
        c, ln = row(F4, g, after="## 2. 各組合計")
        dp, dpt = frac(c[6]); t1, t1n = frac(c[7]); t3, _ = frac(c[8])
        add_group("E3", NAME_E3, HARD16, g, desc[g], "FORMAL" if g != "A3" else "EXPLORATORY", F4, ln,
                  n_segments=num(c[1]), k=1 if g.startswith("B") else 3, wrong_person_s=num(c[2]),
                  follow_rate=num(c[3]), lost_s=num(c[4]), blind_false_lock_s=num(c[5]), dp_correct=dp,
                  dp_total=dpt, top1=c[7], top3=c[8])
    c, ln = row(E5, "AO（K=3 平均）")
    add_group("E5", NAME_E5, HARD16, "AO", "完全開放 Agent，離線同步（K=3）", "FORMAL", E5, ln,
              n_segments=16, k=3, wrong_person_s=num(c[2]), follow_rate=num(c[3]), lost_s=num(c[4]),
              blind_false_lock_s=num(c[5]), dp_correct=frac(c[6])[0], dp_total=68, top1=c[7], top3=c[8])
    for first, g, d, st in [("AO-L（模擬即時，K=1）", "AO-L", "完全開放 Agent，模擬即時（K=1，含實測延遲）", "FORMAL"),
                            ("AO-L 延遲歸零（近似）", "AO-L_zero_latency", "AO-L 答案改為即時套用（近似重算）", "DIAGNOSTIC")]:
        c, ln = row(RUN732, first, after="### 彙總數字")
        add_group("E5", NAME_E5, HARD16, g, d, st, RUN732, ln, n_segments=16, k=1, follow_rate=num(c[1]),
                  wrong_person_s=num(c[2]), lost_s=num(c[3]), blind_false_lock_s=num(c[4]),
                  dp_correct=frac(c[5])[0], dp_total=68)
    for first, g, d in [("R-N 主要 UNCERTAIN", "R-N", "規則決策＋中性追蹤器（事後描述）"),
                        ("R-N 敏感度 NOT_VISIBLE", "R-N_NOT_VISIBLE", "R-N 敏感度版本（無候選時清除）")]:
        c, ln = row(E6ANS, first)
        add_group("E6", NAME_E6, HARD16 + "，事後描述", g, d, "DESCRIPTIVE", E6ANS, ln, n_segments=16, k=1,
                  wrong_person_s=num(c[1]), blind_false_lock_s=num(c[2]), lost_s=num(c[3]), follow_rate=num(c[4]))
    e6desc = {"Baseline": "規則追蹤與換鏡（基準）", "AO_ORIG": "原版開放 Agent", "DEANCHOR": "去錨定 Agent",
              "DEANCHOR_HIST_SUM": "去錨定＋結構化歷史＋來源摘要（選定組）",
              "＋NO_IMAGE（探索性）": "選定組去掉影像（消融，探索性）",
              "＋NO_SPATIAL（探索性）": "選定組去掉空間資訊（消融，探索性）",
              "AO_ORIG（敏感度，D406）": "原版開放 Agent（網路故障重跑的敏感度分析）"}
    gname = {"＋NO_IMAGE（探索性）": "NO_IMAGE", "＋NO_SPATIAL（探索性）": "NO_SPATIAL",
             "AO_ORIG（敏感度，D406）": "AO_ORIG_sensitivity"}
    for first, d in e6desc.items():
        c, ln = row(E6REC, first, after="## R3. 指標")
        g = gname.get(first, first)
        st = "EXPLORATORY" if "探索" in first else ("SENSITIVITY" if "敏感" in first else "FORMAL")
        dp_acc = num(c[5])
        add_group("E6", NAME_E6, "新劇本 12 段（48 個決策點）", g, d, st, E6REC, ln, n_segments=12,
                  k=1 if g == "Baseline" else 3, follow_rate=num(c[1]), wrong_person_s=num(c[2]), lost_s=num(c[3]),
                  blind_false_lock_s=num(c[4]), dp_correct=round(dp_acc * 48), dp_total=48,
                  full_track_dp_acc=dp_acc)
        GROUPS[-1].update(in_holm=str(st == "FORMAL").lower(), single_dp_acc="未執行（X12，#765）")
        if st == "FORMAL":
            stratified, stratified_ln = row(E6REC, first, after="依 `gt_regime` 分層的 `full_track_dp_acc`")
            rates = {"visible_dp_acc": num(stratified[1]), "full_blind_dp_acc": num(stratified[2])}
            GROUPS[-1].update(rates)
            table_cite(f"E6.{g}", E6REC, stratified_ln, rates)
    visible_s = cite("E7.visible_s", 825.6, E7, "可見 825.6 s")
    for first, g, d in [("Baseline 規則", "Baseline", "規則追蹤與換鏡（基準）"),
                        ("AOL（GPT，約 4.8 s 延遲）", "AO-L", "完全開放 Agent 模擬即時（雲端 API）"),
                        ("laya_text", "laya_text", "本機決策器 laya（文字版），每 2 s 詢問"),
                        ("laya_typed", "laya_typed", "本機決策器 laya（typed 版），每 2 s 詢問")]:
        c, ln = row(E7, first, after="## 1. 錯誤秒數拆分")
        add_group("E7", NAME_E7, HARD16, g, d, "EXPLORATORY" if g.startswith("laya") else "REFERENCE", E7, ln,
                  n_segments=16, wrong_camera_s=num(c[1]), wrong_person_s=num(c[3]), lost_s=num(c[4]),
                  blind_false_lock_s=num(c[5]), follow_rate=num(c[6]), dp_correct=frac(c[7])[0], dp_total=68,
                  wrong_person_only_s=num(c[2]))
        GROUPS[-1]["visible_s"] = visible_s
    for first, g, d in [("永遠選清單第一個（`a_first`）", "ALWAYS_FIRST", "合成答案：永遠選清單第一個"),
                        ("永遠選第一個紅色（`b_first_red`）", "FIRST_RED", "合成答案：永遠選第一個紅色候選"),
                        ("隨機（3 個種子平均）", "RANDOM", "合成答案：隨機（3 個種子平均）")]:
        c, ln = row(E7, first, after="## 4. E8 W2")
        add_group("E7", NAME_E7, HARD16 + "，合成答案基準", g, d, "EXPLORATORY", E7, ln, n_segments=16,
                  follow_rate=num(c[1]), wrong_person_s=num(c[2]), blind_false_lock_s=num(c[3]),
                  dp_correct=num(c[4].split("/")[0]), dp_total=68)
    e8 = [("Baseline", "Baseline", "規則追蹤與換鏡（基準）", "FORMAL"),
          ("Baseline + FIRST_RED", "Baseline+FIRST_RED", "交接點改用規則底線：第一個紅色", "EXPLORATORY"),
          ("Baseline + NEAREST_RED", "Baseline+NEAREST_RED", "交接點改用規則底線：最近的紅色", "EXPLORATORY"),
          ("Baseline + laya_text@L2", "Baseline+laya_text@L2", "交接點詢問 laya（文字版），資訊 L2", "EXPLORATORY"),
          ("Baseline + laya_typed@L2（SELECTED）", "Baseline+laya_typed@L2", "交接點詢問 laya（typed 版），資訊 L2，立即採用", "EXPLORATORY"),
          ("Baseline + laya_typed@L2（實測延遲）", "Baseline+laya_typed@L2_measured", "同上，以實測延遲套用", "EXPLORATORY"),
          ("Baseline + Qwen 3B@L2", "Baseline+Qwen3B@L2", "交接點詢問 Qwen2.5-VL-3B，資訊 L2", "EXPLORATORY"),
          ("Baseline + Qwen 7B@L3", "Baseline+Qwen7B@L3", "交接點詢問 Qwen2.5-VL-7B，資訊 L3", "EXPLORATORY")]
    for first, g, d, st in e8:
        c, ln = row(E8R, first, after="## 完整追蹤與切鏡")
        add_group("E8", NAME_E8, "困難劇本 16 段＋新劇本 12 段（28 段，116 個決策點）", g, d, st, E8R, ln,
                  n_segments=28, follow_rate=round(num(c[1]) / 100, 4), wrong_person_s=num(c[2]),
                  wrong_camera_s=num(c[3]), lost_s=num(c[4]), blind_false_lock_s=num(c[5]),
                  dp_correct=num(c[6]), dp_total=116)
    vega_groups = [("B1_same_time", "Baseline", "規則追蹤與換鏡，與 Vega 同時點（1 Hz）取樣"),
                   ("B1_5Hz", "Baseline_5Hz", "規則追蹤與換鏡，原 5 Hz（展示參照）"),
                   ("VEGA", "VEGA", "Laya Vega 視覺輪巡，1 Hz 品質重播"),
                   ("VEGA_PERIOD", "VEGA_PERIOD", "Laya Vega 視覺輪巡，以實測 0.6 s 週期重播")]
    for key, g, d in vega_groups:
        rec = {c: "" for c in GROUP_COLS}
        rec.update(experiment="E8_VEGA", experiment_name=NAME_VEGA, dataset="E3-C2、E3-C1、E6-S03（3 段）",
                   group=g, group_desc=d, status="PENDING", n_segments=3, source_path=VEGA_RESULT, source_line="")
        if vega_complete():
            ptr = f"/{jget(VEGA_RESULT, '/final_run')}/groups/{key}"
            vals = {f: jcite(f"E8_VEGA.{g}.{f}", VEGA_RESULT, f"{ptr}/{f}")
                    for f in ("follow_rate", "wrong_person_s", "wrong_camera_s", "lost_s", "blind_false_lock_s")}
            rec.update(vals, status=jget(VEGA_RESULT, "/stop_rule"), source_line=ptr)
        GROUPS.append(rec)
    if vega_complete() and "e8b" in json.loads((ROOT / VEGA_RESULT).read_text(encoding="utf-8")):
        for key, label in E8B_ARMS:
            ptr = f"/e8b/groups/{key}/p2/model_1hz"
            vals = {f: jcite(f"E8B.{key}.p2.{f}", VEGA_RESULT, f"{ptr}/{f}")
                    for f in ("follow_rate", "wrong_camera_s", "wrong_person_only_s", "lost_s", "false_lock_s",
                              "correct", "visible_ticks")}
            add_group("E8B", NAME_E8B, "E3-C2、E3-C1、E6-S03（3 段）", key,
                      f"{label} 每秒看圖選框；1 Hz 離線評分，假設答案即時送達", "DESCRIPTIVE", VEGA_RESULT, ptr,
                      n_segments=3, follow_rate=vals["follow_rate"],
                      wrong_person_s=round(vals["wrong_person_only_s"] + vals["wrong_camera_s"], 1),
                      wrong_camera_s=vals["wrong_camera_s"], lost_s=vals["lost_s"],
                      blind_false_lock_s=vals["false_lock_s"])


# ---------------------------------------------------------------- hard-scenario per segment
SEG_COLS = ["segment", "category", "group", "k", "wrong_person_s", "follow_rate", "lost_s", "blind_false_lock_s",
            "dp_correct", "dp_total", "wrong_switches", "total_switches", "source_path", "source_line"]


def build_segments():
    out = []
    start = find(F4, "## 3. 逐段結果")
    for i, line in enumerate(lines(F4)[start:], start + 1):
        if line.startswith("## 4"):
            break
        if line.startswith("| E3-"):
            c = cells(line)
            dp, dpt = frac(c[8]); sw = c[9].split("/")
            out.append({"segment": c[0], "category": c[1], "group": c[2], "k": num(c[3]), "wrong_person_s": num(c[4]),
                        "follow_rate": num(c[5]), "lost_s": num(c[6]), "blind_false_lock_s": num(c[7]),
                        "dp_correct": dp, "dp_total": dpt, "wrong_switches": num(sw[0]), "total_switches": num(sw[1]),
                        "source_path": F4, "source_line": i})
    assert len(out) == 73, len(out)  # 9 segments x 5 groups + 7 segments x 4 groups (A3 only on 9)
    return out


# ---------------------------------------------------------------- local-model single-point table
def build_single_point():
    out = []
    levels = ["L0", "L0c", "L1", "L2", "L3", "L4"]
    for first in ("laya_text", "laya_typed", "Qwen 3B", "Qwen 7B"):
        c, ln = row(E8R, first, after="## 單點判斷")
        for lv, v in zip(levels, c[1:7]):
            val = num(v)
            note = "p0 only" if "p0" in v else ("not run" if val is None else "")
            if (first, lv) == ("laya_typed", "L2"):
                note = "#785 scorer selection; exploratory under D424"
            out.append({"model": first, "level": lv, "correct_majority": "" if val is None else val, "total": 116,
                        "note": note,
                        "scoring": "E8 Mac scorer (NO_SEED not applied)", "source_path": E8R, "source_line": ln})
            if val is not None:
                SOURCES.append({"key": f"E8.single.{first}.{lv}", "value": val, "path": E8R, "line": ln,
                                "evidence": "table row", "note": ""})
    ln = find(E8R, "Baseline 為 54/116")
    for name, v in (("Baseline (KEEP)", 54), ("FIRST_RED", 46), ("NEAREST_RED", 56)):
        out.append({"model": name, "level": "rule", "correct_majority": v, "total": 116, "note": "",
                    "scoring": "E8 Mac scorer (NO_SEED not applied)", "source_path": E8R, "source_line": ln})
    cite("E8.single.Baseline", 54, E8R, "Baseline 為 54/116")
    cite("E8.single.FIRST_RED", 46, E8R, "`FIRST_RED` 為 46/116")
    cite("E8.single.NEAREST_RED", 56, E8R, "`NEAREST_RED` 為 56/116")
    ln = find(SPEC, "主組改為 `laya_typed@L1`（55/116）")
    out.append({"model": "laya_typed", "level": "L1", "correct_majority": 55, "total": 116,
                "note": "design-rule rescoring: 8 NO_SEED points counted wrong; primary group per ruling",
                "scoring": "E8 design §2.2 (NO_SEED counted wrong)", "source_path": SPEC, "source_line": ln})
    cite("E8.single.laya_typed.L1.noseed", 55, SPEC, "主組改為 `laya_typed@L1`（55/116）")
    return out


def build_e6_components():
    out = []
    for hyp in ("P1", "P2"):
        c, ln = row(E6REC, hyp, after="### R1.1")
        for comp, v in zip(("C1 錯人秒差（s）", "C2 召回率差", "C3 決策點正確率差", "C4 誤報秒差（s）"), c[2:6]):
            out.append({"hypothesis": hyp, "comparison": c[1], "component": comp, "estimate": num(v),
                        "source_path": E6REC, "source_line": ln})
            SOURCES.append({"key": f"E6.{hyp}.{comp.split()[0]}", "value": num(v), "path": E6REC, "line": ln,
                            "evidence": "table row", "note": ""})
    start = find(E6REC, "各元件的符號翻轉")
    for comp in ("C1", "C2", "C3", "C4"):
        c, ln = row(E6REC, comp, after="各元件的符號翻轉")
        for hyp, p, ci in (("P1", c[1], c[2]), ("P2", c[3], c[4])):
            for r in out:
                if r["hypothesis"] == hyp and r["component"].startswith(comp):
                    r["p_flip"] = num(p); r["ci_97_5"] = ci; r["ci_source_line"] = ln
    return out


# ---------------------------------------------------------------- hypotheses
HYP_COLS = ["experiment", "experiment_name", "hypothesis", "comparison", "metric", "estimate", "interval",
            "p_value", "method", "verdict", "source_path", "source_line"]


def build_hypotheses():
    H = []

    def h(exp, name, hyp, comp, metric, est, ci, p, method, verdict, path, frag):
        ln = find(path, frag)
        H.append(dict(zip(HYP_COLS, [exp, name, hyp, comp, metric, est, ci, p, method, verdict, path, ln])))
        SOURCES.append({"key": f"{exp}.{hyp}.{metric}", "value": est, "path": path, "line": ln, "evidence": frag,
                        "note": verdict})

    boot = "段群集 bootstrap 95% 區間；McNemar（決策點）"
    h("E3", NAME_E3, "H1", "A2 − Baseline（離線）", "錯人秒差", "+129.8 s", "[36.2, 218.5]", "McNemar p = 0.648",
      boot, "不成立", F4, "錯人秒差（A2 − Baseline）= +129.8 s，95% 區間 [36.2, 218.5]")
    h("E3", NAME_E3, "H1", "A2 − Baseline（離線）", "召回率差", "−0.094", "[−0.232, 0.032]", "", boot, "不成立", F4,
      "−0.094 [−0.232, 0.032]")
    h("E3", NAME_E3, "H1-secondary", "A3 − Baseline（模擬即時，9 段）", "錯人秒差", "+4.3 s", "[−12.4, 23.6]",
      "McNemar p = 1.0", boot, "探索性", F4, "錯人秒差 +4.3 s [−12.4, 23.6]")
    h("E3", NAME_E3, "H2", "A1 − Baseline", "錯人秒差", "+145.1 s", "[58.7, 233.7]", "", boot, "不成立", F4,
      "A1 − Baseline：+145.1 s [58.7, 233.7]")
    h("E3", NAME_E3, "H4", "A2 vs A1（重新出現點 top-1）", "A2 top-1", "3/111", "", "", "隨機期望 0.125",
      "不成立", F4, "A2 top-1 = 3/111")
    h("E5", NAME_E5, "H8a", "AO − Baseline", "錯人秒差", "+129.1 s", "[55.2, 193.1]", "McNemar p = 0.019（偏向規則）",
      boot, "不成立", E5, "錯人秒差 +129.1 s，95% 區間 [55.2, 193.1]")
    h("E5", NAME_E5, "H8a", "AO − Baseline", "召回率差", "−0.107", "[−0.200, −0.003]", "", boot, "不成立", E5,
      "−0.107 [−0.200, −0.003]")
    h("E5", NAME_E5, "H8b", "AO − Baseline", "誤報秒差", "+65.5 s", "[39.7, 91.3]", "", boot, "不成立", E5,
      "+65.5 s [39.7, 91.3]")
    h("E5", NAME_E5, "H8c", "AO vs Baseline", "top-1 命中率差", "+0.009", "[−0.157, +0.172]", "", boot, "無法判斷", E5,
      "差 +0.009，區間 [−0.157, +0.172]")
    h("E5", NAME_E5, "H8d", "AO-L − Baseline（K=1）", "召回率差", "−0.511", "[−0.617, −0.420]",
      "McNemar p = 4.8e-7（偏向規則）", boot, "不成立", E5, "−0.511，95% 區間 [−0.617, −0.420]")
    iut = "四元件單尾符號翻轉、交集－聯集檢定取 max p；Holm（0.0125／0.025）"
    h("E6", NAME_E6, "P1", "DEANCHOR − AO_ORIG", "p_h（IUT max）", "0.75", "", "p_neg = 1.0", iut, "無法判斷", E6REC,
      "| P1 | DEANCHOR − AO_ORIG | −3.600 | −0.013 | −0.021 | −0.400 | 0.75 | 1.0 |")
    h("E6", NAME_E6, "P2", "DEANCHOR_HIST_SUM − Baseline", "p_h（IUT max）", "0.9990234375", "",
      "p_neg = 0.009765625", iut, "不成立", E6REC,
      "| P2 | DEANCHOR_HIST_SUM − Baseline | 4.067 | −0.131 | −0.333 | 22.867 | 0.9990234375 | 0.009765625 |")
    h("E8", NAME_E8, "H2", "Baseline+laya_typed@L2 − Baseline（非劣性，探索性）", "召回率差（家族平均）", "−11.81 個百分點",
      "容許 −5 個百分點", "Holm 調整後 p = 0.9750", "三元件平移容許值後單尾符號翻轉；Holm m=5",
      "L2 探索性；設計主組 L1 未檢定", E8R, "−11.81 個百分點，錯人秒 +300.8")
    h("E8", NAME_E8, "H1a–d", "模型@L2/L3 − FIRST_RED（單點）", "Holm 調整後 p", "0.8767／0.2325／0.8767／0.8767", "",
      "", "家族層級符號翻轉；Holm m=5", "無法判斷", E8R, "調整後 p 依序為 0.8767、0.2325、0.8767、0.8767")
    h("E8", NAME_E8, "S2", "laya_typed@L2 − NEAREST_RED（單點）", "多數決正確差", "+0.86 個百分點", "",
      "Holm 調整後 p = 1.000", "家族層級符號翻轉；Holm m=13", "無法判斷", E8R, "多 0.86 個百分點，S2 的 Holm 調整後 p=1.000")
    return H


# ---------------------------------------------------------------- visual patrol (Vega)
EXPANSION_CHECKS = (("wrong_camera_fewer", "錯鏡秒少於同時點 Baseline"), ("follow_rate_not_lower", "召回率不低於 Baseline"),
                    ("lost_not_more", "失聯秒不多於 Baseline"), ("latency_p95_le_1s", "端到端暖機 p95 ≤ 1 s"))
VEGA_CASE_COLS = ["run", "segment", "group", "follow_rate", "wrong_camera_s", "wrong_person_only_s", "lost_s",
                  "false_lock_s", "visible_s", "correct_samples", "visible_samples", "source_path", "source_line"]


def build_vega(H: list, L: list, E: list, C: list) -> list[dict]:
    """Visual patrol results from report/data/e8_vega_results.json (final run) and its decision document."""
    if not vega_complete():
        return []
    run = jget(VEGA_RESULT, "/final_run")
    rows = []
    for seg in jget(VEGA_RESULT, "/segments"):
        for grp in ("B1_1HZ", "B1_5HZ", "VEGA_1HZ", "VEGA_PERIOD"):
            label = grp.replace("B1_", "Baseline_")
            ptr = f"/{run}/per_case/{seg}/scores/{grp}"
            sc = jget(VEGA_RESULT, ptr)
            rows.append({"run": run, "segment": seg, "group": label, **{k: sc.get(k, "") for k in VEGA_CASE_COLS[3:9]},
                         "source_path": VEGA_RESULT, "source_line": ptr})
            for k in ("follow_rate", "wrong_camera_s"):
                SOURCES.append({"key": f"E8_VEGA.{seg}.{label}.{k}", "value": sc[k], "path": VEGA_RESULT, "line": ptr,
                                "evidence": "JSON pointer", "note": ""})
    for grp, label in (("B1_same_time", "Baseline_1HZ"), ("B1_5Hz", "Baseline_5HZ"), ("VEGA", "VEGA_1HZ"),
                       ("VEGA_PERIOD", "VEGA_PERIOD")):
        ptr = f"/{run}/groups/{grp}"
        g = jget(VEGA_RESULT, ptr)
        rows.append({"run": run, "segment": "合計（3 段）", "group": label,
                     **{k: g.get(k, "") for k in ("follow_rate", "wrong_camera_s", "wrong_person_only_s", "lost_s",
                                                  "visible_s", "correct_samples", "visible_samples")},
                     "false_lock_s": g["blind_false_lock_s"], "source_path": VEGA_RESULT, "source_line": ptr})
        name = grp.replace("B1_", "Baseline_")
        jcite(f"E8_VEGA.{name}.correct_samples", VEGA_RESULT, f"{ptr}/correct_samples")
        jcite(f"E8_VEGA.{name}.visible_samples", VEGA_RESULT, f"{ptr}/visible_samples")

    # stop rule and expansion gate (pre-declared), as verdict rows
    sr = f"/{run}/stop_rule"
    n2 = jcite("E8_VEGA.stop.rounds_2plus", VEGA_RESULT, f"{sr}/counts/rounds_2plus")
    for metric, count_key, rate_key in (("2 個以上候選時棄答", "abstain", "abstain_rate"),
                                        ("2 個以上候選時選第一個選項", "chose_first_option", "first_option_rate"),
                                        ("倒序探針改選新的第一個選項", "probe_chose_new_first_option",
                                         "probe_new_first_rate")):
        cnt = jcite(f"E8_VEGA.stop.{count_key}", VEGA_RESULT, f"{sr}/counts/{count_key}")
        thr = jcite(f"E8_VEGA.stop.threshold.{rate_key}", VEGA_RESULT, f"{sr}/thresholds/{rate_key}")
        hit = rate_key in jget(VEGA_RESULT, f"{sr}/triggered")
        H.append(dict(zip(HYP_COLS, ["E8_VEGA", NAME_VEGA, "停止規則", "Vega（3 段合計）", metric,
                                     f"{cnt}/{n2}", f"門檻 ≥ {thr:.2f}", "", "預先宣告的停止規則（任一觸發即停止）",
                                     "觸發" if hit else "未觸發", VEGA_RESULT, f"{sr}/counts/{count_key}"])))
    H.append(dict(zip(HYP_COLS, ["E8_VEGA", NAME_VEGA, "停止規則", "Vega（3 段合計）", "判定",
                                 jcite("E8_VEGA.stop.verdict", VEGA_RESULT, f"{sr}/verdict"), "", "",
                                 "預先宣告的停止規則", "停止此線（STOP）", VEGA_RESULT, f"{sr}/verdict"])))
    ex = f"/{run}/expansion/checks"
    for chk, label in EXPANSION_CHECKS:
        ok = jcite(f"E8_VEGA.expansion.{chk}", VEGA_RESULT, f"{ex}/{chk}")
        H.append(dict(zip(HYP_COLS, ["E8_VEGA", NAME_VEGA, "擴跑門檻", "Vega − Baseline（同時點，3 段合計）", label,
                                     "通過" if ok else "未通過", "", "", "四項都通過才擴跑到 28 段",
                                     "通過" if ok else "未通過", VEGA_RESULT, f"{ex}/{chk}"])))
    jcite("E8_VEGA.expand_to_28", VEGA_RESULT, f"/{run}/expansion/expand_to_28")

    # open-loop choice quality (answers not applied)
    cq = f"/{run}/choice_quality_open_loop"
    for k in ("rounds_2plus", "rounds_with_qualifying_box", "vega_choice_hits", "probe_choice_hits",
              "always_first_option_hits", "uniform_random_expected_hits"):
        jcite(f"E8_VEGA.choice.{k}", VEGA_RESULT, f"{cq}/{k}")
    for k in ("confidence_2plus_median", "confidence_2plus_max", "unbound"):
        jcite(f"E8_VEGA.reply.{k}", VEGA_RESULT, f"/{run}/reply_stats/{k}")
    jcite("E8_VEGA.stop.probe_same_choice", VEGA_RESULT, f"{sr}/counts/probe_same_choice")
    jcite("E8_VEGA.r1.unbound", VEGA_RESULT, f"/{run}/vs_r1/unbound/r1")
    jcite("E8_VEGA.r1.first_option_rate", VEGA_RESULT, f"/{run}/vs_r1/first_option_rate/r1")
    jcite("E8_VEGA.diag.choice", VEGA_RESULT, f"/{run}/diag_e3c2_t78/status")

    # E8b (#834): same packs, rounds, question and scorer as Vega r2; only the picture-reading model changes
    if "e8b" in json.loads((ROOT / VEGA_RESULT).read_text(encoding="utf-8")):
        for g in ("OAI", "QWEN7B"):
            base = f"/e8b/groups/{g}"
            jcite(f"E8B.{g}.model", VEGA_RESULT, f"{base}/model")
            jcite(f"E8B.{g}.verdict", VEGA_RESULT, f"{base}/verdict")
            for k in ("rounds_2plus", "hits", "hit_rate", "uniform_expected", "p_one_tailed", "always_first_option_hits"):
                jcite(f"E8B.{g}.{k}", VEGA_RESULT, f"{base}/p1/{k}")
            jcite(f"E8B.{g}.holm_reject", VEGA_RESULT, f"/e8b/groups/OAI/holm/{g}/reject")
            jcite(f"E8B.{g}.holm_threshold", VEGA_RESULT, f"/e8b/groups/OAI/holm/{g}/threshold")
        jcite("E8B.OAI.cost_usd", VEGA_RESULT, "/e8b/groups/OAI/cost/usd")
        jcite("E8B.OAI.calls", VEGA_RESULT, "/e8b/groups/OAI/cost/calls")
        jcite("E8B.OAI.api_s_p95", VEGA_RESULT, "/e8b/groups/OAI/secondary/api_s_p95")
        jcite("E8B.OAI.end_to_end_p95_s", VEGA_RESULT, "/e8b/groups/OAI/expansion/end_to_end_p95_s")
        jcite("E8B.OAI.model_follow_rate", VEGA_RESULT, "/e8b/groups/OAI/p2/model_1hz/follow_rate")
        jcite("E8B.QWEN7B.model_follow_rate", VEGA_RESULT, "/e8b/groups/QWEN7B/p2/model_1hz/follow_rate")
        jcite("E8B.QWEN7B.end_to_end_p95_s", VEGA_RESULT, "/e8b/groups/QWEN7B/latency/end_to_end_p95_s")
        jcite("E8B.OAI.b1_follow_rate", VEGA_RESULT, "/e8b/groups/OAI/p2/b1_1hz/follow_rate")
        jcite("E8B.QWEN7B.b1_follow_rate", VEGA_RESULT, "/e8b/groups/QWEN7B/p2/b1_1hz/follow_rate")
        jcite("E8B.QWEN7B.ask_wall_s_p95", VEGA_RESULT, "/e8b/groups/QWEN7B/secondary/ask_wall_s_p95")
        for k in ("expired", "issued", "skipped"):
            jcite(f"E8B.QWEN7B.at_1hz.{k}", VEGA_RESULT, f"/e8b/groups/QWEN7B/latency/at_1hz/{k}")
        build_e8b_hypotheses(H)

    # design facts from the decision document
    cite("E8_VEGA.design.rounds", 129, VEGADOC, "按 1 Hz 跑 129 次連續判斷")
    cite("E8_VEGA.design.rounds_per_case", "60／40／29", VEGADOC, "E3-C1 60、E3-C2 40、E6-S03 29，共 129")
    cite("E8_VEGA.design.crop", "64×128", VEGADOC, "人物裁圖放大到 64×128，拼圖寬 1280 px")
    cite("E8_VEGA.design.mosaic_width_px", 1280, VEGADOC, "人物裁圖放大到 64×128，拼圖寬 1280 px")
    cite("E8_VEGA.design.reader", "0.8B", VEGADOC, "載入預設 0.8B reader `nandakishorm/vega-U`")
    cite("E8_VEGA.design.package", "vegaml[vision]==0.20.1", VEGADOC, "套件固定 `vegaml[vision]==0.20.1`")
    cite("E8_VEGA.r1.token_limit", 256, VEGADOC, "靜默截在前 256 個 reader token")
    cite("E8_VEGA.r1.prompt_chars", "1,055–2,138", VEGADOC, "r1 每輪題目 1,055–2,138 字元")
    cite("E8_VEGA.r1.question_token_min", 369, VEGADOC, "保守估計 129 輪的題目都在第 369 個 token 之後")
    cite("E8_VEGA.r2.prompt_tokens", "157–159", VEGADOC, "保守估計 157–159 token")
    cite("E8_VEGA.r2.reject_tokens", 200, VEGADOC, "超過 200 token 的請求直接拒送")
    cite("E8_VEGA.gate.p95_s", 1, VEGADOC, "1 Hz 可運行的門檻是端到端 p95 ≤ 1 秒")

    # latency (final run; r1 for comparison)
    lat = f"/{run}/latency"
    hw = jget(VEGA_RESULT, f"{lat}/hardware")
    for metric, k in (("end-to-end warm p50 (s)", "end_to_end_warm_p50_s"),
                      ("end-to-end warm p95 (s)", "end_to_end_warm_p95_s"),
                      ("Vega call warm p95 (s)", "vega_call_warm_p95_s"),
                      ("detector side warm p95 (s)", "detector_side_warm_p95_s"),
                      ("mosaic warm p95 (s)", "mosaic_warm_p95_s"),
                      ("cold start (s)", "cold_start_s"), ("candidate period (s)", "candidate_period_s"),
                      ("expired rate", "expired_rate"), ("warm rounds", "n_warm")):
        v = jcite(f"E8_VEGA.latency.{k}", VEGA_RESULT, f"{lat}/{k}")
        L.append({"experiment": "E8_VEGA", "group": f"VEGA ({run})", "metric": metric,
                  "value": round(v, 3) if isinstance(v, float) else v, "platform": hw,
                  "source_path": VEGA_RESULT, "source_line": f"{lat}/{k}"})
    for k in ("end_to_end_warm_p50_s", "end_to_end_warm_p95_s", "candidate_period_s"):
        jcite(f"E8_VEGA.r1.latency.{k}", VEGA_RESULT, f"/r1/latency/{k}")

    # LOCAL evidence (SHA-256 recorded in the results file)
    for r in ("r1", "r2"):
        src = jget(VEGA_RESULT, f"/{r}/source")
        E.append({"experiment": "E8_VEGA", "local_path": src["run_zip"], "kind": f"run zip（{r}）",
                  "sha256": src["run_zip_sha256"], "count_size": "", "rebuildable": "否（Colab GPU 執行輸出）",
                  "source_path": VEGA_RESULT, "source_line": f"/{r}/source/run_zip_sha256"})
        if "score" in src:
            E.append({"experiment": "E8_VEGA", "local_path": src["score"], "kind": f"評分結果（{r}）",
                      "sha256": src["score_sha256"], "count_size": "", "rebuildable": "檔案仍在；重評要讀的 E3-C1、E3-C2 GT 原檔已刪除（D448），目前無法照原指令重算",
                      "source_path": VEGA_RESULT, "source_line": f"/{r}/source/score_sha256"})
    if "e8b" in json.loads((ROOT / VEGA_RESULT).read_text(encoding="utf-8")):
        build_e8b_tables(rows, L, E, C)  # appended after the Vega rows
    return rows


def build_e8b_hypotheses(H: list) -> None:
    """E8b verdict rows (#834): single-choice P1 with Holm, the stop rule and the expansion gate of each model."""
    def add(hyp, comp, metric, est, interval, p, method, verdict, ptr):
        H.append(dict(zip(HYP_COLS, ["E8B", NAME_E8B, hyp, comp, metric, est, interval, p, method, verdict,
                                     VEGA_RESULT, ptr])))

    for key, label in E8B_ARMS:
        base = f"/e8b/groups/{key}"
        p1 = jget(VEGA_RESULT, f"{base}/p1")
        holm = jget(VEGA_RESULT, f"{base}/holm/{key}")
        usable = jget(VEGA_RESULT, f"{base}/verdict") == "USABLE"
        add("P1", f"{label} − 均勻亂猜期望（單次選人）", "2 個以上候選時命中", f"{p1['hits']}/{p1['rounds_2plus']}",
            f"亂猜期望 {p1['uniform_expected']}；固定第一框 {p1['always_first_option_hits']}",
            f"{p1['p_one_tailed']:.3g}",
            f"單尾 Poisson-binomial 精確檢定；Holm 門檻 {holm['threshold']}（{'通過' if holm['reject'] else '未通過'}）",
            "可用於選人" if usable else "不可用於選人", f"{base}/p1")
        stop = jcite(f"E8B.{key}.stop.verdict", VEGA_RESULT, f"{base}/stop_rule/verdict")
        add("停止規則", f"{label}（3 段合計）", "判定", stop, "", "", "預先宣告的停止規則（任一觸發即停止）",
            "未觸發" if not jget(VEGA_RESULT, f"{base}/stop_rule/triggered") else "觸發", f"{base}/stop_rule/verdict")
        for chk, name in EXPANSION_CHECKS:
            if key == "OAI" and chk == "latency_p95_le_1s":  # not a warm-up-excluded measurement
                name = "端到端 p95 ≤ 1 s（跨硬體估計）"
            ok = jcite(f"E8B.{key}.expansion.{chk}", VEGA_RESULT, f"{base}/expansion/checks/{chk}")
            add("擴跑門檻", f"{label} − Baseline（同時點，3 段合計）", name, "通過" if ok else "未通過", "", "",
                "四項都通過才擴跑到 28 段；" + ("Vega r2 偵測端暖機 p95＋OpenAI API p95（API 樣本未排除暖機）" if key == "OAI" and chk == "latency_p95_le_1s"
                else "延遲為同 GPU 實測" if chk == "latency_p95_le_1s" else "召回率、錯鏡、失聯取假設即時的離線評分"),
                "通過" if ok else "未通過",
                f"{base}/expansion/checks/{chk}")
        jcite(f"E8B.{key}.expand_to_28", VEGA_RESULT, f"{base}/expansion/expand_to_28")


def build_e8b_tables(rows: list, L: list, E: list, C: list) -> None:
    """E8b rows of the per-case, latency, cost and LOCAL evidence tables, all read from the result file."""
    for seg in jget(VEGA_RESULT, "/segments"):
        for key, _ in E8B_ARMS:  # the result file lists only the follow rate per segment
            grp = f"{key}_1HZ"
            ptr = f"/e8b/groups/{key}/per_case_follow_rate/{seg}/{grp}"
            rows.append({"run": "e8b", "segment": seg, "group": grp,
                         "follow_rate": jcite(f"E8B.{key}.{seg}.follow_rate", VEGA_RESULT, ptr),
                         "source_path": VEGA_RESULT, "source_line": ptr})
    for key, _ in E8B_ARMS:
        ptr = f"/e8b/groups/{key}/p2/model_1hz"
        m = jget(VEGA_RESULT, ptr)
        rows.append({"run": "e8b", "segment": "合計（3 段）", "group": f"{key}_1HZ",
                     **{k: m[k] for k in ("follow_rate", "wrong_camera_s", "wrong_person_only_s", "lost_s", "false_lock_s")},
                     "visible_s": float(m["visible_ticks"]),  # 1 Hz: one sample is one second
                     "correct_samples": m["correct"], "visible_samples": m["visible_ticks"],
                     "source_path": VEGA_RESULT, "source_line": ptr})

    oai, qwen = "/e8b/groups/OAI", "/e8b/groups/QWEN7B"
    api = "OpenAI API（gpt-6.1-terra），Mac 執行"
    gpu = "Colab NVIDIA L4（同程序 RT-DETR＋Qwen2.5-VL-7B）"

    def lat(group, metric, value, pointer, platform):
        L.append({"experiment": "E8B", "group": group, "metric": metric, "value": value, "platform": platform,
                  "source_path": VEGA_RESULT, "source_line": pointer})
        SOURCES.append({"key": f"E8B.{group}.{metric}", "value": value, "path": VEGA_RESULT, "line": pointer,
                        "evidence": "JSON pointer", "note": ""})

    def pair(a, b):
        return f"{round(jget(VEGA_RESULT, a), 3)} / {round(jget(VEGA_RESULT, b), 3)} s"

    lat("OAI", "API latency p50/p95", pair(f"{oai}/secondary/api_s_p50", f"{oai}/secondary/api_s_p95"),
        f"{oai}/secondary", api)
    lat("OAI", "end-to-end p95 (cross-hardware estimate)",
        f"{round(jget(VEGA_RESULT, f'{oai}/expansion/end_to_end_p95_s'), 3)} s", f"{oai}/expansion/end_to_end_p95_s",
        "估計值：偵測端（Colab L4）＋OpenAI API（Mac）")
    lat("QWEN7B", "end-to-end warm p50/p95",
        pair(f"{qwen}/latency/end_to_end_p50_s", f"{qwen}/latency/end_to_end_p95_s"), f"{qwen}/latency", gpu)
    lat("QWEN7B", "detector side p95", f"{round(jget(VEGA_RESULT, f'{qwen}/latency/detector_side_p95_s'), 3)} s",
        f"{qwen}/latency/detector_side_p95_s", gpu)
    at = f"{qwen}/latency/at_1hz"
    lat("QWEN7B", "expired answers (1 Hz schedule simulation)",
        f"{jget(VEGA_RESULT, f'{at}/expired')}/{jget(VEGA_RESULT, f'{at}/issued')}", at,
        "把實測延遲代入單一請求排程的模擬（非實跑觀察）")

    item = f"雲端模型正式執行（{jget(VEGA_RESULT, f'{oai}/cost/calls')} 次呼叫）"
    usd = jget(VEGA_RESULT, f"{oai}/cost/usd")
    basis = "ApiGuard 帳本估計；上列平台讀數之後的支出，不含在該讀數內"
    C.append({"experiment": "E8B", "item": item, "usd": usd, "basis": basis, "source_path": VEGA_RESULT,
              "source_line": f"{oai}/cost/usd"})
    SOURCES.append({"key": f"cost.E8B.{item}", "value": usd, "path": VEGA_RESULT, "line": f"{oai}/cost/usd",
                    "evidence": "JSON pointer", "note": basis})

    gone = "否（本機檔案已於 2026-11-30 清理時刪除，僅存雜湊）"
    for folder in ("e8b-oai-20261129", "e8b-qwen-20261129"):
        find(DELREC, f"`{folder}`")  # the deletion must be on record before the table says so
    for key, label in E8B_ARMS:
        base = f"/e8b/groups/{key}/source"
        for kind, path_key, sha_key in (("run zip", "run_zip", "run_zip_sha256"), ("評分結果", "score", "score_sha256")):
            E.append({"experiment": "E8B", "local_path": jget(VEGA_RESULT, f"{base}/{path_key}"),
                      "kind": f"{kind}（{label}）", "sha256": jget(VEGA_RESULT, f"{base}/{sha_key}"), "count_size": "",
                      "rebuildable": gone, "source_path": VEGA_RESULT, "source_line": f"{base}/{sha_key}"})
    E.append({"experiment": "E8B", "local_path": E8B_LEDGER_ARCHIVE, "kind": "API 帳本（清理時封存的副本）",
              "sha256": jget(VEGA_RESULT, f"{oai}/cost/ledger_sha256"), "count_size": "", "rebuildable": "否",
              "source_path": VEGA_RESULT, "source_line": f"{oai}/cost/ledger_sha256"})


# ---------------------------------------------------------------- latency, cost, misc prose numbers
def build_latency():
    L = []

    def l(exp, group, metric, value, path, frag, platform):
        ln = find(path, frag)
        L.append({"experiment": exp, "group": group, "metric": metric, "value": value, "platform": platform,
                  "source_path": path, "source_line": ln})
        SOURCES.append({"key": f"{exp}.{group}.{metric}", "value": value, "path": path, "line": ln, "evidence": frag,
                        "note": ""})

    api = "OpenAI API（gpt-6.1-terra），Mac 執行"
    l("E3", "A2", "model latency p50/p95", "4.9 / 10.7 s", F4, "| A2 | 1684 | 1423 | 103 | 155 | — | 3 | 4.9／10.7 s |", api)
    l("E5", "AO", "model latency p50/p95", "4557 / 11052 ms", E5, "| 模型延遲 p50／p95 | 4557／11052 ms |", api)
    l("E5", "AO-L", "model latency p50/p95", "4784 / 10524 ms", E5, "模型延遲 p50／p95 = 4784／10524 ms", api)
    l("E5", "AO-L", "expired answers", "98/186", E5, "98 次（52.7%）答案過期（EXPIRED）", api)
    for i, arm in enumerate(jget(FORMAL_FIGURE_INPUT, "/e7_error_breakdown/arms")):
        if arm["arm_id"] not in ("laya_text", "laya_typed"):
            continue
        group = arm["arm_id"]
        pointer = f"/e7_error_breakdown/arms/{i}"
        jcite(f"E7.{group}.expired_calls", FORMAL_FIGURE_INPUT, f"{pointer}/expired_calls")
        jcite(f"E7.{group}.total_calls", FORMAL_FIGURE_INPUT, f"{pointer}/total_calls")
        for metric, value, field in (
            ("expired answers", f"{arm['expired_calls']}/{arm['total_calls']}", ""),
            ("format fallback rate", arm["format_fallback_rate"], "/format_fallback_rate"),
        ):
            L.append({"experiment": "E7", "group": group, "metric": metric, "value": value,
                      "platform": "Colab NVIDIA L4 逐 tick 推論；Mac 全段重播與評分", "source_path": FORMAL_FIGURE_INPUT,
                      "source_line": pointer + field})
        jcite(f"E7.{group}.format_fallback_rate", FORMAL_FIGURE_INPUT, f"{pointer}/format_fallback_rate")
    l("E8", "laya_typed@L2", "measured latency p50/p95", "41 / 44 ms", E8R, "p50 **41 ms**、p95 **44 ms**",
      "Colab NVIDIA L4, bf16")
    l("E8", "laya_typed@L2", "first-call latency", "11.433 s", E8R, "第一次詢問耗時 11.433 秒", "Colab NVIDIA L4, bf16")
    l("E8", "Qwen7B@L3", "recorded inference p50/p95", "1.057 / 1.201 s", E8R, "p50 1.057 秒、p95 1.201 秒",
      "Colab NVIDIA L4, bf16")
    l("E8", "laya_typed@L2", "530 calls total model time", "36.97 s", E8R, "530 次呼叫合計 36.97 秒",
      "Colab NVIDIA L4, bf16")
    return L


def build_costs():
    C = []

    def c(exp, item, usd, basis, path, frag):
        ln = find(path, frag)
        C.append({"experiment": exp, "item": item, "usd": usd, "basis": basis, "source_path": path, "source_line": ln})
        SOURCES.append({"key": f"cost.{exp}.{item}", "value": usd, "path": path, "line": ln, "evidence": frag,
                        "note": basis})

    c("E3", "正式執行合計（含重跑）", 27.28, "ApiGuard 帳本", F4, "| **F4 合計** | **27.28** |")
    c("E5", "AO 正式合計", 19.132, "ApiGuard 帳本上界（未計快取折扣）", E5, "**19.132**（帳本上界")
    c("E5", "AO 實際估算", 7.5, "由平台帳單反推的估算（範圍 2.6–19.1）", E5, "AO 的實際花費估算約 USD 7.5")
    c("E5", "AO-L", 1.931, "ApiGuard 帳本上界", E5, "**USD 1.931**")
    c("E6", "新增合計（診斷＋正式＋消融）", 32.571, "ApiGuard 估計", E6REC, "| **新增合計（ApiGuard 估計）** | **32.571** |")
    c("ALL", "累計（ApiGuard 估計）", 70.741, "ApiGuard 估計", E6REC, "| **累計（ApiGuard 估計）** | **70.741** |")
    c("ALL", "累計（平台對帳）", 48.22, "OpenAI 平台讀數，2026-11-27（取代上列估計）", E6REC, "累計 48.22，取代上面的估計值")
    c("ALL", "D375 基準累計", 38.17, "ApiGuard 估計，D413 平台對帳已取代", E6REC, "| D375 基準 | 38.17 |")
    c("ALL", "剩餘額度（平台對帳）", 41.78, "OpenAI 平台讀數，2026-11-27（D413）", E6REC, "剩餘 41.78")
    c("E6", "單獨費用（平台對帳）", "UNKNOWN", "OpenAI 平台讀數未拆分 E6", E6REC, "平台讀數無法拆出 E6 單獨的費用，UNKNOWN")
    c("E7/E8", "本機模型推論", 0, "Colab 運算由使用者負擔，無付費 API", E7SPEC, "**No paid API calls** in Colab")
    return C


def build_misc():
    cite("corpus.hard.segments", 16, F4, "16 段、68 個決策點")
    cite("corpus.hard.dp", 68, F4, "16 段、68 個決策點")
    cite("corpus.hard.visible_s", 825.6, E6ANS, "可見分母 825.6 s")
    cite("corpus.hard.total_s", 1044.6, E6ANS, "全段 1044.6 s")
    cite("corpus.hard.reappear", 37, F4, "37 個重新出現點")
    cite("corpus.e6.segments", 12, E6REC, "$M=12$、$N_{\\text{dp}}=48$")
    cite("corpus.e6.dp", 48, E6REC, "$M=12$、$N_{\\text{dp}}=48$")
    cite("corpus.e8.dp", 116, E8D, "| 合計 | 28 | 16 | **116** |")
    cite("corpus.e8.families", 16, E8D, "| 合計 | 28 | 16 | **116** |")
    cite("corpus.cameras", 8, E3CASES, "complete eight-camera grids")
    cite("corpus.fps", 5, E3CASES, "320x180 RGB, 5 Hz")
    cite("corpus.first9.seconds", 419.6, E3CASES, "Total: 419.6 s")
    cite("e3.a2.calls", 1684, F4, "A2 1684 次／16 段")
    cite("e3.a2.adopted", 1423, F4, "A2 1423/1684")
    cite("e3.a2.wrongcam_select", 478, F4, "約 **478 次（34%）**")
    cite("e3.a2.not_visible", 62, F4, "只有 62 次是 `NOT_VISIBLE`")
    cite("e3.wrong_switch.Baseline", 19.0, F4, "Baseline 19.0／150.0")
    cite("e3.wrong_switch.A2", 79.7, F4, "A2 79.7／296.3")
    cite("w1.f1.agent", 0.887, F4, "IoU 準則 F1 0.887，規則 0.518")
    cite("w1.f1.rule", 0.518, F4, "IoU 準則 F1 0.887，規則 0.518")
    cite("e3.c_wrong.Baseline", 67.6, F4, "C 類錯人秒大增（67.6 → 151.3）")
    cite("e3.c_wrong.A2", 151.3, F4, "C 類錯人秒大增（67.6 → 151.3）")
    cite("e3.a2_cap_code", 73.4, F4, "總量 **73.4 s**")
    cite("e5.ao.calls", 1848, E5, "| 呼叫 | 1848（全部有效；套用 1834） |")
    cite("e5.ao.select", 1633, E5, "SELECT 1633、OWN_BOX 132、NOT_VISIBLE 74")
    cite("e5.ao.not_visible", 74, E5, "SELECT 1633、OWN_BOX 132、NOT_VISIBLE 74")
    cite("e5.aol.zero.follow_gain", 0.3260, RUN732, "+0.3260、跟丟 −294.60 s")
    cite("e6.ans.box_on_target", "1036/1765", E6ANS, "**1036/1765**")
    cite("e6.ans.self_continue", "254/304", E6ANS, "**254/304**")
    cite("e6.full_dp.Baseline", 0.7083, RUN732, "Baseline 0.7083、AO_ORIG 0.375、DEANCHOR 0.3542、DEANCHOR_HIST_SUM 0.375")
    cite("e6.selected", "DEANCHOR_HIST_SUM", E6REC, "| SELECTED_AGENT | `DEANCHOR_HIST_SUM`")
    cite("e6.diag.wp.DEANCHOR_HIST_SUM", 11.6, E6REC, "選組在第 1 層（錯人秒，容許差 1.0 s）就結束：最低值 11.6")
    cite("e6.no_seed_segments", "S04/S07", E6REC, "S04／S07 所有組無種子")
    cite("e7.first_option.text", "72%", E7, "72%（3,632/5,043）")
    cite("e7.first_option.typed", "65%", E7, "65%（3,330/5,116）")
    cite("e7.snap.correct.text", 2058, E7, "| 正確數（共 5,120） | 2,058 | 2,161 | 2,037 | 2,516 |")
    cite("e7.snap.correct.typed", 2161, E7, "| 正確數（共 5,120） | 2,058 | 2,161 | 2,037 | 2,516 |")
    cite("e7.snap.correct.first", 2037, E7, "| 正確數（共 5,120） | 2,058 | 2,161 | 2,037 | 2,516 |")
    cite("e7.snap.correct.first_red", 2516, E7, "| 正確數（共 5,120） | 2,058 | 2,161 | 2,037 | 2,516 |")
    cite("e7.extra_wrong.text", 261.2, E7, "laya_text 比 Baseline 多錯 261.2 s，其中 207.0 s（79%）是錯鏡頭")
    cite("e7.extra_wrongcam_share.text", "79%", E7, "laya_text 比 Baseline 多錯 261.2 s，其中 207.0 s（79%）是錯鏡頭")
    cite("e7.extra_wrongcam_share.typed", "86%", E7, "laya_typed 多錯 209.8 s，其中 180.2 s（86%）是錯鏡頭")
    cite("e7.blind_selected", "982/993", E7, "laya 在 982／993 個裡選了人")
    cite("e7.requests", 5223, E7, "5,223 筆逐 tick 請求的 `image_paths` 全是空的")
    cite("e7.multi_red", 4817, E7, "5,223 個快照中有 4,817 個有 ≥2 個紅色候選")
    cite("e8.r1.answers", 7424, E8R, "64 個單點 checkpoint 共 7,424 筆作答")
    cite("e8.r1.hardware", "NVIDIA L4, bf16", E8R, "執行紀錄是 NVIDIA L4、bf16")
    cite("e8.extra_wrongcam", 228.0, E8R, "比 Baseline 多 **300.8 秒錯人、228.0 秒錯鏡**")
    cite("e8.extra_wrong", 300.8, E8R, "比 Baseline 多 **300.8 秒錯人、228.0 秒錯鏡**")
    cite("e8.wrongcam_share", "75.8%", E8R, "選錯鏡頭佔 SELECTED 新增錯人秒的 75.8%")
    cite("e8.qwen3b.not_visible", "520/634", E8R, "634 次介入中有 520 次回答 `NOT_VISIBLE`")
    cite("e8.qwen3b.visible_nv_L0c", "321/327", E8R, "**321/327 筆可見情境**")
    cite("e8.order_agree.laya_typed", "66/116", E8R, "L2 有 66/116 點作答一致")
    cite("e8.order_agree.nearest_red", "114/116", E8R, "`NEAREST_RED` 有 114/116 點一致")
    cite("e8.early.counts", "17/62/30", E8R, "17 點較早、62 點同時、30 點較晚")
    cite("e8.c2.wrongcam_s", 11.6, E8R, "共 58 tick、11.6 秒")
    cite("q13.parse", "14/20", Q13, "**逐句符合原預期 14/20**")
    cite("q13.retrieval", "7/7", Q13, "真正執行的7題全部符合已提交答案")
    cite("scorer.sha256", "acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08", F4,
         "`acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08`")
    cite("gate_m", 4.0, "scripts/evaluation/e3_f4_run.py", "'gate_m': 4.0")
    cite("min_score", 0.15, "scripts/evaluation/e3_f4_run.py", "'min_score': .15")
    cite("tick_us", 200000, "scripts/evaluation/e3_f4_run.py", "TICK_US = 200_000")
    cite("e6.tol.wp", 14.0, E8D, "錯人秒差總和 ≤ +14.0 s")
    cite("e8.tol.fl", 5.0, E8D, "≤ +5.0 s（同 E6 C4）")
    cite("e7.snap.total", 5120, E7, "| 正確數（共 5,120） |")
    cite("e8.s2.pp_over_nearest", 0.86, E8R, "多 0.86 個百分點，S2 的 Holm 調整後 p=1.000")
    cite("e8.s2.holm_p", "1.000", E8R, "多 0.86 個百分點，S2 的 Holm 調整後 p=1.000")
    cite("e8.noseed_points", 8, SPEC, "把 8 個 `NO_SEED` 點計為錯")
    cite("e8.qwen3b.interventions", 634, E8R, "634 次介入中有 520 次回答 `NOT_VISIBLE`")
    cite("e6.P2.p_neg", 0.009765625, RUN732, "$p^{neg}$ 0.009765625")
    cite("e3.recheck_s", 4, F4, "RECHECK（每 4 s）")
    cite("e5.poll_s", 2.0, E5, "poll 2.0 s、`E5_EXTRA` 提示")
    cite("e5.aol.latency_p50_ms", 4784, E5, "模型延遲 p50／p95 = 4784／10524 ms")


# ---------------------------------------------------------------- tracking-architecture follow-up (exploratory)
def _signed(s: str) -> float:
    return float(s.replace("−", "-"))


def build_tracking():
    """Error breakdown, appearance / re-identification / pairwise results (all exploratory, 28 synthetic segments).

    Prefix ``trk.``. Table cells are parsed from the committed result documents; prose numbers need an exact fragment.
    """
    # stage 0: where the rule method Baseline goes wrong, and the perfect-answer upper bound
    cite("trk.s0.wp_total_s", 45.8, STAGE0, "**同鏡頭錯人 45.8 s**")
    cite("trk.s0.same_color_share", 97.8, STAGE0, "**同色混淆 97.8%**")
    cite("trk.s0.fl_total_s", 117.2, STAGE0, "117.2 s**（`breakdown.false_lock`")
    cite("trk.s0.fl_same_color_share", 92.3, STAGE0, "92.3% 是鎖在同色的 A 或 B")
    cite("trk.s0.fl_from_prior_error_share", 58.0, STAGE0, "58.0% 是從前一個錯誤延續過來的")
    cite("trk.s0.wc_total_s", 84.4, STAGE0, "**錯鏡 84.4 s**")
    cite("trk.s0.wc_toofast_share", 2.6, STAGE0, "| `TOO_FAST` | 2.2 | 2.6% |")
    cite("trk.s0.wc_toofast_s", 2.2, STAGE0, "| `TOO_FAST` | 2.2 | 2.6% |")
    cite("trk.s0.wc_stepwise_share", 50.0, STAGE0, "| S1 逐步鏈 | **50.0%**（42.2 s） |")
    cite("trk.s0.wc_stepwise_s", 42.2, STAGE0, "| S1 逐步鏈 | **50.0%**（42.2 s） |")
    cite("trk.thr.wc_priority", 40, STAGE0, "（`GRAPH_UNREACHABLE`＋`TOO_FAST`）秒 ÷ 錯鏡秒 ≥ 40%")
    c, ln = row(STAGE0, "完美 oracle（門檻用）", after="### 8.2 (b) N4")
    table_cite("trk.s0.oracle", STAGE0, ln, {"follow_rate_pct": num(c[1]), "wrong_person_s": num(c[2]),
                                            "lost_s": num(c[4]), "blind_false_lock_s": num(c[5])})
    r = [_signed(x) for x in re.findall(r"[−-]?\d+(?:\.\d+)?", c[7])]
    table_cite("trk.s0.oracle", STAGE0, ln, {"reduction_pct": r[0], "ci_lo_pct": r[1], "ci_hi_pct": r[2]})

    # appearance / re-identification / pairwise comparison: single-point separability
    cite("trk.thr.auc", 0.80, N6DOC, "AUC(T 對 A) ≥ 0.80")
    cite("trk.thr.wp_ratio", 0.80, N6DOC, "錯人秒 ≤ 0.80 × Baseline")
    cite("trk.thr.follow_pp", 2.0, N6DOC, "≥ Baseline − 2.0 個百分點")
    cite("trk.thr.ece", 0.10, N6DOC, "ECE ≤ 0.10")
    cite("trk.thr.high_acc", 0.85, N6DOC, "`HIGH` 準確率 ≥ 0.85")
    cite("trk.asks", 632, N6DOC, "全部觸發：632 次詢問")
    for key, first in (("attr", "N6a"), ("reid", "N6b"), ("both", "N6a+N6b")):
        c, ln = row(N6DOC, first, after="## 11. 單點結果")
        table_cite(f"trk.single.{key}", N6DOC, ln, {"auc_vs_a": num(c[1]), "auc_vs_b": num(c[2]), "top1": num(c[5])})
    cite("trk.single.b1_shown_correct", 0.681, N6DOC, "Baseline 當下顯示正確 0.681")
    cite("trk.single.random_red", 0.553, N6DOC, "紅色選項中隨機的期望值 0.553")

    # closed loop
    arms = (("b1", "Baseline"), ("attr", "Baseline+N6a"), ("reid", "Baseline+N6b"), ("both", "Baseline+N6a+N6b"), ("pair", "Baseline+N5"),
            ("oracle", "參照：完美 oracle"))
    for key, first in arms:
        c, ln = row(N6DOC, first, after="## 12. 閉迴路結果")
        f = {"follow_rate_pct": num(c[1]), "wrong_person_s": num(c[2]), "wrong_camera_s": num(c[3]), "lost_s": num(c[4]),
             "blind_false_lock_s": num(c[5]), "same_color_s": num(c[6]), "dp_correct": num(c[7])}
        if key not in ("b1", "oracle"):
            rr = [_signed(x) for x in re.findall(r"[−-]?\d+(?:\.\d+)?", c[8])]
            f.update(reduction_pct=rr[0], ci_lo_pct=rr[1], ci_hi_pct=rr[2])
        table_cite(f"trk.closed.{key}", N6DOC, ln, f)
    cite("trk.closed.b1.wp_plus_fl_s", 247.4, N6DOC, "Baseline 247.4、`Baseline+N6b` 274.8、`Baseline+N6a+N6b` 286.4")
    cite("trk.closed.both.wp_plus_fl_s", 286.4, N6DOC, "Baseline 247.4、`Baseline+N6b` 274.8、`Baseline+N6a+N6b` 286.4")
    cite("trk.closed.pair.wp_plus_fl_s", 277.2, N6DOC, "`Baseline+N5` 277.2、oracle 101.2 s")

    # pairwise comparison and confidence
    c, ln = row(N6DOC, "ECE", after="### 13.1" if False else "## 13. N5 與判定")
    table_cite("trk.pair", N6DOC, ln, {"ece": num(c[1])})
    cite("trk.pair.high_acc", 0.886, N6DOC, "| `HIGH` | 1361／0.886／0.986 |")
    cite("trk.pair.high_n", 1361, N6DOC, "| `HIGH` | 1361／0.886／0.986 |")
    cite("trk.pair.neither_high_pct", 60.1, N6DOC, "60.1%（3,132 題）")
    # post-hoc description of the badge detector defect
    cite("trk.defect.badge_a_pct", 57.7, N6DOC, "57.7%（2510／4351）")
    cite("trk.defect.badge_t_pct", 9.9, N6DOC, "T 只有 9.9%（639／6478）")

    # parameters of the rule baseline
    cite("trk.relock.speed_p50", 0.6615, RELOCK, "p50 0.6615 m/s")
    cite("trk.relock.speed_p95", 2.4494, RELOCK, "p95 2.4494 m/s")
    cite("trk.relock.speed_n", 150, RELOCK, "Projected speed has N=150")
    cite("trk.gate.class_default_m", 3.0, "src/amidst/live_mode/tracker.py", "gate_m: float = 3.0")


# ---------------------------------------------------------------- evidence index, hardware, scoring
def build_evidence():
    E = []

    def e(exp, path_rel, kind, sha, count_size, rebuild, src, frag):
        ln = find(src, frag)
        E.append({"experiment": exp, "local_path": path_rel, "kind": kind, "sha256": sha, "count_size": count_size,
                  "rebuildable": rebuild, "source_path": src, "source_line": ln})

    # Local state after the 2026-11-30 cleanup (D448): a row may only say "deleted" when the folder is on that record.
    for folder in ("e3-652-20261122", "e3-reappearances-20261122", "e6-run-20261127", "e8-offline-b-20261128",
                   "e8-run-20261128-r1-codex", "neon-datapack-20261126"):
        find(DELREC, f"`{folder}`")
    catalog_sha = "930e85fec4362315d11cea86886f9d84ce6a5b0cee10dc3e7802c6db4b99c50d"
    catalog_copy = "configs/evaluation/e3_live_cases_v1.json"
    if hashlib.sha256((ROOT / catalog_copy).read_bytes()).hexdigest() != catalog_sha:
        raise SystemExit(f"SOURCE MISMATCH: {catalog_copy!r} is no longer the deleted E3 catalog input")

    e("E3", "local/evidence/f4-658-20261122/MANIFEST.sha256", "MANIFEST",  # local-ref-ignore (SHA-256 on the next line)
      "86899282f5e1d14a17a998c933d8f1407cc165042e0997b0d5ca414b66bc13a5", "407 files, 51 MB",
      "否（模型答案每次不同）", F4, "86899282f5e1d14a17a998c933d8f1407cc165042e0997b0d5ca414b66bc13a5")
    e("E3", "local/evidence/f4-658-20261122/report-v2.json", "file",  # local-ref-ignore (SHA-256 on the next line)
      "3adb4fc738bdc3c984f5d3608cc85fb3bf720a5c719b3d1951e9d999d55e9be4", "",
      "檔案仍在；原評分指令要讀已刪除（D448）的 E3 案例資料夾（凍結偵測索引與紀錄、須符合原雜湊的 GT），目前無法照原指令重算", F4,
      "3adb4fc738bdc3c984f5d3608cc85fb3bf720a5c719b3d1951e9d999d55e9be4")
    e("E3", "local/evidence/e3-652-20261122/inputs/e3_live_cases_v1.json", "file",  # local-ref-ignore (SHA-256 on the next line)
      catalog_sha, "", f"已刪除（D448）；同內容檔在 {catalog_copy}", F4,
      "930e85fec4362315d11cea86886f9d84ce6a5b0cee10dc3e7802c6db4b99c50d")
    e("E3", "local/evidence/e3-reappearances-20261122/MANIFEST.json", "MANIFEST",  # local-ref-ignore (SHA-256 on the next line)
      "5eac93379533485e754f29ebf54f409e7992bd551db822ab6aeea2022aa78517", "",
      "已刪除（D448），原檔無法重建；E3 GT 另有重建檔（非原檔，見下一列）", F4,
      "5eac93379533485e754f29ebf54f409e7992bd551db822ab6aeea2022aa78517")
    e("E3", "local/evidence/e3-gt-rebuilt-20261130/MANIFEST.json", "MANIFEST（E3 GT 重建檔，非原檔）",  # local-ref-ignore (SHA-256 on the next line)
      "95ae62491f105a29e3f0858e6a06c1d32df1b673a4b23121f92fb3309b7db70e", "19 files, 4,561,284 B",
      "可用 scripts/evaluation/e3_gt_rebuild.mjs 重新產生（MANIFEST 記 commit 等環境資訊，改變時其雜湊不同）", STAGE0,
      "95ae62491f105a29e3f0858e6a06c1d32df1b673a4b23121f92fb3309b7db70e")
    e("E5", "local/evidence/e5-20261123/MANIFEST.sha256", "MANIFEST",  # local-ref-ignore (SHA-256 on the next line)
      "f2afea147029affad9bcf5718b94eab29ee16163e9fc6938b6e0ffeecd2a5f3e", "53 lines", "否（重跑要付費）", E5,
      "f2afea147029affad9bcf5718b94eab29ee16163e9fc6938b6e0ffeecd2a5f3e")
    e("E5", "local/evidence/e5-aol-20261124/MANIFEST.sha256", "MANIFEST",  # local-ref-ignore (SHA-256 on the next line)
      "5b389e3bb5733e5ad2277fee5586ca3505758d1c85093b64981792a2cb6e5fe8", "21 lines", "否（重跑要付費）", E5,
      "5b389e3bb5733e5ad2277fee5586ca3505758d1c85093b64981792a2cb6e5fe8")
    e("E5", "local/evidence/e6-run-20261127/aol_zero_latency_rescore.json", "file",  # local-ref-ignore (SHA-256 on the next line)
      "4401daaaaf9bf93377365a4e2bfb020206456b1a20a33d73cf644741c4a94e04", "",
      "已刪除（D448）；原指令要讀的資料包 neon-datapack-20261126（含 AOL.k1.json、凍結偵測與釘選 GT）也已刪除，目前無法重建", RUN732,
      "4401daaaaf9bf93377365a4e2bfb020206456b1a20a33d73cf644741c4a94e04")
    e("E6", "local/evidence/cx-e6-717-20261124/MANIFEST", "MANIFEST",  # local-ref-ignore (SHA-256 on the next line)
      "c584905a14b9f1c9684d0068e0f8d068ce984a92113648377409a0b7eba4926f", "39 files, 28,089,295 bytes",
      "本機找不到（不在 D448 刪除清單，移除時間 UNKNOWN）；重製要讀的 E3 資料夾已刪除，目前無法重建", E6ANS, "c584905a14b9f1c9684d0068e0f8d068ce984a92113648377409a0b7eba4926f")
    e("E6", "local/evidence/e6-formal-20261127/MANIFEST.sha256", "MANIFEST",  # local-ref-ignore (SHA-256 on the next line)
      "e929713224851394bca1adaea0008eb0076169f9b8265528a79131c3eda44efc", "118 MB, 14 901 files", "否（重錄屬偏離）",
      E6REC, "e929713224851394bca1adaea0008eb0076169f9b8265528a79131c3eda44efc")
    e("E6", "local/evidence/e6-formal-run-20261127/verdict/MANIFEST.sha256", "MANIFEST",  # local-ref-ignore (SHA-256 on the next line)
      "f99d5de0c4e68c93c3056185bbd197d588fdeec1169fe2c8e99e98cf6acc8028", "", "否", E6REC,
      "f99d5de0c4e68c93c3056185bbd197d588fdeec1169fe2c8e99e98cf6acc8028")
    e("E6", "local/evidence/e6-formal-run-20261127/arms/MANIFEST.sha256", "MANIFEST",  # local-ref-ignore (SHA-256 on the next line)
      "a68f3b41ddc903724463ab4ce188aeac6020c48846c663feab78afc7177e2772", "", "否", E6REC,
      "a68f3b41ddc903724463ab4ce188aeac6020c48846c663feab78afc7177e2772")
    e("E6", "local/evidence/e6-batch3-freeze-20261127/BATCH3_FREEZE.json", "file",  # local-ref-ignore (SHA-256 on the next line)
      "2ecdeb61f45793ac6eaea18111a3bcd707077d71837b62c9dd0908c2fd9795db", "", "否", E6REC,
      "2ecdeb61f45793ac6eaea18111a3bcd707077d71837b62c9dd0908c2fd9795db")
    e("E7", "local/evidence/e7-run-pertick-20261127/e7-outputs-pertick/e7-run-20261127/e7_raw_comparisons.json",  # local-ref-ignore (SHA-256 on the next line)
      "file", "2e23f37a3d879c7c4962c56051c70a6e3300bdf9993de469bc1cdd6ea798b3cb", "", "否（GPU 答案非逐位元相同）",
      E7, "2e23f37a3d879c7c4962c56051c70a6e3300bdf9993de469bc1cdd6ea798b3cb")
    e("E7", "local/evidence/e8-offline-b-20261128/e8_w2_offline_baselines.json", "file",  # local-ref-ignore (SHA-256 on the next line)
      "7cd069bcf065da71c2e72fcfe580a9caa7c6243c68932fd7a82979aa76a79878", "",
      "已刪除（D448）；腳本要讀的 E3 資料夾也已刪除，目前無法重建", E7,
      "7cd069bcf065da71c2e72fcfe580a9caa7c6243c68932fd7a82979aa76a79878")
    e("E8", "$AMIDST_ARTIFACTS/e8-run-20261128-r1/MANIFEST", "MANIFEST",  # local-ref-ignore (SHA-256 on the next line)
      "fc0045b54d7cde96884588328119edd73cab1c0b9815d39191696c0a9bc239cb", "76 files, 21,496,299 B",
      "否（GPU 推論不保證逐位元重建；2026-11-30 本機找不到原匯出）", E8R, "fc0045b54d7cde96884588328119edd73cab1c0b9815d39191696c0a9bc239cb")
    e("E8", "local/evidence/e8-pack-20261128/pack/MANIFEST.sha256", "MANIFEST",  # local-ref-ignore (SHA-256 on the next line)
      "e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be", "2,873 files, 85,483,067 B",
      "檔案仍在；照原指令從來源重建要讀已刪除的 E3 資料夾（D448），目前無法重建", E8R, "e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be")
    e("E8", "local/evidence/e8-run-20261128-r1-codex/score/E8_RESULTS_20261128.json", "file",  # local-ref-ignore (SHA-256 on the next line)
      "5111298bd48c33cc67f88810fc86fb4b84176c549f602eab523a359e9716f55e", "191,187 B",
      "已刪除（D448）；重評要讀的 E8 r1 原匯出本機找不到、E3 GT 原檔已刪除，目前無法重評", E8R,
      "5111298bd48c33cc67f88810fc86fb4b84176c549f602eab523a359e9716f55e")
    return E


HARDWARE = {
    "detector": {"model": "RT-DETR（R18，letterbox），不另做 NMS", "weights_sha256_prefix": "3ba8b5c9…66f0",
                 "source": f"{PSPEC}:{{line_weights}}", "runtime": "torch 2.6.0、torchvision 0.21.0（新劇本偵測，Mac MPS）",
                 "runtime_source": f"{RUN732}:{{line_torch}}"},
    "frames": {"resolution": "320×180", "rate": "5 Hz（tick 200 ms）", "cameras": 8, "source": f"{E3CASES}:{{line_fps}}"},
    "scorer": {"file": "src/amidst/evaluation/e3_scoring.py",
               "sha256": "acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08"},
    "experiments": {
        "E3": {"platform": "Mac（推論與評分）", "model": "gpt-6.1-terra（OpenAI Responses API，經 ApiGuard）"},
        "E5": {"platform": "Mac", "model": "gpt-6.1-terra", "poll": "2.0 s"},
        "E6": {"platform": "Mac（偵測用 MPS）", "model": "gpt-6.1-terra"},
        "E7": {"platform": "Colab（Python 3.13，NVIDIA L4）＋Mac 重播評分",
               "models": ["convaiinnovations/laya @246177e5（laya_text、laya_typed）", "Qwen/Qwen2.5-VL-3B-Instruct"]},
        "E8": {"platform": "Colab NVIDIA L4、bf16，notebook 2026-11-28-e8-r4，推論程式 pin 62981f08；評分在 Mac",
               "models": ["laya_text、laya_typed（convaiinnovations/laya）", "Qwen2.5-VL-3B", "Qwen2.5-VL-7B"]},
        "E8_VEGA": {"platform": "Colab NVIDIA L4，同程序 RT-DETR＋Vega；評分在 Mac",
                    "models": ["Laya Vega 預設 0.8B reader nandakishorm/vega-U（vegaml[vision]==0.20.1）"]},
    },
}


def build_hardware():
    hw = json.loads(json.dumps(HARDWARE))
    hw["detector"]["source"] = f"{PSPEC}:{find(PSPEC, '3ba8b5c9…66f0')}"
    hw["detector"]["runtime_source"] = f"{RUN732}:{find(RUN732, 'torch 2.6.0、torchvision 0.21.0')}"
    hw["frames"]["source"] = f"{E3CASES}:{find(E3CASES, '320x180 RGB, 5 Hz')}"
    hw["experiments"]["E7"]["source"] = f"{E7SPEC}:{find(E7SPEC, 'Python 3.13, L4')}"
    hw["experiments"]["E8"]["source"] = f"{E8R}:{find(E8R, '執行紀錄是 NVIDIA L4、bf16')}"
    hw["experiments"]["E3"]["source"] = f"{F4}:{find(F4, '## 9. 花費（ApiGuard，`gpt-6.1-terra`）')}"
    hw["experiments"]["E6"]["source"] = f"{E6REC}:{find(E6REC, '| 模型 | `gpt-6.1-terra`')}"
    if vega_complete():
        run = jget(VEGA_RESULT, "/final_run")
        hw["experiments"]["E8_VEGA"].update(
            source=f"{VEGADOC}:{find(VEGADOC, '套件固定 `vegaml[vision]==0.20.1`')}",
            hardware=jget(VEGA_RESULT, f"/{run}/latency/hardware"),
            notebook=jget(VEGA_RESULT, f"/{run}/source/notebook"),
            inference_commit=jget(VEGA_RESULT, f"/{run}/source/git_commit"),
            pack_manifest_sha256=jget(VEGA_RESULT, f"/{run}/source/pack_manifest_sha256"),
            hardware_source=f"{VEGA_RESULT}:/{run}/latency/hardware")
        if "e8b" in json.loads((ROOT / VEGA_RESULT).read_text(encoding="utf-8")):
            oai, qwen = "/e8b/groups/OAI", "/e8b/groups/QWEN7B"
            hw["experiments"]["E8B_OAI"] = {
                "platform": jget(VEGA_RESULT, f"{oai}/backend"), "models": [jget(VEGA_RESULT, f"{oai}/model")],
                "inference_commit": jget(VEGA_RESULT, f"{oai}/source/git_commit"),
                "pack_manifest_sha256": jget(VEGA_RESULT, f"{oai}/source/pack_manifest_sha256"),
                "source": f"{VEGA_RESULT}:{oai}"}
            hw["experiments"]["E8B_QWEN7B"] = {
                "platform": jget(VEGA_RESULT, f"{qwen}/backend"), "models": [jget(VEGA_RESULT, f"{qwen}/model")],
                "hardware": jget(VEGA_RESULT, f"{qwen}/source/hardware"),
                "inference_commit": jget(VEGA_RESULT, f"{qwen}/source/run_git_commit"),
                "pack_manifest_sha256": jget(VEGA_RESULT, f"{qwen}/source/pack_manifest_sha256"),
                "source": f"{VEGA_RESULT}:{qwen}"}
    return hw


SCORING = {
    "unit_of_time": "tick = 200 ms；秒數 = tick 數 × 0.2",
    "box_criterion": {"primary": "框中心在 GT 身體框內，或 IoU ≥ 0.3", "iou": "IoU ≥ 0.3（穩健性）"},
    "tick_classes": {
        "CORRECT": "顯示的鏡頭看得到目標，框命中（跟對）；只保留鏡頭時該鏡頭此刻或 ±0.6 s 內看得到目標；即時模式位置估計在目標 1.5 m 內",
        "WRONG_PERSON": "顯示的鏡頭看得到目標，框沒有命中目標（不一定在別人身上）；即時模式位置估計在別人 1.5 m 內",
        "WRONG_CAMERA": "顯示的鏡頭看不到目標，別台看得到",
        "LOST": "目標可見，卻沒有顯示",
        "FALSE_LOCK": "目標在所有鏡頭都不可見，系統仍顯示（誤報，計入鎖定錯誤率與誤報率的分子）",
        "MISLOCALIZED": "鏡頭對、框中心在目標上但 IoU < 0.3（只在 IoU 準則），或即時模式位置估計不在目標與別人 1.5 m 內；主準則下只有後者",
        "BLIND_OK": "目標在所有鏡頭都不可見，系統沒有顯示（分母外，不算錯）",
        "BLIND_HOLD": "目標在所有鏡頭都不可見，系統因偵測閃斷只保留鏡頭、沒有框，且該鏡頭 ±0.6 s 內看得到目標（分母外，不算錯；否則為 FALSE_LOCK）",
        "GT_UNKNOWN": "顯示了框、顯示的鏡頭看得到目標，但缺正解身體框，無法評分（另計，分母外）",
    },
    "denominator": "GT 可見 tick＝目標至少在一台鏡頭可見的 tick＝CORRECT＋MISLOCALIZED＋WRONG_PERSON＋WRONG_CAMERA＋LOST；"
                   "盲區（所有鏡頭都不可見）與 GT_UNKNOWN 不計入；多段合併以可見 tick 加權",
    "metrics": {
        "all_wrong_lock_pct": "鎖定錯誤率＝（可見時選錯人或選錯鏡頭的格數＋誤報格數）÷ 全部可評分格數，以百分比表示",
        "blind_false_lock_pct": "誤報率＝誤報格數 ÷ 目標不可見格數，以百分比表示",
        "follow_rate": "召回率＝CORRECT tick ÷ GT 可見 tick；100% 表示目標在任一鏡頭可見的每一刻，系統都在一台看得到目標的鏡頭上框對它",
        "wrong_person_s": "錯人秒＝WRONG_PERSON＋WRONG_CAMERA（主指標）；wrong_camera_s 為其中錯鏡頭部分",
        "lost_s": "目標可見但沒有顯示的秒數，計入召回率分母",
        "same_color_s": "同色混淆秒＝同鏡頭錯人（WRONG_PERSON）中框落在與目標同色系角色上的秒數，不含錯鏡頭",
        "blind_false_lock_s": "目標哪裡都不可見時仍顯示的秒數",
        "dp_correct": "決策點評估窗內至少一個 CORRECT tick，且沒有錯人或錯鏡頭 tick；Agent 組 K=3 取多數決",
        "top1_top3": "失聯決策點的下一台鏡頭排序前 k 名是否含目標下一次出現的鏡頭",
        "single_point_correct": "資訊分級實驗第一部分：凍結快照下單次回答的正確數，3 種選項順序多數決",
    },
    "verdicts": {"SUPPORTED": "成立", "NOT_SUPPORTED": "不成立", "INCONCLUSIVE": "無法判斷（不等於無差異）",
                 "EXPLORATORY": "探索性"},
    "source": f"{E3PRE}#4. 評分器",
}


VEGA_PLACEHOLDER = {
    "schema": "report.e8_vega_results.v1",
    "status": "PENDING",
    "note": "視覺輪巡實驗結果待交付；欄位為預定結構，數值留空。結果產生後由實驗負責人覆寫本檔（status 改為 COMPLETE）。",
    "design_source": VEGADOC,
    "segments": ["E3-C2", "E3-C1", "E6-S03"],
    "sampling": "1 Hz，129 次連續判斷＋E3-C2 第 78 tick 診斷 1 次",
    "groups": {g: {"follow_rate": None, "wrong_person_s": None, "wrong_camera_s": None, "lost_s": None,
                   "blind_false_lock_s": None} for g in ("B1_same_time", "B1_5Hz", "VEGA")},
    "latency": {"end_to_end_warm_p50_s": None, "end_to_end_warm_p95_s": None, "cold_start_s": None,
                "expired_rate": None, "hardware": None},
    "expand_to_28": None,
}


# ---------------------------------------------------------------- write
def to_csv(rows: list[dict], cols: list[str] | None = None) -> str:
    cols = cols or list(rows[0].keys())
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, "") for k in cols})
    return buf.getvalue()


def build() -> dict[str, str]:
    SOURCES.clear()
    build_groups()
    segs = build_segments()
    single = build_single_point()
    hyps = build_hypotheses()
    e6c = build_e6_components()
    lat = build_latency()
    costs = build_costs()
    build_misc()
    build_tracking()
    ev = build_evidence()
    vega_cases = build_vega(hyps, lat, ev, costs)
    files = {
        "group_results.csv": to_csv(GROUPS, GROUP_COLS),
        "hard_scenario_per_segment.csv": to_csv(segs, SEG_COLS),
        "e8_single_point.csv": to_csv(single),
        "hypotheses.csv": to_csv(hyps, HYP_COLS),
        "e6_components.csv": to_csv(e6c, ["hypothesis", "comparison", "component", "estimate", "p_flip", "ci_97_5", "source_path", "source_line", "ci_source_line"]),
        "latency.csv": to_csv(lat),
        "costs.csv": to_csv(costs),
        "evidence_index.csv": to_csv(ev),
        "e8_vega_per_case.csv": to_csv(vega_cases, VEGA_CASE_COLS),
        "number_sources.csv": to_csv(SOURCES, ["key", "value", "path", "line", "evidence", "note"]),
        "hardware_versions.json": json.dumps(build_hardware(), ensure_ascii=False, indent=2) + "\n",
        "scoring_definitions.json": json.dumps(SCORING, ensure_ascii=False, indent=2) + "\n",
    }
    values = {s["key"]: {"value": s["value"], "source": f"{s['path']}:{s['line']}"} for s in SOURCES}
    files["datapack.json"] = json.dumps({"schema": "report.datapack.v1", "values": values}, ensure_ascii=False,
                                        indent=1) + "\n"
    return files


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail if committed files differ from a fresh build")
    a = ap.parse_args(argv)
    files = build()
    bad = []
    for name, text in files.items():
        p = OUT / name
        if a.check:
            if not p.exists() or p.read_text(encoding="utf-8") != text:
                bad.append(name)
        else:
            p.write_text(text, encoding="utf-8")
    vega = OUT / "e8_vega_results.json"
    if not a.check and not vega.exists():
        vega.write_text(json.dumps(VEGA_PLACEHOLDER, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if bad:
        print("STALE:", ", ".join(bad), file=sys.stderr)
        return 1
    print(f"{'checked' if a.check else 'wrote'} {len(files)} files; {len(SOURCES)} sourced numbers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
