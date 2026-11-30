# 本機 `local/` 刪除紀錄（2026-11-30，D448）

> 狀態：**已刪除**（2026-11-30，協調對話執行）。可用空間 5,817,596 KB → 11,078,832 KB（`df -k ~`），釋出約 5.0 GiB。逐項 149 個 `local/evidence` 項目、`local/data/demo-owned-v1/models/ollama/`、`~/amidst-scratchpads/` 已刪；§4 例外未動。API 帳本 23 檔已先複製到 `local/evidence/api-usage/archived-ledgers/`（`SHA256SUMS` 23 行，`shasum -c` 全部 OK）。本文件以 PR 提交到 `docs/index/`，並在 `CLEANUP_LEDGER.md` 加一列指向本文件（D409）。

## 0. 空間掉落的原因（Codex 唯讀調查，`codex exec -s read-only`）

- `/private/var/vm` 的 swap 檔持續增加（`swapfile8` 2026-11-29 22:24、`swapfile9` 2026-11-30 01:25，各 1 GiB）。swap 和 Data volume 共用同一個 APFS 容器，所以 Data 的已用量不變，可用量卻下降。
- Data volume 沒有 APFS 本機快照。
- 使用者懷疑的「另存新檔而不改舊檔」確實有發生（例如 `progress_v2.md`、`ledger_v2.md`），但同組檔案合計只有約 1 MiB，不是主因。

## 1. 授權與範圍

- 授權：使用者 2026-11-30 在協調對話中指示「直接移掉，把過去那些用不到的也都移掉，若整個資料夾不會用，也整個移掉不要只是清空」，並要求寫一份刪除紀錄文件，記錄每項東西的功能、核心目的（要解決的問題和解法），以及刪除原因。
- 起因：磁碟可用空間從約 7.9 GiB 降到 3.7 GiB，低於 5 GiB 的停工線，檔案歸檔 session 無法開工。
- 方式：永久刪除，不另留本機備份。整個資料夾不再使用時，就刪掉整個資料夾，不只清空內容。
- 合計：149 個 `local/evidence` 項目約 4.86 GB、ollama 模型 1.3 GB、舊 scratchpad clone 0.5 GB，共約 6.7 GB。

## 2. 判定方法（以程式碼為準）

1. 對 `local/data` 與 `local/evidence` 共 238 個頂層項目，用 `git grep -F <名稱>`（commit `85bdf6ce`）搜尋 `src scripts configs frontend tests *.command *.ps1`。程式引用數為 0，且不是 `local/demo-pin.json` 所指的 gate，就列為「不綁專案」。
2. 文件（`docs report README.md`）對這些項目的引用，只有「LOCAL 路徑＋SHA-256」的來源標示，沒有程式讀它們。刪除後，結論與數字仍留在 repo 的文件和報告裡，只是不能再拿原檔核對那個 SHA。
3. 另外三項（`e3-652`、`e3-reappearances`、`e6-formal-det`）有評估腳本引用，但都是已結束實驗的輸入：E3 結論在 D354，E6 正式執行已完成。重跑 E3 或 E6 時才需要它們。（**更正見 §3.5**：E3 兩個資料夾裡的 GT，E8 重評也要讀。）
4. `local/data/*` 全部有程式引用（demo 與場景來源），不刪，唯一例外是下面 §3.1 的 ollama 模型。

## 3. 刪除項目（依功能分組）

每組寫明：功能、核心目的（問題 → 解法）、刪除原因。逐項清單（名稱、KB、檔數）在 §5。

### 3.1 本地 Qwen3 1.7B 模型：`local/data/demo-owned-v1/models/ollama/`（1.3 GB）

- **功能**：ollama 格式的 `qwen3:1.7b-q4_K_M` 權重（1 個 manifest、5 個 blob），隨 owned demo 包一起複製。
- **核心目的**：2026-10 想讓 Q3（解析使用者問句）在本機用小型 LLM 執行，不依賴雲端。解法是把 Qwen3 1.7B 放進 demo 包，再用 `benchmark_q1q5_local_models.py`、`diagnose_q1q5_ollama.py`、`diagnose_qwen3_untruncated.py`、`measure_q1q5_contention.py`、`probe_q1q5_ollama.py` 量測速度、截斷，以及和 demo 同時跑時的資源競爭。
- **刪除原因**：
  - `configs/demo_integration_local.json` 標記為 `"execution": "NOT_IN_THIS_RECORDED_DEMO"`。8785 和 8791 的執行路徑都不載入它。
  - Q3 預設走規則模式，Agent 模式走 OpenAI 並經過 ApiGuard（D340）。
  - Colab 上的評估會自己 `ollama pull`，不讀這個資料夾。
  - 10 月的診斷結論已記在 `docs/engineering/Q1Q5_QWEN*` 文件中。
  - 需要時可以用 `ollama pull qwen3:1.7b-q4_K_M` 取回。
