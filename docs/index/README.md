# 程式碼與文件索引

**口試簡報 v18.1** · [使用與手動修改手冊](../operations/ORAL_PRESENTATION.md) · [下載播放包](../../report/slides/Amidst-oral-v18.1.zip) · [閱讀 PDF](../../report/slides/amidst_oral_slides.pdf) · [簡報檔案目錄](../../report/slides/README.md)

[自己改簡報或交給其他助理](../operations/ORAL_HANDOFF.md) · 含可複製的交接指令、私人筆記備份和驗收清單。

其他 HTML 簡報可參考[獨立講者控制台接用手冊](../operations/ORAL_SLIDES_PRESENTER_CONSOLE_20261206.md)。口試版已內建 Shift+P。

完整解壓後，用 Chrome 開 `index.html` 播放、按 Shift+P 開講者窗，或開 `editor.html` 修改。私人講稿只留本機。

## 執行入口
原檔：docs/index/DEMO_INDEX.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 8785 的正式 pin 綁定資料和版本，依核定 checkout 選啟動指令。啟動器執行 `scripts/serve_demo_integration.py`，`/workbench-v2/` 讀 `GET /api/q_bootstrap`。 [現行 pin 與啟動入口](../operations/DEMO_8785_PIN.md#1-目前-pin) · [組合來源與重建](../operations/RECORDED_DEMO_UPGRADE_20261205.md#時間軸修正的獨立組合)
2. 8791 展示延後，已有規則 A／B 操作、`/track/start`／`/track/candidates`／`/track/reselect`／`/track/pick` 等介面。 [A/B 收據](../operations/LIVE_AB_HANDOFF_20261118.md)
3. Gateway 經 `state/agent-gateway/` 檔案佇列，由 `launchers/start_agent_gateway.command` 啟動，不佔獨立 HTTP 埠。

## Q1–Q5 程式入口
原檔：docs/index/CODE_DOC_MAP.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

4. API 資料流由 [產品規格](../specs/Q1Q5_PRODUCT_SPEC.md) 定義。Q1 查鏡頭、Q2 找人、Q3 解析、Q4 在場證據、Q5 換鏡分別對應 `q1`／`q2`／`q3_parse`／`q4_evidence`／`q5`，工作台從 `q_core_track` 取得追蹤主視角。前端在 [workbench-v2](../../frontend/workbench-v2/)，測試在 [tests/q1q5](../../tests/q1q5/) 和 [real-e2e](../../tests/browser/ui-redesign/real-e2e.mjs)。
5. E 系列的判定在 [實驗資料包](../../report/data/README.md)，N 系列在 [追蹤研究](../../report/tracker/)，D 系列與 #93、#889 的清理記錄在 [任務板](https://github.com/Polalalabear/amidst/issues/93) 及 [整理總帳](CLEANUP_LEDGER.md)。

## 研究、驗收與目前工作

- [進度導覽（12 月 5 日快照）](../operations/Q1Q5_PROGRESS.md)按主題收錄 issue 和 PR。最新分工與 CI 快照見[工作板](https://github.com/Polalalabear/amidst/issues/93)，逐次交件見[更新紀錄](https://github.com/Polalalabear/amidst/issues/674)。核對合併前請開啟各 PR 的 Checks，確認最新提交。
- [研究總整理](https://github.com/Polalalabear/amidst/pull/938)、[B1 百分比與 Q1–Q5](https://github.com/Polalalabear/amidst/pull/944)、[模型與驗收證據](https://github.com/Polalalabear/amidst/issues/949)說明評分分母和證據範圍。
- 比較模型時分開閱讀[延遲縮放重播](https://github.com/Polalalabear/amidst/pull/940)、[開源模型校準](https://github.com/Polalalabear/amidst/issues/941)與[OpenAI 全量實答](https://github.com/Polalalabear/amidst/issues/950)。另見 [Agent 與空間先驗消融](https://github.com/Polalalabear/amidst/issues/948)、[Vega-U 診斷](https://github.com/Polalalabear/amidst/issues/947)及[換鏡事件評估](https://github.com/Polalalabear/amidst/issues/952)。
- 口試材料包含[技術報告](https://github.com/Polalalabear/amidst/pull/923)、[問答](https://github.com/Polalalabear/amidst/pull/915)、[現行口試簡報與下載](../../report/slides/README.md)、[使用與修改手冊](../operations/ORAL_PRESENTATION.md)、[早期十二分鐘規格提案](https://github.com/Polalalabear/amidst/pull/935)與[圖表](https://github.com/Polalalabear/amidst/pull/945)。連結含進行中的工作，正式展示版本以本頁的 pin 文件為準。

## 歷史入口
原檔：docs/index/README.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

6. Phase 1 只保留 [資料索引](../../data/README.md) 的入口（非現行程式對照已刪，見[清理帳本 §8](CLEANUP_LEDGER.md)）。
