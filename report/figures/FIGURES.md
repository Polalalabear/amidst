# Report Figures Catalog (`report/figures/FIGURES.md`)

> **Shared Asset Policy (#734 / #730 / #779 / #659):** Every figure in `report/figures/` is shared across the slide deck (`report/slides/`), the A0 portrait poster (`report/poster/poster_a0.html`), and paper finalization (#659 / #719).
> **Figure & narrative number provenance:** Figures (`report/figures/fig*.svg`, `fig*.png`) are generated strictly by `report/figures/build_figures.py` from `unified_analysis_v1` JSON (`report/figures/e6_formal_input.json` for formal figures; `sample_placeholder_input.json` retained for CI skeleton compatibility) with no hand-copied numbers, without recalculating raw experiment metrics or modifying `scripts/evaluation/`. Narrative numbers in `report/poster/poster_a0.html` and `report/slides/slides/amidst-q1q5/index.tsx` are sourced strictly from `docs/operations/E5_REPORT_20261123.md` (SHA-256 `4833adb7...28eb`), `docs/evaluation/E6_EXECUTION_RECORD_V1.md` Part 2 (`#754 @ 54df53d8`, SHA-256 `d995bad3...cb7a`), and `#767` comment `7224614486` (`claude_coord_recheck_20261128.json`, SHA-256 `00dd4f31...7000`).

## Mandatory Caveats

- **Identity status:** `UNCONFIRMED` across all figures and evaluations (visual appearance matching only).
- **E3 & E5 verdicts (preserved unchanged):**
  - E3 (attached integration): **不成立 (not supported)**.
  - E5 (`AO` offline K=3 / `AO-L` simlive K=1 vs `B1` rule): **H8a 不成立 (not supported)**, **H8b 不成立 (not supported)**, **H8c 無法判斷 (inconclusive)**, **H8d (AO-L, K=1) 不成立 (not supported)**.
- **E6 status:** **`AVAILABLE` (FORMAL, M=12, N_dp=48, `#754 @ 54df53d8`)**.
  - P1 (`DEANCHOR − AO_ORIG`): **`INCONCLUSIVE`**（「無法判斷」不等於「無差異」）。
  - P2 (`DEANCHOR_HIST_SUM − B1`；差值＝Agent 組 − B1，+WP/+BlindFL 為較差、−Follow/−DP 為較差，B1 較好): **`NOT_SUPPORTED`**（**改良後未證實優於現有規則**）。
  - D406 敏感度分析（**偏離 X10**，含 `AO_ORIG（敏感度，偏離 X10）`）：P1/P2 判定不變。
  - 探索性消融（`NO_IMAGE`, `NO_SPATIAL`）不進 Holm；`SIMLIVE_K1` 未執行（D403）。
  - `TRUE_DEPARTURE`：**樣本中無此分層，不報數字（X2）**（R0 `:44`, R3 `:160`, R8 `:208`, R9 `:233`）。
  - 未執行／未計算（與 X2 分開）：`single_dp_acc` **未執行（X12，#765）**（來源 R3 `:142–146`, R8 `:218`，不得報告為 `n=0`）；S3／S4 **未計算（X13，#765，P1/P2 不受影響）**（來源 R1.2 `:117–118`, R8 `:219`）。
  - 費用並列（R7 `:183–198`, R9 `:241`）：`ApiGuard 估計：E6 新增 USD 32.57（累計 70.74）`；`平台對帳：累計 USD 48.22（D413，取代估計；剩餘 41.78）`（`local/evidence/api-usage/RECONCILIATION_20261127.json` SHA `3035e4be…a8759`）；E6 單獨平台費用 **`UNKNOWN`**。
- **E7 status:** **`AVAILABLE (D416 / #767)`**（16 segments, 825.6 s visible, `e3_scoring.py` `acacce39…7d08`）。結論固定措辭：**這個題目設計下，本機模型輸給規則**；D416 決議 LIVE demo 只用規則 B1。
- **E8 status:** **`PLACEHOLDER` (awaiting `#780`)** — Qwen-VL / Diffusion VLM slots remain `PLACEHOLDER`.
- **Hardware caveat:** E7 local models run on Colab Pro cloud GPUs as an exploratory benchmark; **Colab Pro GPU latency != local demo latency**. Windows RTX 3060 is smoke-test only.
- **Frozen datapack MANIFEST SHA-256:** `4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98`

## Data Sources

| Source ID | Path | SHA-256 | Status |
|---|---|---|---|
| `e5_report_md` | `docs/operations/E5_REPORT_20261123.md` (main `10a1384c`) | `4833adb7f608973194f24da9e54ea20742f3b6be31c208cf8bec024c638828eb` | `LOADED` (frozen) |
| `e5_aol_report_json` | `local/evidence/e5-aol-20261124/report.json` (LOCAL) | `edf988df08ac48c421086fa1c37394b285a4c34335e2aa23c0091a0e5439f3ad` | `LOADED` (frozen) |
| `e6_execution_record_md` | `docs/evaluation/E6_EXECUTION_RECORD_V1.md` Part 2 (`#754 @ 54df53d8`) | `d995bad3e9310bba0bd7fde977ed5e0d28257b8293dc6ce1e0c90cb4a470cb7a` | `LOADED` (`AVAILABLE`) |
| `e6_cost_reconciliation_json` | `local/evidence/api-usage/RECONCILIATION_20261127.json` (LOCAL, D413) | `3035e4bea6fbe01b241ad57c527d845cf7300c0b3bdce0d4adb8a3a2c30a8759` | `LOADED` |
| `e7_coord_recheck_json` | `local/evidence/e7-run-pertick-20261127/analysis/claude_coord_recheck_20261128.json` (LOCAL, `#767` comment `7224614486`, D416) | `00dd4f31cf3519e6103277a52233984771e010f32787d10ea7a18d766da67000` | `LOADED` (`AVAILABLE`) |
| `e6_formal_input` | `report/figures/e6_formal_input.json` | Recorded in `report/figures/manifest.json` | `ACTIVE FORMAL INPUT` |
| `sample_placeholder_input` | `report/figures/sample_placeholder_input.json` | Retained unchanged | `CI-SAFE SAMPLE` |
| `e8_pending` | E8 follow-up (`#780`) | `UNKNOWN` | `PLACEHOLDER (awaiting #780)` |

## Figure Inventory

| Figure ID | Files | Status | Data Source | Generation Command | Used In |
|---|---|---|---|---|---|
| **Fig 1** | `fig1_e3_e5_summary.svg`<br>`fig1_e3_e5_summary.png` | `AVAILABLE` (E5 frozen verdicts & core metrics) | `e5_report_md`, `e5_aol_report_json` via `e6_formal_input.json` | `python report/figures/build_figures.py --input report/figures/e6_formal_input.json --out-dir report/figures` | Slide 3, Poster §2, Paper Ch. 4 |
| **Fig 2** | `fig2_five_way_comparison.svg`<br>`fig2_five_way_comparison.png` | `AVAILABLE (B1/AO/AO-L/AO-L Zero-Latency approx/laya_text/laya_typed)` + `PLACEHOLDER` (Script Answer, E8 `#780` Qwen-VL) | `e6_formal_input.json` (`five_way_comparison`, `#737`, `#767` D416) | `python report/figures/build_figures.py --input report/figures/e6_formal_input.json --out-dir report/figures` | Slide 5, Poster §3, Paper Ch. 4 |
| **Fig 3** | `fig3_latency_breakdown.svg`<br>`fig3_latency_breakdown.png` | `AVAILABLE` (AO/AO-L p50/p95 & 52.7% EXPIRED frozen; AO-L zero-latency approximation `0.5741`, `+0.3260` from `#737 @ 2201f978`; E8 r1 `laya_typed@L2` p50 `41 ms` / p95 `44 ms` & `Qwen 7B@L3` p50 `1057 ms` / p95 `1201 ms`, exploratory) | `e6_formal_input.json` (`latency_breakdown`) | `python report/figures/build_figures.py --input report/figures/e6_formal_input.json --out-dir report/figures` | Slide 4, Poster §2, Paper Ch. 4 |
| **Fig 4–7 (E8, optional)** | `fig4_e8_information_ladder`, `fig5_e8_position_bias`, `fig6_e8_part2_errors`, `fig7_e8_early_switch` (`.svg`/`.png`) | `EXPLORATORY (E8 r1, #804 @ f29d5bc2)` — drawn when `e8` section is present; independent recheck `#782` pending; laya B/C replay pending | `unified_analysis_v1` JSON `e8` section (`e8_score_run.py --unified` / `docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md`) | `python report/figures/build_figures.py --input report/figures/e6_formal_input.json --out-dir report/figures` | Report E8 section (exploratory) |
| **Fig 8** | `fig8_e6_formal_results.svg`<br>`fig8_e6_formal_results.png` | `AVAILABLE` (E6 formal `M=12, N_dp=48`: 4 primary arms + 2 exploratory ablations, P1 `INCONCLUSIVE`, P2 `NOT_SUPPORTED`) | `e6_formal_input.json` (`e6_formal_summary` from `E6_EXECUTION_RECORD_V1.md` Part 2, R3 `:140–159`, R1.1 `:83–105`, R1.2 `:120–122`) | `python report/figures/build_figures.py --input report/figures/e6_formal_input.json --out-dir report/figures` | Slide 6, Poster §4 (key analysis), Paper Ch. 4 |

## Regenerating Figures

```bash
python report/figures/build_figures.py \
  --input report/figures/e6_formal_input.json \
  --out-dir report/figures
```

`report/figures/manifest.json` is automatically updated with the exact input SHA-256 and output figure SHA-256 hashes (Fig 1–4, 8 files).
