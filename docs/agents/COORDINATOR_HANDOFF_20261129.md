# 協調者交接 2026-11-29

> 寫入者：協調對話（Claude Opus 5.5 / high），接手 `COORDINATOR_HANDOFF_20261128.md`（`20261128b` 的 PR #791 已關閉，內容併入本文件）。**新的協調對話全程用繁體中文回覆**（D255）。
> 下一個決策號：**D426**。決策記在 #93 留言，更新紀錄追加到 #674。
> 交接原因：context 約 80%（D420）。週額度 14%（2026-12-06 09:00 +08 重置）。

## 0. 先讀
1. 本文件。
2. #93 留言 D422–D425（排程、交付規格、#810 裁定、Vega r1 暫定判讀）。
3. `docs/specs/REPORT_DELIVERABLE_SPEC.md`：海報與報告格式的暫定最終版（D424，#813）。
4. `docs/operations/E8_VEGA_VISUAL_PATROL_DECISION_20261129.md`（#812 分支）和 `docs/operations/VEGA_R1_RECORDED_WORKBENCH_AUDIT_20261129.md`（#822 分支）。

## 1. 使用者本輪要驗收的
- 海報、簡報、論文式報告、圖片和完整實驗數據資料包（含 Vega 新實驗）。
- 功能完整的紅衣 B1 Demo（藍衣延後）：查詢 → 查找 → 追蹤 → 換鏡 → 回看；自然語言搜尋要真的能用（規則／API 可切換、時間段打字、超出範圍要通知）。
- 問題的回答（Vega 資料分析與下一步、工作台問題原因與改法）、新的實驗包、進度、派工狀況。
- 規格文件的更新與合併不用再經過使用者（D424）；換 8785 pin、付費超額、刪除資產仍要問。

## 2. 所有工作（依類型）

### 2.1 研究：Vega 視覺輪巡（#811，最優先）
| 項目 | 進度 | 卡點 |
|---|---|---|
| r1 Colab 實跑 | 已跑。LOCAL `local/evidence/e8-vega-20261129/`，zip SHA-256 `f9a35d4ec753cc0073ee2fbc20313625a7b5d38cf0c9620972dd91b0a79813bc` | 129 次呼叫有 119 次棄答、沒有套用（原始 choice 命中 58/119）。表面數字跟對 24/120 對 B1 79/120，暖機端到端 p95 0.656 s。**效度待查**（#812 審查標「影響實跑」：題目 256 token 截斷、機率欄位名稱不符等） |
| r1 效度查證、修正、r2 實驗包 | session `e8-vega-811`（`local_bb11a796-1d04-4263-9e2b-a3345225f929`，Opus high）進行中 | 交付 r2 pack、Colab 步驟、`report/data/e8_vega_results.json`；#822 由它審查 |
| PR #812 | Draft，Sonnet 審 NEEDS_CHANGES（4 項影響實跑，加上續跑指紋） | 由 `e8-vega-811` 修 |

### 2.2 8785 Demo（紅衣 B1）
| 項目 | 進度 | 卡點 |
|---|---|---|
| 8785 服務 | 用 pin `5727fc9a` 在終端機分頁 c2 執行中（使用者已刪 `.keep`） | 換 pin 要使用者核准 |
| #817（紅衣候選）、#823（重鎖、播放起點、自然語言中段查詢） | session `recorded-workbench-track`（`local_e1c84a02-5bf6-4738-a79e-d05f601f4907`，Opus high）審查、解衝突、補修中 | 使用者回報的 6 項問題見 #93 D425；重點是紅衣藍褲換人要歸因到 RT-DETR 或 HSV（Codex #822 初判：HSV 只取上半身，同為紅衣就算相容，屬規則問題，可修；缺框屬 RT-DETR，只記錄） |
| AC1–AC8 | #807 `b8848efc` 已合併（候選 `5d712cc1`）；G1–G11 缺口清單在 #735 | 修完重跑 gate，截圖給使用者，再換 pin |

