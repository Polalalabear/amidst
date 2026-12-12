# 程式碼與文件索引

**口試簡報 v19** · [使用與手動修改手冊](../../report/slides/ORAL_PRESENTATION.md) · [下載播放包](../../report/slides/Amidst-oral-v19.zip) · [閱讀 PDF](../../report/slides/amidst_oral_slides.pdf) · [簡報檔案目錄](../../report/slides/README.md)

[自己改簡報或交給其他助理](../../report/slides/ORAL_HANDOFF.md) · 含可複製的交接指令、私人筆記備份和驗收清單。

其他 HTML 簡報可參考[獨立講者控制台接用手冊](../../report/slides/ORAL_SLIDES_PRESENTER_CONSOLE_20261206.md)。口試版已內建 Shift+P。

完整解壓後，用 Chrome 開 `index.html` 播放、按 Shift+P 開講者窗，或開 `editor.html` 修改。私人講稿只留本機。

文件放哪裡、怎麼新增修改：[文件新增與修改處理清單](DOC_PLACEMENT_RULES.md)。研究紀錄索引：[docs/evaluation](../evaluation/README.md)。

## 執行入口
原檔：docs/index/DEMO_INDEX.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 8785 的正式 pin 綁定資料和版本，依核定 checkout 選啟動指令。啟動器執行 `scripts/serve_demo_integration.py`，`/workbench-v2/` 讀 `GET /api/q_bootstrap`。 [現行 pin 與啟動入口](../operations/DEMO_8785_PIN.md#1-目前-pin) · [組合來源與重建](../operations/RECORDED_DEMO_UPGRADE_20261205.md#時間軸修正的獨立組合)
2. 8791 展示延後，已有規則 A／B 操作、`/track/start`／`/track/candidates`／`/track/reselect`／`/track/pick` 等介面。 [A/B 收據](../live-mode/LIVE_AB_HANDOFF_20261118.md)
3. Gateway 經 `state/agent-gateway/` 檔案佇列，由 `launchers/start_agent_gateway.command` 啟動，不佔獨立 HTTP 埠。

## Q1–Q5 程式入口
原檔：docs/index/CODE_DOC_MAP.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

4. API 資料流由 [產品規格](../specs/Q1Q5_PRODUCT_SPEC.md) 定義。Q1 查鏡頭、Q2 找人、Q3 解析、Q4 在場證據、Q5 換鏡分別對應 `q1`／`q2`／`q3_parse`／`q4_evidence`／`q5`，工作台從 `q_core_track` 取得追蹤主視角。前端在 [workbench-v2](../../frontend/workbench-v2/)，測試在 [tests/q1q5](../../tests/q1q5/) 和 [real-e2e](../../tests/browser/ui-redesign/real-e2e.mjs)。
5. E 系列的判定在 [實驗資料包](../../report/data/README.md)，N 系列在 [追蹤研究](../../report/tracker/)，D 系列與 #93、#889 的清理記錄在 [任務板](https://github.com/Polalalabear/amidst/issues/93) 及 [整理總帳](CLEANUP_LEDGER.md)。

## 研究、驗收與目前工作

- [進度導覽（12 月 5 日快照）](../operations/Q1Q5_PROGRESS.md)按主題收錄 issue 和 PR。最新分工與 CI 快照見[工作板](https://github.com/Polalalabear/amidst/issues/93)，逐次交件見[更新紀錄](https://github.com/Polalalabear/amidst/issues/674)。核對合併前請開啟各 PR 的 Checks，確認最新提交。
- [B1 百分比與 Q1–Q5](https://github.com/Polalalabear/amidst/pull/944)、[模型與驗收證據](https://github.com/Polalalabear/amidst/issues/949)說明評分分母和證據範圍。
- 比較模型時分開閱讀[延遲縮放重播](https://github.com/Polalalabear/amidst/pull/940)、[開源模型校準](https://github.com/Polalalabear/amidst/issues/941)與[OpenAI 全量實答](../engineering/OPENAI_FULL_950.md)。另見 [Agent 與空間先驗消融](../evaluation/TRACKER_AGENT_DT_FACTORIAL_20261205.md)（數位孿生空間先驗，DT）、[Vega-U 與 DT 退化診斷](../evaluation/TRACKER_VEGA_DT_DIAGNOSIS_20261205.md)、[追蹤覆蓋與觀測上限](../operations/TRACKER_COVERAGE_CEILING_20261205.md)（盤點 28 段凍結偵測與觀測上限、兩段無種子缺口 246 ticks 及各組錯誤分桶）及[換鏡事件評估](https://github.com/Polalalabear/amidst/issues/952)。
- **預設與範圍**：系統與正式展示預設仍為規則 B1（Agent 模式預設關閉，版本以本頁 pin 文件為準）。上述追蹤器與模型結果屬同批 28 段合成影像（16 家族）的離線比較，混有預先登記門檻（如 #950 的 `tau=0.5`）與探索性分析，不外推至真實影像或未見場景。
- **近期 28 段重播摘要**（完整 95% CI 見[專案總覽](../../README.md#研究現況與結論)與各報告）：
  - [OpenAI 全量實答](../engineering/OPENAI_FULL_950.md)（1,792/1,792 對實答）：校準＋DT 相對 B1 於預先登記 `tau=0.5` 跟對 **68.77% vs 75.34%**（盲區誤鎖 14.37% vs 36.44%、可見時失聯 +11.65 pp）；探索性 `tau=0.2` 跟對 **76.57%**（與 B1 差 +1.23 pp，區間涵蓋零；盲區誤鎖 20.21%）。
  - [Agent 與空間先驗消融](../evaluation/TRACKER_AGENT_DT_FACTORIAL_20261205.md)（固定發問與實測 OpenAI N5 時序）：`tau=0.2` 五項交互作用區間皆涵蓋零；`tau=0.5` 僅可見時失聯未跨零（−2.90 pp）。
  - [Vega-U 與 DT 退化診斷](../evaluation/TRACKER_VEGA_DT_DIAGNOSIS_20261205.md)（`tau=0.2`）：留一家族自監督校準跟對 78.97%（裸接 71.72%）；再加 DT 後跟對 74.24%（−4.73 pp）、可見時失聯 16.92%（無 DT 12.06%，+4.86 pp）。
  - [Qwen2.5-VL-7B](https://github.com/Polalalabear/amidst/pull/946)（PR #946）：跟對 **78.50%**（5,450 可見格，B1 75.34%）、全片錯鎖 **9.51%**（7,058 全部格，B1 17.53%）、盲區誤鎖 **16.48%**（1,608 盲區格，B1 36.44%）。
- **時序與安全邊界**：離線重播僅計入實測或快取的模型回覆時間，尚未量測串流、擷取、排隊與介面的端到端延遲，真實部署時序與表現仍屬未知；身分一律維持 `UNCONFIRMED`，實體可通行性維持 `UNKNOWN`。
- 口試材料包含[技術報告](https://github.com/Polalalabear/amidst/pull/923)、[現行口試簡報 v19 與下載](../../report/slides/README.md)、[使用、大綱與手動修改手冊](../../report/slides/ORAL_PRESENTATION.md)、[簡報修改與交接手冊](../../report/slides/ORAL_HANDOFF.md)（早期問答、十二分鐘規格提案與圖表提案已由口試簡報 v19 取代）。連結含進行中的工作，正式展示版本以本頁的 pin 文件為準。

## 歷史入口
原檔：docs/index/README.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

6. Phase 1 只保留 [資料索引](../../data/README.md) 的入口（非現行程式對照已刪，見[清理帳本 §8](CLEANUP_LEDGER.md)）。
