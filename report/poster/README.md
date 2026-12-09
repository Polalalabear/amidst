# A1 直式海報（`report/poster/`）

- 原始檔：`poster_a1.html`（`@page { size: 594mm 841mm; margin: 0 }`，直式 A1，84.1 × 59.4 cm；使用者 2026-11-30 由 A0 改為 A1）。
- 版面：置中標題（右上兩個 QR 空框：展示影片、GitHub）→ 跨欄摘要 → 雙欄。左欄：系統架構、追蹤決策流程；右欄：實驗設計與評估指標、實際工作台（四張畫面 2×2）、實驗結果（一張比較圖＋實驗發現／研究貢獻／未來展望）。
- 圖：`../figures/fig9_system_architecture.svg`、`fig10_decision_flow.svg`、`fig11_scenario_types.svg`、`fig12_hard_case_summary.svg`。圖是向量（SVG，文字已轉路徑），寬度隨欄寬（約 268 mm）縮放；A1 版為 A0 版的約 0.707 倍，圖內字級依比例縮小。fig9、fig10 在垂直方向略拉開以填滿左欄，方塊內只留關鍵詞，說明句放在圖說。
- 工作台畫面：[`screenshots/`](screenshots/README.md)（來源、裁切框與 SHA-256 在 `screenshots/manifest.json`）。
- 結論區的「建議配置」是提案，海報上寫明尚未全部實作。
- 留空欄位：學校、系所、指導教授、學生姓名由使用者填寫；QR code 產生後替換兩個 `.qr .frame`。
- 文字不使用工作代號；數字來源見 [`../figures/hard_case_summary_input.json`](../figures/hard_case_summary_input.json) 和 `report/data/e8_vega_results.json`。工作台畫面裡的介面文字照原樣保留。

## 如何讀實驗結果圖

直版圖 12 採用精簡組名。實驗一的「無時間限制」表示回放會等答案，「照實際延遲生效」按量得的延遲套用答案。Laya A、B 是文字輸入的回放組，不能據此宣稱完成即時部署。實驗二屬探索性比較，實驗三的空心點假設答案立即送達。各組只和同批劇本的規則基準比較。

改組名時請同步更新 [圖表產生器](../figures/poster_figures.py) 的 `POSTER_LABELS`、直版 SVG、[圖檔清單](../figures/manifest.json) 和下方的 A1 PDF。寬版圖另供簡報使用。送印前請補上校系、姓名和兩個 QR code，並重新匯出。

## 匯出 PDF

先重產圖（見 [`../figures/README.md`](../figures/README.md)），再用無頭 Chrome 匯出（macOS 路徑）：

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --allow-file-access-from-files --no-pdf-header-footer --virtual-time-budget=8000 --print-to-pdf="$PWD/report/poster/poster_a1.pdf" "file://$PWD/report/poster/poster_a1.html"
```

匯出後確認 PDF 只有一頁、頁面正好 594 × 841 mm、版面沒有超出卡片（例如 `pymupdf`：`page_count == 1`，`rect` 約 1683.8 × 2383.9 pt）。

## 印刷規格（使用者 2026-11-30）

- 紙張：直式 A1，84.1 cm × 59.4 cm；輸出 PDF（Chrome print media、`@page` 尺寸、背景色保留、單頁）。字型由 Chrome 嵌入（Type 3）；向量圖維持向量。
- 解析度 300 dpi：點陣圖只有四張工作台畫面（各 1200 × 818 px），每張印出寬 80 mm，換算 381 dpi（≥ 300）。要印得更大需重新擷取（8785 demo 與原始截圖目前不在本機，見 `screenshots/README.md`）。
- 色彩：RGB，未轉 CMYK、非 PDF/X；送印若要求 CMYK，需另行轉換（此環境未安裝工具）。

## 視覺輪巡（Vega）

結果取自 `report/data/e8_vega_results.json`（唯讀）。比較圖由 `build_figures.py` 自動畫出；海報結論段的數字是手寫的，`tests/report/test_poster_figures.py` 會核對它們和結果檔一致。結果檔改變時要同步改文字、重匯出 PDF。

換看圖模型（E8b）取同一檔的 `e8b` 鍵：比較圖在 Vega 之後加 Qwen 7B 與 OpenAI 兩列（1 Hz 離線評分、假設答案即時送達），結果與結論段另有手寫句子。
