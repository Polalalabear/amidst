# 口試簡報 v18.3（暫定）

[下載 ZIP](Amidst-oral-v18.3.zip) · [備援 PDF](amidst_oral_slides.pdf) · [完整使用與修改手冊](../../docs/operations/ORAL_PRESENTATION.md) · [公開來源](oral/)

[自己改簡報或交給其他助理](../../docs/operations/ORAL_HANDOFF.md) · 含可複製的交接指令、私人筆記備份和驗收清單。

其他 HTML 簡報可參考[獨立講者控制台接用手冊](../../docs/operations/ORAL_SLIDES_PRESENTER_CONSOLE_20261206.md)。口試版已內建 Shift+P。

在 ZIP 頁按 Download raw file，解壓後用 Chrome 開 `index.html`。Shift+P 開講者窗，`editor.html` 可另存修改版，`print.html` 可列印。主線 24 頁、附錄 29 頁。公開版保留控制台與代號，私人講稿和追問只留本機。

發布前執行 `python3 report/slides/package_oral.py --check`。舊口試稿已退役。下方是另一份獨立的 Q1–Q5 簡報，相關 open-slide 指令只適用於該份簡報。

---

## Q1–Q5 系統簡報

[open-slide](https://github.com/open-slide/open-slide)（MIT，`@open-slide/core` 2.0.0）簡報，畫布 1920×1080，共 16 頁。

## 檔案

| 檔案 | 用途 |
| --- | --- |
| `slides/amidst-q1q5/content.json` | 全部頁面文字與講者備註（唯一文字來源） |
| `slides/amidst-q1q5/index.tsx` | open-slide 版本：讀 `content.json`；匯出 `meta`、`transition`、`notes` 與頁面陣列；四格數字頁（`stats` 版型：第 14、15 頁）用 `<Steps>` 逐項出現 |
| `slides/amidst-q1q5/assets/deck.css` | 兩個版本共用的樣式 |
| `slides/amidst-q1q5/assets/*.svg` | 從 `report/figures/` 複製的圖（由 `build_print.py` 同步，不要手改） |
| `build_print.py` | 同步圖檔、由 `content.json` 產生 `slides_print.html`、匯出 PDF |
| `slides_print.html` | 產生檔，不要手改 |
| `amidst_q1q5_slides.pdf` | 16:9 PDF（可直接分享） |

## 頁序

1 封面 → 2 跨鏡追蹤難在哪裡 → 3 場景 → 4 查詢到回看的流程 → 5～8 工作台畫面（查詢、八鏡同步、換鏡、回看證據） → 9 系統架構 → 10 決策流程 → 11 困難劇本 → 12 評估指標 → 13 結果比較 → 14 視覺輪巡（Vega） → 15 模型輸在哪裡 → 16 結論、建議配置與限制（敘述段落，重點粗體）。

換看圖模型（E8b）的數字出現在第 13 頁比較圖與第 16 頁結論，來源是 `report/data/e8_vega_results.json` 的 `e8b` 鍵。

封面的學校、系所、指導教授與學生姓名留空，由使用者填寫（改 `content.json` 第一頁的 `meta`）。

## 重產 PDF

先重產圖（見 [`../figures/README.md`](../figures/README.md)），再執行：

```bash
python3 report/slides/build_print.py --pdf
```

匯出用無頭 Chrome；非 macOS 預設路徑時用環境變數 `CHROME` 指定執行檔。

## open-slide 即時簡報

```bash
cd report/slides && npm install && npm run dev
```

`open-slide` 指令由 `@open-slide/core` 提供，2.0.0 只有 `dev`、`build`、`preview`、`sync:skills`，沒有匯出子指令；這份 Q1–Q5 簡報的 PDF 用 `build_print.py`。

目前驗證範圍：寫法依 2.0.0 發佈檔的型別與文件（`notes` 陣列、`SlideTransition`、`Steps`／`Step`、`./assets/` 引用），**尚未安裝套件實跑**。
