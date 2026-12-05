# Amidst 研究與驗收總入口

2026-12-05 整合快照。從 [#93 任務板](https://github.com/Polalalabear/amidst/issues/93) 與 main `ecf6caf1`（#908）核對。研究、部署與正式驗收各有自己的證據。此處串接來源與目前的驗收缺口，後續狀態以各 issue、PR 與權威 pin 為準。

口試維護者可使用 [12 分鐘逐頁修訂稿](ORAL_DEFENSE_REVISION_20261205.md)，其中有 #918 原頁對照、可直接套用的正篇與附錄，以及 E7／E8、起追和凍結輸入上界的答覆。

接續修正、研究複核或正式驗收時，開啟 [Q1–Q5 驗收後續交接](Q1Q5_FOLLOW_UP.md)，按責任、前置決策與收據接工。

## 六項驗收

| 要核對的項目 | 現有結果與入口 | 可證明到哪裡 |
| --- | --- | --- |
| 1. 架構版本 | [資料流圖與落差表](Q1Q5_ARCHITECTURE_COVERAGE_20261205.md) · [8785 權威 pin](../operations/DEMO_8785_PIN.md) · [追蹤設計](../specs/TRACKING_ARCHITECTURE.md) | 8785 已核定的是預錄規則展示候選。8791 已有獨立 LIVE 實作，原實機 ENTRY/A-B 證據未通過全部關卡。N1、N3-L、DT、離線平滑依各自的程式與研究版本引用。 |
| 2. 原始 Q1–Q5 | [逐題證據](../evaluation/Q1Q5_MODEL_AND_ACCEPTANCE_EVIDENCE_20261205.md#原始-q1q5-功能證據) · [第一版驗收計畫](../agents/Q1Q5_BASELINE_ACCEPTANCE_PLAN.md) | 舊規則 API 的 Q1 4/4、Q2 種子 3/3 及 Q3 原預期 14/20 有獨立分母。Q4 的 W1 單格結果、#826／#828 的紅衣回查和 Q5 事件證據各自對應。新版端到端題組、操作效益和 D79 正式窗仍須補齊。 |
| 3. Agent × DT | [固定時序 2×2 #957](https://github.com/Polalalabear/amidst/pull/957) · [資料與圖](https://github.com/Polalalabear/amidst/tree/35fbc9169f83d3057f5eb3f720287d9cc6fa9373/report/tracker/data/agent-dt-factorial) | 固定追蹤器、OSNet-AIN、候選和 OpenAI N5 到達。τ＝0.2 雙開 76.44% 跟對／10.05% 全片錯鎖，τ＝0.5 為 68.48%／7.06%。兩項指標的交互作用區間均涵蓋零。[#965](https://github.com/Polalalabear/amidst/blob/14d88b3b68d8f74e36eb168513e257f1fba20ebe/docs/operations/TRACKER_COVERAGE_CEILING_20261205.md) 另拆 #951 校準＋DT 的 1,277 個未跟對格，其中 917 格已有正確觀測。 |
| 4. 模型選擇 | [模型與同批比較](../evaluation/Q1Q5_MODEL_AND_ACCEPTANCE_EVIDENCE_20261205.md#模型輸入與時序) · [#951 真實 OpenAI](https://github.com/Polalalabear/amidst/pull/951) · [#956 Vega 退化](https://github.com/Polalalabear/amidst/pull/956) | 型號、硬體、題型、回覆覆蓋與延遲先對齊。單格、兩兩比對、巡檢和整段追蹤各有分母。工程上保持核定 B1，研究組須完成同條件對照與未見場景，既有 Qwen 歷史與新結果分開。 |
| 5. 換鏡與重新取得 | [#958 錨點評分](https://github.com/Polalalabear/amidst/pull/958) · [D79 決策窗](../evaluation/Q5_DECISION_WINDOW_D79.md) · [#826](https://github.com/Polalalabear/amidst/pull/826) | #958 的 32 個換鏡及 53 個重新取得屬 E3/E6 探索性觀察窗，包含正確鏡頭、相符切鏡、多切與重取得。[#966](https://github.com/Polalalabear/amidst/blob/f191d7351019f817ba0af2c96310dd83dcf781d4/docs/operations/TRACKER_Q5_SEED_AND_OPENAI_20261205.md) 的 OpenAI 校準＋DT 為 32/53 重取得與 8/32 相符換鏡，B1 為 24/53、11/32。 [#968](https://github.com/Polalalabear/amidst/blob/7eb45b37ffbfd1863a90b3ad7d12bff2a1f00e5b/docs/operations/TRACKER_Q5_DISPLAY_CONFIRMATION_20261205.md) 九個顯示確認組均未過五項事前判準。r004 正式 D79 與 LIVE A/B 各需收據。 |
| 6. 重現 | [重現次序](#重現次序) · [#954 索引](https://github.com/Polalalabear/amidst/pull/954) · [E8 獨立核對](../operations/E8_R1_INDEPENDENT_20261129.md) | 請求輸入、凍結回覆、時鐘、baseline 輸出、評分版與 manifest 各有來源。CI 的 clean-clone 重現與本機完整影像、活服務、模型再呼叫是不同驗收。D448 清理後的歷史缺檔按原頁紀錄查回。 |

## 本輪分支與入口

| 交付 | 入口 | 維護邊界 |
| --- | --- | --- |
| 研究整合線 | [Draft #944](https://github.com/Polalalabear/amidst/pull/944) · [#943](https://github.com/Polalalabear/amidst/issues/943) · [#949](https://github.com/Polalalabear/amidst/issues/949) · [#959](https://github.com/Polalalabear/amidst/issues/959) · [原 B1 對照筆記](../evaluation/BASELINE_AND_Q1Q5_20261205.md) | `codex/feat-research-baseline-943` 集中架構、原始驗收、跨模型解讀與研究缺口。不在各實驗 PR 重寫其資料。 |
| OpenAI 全量 | [Draft #951](https://github.com/Polalalabear/amidst/pull/951) · [#950](https://github.com/Polalalabear/amidst/issues/950) | 1,792 對真實回覆與實測時序，校準＋DT 於 τ＝0.2 的離線跟對 76.57%、全片錯鎖 11.28%。#940 另保留模擬情境。 |
| 共用索引 | [Draft #954](https://github.com/Polalalabear/amidst/pull/954) · [#953](https://github.com/Polalalabear/amidst/issues/953) | 任務板、研究入口及進度導覽批次維護。 |
| 已交實驗 | [Vega DT #956](https://github.com/Polalalabear/amidst/pull/956) · [Agent × DT #957](https://github.com/Polalalabear/amidst/pull/957) · [換鏡 #958](https://github.com/Polalalabear/amidst/pull/958) | 各自保存可追溯資料、腳本與收據，後續只在原線處理審查修正。 |
| 查找效率 | [#961 離線題組與計時工具](https://github.com/Polalalabear/amidst/pull/961) · [#955](https://github.com/Polalalabear/amidst/issues/955) | 同條件的 8 組離線查找皆為 PARTIAL。Q1 5 組合計 200.8／648.0 鏡頭秒，縮減 69.01%；Q2 3 組合計 99.8／320.0 鏡頭秒，縮減 68.81%。真人耗時、首個正確片段的順位及漏查率仍待量測。 |
| 預錄展示候選與獨立新場景 | [#960 候選設計](https://github.com/Polalalabear/amidst/issues/960) · [#951 輸出](https://github.com/Polalalabear/amidst/pull/951) · [#845 追蹤設計](https://github.com/Polalalabear/amidst/issues/845) · [#897 發問排程預登](https://github.com/Polalalabear/amidst/issues/897) | #951 已提供 E6-S03 的研究逐格輸出，#960 的隔離候選端到端與正式 pin gate 待驗。獨立新場景需先封存、再配對驗證。 |

[全專案程式、目錄與文件盤點](REPOSITORY_AUDIT_20261205.md) 提供 #967 的工作分級、實作位置與驗證入口。

## 重現次序

1. 確定要重現的產品 pin、已合併主線或特定研究 head，跟著該版本的入口。8785 用 [pin 文件及 gate](../operations/DEMO_8785_PIN.md)，Q1–Q3 歷史測試用 [#720 的重製命令](../evaluation/Q1Q3_FUNCTIONAL_20_20261124.md#檢索結果獨立列分母)，逐格 W1 用 [W1 的重現節](../evaluation/W1_FRAME_EVAL_20261120.md#7-重現)。
2. 逐一核對 source/run/clock／SHA-256 與需要的 LOCAL 鍵。凍結輸出後才載入 GT。先過 B1 逐段門禁，再沿 [#957](https://github.com/Polalalabear/amidst/pull/957) 或 [#958](https://github.com/Polalalabear/amidst/pull/958) 的收據重評；E3 重建檔／E6 原檔依來源標示。
3. 研究報告優先回放已核對的答覆和到達時序；新的付費執行由其任務 dry-run、ApiGuard 與核准額處理。固定延遲、全段離線與 LIVE 因果輸出各自封存。 [G7](../operations/PAID_API_G7_20261120.md) · [錄影／即時設計](../specs/TRACKING_ARCHITECTURE.md#6-即時濾波與離線全局最佳化)
4. 把「核對了文件或收據」、「跑過 focused tests」、「跑過同版本端到端」和「新資料／實機驗收」寫在不同欄位。本次整合為來源與結果盤點；仍須人工審查 PR。 [#944](https://github.com/Polalalabear/amidst/pull/944)
