# Amidst 專題交付

**口試簡報 v19（暫定）** · [下載公開播放包](slides/Amidst-oral-v19.zip) · [閱讀 PDF](slides/amidst_oral_slides.pdf) · [使用、大綱與手動修改](../docs/operations/ORAL_PRESENTATION.md)

解壓後用 Chrome 開啟 `index.html`，按 Shift+P 開講者窗。共 52 頁（主線 21 頁、附錄與目錄 31 頁），公開版講稿欄留白。要改動請先看[使用與修改手冊](../docs/operations/ORAL_PRESENTATION.md)。

## 讀者導覽與證據範圍
原檔：report/README_讀者版.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 交付物為 [A1 海報](poster/)、[16:9 簡報](slides/)、[書面報告](paper/)、[三分鐘影片](video/) 和 [追蹤實驗](tracker/)。共用圖與 `PLACEHOLDER` 欄位見 [圖材](figures/README.md)，數字見 [資料包](data/README.md)。
2. 身分為 `UNCONFIRMED`，實體可通行性為 `UNKNOWN`。影格與幾何估計均有來源邊界。
3. 跟對率以目標可見 ticks 為分母；錯人秒含錯鏡秒。來源資料包 MANIFEST SHA-256 `4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98`。E5 為 H8a／H8b／H8d 不成立、H8c 無法判斷。
4. E6 是正式 12 段／48 點。P1 無法判斷，P2「改良後仍未證實優於現有規則」，差值＝Agent 組 − B1。D406 敏感度偏離 X10 的判定相同。`TRUE_DEPARTURE` 樣本中無此分層，不報數字（X2）。`single_dp_acc` 未執行（X12），S3／S4 未計算（X13）。E7 與 E8 均依探索範圍判讀，E7 的結論限「這個題目設計下」。E8 r1 標「探索性；獨立複核 #782（#810）已合併 c00559d6；laya B／C 重播依 D423 延後」。E6 ApiGuard 估計新增 USD 32.57、累計 70.74。平台對帳累計 USD 48.22，E6 單獨值 `UNKNOWN`。 [判定與分組](data/README.md)
5. E8b 同三段 1 Hz 離線單點，OpenAI 102/119、Qwen 46/119。端到端暖機 p95 分別為 OpenAI 跨硬體估計 5.23 s，以及 Qwen 在 Colab L4 實測 2.20 s；local demo 未用該延遲作實機測量。 [資料與硬體](data/latency.csv)

## 跨模型資料入口

先開[跨模型追蹤、Colab 與事件分母](data/README.md#跨模型追蹤與-colab-證據995)。[同批追蹤 CSV](data/cross_model_tracking.csv) 以 28 段、16 家族的回放比較 B1、歷史 N3-L 與 OpenAI／Qwen／Vega 實答。 [跨模型彙總](data/cross_model_evidence.json) 另列 160 對先導、固定問答與診斷、Q5 事件及 B4-1 展示。 [固定來源](data/cross_model_sources.json)
