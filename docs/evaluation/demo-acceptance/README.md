# Demo 評估與驗收

## Q4 人工在場抽樣
原檔：docs/evaluation/Q4_PRESENCE_EVAL_V1.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 有／無各半，依 seed 和樣本鍵的 SHA 排序後不放回抽樣。
2. `UNKNOWN`、`PILOT` 與缺審各自計數。
3. 工具以系統分組加人工 T／F 列 TP／FP（有）與 TN／FN（無）。
4. 分母為 0 時輸出 `null`。A4／B4 正式人工成果為 `NOT_RUN`。
