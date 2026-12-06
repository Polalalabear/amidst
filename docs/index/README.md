# 程式碼與文件索引

**口試簡報 v18.1** · [使用與手動修改手冊](../operations/ORAL_PRESENTATION.md) · [下載播放包](../../report/slides/Amidst-oral-v18.1.zip) · [閱讀 PDF](../../report/slides/amidst_oral_slides.pdf) · [簡報檔案目錄](../../report/slides/README.md)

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

## 歷史入口
原檔：docs/index/README.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

6. Phase 1 只保留 [資料索引](../../data/README.md) 的入口（非現行程式對照已刪，見[清理帳本 §8](CLEANUP_LEDGER.md)）。
