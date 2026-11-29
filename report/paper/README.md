# 專題書面報告（`report/paper/`）

- 成品：`amidst_q1q5_report.docx`（排版規格見 [`docs/specs/REPORT_DELIVERABLE_SPEC.md`](../../docs/specs/REPORT_DELIVERABLE_SPEC.md) §2）。
- 重產：`python report/paper/build_paper.py`（需 `python-docx`、`matplotlib`；會先重建 `report/data/` 與 `figures/`）。
- 程式：`build_paper.py`（章節內容、編號、引用）、`docx_lib.py`（字型、樣式、分節、欄位、表格）、`make_figures.py`（從 `report/data/*.csv` 畫報告專用圖，輸出 `figures/*.jpg`）。
- 正文的每個數字都從 `report/data/datapack.json` 或資料包 CSV 取得，附錄三列出數字 → 來源檔案:行號。

## 開啟後要做的事

1. 在 Word 開啟時選「更新功能變數」，或全選後按 F9，產生目錄、圖目錄、表目錄與頁碼。
2. 填入留空欄位（「＿＿＿」）：封面的學校、系所、指導教授、學生姓名、學號；誌謝中的指導教授與致謝人名。
3. 視覺輪巡實驗（第四章 4.7）已依 `report/data/e8_vega_results.json`（`status: COMPLETE`）填入；該檔若再更新，重跑產生程式即可，摘要與第五章的句子也由程式從資料包取數。
