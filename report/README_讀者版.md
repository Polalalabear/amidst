# Amidst Q1–Q5 報告資料夾 — 讀者說明版（`report/README_讀者版.md`）

> 本文件提供給非開發者、評審與團隊成員快速閱讀：專案在做什麼、怎麼讀每張圖、E3–E8 正式與探索性結論、數字來源總表與已知限制。
> 技術重建與指令請見 [`report/README.md`](README.md) 與 [`report/figures/FIGURES.md`](figures/FIGURES.md)。

---

## 0. 交付物在哪裡（目前版本，2026-11-30）

| 交付物 | 檔案 | 怎麼重產 | 視覺輪巡（Vega）與換模型（E8b） |
| --- | --- | --- | --- |
| A0 直式海報 | [`report/poster/poster_a0.pdf`](poster/poster_a0.pdf)（原始檔 `poster_a0.html`） | 見 [`poster/README.md`](poster/README.md) | 已填入：視覺輪巡比較圖含換模型兩列、結果與結論段 |
| 簡報（16:9，16 頁） | [`report/slides/amidst_q1q5_slides.pdf`](slides/amidst_q1q5_slides.pdf)（文字來源 `slides/amidst-q1q5/content.json`） | 見 [`slides/README.md`](slides/README.md) | 已填入：第 13 頁比較圖與第 16 頁結論（含換模型）、第 14 頁 Vega |
| 專題書面報告 | [`report/paper/amidst_q1q5_report.docx`](paper/amidst_q1q5_report.docx) | `python report/paper/build_paper.py`，見 [`paper/README.md`](paper/README.md) | 已填入：第四章 4.7 視覺輪巡實驗（含換模型補充實驗與表 4.13）、摘要、第五章結論與後續方向（第二輪有效、停止規則觸發、延遲可行） |
| 專題書面報告（LaTeX／PDF 版） | [`report/paper/latex/amidst_q1q5_report.pdf`](paper/latex/amidst_q1q5_report.pdf)（原始檔 [`amidst_q1q5_report.tex`](paper/latex/amidst_q1q5_report.tex)，圖引用 `paper/figures/`） | `python report/paper/build_latex.py --pdf`（需 XeLaTeX、ctex），或 `cd report/paper/latex && latexmk -xelatex amidst_q1q5_report.tex`；見 [`paper/README.md`](paper/README.md) | 與 `.docx` 同源，內容相同 |
| 實驗數據資料包 | [`report/data/`](data/)（逐組、逐段、假設、延遲、費用、證據索引、數字來源） | `python3 report/data/build_data.py`，見 [`data/README.md`](data/README.md) | 已列入：`data/e8_vega_results.json`（`status: COMPLETE`，最終為第二輪）→ `group_results.csv`、`e8_vega_per_case.csv`、`hypotheses.csv`（停止規則與擴跑門檻）、`latency.csv`、`evidence_index.csv`、`number_sources.csv`；換模型（E8b）在 `e8_vega_results.json` 的 `e8b` 鍵，另列入 `group_results.csv`、`hypotheses.csv`、`hardware_versions.json`、`number_sources.csv` |
| 共用圖 | [`report/figures/`](figures/)（fig1–3、fig8、fig9–fig12，SVG／PNG／JPG） | 見 [`figures/FIGURES.md`](figures/FIGURES.md) | 已填入（`manifest.json` `vega_status: AVAILABLE`；兩張 fig12 含換模型兩列）；視覺輪巡評分圖在 `figures/e8_vega_r2/` |

封面與誌謝的學校、系所、指導教授、學生姓名與學號都留空，由使用者自己填（海報、簡報、報告各一處；位置見各自的 README）。視覺輪巡實驗已完成（第二輪有效；預先宣告的停止規則判定停止，本機小型視覺模型不能用於選人，延遲可行），結果檔為 `report/data/e8_vega_results.json`（`status: COMPLETE`）。之後的換看圖模型補充實驗（E8b）寫在同一結果檔的 `e8b` 鍵：單次選人雲端模型可用、本機 Qwen 7B 不可用；每秒選框跟對率本機模型不如規則，雲端模型實際能否勝過規則未驗證（見 §3、§4.4）。報告、資料包、海報、簡報與共用圖都已據此回填。