- **連帶修改**：`scripts/check_demo_dependencies.py` 會比對這些 blob 的 SHA，所以要改成：當 `models.execution` 是 `NOT_IN_THIS_RECORDED_DEMO` 時，模型不在場就記為 `SKIPPED_NOT_EXECUTED`；模型在場時照舊驗證。另外補 focused test。

### 3.2 8785 換 pin 的舊 gate 紀錄（15 項，477 MB）

- **功能**：每次 8785 換 pin 前跑的驗收 gate 輸出，包括 `RESULT.txt`、AC 瀏覽器截圖、服務 log、Agent 探測和帳本。
- **核心目的**：8785 是對外 demo，換到新 commit 前必須證明能啟動、AC1–AC8 都通過、沒有超額付費。解法是用 gate 腳本逐項產生 PASS 紀錄，使用者看完 `RESULT.txt` 才核准換 pin。
- **刪除原因**：pin 已經換到 `85bdf6ce`，它的 gate `gate-pin-20261129-85bdf6ce` 保留不刪。舊 gate 只代表過去版本的驗收，結果已記在交接文件和 `DEMO_PIN_GATE_*` 文件中。

### 3.3 即時模式（LIVE）與 ApiGuard 的開發收據（39 項，37 MB）

- **功能**：Codex 的 cx5xx／cx6xx 任務、LIVE A/B、relock、外圍場景、選單 UI 和 8791 重啟留下的 focused test log、瀏覽器截圖、`MANIFEST.json`。
- **核心目的**：即時模式要讓追蹤、失聯後重新取得、A/B 雙畫面和 Agent 介入都可以驗證。解法是每個任務附上可重跑的測試指令和收據，審查者據此核准。cx651 是 ApiGuard 旁路修正（G7）的收據。
- **刪除原因**：程式和測試都已合併在 `main`，可以用 repo 裡的測試指令重新產生；文件只記 SHA。

### 3.4 工作台 v2、海報與 demo 的 UI 截圖和 mock（31 項，238 MB）

- **功能**：工作台 v2、8 鏡頭牆、spotlight 事件查詢、紅衣 B1、交接投影 audit 等 UI 改動前後的截圖、mock 和瀏覽器流程 log。
- **核心目的**：UI 改動要讓使用者看過才算數，而且測試要無頭（D334）。解法是在無頭瀏覽器截圖，附在 PR 上給使用者審查。
- **刪除原因**：PR 都已審查並合併；截圖可以從 `main` 重拍。`recorded-workbench-20261129`、`workbench-fix-20261129` 裡的 API 帳本會先保存（見 §4）。

### 3.5 已結束實驗的原始輸出（49 項，2.51 GB）

- **功能**：E3–E8、E8b、WP5 OpenAI 校準、LIVE T1／spike／advisor／tracker 量測、F3／F4、H6 八鏡頭、hardset 對照的原始輸入、執行 log、評分輸出和 Colab 包。
- **核心目的**：驗證研究假設 H1–H7，也就是「看圖 Agent＋空間資訊」能不能勝過規則或 RT-DETR。解法是先預登記，再在固定輸入上執行、評分，結果用 Holm 校正後寫進報告。
- **刪除原因**：
  - 數字和結論已經寫進 `report/data/*.json`、`docs/evaluation/*`、論文和海報。
  - 各實驗都已有結論：E3 不支持（D354）、E4 中止（D356）、E6 完成、E8 r1／Vega 和 E8b 完成。
  - Colab 包 `e8-pack`、`e8-vega-pack`、`e7-colab-pack` 已在 2026-11-29 上傳到使用者的 Google Drive（`DRIVE_UPLOAD_20261129.txt`）。
