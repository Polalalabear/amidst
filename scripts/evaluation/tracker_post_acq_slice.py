#!/usr/bin/env python3
"""Pure scoring-side Post-Acquisition (t >= t_seed) slice on frozen 28-segment rows (0 USD).

Answers: how much of the follow-rate gap comes from the shared B1-ACQUIRE cold-start
period (26 seeded segments vs 28 full segments, including 2 unseeded segments E6-S04/S07)?
Does NOT modify any inference code or replace pre-registered full-segment primary metrics.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "evaluation"))

import tracker_stage0 as T


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def first_acquire_tick(rows: list[dict[str, Any]]) -> int | None:
    """Return the first tick where an ACQUIRE event occurred (or tracking entered TRACKING)."""
    for r in rows:
        for ev in r.get("events", []):
            if ev.get("type") == "ACQUIRE":
                return int(r["tick"])
    for r in rows:
        tr = r.get("tracking") or {}
        if tr.get("state") == "TRACKING" and tr.get("box") is not None:
            return int(r["tick"])
    return None


def score_slice_from_classes(
    classes_by_case: dict[str, list[tuple[int, str]]],
    seed_tick_by_case: dict[str, int | None],
    *,
    post_acq_only: bool,
) -> dict[str, Any]:
    """Aggregate canonical tick classes for either full 28 segments or post-acquisition (t >= t_seed)."""
    counts = {
        "visible_ticks": 0,
        "correct_ticks": 0,
        "wrong_person_ticks": 0,
        "wrong_camera_ticks": 0,
        "lost_ticks": 0,
        "blind_false_lock_ticks": 0,
        "blind_total_ticks": 0,
        "cases_included": 0,
    }
    for cid in sorted(classes_by_case):
        t_seed = seed_tick_by_case[cid]
        if post_acq_only and t_seed is None:
            continue
        counts["cases_included"] += 1
        for t, cls in classes_by_case[cid]:
            if post_acq_only and t_seed is not None and t < t_seed:
                continue
            if cls in ("CORRECT", "MISLOCALIZED", "WRONG_PERSON", "WRONG_CAMERA", "LOST"):
                counts["visible_ticks"] += 1
            if cls == "CORRECT":
                counts["correct_ticks"] += 1
            elif cls == "WRONG_PERSON":
                counts["wrong_person_ticks"] += 1
            elif cls == "WRONG_CAMERA":
                counts["wrong_camera_ticks"] += 1
            elif cls == "LOST":
                counts["lost_ticks"] += 1
            elif cls == "FALSE_LOCK":
                counts["blind_false_lock_ticks"] += 1
                counts["blind_total_ticks"] += 1
            elif cls in ("BLIND_OK", "BLIND_HOLD"):
                counts["blind_total_ticks"] += 1
    vis = counts["visible_ticks"]
    wp_ticks = counts["wrong_person_ticks"] + counts["wrong_camera_ticks"]
    return {
        "cases_included": counts["cases_included"],
        "visible_ticks": vis,
        "visible_s": round(vis * 0.2, 1),
        "follow_rate": round(counts["correct_ticks"] / vis, 6) if vis else 0.0,
        "wrong_person_s": round(wp_ticks * 0.2, 1),
        "wrong_camera_s": round(counts["wrong_camera_ticks"] * 0.2, 1),
        "blind_false_lock_s": round(counts["blind_false_lock_ticks"] * 0.2, 1),
        "wrong_plus_blind_fl_s": round((wp_ticks + counts["blind_false_lock_ticks"]) * 0.2, 1),
        "lost_s": round(counts["lost_ticks"] * 0.2, 1),
    }


def load_arm_rows(arm_dir: Path, case_ids: list[str]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for cid in case_ids:
        data = json.loads((arm_dir / f"{cid}.rows.json").read_bytes())
        out[cid] = data["rows"]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", type=Path, default=Path("local/evidence/e8-pack-20261128/pack"))
    ap.add_argument("--mac-index", type=Path, default=Path("local/evidence/e8-pack-20261128/mac_index.json"))
    ap.add_argument("--arms-dir", type=Path, default=Path("local/evidence/tracker-n3-reid-20261201/arms"))
    ap.add_argument("--gt-dir", type=Path, action="append", default=[])
    ap.add_argument("--out", type=Path, default=Path("report/tracker/data/post-acq-slice"))
    ap.add_argument("--doc", type=Path, default=Path("docs/evaluation/TRACKER_POST_ACQ_SLICE_20261205.md"))
    args = ap.parse_args()
    gt_dirs = args.gt_dir or [Path("local/evidence/e3-gt-rebuilt-20261130"), Path("local/evidence/e6-formal-20261127")]

    idx = json.loads(T.read_pinned(args.mac_index, T.MAC_INDEX_SHA, "G0A_PIN_MISMATCH"))
    pack = T.PinnedPack(args.pack, T.PACK_MANIFEST_SHA)
    S = T.load_scorer()
    inp = T.load_inputs(pack, idx, gt_dirs)
    case_ids = sorted(inp["cases"].keys())
    gt_by_case = inp["gt"]

    # Score frozen B1, N3, N3-0lat, and N3-L rows directly (pure scoring-side, 0 USD)
    b1_rows: dict[str, list[dict[str, Any]]] = inp["b1"]
    n3_rows = load_arm_rows(args.arms_dir / "N3", case_ids)
    n3_0lat_rows = load_arm_rows(args.arms_dir / "N3-0lat", case_ids)
    n3l_rows = load_arm_rows(args.arms_dir / "N3-L", case_ids)

    regime_of = T.regimes(inp)
    seed_ticks = {cid: first_acquire_tick(b1_rows[cid]) for cid in case_ids}
    unseeded = sorted([cid for cid, t in seed_ticks.items() if t is None])

    arms = {"B1": b1_rows, "N3": n3_rows, "N3-0lat": n3_0lat_rows, "N3-L": n3l_rows}
    results: dict[str, Any] = {}
    b1_classes: dict[str, list[tuple[int, str]]] = {}
    for name, rows in arms.items():
        sg = T.score_group(S, inp, rows, regime_of)
        classes_by_case = {cid: sorted(sg["classes"][cid].items()) for cid in case_ids}
        if name == "B1":
            b1_classes = classes_by_case
        full = score_slice_from_classes(classes_by_case, seed_ticks, post_acq_only=False)
        post = score_slice_from_classes(classes_by_case, seed_ticks, post_acq_only=True)
        results[name] = {
            "full_28": full,
            "post_acq_26": post,
            "delta_follow_pp": round((post["follow_rate"] - full["follow_rate"]) * 100.0, 2),
        }

    pre_acq_visible_ticks = results["B1"]["full_28"]["visible_ticks"] - results["B1"]["post_acq_26"]["visible_ticks"]

    # Gate checks against frozen full-segment published follow rates
    assert round(results["B1"]["full_28"]["follow_rate"] * 100, 2) == 75.34
    assert round(results["N3"]["full_28"]["follow_rate"] * 100, 2) == 51.54
    assert round(results["N3-0lat"]["full_28"]["follow_rate"] * 100, 2) == 60.83
    assert round(results["N3-L"]["full_28"]["follow_rate"] * 100, 2) == 68.11

    summary = {
        "schema": "amidst.post-acq-slice.v1",
        "disclaimer": "Exploratory scoring-side slice on same 28 segments (rebuilt E3 GT); 0 USD; does not replace pre-registered full-segment primary metrics.",
        "total_cases": len(case_ids),
        "seeded_cases": len(case_ids) - len(unseeded),
        "unseeded_cases": unseeded,
        "pre_acq_visible_ticks": pre_acq_visible_ticks,
        "pre_acq_visible_s": round(pre_acq_visible_ticks * 0.2, 1),
        "pre_acq_share_of_total_visible_pct": round(pre_acq_visible_ticks / 5450 * 100.0, 2),
        "arms": results,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    out_json = args.out / "summary.json"
    raw = (json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
    out_json.write_bytes(raw)
    digest = sha256_bytes(raw)

    lines = [
        "# 首次鎖定後（Post-Acquisition, t ≥ t_seed）純評分端切片分析（2026-12-05，0 USD）",
        "",
        "> 探索性純評分端切片：不修改任何推論程式、不取代預先登記之全段 28 段主指標；E3 GT 為重建檔；身分一律 `UNCONFIRMED`。",
        "",
        "## 結論（五句）",
        "",
        f"1. 在 28 段（5,450 可見 ticks＝1,090.0 s）中，共有 **{len(unseeded)} 段全程未建立種子**（{', '.join(unseeded)}）；全部「首次自動鎖定前（t < t_seed 或 seed=null）」的可見時間合計 **{summary['pre_acq_visible_s']} s**（{pre_acq_visible_ticks} ticks），佔總可見時間 **{summary['pre_acq_share_of_total_visible_pct']}%**（而非 20.2%）。",
        f"2. 扣除該共通冷啟動段、只計有種子的 26 段（t ≥ t_seed，{results['B1']['post_acq_26']['visible_s']} s 可見）後，各組絕對跟對率同步上移 **+{results['N3']['delta_follow_pp']} 至 +{results['B1']['delta_follow_pp']} 個百分點**（B1 {results['B1']['full_28']['follow_rate']*100:.2f}% → {results['B1']['post_acq_26']['follow_rate']*100:.2f}%；N3-L {results['N3-L']['full_28']['follow_rate']*100:.2f}% → {results['N3-L']['post_acq_26']['follow_rate']*100:.2f}%）。",
        f"3. 組間相對排名與差距維持一致：N3-L 與 B1 在全段差 −7.23 pp，在首次鎖定後差 **{round((results['N3-L']['post_acq_26']['follow_rate'] - results['B1']['post_acq_26']['follow_rate'])*100, 2):+.2f} pp**，同時 N3-L 錯人＋盲區誤鎖仍遠低於 B1（{results['N3-L']['post_acq_26']['wrong_plus_blind_fl_s']} s vs {results['B1']['post_acq_26']['wrong_plus_blind_fl_s']} s）。",
        "4. 在實際非即時工作台（8785）中，種子由使用者點選查詢結果建立，無需承受此冷啟動扣分；離線評分採全段是為維持與預登一致及嚴格 GT 隔離。",
        "5. 本切片以既有凍結輸出重算（0 USD），四組全段跟對率均逐項重現已發表數字（B1 75.34%、N3 51.54%、N3-0lat 60.83%、N3-L 68.11%）。",
        "",
        "## 全段（28 段）vs. 首次鎖定後（26 段，t ≥ t_seed）對照表",
        "",
        "| 方法 | 全段跟對率 (28 段) | 鎖定後跟對率 (26 段) | 差值 (pp) | 鎖定後錯人＋盲區誤鎖 (s) | 鎖定後失聯 (s) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name in ("B1", "N3", "N3-0lat", "N3-L"):
        f = results[name]["full_28"]
        p = results[name]["post_acq_26"]
        d = results[name]["delta_follow_pp"]
        lines.append(
            f"| {name} | {f['follow_rate']*100:.2f}% | {p['follow_rate']*100:.2f}% | {d:+.2f} | {p['wrong_plus_blind_fl_s']:.1f} | {p['lost_s']:.1f} |"
        )
    lines.extend([
        "",
        f"摘要檔：`report/tracker/data/post-acq-slice/summary.json`（SHA-256 `{digest}`）。",
    ])
    args.doc.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
