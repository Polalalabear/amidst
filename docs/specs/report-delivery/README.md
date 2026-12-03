# 專題交付規格（D424）

## 成果格式與證據
原檔：docs/specs/REPORT_DELIVERABLE_SPEC.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 正式題目為「Agent AI驅動之智慧監控數位孿生系統」。
2. A1 雙欄海報左三右二，16:9 簡報；[海報](../../../report/poster/)、[簡報](../../../report/slides/)、[書面](../../../report/paper/)、[影片](../../../report/video/) 和 [追蹤研究](../../../report/tracker/)。
3. 五章順次為緒論、相關文獻回顧、論文主體、實證分析、結論與建議。標楷體＋Times New Roman，上下 2.54 cm、左右 3.17 cm；前置頁含封面、誌謝、摘要和三種目錄，後附參考文獻及附錄。 [D424 逐字排版](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/specs/REPORT_DELIVERABLE_SPEC.md#2-報告格式d424-第-2-點逐字)
4. 每個數字須能追到檔案及行號或 JSON 欄位。共用圖由結果資料產製，LOCAL 原始資料僅留路徑及 SHA。 [資料包](../../../report/data/README.md)
5. D424 第 5 點裁定如下。

   > **#810 裁定（Opus）**：以預登設計為準。單點部分依設計 §2.2 把 8 個 `NO_SEED` 點計為錯，主組改為 `laya_typed@L1`（55/116）；#785 評分器未套用此規則記為偏離。r1 沒有 L1 閉迴路，因此設計主組的 H2 記為「未檢定」；已實跑的 L2 閉迴路指標保留，標為探索性（原 INCONCLUSIVE 只適用於 L2）。L1 閉迴路補跑延後（D423 算力優先 Vega）。凍結檔不改。

6. Vega r2 為 `COMPLETE`（STOP）；E8b 為同三段及 1 Hz 的補充離線單點結果。 [評分與範圍](../../operations/e8-visual-patrol/README.md)
