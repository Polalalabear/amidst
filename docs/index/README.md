# 專案導覽

[架構與資料流](../architecture/README.md) · [從查詢到換鏡](../operations/workbench.md) · [追蹤配置](../research/tracking/configuration.md)

## 從畫面到結果

| 要解決的問題 | 從哪裡讀起 | 主要程式 |
| --- | --- | --- |
| 如何建立可重播的畫面 | [數位孿生建置與校正](../deployment/digital-twin.md) | [場景重建](../../src/amidst/reconstruction/) · [幾何](../../src/amidst/geometry/) · [多視角輸出](../../scripts/render_q1q5_dynamic_rgb.py) |
| 如何按時間取回攝影機片段 | [片段與時間索引](../deployment/segments.md) | [儲存介面](../../src/amidst/storage/) · [媒體量測](../../scripts/media_bench/) · [人物偵測索引](../../src/amidst/q1q5/detection_index.py) |
| 如何用時間、地點、衣著查找 | [查詢與人物選取](../operations/workbench.md) | [自然語言解析](../../src/amidst/q1q5/nl_query_parse.py) · [候選檢索](../../src/amidst/q1q5/core_query.py) |
| 如何追蹤及決定何時換鏡 | [服務規格](../specs/Q1Q5_PRODUCT_SPEC.md) | [追蹤服務](../../src/amidst/q1q5/service_core_track.py) · [換鏡控制器](../../src/amidst/q1q5/q5_controller.py) |
| 如何顯示原始畫面和時間軸 | [預錄環境](../reproduction/full-guide.md#預錄展示) | [整合服務](../../scripts/serve_demo_integration.py) · [HTTP 介面](../../src/amidst/q1q5/api.py) · [工作台](../../frontend/workbench-v2/) |

## 選配 Agent

工作台預設使用 Baseline。[agents](../../src/amidst/q1q5/agents/) 按決策責任分成四個模組。兩種決策共用影像證據，分別保留自己的判斷時機與輸出格式。

| 模組 | 責任 |
| --- | --- |
| [person_tracking](../../src/amidst/q1q5/agents/person_tracking.py) | 根據參考人物與當格候選決定追蹤結果 |
| [camera_handoff](../../src/amidst/q1q5/agents/camera_handoff.py) | 選取交接鏡頭並保留決策紀錄 |
| [evidence](../../src/amidst/q1q5/agents/evidence.py) | 裁切、標註及比對候選影像 |
| [fallback](../../src/amidst/q1q5/agents/fallback.py) | 將服務異常分類，交由控制器回到規則路徑 |

## 實驗、模擬與驗證

| 目的 | 入口 |
| --- | --- |
| 研究追蹤器 | [分流與時限](../research/tracking/README.md) · [本機追蹤](../../scripts/evaluation/tracker_n3_reid.py) · [模型校準與空間先驗](../../scripts/evaluation/tracker_calibrated_open_vlm.py) |
| 重算與比較 | [評分器](../../src/amidst/evaluation/e3_scoring.py) · [報告表格](../../report/README.md) · [離線工具](../reproduction/README.md) |
| 模擬部署 | [異常與回復](../deployment/field-simulation.md) · [100 路校園案例](../deployment/campus-sizing.md) · [模擬程式](../../scripts/simulation/) · [邊界測試](../../tests/simulation/) |
| 維護 | [架構限制](../../configs/architecture/) · [共用額度預留設計](../engineering/api-budget-reservations.md) · [開發規則](../../CONTRIBUTING.md) |
