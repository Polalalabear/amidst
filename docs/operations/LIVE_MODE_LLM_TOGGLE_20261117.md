# 8791 LIVE LLM 開關（D242）

1. LIVE 預設 `--advisor off`；8791 展示與 Agent 的預設啟動延後。
2. 有效開關同時檢查 advisor 是否允許、provider、key 與 ApiGuard 授權。
3. 切換失敗或來源不可用時維持規則。從 `GET /config` 檢查有效 `advisor`，以及 `llm_switch.requested`、`effective`、`available`、`reason_code`、`reason_text`、`provider`、`model`。
