# Amidst 研究與驗收總入口

2026-12-05 整合快照。從 [#93 任務板](https://github.com/Polalalabear/amidst/issues/93) 與 main `ecf6caf1`（#908）核對。研究、部署與正式驗收各有自己的證據。此處串接來源與目前的驗收缺口，後續狀態以各 issue、PR 與權威 pin 為準。

口試維護者請改用 [口試簡報手冊（v19）](https://github.com/Polalalabear/amidst/blob/2b9c94134edd00fcddd4fde8a26481d6162dbb33/docs/operations/ORAL_PRESENTATION.md) 與 [口試交接](https://github.com/Polalalabear/amidst/blob/2b9c94134edd00fcddd4fde8a26481d6162dbb33/docs/operations/ORAL_HANDOFF.md)（取代舊 12 分鐘逐頁修訂稿）。

接續修正、研究複核或正式驗收時，開啟 [Q1–Q5 驗收後續交接](Q1Q5_FOLLOW_UP.md)，按責任、前置決策與收據接工。 [12 月 6 日正式 8785 啟用與冒煙](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399)

## 12 月 5 日全日小結

台灣時間 **2026-12-05 00:00–23:24** 的 GitHub 可見活動共有 31 個 PR（30 個新開及既有 #906），全部以 `main` 為基底，截點皆開放。50 個有活動的 issue 中，45 個當日新開，既有的是 #93、#674、#884、#907、#909。`main` 當日零提交、零合併。這些是活動數，交付與驗收依下列各線的收據。#985 是截點後的彙整工作。 [工作板 #93](https://github.com/Polalalabear/amidst/issues/93) · [決策與工作紀錄 #674](https://github.com/Polalalabear/amidst/issues/674) · [彙整 #985](https://github.com/Polalalabear/amidst/issues/985)

| 工作線 | 當日成果與證據界線 | 活動 PR |
| --- | --- | --- |
| 研究（16） | 比較世界座標追蹤、外觀證據、固定輸出延遲、模型回答時序、DT 及換鏡。28 段全片 7,058 格中，可見 5,450 格、盲區 1,608 格。OpenAI 與 Qwen T4 均有全量實答及離線回放。Qwen 校準＋DT 對 Baseline 的誤報差為 −19.96 個百分點，跟對與鎖定錯誤差的區間均含零。#940 的 79.03% 跟對／9.63% 鎖定錯誤來自歷史延遲縮放。160 對先導、E8 與同庫留家族各有分母。三秒研究窗的重取得與相符換鏡各報。未見合成場景、正式 D79 和 LIVE A/B 的驗收另有缺口。 | [#906](https://github.com/Polalalabear/amidst/pull/906) · [#914](https://github.com/Polalalabear/amidst/pull/914) · [#916](https://github.com/Polalalabear/amidst/pull/916) · [#917](https://github.com/Polalalabear/amidst/pull/917) · [#920](https://github.com/Polalalabear/amidst/pull/920) · [#929](https://github.com/Polalalabear/amidst/pull/929) · [#930](https://github.com/Polalalabear/amidst/pull/930) · [#932](https://github.com/Polalalabear/amidst/pull/932) · [#936](https://github.com/Polalalabear/amidst/pull/936) · [#937](https://github.com/Polalalabear/amidst/pull/937) · [#940](https://github.com/Polalalabear/amidst/pull/940) · [#946](https://github.com/Polalalabear/amidst/pull/946) · [#951](https://github.com/Polalalabear/amidst/pull/951) · [#956](https://github.com/Polalalabear/amidst/pull/956) · [#957](https://github.com/Polalalabear/amidst/pull/957) · [#958](https://github.com/Polalalabear/amidst/pull/958) |
| 口試與報告（6） | 保留 15 分鐘舊版來源，交 12 分鐘藍圖、逐頁對照、問答與兩張附錄圖，另彙整追蹤研究報告。正式上版、90 秒影片、試播和投影仍由簡報線驗收，海報本輪暫緩。 | [#915](https://github.com/Polalalabear/amidst/pull/915) · [#918](https://github.com/Polalalabear/amidst/pull/918) · [#923](https://github.com/Polalalabear/amidst/pull/923) · [#935](https://github.com/Polalalabear/amidst/pull/935) · [#938](https://github.com/Polalalabear/amidst/pull/938) · [#945](https://github.com/Polalalabear/amidst/pull/945) |
| 產品、LIVE 與 Demo（4） | #919 提交時間軸定位修正，#931 的 LIVE `target_color` 獨立模組 41 個聚焦案例通過，紅衣逐 tick 相同，8791 服務尚未接線。#961 交 Q1–Q3 離線題組、回放與部分時窗修正及人工計時工具。D522 已將 #963 與 #919 的受驗組合啟用於正式 8785。真人節時、首正順位及漏查待計時與盲標，真實場域本輪不做。 | [#919](https://github.com/Polalalabear/amidst/pull/919) · [#931](https://github.com/Polalalabear/amidst/pull/931) · [#961](https://github.com/Polalalabear/amidst/pull/961) · [#963](https://github.com/Polalalabear/amidst/pull/963) |
| 架構、盤點、文件與 CI（5） | 固定 main 盤點列齊 2,945 個路徑，查驗層級見既有 CSV。#974 交 CI 受測版本、E6／E8 離線診斷與 #984 文件摘要提示。#976 交產物隔離、Git 狀態探針和共同帳本回歸，原子保留設計待審。#983 交常設接工頁及 PR 模板。#977 仍有 13 項待複核，本輪零刪移。 | [#921](https://github.com/Polalalabear/amidst/pull/921) · [#944](https://github.com/Polalalabear/amidst/pull/944) · [#954](https://github.com/Polalalabear/amidst/pull/954) · [#974](https://github.com/Polalalabear/amidst/pull/974) · [#976](https://github.com/Polalalabear/amidst/pull/976) |

做簡報先使用[口試簡報手冊](https://github.com/Polalalabear/amidst/blob/2b9c94134edd00fcddd4fde8a26481d6162dbb33/docs/operations/ORAL_PRESENTATION.md)。驗收或維護從[盤點的未結案順序](https://github.com/Polalalabear/amidst/blob/2b9c94134edd00fcddd4fde8a26481d6162dbb33/docs/engineering/REPOSITORY_AUDIT_20261205.md#未結案項目的優先順序)查原 owner 與現有 PR。 [#983 接工與文件同步](https://github.com/Polalalabear/amidst/issues/983) · [#984 非阻斷提示](https://github.com/Polalalabear/amidst/issues/984) · [#977 清理複核](https://github.com/Polalalabear/amidst/issues/977)

[主線整合與工單結案順序](Q1Q5_FOLLOW_UP.md)另列。量測解碼、區域首播及 Q4 回件的合成案例見[盤點續記](https://github.com/Polalalabear/amidst/blob/2b9c94134edd00fcddd4fde8a26481d6162dbb33/docs/engineering/REPOSITORY_AUDIT_20261205.md)。三案均未重算下表研究結果。

研究三的四格共同使用 N3-L 和本機 Re-ID。口試時分開說明 Agent 與 DT，Qwen 的兩種配對區間見[口試交接](https://github.com/Polalalabear/amidst/blob/2b9c94134edd00fcddd4fde8a26481d6162dbb33/docs/operations/ORAL_HANDOFF.md)。評分輸入、分母及凍結結果未變。

## 六項驗收

| 要核對的項目 | 現有結果與入口 | 可證明到哪裡 |
| --- | --- | --- |
| 1. 架構版本 | [資料流圖與落差表](Q1Q5_ARCHITECTURE_COVERAGE_20261205.md) · [D522 權威 pin](https://github.com/Polalalabear/amidst/blob/b18bdc7b511ab5068385e91be1cbbbeabcc2713c/docs/operations/DEMO_8785_PIN.md#1-目前-pin) · [追蹤設計](../specs/TRACKING_ARCHITECTURE.md) | D522 已在正式 8785 啟用預錄規則 Baseline，並通過啟動後冒煙。8791 已有獨立 LIVE 實作，原實機 ENTRY/A-B 證據未通過全部關卡。N1、N3-L、DT、離線平滑依各自的程式與研究版本引用。 |
| 2. 原始 Q1–Q5 | [逐題證據](../evaluation/Q1Q5_MODEL_AND_ACCEPTANCE_EVIDENCE_20261205.md#原始-q1q5-功能證據) · [第一版驗收計畫](../agents/Q1Q5_BASELINE_ACCEPTANCE_PLAN.md) | 舊規則 API 的 Q1 4/4、Q2 種子 3/3 及 Q3 原預期 14/20 有獨立分母。Q4 的 W1 單格結果、#826／#828 的紅衣回查和 Q5 事件證據各自對應。新版端到端題組、操作效益和 D79 正式窗仍須補齊。 |
| 3. Agent × DT | [固定時序 2×2 #957](https://github.com/Polalalabear/amidst/pull/957) · [資料與圖](https://github.com/Polalalabear/amidst/tree/35fbc9169f83d3057f5eb3f720287d9cc6fa9373/report/tracker/data/agent-dt-factorial) | 固定追蹤器、OSNet-AIN、候選和 OpenAI N5 到達。τ＝0.2 雙開 76.44% 跟對／10.05% 鎖定錯誤，τ＝0.5 為 68.48%／7.06%。兩項指標的交互作用區間均涵蓋零。[#965](https://github.com/Polalalabear/amidst/blob/14d88b3b68d8f74e36eb168513e257f1fba20ebe/docs/operations/TRACKER_COVERAGE_CEILING_20261205.md) 另拆 #951 校準＋DT 的 1,277 個未跟對格，其中 917 格已有正確觀測。 |
| 4. 模型選擇 | [模型與同批比較](../evaluation/Q1Q5_MODEL_AND_ACCEPTANCE_EVIDENCE_20261205.md#模型輸入與時序) · [#951 真實 OpenAI](https://github.com/Polalalabear/amidst/pull/951) · [#956 Vega 退化](https://github.com/Polalalabear/amidst/pull/956) | 型號、硬體、題型、回覆覆蓋與延遲先對齊。單格、兩兩比對、巡檢和整段追蹤各有分母。工程上保持核定 Baseline，研究組須完成同條件對照與未見場景，既有 Qwen 歷史與新結果分開。 |
| 5. 換鏡與重新取得 | [#958 錨點評分](https://github.com/Polalalabear/amidst/pull/958) · [D79 決策窗](../evaluation/Q5_DECISION_WINDOW_D79.md) · [#826](https://github.com/Polalalabear/amidst/pull/826) | #958 的 32 個換鏡及 53 個重新取得屬 E3/E6 探索性觀察窗，包含正確鏡頭、相符切鏡、多切與重取得。[#966](https://github.com/Polalalabear/amidst/blob/f191d7351019f817ba0af2c96310dd83dcf781d4/docs/operations/TRACKER_Q5_SEED_AND_OPENAI_20261205.md) 的 OpenAI 校準＋DT 為 32/53 重取得與 8/32 相符換鏡，Baseline 為 24/53、11/32。 [#968](https://github.com/Polalalabear/amidst/blob/7eb45b37ffbfd1863a90b3ad7d12bff2a1f00e5b/docs/operations/TRACKER_Q5_DISPLAY_CONFIRMATION_20261205.md) 九個顯示確認組均未過五項事前判準。r004 正式 D79 與 LIVE A/B 各需收據。 |
| 6. 重現 | [重現次序](#重現次序) · [#954 索引](https://github.com/Polalalabear/amidst/pull/954) · [E8 獨立核對](../operations/E8_R1_INDEPENDENT_20261129.md) | 請求輸入、凍結回覆、時鐘、baseline 輸出、評分版與 manifest 各有來源。CI 的 clean-clone 重現與本機完整影像、活服務、模型再呼叫是不同驗收。D448 清理後的歷史缺檔按原頁紀錄查回。 |

**12 月 6 日追蹤診斷補充。** 固定 #951 的 OpenAI 校準＋DT 組中，#965 原有的 917 個「已有正確觀測但未跟對」格，依第一個可驗的決策差異分成顯示門檻 480、觀測排名 375、勝出觀測內選錯成員 62。#989 另把診斷的完整追溯檔 SHA 納入交接核對。原凍結結果、1,277 格分母及誤報分開引用，候選修法仍需獨立驗證。 [#989 診斷](https://github.com/Polalalabear/amidst/blob/dda3c8f328514338691aa59dd971dc8f92695975/docs/operations/TRACKER_DECISION_DIAGNOSIS_989.md) · [固定聚合收據](https://github.com/Polalalabear/amidst/blob/dda3c8f328514338691aa59dd971dc8f92695975/report/tracker/data/decision-diagnosis-989/summary.json)

## 本輪分支與入口

| 交付 | 入口 | 維護邊界 |
| --- | --- | --- |
| 研究整合線 | [Draft #944](https://github.com/Polalalabear/amidst/pull/944) · [#943](https://github.com/Polalalabear/amidst/issues/943) · [#949](https://github.com/Polalalabear/amidst/issues/949) · [#959](https://github.com/Polalalabear/amidst/issues/959) · [原 Baseline 對照筆記](../evaluation/BASELINE_AND_Q1Q5_20261205.md) | `codex/feat-research-baseline-943` 集中架構、原始驗收、跨模型解讀與研究缺口。不在各實驗 PR 重寫其資料。 |
| OpenAI 全量 | [Draft #951](https://github.com/Polalalabear/amidst/pull/951) · [#950](https://github.com/Polalalabear/amidst/issues/950) | 1,792 對真實回覆與實測時序，校準＋DT 於 τ＝0.2 的離線召回率 76.57%、鎖定錯誤率 11.28%。#940 另保留模擬情境。 |
| 共用索引 | [Draft #954](https://github.com/Polalalabear/amidst/pull/954) · [#953](https://github.com/Polalalabear/amidst/issues/953) | 任務板、研究入口及進度導覽批次維護。 |
| 已交實驗 | [Vega DT #956](https://github.com/Polalalabear/amidst/pull/956) · [Agent × DT #957](https://github.com/Polalalabear/amidst/pull/957) · [換鏡 #958](https://github.com/Polalalabear/amidst/pull/958) | 各自保存可追溯資料、腳本與收據，後續只在原線處理審查修正。 |
| 查找效率 | [#961 離線題組與計時工具](https://github.com/Polalalabear/amidst/pull/961) · [#955](https://github.com/Polalalabear/amidst/issues/955) | 同條件的 8 組離線查找皆為 PARTIAL。Q1 5 組合計 200.8／648.0 鏡頭秒，縮減 69.01%；Q2 3 組合計 99.8／320.0 鏡頭秒，縮減 68.81%。真人耗時、首個正確片段的順位及漏查率仍待量測。 |
| 預錄展示與獨立新場景 | [#998 正式啟用](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399) · [#960 隔離 gate](https://github.com/Polalalabear/amidst/issues/960#issuecomment-7452037396) · [#951 研究逐格輸出](https://github.com/Polalalabear/amidst/pull/951) · [#845 追蹤設計](https://github.com/Polalalabear/amidst/issues/845) · [#897 發問排程預登](https://github.com/Polalalabear/amidst/issues/897) | 12 月 6 日 D522 啟用後，正式 8785 的無頭瀏覽器套件 21/21（含 G1）。換版前的 24/24 正式 gate 及 18/18 附加檢查在隔離候選上執行。 #955 使用原固定候選。E6-S03 依 #951 讀取既有研究輸出，獨立新合成場景需先封存、再配對驗證。 |

[全專案程式、目錄與文件盤點](https://github.com/Polalalabear/amidst/blob/2b9c94134edd00fcddd4fde8a26481d6162dbb33/docs/engineering/REPOSITORY_AUDIT_20261205.md) 提供 #967 的工作分級、實作位置與驗證入口。

## 重現次序

1. 確定要重現的產品 pin、已合併主線或特定研究 head，跟著該版本的入口。8785 用 [pin 文件及 gate](https://github.com/Polalalabear/amidst/blob/main/docs/operations/DEMO_8785_PIN.md)，Q1–Q3 歷史測試用 [#720 的重製命令](../evaluation/Q1Q3_FUNCTIONAL_20_20261124.md#檢索結果獨立列分母)，逐格 W1 用 [W1 的重現節](../evaluation/W1_FRAME_EVAL_20261120.md#7-重現)。
2. 逐一核對 source/run/clock／SHA-256 與需要的 LOCAL 鍵。凍結輸出後才載入 GT。先過 Baseline 逐段門禁，再沿 [#957](https://github.com/Polalalabear/amidst/pull/957) 或 [#958](https://github.com/Polalalabear/amidst/pull/958) 的收據重評；E3 重建檔／E6 原檔依來源標示。
3. 研究報告優先回放已核對的答覆和到達時序；新的付費執行由其任務 dry-run、ApiGuard 與核准額處理。固定延遲、全段離線與 LIVE 因果輸出各自封存。 [G7](../operations/PAID_API_G7_20261120.md) · [錄影／即時設計](../specs/TRACKING_ARCHITECTURE.md#6-即時濾波與離線全局最佳化)
4. 把「核對了文件或收據」、「跑過 focused tests」、「跑過同版本端到端」和「新資料／實機驗收」寫在不同欄位。本次整合為來源與結果盤點；仍須人工審查 PR。 [#944](https://github.com/Polalalabear/amidst/pull/944)
