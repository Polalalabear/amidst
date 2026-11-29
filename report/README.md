# Amidst Q1–Q5 Research Report Package (`report/`)

> **Status (2026-11-30):** Delivery package — A0 poster PDF, 16:9 slide PDF, written report (`.docx`, plus a LaTeX/PDF version from the same source) and experiment data pack — plus the shared figure pipeline (#734). Vega (visual patrol) is complete (`report/data/e8_vega_results.json`, `status: COMPLETE`, final run r2, stop rule STOP); the report, data pack, poster, slides and shared figures include it (see the table below). The follow-up model swap (E8b, #834 / #837 `df526abc`) is also filled in (#842 `9d9e49dd`, D448).
> **Reader-friendly guide (Traditional Chinese):** See [`report/README_讀者版.md`](README_讀者版.md).
> **Data status:**
> - **E3 / E5:** Frozen verdicts/metrics preserved unchanged (`docs/operations/E5_REPORT_20261123.md`, SHA-256 `4833adb7f608973194f24da9e54ea20742f3b6be31c208cf8bec024c638828eb`). AO-L Zero-Latency approximation (`0.5741`, `+0.3260`, `27/68` DP, `calibration_delta -0.0107`) from PR `#737 @ 2201f978`.
> - **E6:** **`AVAILABLE` (FORMAL, `M=12, N_dp=48`)** from `docs/evaluation/E6_EXECUTION_RECORD_V1.md` Part 2 (`#754 @ 54df53d8`, SHA-256 `d995bad3e9310bba0bd7fde977ed5e0d28257b8293dc6ce1e0c90cb4a470cb7a`) — P1 `INCONCLUSIVE`（「無法判斷」不等於「無差異」）, P2 `NOT_SUPPORTED`（**改良後仍未證實優於現有規則**；差值＝Agent 組 − B1；D406 敏感度偏離 X10 判定不變）。
> - **E7:** **`AVAILABLE (D416 / #767)`** from `docs/evaluation/E7_LAYA_ANALYSIS_20261128.md` / `#767` comment `7224614486` (`claude_coord_recheck_20261128.json`, SHA-256 `00dd4f31cf3519e6103277a52233984771e010f32787d10ea7a18d766da67000`) & `#767` comment `7220740583` (`e7_replay_laya_pertick_20261127.json`, SHA-256 `52ebc98a5c5e4c2a2367da6668c626fea5f3bb1b9876211a98950f77031a050c`; `laya_text` 55/601 `9.2%` EXPIRED, `laya_typed` 50/602 `8.3%` EXPIRED, 0 fallback) — **這個題目設計下，本機模型輸給規則**；D416 決議 LIVE demo 只用規則 B1。
> - **E8 r1 (`#780` / `#804 @ f29d5bc2`):** **探索性；獨立複核 #782（#810）已合併 c00559d6；laya B／C 重播依 D423 延後** (`docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md`, SHA-256 `fbc40de65c3f28a5175a05c34b4599454ad65b21d0d309298c66b89d92472a34`) — 依 D424 第 5 點，設計主組 `laya_typed@L1`（55/116）的 **H2 未檢定**；探索性 L2 閉迴路 **`INCONCLUSIVE`**（28 段可見 tick 加權跟對率：B1 `75.34%` vs `B1 + laya_typed@L2` `53.89%`，錯人 `130.2 s` vs `431.0 s`，錯鏡 `84.4 s` vs `312.4 s`）。獨立複核（`docs/operations/E8_R1_INDEPENDENT_20261129.md`）涵蓋單點、順序偏差與閉迴路追蹤時間；假設檢定、提早切對表與重新推論未複核。
> - **E8b (picture-reading model swap, exploratory follow-up; `report/data/e8_vega_results.json` key `e8b`):** **單點選人／離線評分，不是追蹤閉迴路**。單次選人：OpenAI `gpt-6.1-terra` `102/119`（亂猜期望 `43.15`、固定第一框 `58`、`p = 4.89e-36`，Holm 通過）可用於選人；`Qwen2.5-VL-7B` `46/119`（`p = 0.298`）不可用於選人；OpenAI 249 次呼叫，ApiGuard 帳本估計約 `USD 0.4495`。每秒跟對率（1 Hz、假設答案即時送達）：OpenAI `85.8%`、Qwen 7B `38.3%`，同時點規則 `65.8%`、Vega `20.0%`；實測／估計端到端 p95：Qwen 7B 約 `2.2 s`（實測）、OpenAI 約 `5.2 s`（跨硬體估計；API 回應 p95 約 5 秒）。**雲端模型實際能否勝過規則未驗證。**

## 交付物在哪裡（目前版本，2026-11-30）

| 交付物 | 檔案 | 怎麼重產 | 視覺輪巡（Vega）與換模型（E8b） |
| --- | --- | --- | --- |
| A0 直式海報 | [`report/poster/poster_a0.pdf`](poster/poster_a0.pdf)（原始檔 `poster_a0.html`） | 見 [`poster/README.md`](poster/README.md) | 已填入：視覺輪巡比較圖含 E8b 兩列、結果與結論段 |
| 簡報（16:9，16 頁） | [`report/slides/amidst_q1q5_slides.pdf`](slides/amidst_q1q5_slides.pdf)（文字來源 `slides/amidst-q1q5/content.json`） | 見 [`slides/README.md`](slides/README.md) | 已填入：第 13 頁比較圖與第 16 頁結論（E8b）、第 14 頁 Vega |
| 專題書面報告 | [`report/paper/amidst_q1q5_report.docx`](paper/amidst_q1q5_report.docx) | `python report/paper/build_paper.py`，見 [`paper/README.md`](paper/README.md) | 已填入：第四章 4.7 視覺輪巡實驗（含換模型補充實驗與表 4.13）、摘要、第五章結論與後續方向（第二輪有效、停止規則觸發、延遲可行） |
| 專題書面報告（LaTeX／PDF 版） | [`report/paper/latex/amidst_q1q5_report.pdf`](paper/latex/amidst_q1q5_report.pdf)（原始檔 [`amidst_q1q5_report.tex`](paper/latex/amidst_q1q5_report.tex)，圖引用 `paper/figures/`） | `python report/paper/build_latex.py --pdf`（需 XeLaTeX、ctex），或 `cd report/paper/latex && latexmk -xelatex amidst_q1q5_report.tex`；見 [`paper/README.md`](paper/README.md) | 與 `.docx` 同源，內容相同 |
| 實驗數據資料包 | [`report/data/`](data/)（逐組、逐段、假設、延遲、費用、證據索引、數字來源） | `python3 report/data/build_data.py`，見 [`data/README.md`](data/README.md) | 已列入：`data/e8_vega_results.json`（`status: COMPLETE`，最終為第二輪）→ `group_results.csv`、`e8_vega_per_case.csv`、`hypotheses.csv`（停止規則與擴跑門檻）、`latency.csv`、`evidence_index.csv`、`number_sources.csv`；E8b：`e8_vega_results.json` 的 `e8b` 鍵 → `group_results.csv`、`hypotheses.csv`、`latency.csv`、`costs.csv`、`evidence_index.csv`、`e8_vega_per_case.csv`、`hardware_versions.json`、`number_sources.csv`（實驗代號 `E8B`） |
| 共用圖 | [`report/figures/`](figures/)（fig1–3、fig8、fig9–fig12，SVG／PNG／JPG） | 見 [`figures/FIGURES.md`](figures/FIGURES.md) | 已填入（`manifest.json` `vega_status: AVAILABLE`；兩張 fig12 含 E8b 兩列）；視覺輪巡評分圖在 `figures/e8_vega_r2/` |

封面與誌謝的學校、系所、指導教授、學生姓名與學號都留空，由使用者自己填（海報、簡報、報告各一處；位置見各自的 README）。視覺輪巡實驗已完成（第二輪有效；預先宣告的停止規則判定停止，本機小型視覺模型不能用於選人，延遲可行），結果檔為 `report/data/e8_vega_results.json`（`status: COMPLETE`）。換看圖模型的補充實驗（E8b）寫在同一結果檔的 `e8b` 鍵。報告、資料包、海報、簡報與共用圖都已據此回填。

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
   - 上列是 D413（2026-11-27）的讀數；之後 E8b 另有 ApiGuard 帳本估計約 `USD 0.4495`，不含在該讀數內（`report/data/api_cost_summary.csv` 末列）。
4. **E7 / E8 are exploratory; Colab Pro latency != local demo latency:** E7 (`laya_text`, `laya_typed`) and E8 r1 (`#780`, `laya_text`, `laya_typed`, `Qwen-VL 3B/7B`) run on Colab Pro cloud GPUs as exploratory benchmarks. Colab GPU latency does **not** represent local demo hardware latency. Windows RTX 3060 runs are smoke-test only. The `Script Answer` scoring-side GT ref in Fig 2 remains labeled `PLACEHOLDER`. The `#782` independent recheck is merged (`#810`, `c00559d6`); the laya B/C confirmation replay is deferred (D423).
5. **Shared figure source & number provenance (#659 / #719 linkage):** `report/figures/` is the single source of truth for figures shared across the slide deck (`report/slides/`) and the A0 poster (`report/poster/`); the written report (#659) draws its own figures with `report/paper/make_figures.py`. Figures (`report/figures/fig*.svg`, `fig*.png`) are rendered programmatically by `report/figures/build_figures.py` from committed `unified_analysis_v1` JSON (`report/figures/e6_formal_input.json`), whose values are transcribed from committed evaluation records on `main` (each citing exact file path, PR/commit, and SHA-256), without recalculating raw experiment metrics or modifying `scripts/evaluation/`. Narrative numbers in the poster, slides, and CSV tables cite the same committed sources.
6. **Datapack provenance:** Frozen datapack MANIFEST SHA-256: `4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98`.

## Directory Layout

```text
report/
├── README.md                              # This technical guide (deliverables, structure, build commands)
├── README_讀者版.md                        # Reader-friendly Chinese guide (boundaries, figure guide, E3–E8 summary)
├── poster/
│   ├── README.md                          # Layout, blanks to fill, headless Chrome PDF export
│   ├── poster_a0.html                     # A0 portrait (841mm × 1189mm) poster, left 3 / right 2 columns
│   └── poster_a0.pdf                      # Exported poster PDF (deliverable)
├── slides/
│   ├── README.md                          # Page order, blanks to fill, PDF export
│   ├── package.json                       # Pinned @open-slide/cli & scripts
│   ├── build_print.py                     # Syncs figures, renders slides_print.html, exports PDF
│   ├── slides_print.html                  # Generated printable deck
│   ├── amidst_q1q5_slides.pdf             # Exported 16:9 PDF, 16 pages (deliverable)
│   └── slides/amidst-q1q5/                # content.json (all text & notes), index.tsx, assets/
├── paper/
│   ├── README.md                          # Blanks to fill, F9 field update
│   ├── build_paper.py                     # One command: data pack → figures → .docx
│   ├── docx_lib.py, make_figures.py       # Layout helpers and report-only figures
│   ├── build_latex.py                     # Same content → latex/amidst_q1q5_report.tex (+ --pdf: latexmk -xelatex)
│   ├── figures/*.jpg                      # Report-only figures generated from report/data/ (used by .docx and .tex)
│   ├── latex/amidst_q1q5_report.{tex,pdf} # LaTeX source and compiled PDF (deliverable)
│   └── amidst_q1q5_report.docx            # Written report (deliverable)
├── data/
│   ├── README.md                          # Data-pack contents, scoring definitions, regeneration
│   ├── build_data.py                      # Builds the data pack; every number checked against its source line
│   ├── group_results.csv, hard_scenario_per_segment.csv, e8_single_point.csv, hypotheses.csv,
│   │   e6_components.csv, latency.csv, costs.csv, evidence_index.csv, number_sources.csv
│   ├── scoring_definitions.json, hardware_versions.json, datapack.json
│   ├── e8_vega_results.json               # Vega results (COMPLETE, final run r2; written by the experiment, read-only here)
│   ├── e8_vega_per_case.csv               # Vega per-segment × group results and totals
│   └── e6_formal_results.csv, e7_laya_results.csv, e8_r1_results.csv, api_cost_summary.csv
│                                          # Poster/slide tables (E6 #754, E7 #767, E8 r1 #804, costs D413)
└── figures/
    ├── FIGURES.md                         # Figure catalog: data sources, full SHA-256, commands
    ├── build_figures.py, poster_figures.py
    ├── e6_formal_input.json, hard_case_summary_input.json, sample_placeholder_input.json
    ├── manifest.json                      # Input/output hashes and vega_status
    ├── fig1_e3_e5_summary, fig2_five_way_comparison, fig3_latency_breakdown, fig8_e6_formal_results
    └── fig9_system_architecture, fig10_decision_flow, fig11_scenario_types, fig12_hard_case_summary
                                           # Each as .svg/.png/.jpg (fig9/10/12 also *_wide for slides)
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

### 2. Build the Written Report and Data Pack (`report/paper/`, `report/data/`)

```bash
python3 report/data/build_data.py          # data pack only (standard library)
python3 report/data/build_data.py --check  # committed files match a fresh build
python report/paper/build_paper.py         # data pack + report figures + .docx (python-docx, matplotlib)
python report/paper/build_latex.py --pdf   # same content → latex/amidst_q1q5_report.tex and .pdf (XeLaTeX, ctex)
```

Open the `.docx` in Word and update fields (F9) to fill the table of contents and the lists of figures and tables.

### 3. Build & Export Slides (`report/slides/`)

The interactive slide deck uses [open-slide](https://github.com/open-slide/open-slide) (MIT) with `@open-slide/cli` pinned to exact version `2.0.0`. Note that `@open-slide/core@2.0.0` exports PDF/PPTX from the web UI; for deterministic offline PDF export, we provide `report/slides/slides_print.html` exported via headless Chrome to `report/slides/amidst_q1q5_slides.pdf` (see `report/slides/README.md`).

```bash
cd report/slides
npm install
npm run dev      # Interactive presenter preview (1920x1080 canvas, SlideTransition, <Steps>, notes)
npm run build    # Static bundle
```

### 4. Build & Export A0 Portrait Poster (`report/poster/`)

The poster (`report/poster/poster_a0.html`) targets A0 portrait (`841mm × 1189mm`, `@page { size: 841mm 1189mm; margin: 0; }`) with the D424 layout (left 3 / right 2 columns; architecture fig9 and decision flow fig10 on the left; design, metrics, scenario types fig11 and the hard-case summary fig12 on the right; QR frames for the demo video and GitHub left blank). See `report/poster/README.md` for the exact export command.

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