---

## 1. 這個專案在做什麼（目標與研究邊界）

Amidst Q1–Q5 是一個**可追溯的多鏡頭人物追蹤與跨鏡交接評估系統**，涵蓋五個核心問題：

- **Q1（找鏡頭）：** 依使用者選擇的條件與區域篩選候選鏡頭（graph v3）。
- **Q2（找人）：** 在畫面中以凍結偵測器（RT-DETR）與外觀條件尋找候選人物。
- **Q3（條件解析）：** 使用**結構化介面條件查詢**（自由自然語言原型依 D152 暫停）。
- **Q4（畫面判定）：** 判定目標在目前畫面是否可見（`FOLLOW`／`LOST`／`BLIND`），明確區分 `MISSING` 與 `UNKNOWN`。
- **Q5（跨鏡切換）：** 目標離開視野或進入盲區時，決定是否切換到另一支鏡頭。

**三條不可妥協的工程與研究邊界：**

1. **身分一律 `UNCONFIRMED`：** 本系統僅做視覺外觀條件比對，**不確認個人身分**。
2. **實體安全與可通行性一律 `UNKNOWN`：** 除非另有授權幾何證據，否則不推論物理碰撞或導航可通行性。
3. **Ground Truth（GT）嚴格隔離：** Blender 軌跡、真實身分、可見性與深度圖**只用於事後評分**，推論與排序流程絕不接觸 GT。

---

## 2. 每張圖怎麼讀

所有圖表皆由 `report/figures/build_figures.py` 程式化繪製。Fig 1–8 依已提交的 `report/figures/e6_formal_input.json`（其中數字轉錄自 `main` 上已提交的正式評估紀錄，並附完整檔案路徑、PR／commit 與 SHA-256），是紀錄用的證據圖；海報（`report/poster/poster_a0.pdf`）與簡報（`report/slides/amidst_q1q5_slides.pdf`）只用 fig9–fig12。

- **Fig 1（`fig1_e3_e5_summary`）— E3／E5 凍結基線總覽：** 左圖比較錯人秒與盲區誤鎖秒（越低越好），右圖比較跟對率（越高越好）。呈現規則基線 `B1` 對比開放 Agent `AO`（離線 K=3）與 `AO-L`（模擬即時 K=1）。
- **Fig 2（`fig2_five_way_comparison`）— E3 16 段五方對照：** 在 16 段（825.6 s 可見、68 決策點）上比較 `B1`、API `AO`／`AO-L`、`AO-L Zero-Latency`（PR `#737` 近似值）與 E7 本機模型 `laya_text`／`laya_typed`。斜線條代表 `PLACEHOLDER`（`Script Answer` 為評分端參考；`Qwen-VL` 改於 E8 28 段評估）。
- **Fig 3（`fig3_latency_breakdown`）— 延遲拆解與 AO-L 零延遲診斷：** 左圖為各組 p50／p95 延遲（含 E5 API 4.5–4.8 s 與 E8 r1 L4 本機模型 41 ms／1,057 ms，註明 Colab Pro GPU 延遲 ≠ 本機 demo 延遲）；右圖對比 `AO-L` 實測跟對率 `24.8%`、零延遲近似 `57.4%` 與過期率 `52.7%`（98/186）。
- **Fig 4–7（E8 選用圖，由 `e8_score_run.py --unified` 產出）：**
  - `fig4_e8_information_ladder`：E8 第一部分單點準確率隨資訊級別（L0→L4）變化。
  - `fig5_e8_position_bias`：各模型／級別的「選第一個候選比率」與三種打亂順序（p0/p1/p2）一致率。
  - `fig6_e8_part2_errors`：E8 第二部分 28 段閉迴路的錯誤秒數拆解（同鏡錯人、錯鏡、盲區誤鎖、失聯）。
  - `fig7_e8_early_switch`：各組相較 B1 提早或延後切對鏡頭的秒數分布。
