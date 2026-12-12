# 系統架構與資料流

```mermaid
flowchart TD
    A["Blender · 場景、角色與相機"] --> B["Three.js 與 WebGL · 八視角影像"]
    B --> C["錄製資料與來源時鐘"]
    C --> D["RT-DETR · 偵測人物框"]
    K["相機校準與鏡頭關係圖"] --> E["偵測索引 · 衣著特徵與地面位置"]
    D --> E
    E --> F["查詢與候選檢索"]
    E --> G["追蹤服務與換鏡控制器"]
    F -->|人物起點| G
    H["規則 Baseline 或選配 Agent"] --> G
    F --> I["HTTP 介面"]
    G --> I
    I --> J["工作台 · 影像、俯視圖與時間軸"]
    C -->|原畫面| J
```

- **場景與觀測**　以 Blender 製作場景與角色，匯出[模型與相機參數](../../scripts/export_n6_live_assets.py)。[Three.js](../../frontend/live-mode/src/setup.mjs) 透過 WebGL [擷取各視角影像](../../frontend/live-mode/src/capture.mjs)。[偵測索引](../../src/amidst/q1q5/detection_index.py)擷取上半身衣著顏色，依相機校準投影至共同地面座標。
- **搜尋與追蹤**　[查詢解析](../../src/amidst/q1q5/nl_query_parse.py)與[候選檢索](../../src/amidst/q1q5/core_query.py)提供起點。[追蹤服務](../../src/amidst/q1q5/service_core_track.py)結合[鏡頭圖](../../configs/q1q5/graphs/r004/)與[換鏡控制器](../../src/amidst/q1q5/q5_controller.py)接續追蹤。預錄展示預設使用 Baseline。選配 Agent 在授權後啟用，逾時或回答無效時沿用規則結果。
- **回查**　[HTTP 介面](../../src/amidst/q1q5/api.py)把鏡頭、人物框與來源時碼交給[工作台](../../frontend/workbench-v2/)。[時鐘對照](../../src/amidst/q1q5/clock_mapping.py)保留查詢時間和影片時間的關係。

## 查詢與換鏡流程

```mermaid
flowchart TD
    A["輸入文字與確認條件 · Q3"] --> B["篩選鏡頭與候選片段 · Q1"]
    B --> C["選取人物框 · Q2"]
    C --> D["下一格是否觀測到目標 · Q4"]
    D -->|可見| E["維持鏡頭或切換至接續視角 · Q5"]
    D -->|證據不足| F["記錄失聯或未知狀態"]
    E --> G["更新時間軸與來源時碼"]
    F --> G
    G -->|繼續追蹤| D
    G -->|回查| H["開啟原鏡頭與影格"]
```

工作台把已觀測位置與推測路徑分開顯示。人物關聯維持「身分未確認」。缺少影像時可從時間軸辨識資料空檔。

## 決策邊界

人物搜尋先鎖定查詢時段與起始鏡頭。跨鏡追蹤以起始人物框、鏡頭關係與後續觀測為依據。相機沒有可用畫面時保留時間缺口，平台仍顯示人物身分未確認。評分標註在追蹤軌跡固定後才進入評分器。

| 執行路徑 | 判斷來源 | 時間處理 |
| --- | --- | --- |
| 預錄工作台的 Baseline | 規則、顏色、拓撲與位置 | 逐格追蹤，保留交接事件 |
| 選用 Agent | 人物追蹤與換鏡共用候選證據，分開決策 | 授權、回答格式及時限控制失敗時回到 Baseline |
| 研究追蹤器 | 本機外觀、時空先驗及選配模型證據 | 即時回溯與非即時停等分開評分 |

[程式與模組](../index/README.md) · [研究比較](../research/tracking/README.md) · [操作範例](../operations/workbench.md)
