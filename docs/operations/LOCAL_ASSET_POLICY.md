# `local/` 大型資產盤點與分類規則（LOCAL Asset Policy）

Refs: #729、#733、#598、D384、D386、D387、D171。

## 1. 範圍與核心原則

本規則適用於 repo 根目錄下已被 `.gitignore` 的 `local/`（`local/data`、`local/evidence`、`local/archive`），以及以唯讀資料包形式提供的同結構目錄（例如 `neon-datapack-20261126`）。

- **嚴格唯讀**：盤點腳本 `scripts/inventory_local_assets.py` 只讀取檔案中繼資料、清單檔與 SHA-256，**絕不刪除、移動或修改 `local/` 內任何檔案**。
- **人工核准後由使用者執行刪除**：工具輸出的刪除建議一律以註解或檢視清單呈現；任何刪除都必須先經使用者在對話中明確核准，再由使用者於自己的終端機執行（依 `AGENTS.md` 與 D387）。
- **原始資產只列不刪**：所有原始 Blender 檔（`.blend`）、原始影片（`.mp4`/`.mov`/`.mkv`/`.avi`）、Ground Truth（`gt`、`gt_private`、`gt-boxes`、`ground_truth`）與校正檔（`calibration`）無論是否被文件引用（包括僅命中舊路徑對應表），一律歸類為 `KEEP` 並標註「只列不刪」，**絕不列入可刪候選**。
- **不破壞來源與雜湊**：不改動既有凍結證據與 `MANIFEST.sha256`。

## 2. 引用反查來源與祖先前綴規則

盤點工具掃描 repo 內所有受追蹤文字檔（排除 `.git/`、`local/`、`node_modules/`、`.venv/`）與結構化設定，反查**所有 `local/<relpath>` 路徑**（不只限於 `data`／`evidence`／`archive`，亦涵蓋頂層項目如 `local/runtime`、`local/manifests`、`local/logs`、`local/.migration-d169`、`local/demo-pin.json` 等，以及 `$AMIDST_ARTIFACTS/...` 對應至 `local/evidence/...`）：<!-- local-ref-ignore -->

1. **全 repo 文字檔**：`docs/`（含 `docs/agents/`、`docs/operations/`、`docs/evaluation/` 等）、`configs/`、`scripts/`、`src/`、`frontend/`、`tests/` 與 repo 根目錄之 `.md`、`.py`、`.json`、`.mjs`、`.js`、`.ts`、`.sh`、`.yml`、`.yaml`、`.command`、`.ps1`、`.txt`、`.toml` 等。
   - 同一行先出現 `local/` 或 `$AMIDST_ARTIFACTS` 時，後續獨立的 `data/`、`evidence/` 或 `archive/` 相對路徑會補上 `local/` 前綴，再計入引用。<!-- local-ref-ignore -->
2. **結構化設定檔**：
   - 8785 demo 依賴設定：`configs/demo_integration_local.json`、`configs/demo_dependencies_manifest_v1.json` 及（若存在）`local/demo-pin.json`。
   - 舊路徑對應表：`configs/local_path_map_v1.json`（含 `generation`：`CURRENT`、`CITED`、`OBSOLETE`）。
     - **`path_map_only` 定義**：若某項目**僅**出現在 `configs/local_path_map_v1.json`、而未在任何活躍或封存文件、程式、重現清單、demo pin、GitHub issue／PR 或 open PR 分支中被引用，則視為「歷史路徑對應表項目」（不計入活躍文件引用），工具會在 JSON 標記 `path_map_only_reference: true`，並在 Markdown 表格標註 `[path_map_only]`，方便人工區分歷史封存項目（例如 `local/archive/*`）與現行活躍引用後決定保留或清理。<!-- local-ref-ignore -->
   - 重現包清單（#728）：`configs/reproduce/artifact_manifest_v1.json`。
3. **祖先／前綴傳遞規則（Ancestor/Prefix Propagation）**：
   - 只要任一處引用指向子路徑 `local/X/child/...`（例如 `local/runtime/live-main`），則該子路徑與其所有非區段祖先（例如 `local/runtime`）都會繼承該引用並歸類為 **`KEEP`**（`active_reference_count >= 1`）。<!-- local-ref-ignore -->
   - 單純的區段根目錄名稱（`local/data`、`local/evidence`、`local/archive`）不向上展開成整區保留，以免覆蓋未引用子項。
