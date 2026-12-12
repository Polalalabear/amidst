# 實驗結果與評分來源

[實驗總表](results.csv)收錄查找、人物追蹤、換鏡與外觀比對的 70 項紀錄。每項列出樣本、分母、結果、來源位置與缺件。研究設計、診斷分析及已完成的實驗分列。

| 查閱目的 | 直接入口 |
| --- | --- |
| 查找效率 | [題組與回傳時間](../docs/evaluation/Q1Q3_SEARCH_EFFICIENCY_20261205.md) |
| 追蹤與換鏡 | [追蹤資料](tracker/README.md) · [事件與分母](tracker/data/q5-events/seed_and_openai.json) |
| 方法與基準 | [各組結果](data/group_results.csv) · [假設與判定](data/hypotheses.csv) · [逐段比較](data/hard_scenario_per_segment.csv) |
| 跨模型比較 | [41 組結果](data/cross_model_tracking.csv) · [差值與區間](data/cross_model_evidence.json) |
| 來源及復現 | [695 筆數值出處](data/number_sources.csv) · [輸入清單](data/evidence_index.csv) · [離線核對](../docs/REPRODUCING.md) |

## 研究條件

共用圖與 `PLACEHOLDER` 欄位見[圖表說明](figures/README.md)，各組數值見[資料說明](data/README.md)。

- 身分為 `UNCONFIRMED`，實體可通行性為 `UNKNOWN`。影格與幾何估計均有來源邊界。
- 召回率以目標可見格數為分母，鎖定錯誤率以全部可評分格數為分母，誤報率以目標不可見格數為分母。錯人秒含錯鏡秒。來源資料包 MANIFEST SHA-256 `4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98`。E5 為 H8a／H8b／H8d 不成立、H8c 無法判斷。
- E6 是正式 12 段／48 點。P1 無法判斷，P2「改良後仍未證實優於現有規則」，差值＝Agent 組 − B1。D406 敏感度偏離 X10 的判定相同。`TRUE_DEPARTURE` 樣本中無此分層，不報數字（X2）。`single_dp_acc` 未執行（X12），S3／S4 未計算（X13）。E7 與 E8 均依探索範圍判讀，E7 的結論限「這個題目設計下」。E8 r1 標「探索性；獨立複核 #782（#810）已合併 c00559d6；laya B／C 重播依 D423 延後」。E6 ApiGuard 估計新增 USD 32.57、累計 70.74。平台對帳累計 USD 48.22，E6 單獨值 `UNKNOWN`。 [判定與分組](data/README.md)
- E8b 同三段 1 Hz 離線單點，OpenAI 102/119、Qwen 46/119。端到端暖機 p95 分別為 OpenAI 跨硬體估計 5.23 s，以及 Qwen 在 Colab L4 實測 2.20 s；local demo 未用該延遲作實機測量。 [資料與硬體](data/latency.csv)
