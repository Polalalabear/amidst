# Report Figures Catalog (`report/figures/FIGURES.md`)

> **Shared Asset Policy (#734 / #730 / #779 / #659):** The slide deck (`report/slides/`) and the A1 portrait poster (`report/poster/poster_a1.html`) share fig9–fig12 from `report/figures/`; fig1–fig8 are record figures. The written report draws its own figures (`report/paper/make_figures.py` → `report/paper/figures/`).
> **Figure & narrative number provenance:** Figures (`report/figures/fig*.svg`, `fig*.png`) are rendered programmatically by `report/figures/build_figures.py` from committed `unified_analysis_v1` JSON (`report/figures/e6_formal_input.json` for formal figures; `sample_placeholder_input.json` retained for CI skeleton compatibility), without recalculating raw experiment metrics or modifying `scripts/evaluation/`. The numeric entries in `e6_formal_input.json` and the narrative numbers in `report/poster/poster_a1.html`, `report/slides/slides/amidst-q1q5/index.tsx`, and `report/README_讀者版.md` are transcribed from committed evaluation records on `main` — each citing its exact file path, PR/commit, and full 64-hex SHA-256: `docs/operations/E5_REPORT_20261123.md` (`4833adb7f608973194f24da9e54ea20742f3b6be31c208cf8bec024c638828eb`), PR `#737 @ 2201f978` (AO-L zero-latency approximation), `docs/evaluation/E6_EXECUTION_RECORD_V1.md` Part 2 (`#754 @ 54df53d8`, `d995bad3e9310bba0bd7fde977ed5e0d28257b8293dc6ce1e0c90cb4a470cb7a`), `docs/evaluation/E7_LAYA_ANALYSIS_20261128.md` / `#767` comment `7224614486` (`00dd4f31cf3519e6103277a52233984771e010f32787d10ea7a18d766da67000`) & `#767` comment `7220740583` (`52ebc98a5c5e4c2a2367da6668c626fea5f3bb1b9876211a98950f77031a050c`), and `docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md` (`#804 @ f29d5bc2`, `fbc40de65c3f28a5175a05c34b4599454ad65b21d0d309298c66b89d92472a34`).

## 讀者版圖（海報、簡報共用；fig9–fig12）

海報與簡報（D424 版）只用這一組圖。圖內沒有工作代號，由 [`poster_figures.py`](poster_figures.py) 在毫米畫布上繪製，字級即印刷字級；SVG 文字轉成外框，換電腦顯示一致。

| 圖 | 檔案（`.svg`／`.png`／`.jpg`） | 內容 | 用在 |
|---|---|---|---|
| **fig9** | `fig9_system_architecture`、`fig9_system_architecture_wide` | 系統架構與各模組使用的模型、技術；海報版分五層（資料、感知、決策、呈現與證據、評估，評估層虛線隔離） | 海報（直式比例）、簡報（寬版） |
| **fig10** | `fig10_decision_flow`、`fig10_decision_flow_wide` | 規則的選框、換鏡、接回，以及四個模型介入點 | 海報、簡報 |
| **fig11** | `fig11_scenario_types` | 四種困難情境示意與段數（3／5／6／2） | 海報、簡報 |
| **fig12** | `fig12_hard_case_summary` | 各做法的跟對率對照同一批劇本的規則基準（啞鈴圖，右欄為百分點差距） | 海報 |
| **fig12 寬版** | `fig12_hard_case_summary_wide` | 四指標明細：跟對率、錯人秒、錯鏡秒、失聯秒（十六段、二十八段、視覺輪巡三段） | 簡報 |

- 輸入：[`hard_case_summary_input.json`](hard_case_summary_input.json)（`hard_case_summary_v1`）。每個數字轉錄自 `main` 上的結果紀錄，來源檔、章節與 SHA-256 列在 `sources`；`tests/report/test_poster_figures.py` 會解析那些紀錄逐值核對。
- 參數來源（架構與流程圖）：規則追蹤器 `src/amidst/live_mode/tracker.py`（4 m 閘門、0.4 s 換鏡、3 s 失聯；設定 `scripts/evaluation/e3_f4_run.py`）、模型接手 `src/amidst/live_mode/aopen/`、交接建議 `src/amidst/evaluation/e8_handoff.py`。
- **視覺輪巡（Vega）：已填。** 輸入是 `report/data/e8_vega_results.json`（`report.e8_vega_results.v1`，`status: COMPLETE`，`final_run: r2`，SHA-256 記在 `manifest.json`）。兩張 fig12 的視覺輪巡區取頂層 `groups` 的 `B1_same_time`（規則，同時間點）與 `VEGA`（每秒一次），四個指標原值；`stop_rule: STOP` 時架構圖與流程圖標「測試後停止」。讀取程式要求頂層 `groups` 與 `final_run` 一致、錯鏡秒不大於錯人秒；檔案缺席或 `status: PENDING` 時畫「結果待補」，其他格式錯誤會讓出圖失敗。輸入 JSON 的 `vega` 區塊只提供待補時的文字，其中的 `expected_schema` 是舊草案，以結果檔實際格式為準。圖上讀數的限制：棄答時沿用上一個框，所以 Vega 的失聯秒是 0，這不代表比規則好。
- **E8b 換看圖模型（D448）：已填。** 同一結果檔有 `e8b` 鍵時，視覺輪巡區在 Vega 之後加兩列：`Qwen2.5-VL 7B 看圖選框（本機，假設即時）` 與 `OpenAI 看圖選框（雲端，假設即時）`，取 `e8b.groups.<G>.p2.model_1hz`（錯人秒＝`wrong_person_only_s`＋`wrong_camera_s`），並核對 `p2.b1_1hz` 的跟對率、錯人秒（`wrong_person_only_s`＋`wrong_camera_s`）、錯鏡秒、失聯秒都等於頂層 `B1_same_time`，不一致就拒絕載入。兩列都是 1 Hz 離線評分，假設答案即時送達。OpenAI 列也是假設答案即時送達的離線評分：它的端到端 p95 約 5.2 秒（跨硬體估計），未達 1 秒的擴跑門檻；雲端模型實際能否勝過規則未驗證。海報與簡報都註明即時送達假設與回應延遲。跟對率高於規則的點，數值標在點的右側。
- 版面檢查：裝有 `PingFang TC`（本組圖的基準字型）時，任何文字超框或重疊都會讓 `build_figures.py` 失敗；沒有該字型時只印警告，輸出不應提交。
- fig1–fig8 是紀錄用的證據圖，保留內部實驗代號，海報與簡報不再引用。

## Mandatory Caveats

- **Identity status:** `UNCONFIRMED` across all figures and evaluations (visual appearance matching only).
- **E3 & E5 verdicts (preserved unchanged):**
  - E3 (attached integration): **不成立 (not supported)**.
  - E5 (`AO` offline K=3 / `AO-L` simlive K=1 vs `B1` rule): **H8a 不成立 (not supported)**, **H8b 不成立 (not supported)**, **H8c 無法判斷 (inconclusive)**, **H8d (AO-L, K=1) 不成立 (not supported)**.
  - **AO-L Zero-Latency Approximation (PR `#737 @ 2201f978`):** `correct_rate 0.5741` (`+0.3260` vs actual `0.2481`), `wrong_target_s 135.6`, `blind_lock_s 80.8`, `decision_point_accuracy 0.3971` (`27/68`), `calibration_delta -0.0107` (`0.2374` replayed vs `0.2481` recorded). Marked `is_approximation: true` (tracker state divergence is not re-simulated).
- **E6 status:** **`AVAILABLE` (FORMAL, M=12, N_dp=48, `#754 @ 54df53d8`)**.
  - P1 (`DEANCHOR − AO_ORIG`): **`INCONCLUSIVE`**（「無法判斷」不等於「無差異」）。
  - P2 (`DEANCHOR_HIST_SUM − B1`；差值＝Agent 組 − B1，+WP/+BlindFL 為較差、−Follow/−DP 為較差，B1 較好): **`NOT_SUPPORTED`**（**改良後仍未證實優於現有規則**）。
  - D406 敏感度分析（**偏離 X10**，含 `AO_ORIG（敏感度，偏離 X10）`）：P1/P2 判定不變。
  - 探索性消融（`NO_IMAGE`, `NO_SPATIAL`）不進 Holm；`SIMLIVE_K1` 未執行（D403）。
  - `TRUE_DEPARTURE`：**樣本中無此分層，不報數字（X2）**（R0 `:44`, R3 `:160`, R8 `:208`, R9 `:233`）。
  - 未執行／未計算（與 X2 分開）：`single_dp_acc` **未執行（X12，#765）**（來源 R3 `:142–146`, R8 `:218`，不得報告為 `n=0`）；S3／S4 **未計算（X13，#765，P1/P2 不受影響）**（來源 R1.2 `:117–118`, R8 `:219`）。
  - 費用並列（R7 `:183–198`, R9 `:241`）：`ApiGuard 估計：E6 新增 USD 32.57（累計 70.74）`；`平台對帳：累計 USD 48.22（D413，取代估計；剩餘 41.78）`（`local/evidence/api-usage/RECONCILIATION_20261127.json` SHA-256 `3035e4bea6fbe01b241ad57c527d845cf7300c0b3bdce0d4adb8a3a2c30a8759`）；E6 單獨平台費用 **`UNKNOWN`**。
- **E7 status:** **`AVAILABLE (D416 / #767)`**（16 segments, 825.6 s visible, `e3_scoring.py` `acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08`）。`laya_text` EXPIRED `55/601` (`9.2%`), `laya_typed` EXPIRED `50/602` (`8.3%`), format fallback `0`。結論固定措辭：**這個題目設計下，本機模型輸給規則**；D416 決議 LIVE demo 只用規則 B1。
- **E8 status (`#780` / `#804 @ f29d5bc2`):** **探索性；獨立複核 #782（#810）已合併 c00559d6；laya B／C 重播依 D423 延後**。依 D424 第 5 點，設計主組 `laya_typed@L1`（55/116）的 **H2 未檢定**；探索性 L2 閉迴路 **`INCONCLUSIVE`**（16 家族平均：`laya_typed@L2` 跟對率 −11.81 pp、錯人 +300.8 s、盲區誤鎖 +81.8 s，調整後 p=0.9750；28 段可見 tick 加權跟對率：B1 `75.34%` vs `B1 + laya_typed@L2` `53.89%`，錯人 `130.2 s` vs `431.0 s`，錯鏡 `84.4 s` vs `312.4 s`）。Fig 2 中 `Script Answer (GT Ref)` 與 `Qwen-VL`（改於 E8 28 段評估）仍保留 `PLACEHOLDER` 註記。
- **Hardware caveat:** E7 / E8 local models run on Colab Pro cloud GPUs as an exploratory benchmark; **Colab Pro GPU latency != local demo latency**. Windows RTX 3060 is smoke-test only.
- **Frozen datapack MANIFEST SHA-256:** `4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98`

## Data Sources

| Source ID | Path | SHA-256 | Status |
|---|---|---|---|
| `e5_report_md` | `docs/operations/E5_REPORT_20261123.md` (main `10a1384c`) | `4833adb7f608973194f24da9e54ea20742f3b6be31c208cf8bec024c638828eb` | `LOADED` (frozen) |
| `e5_aol_report_json` | `local/evidence/e5-aol-20261124/report.json` (LOCAL) | `edf988df08ac48c421086fa1c37394b285a4c34335e2aa23c0091a0e5439f3ad` | `LOADED` (frozen) |
| `aol_zero_latency_pr737` | PR `#737 @ 2201f978` (Mac-reproduced in `#737` review) | `not applicable (PR #737 review record)` | `LOADED` (`APPROXIMATION`) |
| `e6_execution_record_md` | `docs/evaluation/E6_EXECUTION_RECORD_V1.md` Part 2 (`#754 @ 54df53d8`) | `d995bad3e9310bba0bd7fde977ed5e0d28257b8293dc6ce1e0c90cb4a470cb7a` | `LOADED` (`AVAILABLE`) |
| `e6_cost_reconciliation_json` | `local/evidence/api-usage/RECONCILIATION_20261127.json` (LOCAL, D413) | `3035e4bea6fbe01b241ad57c527d845cf7300c0b3bdce0d4adb8a3a2c30a8759` | `LOADED` |
| `e7_coord_recheck_json` | `local/evidence/e7-run-pertick-20261127/analysis/claude_coord_recheck_20261128.json` (LOCAL, `#767` comment `7224614486`, D416) | `00dd4f31cf3519e6103277a52233984771e010f32787d10ea7a18d766da67000` | `LOADED` (`AVAILABLE`) |
| `e7_replay_laya_pertick_json` | `local/evidence/e7-run-pertick-20261127/replay/e7_replay_laya_pertick_20261127.json` (LOCAL, `#767` comment `7220740583`) | `52ebc98a5c5e4c2a2367da6668c626fea5f3bb1b9876211a98950f77031a050c` | `LOADED` (`AVAILABLE`) |
| `e8_r1_analysis_md` | `docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md` (`#804 @ f29d5bc2`) | `fbc40de65c3f28a5175a05c34b4599454ad65b21d0d309298c66b89d92472a34` | `LOADED` (`EXPLORATORY`) |
| `e8_r1_results_json` | `local/evidence/e8-run-20261128-r1-codex/score/E8_RESULTS_20261128.json` (LOCAL, `#804 @ f29d5bc2`) | `5111298bd48c33cc67f88810fc86fb4b84176c549f602eab523a359e9716f55e` | `LOADED` (`EXPLORATORY`) |
| `e6_formal_input` | `report/figures/e6_formal_input.json` | Recorded in `report/figures/manifest.json` | `ACTIVE FORMAL INPUT` |
| `sample_placeholder_input` | `report/figures/sample_placeholder_input.json` | Retained unchanged | `CI-SAFE SAMPLE` |

## Figure Inventory

| Figure ID | Files | Status | Data Source | Generation Command | Used In |
|---|---|---|---|---|---|
| **Fig 1** | `fig1_e3_e5_summary.svg`<br>`fig1_e3_e5_summary.png` | `AVAILABLE` (E5 frozen verdicts & core metrics) | `e5_report_md`, `e5_aol_report_json` via `e6_formal_input.json` | `python report/figures/build_figures.py --input report/figures/e6_formal_input.json --out-dir report/figures` | 紀錄用（海報、簡報不引用） |
| **Fig 2** | `fig2_five_way_comparison.svg`<br>`fig2_five_way_comparison.png` | `AVAILABLE (B1/AO/AO-L/AO-L Zero-Latency approx/laya_text/laya_typed)` + `PLACEHOLDER` (Script Answer, E8 `#780` Qwen-VL on 28-seg scope) | `e6_formal_input.json` (`five_way_comparison`, `#737`, `#767` D416) | `python report/figures/build_figures.py --input report/figures/e6_formal_input.json --out-dir report/figures` | 紀錄用（海報、簡報不引用） |
| **Fig 3** | `fig3_latency_breakdown.svg`<br>`fig3_latency_breakdown.png` | `AVAILABLE` (AO/AO-L p50/p95 & 52.7% EXPIRED frozen; AO-L zero-latency approximation `0.5741`, `+0.3260` from `#737 @ 2201f978`; E8 r1 `laya_typed@L2` p50 `41 ms` / p95 `44 ms` & `Qwen 7B@L3` p50 `1057 ms` / p95 `1201 ms`, exploratory) | `e6_formal_input.json` (`latency_breakdown`) | `python report/figures/build_figures.py --input report/figures/e6_formal_input.json --out-dir report/figures` | 紀錄用（海報、簡報不引用） |
| **Fig 4–7 (E8, optional)** | `fig4_e8_information_ladder`, `fig5_e8_position_bias`, `fig6_e8_part2_errors`, `fig7_e8_early_switch` (`.svg`/`.png`) | `EXPLORATORY (E8 r1, #804 @ f29d5bc2)` — drawn when `e8` section is present (`e8_score_run.py --unified`); independent recheck `#782` merged (`#810`, `c00559d6`); laya B/C replay deferred (D423) | `unified_analysis_v1` JSON `e8` section (`generate_unified_analysis.py --e8-results unified_e8_section.json`) | `python scripts/evaluation/e8_score_run.py ... --unified` (see `docs/operations/E8_REPRO_20261128.md`) | Report E8 section (exploratory) |
| **Fig 8** | `fig8_e6_formal_results.svg`<br>`fig8_e6_formal_results.png` | `AVAILABLE` (E6 formal `M=12, N_dp=48`: 4 primary arms + 2 exploratory ablations, P1 `INCONCLUSIVE`, P2 `NOT_SUPPORTED`) | `e6_formal_input.json` (`e6_formal_summary` from `E6_EXECUTION_RECORD_V1.md` Part 2, R3 `:140–159`, R1.1 `:83–105`, R1.2 `:120–122`) | `python report/figures/build_figures.py --input report/figures/e6_formal_input.json --out-dir report/figures` | 紀錄用（海報、簡報不引用） |

## Regenerating Figures

```bash
python report/figures/build_figures.py \
  --input report/figures/e6_formal_input.json \
  --out-dir report/figures
```

Every figure is written as SVG, PNG and JPG. `report/figures/manifest.json` records both input SHA-256 values, the Vega status and every output SHA-256 (Fig 1–3, Fig 8 and fig9–fig12; optional E8 Fig 4–7 are added when `e8` is present). `--summary-input` and `--vega-results` override the reader-figure inputs.
