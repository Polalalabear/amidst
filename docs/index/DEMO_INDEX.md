# demo 索引（8785 錄製 demo、8791 即時模式、Agent gateway）

> **以程式碼核對 2026-11-30，`origin/main` `55c8b825`**（#843，D448）。本表由 code explorer 從入口一路追到 import、讀檔、埠號與 API 路由；沒有執行任何服務，`local/` 不在核對用 clone 裡，所以 `local/` 內容只用 `~/amidst` 的唯讀事實，其餘標 `UNKNOWN`。文件與程式不一致處見 §6（§5 與 §6 第 1、2 列由 #849 更新，同日；§5 gate 輔助腳本與 §6 第 11 列由 #854 補註）。整體對應表在 [CODE_DOC_MAP.md](CODE_DOC_MAP.md)，整理紀錄在 [CLEANUP_LEDGER.md](CLEANUP_LEDGER.md)。

## 1. 入口總表

| 啟動入口 | 實際執行的程式 | 埠 | pin 檢查 | 前端 | 資料來源 | 驗收 gate |
| --- | --- | --- | --- | --- | --- | --- |
| `launchers/start_445_demo.command`（**8785 正式入口**） | 需要 checkout 內 `.venv`；`python3 scripts/demo_pin.py check`；`uv run --offline --no-project --python .venv/bin/python python -B scripts/serve_demo_integration.py "$@"` | 8785（`--port` 預設，只綁 `127.0.0.1`） | 讀 `local/demo-pin.json`：HEAD 要等於 `commit`、工作樹要乾淨；沒有 pin 檔就不鎖；`AMIDST_DEMO_ALLOW_UNPINNED=1` 跳過 | `frontend/workbench-v2/`（`/workbench-v2/`） | `configs/demo_integration_local.json` → owned 根目錄 `local/data/demo-owned-v1`（或 `AMIDST_DEMO_HOME`）；八鏡頭 bundle 只有 `local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe` 存在時才用 `--auto-root-8cam` | `configuration()` 驗 `configs/demo_dependencies_manifest_v1.json` 的 SHA；I/O audit hook；pin 檢查；`Demo` → `P1.__init__` 對 state 根的上層目錄檢查 8 GiB（`src/amidst/q1q5/p1_workbench.py` `DISK_BELOW_8_GIB`）。`launchers/start_445_demo.command` 本身**沒有** 8 GiB 檢查，也**不會**呼叫 `check_demo_dependencies.py`／`--smoke`（那兩項在 `scripts/setup_owned_demo.py` 第 13、31 行與 `check_demo_dependencies.py` 內，屬安裝與驗收流程） |
| `launchers/start_live_mode.command`／`.ps1`（**8791 即時模式**） | `scripts/start_live_mode.py`（預檢）→ `os.execv` `python -m amidst.live_mode.server --advisor off` | 8791（`AMIDST_LIVE_PORT` 可改；拒絕 8785） | 無 | `frontend/live-mode/` | 預設鏡頭 `local/data/r004-build-v2-20261021/safe_static/cameras.json`、3D 資產 `local/data/live-assets-20261115`、RT-DETR 權重 `local/data/demo-owned-v1/models/rtdetr` | 預檢（資產、torch、three、埠）；`--check-only` |
| `launchers/start_agent_gateway.command` | `scripts/openai_agent_gateway.py` → `GatewayWorker`＋`ApiGuard` | 無（檔案佇列 `<owned state_root>/agent-gateway`） | 無 | 無（替 8785 的 Agent 模式服務） | `configs/demo_integration_local.json` | 無 |
| `scripts/operations/start_live_agent_8791.py` | 組出 `amidst.live_mode.server --advisor agent --advisor-model terra6.1 --advisor-provider openai`；預設 dry-run，要 `--start` | 8791 | 只接受 runtime git SHA `c988ed60`，不能直接啟動目前的 main | 同 8791 | 同 8791 | 無 |
| `start_demo.command`（已刪，D506；改直接跑 `scripts/start_q1q5_demo.py`） | `scripts/start_q1q5_demo.py` → `amidst.q1q5.demo_launcher` | 隨機（`--port 0`） | 無 | `frontend/workbench-v2/` | 必填 `--bundle`、`--manifest-sha256`、`--state-root` | 無；**不是** 8785 入口（唯讀重播用） |
| `start_all_demo.command`／`.ps1`（已刪，D506） | `scripts/start_q1q5_p1.py` 兩次＋`node frontend/event-viewer/server.mjs` | 8766／8765／8780（舊三程序配置，不開 8785） | 無 | `frontend/workbench-v2/`＋`frontend/event-viewer/` | P1 bundle `local/archive/p1-clean-room-20261026/…`、`CX7_ROOT`、`CX8_ROOT` | `.command` 第 55 行預檢 8 GiB；`.ps1` 預檢 1 GiB，後續 P1 啟動（`p1_workbench.py:171`）仍檢查 8 GiB（見 §6） |