- **fig9–fig12（海報、簡報共用的讀者版圖；論文另用 `paper/figures/`）：** `fig9_system_architecture` 系統架構與各模組使用的模型；`fig10_decision_flow` 規則的選框、換鏡、接回與模型介入點；`fig11_scenario_types` 四種困難情境；`fig12_hard_case_summary` 困難劇本綜合數據（跟對率、錯人秒、錯鏡秒、失聯秒），其中視覺輪巡區含 Vega 與換看圖模型兩列（後兩列為 1 Hz 離線評分、假設答案即時送達）。
- **Fig 8（`fig8_e6_formal_results`）— E6 正式評估主圖：** 左圖為決策點準確率 `full_track_dp_acc` 與跟對率（越高越好），右圖為錯人秒與盲區誤鎖秒的**絕對秒數**（越低越好）。虛線右側灰底為探索性消融（`+NO_IMAGE`、`+NO_SPATIAL`，不進 Holm 校正）。

---

## 3. E3／E5／E6／E7／E8（含視覺輪巡與換模型）結論摘要

| 實驗 | 範圍與狀態 | 正式／探索結論（嚴守預登措辭與 D416） |
|---|---|---|
| **E3** | 16 硬段、68 DP（凍結） | 外掛式整合假設：**不成立（not supported）**。 |
| **E5** | 16 硬段、68 DP（凍結；`AO` K=3 / `AO-L` K=1） | **H8a 不成立、H8b 不成立、H8c 無法判斷、H8d（AO-L, K=1）不成立**。`AO-L` 52.7%（98/186）呼叫因 API 4.8 s 延遲過期導致 510.6 s 失聯；PR `#737` 零延遲近似為 `57.41%`（`+32.60 pp`，27/68 DP，標明為近似值）。 |
| **E6** | **正式評估**（`M=12, N_dp=48`；`#754 @ 54df53d8`） | **P1（`DEANCHOR − AO_ORIG`）：`INCONCLUSIVE`**（「無法判斷」不等於「無差異」）。**P2（`DEANCHOR_HIST_SUM − B1`；差值＝Agent 組 − B1，+WP/+BlindFL 較差、−Follow/−DP 較差，B1 較好）：`NOT_SUPPORTED`**（**改良後仍未證實優於現有規則**）。D406 敏感度分析（**偏離 X10**）判定不變。 |
| **E7** | 16 段、825.6 s（D416 / `#767`） | **這個題目設計下，本機模型輸給規則**。`laya_text`（跟對 49.3%，錯人 375.2 s，EXPIRED 55/601＝9.2%）與 `laya_typed`（54.1%，錯人 323.8 s，EXPIRED 50/602＝8.3%）多出錯誤 79%／86% 來自錯鏡，72%／65% SELECT 選清單第 1 候選。**D416 決議：LIVE demo 只用規則 B1**。 |
| **E8 r1** | 28 段（E3+E6，5,450 可見 tick，116 DP；`#804 @ f29d5bc2`） | **探索性；獨立複核 #782（#810）已合併 c00559d6；laya B／C 重播依 D423 延後**。單點 H1a–d 全 **`INCONCLUSIVE`**（依 D424 第 5 點把 8 個 `NO_SEED` 點計為錯，設計主組 `laya_typed@L1` 55/116；#785 評分器未套此規則，其暫選 `laya_typed@L2` 57/116 vs `NEAREST_RED` 56/116，S2 adj p=1.000，記為偏離）；**設計主組的 H2 未檢定**（r1 無 L1 閉迴路）；探索性 L2 閉迴路 `INCONCLUSIVE`（16 家族平均跟對率 −11.81 pp、錯人 +300.8 s、盲區誤鎖 +81.8 s，adj p=0.9750）。28 段可見 tick 加權跟對率：B1 `75.34%` vs `B1 + laya_typed@L2` `53.89%`（錯人 `130.2 s` vs `431.0 s`，錯鏡 `84.4 s` vs `312.4 s`）。**這個題目設計下，Demo 維持純規則 B1 為預設**。 |
| **E8 視覺輪巡（Vega）** | 3 段、1 Hz 共 129 次判斷（第二輪 r2） | 2 個以上候選的 119 次**全部棄答**，觸發預先宣告的停止規則（`STOP`）；跟對 24/120（20.0%），同時點 `B1` 79/120（65.8%）；端到端暖機 p95 約 0.51 s。在此輸入設計下不能用於選人，延遲可行。 |
| **E8b 換看圖模型** | 同 3 段、同拼圖與題目（#834 預先登記的探索性補充） | **單點選人／離線評分，不是追蹤閉迴路**。OpenAI `gpt-6.1-terra` 102/119（亂猜期望 43.15、固定第一框 58，p = 4.89e-36，Holm 通過）**可用於選人**；Qwen2.5-VL-7B 46/119（p = 0.298）**不可用於選人**。每秒跟對率本機模型不如規則；雲端模型實際能否勝過規則**未驗證**（§4.4）。 |

