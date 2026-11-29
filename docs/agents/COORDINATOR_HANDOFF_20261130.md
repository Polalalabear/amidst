# 協調者交接 2026-11-30

> 寫入者：協調子 session（Claude Opus 5.5 / low），接手 `COORDINATOR_HANDOFF_20261129b.md`（#830）之後的協調對話（context 用滿）。**新的協調對話全程用繁體中文回覆**（D255）。
> 下一個決策號：**D447**（D446 已由 #840／#841 用於 Codex CLI 規則）。決策記在 #93 留言，更新紀錄追加到 #674。
> 現況：`main` @ `c0377ace`；8785 pin `85bdf6ce`（D438，由前一個協調對話的終端機分頁前景執行，**不要動 8785 與 `~/amidst`**）。

## 0. 先讀
1. 本文件。
2. #93 本文（2026-11-30 重寫，只列未完成項目）與留言 D436–D445；舊本文封存在 #93 留言 7259515516。
3. CLAUDE.md「Neon through the agy CLI」（D429）。無頭模式下 Neon 只能用 `allow` 裡的指令；審查程式 PR 時常需要 `grep`／`sed` 以外的指令而被擋（本輪 #837 兩次空產出），brief 要寫明「只用 gh 指令、不寫檔」。

## 1. 本輪已完成（2026-11-29 晚～11-30）
- **#835** PROGRESS 補列 #784–#834＋清理總帳＋8785 換 pin 收據：Neon APPROVE，合併 `44e00268`。
- **#837** E8b 視覺輪巡（#834）：CI 原本失敗在 `tests/q1q5/test_agent_providers_wp3.py` 白名單；`e8b_vispatrol.py` 只用 `agent_providers` 的傳輸函式與 URL 常數、付費呼叫經 `ApiGuard.run`，補進白名單（`02ff9dd5`）。Opus 審查 GT 隔離、ApiGuard、Poisson-binomial 與 Holm，APPROVE，合併 `df526abc`。#834 關閉。
- **E8b 結果**（`report/data/e8_vega_results.json` 的 `e8b` 鍵）：OpenAI gpt-6.1-terra 單次看圖選人 102/119（亂猜期望 43.15、固定第一框 58，p = 4.89e-36，Holm 通過）判定可用於選人，249 次呼叫 0.4495 USD；Qwen2.5-VL-7B 46/119（p = 0.298）判定不可用；Vega 已停（50/119）。**這是單點選人，不是追蹤閉迴路。**
- **#833** 論文 LaTeX 版＋成果摘要＋E8b 回填（4.7.4 節、表 4.13、摘要、第五章、資料包 `E8B.*` 21 鍵；docx 與 PDF 重出，55 頁、98 個標籤一致）：Neon APPROVE，合併 `d19edce7`。
- **#831** 海報與簡報（單段結論、E8b 一句、不加粗，新測試 `test_poster_and_slides_quote_the_e8b_results`）：Neon APPROVE，合併 `c0377ace`。
- **資料包** `~/Downloads/amidst/amidst_資料包_20261130/`（64 檔、14 MB）與 zip（10,376,585 bytes，SHA-256 `b1beac9131c704b7659b76f5b9ecda46e29b6e87dfd7bf2ed06b15e63014bdfe`），由 `main` `c0377ace` 的 `report/` 複製；`說明.md` 寫明 Canva 匯入 PDF＋SVG、不做 pptx。brief 裡說的舊資料包 `amidst_資料包_20261129/` 在本機找不到（UNKNOWN：可能已清掉或沒建在該路徑），所以沒有可保留的舊版。
- **汰舊**：Neon 盤點 23 個 open issue；關閉 #789（#794 `52b80c82`）、#803（#804 `f29d5bc2`）、#834（#837 `df526abc`），其餘 18 個保留、#93／#674／#479 常駐。#93 本文重寫，PROGRESS 更新 7 列（本 PR）。
- **可刪分支** 39 個（`compare main...<branch>` 的 `ahead_by` 全為 0、都有已合併 PR），刪除指令已給使用者（#93 D445）；Claude 沒有刪。