## 2. 8785：`serve_demo_integration.py`

- **流程**：`main()` → `configuration()` → `prepare_eightcam()` → `install_owned_io_guard`（audit hook：擋 subprocess 與 socket 連線、擋 `$HOME`／`/Users/Shared`／`/private/tmp` 下 owned 根目錄與 repo 以外的讀取；要求 `sys.prefix == REPO/.venv`）→ `Demo(...)` → `ThreadingHTTPServer`。
- **提供的 run**：B-05、A4-1、B4-1、A4-1-8CAM、B4-1-8CAM、r005-static-reviewed-v2。
- **程式內固定的 pin**：`P1_PIN`、`MEDIA_PIN`、`REPORT_PIN`（P1 bundle、r004 media bundle、r005 probe 報告的 SHA-256）。
- **Agent**：預設關。`main()` 一律傳 `agent_queue`，但 `AMIDST_RECORDED_AGENT=openai` 才會啟用；啟用後由 `launchers/start_agent_gateway.command` 消化佇列。
- **路由**：GET `/workbench-v2/<file>`（只限 `.html/.mjs/.css/.json`，資料夾內全部可達，含 `fixtures/`、測試檔）、`/api/q_bootstrap`、`/api/controlled_scene_media?token=`、`/scene3d/...`；POST `/api/<action>`：`session`、`q_track_boxes`、`q_core_track` 由 `Demo` 處理，其餘 `QAPI.POST_ROUTES`（`q1_camera_search`、`q3_parse`、`nl_query_parse`、`q2_*`、`q_media_grant`、`q_frames`、`q_record_response`、`q_recorded_response`、`q_manual_seed`、`q_core_search`、`q_core_track`、`q_camera_map`、`q_candidate_view`、`q_external_prediction`、`q_physical_prediction`）。
- **Python 啟動時一定載入**：34 個模組（`amidst.paths`、`amidst.live_mode.tracker`、`amidst.q1q5.*` 28 個，加 `scripts/` 的 `demo_dependency_config`、`demo_eightcam`、`demo_estimate`、`run_cross_camera_demo`）。延遲載入：`openai_gateway`、`nl_query_parse`、`service_agent_track`、`ollama_runtime`、`workbench.product_bridge`。

## 3. 8785 前端：`frontend/workbench-v2/`

- `index.html` 載入 8 份 CSS（style、monitor-room、track-map、simple-view、event-menu、core-screens、ui、nl-spotlight）、importmap（`three` → `/scene3d/three/…`）與 `app.mjs`；`app.mjs` 的靜態 import 閉包共 69 個 `.mjs`，另動態載入 `review/review-view.mjs`（`?mode=review`）。
- 沒有靜態資料 JSON；`fixtures/*.json` 只在 `?source=fixture` 時讀取。
- 只有別的頁面才載入的檔：`admin.html`（首頁連結「後台」）與其 `admin*.mjs`；`long-timeline.html`、`event-modes.html` 與其 `.mjs`；`live-entry.mjs`、`live-llm-model.mjs`、`monitor-wall-model.mjs`、`timeline-model.mjs`。
- **從 UI 不可達（沒有被 `index.html` 或已載入模組 import）**：`demo.mjs`、`grid-view.mjs`、`inspector.mjs`、`plan-view.mjs`、`query.mjs`、`timeline-view.mjs`、`core-screens-demo.html`、`tokens.css`（`ui.css` 是否 `@import` 它為 `UNKNOWN`；8791 的 `/src/tokens.css` 路由讀的就是這份）。其中多數仍被舊的靜態白名單（`src/amidst/workbench/controlled_scene_static.py` 的 `V2_FILES`、`src/amidst/q1q5/api.py` 的 `Q_STATIC_FILES`）、`tests/browser/ui-redesign/red-b1-demo.mjs` 或文件列名，所以本 PR **不刪**，只標記（§7）。

## 4. 8791：即時模式 `src/amidst/live_mode/`＋`frontend/live-mode/`

