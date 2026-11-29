# 協調者交接 2026-11-29b

> 寫入者：協調對話（Claude Opus 5.5 / high），接手 `COORDINATOR_HANDOFF_20261129.md`（#824）。**新的協調對話全程用繁體中文回覆**（D255）。
> 下一個決策號：**D430**。決策記在 #93 留言，更新紀錄追加到 #674。
> 交接原因：使用者指示換對話。週額度約 23%（2026-12-06 09:00 +08 重置）。

## 0. 先讀
1. 本文件。
2. #93 留言 D426–D429。
3. `docs/specs/REPORT_DELIVERABLE_SPEC.md`（海報、報告格式）。
4. CLAUDE.md「Neon through the agy CLI」（D429）：Neon 可以由 Claude 在 Bash 直接呼叫，能做 Claude 能做的事。

## 1. 本輪已完成
- **8785 換 pin 到 `0c4906d4`**（D427）：使用者核准；gate `local/evidence/gate-pin-20261129-0c4906d4/RESULT.txt`（SHA-256 `fd03b8c5…c3c4`，25 行 PASS）。8785 由前一個協調對話的終端機分頁「8785 demo」前景執行（`start_445_demo.command --port 8785`）；**關掉那個對話的分頁會停掉 8785**，要重啟照 `docs/operations/DEMO_8785_RESTART_20261129.md`。之後 main 又合併了 #826 以外的修正（#828 `0685b8c6`），8785 仍跑 `0c4906d4`，換 pin 要另跑 gate、使用者核准。
- **Vega 線停止**（D428）：#812 合併 `2e14db1c`。r2 有效，2 個以上候選的 119 輪全部棄答，觸發預先宣告的停止規則；選擇接近亂猜（50/119，亂猜 43）。延遲有效：暖機端到端 p50／p95 0.489／0.510 s，週期 0.6 s。不做 r3。
- **合併**：#817 `4e544b8c`、#823 `0c4906d4`（預錄工作台 6 項問題，歸因表 #819）、#812 `2e14db1c`、#809 `59078c79`、#788 `578b3f8e`（D426：L1–L4 effort medium、輸出上限 1024；正式實跑仍延後）、#828 `0685b8c6`（Spotlight 事件時鐘、查無資料提示）。後四個由 Neon 審查合併。
- **清理**：所有已封存的對話已刪除（527 個）；`local/archive/` 3 個空目錄、`local/codex-recorded-audit-20261129.NjCDIP/`、Downloads 的 Vega r2 zip 已刪。
- **CLAUDE.md**：加 Neon／agy 用法（D429，PR #830，本文件同一 PR）。

## 2. 所有工作（依類型）

### 2.1 報告線（使用者驗收重點）
| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| 海報＋簡報 Vega 回填 | 海報、簡報 PDF 補 Vega 結果；修 `poster_figures.load_vega` 配合 `report.e8_vega_results.v1`／COMPLETE（tests/report 4 個失敗的真因） | session `poster-slides-d424`（`local_4019786f-7505-44de-b9d3-b8d50adac414`）進行中，分支 `claude/feat-report-vega-poster` | 它會向 `local_34214d4b…`（前一個協調對話）回報；新協調者要用 SendMessage 請它改向自己回報 |
| 論文報告＋資料包 Vega 回填 | 第四章加 Vega 一節、第五章結論、資料包列 Vega，重出 docx | session `report-paper-d424`（`local_df7c205a-7cb1-407b-8687-2cb847de5161`）進行中，分支 `claude/feat-report-vega-paper` | 同上 |
| 使用者自填 | 封面學校、系所、指導教授、姓名與學號、誌謝、日期；Word F9 更新目錄 | 未做 | 等回填完成 |

兩個 session 的檔案範圍不重疊：海報管 `report/poster/**`、`report/slides/**`、`report/figures/poster_figures.py`、`manifest.json`、`FIGURES.md`、`tests/report/test_poster_figures.py`；報告管 `report/paper/**`、`report/data/build_data.py` 與產物、`report/README*.md`、`tests/report/test_report_skeleton.py`。PR 開好後交 Neon 審查合併。

