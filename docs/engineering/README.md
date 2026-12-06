# 工程檢查

## 產物總帳核驗

使用 `python scripts/artifact_ledger.py verify --ledger <ledger.json> --only <ID,ID>` 比對已登錄的檔案與目錄。工具在讀取條目前拒絕未知或空白 ID，逐條列出核驗的 ID、大小、檔案數與可用的 SHA-256。大小與檔案數相符的 `path_size_only` 條目可以通過核驗。

每筆通過列的 `digest_status` 記錄摘要證據。`MATCHED` 表示重算值與帳本的預存摘要相符。`COMPUTED_NOT_COMPARED` 表示這次有重算值，帳本缺少預存摘要，例如透過 `compute --no-hash` 建立的條目。`NOT_COMPUTED` 表示這次沒有計算摘要，例如 `path_size_only`。摘要缺席時，核驗依帳本的大小與檔案數判定。

缺少來源路徑時，即使帳本的大小與檔案數都是 `null`，也會列為失敗。使用 `--skip-missing` 才會將缺失條目列入略過。`git_head` 條目固定略過，Git HEAD 需另行核對。結尾列出已比對與略過筆數。至少比對一筆且沒有失敗才以 0 結束。移除與保留依[整理總帳](../index/CLEANUP_LEDGER.md)的流程處理。

## 架構守門（#307）
原檔：docs/engineering/ARCHITECTURE_GUARD_20261102.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 權威變更比對 pin 所指來源 commit、HEAD blob 和工作樹 bytes。
2. 修改已登錄權威的收據必須對應有效 pin，要求的來源 commit 須為受檢 HEAD 的祖先。
3. GT 隔離依 import／字串靜態規則及逐路徑例外核對。
4. Schema literal 登錄表示有來源可追查，核准狀態仍以其權威紀錄為準。
5. 執行 `python scripts/check_architecture_guard.py --repo . --base "$BASE"`。PR 的 BASE 取 base SHA，其他事件按 [CI](../../.github/workflows/ci.yml) 的基準邏輯；歷史收據以原檢查版本核對。

## CI 受測版本與離線覆蓋（#970）

Actions 各 job 在 checkout 後即列 `CHECKOUT_SHA`、`EVENT_SHA` 和事件 ref。`CHECKOUT_SHA` 取自當下工作樹的 `git rev-parse HEAD`。PR 另列 `PR_HEAD_SHA`、`PR_BASE_SHA`，並維持 GitHub 合成 merge ref 的整合檢查。對照 PR 的兩個來源 SHA、checkout log 及整合結果時，使用同一次執行的收據。Push 事件由 `EVENT_SHA` 與 `CHECKOUT_SHA` 追溯。架構守門的比對基底仍使用原規則。

`checks` 另依變更路徑加入兩組離線測試。PR 比對 base 與實際 checkout 的樹，push 比對事件的 before 與 checkout；若 before 無法解析，兩組都跑。共用 Python、CI 和鎖定版本變更會觸發兩組。工作台及其測試／合成資料變更觸發 WSGI 與來源界線測試，產品及其測試變更觸發 Python／Node 時間軸測試。摘要逐組顯示選測範圍及結果。既有 `checks` 與 macOS／Ubuntu clean clone 仍照常執行。瀏覽器、正式資料回放、LIVE 與模型驗收沿用各自的入口和收據。

```bash
AMIDST_REQUIRE_IMPL=1 .venv/bin/python -m pytest -o addopts= -q -rfs \
  tests/workbench/test_controlled_scene_service.py tests/boundary/test_provenance_guards.py
.venv/bin/python -m pytest -o addopts= -q -rfs tests/product/test_timeline.py
AMIDST_REQUIRE_IMPL=1 node --test frontend/product/timeline.test.mjs
```

上列 WSGI 測試為行程內 fixture，來源界線測試讀取版控內的 `data/mock`，時間軸測試用合成事件。乾淨 clone 即可執行，無須 LOCAL 資料或瀏覽器。

## 隔離 QA 的連接埠與設定（#997）

