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
| `slides_print.html` | 產生檔，不要手改 |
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

```bash
cd report/slides && npm install && npm run dev
```

`open-slide` 指令由 `@open-slide/core` 提供，2.0.0 只有 `dev`、`build`、`preview`、`sync:skills`，沒有匯出子指令；PDF 一律用 `build_print.py`。

目前驗證範圍：寫法依 2.0.0 發佈檔的型別與文件（`notes` 陣列、`SlideTransition`、`Steps`／`Step`、`./assets/` 引用），**尚未安裝套件實跑**。

## 口頭報告簡報（`slides/amidst-oral/`，40 頁）

使用者 2026-12-03 確認的口頭報告大綱（[#907](https://github.com/Polalalabear/amidst/issues/907)）。沿用 `amidst-q1q5` 的設計：`assets/deck.css` 以 `@import` 引入舊簡報樣式，只加上本簡報需要的版型（卡片內條列、數字頁加一句話結論、總結矩陣表、影片佔位頁）；`content.json` 是唯一文字來源，每頁講者備註都寫了數字的來源檔；舊簡報不變。

頁序：1 封面 → 2 大綱 → 3–4 動機與問題 → 5–6 難點與模型的任務 → 7–12 規則、系統與 Demo → 13–16 追蹤（非即時、即時、兩者對照、問題解析）→ 17–34 三個研究（研究一單格、研究二整段、單格與整段對比與問答、研究三世界座標追蹤器）→ 35–38 總結 → 39 限制與未來工作 → 40 謝謝。畫面上不放 PR／issue 編號、port、代號；這些只放講者備註。

```bash
python3 report/slides/build_print.py --deck amidst-oral --pdf   # → slides_print_amidst_oral.html、amidst_oral_slides.pdf
```

不加 `--deck` 時仍是舊簡報（輸出檔名不變）。工作台截圖由舊簡報的 `assets/` 複製；圖由 `report/figures/` 同步。封面與最後一頁的姓名、學校、系所、指導教授留空，改 `content.json` 第 1、20 頁的 `meta`。Demo 影片 `amidst_demo_3min.mp4` 是 LOCAL 檔（不進 git），第 9 頁只放佔位與檔名。`index.tsx`（open-slide 版）與舊簡報同樣尚未安裝套件實跑。

可編輯版（Canva、Keynote、PowerPoint）：`python3 report/slides/build_pptx.py --deck amidst-oral` 由同一份 `content.json` 產生 `amidst_oral_slides.pptx`（需 `pip install python-pptx`）。文字、卡片、表格都是原生元件，圖與截圖是圖片，講者備註寫進備註欄，每頁有淡入換頁動畫。Canva 匯入 PPTX 時可能不保留換頁動畫，需在 Canva 內重設。
