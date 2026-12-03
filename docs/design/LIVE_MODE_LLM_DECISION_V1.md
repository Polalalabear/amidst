# LIVE LLM 決策與早期驗證

1. D242 的 LLM 開關預設 off，顯式啟用仍須經 ApiGuard。
2. D244 的 4 m 為早期 LIVE A4／B4 的固定地面關聯校調。
3. D243／D246 的離線 WP5 每步 5,000 ms，逾時停止。
4. T2 的 36 題看圖結果為 astra／sol 各 33/36、terra 29/36，實支 USD 0.88。
5. T3 用歷史重播和受控替身代答評估接回；A4 的比較容差後來修正，0/38 段退步。 [T3 原始證據](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/design/LIVE_MODE_LLM_DECISION_V1.md) [更正](../evaluation/agent-versus-rules/README.md#規則候選覆核的預錄與-live-診斷)
6. 8791 展示目前延後；實機證據範圍見 [D422](../operations/LIVE_AB_HANDOFF_20261118.md)。