---

## 4. 數字總表與來源

詳細 CSV 檔位於 [`report/data/`](data/)：海報與簡報用的 `e6_formal_results.csv`、`e7_laya_results.csv`、`e8_r1_results.csv`、`api_cost_summary.csv`，以及書面報告用的實驗數據資料包（`group_results.csv`、`hard_scenario_per_segment.csv`、`hypotheses.csv` 等，每個數字附來源檔案與行號；說明見 [`data/README.md`](data/README.md)）。視覺輪巡結果檔 `e8_vega_results.json`（`status: COMPLETE`）的逐段結果另整理在 `e8_vega_per_case.csv`；換看圖模型（E8b）的逐段跟對率也列在 `e8_vega_per_case.csv`（`run=e8b`），延遲、費用與 LOCAL 證據雜湊列在 `latency.csv`、`costs.csv`、`evidence_index.csv`；完整結果在同一結果檔的 `e8b` 鍵。

### 4.1 E6 正式結果（`M=12, N_dp=48`）
來源：`docs/evaluation/E6_EXECUTION_RECORD_V1.md` 第二部（`#754 @ 54df53d8`，SHA-256 `d995bad3e9310bba0bd7fde977ed5e0d28257b8293dc6ce1e0c90cb4a470cb7a`）。

| 組別 | 類別 | 跟對率 | 錯人秒 | 失聯秒 | 盲區誤鎖秒 | `full_track_dp_acc` | `single_dp_acc` |
|---|---|---:|---:|---:|---:|---:|---|
| `B1` | 主組 | 0.737 | 16.2 | 53.4 | 7.8 | 0.7083 (34/48) | 未執行（X12，#765） |
| `AO_ORIG` | 主組 | 0.629 | 25.1 | 73.1 | 33.2 | 0.3750 (18/48) | 未執行（X12，#765） |
| `DEANCHOR` | 主組 | 0.621 | 21.5 | 78.7 | 32.8 | 0.3542 (17/48) | 未執行（X12，#765） |
| `DEANCHOR_HIST_SUM` | 主組（SELECTED） | 0.619 | 20.3 | 80.5 | 30.7 | 0.3750 (18/48) | 未執行（X12，#765） |
| `NO_IMAGE` | 探索性（不進 Holm） | 0.591 | 24.4 | 83.7 | 22.6 | 0.4380 | 未執行（X12，#765） |
| `NO_SPATIAL` | 探索性（不進 Holm） | 0.607 | 22.1 | 81.9 | 29.9 | 0.3540 | 未執行（X12，#765） |
| `AO_ORIG（敏感度，偏離 X10）` | D406 敏感度 | 0.618 | 24.4 | 76.6 | 31.5 | 0.3750 | 未執行（X12，#765） |

**費用並列（E6 R7 & D413）：**
- `ApiGuard 估計：E6 新增 USD 32.57（累計 70.74）`（基準 38.17 + 32.571 = 70.741）
- `平台對帳：累計 USD 48.22（D413，取代估計；剩餘 41.78）`（`local/evidence/api-usage/RECONCILIATION_20261127.json` SHA-256 `3035e4bea6fbe01b241ad57c527d845cf7300c0b3bdce0d4adb8a3a2c30a8759`）
- E6 單獨平台費用：**`UNKNOWN`**
- 之後的換看圖模型實驗（E8b）另有 ApiGuard 帳本估計約 `USD 0.4495`，不含在上述 D413 讀數內。