### 2.2 8785 Demo（紅衣 B1）
| 項目 | 進度 | 卡點 |
|---|---|---|
| #826（#825 室內跨鏡位移檢查，Codex） | Neon 審查 **NEEDS_OPUS**（PR 留言 7254888274）：① B4-1 換鏡分岔（基線 15 筆、候選 15 筆只重疊 10 筆）文件沒說明，表格缺 `r_from／r_to／limit`；② `projection_radius` 無上限、`t=80 m` 斷崖，A4-1 11.2 s W2→W1 9.87 m 仍放行；③ 缺擾動投影失效與 provenance 欄位的測試；④ `CROSS_CAMERA_PROJECTION_UNKNOWN` 寫明是拒絕 | **新協調者做 Opus 裁定**（讀 `service_core_track.py:64-92` 與文件表格）；要求補修的話發回 Codex |
| 換 pin 到含 #826、#828 的新 main | 未開始 | #826 裁定後，請 Codex 或子 session 跑 gate，截圖給使用者核准 |

### 2.3 研究與系統整合
- **Qwen／Laya／API／規則的系統定位**（已回答使用者，待使用者決定是否實作）：規則 B1 是 Q5 每格追蹤與換鏡的唯一決策者與退路；API 用於 Q3 解析（已做）和 Q4「規則拿不準時的第二意見」（非同步、只當建議、要過期）；Laya 不進系統（快但不準，Vega 已停）；Qwen 7B 不進 demo，最多當 API 不可用時的本機替代，需先驗證。若使用者要做，開新 issue 實作「Q4 第二意見」路徑。
- 延後項照 D423（LIVE 藍衣、Agent 預設啟動、跨平台重現、L1 閉迴路補跑、GPT 正式實跑等）。

### 2.4 流程與整理
- **issue 狀態清理**：#782、#589、#811、#781、#574 的 PR 都已合併，但仍是 OPEN 且掛 `needs-claude-review`／`ready`；#827、#825 也掛著。請 Neon（Haiku 等級的雜務）逐一核對後更新標籤、關閉已完成的（#574、#589 有 R-4 未通過的限制，關閉前寫明延後到哪個 issue）。#735 epic 保留。
- **#93 工作清單本文與 `Q1Q5_PROGRESS.md`**：本輪的 PR／issue（#809–#830）還沒批次補進去。
- **磁碟**：剩約 7.8 GiB，低於開第三個寫檔 session 的 9 GiB；現在兩個寫檔 session（報告、海報）。
- `~/Downloads/e8-run-20261128-r1/`（21 MB）是 E8 r1 原始輸出在 Mac 上唯一的一份，**不要刪**；要清理就先搬進 `local/evidence/`。
- 可刪：`local/data/demo-owned-v1/state/` 底下測試殘留的 state 目錄（刪前先排除 8785 正在用的 run 目錄）。

## 3. 代理分工
- **Claude**：主做；協調對話規劃、決策、Opus 裁定。
- **Neon**：用 `agy` 直接呼叫（CLAUDE.md D429）；審查、合併（APPROVE＋CI 綠，複雜程式碼除外）、狀態同步、回填。本輪的 4 個審查可以平行跑，指令範例在本輪 scratchpad 已驗證。
- **Codex**：使用者轉貼派工；目前在等 #826 的裁定。

## 4. 子 session
- 進行中：`poster-slides-d424`、`report-paper-d424`（見 2.1）。
- 已完成、可封存：`e8-vega-811`（`local_bb11a796-1d04-4263-9e2b-a3345225f929`）、`recorded-workbench-track`（`local_e1c84a02-5bf6-4738-a79e-d05f601f4907`）。
- 前一個協調對話 `local_34214d4b-2138-4a62-974b-b90ddb9988a4`：持有 8785 的終端機分頁，**不要封存或刪除**，直到 8785 改由別處啟動。
