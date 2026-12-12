# 8785 預錄 OpenAI Agent（#601、D313）

1. 8785 預設 Baseline 規則；啟用 Agent 需另外執行 `./launchers/start_agent_gateway.command` 並設置核准的 ApiGuard 預算。
2. key 和外部傳輸限 gateway，8785 經 `state/agent-gateway/` 檔案佇列。Q5 影格決策與 Spotlight 文字解析為不同請求。 [接線](../engineering/AGENT_API_WIRING_AUDIT_20261120.md)
3. D313 每輪 8,000 ms、總 24,000 ms、最多 3 輪。顯式逾時覆寫會改整份參數 SHA。
4. bootstrap 的 `agent_unavailable_reason` 可為 `GATEWAY_OFFLINE`、`GUARD_NOT_APPROVED`、`NO_API_KEY`、`MODEL_NOT_ENABLED`；執行回退示例為 `PROVIDER_TIMEOUT`、`MODE_NOT_AUTHORIZED`、`INVALID_RESPONSE`。
5. 展示啟動依 [8785 pin](DEMO_8785_PIN.md)。新 checkout 的隔離驗證才在本身服務設定 `AMIDST_RECORDED_AGENT=openai`，核對 bootstrap 和獨立 queue。