### 4.2 E7 本機模型結果（16 段、825.6 s、68 DP）
來源：`docs/evaluation/E7_LAYA_ANALYSIS_20261128.md`、`local/evidence/e7-run-pertick-20261127/analysis/claude_coord_recheck_20261128.json`（SHA-256 `00dd4f31cf3519e6103277a52233984771e010f32787d10ea7a18d766da67000`）與 `local/evidence/e7-run-pertick-20261127/replay/e7_replay_laya_pertick_20261127.json`（SHA-256 `52ebc98a5c5e4c2a2367da6668c626fea5f3bb1b9876211a98950f77031a050c`）。

| 組別 | 錯鏡 s | 鏡對人錯 s | 錯人 s | 失聯 s | 盲區鎖 s | 跟對率 | DP | EXPIRED（格式退回） |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `B1` | 73.8 | 40.2 | 114.0 | 85.0 | 109.4 | 0.759 | 28/68 | 0 (0) |
| `AOL` | 91.0 | 19.2 | 110.2 | 510.6 | 31.8 | 0.248 | 6/68 | 98/186 = 52.7% (0) |
| `laya_text` | 280.8 | 94.4 | 375.2 | 43.6 | 169.0 | 0.493 | 8/68 | 55/601 = 9.2% (0) |
| `laya_typed` | 254.0 | 69.8 | 323.8 | 55.4 | 180.8 | 0.541 | 12/68 | 50/602 = 8.3% (0) |

### 4.3 E8 r1 探索性閉迴路結果（28 段、5,450 可見 tick、116 DP）
> **必標狀態：探索性；獨立複核 #782（#810）已合併 c00559d6；laya B／C 重播依 D423 延後**。
> 來源：`docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md`（`#804 @ f29d5bc2`，SHA-256 `fbc40de65c3f28a5175a05c34b4599454ad65b21d0d309298c66b89d92472a34`）與 `local/evidence/e8-run-20261128-r1-codex/score/E8_RESULTS_20261128.json`（SHA-256 `5111298bd48c33cc67f88810fc86fb4b84176c549f602eab523a359e9716f55e`）。

| 組別 | 跟對率 | 錯人 s | 其中錯鏡 s | 失聯 s | 盲區誤鎖 s | 決策點正確 / 116 |
|---|---:|---:|---:|---:|---:|---:|
| `B1` | 75.34% | 130.2 | 84.4 | 138.4 | 117.2 | 62 |
| `B1 + FIRST_RED` | 63.65% | 320.6 | 241.6 | 75.4 | 193.4 | 56 |
| `B1 + NEAREST_RED` | 74.61% | 199.6 | 115.0 | 76.8 | 192.2 | 58 |
| `B1 + laya_text@L2` | 56.99% | 382.6 | 305.8 | 83.6 | 194.0 | 43 |
| `B1 + laya_typed@L2（探索性）` | 53.89% | 431.0 | 312.4 | 71.4 | 199.0 | 42 |
| `B1 + laya_typed@L2（實測延遲）` | 54.13% | 420.2 | 294.0 | 79.6 | 191.8 | 46 |
| `B1 + Qwen 3B@L2` | 56.17% | 111.6 | 77.6 | 365.8 | 86.4 | 68 |
| `B1 + Qwen 7B@L3` | 59.80% | 366.4 | 259.2 | 71.6 | 196.6 | 42 |

- 實測延遲：`laya_typed@L2` 在 Colab L4 上 p50 `41 ms`／p95 `44 ms`（524 次詢問，33/427 SELECT 過期，首筆 11.433 s）；`Qwen 7B@L3` 推論紀錄 p50 `1.057 s`／p95 `1.201 s`。

