# 專題書面報告（`report/paper/`）

- 成品：`amidst_q1q5_report.docx`（排版規格見 [`docs/specs/report-delivery/README.md`](../../docs/specs/report-delivery/README.md) §2），以及同源的 LaTeX 版 `latex/amidst_q1q5_report.tex` 和由它編出的 `latex/amidst_q1q5_report.pdf`。
- 重產 docx：`python report/paper/build_paper.py`（需 `python-docx`、`matplotlib`；會先重建 `report/data/` 與 `figures/`）。
- 重產 LaTeX／PDF：`python report/paper/build_latex.py --pdf`（同樣先重建資料包與圖，再寫 `.tex`，用 `latexmk -xelatex` 編譯並把 PDF 複製到 `latex/`；只要 `.tex` 就省略 `--pdf`）。也可以直接在 `report/paper/latex/` 執行 `latexmk -xelatex amidst_q1q5_report.tex`，暫存檔用 `latexmk -c` 清掉（`latex/.gitignore` 已排除）。需 TeX Live 的 XeLaTeX、`ctex`／`xeCJK`，以及 macOS 內建字型 Songti TC、Heiti TC、Times New Roman。
- 程式：`build_paper.py`（章節內容、編號、引用；`BODY` 是封面以外的全部內容函式）、`build_latex.py`（用同一組內容函式輸出 LaTeX，圖、表、式的編號與交互參照與 docx 相同，編譯時逐一核對）、`docx_lib.py`（字型、樣式、分節、欄位、表格）、`make_figures.py`（從 `report/data/*.csv` 畫報告專用圖，輸出 `figures/*.jpg`，docx 與 tex 共用，tex 以相對路徑 `../figures/` 引用）。
- 正文的每個數字都從 `report/data/datapack.json` 或資料包 CSV 取得，附錄三列出數字 → 來源檔案:行號。

## 開啟後要做的事

1. 在 Word 開啟時選「更新功能變數」，或全選後按 F9，產生目錄、圖目錄、表目錄與頁碼。
2. 填入留空欄位（「＿＿＿」）：封面的學校、系所、指導教授、學生姓名、學號；誌謝中的指導教授與致謝人名。
   LaTeX 版把這些欄位集中在 `.tex` 開頭的巨集（`\SchoolName`、`\DepartmentName`、`\AdvisorName`、`\StudentName`、`\StudentID`、`\ReportDate`、`\AckNameOne`～`\AckNameThree`），未填時 PDF 顯示底線空格；改完重編即可（重跑 `build_latex.py` 會覆寫 `.tex`，要保留已填的巨集請先備份，或直接改 `build_latex.py` 的 `MACROS`）。
3. 視覺輪巡實驗（第四章 4.7）已依 `report/data/e8_vega_results.json`（`status: COMPLETE`）填入；該檔若再更新，重跑產生程式即可，摘要與第五章的句子也由程式從資料包取數。換看圖模型補充實驗（4.7.4、表 4.13，以及摘要與第五章的對應句子）取自同一檔的 `e8b` 鍵（資料包鍵名 `E8B.*`）；附錄二之二、延遲表、費用表與附錄四的 LOCAL 證據表也含 E8b 列。目前提交的 docx／LaTeX／PDF 附錄四是 2026-11-30 本機清理狀態更新前的內容；「能否重建」以 [`report/data/evidence_index.csv`](../data/evidence_index.csv) 為準（#854），下次重產報告才同步。
4. 第四章 4.8 節（追蹤架構重設計的後續研究，探索性）的數字取自資料包的 `trk.*` 鍵（來源：`docs/evaluation/TRACKER_FIRST_REDESIGN_20261130.md`、`TRACKER_N6_N5_20261130.md`、`docs/live-mode/relock-receipts/README.md`）；其中多人聯合追蹤在[本版成品](amidst_q1q5_report.docx)保留當時的方法設計與「成效評估進行中（待補）」。後續 N1 評估見 [N 系列報告](../tracker/README.md)。封面題目為「Agent AI 驅動之智慧監控數位孿生系統」，副題「多鏡頭人物追蹤與跨鏡交接」，措辭與 `report/poster/poster_a1.html` 一致（見 `docs/operations/POSTER_REVISION_PLAN_20261130.md`）。