[scripts/qa_demo_update.py](../../scripts/qa_demo_update.py) 在建立 QA 狀態前，使用所選 gate 的正式參數解析器。serve 須指定有效的非 8785 連接埠。重複旗標取最後一值，等號和無歧義的縮寫沿用 argparse 規則。整數寫法解析為 8785 時一律拒絕。明確指定 0 仍由作業系統分配連接埠。

serve 和 dependency 都只讀取一次實際生效的配置。狀態重導、來源唯讀檢查與 gate 執行使用同一個 owned root。QA 狀態須位於該 checkout 的 local/evidence 內，且在 owned root 外。正式服務入口仍預設 8785。

## PR 文件同步提醒（#984）

開啟 PR、重新開啟或追加提交時，既有 `checks` 的 **Advise on documentation updates** 步驟會在 Actions 執行的 Summary 顯示適用文件。它用 PR base 與 head 的共同祖先比較 PR head，涵蓋改名前後及刪除的路徑。基準無法確認時，摘要提示依交接表人工檢查。獨立 push 不產生提醒。摘要供作者和審查者在 PR Checks 開啟，也會寫入步驟日誌。此步驟只提供提示，作者及審查者仍須核對內容，無額外 required check、PR 留言或私人推播。

依初版對照核對錄製 Demo／UI、ApiGuard、E6／E8、Q1–Q3、研究交付及 CI／索引文件。摘要列出已一併修改的主責文件，請審查內容及其他適用條目。尚未修改時，在同一 PR 更新文件或說明理由。跨 Draft 的文件路徑與負責人見 [#983 的文件對照](https://github.com/Polalalabear/amidst/issues/983)。修改對照時請一併核對 [CI 路徑規則](../../scripts/ci_doc_sync.py)。盤點的固定 CSV 沿用原版。

## 安裝與環境查核（#970）

`.python-version` 供 uv 選擇安裝的 Python 版本，接受範圍由 `pyproject.toml` 的 `requires-python` 定義。Node.js 安裝前及 preflight 都按 `.node-version` 比對。`scripts/setup_env.sh` 使用 `uv.lock` 安裝 core／product，按各自的 npm lock 安裝 product 和 core-preview 的套件。如果既有 `.venv` 損壞或使用其他 Python 版本，先用 `--recreate-venv` 顯式指定才會移到 checkout 內的 `.venv-backup.*/.venv` 並建立新環境。前一環境要復用時移回原 `.venv` 路徑。

安裝後可用 `.venv/bin/python -B scripts/ensure_env.py --profile core --json` 查核。其他 profile 基於同一組 core 檢查，附加下表的環境依賴。使用目標 runtime 的 Python，Windows 的環境入口為 `.venv\Scripts\python.exe`。`--repo` 可指定要讀取版本規格和套件路徑的 checkout。

| Profile | 依賴與查核 |
| --- | --- |
| `core`（預設） | Python 專案範圍、Node 固定版本、Git、磁碟餘量以及 clean clone 測試使用的 Python 套件和目錄。 |
| `product` | Python `imageio-ffmpeg` 與 `frontend/product` 自有的 `three`，由 `setup_env.sh` 安裝。 |
| `browser` | core-preview 的 Playwright client 及 Chromium 執行檔。Chromium 由瀏覽器環境提供，可用 `CHROME_EXECUTABLE` 指定；`PLAYWRIGHT_CORE_MODULE` 可指定 client。查檔與執行路徑，不啟動視窗。 |
| `live` | `frontend/live-mode` 自有的 `three`（該目錄執行 `npm ci`），以及 LIVE Python runtime 的 `torch`、`torchvision`。攝影機目錄、場景資產、RT-DETR 權重與埠另用 LIVE launcher 的 `--check-only` 驗證。 |
| `n6` | 研究評分的 `onnxruntime` 由獨立 Python runtime 提供，版本隨[既有評分收據](../evaluation/TRACKER_N6_N5_20261130.md)記錄。影格、收據與權重由 N6 自己的入口驗證。 |

附加 Python runtime 查核只確認可找到模組。完整的瀏覽器、LIVE 或 N6 驗收須由對應入口產生自己的收據。
