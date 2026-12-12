# 系統架構與程式入口

| 模組 | 輸入與輸出 | 主要程式 |
| --- | --- | --- |
| 搜尋 | 時間、地點、衣著轉為查詢條件及候選片段 | [條件解析](../../src/amidst/q1q5/nl_query_parse.py) · [候選檢索](../../src/amidst/q1q5/core_query.py) |
| 跨鏡追蹤 | 由候選框與幾何條件更新位置，決定顯示或等待 | [追蹤服務](../../src/amidst/q1q5/service_core_track.py) · [換鏡判定](../../src/amidst/q1q5/q5_controller.py) |
| 工作台 | 依請求回傳影像、軌跡與證據時間 | [HTTP 介面](../../src/amidst/q1q5/api.py) · [工作台](../../frontend/workbench-v2/) |
| 研究評估 | 對照固定輸出、來源及分母 | [實驗索引](../../report/README.md) · [核對步驟](../REPRODUCING.md) |

[架構限制](../../configs/architecture/)涵蓋來源檔案雜湊、推論匯入規則與資料格式登錄。[維護規則](../../CONTRIBUTING.md)說明實驗輸入、標準答案與推論端的分工。