- **注意**：
  - `configs/reproduce/artifact_manifest_v1.json`（#728 重現包，目前 deferred）列了 `e3-652`、`e3-reappearances`。刪除後，該 manifest 的這兩筆要標「已刪除，需重新產生」。
  - `e6-formal-det` 是 `scripts/evaluation/e6_detect_formal.py` 和 `scripts/experiments/run_all.sh` 的輸入，重跑 E6 時要重新偵測。
- **更正（2026-11-30，刪除後發現；#734 後續 PR）**：
  - `e3-652-20261122/` 與 `e3-reappearances-20261122/` 含 E3 16 段的 Ground Truth（`gt-boxes/*.a-log.json`）。不只重跑 E3 需要：E8 重評也讀這 16 檔（`scripts/evaluation/e8_score_run.py`、`scripts/evaluation/e8_independent_r1.py`）。§2 第 3 點與本節原先漏列。本機沒有原檔副本。
  - 替代：重建檔 `local/evidence/e3-gt-rebuilt-20261130/`（19 檔；`SHA256SUMS` 的 SHA-256 `e608060e8e3f944337ab86b9990c839a5d09ec62e25eb113a978043f15e83385`，`MANIFEST.json` `95ae62491f105a29e3f0858e6a06c1d32df1b673a4b23121f92fb3309b7db70e`）。由 `scripts/evaluation/e3_gt_rebuild.mjs`（[PR #846](https://github.com/Polalalabear/amidst/pull/846)，已合併 `b98434e6`）在 Node 重放產生，不渲染、不推論；核對方法與結果見 [`TRACKER_FIRST_REDESIGN_20261130.md`](../evaluation/TRACKER_FIRST_REDESIGN_20261130.md) §7.7。
  - **重建檔不是原檔**：原檔含錄製當下的 `t_capture` 與 source a-log 雜湊，無法逐位元重建，E8 r1 釘選的 GT 清單 SHA-256（`bea9a8fe…`）對不上。`e8_independent_r1.py` 依原資料夾的 `CORPUS.json` 與該清單雜湊檢查，不能直接用重建檔重跑；`e8_score_run.py` 依 `mac_index.json` 的 `gt_roots` 取檔，改指向重建檔後能否得到相同結果，本更正沒有執行驗證（PR #846 §7.7 的閘門是用它自己的腳本核對）。
- **更正二（2026-11-30，#854）**：這兩個資料夾還含 E3 14 段（A1–A3、B1–B5、C3–C6、D1、D2）的完整影格，N6／N5 外觀研究需要，本節原先漏列（E3-C1、C2 的影格另存於 E8 Vega 包）。替代方式：另一條工作線正用凍結錄影器重產到 `local/evidence/e3-frames-rebuilt-20261130/`（逐段以 `rgb_index_sha256` 或逐偵測 HSV 值驗收；SHA-256 不適用：尚未完成），**本更正寫成時重產中**，驗收結果見 [#845](https://github.com/Polalalabear/amidst/issues/845)。

### 3.6 舊的報告與交付包（7 項，1.70 GB）

- **功能**：`neon-datapack-20261126`（給重現用的整包資料）、`presentation-pack-20261123`、`poster-templates-20261123`、`final-package-20261120` 與其 zip、`research-update-20261122`。
- **核心目的**：把結果交給評審和隊友。解法是先在本機組成資料夾或 zip。
- **刪除原因**：
  - 已被 `report/`（在 repo 中）和 2026-11-30 的資料包取代。新資料包在 `~/Downloads/amidst/amidst_資料包_20261130/`，zip 的 SHA-256 是 `b1beac91…`。
  - `neon-datapack` 是 #728 重現包的來源，manifest SHA 是 `4eee05ba…`。刪除後，重現包要改用新的資料包。

### 3.7 舊的盤點與清理報告（8 項，10 MB）

- **功能**：`cleanup-ef`、`cleanup-final`、`cl-inventory-729`、`disk-inventory-20261118`、`local-necessity-20261127`、`delete-20261127/delete.sh`、`codex-w-20261124`、`cx-review-718-719`。
- **核心目的**：過去幾輪清理前的盤點和刪除清單。解法是先盤點，再交由使用者決定。
- **刪除原因**：那幾輪清理都已執行完，結論記在 `CLEANUP_LEDGER.md`；本文件取代它們成為最新紀錄。

### 3.8 舊的 scratchpad clone：`~/amidst-scratchpads/`（0.5 GB，在 `local/` 之外）

- **功能**：e3-652、e3-figures、cx799、cx789 任務的 git clone。
- **核心目的**：依 D218，寫檔要在 clone 裡做，不能碰 pinned 的 `~/amidst`。
- **刪除原因**：任務都已合併，clone 本來就該在用完後刪除（AGENTS.md）。

## 4. 不刪（例外）

- **API 帳本**：上面各資料夾裡的 `usage.jsonl`、`guard-ledger/`、`usage/` 會先複製到 `local/evidence/api-usage/archived-ledgers/<原資料夾>/`，保留原相對路徑，再刪除資料夾。理由是 D413 的累計預算等於 48.22 加上之後的新帳本列，帳本不能遺失。
- `demo-video-20261129`：三分鐘 demo 影片成品（#838）。
- `e7-colab-pack-pertick-20261127.zip`：E8 仍引用的逐 tick 請求包。
- `DRIVE_UPLOAD_20261129.txt`：記錄哪些檔案已上傳到雲端。
- `gate-pin-20261129-85bdf6ce`：目前 demo pin 所指的 gate。
- `local/data/*` 中除了 §3.1 以外的全部項目、`local/evidence/api-usage/`，以及 85 個有程式引用的 evidence 資料夾。

## 5. 逐項清單

（組別對應 §3.2–§3.7）

| 組 | KB | 檔數 | 名稱（`local/evidence/`） |
| ---: | ---: | ---: | --- |
| §3.2 | 73416 | 222 | `gate-pin-20261129-0c4906d4` |
| §3.2 | 68344 | 251 | `d424-red-b1-20261129` |
| §3.2 | 67096 | 239 | `d422-main-gate-20261129` |
| §3.2 | 57568 | 218 | `gate-pin-20261127-r5` |
| §3.2 | 54180 | 217 | `gate-pin-20261124-r3` |
| §3.2 | 53988 | 205 | `gate-pin-20261127` |
| §3.2 | 48200 | 170 | `gate-pin-20261123` |
| §3.2 | 25356 | 91 | `ac-720-20261127` |
| §3.2 | 18528 | 68 | `demo-8785-main-20261117` |
| §3.2 | 14048 | 351 | `gate-pin-20261124-r3b` |
| §3.2 | 5972 | 23 | `red-b1-rehearsal-8785-20261129` |
| §3.2 | 792 | 16 | `demo-update-prep-20261117` |
| §3.2 | 784 | 36 | `gate-pin-20261124` |
| §3.2 | 8 | 1 | `gate-pin-20261124-r3-actual-output.md` |
| §3.2 | 4 | 1 | `demo-8785-start-20261122.log` |
| §3.3 | 4752 | 46 | `cx588-d322-20261118` |
| §3.3 | 3792 | 63 | `codex-headless-20261118` |
| §3.3 | 3340 | 53 | `cx596-d326-20261118` |
| §3.3 | 3176 | 60 | `d422-live-ab-20261129` |
| §3.3 | 2768 | 13 | `live-ui-677-20261123` |
| §3.3 | 2368 | 8 | `live-mode-design-v2-20261115` |
| §3.3 | 2092 | 33 | `cx617-d331-20261118` |
| §3.3 | 1928 | 35 | `cx569-20261118` |
| §3.3 | 1816 | 19 | `live-mode-bscreen-20261117` |
| §3.3 | 1512 | 12 | `live-ui-style-20261119` |
| §3.3 | 1368 | 21 | `cx584-d311-20261118` |
| §3.3 | 1284 | 31 | `cx617-main-20261120` |
| §3.3 | 1180 | 3 | `live-game-design-20261115` |
| §3.3 | 1120 | 10 | `live-exterior-602` |
| §3.3 | 860 | 17 | `cx610-d315-final-20261118` |
| §3.3 | 856 | 16 | `cx617-d327-20261118` |
| §3.3 | 852 | 15 | `cx610-d315-p3-20261118` |
| §3.3 | 820 | 12 | `cx-live-d323-20261118` |
| §3.3 | 816 | 7 | `live-8791-restart-20261122` |
| §3.3 | 692 | 10 | `ui-live-menu-20261118` |
| §3.3 | 192 | 8 | `cx572-d315-20261118` |
| §3.3 | 156 | 5 | `live-8791-restart-20261120` |
| §3.3 | 68 | 6 | `live-exterior-mock-20261118` |
| §3.3 | 60 | 9 | `cx568-20261118` |
| §3.3 | 56 | 9 | `cx568-d282-20261118` |
| §3.3 | 52 | 4 | `cx569-ci-20261118` |
| §3.3 | 48 | 11 | `cx651-20261120` |
| §3.3 | 36 | 6 | `cx571-d315-20261118` |
| §3.3 | 36 | 7 | `cx608-main-20261120` |
| §3.3 | 32 | 4 | `cx568-d308-20261118` |
| §3.3 | 28 | 4 | `cx584-p2-20261118` |
| §3.3 | 28 | 5 | `cx-live-gate-c4-20261124` |
| §3.3 | 28 | 6 | `cx559-d282-20261118` |
| §3.3 | 28 | 7 | `d422-live-entry-20261129` |
| §3.3 | 24 | 6 | `cx570-20261118` |
| §3.3 | 16 | 5 | `cx571-d308-preview-20261118` |
| §3.3 | 16 | 6 | `cx573-20261118` |
| §3.3 | 8 | 1 | `live-main-smoke-20261117` |
| §3.3 | 4 | 1 | `cx566-20261117` |
| §3.4 | 77956 | 227 | `workbench-fix-20261129` |
| §3.4 | 72816 | 236 | `d426-825-8cam-20261129` |
| §3.4 | 32636 | 81 | `spotlight-event-query-827-final-20261129` |
| §3.4 | 18612 | 42 | `spotlight-event-query-827-20261129` |
| §3.4 | 5328 | 17 | `screenshots-714-20261127` |
| §3.4 | 4464 | 14 | `screenshots-714-20261124` |
| §3.4 | 2908 | 8 | `pr623-screens-20261122` |
| §3.4 | 2688 | 3 | `wb-layout-ab-20261115` |
| §3.4 | 2440 | 2 | `wb-layout-mockups-20261115` |
| §3.4 | 2336 | 3 | `wb-8cam-data-20261115` |
| §3.4 | 2296 | 15 | `cx594-d326-20261118` |
| §3.4 | 2284 | 13 | `cx623-main-20261120` |
| §3.4 | 2184 | 6 | `shots-623-20261124` |
| §3.4 | 2100 | 32 | `recorded-workbench-20261129` |
| §3.4 | 1684 | 8 | `pr625-screens-v2` |
| §3.4 | 1676 | 8 | `pr625-screens-v3` |
| §3.4 | 1480 | 14 | `cx593-20261118` |
| §3.4 | 1012 | 9 | `cx594-20261118` |
| §3.4 | 868 | 16 | `wb2-ux-20261117` |
| §3.4 | 864 | 6 | `shots-demo-fixes-20261124` |
| §3.4 | 864 | 8 | `mock-605-3d-20261118` |
| §3.4 | 864 | 9 | `shots-705-20261124` |
| §3.4 | 808 | 13 | `workbench-llm-toggle-20261117` |
| §3.4 | 464 | 17 | `cx623-review-20261124` |
| §3.4 | 460 | 4 | `n1-nl-search-20261115` |
| §3.4 | 384 | 6 | `pr625-screens` |
| §3.4 | 304 | 6 | `cx612-d326-20261118` |
| §3.4 | 272 | 10 | `wb2-ux-564-20261118` |
| §3.4 | 236 | 7 | `cl-live-finish-20261127` |
| §3.4 | 116 | 3 | `d430-825-handoff-audit-20261129` |
| §3.4 | 16 | 4 | `cx594-d308-p2-20261118` |
| §3.5 | 969684 | 50185 | `e3-reappearances-20261122` |
| §3.5 | 666876 | 33820 | `e3-652-20261122` |
| §3.5 | 515448 | 29530 | `e6-formal-det-20261127` |
| §3.5 | 213028 | 3 | `e8b-pack-20261129` |
| §3.5 | 45740 | 6 | `e8b-qwen-20261129` |
| §3.5 | 29396 | 199 | `codex-516-eightcam-20261114` |
| §3.5 | 25016 | 36 | `cl-repro-717-20261127` |
| §3.5 | 22692 | 143 | `e8b-oai-20261129` |
| §3.5 | 12928 | 232 | `e8-smoke-20261128` |
| §3.5 | 12908 | 43 | `f3-657-20261122` |
| §3.5 | 10296 | 1260 | `e6-routes-dryrun-20261127` |
| §3.5 | 8112 | 30 | `e3-figures-20261123` |
| §3.5 | 7556 | 21 | `codex-516-visual-review-20261113` |
| §3.5 | 6908 | 56 | `live-mode-advisor-20261116` |
| §3.5 | 6644 | 30 | `cx-h6-8cam-20261123` |
| §3.5 | 5864 | 105 | `far-target-619-20261119` |
| §3.5 | 2468 | 20 | `e4-681-20261123` |
| §3.5 | 1564 | 30 | `hardset-597-20261118-ab2` |
| §3.5 | 1520 | 25 | `live-mode-tracker-20261116` |
| §3.5 | 1296 | 14 | `live-mode-t1-20261115` |
| §3.5 | 1176 | 48 | `wp5-openai-C-20261117` |
| §3.5 | 1000 | 20 | `hardset-597-20261118-ab` |
| §3.5 | 836 | 4 | `cx-f4-recompute-20261123` |
| §3.5 | 428 | 1 | `e7-colab-pack-20261127.SHA256SUMS` |
| §3.5 | 300 | 7 | `hardset-597-20261118` |
| §3.5 | 232 | 4 | `e8-run-20261128-r1-codex` |
| §3.5 | 220 | 42 | `wp5-openai-calib-20261115` |
| §3.5 | 184 | 6 | `e8-vega-smoke-20261129` |
| §3.5 | 152 | 3 | `cl-repro-720-20261127` |
| §3.5 | 116 | 6 | `e6-run-20261127` |
| §3.5 | 112 | 5 | `exp-run-out-20261127` |
| §3.5 | 88 | 13 | `agent-wiring-20261120` |
| §3.5 | 52 | 9 | `recorded-agent-smoke-601-20261118` |
| §3.5 | 48 | 5 | `live-mode-spike-20261115` |
| §3.5 | 40 | 2 | `d422-e8-r1-independent-20261129` |
| §3.5 | 40 | 6 | `e6-batch3-freeze-20261127-superseded-a9418fdf` |
| §3.5 | 36 | 5 | `e6-batch3-freeze-20261127-superseded-71633fb8` |
| §3.5 | 16 | 1 | `e6-run-20261127-runall-3.log` |
| §3.5 | 16 | 1 | `e6-run-20261127-runall-4.log` |
| §3.5 | 16 | 4 | `d424-e8-gpt-format-20261129` |
| §3.5 | 16 | 4 | `e8-design-20261128` |
| §3.5 | 16 | 5 | `d422-e8-gpt-dry-run-20261129` |
| §3.5 | 16 | 5 | `d426-e8-gpt-dry-run-20261129` |
| §3.5 | 12 | 1 | `e6-run-20261127-runall-2.log` |
| §3.5 | 12 | 1 | `e6-run-20261127-runall.log` |
| §3.5 | 12 | 1 | `e8-offline-b-20261128` |
| §3.5 | 12 | 3 | `codex-516-motion-proposal-20261113` |
| §3.5 | 4 | 1 | `e6-formal-20261127.record.log` |
| §3.5 | 0 | 1 | `e6-run-ledger-20261127` |
| §3.6 | 1666280 | 84120 | `neon-datapack-20261126` |
| §3.6 | 39580 | 118 | `presentation-pack-20261123` |
| §3.6 | 20480 | 21 | `poster-templates-20261123` |
| §3.6 | 9720 | 91 | `final-package-20261120` |
| §3.6 | 3100 | 8 | `poster-screens-20261129` |
| §3.6 | 2748 | 1 | `amidst_final_package_20261120.zip` |
| §3.6 | 20 | 1 | `research-update-20261122` |
| §3.7 | 6644 | 13 | `local-necessity-20261127` |
| §3.7 | 1800 | 39 | `cx-review-718-719-20261124` |
| §3.7 | 1020 | 45 | `codex-w-20261124` |
| §3.7 | 484 | 6 | `cl-inventory-729-20261127` |
| §3.7 | 44 | 5 | `cleanup-final-20261115` |
| §3.7 | 32 | 4 | `cleanup-ef-20261110` |
| §3.7 | 12 | 2 | `disk-inventory-20261118` |
| §3.7 | 4 | 1 | `delete-20261127` |