### 4.4 視覺輪巡與換看圖模型（E8b；3 段、可見 120 秒）
> **必標口徑：單點選人／離線評分，不是追蹤閉迴路。** 每秒跟對率是把模型每秒的選擇直接當成顯示結果（RT-DETR 框人、不經規則追蹤器）。
> 來源：`report/data/e8_vega_results.json`（Vega：`r2`；換模型：`e8b`）；#834、#837（`df526abc`）。

| 組別 | 單次選人（2 個以上候選 119 次） | 單尾 p | 判定 | 每秒跟對率 | 端到端 p95 |
|---|---|---|---|---:|---|
| `B1` 規則（同時點） | — | — | 基準 | 65.8% | — |
| Vega 0.8B（本機） | 全部棄答；開環診斷選擇命中 50/119 | — | `STOP` | 20.0%（棄答時沿用上一個框） | 約 0.51 s（實測） |
| Qwen2.5-VL-7B（本機） | 46/119 | 0.298 | 不可用於選人 | 38.3%（假設即時） | 約 2.2 s（實測，Colab L4） |
| OpenAI `gpt-6.1-terra`（雲端） | 102/119 | 4.89e-36（Holm 通過） | 可用於選人 | 85.8%（假設即時） | 約 5.2 s（跨硬體估計） |

- 對照值：亂猜期望 43.15、固定選第一框 58。
- OpenAI 組：249 次呼叫，ApiGuard 帳本估計約 USD 0.4495；API 回應 p95 約 5 秒。
- Qwen 7B 端到端 p95 約 2.2 秒是實測值；把實測延遲序列代入「同時只送一個請求」的 1 Hz 排程**模擬**（非實跑觀察），送出 57 次、其中 56 次過期，另跳過 69 次。實際延遲下的跟對率未實測。
- OpenAI 的 85.8% 是答案即時送達時的數字，**實際能否勝過規則未驗證**；只有 3 段劇本。

---

## 5. 已知限制與待辦項目

1. **E6 R9 限制：**
   - **分層缺失（與未執行分開）：** `TRUE_DEPARTURE` **樣本中無此分層，不報數字（X2）**。
   - **未執行／未計算：** `single_dp_acc` **未執行（X12，#765）**（不得寫為 `n=0`）；S3／S4 **未計算（X13，#765，P1/P2 不受影響）**；`SIMLIVE_K1` 未執行（D403）。
   - **檢定力與種子：** M=12 檢定力有限（P1「無法判斷」不等於「無差異」）；X8 中 S04／S07 無種子，配對差依構造為 0。
2. **E7 題目設計限制：** E7 為無狀態快照，缺少目標顏色、上一位置、鏡頭連通與圖片，無法單獨回答「Agent 是否可能優於規則」，僅說明該題目設計下本機模型輸給規則。
3. **E8 r1 限制與待辦（D422）：**
   - 目前標為**探索性；獨立複核 #782（#810）已合併 c00559d6；laya B／C 重播依 D423 延後**。獨立複核涵蓋單點、順序偏差與閉迴路追蹤時間（`docs/operations/E8_R1_INDEPENDENT_20261129.md`）；假設檢定、提早切對表與重新推論未複核。延後的 laya B／C 是測跨鏡 SELECT 多等一次新觀測確認是否減少錯鏡。
   - Qwen 7B 的 L0 僅完成 `p0`、探索性 `L3F` 因記憶體不足跳過；E8 r1 的實測延遲閉迴路只有 `laya_typed@L2`，Qwen 3B／7B 仍缺（E8b 另量到 Qwen 7B 在視覺選人題目的端到端 p95 約 2.2 秒，但那裡的跟對率仍是假設即時的離線評分）；laya 截斷稽核未取得實際 tokenizer（`UNKNOWN_NO_TOKENIZER`）。
4. **E8b 限制：** 只有 3 段劇本；是單點選人／離線評分，把看圖選人接回追蹤的問題仍在。
5. **硬體與合成資料限制：** 實驗在合成場景執行；Colab Pro GPU 延遲 ≠ 本機 demo 延遲；Windows RTX 3060 僅作煙霧測試。凍結資料包 MANIFEST SHA-256：`4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98`。