## 2. 所有工作（依類型）

### 2.1 研究紀錄與報告
| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| FEAT-REPORT（#734） | 海報、簡報、論文 docx＋LaTeX、資料包、使用者資料夾 | #831、#833 已合併；資料夾 20261130 已建 | 等使用者看資料夾決定是否收尾關閉 #734；論文封面與誌謝自填欄位仍空白（使用者填） |
| E8 epic（#780） | E8 全部子實驗 | r1、Vega、E8b 完成 | 文字 laya B／C、116 點 A/B、Qwen 重跑延後（D423） |
| 看圖選人接回追蹤 | 新實驗設計（若要做） | 未開始 | E8b 只證明單點選人可行；雲端 API p95 約 5.1 s，OpenAI 組端到端 p95 約 5.2 s 是**跨硬體估計**（Colab L4 的 RT-DETR 偵測端 p95 0.138 s 加 Mac 的 OpenAI API p95，見 `e8_vega_results.json` 的 `e8b.groups.OAI.expansion.latency_note`），仍超過 1 s 門檻。要做須先開 issue、預先登記，並決定「何時採用」 |
| E8 GPT 正式實跑（#781） | L0–L4 GPT 組 | 實作已合併 | 延後（D423） |
| E7（#727）、FEAT-EXP-RUN（#732）、#765 | 缺口清單、§3.2 補跑 | 主體由 E8 取代 | deferred |

### 2.2 8785 Demo（紅衣 B1）
| 項目 | 進度 | 卡點 |
|---|---|---|
| #735 FEAT-LIVE-FINISH | #826、#828 已合併並換 pin `85bdf6ce` | 藍衣、Agent 預設啟動延後 |
| #762 B-05／r005 8CAM | deferred（D411） | 主線結束再拉；換 pin 要使用者核准 |

### 2.3 LIVE（8791）
#589（R-4／R-5 未過）、#676（藍衣原事件 UNKNOWN）、#675（Agent 預設啟動）、#566（A/B 實機 PARTIAL）、#672（探索性，等 #676）都 blocked；#795 deferred。全部延後（D423）。

### 2.4 流程與整理
- **磁碟**：約 8 GiB。scratchpad 本輪 clone 與 venv 會在本 session 結束時刪除。
- **分支刪除**：39 個已合併分支等使用者執行刪除指令（D445）。另有 5 個分支不在清單：`claude/docs-handoff-20261124`（ahead 1）、`claude/docs-handoff-20261128b`（ahead 2）、`claude/feat-e4`（ahead 3，E4 證據，保留）、`claude/feat-e8`（ahead 2，含 laya B/C 實作）、`mainline/q1q5`（凍結歷史）。
- **重現包**（#733、#728、#740）：deferred（D407）。
- **更新測試文件**：等使用者確認整體無誤。

## 3. 代理分工
- **Claude**：主做；協調對話規劃、決策、Opus 裁定複雜程式碼。
- **Neon**（agy）：審查、合併（APPROVE＋CI 綠，複雜程式碼除外）、盤點。只用 gh 的審查最穩。
- **Codex CLI**（D446，#841）：Neon 沒額度時由 Claude 直接呼叫 `codex exec`。本機 CLI 需 ≥ 0.172.0（0.154.0 時 `gpt-6.2-sol` 回 model_not_found，已用 Homebrew 升級）；用 `-m gpt-6.2-sol`、工作區設在 scratchpad、`-s workspace-write -c sandbox_workspace_write.network_access=true`。#839 由它審查（NEEDS_CHANGES 三點已修正後複審）。
- **Codex**：使用者轉貼派工；目前沒有進行中的 PR。

## 4. 子 session
- 前一個協調對話持有 8785 的終端機分頁，**不要封存或刪除**，直到 8785 改由別處啟動。
- 已完成、可封存：`sync-93-progress`、`poster-conclusion-831`、`demo-video-3min`、`e8b-colab-834`；`gate-pin-85bdf6ce` 閒置（gate 已完成）。
