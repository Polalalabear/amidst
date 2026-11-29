# A0 直式海報（`report/poster/`）

- 原始檔：`poster_a0.html`（`@page { size: 841mm 1189mm }`）。
- 版面：置中標題（右上兩個 QR 空框：展示影片、GitHub）→ 跨欄摘要 → 雙欄。左欄：系統架構、追蹤決策流程；右欄：實驗設計與評估指標、實際工作台（四張畫面 2×2）、結果與結論（一張比較圖＋三段敘述）。
- 圖：`../figures/fig9_system_architecture.svg`、`fig10_decision_flow.svg`、`fig11_scenario_types.svg`、`fig12_hard_case_summary.svg`。圖以印刷尺寸繪製（寬 377 mm），圖內字級就是印出來的字級；fig9、fig10 在垂直方向略拉開以填滿左欄。
- 工作台畫面：[`screenshots/`](screenshots/README.md)（來源、裁切框與 SHA-256 在 `screenshots/manifest.json`）。
- 結論區的「建議配置」是提案，海報上寫明尚未全部實作。
- 留空欄位：學校、系所、指導教授、學生姓名由使用者填寫；QR code 產生後替換兩個 `.qr .frame`。
- 文字不使用工作代號；數字來源見 [`../figures/hard_case_summary_input.json`](../figures/hard_case_summary_input.json) 和 `report/data/e8_vega_results.json`。工作台畫面裡的介面文字照原樣保留。

## 匯出 PDF

先重產圖（見 [`../figures/FIGURES.md`](../figures/FIGURES.md)），再用無頭 Chrome 匯出（macOS 路徑）：

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --allow-file-access-from-files --no-pdf-header-footer --virtual-time-budget=8000 --print-to-pdf="$PWD/report/poster/poster_a0.pdf" "file://$PWD/report/poster/poster_a0.html"
```

匯出後確認 PDF 只有一頁、版面沒有超出卡片。

## 視覺輪巡（Vega）

結果取自 `report/data/e8_vega_results.json`（唯讀）。比較圖由 `build_figures.py` 自動畫出；海報結論段的數字是手寫的，`tests/report/test_poster_figures.py` 會核對它們和結果檔一致。結果檔改變時要同步改文字、重匯出 PDF。

換看圖模型（E8b）取同一檔的 `e8b` 鍵：比較圖在 Vega 之後加 Qwen 7B 與 OpenAI 兩列（1 Hz 離線評分、假設答案即時送達），結果與結論段另有手寫句子。
