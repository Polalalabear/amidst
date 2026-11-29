# 簡報（`report/slides/`）

[open-slide](https://github.com/open-slide/open-slide)（MIT，`@open-slide/core` 2.0.0）簡報，畫布 1920×1080，共 10 頁。

## 檔案

| 檔案 | 用途 |
| --- | --- |
| `slides/amidst-q1q5/content.json` | 全部頁面文字與講者備註（唯一文字來源） |
| `slides/amidst-q1q5/index.tsx` | open-slide 版本：讀 `content.json`；匯出 `meta`、`transition`、`notes` 與頁面陣列；四格數字頁（視覺輪巡、數據洞察）用 `<Steps>` 逐項出現 |
| `slides/amidst-q1q5/assets/deck.css` | 兩個版本共用的樣式 |
| `slides/amidst-q1q5/assets/*.svg` | 從 `report/figures/` 複製的圖（由 `build_print.py` 同步，不要手改） |
| `build_print.py` | 同步圖檔、由 `content.json` 產生 `slides_print.html`、匯出 PDF |
| `slides_print.html` | 產生檔，不要手改 |
| `amidst_q1q5_slides.pdf` | 16:9 PDF（可直接分享） |

## 頁序

1 封面與研究問題 → 2 問題 → 3 系統架構 → 4 決策流程 → 5 實驗設計 → 6 評估指標 → 7 結果 → 8 視覺輪巡 → 9 數據洞察 → 10 結論與限制（敘述段落，重點粗體）。

封面的學校、系所、指導教授與學生姓名留空，由使用者填寫（改 `content.json` 第一頁的 `meta`）。

## 重產 PDF

先重產圖（見 [`../figures/FIGURES.md`](../figures/FIGURES.md)），再執行：

```bash
python3 report/slides/build_print.py --pdf
```

匯出用無頭 Chrome；非 macOS 預設路徑時用環境變數 `CHROME` 指定執行檔。

## open-slide 即時簡報

```bash
cd report/slides && npm install && npm run dev
```

`open-slide` 指令由 `@open-slide/core` 提供，2.0.0 只有 `dev`、`build`、`preview`、`sync:skills`，沒有匯出子指令；PDF 一律用 `build_print.py`。

目前驗證範圍：寫法依 2.0.0 發佈檔的型別與文件（`notes` 陣列、`SlideTransition`、`Steps`／`Step`、`./assets/` 引用），**尚未安裝套件實跑**。
