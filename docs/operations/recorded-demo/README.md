# 8785 預錄展示

正式 8785 預設走 Baseline，依 [現行 pin 與啟動入口](../DEMO_8785_PIN.md#1-目前-pin) 核對。[#955](https://github.com/Polalalabear/amidst/issues/955) 的固定候選使用 54808，研究重播操作及隔離收據見 [候選 runbook](../RECORDED_DEMO_UPGRADE_20261205.md)。

開發主線與展示版本不同時，請依[獨立展示環境與 D522 復原步驟](restore-d522.md)選擇已核准的工作目錄。可先用 [`--check` 離線檢查](../../../launchers/start_pinned_demo.command)核對依賴和八鏡頭來源。

A4 研究工具列與 B4 時間軸的部署來源由兩份固定 PR 合成，來源、重建方式和同版隔離驗收見[工具列與時間軸組合](../RECORDED_DEMO_UPGRADE_20261205.md#時間軸修正的獨立組合)。

## 紅衣展示與驗收
原檔：docs/operations/DEMO_SCRIPT_ACCEPTANCE_V1.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 選 B4-1-8CAM，在 Spotlight 查「找紅衣的人 14:10:00 到 14:10:10」，對應來源 0–10 s。
2. 第一張結果卡從 CAM_W2 0.4 s 起追，2.4 s 由 W2 切 W1。
3. 可從人框起追、切多鏡、回看審核證據，再跳回原鏡頭與來源時鐘。
4. r005 的對照查詢為「101 教室／筆電」；從封面相機入口進後台。r005 為靜態來源。
## 紅衣候選與回放
原檔：docs/operations/RED_B1_DEMO_20261129.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

5. AC1–AC8 以各自候選／回放收據判讀。B-05 的 AC7 D419 通過，B4-1-8CAM 整包 recorded-session kit 未驗。
6. G1–G11 的候選執行程式為 `3323508042931a0e82eb516fd6c0046c1293ed55`，基於 `5f98a88d529a2c0856ca6bfb9f0ac862ccbd96c4`。LOCAL `local/evidence/d424-red-b1-20261129/`，250 檔／69,430,616 bytes，`SHA256SUMS` SHA-256 `73a8fc80d7172fee359a2c3f1d788d9adec249e88371d2d14e60446607002553`。 [G1–G11 與 AC 逐項](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/operations/RED_B1_DEMO_20261129.md#候選-gate-與無頭收據)

## 瀏覽器驗證
原檔：docs/operations/BROWSER_HEADLESS_20261118.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 瀏覽器自動化預設無頭。
2. 共用 helper 支援用 `--headful` 或 `AMIDST_HEADFUL=1` 顯式開窗。
3. 紅衣 gate 沿用 [Workbench 的 real-e2e](../../../tests/browser/ui-redesign/real-e2e.mjs)，從獨立候選服務無頭執行。

## 展示自有依賴
原檔：docs/operations/DEMO_OWNED_DEPENDENCIES_20261108.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 套件預設在 `local/data/demo-owned-v1`，直接執行整合服務時可由 `AMIDST_DEMO_HOME` 指定。目錄含執行狀態，整體雜湊不適用，請核對[依賴清單](../../../configs/demo_dependencies_manifest_v1.json)。
2. 用 checkout 的 `.venv` 與鎖定依賴；已驗 macOS arm64／Python 3.12.12。以 `uv sync --frozen --no-install-project --link-mode copy --no-python-downloads` 復原環境。
3. 由 [展示設定](../../../configs/demo_integration_local.json) 核對本機來源與 manifest。 [依賴檢查](../../../scripts/check_demo_dependencies.py)
4. 正式啟動先確認 [展示 pin](../DEMO_8785_PIN.md)；磁碟守門為至少 8 GiB。

## 事件名稱與來源 ID
原檔：docs/operations/EVENT_NAMES.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 正式入口依 `run_id` 對照。

   | 短名 | run_id |
   | --- | --- |
   | B-05 | `ENGINEERING_DYNAMIC_RUN_20261025` |
   | A4-1 | `ctrl-lcorr-s1-a4-5fps-v1-r004-d124-v1` |
   | B4-1 | `ctrl-lcorr-s1-b4-5fps-v1-r004-d124-v1` |
   | A4-1-8CAM | `r004-4actor-natural-walk-eightcam-20261114-a4-1` |
   | B4-1-8CAM | `r004-4actor-natural-walk-eightcam-20261114-b4-1` |
   | r005 | `r005-static-reviewed-v2` |

2. B-05 為 8 秒合成工程場景、r005 為六張靜態圖，8CAM 有四人及八鏡頭。
3. 預錄 B-05b 使用 `recording_id=2777741d96ac9aff5bffb2f61a4d2938`；展示短名由 UI 對照，bootstrap `title` 保留。 [名稱表](../../../frontend/workbench-v2/event-names.mjs)

## P1 唯讀啟動
原檔：docs/operations/Q1Q5_DEMO_LAUNCH.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 設定 `P1_BUNDLE` 為既有 P1 v4 包，`NEW_STATE` 為新的狀態目錄。啟動後選 `2777741d96ac9aff5bffb2f61a4d2938`。

   ```sh
   python3 scripts/start_q1q5_demo.py --bundle "$P1_BUNDLE" --manifest-sha256 6e9a0a4c5494b0bffad24dea0315b903216fcf8108a0c675d749466f4cb1f1d7 --state-root "$NEW_STATE"
   ```

2. 使用預設錄製路徑，核對回應標為 `RECORDED`。
3. 單獨 P1 播放讀鎖定 manifest，回放驗證的模型呼叫為 0；正式 8785 另依 [pin](../DEMO_8785_PIN.md) 啟用。

## 錄製的來源播放閘門（#963 審查修正）

- 「封存回應能否回查」與「來源影片能否播放」分開判定：`q_recorded_response` 仍可回查任何通過封存驗證的回應；監控牆只在錄製的 `resolved_scope` 帶齊 `detection_index_sha256`、`parameter_set_sha256`、`clock_mapping_sha256` 且指向單一 run 時才發取幀請求（`frontend/workbench-v2/q-api.mjs` 的 `sourceBindingOf`）。缺任一項顯示 `UNKNOWN` 並說明缺哪個 pin，不以同名 `scene_id`／`run_id` 代播。`region_graph_sha256`、`camera_graph_sha256` 不影響播放。
- 查詢頁的封存回查入口（`app.mjs` 的 `handlers.recording`）同樣只經 `playableRunFor` 取 run：缺 pin 時 `activeRun` 為空，Q1 牆的「同步播放全部命中鏡頭」與「播放此片段」停用並顯示 `UNKNOWN`，不送 `/api/q_frames`；封存回應與代表畫面（媒體憑證）仍可查看。
- Q2 檢視（`q2-view.mjs`）在 `activeRun` 為空時顯示 `UNKNOWN`（缺來源綁定）並照常提交畫面、不取幀；證據「檢視證據影格」按鈕（`q4-evidence-view.mjs`）停用。
- 監控牆角標用該次取幀 run 的 `clock_mapping`，不讀查詢頁共用時鐘。
- Event Viewer 播到尾端按重播時，晚到的首格回呼只在仍是同一 run 與同一次選擇時才開播。

## 工程工作台 WSGI 入口

- `python -m amidst.workbench` 使用已驗證場景 catalog。Office 模式由 `scripts/office_demo_backend.py serve` 提供；`scripts/serve_q1q5_linked_workbench.py` 從核對過的合成來源開啟審核模式。
- 三個入口從同一份[靜態檔清單](../../../src/amidst/workbench/controlled_scene_static.py)提供 `/workbench-v2/`、首頁連出的後台與必要的程式、樣式和合成顯示 fixture。來源、會話與媒體仍由各入口的後端驗證。正式預錄展示依 [8785 pin](../DEMO_8785_PIN.md)。
- 更新共用頁面的相依檔時，同步清單並跑 `tests/workbench/test_controlled_scene_service.py`。測試以合成後端走 WSGI，從實際首頁遞迴核對資源、類型及拒絕未公開檔案。
