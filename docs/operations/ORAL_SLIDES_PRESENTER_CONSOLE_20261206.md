# Amidst 離線簡報演講者控制台與快速跳頁操作手冊（#1008）

- **Issue**：[#1008](https://github.com/Polalalabear/amidst/issues/1008)
- **模組路徑**：`report/slides/presenter_console/`（本機資源包同步部署於 `local/evidence/oral-slides-20261206/current/presenter_console/`）
- **核心原則**：100% 完全離線、零外部網路資源、零本機伺服器（不碰 8785）、不修改 `player.js` 與原簡報版面、PDF 列印自動隱藏。

---

## 一、口試當天完整工作流與使用時機

### 1. 上台前 1 分鐘設定（雙螢幕延伸顯示器）
1. 筆電接上投影機，在 macOS「系統設定 → 顯示器」選擇**延伸顯示器**（勿用鏡像）。
2. 以 Chrome 開啟簡報 `index.html#S01`，將視窗拖至**投影機螢幕**並按 **`F`** 進入全螢幕（觀眾永遠只會看到乾淨簡報）。
3. 按 **`Shift + P`** 開啟獨立演講者控制台視窗，留在**講者筆電螢幕**放大，確認右上角顯示綠燈 **`已同步（離線）`**。

### 2. 12 分鐘主講階段
- 開口時點擊左上角 **`開始`**，啟動 `12:00` 倒數計時與配速檢查點（v11 預設：`離 S07 Demo 04:01`、`進 S18 主成果 08:06`、`進 S20 貢獻 10:01`，目標 `11:15`）。
- 順播時直接使用**簡報筆**或 **`→ / 空白鍵`** 換頁與推進步驟（主視窗與控制台雙向即時同步）。
- 講者只需瞄筆電畫面確認：**左下私人講稿（含點擊節奏）**、**上方下一頁預覽**、以及**左上配速提醒**。
- 進入影片頁（v11 為 `S07`）時，可按 **`下一步`** 或點控制台 **`▶ 播放影片`**；若現場卡頓，立即點 **`靜態圖`** 切換靜態截圖備援。

### 3. 8 分鐘 QA 階段
- 投影機停在結語頁（`S22`）。
- 委員提問時，在筆電右側縮圖牆直接點選對應附錄頁，或按 **`/`** 輸入頁碼／關鍵字（如 `A16`、`盲區`、`消融`）後按 **`Enter`**，投影機立即跳至目標頁，觀眾不會看到翻找過程。
- 回答完畢點 **`返回結語`**（回最末主線頁）或 **`↩ 先前頁`**（依導覽堆疊返回上一頁）。
- 若教室僅支援單螢幕鏡像，直接在主視窗按 **`/`** 輸入頁碼（如 `S17`、`A16`、`17`）+ `Enter` 亦可 1 秒直達。

---

## 二、按鍵對照表（完整保留既有 `player.js` 與簡報筆）

| 按鍵 | 作用 | 適用視窗 |
|---|---|---|
| **`/`** | 開啟／聚焦快速跳頁（支援 `S17`、`A16`、`17` 或標題關鍵字，`↑↓` 選擇、`Enter` 跳轉、`Esc` 關閉） | 主視窗＆控制台 |
| **`Shift + P`** | 開啟／聚焦獨立演講者控制台（保留原小寫 `p` 為上一步） | 主視窗 |
| `→` / `↓` / `PageDown` / `Space` / `Enter` | 下一步／下一頁（相容簡報筆） | 主視窗＆控制台 |
| `←` / `↑` / `PageUp` / `Backspace` / `p` | 上一步／上一頁 | 主視窗＆控制台 |
| `F` | 全螢幕切換 | 主視窗 |
| `A` | 動畫開／關 | 主視窗＆控制台 |
| `B` / `.` | 黑屏切換 | 主視窗＆控制台 |
| `G` / `T` | 跳至附錄目錄（`#AIDX`） | 主視窗＆控制台 |
| `Z` | 返回結語／最後一張主線頁 | 主視窗＆控制台 |
| `V` / `K` / `0` / `S` / `M` | 影片播放暫停／重播／切靜態圖／靜音 | 主視窗（控制台具對應按鈕） |
| `H` | 顯示按鍵說明 | 主視窗 |

---

## 三、跨簡報版本切換與最小接線（v11／v12+ 通用）

1. **DOM 約定（不寫死頁數與頁碼）**：只要各版簡報維持 `<section class="am-page ..." id="頁碼">`、附錄帶 `v8-appendix`、標題於 `h1/.v8-title/.v8-question`、動畫步驟用 `data-step`、影片用 `<video>`，本模組會自動探索全部頁面、影片所在頁與主線／附錄分界。
2. **最小接線（3 行）**：於目標 `index.html` 的 `</body>` 前加入：
   ```html
   <link rel="stylesheet" href="../presenter_console/presenter-bridge.css">
   <script src="../presenter_console/v11_notes_data.js"></script>
   <script src="../presenter_console/presenter-bridge.js"></script>
   ```
3. **與 `window.amidstDeck` 相容**：目前不改 `player.js` 即可運作；若後續 `build_offline.py` 加入 `window.amidstDeck` 與 `CustomEvent('amidst:state')`，`presenter-bridge.js` 已預先相容並會自動採用。
4. **`file://` 通訊說明**：macOS Chrome 於 `file://` 下禁止跨頁 `BroadcastChannel`（opaque origin `null`），因此本模組採用 `window.open()` + `postMessage(..., '*')` 確保 `file://` 穩定雙向同步，並於 `http://` 下保留 `BroadcastChannel` 備援。

---

## 四、Codex 整合驗收要點與實測紀錄

### 驗收要點
1. **跳頁**：主視窗按 `/` 輸入 `S17`、`A16`、`17` 與中文關鍵字皆精準跳轉；開啟時不誤觸原快捷鍵，`Esc` 關閉後原快捷鍵與簡報筆正常。
2. **雙向同步**：`file://` 下按 `Shift+P` 開啟控制台顯示「已同步（離線）」，動態列出全 49 頁、即時更新當前／下一頁 16:9 預覽與講稿；點擊跳頁、影片控制（S07）、返回結語、附錄目錄、返回先前頁皆雙向同步。
3. **斷網與降級**：完全離線、`file://` 直接可用；關閉控制台後主簡報視窗仍可正常鍵盤與簡報筆操作。
4. **PDF 列印隔離**：`@media print` 下 `#ap-jump-backdrop` 為 `display: none`，匯出 PDF 不含任何控制台或操作介面。

### macOS Google Chrome `file://` 自動化實測紀錄（2026-12-06）
- 測試腳本（LOCAL）：`local/evidence/oral-slides-20261206/current/presenter_console/verify_file_protocol.mjs`（針對 `test_v11_harness/` 唯讀外殼，未動 `html_v11`）
- 結果：**16/16 PASS（exit 0）**——涵蓋 49 頁動態探索、`/` 跳 `S17`/`A16`、`Shift+P` 跨視窗 `postMessage` 同步、當前／下一頁預覽、離線私人講稿載入、`S07` 影片按鈕動態啟用、返回結語（`S22`）／附錄目錄（`AIDX`）／先前頁（`S22`）、關閉控制台後主視窗獨立操作、以及 `@media print` 隱藏檢查。

### 本機資源包對應 LOCAL 產物收據
| 相對路徑（`local/…`） | SHA-256 | 可否重建 |
|---|---|---|
| `local/evidence/oral-slides-20261206/current/presenter_console/presenter.html` | `9f56382a4f9c5122ac5e31e000b9c82540e58cd41170982df72dc7d32acae8f4` | 與本 PR `report/slides/presenter_console/` 相同 |
| `local/evidence/oral-slides-20261206/current/presenter_console/presenter.css` | `d527686ab8cf164156273f8073cc58a108a855f6d9d877eb629a825732f43e05` | 與本 PR `report/slides/presenter_console/` 相同 |
| `local/evidence/oral-slides-20261206/current/presenter_console/presenter.js` | `67f7360837c382fc38ff0844a6c0c817e8d1551b75aeda814b20337e47b383d2` | 與本 PR `report/slides/presenter_console/` 相同 |
| `local/evidence/oral-slides-20261206/current/presenter_console/presenter-bridge.js` | `8343e9748d2a88aba49a33571367ad006bfa0dfd198376d453ccb50e82522048` | 與本 PR `report/slides/presenter_console/` 相同 |
| `local/evidence/oral-slides-20261206/current/presenter_console/presenter-bridge.css` | `6863cd72b4113f428ddc87b1c4c791c80b1ae8664e7b75c655e06112a14333cb` | 與本 PR `report/slides/presenter_console/` 相同 |
| `local/evidence/oral-slides-20261206/current/presenter_console/presenter-config.example.js` | `634a2245ff8fc6007d1ac9674c536e31028c72aa6756c38f1ccfc95b84edf36b` | 與本 PR `report/slides/presenter_console/` 相同 |
| `local/evidence/oral-slides-20261206/current/presenter_console/v11_notes_data.js` | `329ee478a7d61af7cec464a034250288384312a81d7d6048ac453d5a79b9637a4` | 由 `local/evidence/oral-slides-20261206/inputs/v11/pages_v11.json` 重建 |