### 2.3 報告線
| 項目 | 進度 |
|---|---|
| 規格入庫 | #813 已合併 |
| 海報（左三右二）＋9 頁簡報 | #805 `823fbeb0`、#814 `d13f3151` 已合併；Vega 欄位待填；open-slide 未實跑 |
| 論文式報告 docx＋資料包 | #815 `86adc939`、#816 `5f98a88d` 已合併；Vega 段落待填；沒有 soffice，未做 PDF 版面檢查 |
| 使用者要自己填的 | 封面學校、系所、指導教授、學生姓名與學號；誌謝人名；封面日期；Word 按 F9 更新目錄 |
| Vega 回填 | 等 `report/data/e8_vega_results.json`；報告 session `local_df7c205a-7cb1-407b-8687-2cb847de5161`、海報 session `local_4019786f-7505-44de-b9d3-b8d50adac414` 有背景可續用 |

### 2.4 其他 PR
- 已合併：#804 `f29d5bc2`、#802 `13ef9e8a`、#798 `3a46dff2`、#794 `52b80c82`（Opus 裁定，ENTRY 補掃預設關閉）、#800 `0888d817`、#796 `5e4c7a10`（設計通過，實作延後）、#806 `13462703`、#807 `b8848efc`、#808 `3b863421`、#810 `c00559d6`（D424 裁定：r1 單點主組 L1、設計主組 H2 未檢定、L2 探索性）、#785 `5d712cc1`。
- 待 Codex 補修：#809（1 項）、#788（1 項，GPT 正式實跑延後）。
- 已關閉：#791（CI 紅，被本文件取代）。

### 2.5 延後（D423）
LIVE 藍衣與 #589／#574 接回、LIVE Agent 預設啟動、跨平台從零重現（#728、#733）、`local/` 實際清理、#795 runtime 投影、#765、#762、#675、文字 laya B/C（`b805ecd9`，事前門檻保留）、116 點圖文 A/B、Qwen 重跑、GPT 正式實跑。

## 3. 代理分工
- **Claude**：主做（D417、D424）。協調對話只做規劃、決策、brief、審查判定。
- **Neon**：可以在本機用 `agy` 呼叫，使用者已登入。無頭模式要加 `--settings '{"permissions":{"allow":["command(gh *)","command(gh)"]}}'` 才能用 `gh`，`--mode auto` 這個帳號不能用。不要用 `--dangerously-skip-permissions`。適合做 GitHub 複審、狀態更新、報告回填。範例紀錄：#808、#810 由 Neon 複審合併。
- **Codex**：使用者轉貼派工文字；目前沒有進行中的派工。等工作台 session 回報後，發回需要 Codex 做的部分，以及 #809、#788 的補修。

## 4. 本機清理（使用者執行刪除）
Codex 清單（2026-11-29）經協調者審核的建議：
- **現在可刪**：`.pytest_cache/` 和 `__pycache__/`、`.DS_Store`；demo state 裡的 `dependency-check-*`（排除目前 8785 正在用的 run 目錄）；`local/archive/` 底下 3 個空目錄；`local/e8-colab-r1-codex.dDob66/`（168 MiB，乾淨的 clone，分支都已推上 GitHub，對應 PR 已合併）；`~/Downloads/` 裡的 E8 r1 與 Vega 輸出 zip（LOCAL 已有副本，SHA 相同）。
- **#823 合併後再刪**：`local/codex-recorded-audit-20261129.NjCDIP/`（235 MiB，乾淨的 clone，分支已推）。另外要提醒 Codex：clone 要放 scratchpad，不要放 `~/amidst/local/`。
- **瀏覽器測試結束後再刪**：`tests/browser/core-preview/node_modules/`。
- **保留**：`.local/demo-cache/uv/`（8785 離線重啟需要）、`local/uv-cache/`（離線重現需要）、三個 E8／Vega zip（上傳收據 SHA 被文件引用；r2 交付後再評估）、Neon 資料包、`.venv`、pin 證據、原始資產。
- **文件**：`docs/index/CLEANUP_LEDGER.md`、`local/README.md`、`human_review/README.md` 的修正併到下一個文件批次。

## 5. 子 session
- 進行中：`e8-vega-811`、`recorded-workbench-track`（見上）。
- 已封存：本輪已完成的審查與交付 session。
