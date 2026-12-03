# Agent 接線與付費傳輸稽核

1. 8785 預設規則；Agent 需顯式開啟，缺有效配置時仍走規則。 [預錄啟動](../operations/RECORDED_AGENT_OPENAI.md)
2. Q5 追蹤決策走 `agent_service.py` 與 gateway；Q3 的 Spotlight 文字解析走 `nl_query_parse.py`，前者送決策上下文，後者解析使用者文字。
3. #643 用離線傳輸攔截共擷取 8 筆 payload；禁用欄位命中 0，真實 API 呼叫 0。
4. #655 的 G7 修正（`4f665d55`）使 WP5 provider 執行器、顯示預測 adapter 的每次嘗試及重試皆經 ApiGuard，拒絕即停止該次傳輸。 [G7](../operations/PAID_API_G7_20261120.md)
5. D340 決策請求附帶來源綁定的場景上下文，已接通的看圖路徑可送合成影格；預錄 8785 在服務端綁定候選與來源，逾時或無合法回應時落回規則。Q3 文字解析與 Q4、LIVE 的支援範圍各依 [產品規格](../specs/Q1Q5_PRODUCT_SPEC.md)；GT 僅供評分，身分 `UNCONFIRMED`。
