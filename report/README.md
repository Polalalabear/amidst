# Amidst Q1–Q5 Research Report Package (`report/`)

> **Status:** Formal E6 + E7 D416 report package & shared figure pipeline (#734 / #730 / #779, linked to #659 paper finalization).
> **Data status:**
> - **E3 / E5:** Frozen verdicts/metrics preserved unchanged (`docs/operations/E5_REPORT_20261123.md`, SHA `4833adb7...28eb`).
> - **E6:** **`AVAILABLE` (FORMAL, `M=12, N_dp=48`)** from `docs/evaluation/E6_EXECUTION_RECORD_V1.md` Part 2 (`#754 @ 54df53d8`, SHA `d995bad3...cb7a`) — P1 `INCONCLUSIVE`（「無法判斷」不等於「無差異」）, P2 `NOT_SUPPORTED`（**改良後未證實優於現有規則**；差值＝Agent 組 − B1；D406 敏感度偏離 X10 判定不變）。
> - **E7:** **`AVAILABLE (D416 / #767)`** from `#767` comment `7224614486` (`claude_coord_recheck_20261128.json`, SHA `00dd4f31...7000`) — **這個題目設計下，本機模型輸給規則**；D416 決議 LIVE demo 只用規則 B1。
> - **E8 (`#780`):** **`PLACEHOLDER`** (Qwen-VL / Diffusion VLM slots awaiting `#780`).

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
   - 費用並列：`ApiGuard 估計：E6 新增 USD 32.57（累計 70.74）` 與 `平台對帳：累計 USD 48.22（D413，取代估計；剩餘 41.78）`（`local/evidence/api-usage/RECONCILIATION_20261127.json` SHA `3035e4be…a8759`）；E6 單獨平台費用 **`UNKNOWN`**。
4. **E7 is exploratory; Colab Pro latency != local demo latency:** E7 local model runs (`laya_text`, `laya_typed`) and pending E8 (`#780`, `Qwen-VL`, diffusion VLM) run on Colab Pro cloud GPUs as an exploratory benchmark. Colab GPU latency does **not** represent local demo hardware latency. Windows RTX 3060 runs are smoke-test only.
5. **Shared figure source & number provenance (#659 / #719 linkage):** `report/figures/` is the single source of truth for figures shared across the slide deck (`report/slides/`), A0 poster (`report/poster/`), and final paper (#659). Figures (`report/figures/fig*.svg`, `fig*.png`) are generated strictly from `unified_analysis_v1` JSON (`report/figures/e6_formal_input.json`) with no hand-copied numbers, without recalculating raw experiment metrics or modifying `scripts/evaluation/`.
6. **Datapack provenance:** Frozen datapack MANIFEST SHA-256: `4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98`.

## Directory Layout

```text
report/
├── README.md                              # This guide (structure, build & export commands)
├── figures/
│   ├── FIGURES.md                         # Figure catalog: data sources, SHA-256, commands
│   ├── build_figures.py                   # Headless matplotlib generator (reads unified_analysis_v1 JSON)
│   ├── e6_formal_input.json               # Formal E6 + E7 D416 unified_analysis_v1 JSON (E8 #780 PLACEHOLDER)
│   ├── sample_placeholder_input.json      # CI-safe sample unified_analysis_v1 JSON (retained for skeleton tests)
│   ├── manifest.json                      # Generated figure hashes & input provenance (Fig 1–4)
│   ├── fig1_e3_e5_summary.{svg,png}       # E3/E5 frozen verdicts & core metrics
│   ├── fig2_five_way_comparison.{svg,png} # Five-way comparison (real E7 D416 laya bars + E8 PLACEHOLDER)
│   ├── fig3_latency_breakdown.{svg,png}   # Per-model latency & AO-L zero-latency approximation diagnostic
│   └── fig4_e6_formal_results.{svg,png}   # E6 formal results (4 primary arms + 2 exploratory ablations)
├── poster/
│   ├── README.md                          # A0 poster preview & PDF export instructions
│   └── poster_a0.html                     # A0 portrait (841mm × 1189mm) HTML/CSS poster (#779 layout)
└── slides/
    ├── README.md                          # Open-slide setup, dev server & PDF/PPTX export
    ├── package.json                       # Pinned @open-slide/cli (2.0.0) & export scripts
    └── slides/
        └── amidst-q1q5/
            └── index.tsx                  # 8-slide deck with transitions, <Steps> reveals & speaker notes
```

## Build & Export Instructions

### 1. Regenerate Figures (`report/figures/`)

Generate all SVG and PNG figures (Fig 1–4) from `e6_formal_input.json` (no weights, videos, or external downloads required):

```bash
# Formal E6 + E7 D416 figures (Fig 1–4):
python report/figures/build_figures.py \
  --input report/figures/e6_formal_input.json \
  --out-dir report/figures

# CI-safe placeholder smoke input (Fig 1–3):
python report/figures/build_figures.py \
  --input report/figures/sample_placeholder_input.json \
  --out-dir /tmp/report-smoke
```

### 2. Build & Export Slides (`report/slides/`)

The slide deck uses [open-slide](https://github.com/open-slide/open-slide) (MIT) with `@open-slide/cli` pinned to exact version `2.0.0`.

```bash
cd report/slides
npm install

# Interactive presenter preview (1920x1080 canvas, transitions, progressive reveal, speaker notes)
npm run dev

# Build static bundle
npm run build

# Export to PDF and PPTX (writes to report/slides/dist/)
npm run export:pdf
npm run export:pptx
```

### 3. Build & Export A0 Portrait Poster (`report/poster/`)

The poster (`report/poster/poster_a0.html`) targets A0 portrait (`841mm × 1189mm`, `@page { size: 841mm 1189mm; margin: 0; }`) with the `#779` layout (enlarged architecture & workflow centerpiece, compact method/evaluation summary, and conclusion with Fig 4 + 3 key bullets).

Export to PDF using headless Chromium (via Playwright Python):

```bash
python -c "
from pathlib import Path
from playwright.sync_api import sync_playwright
src = Path('report/poster/poster_a0.html').resolve().as_uri()
out = Path('report/poster/poster_a0.pdf').resolve()
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    page.goto(src, wait_until='networkidle')
    page.pdf(path=str(out), width='841mm', height='1189mm', print_background=True, margin={'top':'0','right':'0','bottom':'0','left':'0'})
    b.close()
print('Exported:', out)
"
```

Alternatively, open `report/poster/poster_a0.html` in Chrome/Edge → Print → Save as PDF → Paper size `A0` (841 × 1189 mm), Margins `None`, Background graphics `On`.

## CI Verification

CI validates the report skeleton, pinned CLI version, speaker notes/transitions, headless figure generation on both `sample_placeholder_input.json` and `e6_formal_input.json`, and required E6/E7 wording & provenance assertions:

```bash
pytest tests/report/test_report_skeleton.py -q
```
