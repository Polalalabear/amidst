# 複雜事件多鏡頭播放（唯讀）

r004 的 A4-1 與 B4-1 safe RGB 同步播放頁，提供八鏡頭 4 人 run 和舊 CX-7 run。ENGINEERING：只有影像與來源時鐘，無推論、無身分，不含事件、路線或時間窗資訊。獨立於 `frontend/workbench-v2/`。

## Demo 當日啟動（一行）

### 八鏡頭 4 人 run（#529，D214）

`A4-1-8CAM`、`B4-1-8CAM`（各 8 台，250／210 格）取自既有 safe bundle。從 repo 根目錄執行：

```bash
node frontend/event-viewer/server.mjs --root-8cam "$PWD/local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe" --port 8765
```

再開 <http://127.0.0.1:8765/>。在 `/api/runs` 核對兩個 8CAM run 的 `status: OK`、來源 `runId` 和宣告的展示時鐘（UTC+8，5 fps）。未提供 CX-7 時，舊 run 保留 `UNAVAILABLE`。素材目錄由 `--root-8cam` 指定。`AMIDST_ARTIFACTS` 是 Python 工具的產出根目錄，預設 `local/evidence`。

### 舊 CX-7 雙片重播（需原收據資料）

`A4-1`（4 鏡頭）與 `B4-1`（5 鏡頭）各為 1 人，需保有原 CX-7 的輸出根目錄。server 從該根目錄讀取 `<run>/safe/media/<camera>/<index>.png`。

```bash
node frontend/event-viewer/server.mjs --root "$PWD/local/evidence/r004-cx7-d115-20261102-01a199f8" --port 8765
```

可以同時提供兩個來源根目錄。只給其中一個時，另一組 run 顯示 `UNAVAILABLE`。用 `node frontend/event-viewer/server.mjs --help` 查用法。server 只綁 127.0.0.1，白名單外的檔案（含 `gt_private/`）、`..`、symlink 一律 404。

## 啟動驗證（fail-closed）

舊 CX-7 safe 區的預期結構取自 `runs.mjs`（來自 [#394 的固定版本收據](https://github.com/Polalalabear/amidst/blob/9394b60216aeb676730cf580419c2e0caf3a72bc/docs/engineering/R004_EVENT_RUNS_RECEIPT.md)）。8CAM 的 `runs/<A4-1|B4-1>.json` 檔案 SHA-256 須等於 `runs.mjs` 釘住的值。每台相機的影格數、每格 `relative_path` 與 `sha256` 都須與逐格驗證結果相符，不符即 `INTEGRITY_FAIL`。

- **路徑**：在任何 `readdir`／`readFile` 之前，先逐段 `lstat` root 以下的 `<run>/safe/media/<camera>`，任一段是 symlink 或非目錄即 UNAVAILABLE；`realpath` 必須等於以 root 串出的路徑。`--root` 本身是 symlink 亦然。
- **全量驗證（啟動時一次，結果快取）**：camera 集合與連續檔名正確；**每一張**影格都檢查 PNG：簽章；IHDR 在最前、唯一、長度 13，且為 960×540、8-bit RGB、非交錯；其後只允許各至多一次、長度與值依規格驗證的 sRGB(1)／gAMA(4)／cHRM(32)／pHYs(9)／oFFs(9)（數值欄位另設上限，塞不進文字）；IDAT 連續，且必須恰好解壓成 540×(1+960×3) bytes（zlib 串流後無多餘資料、過濾位元組 0–4）；IEND 長度必須為 0 且之後不得有任何 bytes；每個區塊 CRC 正確。PLTE／tRNS／sBIT／bKGD、tEXt／iTXt／zTXt／eXIf／iCCP／sPLT／tIME 與未知區塊皆拒絕。同時記下每張的 SHA-256。
- **送出時**：每次重新讀檔，SHA-256 須等於啟動時記下的值且仍通過 PNG 檢查，才送出「同一份 bytes」；否則 404。
- **錯誤**：`/api/runs` 只列 `runs.mjs` 宣告的 run，失敗只回固定碼 `UNAVAILABLE`（結構／symlink／無法讀取）或 `INTEGRITY_FAIL`（內容不符），不含任何檔案系統路徑或目錄名稱；頁面只顯示該碼。
- 舊 CX-7 以啟動時從 safe 影格算出的 SHA 作為「驗證後不得改變」的基準。`gt_private/` 內的逐檔清單不在讀取範圍。

## 測試

```bash
node --test frontend/event-viewer/viewer.test.mjs frontend/event-viewer/eightcam.test.mjs
```

## 版面（格狀／焦點）

頁尾工具列的「格狀｜焦點」切換兩種版面，預設格狀，選擇記在 `localStorage`（`amidst.eventViewer.layout`；讀寫失敗就用預設）。內嵌時可用 `?layout=grid|focus` 指定（優先於 localStorage）。所有畫格維持 16:9，不拉伸、不裁切。

- **格狀（A）**：`layout.mjs` 的 `adaptiveGrid` 依視窗長寬比比較各種欄數，取每格最大者（1920×1080 下 8 台為 3×3）；視窗縮放即時重算。
- **焦點（B）**：主鏡頭約佔 65% 寬，其餘縮成小格排在右側；主鏡頭依序取「追蹤中（`?track=CAM_x`，目前沒有來源，留給 DP4）→ 使用者點選 → 第一台」，點任一格即換主畫面；切換有 200 ms 過場，不影響播放同步。不做任何預測。
