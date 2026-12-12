# 文件新增與修改處理清單

新增、修改、搬移或刪除 repo 內文件時照這份清單做。Claude、Codex、Neon 共用。依 D478（使用者 2026-12-01，一主題一資料夾），本清單取代 `docs/specs/DEVELOPMENT_RULES.md` 文件分工一節的「五個資料夾、不另建分類 README」。來源規則：D409（整理總帳）、D453（8785 pin）、D478（一主題一資料夾，#889）、D424（報告交付）、AGENTS.md「Handoff documents go on GitHub」與「LOCAL artifacts」。

## 1. 放哪裡

| 文件種類 | 位置 |
| --- | --- |
| 開發規則、產品規格、追蹤架構、交付格式 | `docs/specs/` |
| 介面契約與 JSON schema | `docs/contracts/`、`docs/contracts/schemas/` |
| 驗收計畫、兩線計畫、最新協調者交接、工作台設計 | `docs/agents/`（只放最新一份交接） |
| 研究與評估紀錄：預登、執行紀錄、結果、診斷（E、W、N、TRACKER、Q1–Q5 評估） | `docs/evaluation/`；多檔實驗開子資料夾 `docs/evaluation/<描述性名稱>/` |
| 即時模式（8791 LIVE）設計、規格、收據、驗證 | `docs/live-mode/` |
| 8785 pin、重現、交接、LOCAL 資產政策、付費 API 守門等操作手冊 | `docs/operations/` |
| 工程收據、場景與渲染紀錄、程式架構說明 | `docs/engineering/` |
| 被取代但仍要查的舊文件（舊交接、舊診斷） | `docs/history/<主題>/`；Phase 1 入口在 `docs/history/phase1/README.md` |
| 報告交付物：書面報告、海報、影片、口試簡報與其手冊 | `report/<交付物>/` |
| N 系列實驗報告（LaTeX＋PDF＋數據） | `report/tracker/` |
| 索引、整理總帳、本清單 | `docs/index/` |

- 同一主題的文件放同一資料夾，不分散到 operations／engineering／evaluation。
- 資料夾和檔名用描述性英文名稱；內部編號（E6、N5、D459、#873）放副標或對照表。
- 一個主題超過三個檔案就開資料夾，資料夾放 `README.md`：第一段用一般讀者看得懂的話寫「這是什麼、結論是什麼」，接著列檔案目錄。

## 2. 新增文件

1. 先查有沒有既有文件可以補充（`docs/index/README.md`、`git grep`）；有就改既有文件，不另開。
2. 依第 1 節選位置，檔名加日期或版本（`_20261212`、`_V2`）。
3. 交接、重現、執行指令、清冊類文件和對應工作同一個 PR 提交，只放在 `local/` 或對話裡不算完成。
4. 引用 LOCAL 產物寫 `local/…` 相對路徑、大小、SHA-256，以及能否重建；不寫絕對家目錄路徑。
5. 在所屬資料夾的 `README.md` 加一行入口；主要入口文件再加到 `docs/README.md` 或 `docs/index/README.md`。

## 3. 修改文件

1. 以程式碼為準；改程式的 PR 同時更新對應文件。
2. 只改必要的段落與設計，大範圍補列（PROGRESS、索引）另開批次。
3. 改 `configs/architecture/authority_pins_v1.json` 登錄的檔案（AGENTS.md、CLAUDE.md、產品規格、PROGRESS 等）時，同一個 PR 追加一筆 pin（`id`、`path`、`ref`、`sha256`、`status`、`issue_ref`），跑 `scripts/check_architecture_guard.py`。
4. 契約 B（`docs/contracts/Q1_Q2_FIRST_DEMO_V1.md`）與其他凍結文件不改內容。

## 4. 凍結文件

凡是 SHA-256 被其他檔案記錄的檔案（預登、MANIFEST 來源、pin、provenance、`data/` 收據、程式碼）都算凍結：

- 不改內容，也不搬位置；連結過去的文件照常連到原路徑。
- 凍結檔案以連結或路徑字串引用的文件也不搬，否則凍結檔案裡的引用會失效。
- 日期快照型盤點（例如 `docs/engineering/data/repository_audit_coverage.csv`）保留當時的路徑，不改寫，也不阻擋搬移。
- 新的結論寫進新文件或主題 README，凍結文件保持原樣。
- 搬移前用以下指令查：檔案的 SHA-256 前 8 碼在 repo 其他地方出現，就屬凍結。

  ```bash
  h=$(shasum -a 256 <檔案> | cut -c1-8); git grep -n "$h" -- . ':!<檔案>'
  ```

## 5. 搬移與改名

1. 用 `git mv`，保留歷史。
2. 綁定特定提交的引用保留舊路徑：GitHub `blob/<SHA>/…` 連結、`路徑@<SHA>` 來源表、`git show <SHA>:路徑`。
3. 同一個 PR 更新其他所有引用：Markdown 相對連結、程式與測試裡的 repo 路徑、`configs/`、`report/data/number_sources.csv`、MANIFEST、`scripts/ci_doc_sync.py`。
4. 凍結檔案和被凍結檔案引用的文件都不搬（第 4 節）；搬不動的文件在主題 README 列入口。
5. 搬完比對壞連結數，不可增加；跑受影響的測試、`scripts/check_architecture_guard.py` 與 `git diff --check`。
6. 在 `docs/index/CLEANUP_LEDGER.md` 新增一節，列「舊路徑 → 新路徑」。

## 6. 刪除

1. 先查正確性與必要性；不必要的直接刪，必要的濃縮成重點併入主題文件。
2. 刪除要使用者明確同意；保留證據分支。
3. 在 CLEANUP_LEDGER 記「舊路徑、最後提交（或 SHA-256）、原因、取回方式」。
4. 原始 Blender、影片、資料集、校正與 Ground Truth 資產不刪不改。

## 7. 提交與同步

1. 每項文件工作都要有 issue，交付是連到該 issue 的 PR（base `main`、merge commit、CI `checks` 綠燈）。
2. 相近的文件整理共用同一個 `<agent>/feat-<line>` 分支（`claude/`、`codex/`、`neon/`）。
3. PR 描述與 issue 留言都附「實際產出」紀錄（AGENTS.md 範本）。
4. 決策記入 #93，更新紀錄追加到 #674；PROGRESS 由協調者批次更新（D91-4）。
5. 報告素材追加到 #479。
