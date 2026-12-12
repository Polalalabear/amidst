# Amidst 程式碼、目錄與文件盤點

2026-12-05，依 [#967](https://github.com/Polalalabear/amidst/issues/967) 盤點 GitHub `main` `ecf6caf1a52f155083cff40976adc8165e0126f1`、開放 PR 及本機標準入口。改法與替換句供後續負責者審核。估時為單一工作項的工程操作與驗證範圍，審查及素材等待另計。P1 優先處理會讓讀者跑錯版本或目標的項目，P2 依相依關係安排，P3 與同檔工作一併評估。 [文件線發現](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7439004029) · [文件線補查](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7439019976)

**12 月 6 日清理進度。** 下文的待複核與零刪移是盤點當時的紀錄。D521 已處理 11 項 LOCAL，2 個 Git 路徑由 [#994](https://github.com/Polalalabear/amidst/pull/994) 處理。見[實際收據](https://github.com/Polalalabear/amidst/issues/977#issuecomment-7449750251)。後續回件與副本整理依 [#995](https://github.com/Polalalabear/amidst/issues/995)，不回寫當時的逐檔盤點分母。

**12 月 6 日接工。** [分批合入與保留清單](Q1Q5_FOLLOW_UP.md)列出 D522 後的審查順序。以下接續原冊，逐檔表仍按原提交閱讀。

- [量測工具 #1000](https://github.com/Polalalabear/amidst/issues/1000) 已在 [#974 的修正](https://github.com/Polalalabear/amidst/commit/d0b426a28468fb05952a4a7b492df6009293e0cb)補合成回歸。一張解碼成功、一張拒絕，修前兩張均算成功，修後只計成功的一張，失敗另記。舊效能收據與真人計時維持原值。
- [區域首播 #1001](https://github.com/Polalalabear/amidst/issues/1001) 由 #961 原線接續。正式提交的合成對照中，僅 A 涵蓋區域，兩鏡同時起始，通用路徑卻整段播較長的 B。把 B 延到 A 結束才開始，便能先 A 後 B。[#961 通用修正](https://github.com/Polalalabear/amidst/commit/1cdea7447b9383e583090c3c36686d8bc80ef184)在指定區域時先 A 後 B，未指定時仍先 B。Python 116 項、JavaScript 30 項通過。F3 同起點回 `NO_SIGHTING`，另核種子歧義。
- [Q4 回件 #1003](https://github.com/Polalalabear/amidst/issues/1003) 接續 #974。原匯入器遇到缺尾格的合成列，可能將缺欄列納入評分，或中斷整包匯入。驗收要分開缺格和明示空格，逐列記拒絕原因，保留同包有效回件。修正版本與測試收據查原案，歷史回件和評分維持原件。

- [舊 20 題檢索 #1005](https://github.com/Polalalabear/amidst/issues/1005) 的 `2ab457f5` 分列預期、實跑及略過。預期有題而未跑任何檢索時保留 JSON，回傳非零。舊收據沿用實跑分母。
- [清單驗證 #1004](https://github.com/Polalalabear/amidst/issues/1004) 的 `d09f04a5` 已拒絕未知 ID，但缺檔且無預存雜湊仍可能誤報通過。後續以原案的修正與獨立複驗為準，不據此刪移。
- 合約包交原維護者核[零實跑與截斷](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7453233253)及[代表觀測](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7453261821)。[未完成 CSV 回存](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7453299385)已重現，舊包與收件門檻保留。

## 盤點版本與目錄

| 入口 | 核對範圍 | 維護位置 |
| --- | --- | --- |
| GitHub `main` | 固定樹 2,945 個受版控檔案項；232 個 Markdown 路徑。 | 現行資料流、程式路徑與文件狀態。D506 後 launcher 位於 `launchers/`。 |
| 本機標準目錄 | 本機工作樹 HEAD 與 `local/demo-pin.json` 均為 `a4888754`，共 3,407 個受版控檔案項及 458 個 Markdown 路徑。盤點時本機 `origin/main` 為 `350b0dd6`，本機 pin 仍從根目錄 launcher 啟動。 | 展示以該次本機 pin、素材收據、運行版及版本對應指令為準。共用 checkout 維持唯讀。 |
| `frontend/`、`src/amidst/`、`scripts/` | 工作台與預錄、獨立 LIVE、Event Viewer、研究與工具。Phase 2、舊實驗與凍結腳本只按各自的維護入口判讀。 | 產品路徑從 [產品規格](../specs/Q1Q5_PRODUCT_SPEC.md) 進入，整合範圍見[架構落差](Q1Q5_ARCHITECTURE_COVERAGE_20261205.md)。 |
| `docs/`、`report/`、`data/`、`local/` | 現行規格、決策與凍結資料分層。`report/paper`、`report/slides`、`report/tracker` 各有源文件及產物。`local/` 只核對報告所需的命名入口。 | 已遷移／刪除路徑依 [整理總帳](../index/CLEANUP_LEDGER.md) §6–§8 找最後提交；原始素材、GT 與本機證據由原始收據定位。 |
| 開放 PR 快照 | 文件線對 30 個 PR 共核對 214 筆變動路徑，含 52 筆 Markdown。表內「候選」與「已合併」各按所引用的 PR 判讀。 | #954 維護導覽、總帳和 PROGRESS；#944 維護研究驗收與本清單。 [工作板 #93](https://github.com/Polalalabear/amidst/issues/93) |

**驗收順序。** 本冊依遠端 main 原況、Draft 修正與本機展示三個版本分開查。從[未結案項目的優先順序](#未結案項目的優先順序)選工作，再查[本輪修正驗收](#本輪修正驗收)和[逐檔清單](data/repository_audit_coverage.csv)的固定提交、核讀區間與行數。

## 文件線待修清單

直接掃描 217 份內容與路徑、1,408 筆相對連結，另核對 15 份資料型收據的 Git metadata。首輪 155 筆缺路徑候選包含歷史入口、忽略的本機預覽，以及凍結文件。補查 17 份內容的 88 條連結皆命中。3 個 symlink 的正本均存在。下列十項為經理由和影響區分後可排工作的修改。 [缺路徑完整清單](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7439004029) · [剩餘 32 個路徑的分類](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7439019976)

| 項目 | 位置和問題原因 | 修改與驗證 | 依賴、估時與既有處理 |
| --- | --- | --- | --- |
| D01 · P1 正式 pin 操作 | `docs/operations/DEMO_8785_PIN.md:3` 兩條路徑已在清理總帳登記搬移或刪除。§2.4:138 附近先給命令，後補版別路徑說明，易用 main 的 `launchers/` 指令啟動核定 pin。 | 修改首段如「啟動入口見[程式碼與文件索引](../index/README.md)及[預錄展示](../operations/recorded-demo/README.md)。舊收據依[整理總帳](../index/CLEANUP_LEDGER.md) §8 的原路徑查回。」把 D506 路徑分歧提到命令前。核對兩個提交實際 launcher、連結與原 gate 命令參數。 | 約 0.5–1 小時。先取兩版 Git 樹與權威 pin。#954 涵蓋索引，#963 涵蓋獨立候選，這兩段文案仍開放。 [原文](https://github.com/Polalalabear/amidst/blob/b18bdc7b511ab5068385e91be1cbbbeabcc2713c/docs/operations/DEMO_8785_PIN.md#1-目前-pin) |
| D02 · P1 雙語開發規則 | `docs/specs/DEVELOPMENT_RULES.md:7–17、29、49、60、75–83、90–97` 仍列 Phase 1／2 權威與舊工作台，分類 README、外部模型與分支切換說法應對齊 #908、D340 及共用 checkout。 | 維持雙語表與條列。可用「Q1–Q5 的需求與資料流以產品規格為準，介面以契約為準。主題 README 由文件導覽串接。Blender 基底檢索沿用工程邊界；Q1–Q5 Agent 適用 D340。」併查舊入口與 pinned checkout 例外。逐句對照中英、D342-R1、authority receipts。 | 約 1.5–2.5 小時。先對齊 #93 的 D305 與 AGENTS.md 明確核准門檻，再由權威維護者審查；#908 只完成分流與濃縮。 [規則](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/docs/specs/DEVELOPMENT_RULES.md#L7) · [#93](https://github.com/Polalalabear/amidst/issues/93) |
| D03 · P1 Event Viewer 入門 | `frontend/event-viewer/README.md:5、15` 首例依賴本機缺少的 CX-7，且把 `AMIDST_ARTIFACTS` 解釋成整個 LOCAL 根。`server.mjs:76–90` 可接受任一來源根；help 仍像只接受舊旗標。 | 保留原繁中分節，範例用 `node frontend/event-viewer/server.mjs --root-8cam "$PWD/local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe" --port 8765`，舊節題用「舊 CX-7 雙片重播（需原收據資料）」。預設成果寫到 `local/evidence`。驗 `/api/runs` 的來源時鐘、source hash、ready／unavailable，資料缺失時保留原狀態。 | 約 0.75–1.25 小時。來源存在已查，內容及服務驗證待指派。#961 服務是 Workbench 與人工計時；本項待 Event Viewer 維護者。 [README](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/frontend/event-viewer/README.md#L5) · [CLI](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/frontend/event-viewer/server.mjs#L76) |
| D04 · P1 修復規格狀態 | `docs/specs/Q1Q5_PRODUCT_SPEC.md:153、173、182` 仍寫 #623 待合併、W1／W2 為目前結果。#623 已合併 `f8b1a454`；W1/W2 為 11-20 先導。 | 「**W1／W2 先導證據（2026-11-20）**……；E3、E5、E6 的研究裁定見 [H1–H6 證據](../evaluation/AGENT_VS_RULE_HYPOTHESES_20261120.md#0-目前證據狀態)。」把 3D 接線寫成現行狀態並保留無效影格的 `UNKNOWN`。依原 pin 核對 2D／3D 顯示、缺失回退及 H6 尚缺收據，更新 authority receipt。 | 約 1–1.5 小時。#623 已完成接線；#944 文件矩陣提供引用，規格改字仍待維護者。 [規格段](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/docs/specs/Q1Q5_PRODUCT_SPEC.md#L153) · [#623](https://github.com/Polalalabear/amidst/pull/623) |
| D05 · P2 專案與追蹤入口 | `README.md:91` 的 P1／P3 仍是進行快照；`docs/specs/TRACKING_ARCHITECTURE.md:3` 與 `AGENTS.md:38` 的範圍容易讀成整批研究未實作。 | 中英原快照各補同一句承接「P1／P13 在 28 段探索性回放因錯併判有害；P3 效用未達門檻（#903）。N1／N3／N3-L／P 系列的局部離線版本見追蹤研究報告。」將設計頁未實作限定於完整產品整合。交叉核對各臂、樣本與 #903 裁定。 | 約 0.75–1.5 小時。等 #944／#954 確認穩定入口，供 README 直接連；#903 已提供結果。 [專案入口](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/README.md#L91) · [計分報告](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/docs/evaluation/TRACKER_P1P3_RESULTS_20261201.md#L3) |
| D06 · P2 紙本報告時間戳 | `report/paper/README.md:15`、`build_paper.py:297、595–600、1027、1053` 仍會生成「多人聯合追蹤進行中」。原報告依其交付截止資料編寫。 | README 可補「本版 §4.8 保留多人聯合追蹤的設計；N1 的探索結果見追蹤研究報告，跟對率 42.20%，C3 未通過。」獲准重產時，從相同資料截止共同更新摘要、內文和附錄，逐項核對同一 docx／LaTeX／PDF。 | README 約 0.5 小時，重新上資料與重產約 2–4 小時。#862 已合併 N1 探索；#923 維護 tracker 報告，#918/#935/#945 維護口試與圖。 [產生器](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/report/paper/build_paper.py#L595) · [#862](https://github.com/Polalalabear/amidst/pull/862) |
| D07 · P2 交接日期 | `AGENTS.md:37`、`CLAUDE.md:7`、`README.md:8` 指 12-02b，原交接第 6 行歷史路徑已刪，第 44、58、91 行項目狀態已有變更。 | 活動入口改「協調者 2026-12-02b 快照；目前工作與裁定見 #93」。歷史前一份從總帳末次提交 `64f7aae609ab6ba5966dc5d1fde2df8388c5cd12` 查，保持原快照所述。驗三處連結和 authority 收據。 | 約 0.75–1.25 小時。需權威文件維護者與 #93 工作板同步；#921、#915 各有可用交接證據。 [整理總帳](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/docs/index/CLEANUP_LEDGER.md#L318) |
| D08 · P2 凍結歷史入口 | `docs/contracts/R004_V2_4ACTOR_PRODUCTION_GATES_V1.md:5`、`docs/evaluation/TRACKER_FIRST_REDESIGN_20261130.md:119`、`TRACKER_N1_20261130.md:272`、`E6_EXECUTION_RECORD_V1.md:26、207` 的舊路徑不在 main。 | 現行導覽補「R1 現況及歷史來源見 LIVE relock 導覽」和 D448／E6／情境卡對照。從總帳核對 R1 `135dca4e`、D448 `68b0749e`、情境卡 `2c565987`、E6 中繼 `64f7aae6`；驗每條連結與來源 hash 保留。 | 約 1–2 小時。依 #908 凍結規則與 #954 索引，原收據由版本定位。 [現行 LIVE relock](../live-mode/relock-receipts/README.md) · [凍結總帳](../index/CLEANUP_LEDGER.md) |
| D09 · P3 小範圍註解 | `src/amidst/evaluation/e8_vega.py:1` 指 D428／#811 被濃縮的舊檔名；`frontend/event-viewer/server.mjs:3、90` 的 usage 與第 89 行不同。 | Docstring 可改 `E8 Vega visual patrol (#811; docs/evaluation/e8-visual-patrol/README.md). INFERENCE SIDE.`。Event Viewer 用 `[--root <CX-7 根目錄>] [--root-8cam <bundle/safe>] [--port 8765]` 加「至少提供一個 root」。核對精確 SHA 依賴、`--help` 及兩個既有旗標的行為。 | 約 0.5–1 小時。依 D03；如有凍結程式 hash 依賴，改現行導覽。 [E8 原 docstring](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/src/amidst/evaluation/e8_vega.py#L1) |
| D10 · P3 清理總帳時點 | `docs/index/CLEANUP_LEDGER.md:8、14、18、22–26、36` 屬歷史時點，§8 已記後續變更。 | 現行導覽用「§1–§5 依紀錄日期解讀；舊路徑的最後提交見 §8。」需要直接復查時，以凍結提交連結定位。驗 §8 的原始路徑、末次 SHA 與 PR 完整對應。 | 約 0.5 小時。#954 正在維護這條索引，審查時併查重疊範圍。 [#954](https://github.com/Polalalabear/amidst/pull/954) |

## 程式與工具待修清單

固定樹 3,261 項中有 2,945 個受版控 blob，含 3 個文件 symlink。主要程式與驗證區合計 1,833 個 blob，包括 `src/` 434、`scripts/` 371、`tests/` 706、`frontend/` 311、`notebooks/` 5、`.github/` 2、`launchers/` 4。與本機 HEAD 對照，1,759 相同、74 新增或變更。其餘為 `configs/` 135、`data/` 505、`human_review/` 95、`report/` 162、`docs/` 206、根目錄 9。全樹完成路徑、類型與 Git blob 比對，以下七項逐點讀實作；「已重現」只指具名合成探針或 CI 收據。 [程式線原始收據](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7439034175)

| 項目 | 位置和問題原因 | 修改與驗證 | 依賴、估時與既有處理 |
| --- | --- | --- | --- |
| C01 · P1 WSGI 靜態清單漂移，合成已重現 | `src/amidst/workbench/service.py:1242–1302` 的 WSGI `_dispatch` 用 `controlled_scene_static.py:7–21` 與 `src/amidst/q1q5/api.py:31–47` 的各自清單。`frontend/workbench-v2/index.html:2、24`、`app.mjs:3–28` 有 7/8 CSS、15/26 直接 imports 未列。無 socket 探針首頁及 `app.mjs` 200，`agent-switch-model.mjs`、`ui.css` 403。 | 先確定仍承諾共用 UI 的入口，保留者綁定同一份精確靜態清單或專屬頁面。測首頁、直接和遞迴依賴的 200 與內容類型，並保留未列資源的拒絕。現有清單測試之外，新增走 WSGI 的同頁合成 fixture。 | 約 2–4 小時。先定 `python -m amidst.workbench`、`office_demo_backend.py`、`serve_q1q5_linked_workbench.py` 的責任。`p1_workbench.py:229–246` 走另一 handler；#963 驗到預錄線。 [WSGI 路由](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/src/amidst/workbench/service.py#L1242-L1302) |
| C02 · P1 CI 收據的版本歧義，已由 log 證實 | `.github/workflows/ci.yml:21–29、88–102` 宣稱 `CHECKED_SHA` 為 PR head，`actions/checkout` 在 PR 仍跑 GitHub 合成 merge ref。#963 的 `CHECKED_SHA` 為 `f8381a10`，工作樹 `HEAD` 為 `2641511a`。 | 維持 merge-ref 整合驗證。摘要輸出 `PR_HEAD_SHA`、`PR_BASE_SHA`、`CHECKOUT_SHA`（`git rev-parse HEAD`）；push 再同列事件 `github.sha`。各驗一筆 PR、更新基底後 PR 與 push，比對摘要及 checkout log。 | 約 1–2 小時。配合 CI 收據讀者及門禁維護者。已發布 checks 可按 trigger 和 checkout SHA 追溯。 [Workflow](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/.github/workflows/ci.yml#L21-L29) · [#963 CI 收據](https://github.com/Polalalabear/amidst/actions/runs/47524012045) |
| C03 · P1 shared clone 的輸出根落在共用目錄，合成已重現 | `src/amidst/paths.py:56–76、114–117` 在 clone 缺 `local/` 時，輸入和預設輸出都用 canonical fallback。`scripts/build_q1q5_detection_index.py:51–55`、`build_team_review_pack.py:146–152` 使用這個輸出根。唯讀合成探針只驗解析，實際覆寫未發現。 | 保留輸入 fallback，寫入根由顯式 `AMIDST_ARTIFACTS`、checkout 自有輸出或獲授權的共用參數決定。先盤既有發布流程的有意共用；擴 `tests/unit/test_paths.py:31–39、65–69` 覆蓋原 checkout、無自有 `local`、有自有 `local` 與顯式覆寫，分別斷言讀與寫的落點。 | 約 2–4 小時。依相容性盤點和發布維護者，先在純合成資料驗證。 [輸出根實作](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/src/amidst/paths.py#L55-L76) |
| C04 · P2 環境檢查與實際依賴分歧，合成已重現 | `scripts/ensure_env.py:41–64` 接受 Python 3.13 和 Node 18；`pyproject.toml:8` 約束 `>=3.12,<3.13`，`.node-version` 為 `26.0.0`。`setup_env.sh:14–24、32–35` 有 venv 重建及只裝 product/core-preview 的路徑。`start_live_mode.py:38–48` 與 `tracker_n6_scores.py:151–175` 各需額外依賴。 | 讓版本查核取專案固定規格，拆明 core、product、browser、LIVE、N6 各自的依賴和 preflight。重建 venv 需顯式意圖。先做不安裝的版本接受矩陣和缺依賴 fixture；Windows、LIVE/N6 真實環境另走各自驗證。 | 約 3–5 小時。需平台與各執行入口負責者對齊額外套件，沿用現有鎖檔、模型權重及收據。 [檢查器](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/scripts/ensure_env.py#L41-L72) · [現行安裝器](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/scripts/setup_env.sh#L14-L38) |
| C05 · P2 CI 常規邊界覆蓋缺口，門禁已核對 | `.github/workflows/ci.yml:55–64、143–149` 和 `scripts/verify_clean_clone.py:124–177` 的測試選集未指定 `tests/workbench`、`tests/boundary`、`tests/product` 和 `frontend/product/timeline.test.mjs`。 | 優先為 C01 加無資產 WSGI 邊界 fixture；依路徑變更選跑必要 boundary 或 product timeline。分列 CI 正常執行、N/A 或需要本機來源的瀏覽器驗收。先驗各路選集能在 clean clone 無 LOCAL 前提執行，保留原 mandatory checks。 | 約 2–3 小時。依 C01 及 C04 的 fixture／執行責任，測試數量按門禁目的決定。 [CI 指令](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/.github/workflows/ci.yml#L52-L72) |
| C06 · P2 背景同步的 Git 狀態探針，唯讀重現 | `scripts/local/sync_main.sh:18–23、37–49` 用 `git -C` 查 `MERGE_HEAD`／`rebase-merge`，再從程序 CWD 測回傳的相對路徑。`com.amidst.sync-main.plist:18–22` 缺 `WorkingDirectory`。repo 外探針得到相對 `.git/MERGE_HEAD` 與實際 repo 位置不同。 | 用 `git -C "$repo_root" rev-parse --path-format=absolute --git-path MERGE_HEAD` 或固定 CWD，同查 `rebase-merge` 與 `rebase-apply`。用 stub Git 或小型 fixture 驗 repo 外 CWD、merge、rebase、髒樹及 pinned checkout 的既有分支。 | 約 1.5–2.5 小時。需同步腳本維護者，本機 launchd 實際載入狀態仍 `UNKNOWN`。 [同步器](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/scripts/local/sync_main.sh#L37-L63) · [launchd 宣告](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/scripts/local/com.amidst.sync-main.plist#L18-L28) |
| C07 · P3 重複時鐘格式，現存已核對 | `frontend/workbench-v2/track-map-model.mjs:26–32` 與 `topdown-model.mjs:75–85` 各自格式化時鐘與時間窗；兩模組已有 `clampBlindConfidence` 依賴。 | 下次變更顯示時將可對齊的運算放同一純函式，保留兩路輸出、exports 和 `UNKNOWN`。驗 `node --test frontend/workbench-v2/{track-map,topdown}.test.mjs` 及時間邊界；既有 182 組對照以總帳為基準。 | 約 1–2 小時，與其他顯示工作合併排程。#919 處理播放軸百分比，範圍依 PR 比對。 [既有盤點](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/docs/index/CLEANUP_LEDGER.md#L161-L171) |

## 已處理的範圍與保留項

| 類別 | 實際狀態與後續入口 |
| --- | --- |
| 正式工作台與 LIVE | #963 是預錄 B1／同源研究重播候選，#919 是時間軸定位候選，#931 是 `target_spec.py` 解耦候選。正式 LIVE 仍以 `src/amidst/live_mode/server.py:145–166、214` 與 `tracker.py:65–69、130` 為基準；導入走 #927／#672。 [#963](https://github.com/Polalalabear/amidst/pull/963) · [#919](https://github.com/Polalalabear/amidst/pull/919) · [#931](https://github.com/Polalalabear/amidst/pull/931) |
| 查找與研究 | #961 負責查找候選量、合成計時及 #962 的離線回歸分工。#958、#957、#956、#951、#946、#940、#937、#936、#932、#930、#929、#920、#917、#916、#914、#906 的各研究保留原時序、分母和提交。成果用 [研究驗收入口](../evaluation/Q1Q5_RESEARCH_ACCEPTANCE_20261205.md)。 [#961](https://github.com/Polalalabear/amidst/pull/961) |
| 現行索引與報告 | #954 維護導覽、清理帳本和 PROGRESS；#944 彙整架構、研究驗收與口試稿；#923 研究報告，#918／#935／#945 口試來源、藍圖及視覺。H6、真人與正式部署各走獨立驗收。 [#954](https://github.com/Polalalabear/amidst/pull/954) · [#944](https://github.com/Polalalabear/amidst/pull/944) · [#923](https://github.com/Polalalabear/amidst/pull/923) |
| 同內容的受版控檔案 | 非空程式擴展名全檔相同的兩組為 `frontend/live-mode/src/tokens.css`／`frontend/workbench-v2/tokens.css`（E3 凍結錄製器依賴），以及 `human_review/build_review.py`／`human_review/history/blocked_checkpoint/build_review.py`（現行歷史工具與 checkpoint）。Phase 1／2 fixture 有 hydrate 及測試使用者。`data/scene_audit/{phase1_wall_candidates_20261005,school_v3_wall_candidates}.md` 有相同 Git blob，`data/README.md:298、355` 各保留其歷史入口。 [程式盤點](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7439034175) · [文件補查](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7439019976) |
| 本機目錄 | `local/{data,evidence,archive}` 依規則分層；`local/{runtime,logs,manifests,env-templates,.migration-d169}` 屬運行、追溯或設定。`.claude/` 和被排除的本機設定只核對分類；venv、demo cache、pytest cache、pycache 與 `.DS_Store` 歸環境或快取。本次觀察可用空間約 12 GiB，沿用既有 checkout。 [程式盤點](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7439034175) |
| 邊界與費用 | `configs/architecture/inference_import_rules_v1.json:4–14`、`scripts/check_architecture_guard.py:201–238` 是靜態檢查；`tracker_stage0.py:341、449、581` 為標明的評分與 Oracle；`report/video/tts_openai.py:34–55` 呼叫 `ApiGuard.run_audio`。保留靜態守門、離線 GT 隔離和費用收據。 [架構邊界](Q1Q5_ARCHITECTURE_COVERAGE_20261205.md) |

**固定 main 與 Draft 的差異。** D01、D03、D09 的 Event Viewer 部分及 C01 由 [#963](https://github.com/Polalalabear/amidst/pull/963) 納入候選。C02、C04 及 C05 的部分離線覆蓋見 [#974](https://github.com/Polalalabear/amidst/pull/974)。C03 與 C06 的候選見 [#976](https://github.com/Polalalabear/amidst/pull/976)。C05 中的核心查找已有 clean-clone 測試設定 AMIDST_REQUIRE_IMPL=1 並執行 test_core_search_track_t.py；LAN／LOCAL 路線及需真人的部分另驗。其他條目仍以表內列出的具名路徑與提交為準。

## 未結案項目的優先順序

先保住展示畫面的來源、共用費用上限與評分口徑，再安排可獨立驗證的修正。可直接修的候選，按 [#93](https://github.com/Polalalabear/amidst/issues/93) 核對 owner、`ready` 及分支寫入責任。已有 Draft 就由原工作線續接，未有獨立 issue 的候選先由 #93 確認範圍。相鄰 PR 用來釐清既有修正的邊界。各項驗法與估時沿用[文件線](#文件線待修清單)、[程式線](#程式與工具待修清單)與[後續定位](#其他已定位項目)。

| 順序 | 待誰、下一步 | 原工作與可驗收結果 |
| --- | --- | --- |
| 1 · 預錄展示與畫面來源 | **Draft 已修，待 Claude 審。** 審查 #980 的工作台跨錄製晚到影格與 Event Viewer 同網址重建收據。D01、D03、D09 的 Event Viewer 半項及 C01 同線審。 | [#980](https://github.com/Polalalabear/amidst/issues/980) · [#971](https://github.com/Polalalabear/amidst/issues/971) → [Draft #963](https://github.com/Polalalabear/amidst/pull/963)。按[本輪修正驗收](#本輪修正驗收)核對候選來源。12 月 6 日 D522 正式啟用與冒煙已完成，見 [#998](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399)。後續候選換版仍依權威 pin 程序。 |
| 2 · 共用帳本與工作區 | **#981 待 Claude 審設計，#972 已交隔離候選。** 可與 1、3 並行。 | [#981](https://github.com/Polalalabear/amidst/issues/981) · [#972](https://github.com/Polalalabear/amidst/issues/972) → [Draft #976](https://github.com/Polalalabear/amidst/pull/976)。先定保留、結算與中斷後的差額，後跑兩程序零費用回歸。C03、C06 有候選，實機 launchd 載入另驗。 |
| 3 · 離線評分、環境及 CI | **#982 待 Claude 定口徑、#970 已交候選。** E6 分母與 E8 替換規則先審，再核既有輸入，若要複評另存版本。 | [#982](https://github.com/Polalalabear/amidst/issues/982) · [#970](https://github.com/Polalalabear/amidst/issues/970) → [Draft #974](https://github.com/Polalalabear/amidst/pull/974)。C02、C04、C05 的受測提交與離線範圍看原收據。完整瀏覽器與 Windows／LIVE／N6 真實環境另驗。 |
| 4 · 查找行為與真人計時 | **#978／#979 已修待審，#962 已交產品修正待 Claude 審查，#955 待真人。** 可先備固定候選、題組及盲標，評分用四份匿名計時與兩份盲標。 | [#978](https://github.com/Polalalabear/amidst/issues/978) · [#979](https://github.com/Polalalabear/amidst/issues/979) · [#962](https://github.com/Polalalabear/amidst/issues/962) · [#955](https://github.com/Polalalabear/amidst/issues/955) → [Draft #961](https://github.com/Polalalabear/amidst/pull/961)。真人沿用固定 `f8381a10`，各自回報用時、首正順位、漏查率與分母。合成錄影候選減量已有收據，真人試跑限固定合成錄影。 |
| 5 · 可直接修的現行缺口 | **按下表排期。** 現行使用者或驗收工具可被誤導的項目優先，後處理導覽和歷史 runner。 | 有原工作或相鄰 PR 時先比對差異。未查到專票的項目仍是 #967 候選，驗法留在原分區。 |
| 6 · 清理 | **#977 待 Claude 逐項複核，刪移暫停。** 工具完整性可按下表獨立修。 | [#977](https://github.com/Polalalabear/amidst/issues/977) · [#973](https://github.com/Polalalabear/amidst/issues/973) → [Draft #954](https://github.com/Polalalabear/amidst/pull/954)。13 項待複核、0 項刪移。由 Claude 回填依賴與處置建議，待使用者決定是否執行。 |

### 可直接修與需先決定的候選

| 優先／範圍 | 可做的工作與分工 | 已有入口 |
| --- | --- | --- |
| P1 · 通用區域首播 | **可直接補 A／B 同起點的合成回歸。** 先確認區域涵蓋的 A 應起播。若須調整 F3 adapter 的設計，交原 owner 對齊契約。 | #967 候選。[#979](https://github.com/Polalalabear/amidst/issues/979)／[Draft #961](https://github.com/Polalalabear/amidst/pull/961) 已修相鄰的部分時窗。 |
| P1 · Spotlight 解析與 LIVE Agent | **待 Claude 與原 owner 對齊行為。** 決定提示／確認及明確地點的保留規則，負秒數分開驗。LIVE 核對 D340 的低分／非紅藍候選在發問前的入選邊界。 | [#962](https://github.com/Polalalabear/amidst/issues/962)／[Draft #961](https://github.com/Polalalabear/amidst/pull/961) 已有離線證據及產品修正，待審。[#675](https://github.com/Polalalabear/amidst/issues/675) 的 LIVE Agent 上線仍擋住；[#927](https://github.com/Polalalabear/amidst/issues/927)／[PR #931](https://github.com/Polalalabear/amidst/pull/931) 範圍為 `target_color` 解耦。 |
| P1 · 現行規格與雙語權威 | **待 Claude／文件 owner 對齊。** D02 雙語權責、D04 規格狀態及 schema v1／v2 表先核對契約、實作與核准紀錄。 | [#623](https://github.com/Polalalabear/amidst/pull/623) 是既有接線，[#944](https://github.com/Polalalabear/amidst/pull/944) 有研究證據，各處措辭仍是 #967 候選。 |
| P2 · 工具正確性 | **可直接加合成回歸。** Measurement B 解碼拒絕、Q1 fixture 代表觀測、舊 Q1–Q3 零檢索分母、合約檢查略過與截斷、Q4 回件缺欄、ledger 零命中及 inventory 截斷／封存保護。E6 凍結與中斷續跑先做最小合成案例。固定版 QA 取第一個埠的問題已交 #997，見下方。 | #967 候選。清理工具測試獨立於 [#977](https://github.com/Polalalabear/amidst/issues/977) 的處置。 |
| P2 · 研究因果範圍與分母 | **先確認口徑，再隔離重驗。** N5 參照框時序、R004 分母、LIVE 召回缺鍵、舊 LIVE／E7／E8 完整性、暖機與錯跟缺值、WP5 全拒或全備援的有效分母。依原收據查歷史採用情形。 | [#982](https://github.com/Polalalabear/amidst/issues/982)／[Draft #974](https://github.com/Polalalabear/amidst/pull/974) 覆蓋明列的 E6 缺值與 E8 同名診斷，其餘是 #967 候選。 |
| P2 · 導覽、權威架構與紙本 | **可修現行或非權威導覽；權威措辭和重產由原維護線處理。** D05 架構說法待對照。D07 三處舊指向仍待維護者核對。D08、四個工程連結及 E8 主組導覽可沿固定提交修復。D01 的舊 pin 導覽見第 1 項。 | [#954](https://github.com/Polalalabear/amidst/pull/954) 涵蓋 D05 README、D06 紙本 README、D10 總帳讀法。[#983](https://github.com/Polalalabear/amidst/issues/983) 提供現行接工入口；D06 重產須走紙本線，[#923](https://github.com/Polalalabear/amidst/pull/923) 是 tracker 報告。 |
| P3 · 顯示重複與歷史工具 | **隨功能改動或重啟時處理。** C07 時鐘格式、D09 Vega 註解的凍結依賴、舊 Colab 套件重用輸出與 RETURN。舊 W1 補填須綁樣本、W2 乾跑須驗 arm，舊 Blender 需比對非連續 GAP，yyin 需驗未完成 CSV 回存。 | [#919](https://github.com/Polalalabear/amidst/pull/919) 已交播放定位候選，C07 格式化仍開放。D09 的 Event Viewer 半項見第 1 項。歷史工具先用合成輸入驗證。 |

## 查驗程度

文件與程式線核對固定樹、blob、行號、開放 PR 路徑、忽略規則、關鍵入口及 CI log。合成探針復現 WSGI、shared clone、版本與 Git 路徑問題。文件層僅驗相對連結、選定權威路徑和 symlink；缺路徑候選逐筆定位仍見來源留言。原始素材、GT、模型權重、憑證與本機資產內容維持唯讀邊界，完整服務、端到端瀏覽器、模型／渲染及全測試留各工作項執行。彙整只交本盤點，歸檔、正式 pin、原檔與 PR 狀態由各維護入口處理。 [文件線](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7439004029) · [程式線](https://github.com/Polalalabear/amidst/issues/967#issuecomment-7439034175)

## 固定版本的逐路徑覆蓋

[逐路徑清單（CSV）](data/repository_audit_coverage.csv) 以 `ecf6caf1` 的 2,945 個 Git 檔案項為分母，同一路徑僅列一次。Git 路徑已列齊。CSV 的核讀層級、可查區間和行數反映本次交付時點。完整測試狀態另看各版本收據。工作區 LOCAL 另看[整理總帳](../index/CLEANUP_LEDGER.md)及 [#977 複核清單](https://github.com/Polalalabear/amidst/issues/977)。

| 欄位 | 判讀方式 |
|---|---|
| `review_group` | 核讀分區。測試分為 Q1–Q5／評估（q）、unit／fixtures、整合八區（integration）、瀏覽器（browser）及其餘測試（coord）。另依各區分出前端、文件、設定、評估腳本與後端分批；此欄不授予分支寫入權。 |
| `method`、`read_range` | `read_all` 是實讀完整內容；`read_partial` 僅所列區間；`identical_blob` 以相同內容核對；`structure_only` 查結構；`metadata` 僅允許層級的檔案資訊；`tree_only` 尚只有 Git 樹清冊。另列 notebook 原始碼、symlink 目標及雜湊比對。結構、雜湊和檔案枚舉不計作逐行閱讀。 |
| `blob`、`bytes`、`scope_or_finding` | 固定來源、Git 檔案大小及該批核對註記。生成收據、凍結資料及 symlink 依原用途解讀，大小不代表可回收量。reported_lines_read 按實讀區間去重。notebook 只算各 cell 來源，其他僅結構或資訊檢查的行數留白。 |

<!-- 967-coverage-snapshot -->
2026-12-05 原快照登記固定 main 全部 **2,945 個路徑**，其中 1,720 個全文核讀、62 個只讀具名段落、5 份 notebook 核對 source cells。這三類合計 375,503 行，未包含 notebook 輸出。結構檢查 216、Git 或檔案資訊 911、結果雜湊 27、symlink 3、相同 blob 1。只有樹清冊、尚無進一步查驗的路徑為 **0**。同一路徑只計一次。 [12 月 5 日固定 CSV](https://github.com/Polalalabear/amidst/blob/4be17df4829680ee403777df22cf5fb6c3c4628f/docs/engineering/data/repository_audit_coverage.csv)

原清單 SHA-256 為 `f27d331c50084b0a734f86e53a59ce5a2c156ba82d175c1fafd0d936d1234e06`。
<!-- /967-coverage-snapshot -->

### 2026-12-06 補讀原有部分與結構項目

[#988](https://github.com/Polalalabear/amidst/issues/988) 續看原有 62 個部分核讀、216 個結構檢查，共 278 個路徑。固定來源仍是 `ecf6caf1a52f155083cff40976adc8165e0126f1`。先讀現行規格、契約、核驗與報告入口，再查歷史來源。補讀與原有實讀區間取聯集，結構掃描、相同 blob 比對與連結存在檢查不算實讀行數。CSV 的路徑、blob、bytes 和原核讀分區可回查。凍結成果、GT、原始素材與真人回件維持原邊界。

<!-- 988-summary-start -->
| 補讀分區 | 原路徑 | 全文 | 具名段落 | 結構 | 相同 blob | 去重新增實讀行 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 根目錄及文件 | 119 | 42 | 45 | 32 | 0 | 7,628 |
| 設定、資料、腳本與測試 | 68 | 16 | 21 | 31 | 0 | 7,339 |
| 報告及人工審查的程式、模板和公開作業說明 | 91 | 73 | 16 | 1 | 1 | 18,290 |
| 合計 | 278 | 131 | 82 | 64 | 1 | 33,257 |

更新後 [CSV](data/repository_audit_coverage.csv) 仍為 2,945 個唯一路徑，其中 1,851 個全文、82 個具名段落、64 個結構、911 個檔案資訊、27 個結果雜湊、5 個 notebook 來源、3 個 symlink 和 2 個同 blob。實讀累計 408,760 行。新清單 SHA-256 為 `ba1c2cd5ce19ad6e86034323a4a49258c6655961d79e0b2f90f7f41f853941db`。每列的 `scope_or_finding` 記補讀分區、查到的限制或原層級保留原因。
<!-- 988-summary-end -->

**入口連結。** 本輪對文件與根目錄的 115 份 Markdown 做一般相對連結目標檢查，838 筆中 714 筆存在於固定 Git 樹、124 筆不在該樹。這含歷史路徑，未逐一驗外部網站或所有 Markdown 錨點。現役入口優先處理下表，歷史檔按清理帳本找固定版本。

| 已核事項 | 影響與可驗方式 |
| --- | --- |
| README 的雙語 N 系列狀態 | 固定 main `README.md:91,174` 對報告是否已合併說法相反。[#954 固定 README](https://github.com/Polalalabear/amidst/blob/ecc7d3de263fec4e426676c0e7e0652c173f1622/README.md) 雙語已改用 tracker 與文件導覽，仍走原 Draft 審查。 |
| Workbench UI 提案與 D340 Agent | `DEMO_UI_SUPPORT_V1.md:39` 的提案寫 v3_1 僅在 #294，固定 main 已有兩張圖及 registry pins。WP1 Agent schema 的舊設計連結改由[固定歷史來源](https://github.com/Polalalabear/amidst/blob/46f0a71f611239d845e3e0e047e6b48b27f55fa1/docs/design/AGENT_DECISION_V1.md)查證。現行 LIVE fields L43 將 `reject_reason` 定為規則診斷，Agent 候選邊界用低分／非紅藍的合成觀測核對，與舊 WP1 規則各依其版本。 |
| 研究及驗收的舊相對連結 | E3 預登的 F1 重算、E6 執行紀錄的錄製來源，分別可走[統一評分器重算](../evaluation/agent-versus-rules/README.md#f1-統一評分器重算)及[E6 12 段錄製](../evaluation/agent-versus-rules/README.md#e6-12-段錄製)。#720 原重現命令附的收據可從[固定歷史收據](https://github.com/Polalalabear/amidst/blob/64f7aae609ab6ba5966dc5d1fde2df8388c5cd12/docs/operations/DEMO_ZERO_COST_720_20261124.md)定位。正式模板與歷史輸出仍由原工作線維護。 |
| LIVE A/B 的 HUD 歷史入口 | `LIVE_MODE_AB_V1.md:6` 的舊交接及 D210 的舊文件路徑已不在固定樹。HUD 原定義見[固定歷史交接](https://github.com/Polalalabear/amidst/blob/85b37f2f1f3eea64215b0a642978586460920ca8/docs/operations/LIVE_MODE_HANDOFF_20261116.md)，當時設計與[實機 A/B 證據](../live-mode/LIVE_AB_HANDOFF_20261118.md)分開。 |
| LIVE 的靜態隔離範圍 | `configs/architecture/inference_import_rules_v1.json:4–9` 的靜態掃描包含 Q1–Q5 和 Workbench v2，LIVE 有另行測試。先以合成資料比對 LIVE 請求、工具回傳和 pipeline import 的覆蓋差異，目前證據是靜態掃描範圍。 |
| 報表生成的引用核對 | `report/data/build_data.py:70–74,106–114` 用固定版本函式與記憶體內的合成 Markdown 重現兩種缺口：有引用片段時仍接受不相符數值，找列可能跨到下一標題。候選修法以明示數值核對及表格邊界做回歸，正式報表本輪未重產。 |
| N3 零延遲組的報告摘要 | `report/tracker/latex/sections/overview.tex:24` 把 60.83% 放在完美答案列，同檔 L42 與 `n3.tex:35–39` 列為真實回答的零延遲組。交 [#923](https://github.com/Polalalabear/amidst/pull/923) 原報告維護者核對摘要與固定結果來源。 |
| 歷史研究的分組及分母 | [P1／P3 結果](../evaluation/TRACKER_P1P3_RESULTS_20261201.md) L66 的涉目標錯併 635 次，分成刪掉目標 307 次、保留目標 328 次，引用 L93 時須分開說明。[P2 收據](../evaluation/TRACKER_P2_CONTINUATION_20261201.md) 依 §4 及 L303–306 的具名結果列 `oracle` 53.85%、`oracle-full` 75.72%，歷史凍結預登維持原件。 |

### 測試與正式驗收的界線

- **CI 的分母。** [#974](https://github.com/Polalalabear/amidst/pull/974) 補了特定 WSGI、來源及時間軸測試；[錄製工作台](https://github.com/Polalalabear/amidst/issues/978)另查同一 run 的真實路由。Q3 相容 API 的單元測試與現行 Spotlight 路由各有自己的輸入、處理和斷言。回報時分列各條路由實際跑過的案例。
- **Q1 答案的來源。** `tests/fixtures/q1q5_conformance/build_fixtures.py` 的 `q1_ready` 是契約格式樣本，查詢類別和回傳的代表觀測可能沒有對應到合成索引中的同一個偵測。另以實際搜尋查一份合成索引，獨立核對相機、類別和觀測編號，就能驗證這層來源關係；目前不能據此判定正式搜尋回傳有誤。
- **畫面可讀取的時間。** Measurement B 定義以影像成功解碼為終點；`tests/perf/measurement-b/inject.js:64` 會吞掉解碼拒絕，後續仍可得到計時。宜用成功及拒絕兩種合成影像核對成功數與失敗數。此項只涉及量測工具，不據此更改現行效能或人工節時結論。
- **本機清理證據。** `scripts/inventory_local_assets.py` 從離線 JSON 匯入引用清單時，只看到所需欄位仍不足以證明 GitHub 範圍抓齊。合成案例另確認，有封存引用的舊檔，以及與保留項同內容的封存檔，都可能進入移除候選。建議另測規格錯誤、標明截斷的匯入與封存保護優先順序；不能直接依工具輸出刪除。#977 仍需逐項複核，本輪沒有刪移。

### 先看會影響驗收的缺口

以下按固定 main 的合成探針或原始碼判讀。正式錄製、凍結實驗、付費呼叫及真人操作均未重跑，歷史結果受影響與否仍為 `UNKNOWN`。修正與驗收時間是各項獨立估計。

| 區段 | 已核對的行為 | 建議的修正與驗法 | 既有分工／估時 |
| --- | --- | --- | --- |
| 工作台切換錄製 | `frontend/workbench-v2/monitor-room-view.mjs:53–79` 在等待影格後沿用當前的相機清單。合成 A、B 共用同一相機，A 晚到的影格在 B 被標成 READY。 | 將結果繫結錄製與選取版本，舊請求返回時釋放影格。交錯兩次切換，逐一核對顯示的來源和時間。 | 工作台維護者，1–2 小時。#961 的 #978 驗同一錄製的回放，這裡另外驗切換中的舊回應。 |
| E6 離線分類 | `scripts/evaluation/check_e6_data_separation.py:92–95` 對缺值套預設。合成 15 tick 中，目標存在但缺可見性會被列為完全盲區，只給目標編號會被列為真正離場。 | 驗證 present 為布林、可見性為明確清單，分列缺值、無效值和明確空清單的收據。先查既有輸入是否符合契約，再決定是否須複核數字。 | E6 評估維護者，1–2 小時。保留原封存結果。 |
| 付費呼叫的共同上限 | `src/amidst/q1q5/api_budget.py:173–182、235–259、269–294` 的兩個獨立 guard 可共用同一本帳，但各自保留預算。合成零費用探針重現雙方都拿到保留額。 | 在共同帳本上原子保留與結算，以兩個實例同時請求驗總額。修正前，同一預算的付費工作循序執行。 | ApiGuard 維護者，2–4 小時。#976 處理帳本落點。沒有實際超支紀錄。 |
| Event Viewer 的圖片快取 | `frontend/event-viewer/app.mjs:16–24` 的載入回呼重新用 URL 查快取。合成載入順序已重現舊錯誤寫入新項目，或項目已清除而報錯。 | 回呼只更新原項目，驗清除、同 URL 重建與反序完成。 | Event Viewer 維護者，0.5–1.5 小時。#963 已更新啟動方式與工作台靜態資源，此處另驗圖像生命週期。 |
| E8 同名 checkpoint 匯入 | `scripts/evaluation/e8_score_run.py:72–95` 及其測試只驗相同副本。合成同名但內容不同的兩份輸入，互換先後即改變採用的答案。 | 同內容可去重。衝突時先驗 pack 指紋與合法替換規則，將選用來源寫入收據，雙向排序各測一次。 | E8 評估維護者，1.5–3 小時。沒有證據顯示封存批次含此類衝突。 |

## 本輪修正驗收

### 工具列與時間軸組合驗收

**12 月 6 日，隔離組合 `db0daddc` 通過標準驗收 24/24、附加驗收 18/18。** 兩份修改各自推回原 PR，CI 各 6/6。使用者依 D522 核准後，本機正式 8785 已快轉至同一組合。[正式啟用與冒煙](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399) · [權威 pin](https://github.com/Polalalabear/amidst/blob/b18bdc7b511ab5068385e91be1cbbbeabcc2713c/docs/operations/DEMO_8785_PIN.md#1-目前-pin)。遠端 main 未合入此組合，#955 未變更。開錄前先核對實際執行版本。

| 修改與來源 | 如何複驗 | 結果 |
|---|---|---|
| [#963 工具列](https://github.com/Polalalabear/amidst/issues/960#issuecomment-7451895963) `fa1ba71b` | A4 開研究重播，比較進度提示出現與消失，切到 B4 | 1280、1360、1361、1440、1920 寬位移均 0 px。研究 27/27，預設 B1 9/9 |
| [#919 時間軸](https://github.com/Polalalabear/amidst/issues/909#issuecomment-7451844397) `9fe92c8d` | B4 在 900、1440 寬點 1.1 秒，拖出列尾，再以鍵盤逐格 | 同組測點從 6/16 到 16/16 命中。1.1 秒落在盲區，28.8 秒對到 101 教室第 144 格，列尾為 42 秒 |

首次組合 `d80f37b5` 的寬度規則違反既有桌面測試。改用共用間距後，保留原測試，從頭重驗 Workbench 649/649、Python 699/699、LIVE 157 通過及 2 項預期跳過。Q2 缺來源時同一錄製取幀為零，有來源可解碼。研究回放 15/15。B4 追蹤數字與下方同段比較一致，兩項介面修正沒有額外提升跟對率。

LOCAL `local/evidence/gate-963-db0daddc-20261206/RESULT.txt` 一檔 2,811 bytes，SHA-256 `f2594bccdd43b4a3815cbc24bf16dc6d95134f130635bb14002f6faa3516f33b`。

[兩輪完整收據與命令](https://github.com/Polalalabear/amidst/issues/960#issuecomment-7452037396)涵蓋失敗原因、補驗與未驗範圍。新版同目錄含清單 374 檔、122,927,075 bytes，373 項校驗通過。`SHA256SUMS` 的 SHA-256 為 `3404b33fecd92f27bad4361d274ace344cb76486659c2ef31390009cf238559f`。本次使用的收據最晚須於台灣時間 12/7 12:03:36 預檢，13:03:36 到期。本次已在期限內核准。

**如何重建同一份隔離程式。** 下載本頁同版的[組合清單](data/demo_composition.json)，把 `SPEC` 設為該檔的絕對路徑。只在獨立驗收副本執行，需 Git 與 jq。先讀兩份原 PR 的固定提交，再把 #919 相對來源的完整差異套到 #963。下列步驟只建暫用索引及本機驗收提交。任一步失敗就停止，不可沿用舊收據。

```sh
set -eu
a=$(jq -r .pr_963 "$SPEC")
b=$(jq -r .pr_919 "$SPEC")
base=$(jq -r .patch_base "$SPEC")
git fetch --no-tags origin "$a" "$b" "$base"
scratch=$(mktemp -d "$(git rev-parse --absolute-git-dir)/qa.XXXXXX")
git diff --binary --full-index --no-ext-diff --no-textconv "$base" "$b" > "$scratch/change.patch"
(
  export GIT_INDEX_FILE="$scratch/index"
  git read-tree "$a"
  git apply --cached --3way "$scratch/change.patch"
  git diff --cached --check "$a"
  tree=$(git write-tree)
  test "$tree" = "$(jq -r .tree "$SPEC")"
  export GIT_AUTHOR_NAME='Amidst QA' GIT_COMMITTER_NAME='Amidst QA'
  export GIT_AUTHOR_EMAIL=qa@amidst.invalid GIT_COMMITTER_EMAIL=qa@amidst.invalid
  export GIT_AUTHOR_DATE="$(jq -r .commit_time "$SPEC") +0000"
  export GIT_COMMITTER_DATE="$GIT_AUTHOR_DATE"
  id=$(git -c commit.gpgSign=false commit-tree "$tree" -p "$a" -m "$(jq -r .message "$SPEC")")
  test "$id" = "$(jq -r .commit "$SPEC")"
)
test -z "$(git status --porcelain)"
git switch --detach "$(jq -r .commit "$SPEC")"
```

在該副本依 `docs/operations/DEMO_8785_PIN.md` §2.1–2.2 備齊獨立依賴，指定新收據目錄與當前正式基準重跑。重建時只做隔離驗收，到核准前停止。正式候選若是另一個提交，即使兩份差異都已納入，也要重驗。

### 修正前的對照（以下為換版前快照）

**12 月 6 日首輪隔離驗收。** [#963](https://github.com/Polalalabear/amidst/pull/963) 固定 `da0133e5`，從正式 `9031c2cc` 比較。首輪缺瀏覽器依賴，只補隔離副本後重跑原流程，24/24 通過。依同提交的 [§2](https://github.com/Polalalabear/amidst/blob/da0133e5201dd60cf4cf15273995e352155865b3/docs/operations/DEMO_8785_PIN.md#2-換-pin-流程) 可重跑。LOCAL `local/evidence/gate-963-da0133e5-20261206-r2/RESULT.txt` 一檔 2,809 bytes，SHA-256 `e87a3acff9e2e15df0853437f3e253e8738d44fa3908d2bc515987c43b047d9d`。本張收據限台灣時間 12/7 11:12:49 前預檢、12:12:49 前核准。正式服務未切換。完整收據與指令見 [#960](https://github.com/Polalalabear/amidst/issues/960#issuecomment-7451426984)。同目錄封存 406 檔、126,189,759 bytes，清單 SHA-256 `8e04aa4a1554add3e4b75f0ca8ba7b35035cf1bf121981b53816c1d9dc4e6c8b`。

**附加驗收。** 純 B1 的 A4 兩次各 9/9。開研究重播後，1280 寬三次都出現工具列收縮、畫面上移 7.6875 px，標題仍單行。1440 寬未見位移。Q2 舊 A4 封存有來源可解碼，缺來源顯示 UNKNOWN 並解除等待。研究重播 15/15。LIVE 兩項跳過、Ollama 六項及正式啟用後冒煙仍未驗。正式 checkout 缺 Playwright，下次從該處複製依賴前須核齊。

B4 同段 42 秒重驗。可見代理 197 格，跟對 61 → 62，無框 66 → 100。全片 210 格，錯鎖 76 → 41（15.2 秒、36.19% → 8.2 秒、19.52%）。可展示減少誤接的代價，仍有錯鎖。

**修正前的時間軸。** 純候選、[#919 單獨及組合](https://github.com/Polalalabear/amidst/pull/919#issuecomment-7451311772) 各只命中 6/16 個測點。B4 在 1440／900 寬點 1.1 秒盲區，實落約 0.866／0.711 秒。需統一滑鼠與畫格座標，複驗短格、拖曳和鍵盤。連續播放與點選分開驗。重現見原案。LOCAL `local/evidence/colab-995/timeline-919-da0133e5/` 含清單 403,396 bytes，22 項校驗通過，`SHA256SUMS` 的 SHA-256 為 `6b1d2e4c7dd8b97f7623c20eab47274c4cb2461c458dca0f1dcd88280e7dcee0`。

隔離更新工具的有效埠和設定來源另見 [#997](https://github.com/Polalalabear/amidst/issues/997) 與 [#974](https://github.com/Polalalabear/amidst/pull/974)。`8b4b2981` 統一解析生效參數與設定，23 項合成回歸通過。本次受測提交未含該修正。

**研究三交叉核對（#995）。** 18 列全量 E／K 與原分母一致。依逐段統計用 seed 660 重抽 2,000 次，六組配對各五項區間吻合。#930 另核點估計，區間沿用來源。#956 沿用 Vega 診斷。兩包 Colab 輸入逐項比對 CRC 與解壓內容雜湊，含清單各 161、1,793 項。重建請展開到空目錄，另保留 notebook、回答和回放依賴。只有 manifest 不能證明展開完整。本輪未移除資料。

LOCAL `local/evidence/colab-995/research-receipts/independent-audit/` 下列各一檔。以固定來源重算或重新核包，原回答須另存。

| 檔名 | bytes | SHA-256 |
|---|---:|---|
| oral-metrics-verification.json | 9623 | `d5c44823fbaff8b3bb80bc9f29430efd2a2455628ca0434cb8be0665f5506ead` |
| colab-input-zip-audit.json | 1792 | `78427f41cfdc3ec870021c2815062c8bb85e628316bebaf28b1141ecd6af7068` |
| colab-input-dependencies.md | 2591 | `ef189172116710af2369d3a2ed44265f4e34f70a07c74a8c97880eb00f71fbea` |

從下表打開同一提交的程式、回歸測試與操作文件。固定 main 的逐檔清單描述修正前的版本；候選的實際結果另引用 Draft 提交。三個修正提交的 GitHub CI 都已分別通過 6/6。正式部署與歷史成績維持各自收據。

| 驗收項目 | 程式與回歸 | 對應文件與可驗收結果 |
| --- | --- | --- |
| 工作台切換錄製 | [工作台程式](https://github.com/Polalalabear/amidst/blob/9031c2ccc07c2b60bdf65eb290f8996fa146b074/frontend/workbench-v2/monitor-room-view.mjs) · [合成測試](https://github.com/Polalalabear/amidst/blob/9031c2ccc07c2b60bdf65eb290f8996fa146b074/frontend/workbench-v2/monitor-room-view.test.mjs) | [#963 候選操作文件](https://github.com/Polalalabear/amidst/blob/9031c2ccc07c2b60bdf65eb290f8996fa146b074/docs/operations/RECORDED_DEMO_UPGRADE_20261205.md)。在 A 取框與畫面呈現未完成時切到 B，同相機的舊成功與舊失敗都不能更改 B 的畫面狀態。 |
| Event Viewer 同網址重載 | [圖片載入程式](https://github.com/Polalalabear/amidst/blob/9031c2ccc07c2b60bdf65eb290f8996fa146b074/frontend/event-viewer/app.mjs) · [快取與圖片回呼測試](https://github.com/Polalalabear/amidst/blob/9031c2ccc07c2b60bdf65eb290f8996fa146b074/frontend/event-viewer/app-cache.test.mjs) | 同一份候選操作文件。清空快取或重新建立圖片後，舊回應不改新項目、不造成例外或把新畫格標為缺失。[#980](https://github.com/Polalalabear/amidst/issues/980) 兩項合計新增 7 個先紅後綠案例，連相鄰測試 44 項通過。該次收據只涵蓋合成回歸與相鄰測試。 |
| 共用帳本的費用上限 | [兩實例及兩個獨立程序回歸](https://github.com/Polalalabear/amidst/blob/2ed6f255d95d9f3170867ccec8cc0f9162a42985/tests/q1q5/test_api_budget_shared.py) | [#976 操作限制與設計](https://github.com/Polalalabear/amidst/blob/2ed6f255d95d9f3170867ccec8cc0f9162a42985/docs/operations/PAID_API_G7_20261120.md)。86 項通過、6 項嚴格預期失敗。取消預期失敗標記後，六項皆重現同時送出的缺口。[#981](https://github.com/Polalalabear/amidst/issues/981) 的正式機制待審；共用額度暫時循序送出，真實費用 USD 0。 |
| E6 資料完整性、E8 checkpoint 來源 | [離線命令](https://github.com/Polalalabear/amidst/blob/f9eb631fbb933bab179dcfc637b5013007ba6b56/scripts/evaluation/check_offline_scoring_inputs.py) · [回歸測試](https://github.com/Polalalabear/amidst/blob/f9eb631fbb933bab179dcfc637b5013007ba6b56/tests/evaluation/test_offline_scoring_inputs.py) | [#974 操作文件](https://github.com/Polalalabear/amidst/blob/f9eb631fbb933bab179dcfc637b5013007ba6b56/docs/operations/E8_REPRO_20261128.md)。[工作 #982](https://github.com/Polalalabear/amidst/issues/982) 的 35 項合成與相鄰測試通過。對 E6 分別核明確可見、不可見、離場、缺值與錯誤型別；對 E8 核兩份同名檔案是相同副本或內容衝突，正反順序均須得到相同診斷。歷史 E6 分母及 E8 版本替換規則留 Claude 審查。 |

[工作板與分工](https://github.com/Polalalabear/amidst/issues/93) · [逐檔清單](data/repository_audit_coverage.csv) · [口試簡報手冊](../../report/slides/ORAL_PRESENTATION.md) · [口試交接](../../report/slides/ORAL_HANDOFF.md) · [清理候選與原則，暫停刪移](https://github.com/Polalalabear/amidst/issues/977)

完整重現命令與紅／綠對照可查 [UI 驗證收據](https://github.com/Polalalabear/amidst/issues/980#issuecomment-7439901441)、[費用上限收據](https://github.com/Polalalabear/amidst/issues/981#issuecomment-7439901009)及[評分輸入收據](https://github.com/Polalalabear/amidst/issues/982#issuecomment-7439926582)。這些測試不需正式媒體、真人或付費模型。

**12 月 6 日正式啟用收據。** [#990 隔離驗收](https://github.com/Polalalabear/amidst/issues/990#issuecomment-7441971393)記錄 24/24 正式 gate 與 14/14 附加檢查。 [#991 正式啟用與冒煙](https://github.com/Polalalabear/amidst/issues/991#issuecomment-7442244794)記錄使用者核准、D518 換版及正式無頭瀏覽器套件 21/21（含 G1）。 #955 真人計時沿用原固定候選。

### 其他已定位項目

下列項目保留在本冊，由原維護線決定後續，不改動展示候選與封存結果。按「區段／原因／驗法」追蹤，逐檔查閱位置和檢查深度見 CSV。

| 區段與影響 | 依據與下一步 |
| --- | --- |
| 區域追蹤首播可能選錯起點 | `src/amidst/q1q5/core_query.py:1109–1124` 僅找區內最早時刻，而後交出全部同時刻的候選。合成 R1 只涵蓋 A，A、B 同時開始且 B 較長，通用路由首播 B。[區域起點契約 §3.1](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/docs/contracts/Q_CORE_SEARCH_TRACK_V1.md#L154)；Q1–Q3 維護者先釐清 F3 adapter 與通用路由的起點規則，再用同時刻及其後跨鏡兩案測試。另見 [#979](https://github.com/Polalalabear/amidst/issues/979) 的部分時窗修正。 |
| Spotlight 模型輸出可能換掉已辨識地點 | `src/amidst/q1q5/nl_query_parse.py` 的合成解析可將 R101 換成另一個允許地點，負的相對秒數也可能變正。按使用者原句、已辨識條件與模型建議逐欄比對，兩個問題分測；[#962](https://github.com/Polalalabear/amidst/issues/962) 的介面處置另議。 |
| LIVE Agent 所見候選與 D340 有落差 | `src/amidst/live_mode/{server,tracker,service_decider}.py` 的合成偵測器顯示部分低分或非紅藍候選在發問前已被濾除。先依規則與 Agent 模式分別列出收到的相機、候選編號與丟棄原因，再確認哪道門檻應適用。沒有使用真實人物或新模型。 |
| N5 評估可能看見查詢之後才出現的參照框 | `scripts/evaluation/tracker_n6_appearance.py:127–136`、`tracker_n5_cloud.py:175–195、251–258`。合成查詢位於 tick 5，參照框來自 tick 10。以早於、同時、晚於參照框三案核對。現有封存配對有無此情形仍未知。 |
| 舊 R004 跟對率的分子與分母可能不一致 | `src/amidst/evaluation/gt_scoring_r004.py:79–101` 允許短時間延續框記入 CORRECT，但分母僅計當下可見列。在兩列合成條件可得到 2/1。先對齊可見跟對與延續框要回答的問題，再查舊報表是否使用此 scorer。 |
| 暖機延遲與缺少錯跟秒數 | `src/amidst/evaluation/e8_vega.py:694–708` 在未超過暖機輪數時會重用冷啟樣本。`scripts/evaluation/generate_unified_analysis.py:623` 將可用列中缺少的錯跟秒數畫為零。分別以全冷啟、部分暖機、明確零和缺值測統計及圖文一致性。 |
| 合約檢查涵蓋程度 | `src/amidst/evaluation/q1q5_conformance.py:3242–3254、4338` 有逐筆檢查上限，也有缺必要環境而略過的檢查。看報告時核實際執行、略過與截斷筆數，另測只有略過檢查的退出狀態。 |
| 舊 Colab 套件重用輸出資料夾 | `scripts/live_mode/build_adjudication_colab_pack.py:185–212` 可把原有輸出一起打包，`scripts/live_mode/colab_pack/verify_pack.py` 略過 RETURN。以全新合成資料夾驗是否拒絕未列入的舊檔；沒有查到或宣稱有真實資料外流。 |
| 清理收據可能零項仍通過 | `scripts/artifact_ledger.py:276–280、306–308` 的合成 ledger 使用拼錯的條目編號，實際核驗零項仍輸出 PASS。清理複核要列命中編號、數量與雜湊；補已知、未知與混合編號三案。本次未對 #977 的候選執行任何刪移。 |
| E6 凍結與中斷恢復狀態 | `scripts/evaluation/e3_cases/finalize_e6.mjs:20、51–59` 可在個別 gate 未過時仍寫出凍結檔，`e6_verdict_run.py:40` 用狀態文字識別凍結。`e6_arms_run.py:352–373` 可留下中斷的部分記錄，重啟時依檔名略過。建議以失敗 gate、模擬中斷、重啟各驗一次，再評估現有上游是否已攔下。 |
| 舊 LIVE 困難集與 E7、E8 評分完整性 | `scripts/live_hardset_compare.py:81–101、381–388` 及 `scripts/evaluation/build_e7_colab_pack.py:84–123` 的合成缺值可進入不可見類。`src/amidst/evaluation/e7_scoring_bridge.py:365–395` 的有答案子集可得到不同正確率。重啟舊研究時，要把缺 tick／缺答案、明確不可見和有效樣本量分開；#982 只覆蓋明列的 E6 與 E8 檢查。 |
| LIVE 偵測召回的分母 | `scripts/live_mode/detection_score.py:16–23` 篩完 eligible labels 後還要求鍵存在於 detections。缺整個偵測鍵可能從分母消失。用同一份三標籤合成資料，分別驗空偵測與缺鍵，再解讀該分數。 |
| 歷史 WP5 的狀態與證據 | `src/amidst/agent_eval/` 的合成檢查發現，所有決策點都被預算 guard 擋下或全部使用備援時仍可能出摘要 OK。GPU 指示的 CLI 與 API 讀數亦可能不同。重用時核對有效答案分母、提供者、硬體讀數與來源，不能只讀 OK；各檔證據行號列於 CSV。 |
| 人工回件的缺欄處理 | `scripts/import_team_review_pack.py:53–85、194–195` 在合成 Q4 CSV 有表頭、末欄缺格時會拋出例外，整包未產生輸出。以 T、F 各一列缺格與空字串測格式提示，保留正確回件。未讀真人回件。 |
| 現行 schema 的規格表與契約版本 | `docs/specs/Q1Q5_PRODUCT_SPEC.md:117–129` 保留 v1 表與 v2 待確認說明，第 369 行已列 v2 來源。`docs/contracts/Q1_Q2_FIRST_DEMO_V1.md:1520–1523` 提供契約依據。先由規格維護者對照後更正表內文字，保留契約 pin。此項為文件矛盾，沒有據此判定產品走錯版本。 |
| 正式 pin 文件的舊導覽 | `docs/operations/DEMO_8785_PIN.md:3` 的兩個舊入口已移除。可用 `docs/index/README.md:3–6` 和 `docs/index/CLEANUP_LEDGER.md:339、709` 對回舊版。修連結時維持 pin 值、切換程序及歷史收據。 |
| 舊 Q1–Q3 查詢工具的通過條件 | `scripts/verification/q1q3_functional_20.py` 用有解析結果的題目算檢索分母。合成 20/20 解析失敗時，檢索分母變為零，命令仍正常結束。驗收時應同列解析成功數、檢索分母與拒判規則；歷史工具的退出碼不足以判斷現行產品。 |
| E8 的主組與舊版入口 | `docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md` 的舊 L2 主組與 `E8_R1_INDEPENDENT_20261129.md` 的 D424 重選須按版本區分。L1 閉迴路尚未執行，H2 未檢定。導覽引用獨立複核，留存原版報告與數值。 |
| 工程文件的替代入口 | `AGENT_RETRIEVAL_BOUNDARY.md:11、13` 和 `LOCAL_CAMERA_PILOT.md:6` 的三個舊連結可從刪除前提交 `3d012ff995bf12db2e9442e6304fdecc6cb04fb2` 定位，`R004_GRAPH_RECEIPT.md:91` 的雜湊側檔可從 `d3b830009c4af186608163599a722693b79eef91` 定位。四個來源都核過 Git 物件。現行入口可按系列互鏈，無須恢復或搬移凍結資料。 |