4. **必須在最新 `origin/main` clone 上執行並啟用外部反查（提交刪除清單前必做）**：
   - **最新 `origin/main` clone 要求**：`scripts/inventory_local_assets.py` **必須在最新同步的 `origin/main` clone 上執行**，切勿對較舊的 pinned checkout（例如 8785 demo 所 pin 住的舊 commit）執行盤點，否則會漏掉 `origin/main` 後來新增的文件／程式引用（例如 `local/manifests`、`local/uv-cache` 等）。
   - **完整分頁 GitHub 與分支反查**：僅掃描單一 checkout 無法看到只出現在 GitHub issue／PR 本文、留言或尚未合併之 open PR 分支上的引用。提交任何刪除清單給使用者之前，**必須**加上 `--include-github --include-git-branches`（透過 `gh api --paginate` 分頁掃描全 repo 所有 issue／PR、所有留言與 open PR diff，並透過 `git grep` 掃描分支），或以 `--github-refs-json <snapshot.json>` 匯入完整離線快照。
   - **離線快照**：`issues_and_prs` 和 `open_pr_branches` 各提供一個陣列，每列為原文或含 `text`、`body` 或 `paths` 的物件。`paths` 為字串陣列。快照產生者確認兩個範圍掃描完整後，在 `external_ref_scan` 明列 `github_issues_prs_scanned: true`、`open_pr_branches_scanned: true`、`truncated: false`。缺完整度資料或欄型不符時，可辨識的引用仍納入盤點，缺少的範圍須由完整反查補足。明示截斷會列入總收據。反查未完成或已知截斷時，暫停輸出刪除檢核指令。
   - **未完成或截斷時暫停輸出刪除指令**：JSON 報告固定記錄 `external_ref_scan`（含 `github_issues_prs_scanned`、`open_pr_branches_scanned`、`truncated`、`warning`）。若任一 `gh` 呼叫失敗、逾時或觸及 `--github-limit` 上限，工具會自動設 `github_issues_prs_scanned=false`、`truncated=true` 並輸出明確警語；只要外部掃描未完整或發生截斷，Markdown 報告會**暫停輸出任何註解刪除指令（`# rm -rf`）**，直到補跑完整且無截斷為止。

## 3. 分類規則

每個盤點項目會被歸類至下列三種主分類之一，並附加布林旗標 `is_obviously_stale_or_broken`（D387 專用節）：

### 3.1 `KEEP`（保留）

符合下列任一條件者一律歸為 `KEEP`：

1. **受保護原始資產（只列不刪）**：含 `.blend`、原始影片、GT／`gt_private`／`gt-boxes`、校正資料。僅命中舊路徑對應表時仍為 `KEEP`，理由另記 `path_map_only`。
2. **重現包清單必要項目（#728）**：列於 `configs/reproduce/artifact_manifest_v1.json` 的 `local_path` 及其父目錄／子項目。
3. **8785 demo 依賴**：`local/data/demo-owned-v1`、`local/demo-pin.json` 及其明確鎖定的依賴項目（見 `configs/demo_dependencies_manifest_v1.json`，不適用單一雜湊）。pin 的更換流程與紀錄只在 [DEMO_8785_PIN.md](DEMO_8785_PIN.md)。
4. **E3／E5／E7 凍結證據與報告引用**：被非封存（non-archive）之 repo 文件、設定、程式或報告引用的 `local/...` 項目。

### 3.2 `DELETABLE_CANDIDATE`（可刪候選）

不屬受保護原始資產或 `path_map_only` 項目、且未被活躍（non-archive）來源引用，符合下列任一條件者歸為 `DELETABLE_CANDIDATE`：

