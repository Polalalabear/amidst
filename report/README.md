# Amidst Q1–Q5 Research Report Package (`report/`)

> **Status:** Formal E6 + E7 D416 + E8 r1 (exploratory) report delivery package & shared figure pipeline (#734 / #730 / #779 / D422, linked to #659 paper finalization).
> **Reader-friendly guide (Traditional Chinese):** See [`report/README_讀者版.md`](README_讀者版.md).
> **Data status:**
> - **E3 / E5:** Frozen verdicts/metrics preserved unchanged (`docs/operations/E5_REPORT_20261123.md`, SHA-256 `4833adb7f608973194f24da9e54ea20742f3b6be31c208cf8bec024c638828eb`). AO-L Zero-Latency approximation (`0.5741`, `+0.3260`, `27/68` DP, `calibration_delta -0.0107`) from PR `#737 @ 2201f978`.
> - **E6:** **`AVAILABLE` (FORMAL, `M=12, N_dp=48`)** from `docs/evaluation/E6_EXECUTION_RECORD_V1.md` Part 2 (`#754 @ 54df53d8`, SHA-256 `d995bad3e9310bba0bd7fde977ed5e0d28257b8293dc6ce1e0c90cb4a470cb7a`) — P1 `INCONCLUSIVE`（「無法判斷」不等於「無差異」）, P2 `NOT_SUPPORTED`（**改良後仍未證實優於現有規則**；差值＝Agent 組 − B1；D406 敏感度偏離 X10 判定不變）。
> - **E7:** **`AVAILABLE (D416 / #767)`** from `docs/evaluation/E7_LAYA_ANALYSIS_20261128.md` / `#767` comment `7224614486` (`claude_coord_recheck_20261128.json`, SHA-256 `00dd4f31cf3519e6103277a52233984771e010f32787d10ea7a18d766da67000`) & `#767` comment `7220740583` (`e7_replay_laya_pertick_20261127.json`, SHA-256 `52ebc98a5c5e4c2a2367da6668c626fea5f3bb1b9876211a98950f77031a050c`; `laya_text` 55/601 `9.2%` EXPIRED, `laya_typed` 50/602 `8.3%` EXPIRED, 0 fallback) — **這個題目設計下，本機模型輸給規則**；D416 決議 LIVE demo 只用規則 B1。
> - **E8 r1 (`#780` / `#804 @ f29d5bc2`):** **探索性；獨立複核 #782（#810）待審查合併；laya B／C 重播待跑** (`docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md`, SHA-256 `fbc40de65c3f28a5175a05c34b4599454ad65b21d0d309298c66b89d92472a34`) — 依 D424 第 5 點，設計主組 `laya_typed@L1`（55/116）的 **H2 未檢定**；探索性 L2 閉迴路 **`INCONCLUSIVE`**（28 段可見 tick 加權跟對率：B1 `75.34%` vs `B1 + laya_typed@L2` `53.89%`，錯人 `130.2 s` vs `431.0 s`，錯鏡 `84.4 s` vs `312.4 s`）。

## Important Provenance & Scope Notices

1. **Identity is always `UNCONFIRMED`:** The system matches visual appearance against user-selected conditions only; it does not confirm person identity. Physical navigation and collision clearance remain `UNKNOWN` unless authorized geometry evidence establishes otherwise.
2. **E3 & E5 verdicts are preserved unchanged:**
   - **E3** (attached integration): **不成立 (not supported)**.
   - **E5** (open agent `AO` offline K=3 & `AO-L` simlive K=1 vs `B1` rule on 16 E3 segments, 68 decision points; source `docs/operations/E5_REPORT_20261123.md`):
     - **H8a (primary, AO vs B1):** **不成立 (not supported)**
     - **H8b (AO blind-lock vs B1):** **不成立 (not supported)**
     - **H8c (AO reappearance top-1 vs B1):** **無法判斷 (inconclusive)**
     - **H8d (AO-L simlive, K=1, vs B1):** **不成立 (not supported)**
3. **E6 formal caveats & cost dual display (D413):**
   - `TRUE_DEPARTURE`：**樣本中無此分層，不報數字（X2）**（與未執行項目分開）。
   - `single_dp_acc`：**未執行（X12，#765）**（來源 `E6_EXECUTION_RECORD_V1.md` R3 `:142–146`, R8 `:218`，不得報告為 `n=0`）；S3／S4：**未計算（X13，#765，P1/P2 不受影響）**（R1.2 `:117–118`, R8 `:219`）。
   - 費用並列：`ApiGuard 估計：E6 新增 USD 32.57（累計 70.74）` 與 `平台對帳：累計 USD 48.22（D413，取代估計；剩餘 41.78）`（`local/evidence/api-usage/RECONCILIATION_20261127.json` SHA-256 `3035e4bea6fbe01b241ad57c527d845cf7300c0b3bdce0d4adb8a3a2c30a8759`）；E6 單獨平台費用 **`UNKNOWN`**。
4. **E7 / E8 are exploratory; Colab Pro latency != local demo latency:** E7 (`laya_text`, `laya_typed`) and E8 r1 (`#780`, `laya_text`, `laya_typed`, `Qwen-VL 3B/7B`) run on Colab Pro cloud GPUs as exploratory benchmarks. Colab GPU latency does **not** represent local demo hardware latency. Windows RTX 3060 runs are smoke-test only. Pending items (such as `Script Answer` scoring-side GT ref in Fig 2, `#782` independent recheck, and laya B/C confirmation replay) remain explicitly labeled `PLACEHOLDER` / pending.
5. **Shared figure source & number provenance (#659 / #719 linkage):** `report/figures/` is the single source of truth for figures shared across the slide deck (`report/slides/`), A0 poster (`report/poster/`), and final paper (#659). Figures (`report/figures/fig*.svg`, `fig*.png`) are rendered programmatically by `report/figures/build_figures.py` from committed `unified_analysis_v1` JSON (`report/figures/e6_formal_input.json`), whose values are transcribed from committed evaluation records on `main` (each citing exact file path, PR/commit, and SHA-256), without recalculating raw experiment metrics or modifying `scripts/evaluation/`. Narrative numbers in the poster, slides, and CSV tables cite the same committed sources.
6. **Datapack provenance:** Frozen datapack MANIFEST SHA-256: `4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98`.

## Directory Layout

```text
report/
├── README.md                              # This technical guide (structure, build & export commands)
├── README_讀者版.md                        # Reader-friendly Chinese guide (boundaries, figure guide, E3–E8 summary)
├── data/                                  # Clean UTF-8 CSV tables sourced from committed records on main
│   ├── e6_formal_results.csv              # E6 formal arms & ablations (#754 @ 54df53d8)
│   ├── e7_laya_results.csv                # E7 D416 error split & expired rates (#767)
│   ├── e8_r1_results.csv                  # E8 r1 Part 1 & Part 2 exploratory results (#804 @ f29d5bc2)
│   └── api_cost_summary.csv               # Dual API cost summary (E6 R7 & D413 reconciliation)
├── figures/
│   ├── FIGURES.md                         # Figure catalog: data sources, full SHA-256, commands
│   ├── build_figures.py                   # Headless matplotlib generator (reads unified_analysis_v1 JSON)
│   ├── e6_formal_input.json               # Formal E6 + E7 D416 + E8 r1 unified_analysis_v1 JSON
│   ├── sample_placeholder_input.json      # CI-safe sample unified_analysis_v1 JSON (retained for skeleton tests)
│   ├── manifest.json                      # Generated figure hashes & input provenance (Fig 1–3, Fig 8)
│   ├── fig1_e3_e5_summary.{svg,png}       # E3/E5 frozen verdicts & core metrics
│   ├── fig2_five_way_comparison.{svg,png} # Five-way comparison (B1/AO/AO-L/Zero-Latency approx/E7 laya)
│   ├── fig3_latency_breakdown.{svg,png}   # Per-model latency & AO-L zero-latency approximation diagnostic
│   └── fig8_e6_formal_results.{svg,png}   # E6 formal results (4 primary arms + 2 exploratory ablations)
├── poster/
│   ├── README.md                          # A0 poster preview & PDF export instructions
│   ├── poster_a0.html                     # A0 portrait (841mm × 1189mm) HTML/CSS poster (#779 layout)
│   └── poster_a0.pdf                      # Headless Chrome exported A0 portrait PDF
└── slides/
    ├── README.md                          # Open-slide setup, web-UI export & headless Chrome PDF export
    ├── package.json                       # Pinned @open-slide/cli (2.0.0) & scripts
    ├── slides_print.html                  # 16:9 (1920×1080) printable HTML deck matching index.tsx
    ├── amidst_q1q5_slides.pdf             # Headless Chrome exported 16:9 PDF deck
    └── slides/
        └── amidst-q1q5/
            └── index.tsx                  # 8-slide open-slide deck with SlideTransition, <Steps>, notes
```

## Build & Export Instructions

### 1. Regenerate Figures (`report/figures/`)

Generate all SVG and PNG figures (Fig 1–3, Fig 8) from `e6_formal_input.json` (no weights, videos, or external downloads required):

```bash
# Formal E6 + E7 D416 + E8 r1 figures (Fig 1–3, Fig 8):
python report/figures/build_figures.py \
  --input report/figures/e6_formal_input.json \
  --out-dir report/figures

# CI-safe placeholder smoke input (Fig 1–3):
python report/figures/build_figures.py \
  --input report/figures/sample_placeholder_input.json \
  --out-dir report/figures/_smoke_out
```

### 2. Build & Export Slides (`report/slides/`)

The interactive slide deck uses [open-slide](https://github.com/open-slide/open-slide) (MIT) with `@open-slide/cli` pinned to exact version `2.0.0`. Note that `@open-slide/core@2.0.0` exports PDF/PPTX from the web UI; for deterministic offline PDF export, we provide `report/slides/slides_print.html` exported via headless Chrome to `report/slides/amidst_q1q5_slides.pdf` (see `report/slides/README.md`).

```bash
cd report/slides
npm install
npm run dev      # Interactive presenter preview (1920x1080 canvas, SlideTransition, <Steps>, notes)
npm run build    # Static bundle
```

### 3. Build & Export A0 Portrait Poster (`report/poster/`)

The poster (`report/poster/poster_a0.html`) targets A0 portrait (`841mm × 1189mm`, `@page { size: 841mm 1189mm; margin: 0; }`) with the `#779` layout (enlarged architecture & workflow centerpiece, compact method/evaluation summary, and conclusion with Fig 8 + 3 key bullets).

Export to PDF using headless Chrome:

```bash
chrome --headless=new --disable-gpu --no-pdf-header-footer \
  --print-to-pdf=report/poster/poster_a0.pdf report/poster/poster_a0.html
```

## CI Verification

CI validates the report skeleton, pinned CLI version, speaker notes/transitions, headless figure generation on `sample_placeholder_input.json` (with and without `e8`) and `e6_formal_input.json`, and required E6/E7/E8 wording & provenance assertions:

```bash
pytest tests/report/test_report_skeleton.py -q
```
