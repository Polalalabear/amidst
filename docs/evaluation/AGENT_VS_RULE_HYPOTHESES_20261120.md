# Agent 與規則的研究假設和證據（H1–H6）

## 0. 目前證據狀態

1. **研究問題。**

   | 假設 | 問題 | 證據 |
   | --- | --- | --- |
   | H1 | 困難時刻由 Agent 換鏡，能否減少錯人秒並維持跟對率？ | [E3 F4](../operations/F4_E3_REPORT_658.md) |
   | H2 | 看圖能否分辨遮擋／漏偵測與離場？ | [W1](W1_FRAME_EVAL_20261120.md)、[E3 F4](../operations/F4_E3_REPORT_658.md) |
   | H3 | 把決定性閘門改成提示，會否選錯目標？ | [W2](agent-versus-rules/README.md#w2-主動決策與快取)、[E3 F4](../operations/F4_E3_REPORT_658.md) |
   | H4 | 場景空間資訊能否改善下一鏡排名和接回？ | [E3 F4](../operations/F4_E3_REPORT_658.md) |
   | H5 | 在遮擋／遠小等條件，看圖能否提升逐格辨識？ | [W1](W1_FRAME_EVAL_20261120.md) |
   | H6 | 產品各模式能否切換規則與 Agent？ | [D340 規則](../specs/DEVELOPMENT_RULES.md)、[接線紀錄](../engineering/AGENT_API_WIRING_AUDIT_20261120.md) |

2. **E3 依附整合**（#678，`3c436357`）。H1／H2／H4 不成立，H3 為描述，H5 本次未判定。H4 的 A2 有 102/111 點沒有排名。
3. **E5 開放整合**（D377）。H8a、H8b、H8d 不成立，H8c 無法判斷，範圍為 A-open 在這 16 段困難劇本。[E5 正式報告](../operations/E5_REPORT_20261123.md)
4. **E6 正式實驗。** P1 `INCONCLUSIVE`、P2 `NOT_SUPPORTED`，為新劇本 12 段／48 決策點。[E6 正式執行紀錄](E6_EXECUTION_RECORD_V1.md)
5. **W1 與 H6。** W1 422 格的分層樣本顯示部分遮擋和遠小層 recall 分別增加 0.738、0.574。H6 是 D340 的產品前提，接線與模式支援見接線紀錄和產品規格。身分一律 `UNCONFIRMED`，GT 只供評分。