1. **沒有任何引用**：反查不到任何 repo 文件、設定、程式、重現清單或 demo pin 引用。
2. **已被新版取代**：同系列已有更新版本（如 `-v1` 已有 `-v2`，或同前綴已有較新日期 `YYYYMMDD`）且舊版無活躍引用。
3. **失敗或中止的執行**：空目錄、0 位元組壞檔，或名稱含明確失敗／中止／暫存標記（如 `failed`、`aborted`、`broken`、`corrupt`、`stale`、`tmp`）。
4. **重複副本**：只有檔案內容的 SHA-256 與另一份已標為 `KEEP` 的檔案完全相同時，才列為可刪候選。目錄只有項目根目錄 `MANIFEST.sha256` 相同（`possible_duplicate_by_manifest`），或只有以檔名和大小計算的 `dir_listing_sha256` 相符（`possible_duplicate_by_listing`）時，保留原分類並加註保留項目路徑供人工核對，因為清單相同不代表目前檔案內容相符。
5. **可由腳本重建的暫存與快取**：如 `uv-cache`、`__pycache__`、`.pytest_cache`、`.DS_Store`、`*.tmp`、`*.part`、`*.bak`。

### 3.3 `明顯過期或錯誤`（`OBVIOUSLY_STALE_OR_BROKEN`，D387 獨立專節）

依 D387，Markdown 報告必須將「明顯過期或錯誤」獨立成節，優先呈現給使用者核准清理（例如為 #732 釋放渲染空間）。符合 `DELETABLE_CANDIDATE` 且滿足以下任一明確條件者，標記 `is_obviously_stale_or_broken: true`：

- 空目錄或 0 位元組檔案（`empty_or_zero_byte`）。
- 可重建快取或系統垃圾檔（`rebuildable_cache_or_temp`）。
- 失敗／中止／損毀／明確過期標記（`failed_aborted_or_stale_marker`）。
- 已被同系列新版取代且無活躍引用（`superseded_by_newer_version`）。

此專節逐項列出：**路徑、大小、檔數、判斷理由、引用反查結果**，並在文末附上以 `#` 註解的「供使用者於自己終端機核對執行的刪除指令參考」，工具絕不自動執行。

### 3.4 `UNCERTAIN`（不確定）

不符合 `KEEP` 且不適合直接列為可刪候選者，一律歸為 `UNCERTAIN` 並附理由交由人工判斷：

- 僅被 `docs/archive/` 或 `docs/history/` 封存文件引用（`referenced_only_in_archive_docs`），即使檔名顯示過期或與保留檔案的內容 SHA-256 相符，仍交人工確認。相同內容可加註 `matching_file_sha256`。無引用的檔案仍可依 §3.2 的相同內容條件列為候選。
- 僅命中 `configs/local_path_map_v1.json`（`path_map_only`，受保護原始資產除外，仍為 `KEEP`）。所有 `generation` 值均適用，理由會列出 `generation`，缺值時列為 `UNKNOWN`。
- 位於 `local/archive/` 且無法確認是否仍具對照價值（`archive_item_requires_human_review`）。
- 符號連結（symlink）或權限異常項目（`symlink_or_unreadable`）。

## 4. 使用方式

> **必要前提**：執行正式盤點或產出刪除建議時，`--repo` **必須指向最新同步的 `origin/main` clone**（不可使用 8785 demo 等舊 pinned commit 的 checkout），且**必須同時加上 `--include-github --include-git-branches`**，確認 JSON 中 `external_ref_scan.truncated == false` 後，報告才會輸出供人工核對之註解刪除指令。

```bash
# 在最新 origin/main clone 上盤點 local/（輸出寫到 repo 外或 scratch，勿直接進 git）
# 提交刪除清單給使用者前，務必加上 --include-github --include-git-branches
python3 scripts/inventory_local_assets.py \
  --repo /path/to/fresh-origin-main-clone \
  --local-root ./local \
  --include-github \
  --include-git-branches \
  --json-out /path/to/scratch/local_inventory.json \
  --md-out /path/to/scratch/local_inventory.md
```

Windows 以唯讀資料包試跑（不改動資料包）：

```powershell
python scripts/inventory_local_assets.py `
  --repo . `
  --local-root "C:\path\to\neon-datapack-20261126" `
  --json-out "C:\path\to\scratch\datapack_inventory.json" `
  --md-out "C:\path\to\scratch\datapack_inventory.md"
```

## 5. 與 #728 重現包及 #598 的銜接

- 盤點確認為 `KEEP` 且屬實驗重現必要資產者，登記進 `configs/reproduce/artifact_manifest_v1.json`（#728）。
- #598 的 `local/` 盤點步驟改用本工具產出報告，不再以人工零散估算。
