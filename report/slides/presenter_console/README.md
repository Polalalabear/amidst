# Amidst 離線 HTML 簡報演講者控制台與快速跳頁模組

獨立、100% 離線的前端模組（零外部 CDN、零網路資源、零伺服器需求），直接支援 macOS Chrome `file://` 延伸顯示器雙視窗通訊與鍵盤 `/` 快速跳頁。

完整操作手冊、口試當天工作流、跨版本（v11／v12+）切換方式與驗收紀錄請見：
[`docs/operations/ORAL_SLIDES_PRESENTER_CONSOLE_20261206.md`](../../../docs/operations/ORAL_SLIDES_PRESENTER_CONSOLE_20261206.md)

## 檔案清單
- `presenter-bridge.js` / `presenter-bridge.css`：簡報主視窗橋接腳本與 `/` 快速跳頁覆蓋層（`@media print` 自動隱藏，不污染 PDF 匯出）。
- `presenter.html` / `presenter.css` / `presenter.js`：獨立演講者控制台（當前／下一頁 16:9 即時預覽、私人講稿、主線／附錄縮圖牆與搜尋、12 分鐘倒數＋配速檢查點、影片控制、返回結語／附錄目錄／先前頁）。
- `presenter-config.example.js`：可配置範本（總長、目標時間、檢查點、講稿與快捷鍵皆可自訂，未提供時自動從 DOM 探索）。
- `verify_presenter_console.cjs`：獨立瀏覽器回歸測試（`AMIDST_PLAYWRIGHT`，涵蓋 `file://` 與攔截式 `http://`、配對來源／欄位驗證、安全渲染、初始化零重載、單次送達與 v13 五步單卡同步）。

## 最小接線（3 行，免改 `player.js`）
在目標簡報 `index.html` 的 `</body>` 前加入：
```html
<link rel="stylesheet" href="../presenter_console/presenter-bridge.css">
<script src="../presenter_console/v11_notes_data.js"></script>
<script src="../presenter_console/presenter-bridge.js"></script>
```
