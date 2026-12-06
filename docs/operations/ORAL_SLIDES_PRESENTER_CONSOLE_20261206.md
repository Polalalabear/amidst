# 在其他 HTML 簡報接用 Shift+P

口試請直接使用[口試簡報下載區](../../report/slides/README.md)。[口試手冊](ORAL_PRESENTATION.md)包含風格、內容、大綱、手動修改與發布流程。v18.1 已有自己的控制台，這裡的修改不會更新口試包。

## 取得與接線

1. 在 GitHub 使用 Code → Download ZIP 並解壓，或使用已同步的儲存庫。取出整個 [presenter_console](../../report/slides/presenter_console/) 資料夾，和自己的簡報資料夾並排。
2. 在簡報的 index.html 載入原播放器後，於 body 結尾加入下列兩行。請只接用信任的本機檔案或同源網頁。

```html
<link rel="stylesheet" href="../presenter_console/presenter-bridge.css">
<script src="../presenter_console/presenter-bridge.js"></script>
```

3. 每頁用帶唯一 id 的 section.am-page，附錄加 v8-appendix，逐步內容用 data-step。播放器須負責換頁與動畫。支援 window.__AMIDST_PLAYER__ 的狀態和 amidst:state 通知，單卡預覽依 data-active-step 更新。接新播放器時先用一張多步頁測正反向。
4. 要改配速，複製 presenter-config.example.js 到私人簡報資料夾，依實際頁碼改 checkpoints、closingId、appendixIndexId，在橋接程式前載入副本。若改了目錄，一併調整 presenterUrl。私人 notes 以頁碼為鍵，只留在私人副本。公開時移除私人設定、頁內講稿及其引用。

## 上台操作

使用延伸桌面，投影只放主視窗。在主視窗按 Shift+P，允許彈窗，將控制台留在筆電。若斷線，關閉控制台後從主視窗重開。鏡像模式會讓觀眾看到相同畫面。

- 按開始後從 00:00 累計，可暫停、繼續或重設。預設目標 11:15，上限 12:00，超時仍累計。
- 用左右鍵或上下步按鈕切換，對照目前與下一頁預覽。影片控制依原播放器支援。按 B 黑屏，按 A 切換動畫。
- 按 / 找頁碼或標題，Enter 跳到該頁起始步驟。控制台也搜內文與預設講稿，ReID 可找到 Re–ID。G 前往附錄目錄，Z 回結尾終態。
- 在控制台改講稿會存在目前瀏覽器。還原預設會移除本機覆寫。換電腦前把要保留的文字另存私人設定，避免清除瀏覽資料後遺失。

## 驗證和維護

在有 Node、Playwright 和 Chrome 的環境，從儲存庫根目錄執行下列指令。若 Playwright 安裝在其他目錄，可將 AMIDST_PLAYWRIGHT 設為其模組路徑。

```sh
node report/slides/presenter_console/verify_presenter_console.cjs
git diff --check
```

#1008 的受測程式為 800df708。合成頁在 Chrome 直接開檔與攔截的 HTTP 環境通過雙窗測試。快速跳頁從 0/5 開始，單卡、全貌及返回同步，連線後觀察 3.5 秒沒有多餘重載。也測了碼錶、搜尋、惡意標題、外來訊息與重複命令。這些測試未涵蓋實體投影機或口試包全場彩排。

兩窗只用 postMessage，接收端核對視窗、來源、工作階段和訊息欄位。HTTP 限定來源，Chrome 本機檔案事件的來源為 null，傳送端須用萬用目標。不要將已配對視窗導向陌生網頁。私人資料不應隨公開網站或壓縮包發布。

### 受測檔案 SHA-256

在模組目錄用 `shasum -a 256 *.js *.css *.html *.cjs` 核對。修改後重跑測試並更新這張表。

| 檔案 | SHA-256 |
|---|---|
| presenter-bridge.css | `6863cd72b4113f428ddc87b1c4c791c80b1ae8664e7b75c655e06112a14333cb` |
| presenter-bridge.js | `71fdefb2874c5350d63b87f3bfc75e2cedfadcf30e419063f361aeb4e2676f82` |
| presenter-config.example.js | `a016fa4d46dd93e0d4758d654e4e91e7e7ad9b7caca65febd4f1b5a220008e8c` |
| presenter.css | `442032eaf4c30c695a5f0d0ce29e21e7da83cb73395018c064e96485a66f6721` |
| presenter.html | `b23274c910d50a8133677b86d384a32714fcc67aaa0fdc82fad5fcebad77e433` |
| presenter.js | `41b5b6ea7bcd5b93a44579225f4e3572049c279b50dd986cc3e98f1bba82f5e5` |
| verify_presenter_console.cjs | `1585a89b4b7f3ba09e3b9daa55e8f410da52f60a0708082bcacd4b4bb0d423be` |
