# A0 直式海報（`report/poster/`）

- 原始檔：`poster_a0.html`（`@page { size: 841mm 1189mm }`）。
- 版面：標題列（右上兩個 QR 空框：展示影片、GitHub），下方雙欄「左三右二」。左欄：研究問題與摘要、系統架構、追蹤決策流程；右欄：實驗設計與評估指標、結果與結論（一張綜合數據圖）。
- 圖：`../figures/fig9_system_architecture.svg`、`fig10_decision_flow.svg`、`fig11_scenario_types.svg`、`fig12_hard_case_summary.svg`。圖以印刷尺寸繪製（寬 377 mm），圖內字級就是印出來的字級。
- 留空欄位：學校、系所、指導教授、學生姓名由使用者填寫；QR code 產生後替換兩個 `.qr .frame`。
- 文字不使用工作代號；數字來源見 [`../figures/hard_case_summary_input.json`](../figures/hard_case_summary_input.json)。

## 匯出 PDF

先重產圖（見 [`../figures/FIGURES.md`](../figures/FIGURES.md)），再用無頭 Chrome 匯出（macOS 路徑）：

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --allow-file-access-from-files --no-pdf-header-footer --virtual-time-budget=5000 --print-to-pdf="$PWD/report/poster/poster_a0.pdf" "file://$PWD/report/poster/poster_a0.html"
```

匯出後確認 PDF 只有一頁、版面沒有超出卡片。

## 視覺輪巡（Vega）

結果取自 `report/data/e8_vega_results.json`（唯讀）。綜合圖由 `build_figures.py` 自動畫出；海報文字（數據洞察第 5 點、研究限制、未來展望、比較組說明）是手寫的，`tests/report/test_poster_figures.py` 會核對其中的數字和結果檔一致。結果檔改變時要同步改文字、重匯出 PDF。