- **啟動**：`start_live_mode.py` 只接受 `--port --device --cameras --assets --models --check-only`，不傳 `--relock`（預設 off）、`--schedule`（預設 adaptive）。
- **「advisor off」只是初始狀態**：`POST /config` 可切到 review／lead／agent，provider 預設 openai；啟動腳本不清環境變數。若 shell 有 `AMIDST_API_ENABLED=1`、`AMIDST_API_MAX_USD_TOTAL>0` 與 `OPENAI_API_KEY`，頁面就能開啟付費呼叫；沒有就維持關。
- **路由**：GET `/`、`/src/*`、`/shared/tokens.css`＝`/src/tokens.css`（都讀 `frontend/workbench-v2/tokens.css`）、`/vendor/three/*`、`/data/geometry.json`（`docs/evaluation/R004_SCENE_GEOMETRY_2D_V1.json`）、`/data/scenario.json`（`docs/evaluation/R004_A4B4_SCENARIO_V2_3_4ACTOR_DRAFT.json`）、`/data/{character,scene}.glb`、`/data/cameras.three.json`、`/config`、`/track/state`、`/track/candidates`；POST `/track/{start,pick,stop}`、`/config`、`/reset`、`/infer`、`/detect`。
- **前端**：`index.html` 依 `?role=` 載入 `src/operator.mjs`（預設）、`system.mjs`、`sweep.mjs`；`src/` 26 個 `.mjs` 全部可從這三個入口到達，沒有孤兒。`frontend/live-mode/src/tokens.css` 與 workbench-v2 的內容相同，但路由被蓋掉、不會被送出。`frontend/live-mode/test/`（15 個）與 `measure/` 只供測試與離線量測。
- **模組**：`src/amidst/live_mode/` 15 個模組都在 server 路徑上，只有 `aopen/*` 專供評估與測試；`service_decider` 只在 advisor=agent 時載入。
- **模型呼叫與 ApiGuard**：8791 的 advisor chat 與 agent Responses 傳輸都經 `ApiGuard.run`；伺服器端的自然語言句子解析只走規則（`track_sentence_guard=None`）；`agent_service.py` 本身不連網，吃注入的 transport；`agent_providers.default_http_transport`（OpenAI chat 與 Ollama）自己沒有護欄，由呼叫端包；`scripts/evaluation/e8_gpt_part1.py` 有 11 處 guard 字樣但沒有 `.run(`，是否經護欄為 `UNKNOWN`。

## 5. pin 與 gate

