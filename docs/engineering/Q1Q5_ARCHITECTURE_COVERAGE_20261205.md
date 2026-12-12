# Amidst Q1–Q5 架構、部署與實驗覆蓋

2026-12-05 以 [#93](https://github.com/Polalalabear/amidst/issues/93)、GitHub main `ecf6caf1`（#908）及 #959 核對。8785 版本依[權威 pin 紀錄](../operations/DEMO_8785_PIN.md)與本機 pin 檔核驗。盤點時以 `lsof` 讀取監聽狀態，8785、8791 皆未見監聽。分支、pin、服務、來源資產、API 帳本均以既有紀錄核對。模型與逐題證據見[研究驗收總入口](../evaluation/Q1Q5_RESEARCH_ACCEPTANCE_20261205.md)。

## 版本與適用範圍

| 層級 | 現況 | 核對入口 |
| --- | --- | --- |
| 8785 已核定展示候選 | 預錄紅衣、規則預設，工作台使用既有帶來源綁定的凍結 8CAM bundle。核定的是候選與 gate 收據。8 台是 r004 查找 catalog 範圍，追蹤圖 7 台，ENTRY 在該圖只提供查找。 | [唯一 pin 與 gate 流程](../operations/DEMO_8785_PIN.md) · [產品規格 §5.1](../specs/Q1Q5_PRODUCT_SPEC.md#51-line-1第一版-r004-baseline) |
| main 已合併產品路徑 | `serve_demo_integration.py` 與 `workbench-v2`；8791 為獨立 process、port、LIVE frontend。錄影投影 gate 會重用 LIVE 的 `Projector`，兩路可共用 Q3／Agent／ApiGuard 模組，部署邊界仍以各自入口為準。 | [錄影服務](../../scripts/serve_demo_integration.py) · [錄影追蹤](../../src/amidst/q1q5/service_core_track.py) · [LIVE 服務](../../src/amidst/live_mode/server.py) |
| main 已合併研究程式 | N1 世界平面信念更新、N3 非同步雲端證據重播、N3-L 本機暫時 LR、N6 外觀資料均有離線入口。在兩路服務主入口核對不到 N1／N3-L 接線。 | [N1](../../scripts/evaluation/tracker_n1.py) · [N3](../../scripts/evaluation/tracker_n3.py) · [N3-L](../../scripts/evaluation/tracker_n3_reid.py) · [N6](../../scripts/evaluation/tracker_n6_scores.py) |
| 離線原型 | #929 DT、#930 平滑、#932 Tracklet 去重、#940 Integrated v2、#951 真實 OpenAI 全量與 #957 固定排程 2×2 都有各自的研究交付與證據邊界。#931 是新的顏色規格模組和單元測試。 | [#929](https://github.com/Polalalabear/amidst/pull/929) · [#930](https://github.com/Polalalabear/amidst/pull/930) · [#931](https://github.com/Polalalabear/amidst/pull/931) · [#932](https://github.com/Polalalabear/amidst/pull/932) · [#940](https://github.com/Polalalabear/amidst/pull/940) · [#951](https://github.com/Polalalabear/amidst/pull/951) · [#957](https://github.com/Polalalabear/amidst/pull/957) |
| 設計 | D456 世界座標聯合信念、可視性與負證據；靜態幾何只作軟先驗。錄影可並列「當下所知」與「事後最佳」，LIVE 只用因果濾波。 | [追蹤架構 §6、§11](../specs/TRACKING_ARCHITECTURE.md) · [實作重用盤點](../evaluation/TRACKING_ARCHITECTURE_REUSE_MAP_20261130.md) · [D515 提案 #921](https://github.com/Polalalabear/amidst/pull/921) |

## 資料流

```mermaid
flowchart TD
    subgraph rec["8785 預錄工作台"]
        F["來源綁定的媒體與既有偵測索引"] --> S["Run／source clock／catalog／graph pins"]
        U["Spotlight 或標籤查詢"] --> Q3["Q3 解析與明確時間／條件驗證"]
        S --> Q3
        Q3 --> Q1["Q1 條件檢索，回傳鏡頭與來源時段"]
        Q3 --> Q2["Q2 種子候選、使用者選框與起追"]
        Q1 --> W["同步播放、觀測框與審核紀錄"]
        S --> Q2
        Q2 --> R["本地連結、Q4 證據與 Q5 切鏡"]
        R --> W
    end
    subgraph live["8791 LIVE 模擬"]
        L["B 系統端影格、鏡頭 ID、capture tick"] --> D["RT-DETR、HSV 與校準投影"]
        D --> T["選目標、Tracker、CameraScheduler"]
        T --> O["當下畫面與事件"]
    end
    subgraph agent["選用 Agent"]
        C["合法觀測／合成畫面、場景圖與校準"] --> G["ApiGuard 與結構化回覆驗證"]
        G --> X["可採用的結果或規則退路"]
    end
    R -. "opt-in" .-> C
    T -. "opt-in" .-> C
    X -.-> R
    X -.-> T
    subgraph offline["離線研究與獨立評分"]
        P["凍結偵測、B1、模型快取或本機分數"] --> N["N1／N3-L、可選 DT、因果重播"]
        N --> B["凍結當時輸出、來源時鐘、雜湊"]
        H["獨立 GT／事件窗"] --> E["離線評分器"]
        B --> E
    end
    W -. "可匯出凍結結果" .-> E
```

實線為各層已核對的資料路徑，虛線為選用介面或離線評分交接。錄影的 Q2 預設 replay 和有色彩、區域、非零起點的動態種子使用不同路徑。Q4 在 controller 中是證據讀取口，W1 用該證據判法建立離線規則對照。研究 N3-L 則在收到答案後更新保留窗內的信念，當時已發布的列仍可回查。三者需各自保留版本、採用時點和證據來源。 [Demo 路由](../../scripts/serve_demo_integration.py) · [API 路由](../../src/amidst/q1q5/api.py) · [Q4](../../src/amidst/q1q5/q4_evidence.py) · [Q5](../../src/amidst/q1q5/q5_controller.py)

## 落差與最小驗收

「最小驗收」是可單獨核對的下一步。牽涉正式場景、換 pin、啟動 LIVE 或付費的工作仍依各原有核准與 checkpoint。

| 項目 | 已實作、已驗證的範圍 | 仍缺的最小驗收 | 來源 |
| --- | --- | --- | --- |
| Q1 條件找鏡頭 | A4-1 的舊規則 API 4/4 已執行題符合凍結索引時段。8785 已有新版 Q3 到查找及按來源播放的 UI 收據。 | 同一核定候選跑新版查找閉集的正反例。每題帶 index、時間窗、鏡頭、候選縮減與漏查分母，保留 `PARTIAL` 或缺索引狀態。#955 收查找效益。 | [#720 功能驗收](../evaluation/Q1Q3_FUNCTIONAL_20_20261124.md) · [#828](https://github.com/Polalalabear/amidst/pull/828) · [#955](https://github.com/Polalalabear/amidst/issues/955) |
| Q2 找人與續追 | 規則 API 3/3 已執行種子題符合凍結候選集合。工作台可用種子框、來源時段與鏡頭連續播放。 | 在 A4-1／B4-1 分開收「種子選擇、目標在場、失聯、重新取得、回查」。兩個同色候選與無候選都要有對照，身分維持 `UNCONFIRMED`。 | [#720](https://github.com/Polalalabear/amidst/pull/720) · [core track](../../src/amidst/q1q5/service_core_track.py) · [#826](https://github.com/Polalalabear/amidst/pull/826) |
| Q3 理解語意 | 歷史 `q3_parse` 為 14/20 精確狀態符合原預期。Spotlight `nl_query_parse` 走選定錄影片的 clock，執行前驗證封閉 vocab、時間範圍及明確 tag。 | 先依 run 更新預期表，再針對新版 Spotlight 重跑可執行／澄清／拒絕與絕對時鐘；將模型候選另列。 | [既有 20 題](../evaluation/Q1Q3_FUNCTIONAL_20_20261124.md) · [新版契約](../contracts/NL_QUERY_PARSE_V1.md) · [#770](https://github.com/Polalalabear/amidst/issues/770) |
| Q4 單格是否可見 | 主路徑讀取辨識框與顏色證據。W1 在 A4/B4 分層 422 格實測，Agent 可在部分遮擋、遠小框補漏，邊界誤報及自畫框 IoU 仍有限。 | 另凍結新場景的可見、盲區、邊緣與小框；逐層列 coverage、precision、recall、IoU 及棄權，保留 `MISSING`／`UNKNOWN`。 | [Q4 程式](../../src/amidst/q1q5/q4_evidence.py) · [W1](../evaluation/W1_FRAME_EVAL_20261120.md) |
| Q5 切鏡／重新取得 | 8785 的實際室內候選受投影 gate，#826 保留 A4 缺口及 B4 重鎖。#958 已把 E3/E6 的 32 個換鏡與 53 個重取得分母分開。 | 以正式 r004 A4-1／B4-1 的來源錨點按 D79 半開窗評分。SWITCH 窗須恰好一次已執行的切鏡，鏡頭及進入時刻須合規。RETURN_TO_ORIGIN 窗須恰好一次獲接受且已執行的 RETURN，正式 A4-1／B4-1 無此事件。NO_SWITCH 須為 COMPLETE、至少一筆決策的 `source_time_us` ≥ 窗終點，且窗內零 SWITCH，可有 RETURN。未覆蓋記為 `COVERAGE_MISSING` 並排除於分母。劇本範圍為 SWITCH 計畫空檔 ≤5.2 s、RETURN 計畫暫失 <1.8 s（D94 的 Line 2 STANDARD RETURN 另限 ≤1.6 s）。另報錯鏡、多切與重新取得延遲。 | [#826](https://github.com/Polalalabear/amidst/pull/826) · [D79](../evaluation/Q5_DECISION_WINDOW_D79.md) · [#958](https://github.com/Polalalabear/amidst/pull/958) |
| 規則、Agent 與退路 | 錄影的規則預設、受防護的 Agent 有 opt-in 入口，錯誤、逾時或無法採用會記 `decision_source`／`fallback_reason`。LIVE starter 預設 advisor off；伺服器有 opt-in 接線。 | 各核對實際入口的 ON/OFF、timeout、拒絕、非法選擇、缺 scene context、fallback 與帳本結算。Q1／Q2 查找路徑的同條件 H6 Agent 端到端驗收仍待補。 | [Agent](../../src/amidst/q1q5/agent_service.py) · [錄影追蹤掛接](../../src/amidst/q1q5/service_agent_track.py) · [LIVE 啟動器](../../launchers/start_live_mode.command) · [#675](https://github.com/Polalalabear/amidst/issues/675) |
| 世界座標、DT、校準 | 錄影與 LIVE 用獨立標定投影框底。投影不足可留 GAP；N1 在世界平面做聯合指派；#929 的 DT 是有向圖和步速加權。靜態幾何、牆面和相機匹配另有來源 gate。 | 在同一凍結詢問與同等候選下，分離 graph、速度及 calibrated visibility。先驗噪聲與跨平台誤差各自量測；真實可通行性維持 `UNKNOWN`。 | [投影](../../src/amidst/q1q5/camera_projection.py) · [場景上下文](../../src/amidst/q1q5/scene_context.py) · [F2 來源 gate](../evaluation/F2_WALL_GATE_20261122.json) · [#795](https://github.com/Polalalabear/amidst/issues/795) · [#929](https://github.com/Polalalabear/amidst/pull/929) |
| 本機 Re-ID 與晚到 LR | N6 凍結 OSNet-AIN，N3-L 先用本機暫時證據，再在段內回放時覆寫同鍵 LR。#917 已分解覆寫，#957 固定候選與到達時間。 | 比對已留一家族的分數校準、含無答案的覆蓋率、實際牆鐘時間、證據過期與同一持續段複問。新場景保持未調參，#897 先找回凍結預登後再跑。 | [N3-L](../../scripts/evaluation/tracker_n3_reid.py) · [#897](https://github.com/Polalalabear/amidst/issues/897) · [#917](https://github.com/Polalalabear/amidst/pull/917) · [#957](https://github.com/Polalalabear/amidst/pull/957) |
| 時鐘與回查 | 8785 有 source clock／wall clock 綁定，Spotlight 事件解析按同一 run；畫面框受 session、觀測 ID 與索引 SHA 綁定。LIVE 的 capture tick 與 API 牆鐘分開；研究 replay 識別證據、到達、採用三個時點。 | 驗證每個換鏡與缺口能回到對應 `frame_ref`，列 source time 與 answer latency 的分母。#919 的時間軸修復另有候選；錄影並列因果／固定延遲／全段結果的 UI 尚無部署收據。 | [ClockMapping](../../src/amidst/q1q5/clock_mapping.py) · [媒體與匯出](../../src/amidst/q1q5/api.py) · [#828](https://github.com/Polalalabear/amidst/pull/828) · [#919](https://github.com/Polalalabear/amidst/pull/919) · [#930](https://github.com/Polalalabear/amidst/pull/930) |
| GT 隔離與 ApiGuard | 請求使用白名單、合法來源及 `gt_read=false`；GT 由獨立 scorer 在輸出凍結後打開。G7 已把付費路徑納入 ApiGuard；報價、配額與實際記帳分列。 | 新增推論模組先驗證輸入欄位和 hash；同一 trace 要能核對規則、回覆非採用與付費狀態，拒絕的原因留紀錄。成本以各 run 帳本口徑解讀。 | [開發規則](../specs/DEVELOPMENT_RULES.md) · [GT 輸入邊界](../../src/amidst/q1q5/api.py#L67) · [G7](../operations/PAID_API_G7_20261120.md) · [ApiGuard](../../src/amidst/q1q5/api_budget.py) |
| LIVE 與外推 | 8791 可接模擬來源並以追蹤、顏色與 scheduler 運作。#808 自適應重播未重現原 ENTRY 失聯；#809 實機 A/B 為 `PARTIAL`（MISPICK）。#931 新顏色模組與主服務接線是兩個階段。 | 先取得 #589／#676 的原事件與時間線，核對 #566 A/B 再決定實機重驗。新場景先封存無 GT 推論輸入與獨立標準，目前以原有核准範圍安排。 | [#589](https://github.com/Polalalabear/amidst/issues/589) · [#676](https://github.com/Polalalabear/amidst/issues/676) · [#566](https://github.com/Polalalabear/amidst/issues/566) · [#808](https://github.com/Polalalabear/amidst/pull/808) · [#809](https://github.com/Polalalabear/amidst/pull/809) · [#931](https://github.com/Polalalabear/amidst/pull/931) |
