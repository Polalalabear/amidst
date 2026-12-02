# 簡報（`report/slides/`）

[open-slide](https://github.com/open-slide/open-slide)（MIT，`@open-slide/core` 2.0.0）簡報，畫布 1920×1080，共 16 頁。

## 檔案

| 檔案 | 用途 |
| --- | --- |
| `slides/amidst-q1q5/content.json` | 全部頁面文字與講者備註（唯一文字來源） |
| `slides/amidst-q1q5/index.tsx` | open-slide 版本：讀 `content.json`；匯出 `meta`、`transition`、`notes` 與頁面陣列；四格數字頁（`stats` 版型：第 14、15 頁）用 `<Steps>` 逐項出現 |
| `slides/amidst-q1q5/assets/deck.css` | 兩個版本共用的樣式 |
| `slides/amidst-q1q5/assets/*.svg` | 從 `report/figures/` 複製的圖（由 `build_print.py` 同步，不要手改） |
| `build_print.py` | 同步圖檔、由 `content.json` 產生 `slides_print.html`、匯出 PDF |
| `slides_print.html` | 執行 `build_print.py` 時生成 |
| `amidst_q1q5_slides.pdf` | 16:9 PDF（可直接分享） |

## 頁序

1 封面 → 2 跨鏡追蹤難在哪裡 → 3 場景 → 4 查詢到回看的流程 → 5～8 工作台畫面（查詢、八鏡同步、換鏡、回看證據） → 9 系統架構 → 10 決策流程 → 11 困難劇本 → 12 評估指標 → 13 結果比較 → 14 視覺輪巡（Vega） → 15 模型輸在哪裡 → 16 結論、建議配置與限制（敘述段落，重點粗體）。

換看圖模型（E8b）的數字出現在第 13 頁比較圖與第 16 頁結論，來源是 `report/data/e8_vega_results.json` 的 `e8b` 鍵。

封面的學校、系所、指導教授與學生姓名留空，由使用者填寫（改 `content.json` 第一頁的 `meta`）。

## 重產 PDF

先重產圖（見 [`../figures/FIGURES.md`](../figures/FIGURES.md)），再執行：

```bash
python3 report/slides/build_print.py --pdf
```

匯出用無頭 Chrome；非 macOS 預設路徑時用環境變數 `CHROME` 指定執行檔。

## open-slide 即時簡報

`npm run dev` 與 `npm run build` 都會先從 `report/figures/` 同步所需 SVG。可單獨執行 `python3 build_print.py --sync-assets-only` 更新圖檔。

```bash
cd report/slides && npm install && npm run dev
```

`open-slide` 指令由 `@open-slide/core` 提供，2.0.0 只有 `dev`、`build`、`preview`、`sync:skills`，沒有匯出子指令；PDF 一律用 `build_print.py`。

目前驗證範圍：寫法依 2.0.0 發佈檔的型別與文件（`notes` 陣列、`SlideTransition`、`Steps`／`Step`、`./assets/` 引用），**尚未安裝套件實跑**。