- **目前 pin、換 pin 流程與歷史**：只記在 [DEMO_8785_PIN.md](../operations/DEMO_8785_PIN.md)（本表不寫 SHA）。機器上的實際值是 `~/amidst/local/demo-pin.json`。
- `scripts/demo_pin.py approve --approved-by NAME --gate RESULT.txt`：要求工作樹乾淨、gate 檔不超過 24 小時、沒有以 FAIL 結尾的行、至少一行以 PASS 結尾；#849 起還要求列出 `configs/demo_gate_v1.json` 的每一項且全 PASS、`target` 行等於 HEAD、同資料夾 `SHA256SUMS` 列出必要收據且逐檔相符；停機前另有唯讀預檢 `demo_pin.py verify`，完整指令只寫在 [DEMO_8785_PIN.md §2.3](../operations/DEMO_8785_PIN.md#23-核准並更新-amidst)。`RESULT.txt` 由 `scripts/demo_gate.py run` 依 `configs/demo_gate_v1.json` 在候選 scratch checkout 上產生（#849）：每個檢查一行，缺必需環境變數或沒跑到的檢查記 FAIL；候選伺服器經 `scripts/demo_gate_serve.py` 啟動（請求錯誤逐筆寫一行），瀏覽器檢查載入 `scripts/demo_gate_playwright.mjs` 代替 `playwright-core`（只准連本次的服務）；測試 `tests/operations/test_demo_gate.py`。
- `scripts/check_demo_dependencies.py`（`--smoke --root-8cam …`）：驗證 owned manifest、鎖定環境與真實 RGB 來源。D448 起，若 `models.execution == NOT_IN_THIS_RECORDED_DEMO` 且 `models/ollama` 不存在，ollama 的 6 筆 manifest 項目與模型 SHA 檢查記為 `SKIPPED_NOT_EXECUTED`，不算失敗；資料夾存在時仍照舊逐檔驗證（`tests/q1q5/test_demo_dependencies_ollama_skip.py`）。8785 的正常啟動路徑（`launchers/start_445_demo.command`）不會呼叫它；呼叫者是 `scripts/setup_owned_demo.py`（第 31 行，安裝完成後跑 `--smoke`，同檔第 13 行另有 8 GiB 檢查）與 `scripts/qa_demo_update.py dependency`；換 pin gate 的 `dependency-smoke` 走後者。
- 相關文件：[DEMO_8785_PIN.md](../operations/DEMO_8785_PIN.md)、[LIVE_ENTRY_D422_20261129.md](../operations/LIVE_ENTRY_D422_20261129.md)、[DEMO_OWNED_DEPENDENCIES_20261108.md](../operations/DEMO_OWNED_DEPENDENCIES_20261108.md)、歷史入口說明（已封存）[DEMO_RUNBOOK_20261104.md](../archive/operations/DEMO_RUNBOOK_20261104.md)（D338：8765／8766／8767／8780 為歷史配置）；逐次換 pin 收據已封存（[ARCHIVE §9](../archive/ARCHIVE_20261027.md#9-2026-11-30-搬移8785-pin-收據849)）。

## 6. 文件與程式不一致

| # | 文件說法 | 程式實際 | 處理 |
| ---: | --- | --- | --- |
| 1 | 逐次換 pin 收據各自寫當時的「目前 pin」 | 實際值只在 `local/demo-pin.json` | 已處理（#849）：收據封存，現行紀錄只有 [DEMO_8785_PIN.md](../operations/DEMO_8785_PIN.md) |
| 2 | `demo_pin.py` 註解曾引用 `verify_gate.sh` | repo 沒有這個檔 | 已處理（#849）：註解改指 `scripts/demo_gate.py` |
| 3 | README 的 real-data demo 沒提 checkout 內 `.venv` | `launchers/start_445_demo.command` 沒有 `.venv` 就結束 | 記錄；README 屬他人 PR 的範圍外 |
| 4 | `start_all_demo.ps1`（已刪）標頭寫空間門檻 1 GiB | `.ps1` 預檢 1 GiB，後續 P1 啟動（`p1_workbench.py:171`）仍檢查 8 GiB；`start_all_demo.command:55` 預檢 8 GiB；8785 伺服器在 `P1.__init__` 檢查 8 GiB；`launchers/start_445_demo.command` 本身沒有磁碟檢查 | 記錄 |
| 5 | `serve_demo_integration.py` 註解：agent 預設關、`agent_queue` 為 None | `main()` 一律傳 `agent_queue`；環境變數 gate 讓實際仍是關 | 只是註解過時，行為一致 |
| 6 | `LIVE_MODE_LLM_TOGGLE_20261117.md`、`LIVE_MODE_HANDOFF_20261116.md`：`--advisor off\|review\|lead`、預設模型 sol6.1 | 程式也接受 `agent`，預設 terra6.1 | 記錄 |
| 7 | `CODE_DOC_MAP.md` 說 live-mode `index.html` 有 inline style | 沒有 inline `<style>`（載入 `live.css`） | 已在 CODE_DOC_MAP 修正 |
| 8 | `CODE_DOC_MAP_DELTA_20261124.md` 說 `coverage_map`、`coverage_overlay`、`ui_state`、`live.css` 沒有對應文件 | 全部在 8791 路徑上 | 已併入 CODE_DOC_MAP |
| 9 | `launchers/start_live_mode.ps1` 標頭說額外參數交給 `--help` | 當成真的參數傳給 `start_live_mode.py` | 記錄 |
| 10 | `LIVE_MODE_AB_HANDOFF_20261129.md`：`CAMERAS` 指 `cameras.catalog.json` | 啟動器預設 `safe_static/cameras.json`；catalog 是否被接受 `UNKNOWN` | 記錄 |
| 11 | D422 文件（已封存（已刪除，見 `docs/index/CLEANUP_LEDGER.md` §6），#850）寫 AC1「official bootstrap `recordings=[]`」 | `P1.bootstrap` 仍輸出 P1 recording store 的 `recordings`；真實 bundle 是否為空 `UNKNOWN` | 記錄 |

## 7. 可疑未引用項（只標記，未刪）

`frontend/workbench-v2/`：`demo.mjs`、`grid-view.mjs`、`inspector.mjs`、`plan-view.mjs`、`query.mjs`、`timeline-view.mjs`、`core-screens-demo.html`（理由見 §3；刪除前要先清掉兩份舊白名單與 `red-b1-demo.mjs` 的字串引用，屬後續工作）。

## 8. UNKNOWN

`local/demo-owned-v1` 的實際內容；`load_scene_graphs('r004'|'r005')` 讀的路徑；`/return/` 是否存在；`api.mjs` 的 `/api/<synced_frames|…>` 分支是否被 UI 使用（這些名稱不在 `POST_ROUTES`，會是 403）；`start_all_demo.ps1` 標頭與參數以外的內容；`start_live_agent_8791.py` 之外，目前 8791 實際跑的是哪個 commit。
