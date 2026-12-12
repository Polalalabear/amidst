# Q1–Q5 功能驗收與模型證據

[#949](https://github.com/Polalalabear/amidst/issues/949)、[#959](https://github.com/Polalalabear/amidst/issues/959)。與[研究驗收總入口](../engineering/Q1Q5_RESEARCH_ACCEPTANCE_20261205.md)及[架構落差](../engineering/Q1Q5_ARCHITECTURE_COVERAGE_20261205.md)配套。以下按任務和分母引用不同研究，百分比只在各表標示的比較條件下解讀。原始影像和模型逐次回答依各來源清單保留於 LOCAL。

## 原始 Q1–Q5 功能證據

| 問題 | 現有證據 | 分母與限制 | 來源 |
| --- | --- | --- | --- |
| Q1 依條件找鏡頭 | A4-1 規則 API 已執行題 4/4。200 ms 來源格的 TP＝192、FP/FN＝0。#828 有 Spotlight 依時鐘查找和點選播放。 | 20 題中共 7 題進入 Q1／Q2 檢索。Q1 四題仍是 `PARTIAL`。precision／recall 對的是凍結索引中的觀測時段，影像漏偵測不在其分母。 | [#720 二十題](Q1Q3_FUNCTIONAL_20_20261124.md) · [#828](https://github.com/Polalalabear/amidst/pull/828) |
| Q2 找影片中的人 | A4-1 已執行種子題 3/3，逐候選鍵集合相符。人／紅衣為 `CHOICE_REQUIRED`，藍衣為 `UNAVAILABLE`（預期 0 候選）。8785 有點框起追與回查。 | 3/3 是種子集合一致性。持續追蹤、同色混淆和身分是另項證據，身分維持 `UNCONFIRMED`。 | [#720](Q1Q3_FUNCTIONAL_20_20261124.md#檢索結果獨立列分母) · [紅衣回查收據](https://github.com/Polalalabear/amidst/blob/0685b8c68ca4c58bdd271abba6f9ab22b6dc8086/docs/operations/RED_B1_DEMO_20261129.md) |
| Q3 解析自然語言 | 規則 `q3_parse` 14/20 符合預先提交的精確狀態。原預期包含未登錄鏡頭、別名與拒絕狀態差異。#828 另測新版 Spotlight。 | 歷史 20 題的 A4-1 版本與新版 `nl_query_parse` 分開引用。20 題的 user-facing 端到端新版數字仍待同資料重驗。 | [#720](Q1Q3_FUNCTIONAL_20_20261124.md#解析結果) · [Spotlight 契約](../contracts/NL_QUERY_PARSE_V1.md) · [#828](https://github.com/Polalalabear/amidst/pull/828) |
| Q4 單格是否有目標 | W1 的 422 格分層樣本，原規則 F1 約 0.52；看圖可畫框的 terra K＝3 多數決 F1 0.957，precision 0.953、recall 0.960。 | 同兩個簡單事件、主結果為 K＝3 多數決。部分遮擋與遠小框改善；缺框層和部分邊緣誤報要按層看。選框命中與 IoU 不同。 | [W1 §3b](W1_FRAME_EVAL_20261120.md#3b-多數決版本主結果預先登記的做法) |
| Q5 切鏡、重新取得 | #826 凍結 8CAM 重播保留 A4 24.4 s 缺口與 B4 28.8 s W1→R101_IN。#958 歷史 N3-L 與 Baseline 先做同事件對照。#966 的 OpenAI 校準＋DT，τ＝0.2 對 Baseline，重取得 24/53→32/53，相符切鏡 11/32→8/32，窗內多切 6→25。#968 的九個顯示確認組均未同時達成事前五項判準。 | 個別證據可定位到來源時鐘。#958 的 3 s 觀察窗為探索性事件分數，D79 使用另一組核定 r004 逐事件窗。 | [#826](https://github.com/Polalalabear/amidst/pull/826) · [#958](https://github.com/Polalalabear/amidst/pull/958) · [#966](https://github.com/Polalalabear/amidst/blob/f191d7351019f817ba0af2c96310dd83dcf781d4/docs/operations/TRACKER_Q5_SEED_AND_OPENAI_20261205.md) · [#968](https://github.com/Polalalabear/amidst/blob/7eb45b37ffbfd1863a90b3ad7d12bff2a1f00e5b/docs/operations/TRACKER_Q5_DISPLAY_CONFIRMATION_20261205.md) · [D79](Q5_DECISION_WINDOW_D79.md) |

## 模型、輸入與時序

| 任務／條件 | 模型或對照 | 樣本、品質與涵蓋 | 延遲與費用口徑 | 來源 |
| --- | --- | --- | --- | --- |
| LIVE 歷史兩人裁決，看圖 | OpenAI `gpt-6.1-sol`、`gpt-6-astra`、`gpt-6.1-terra` | 各 36 題。sol／astra 各 33/36（91.7%），terra 29/36（80.6%）。 | Mac 呼叫 API，p50 約 2.9／2.9／2.4 s；每次約 USD 0.0023／0.0111／0.0013。 | [2026-11-16 裁決 §3](https://github.com/Polalalabear/amidst/blob/a488875436bfa1aeee38148e8ae778710c74aee6/docs/evaluation/LIVE_MODE_ADJUDICATION_20261116.md) |
| 同一歷史裁決，看圖／文字特徵 | Qwen2.5-VL 7B、Qwen3-VL 8B | NVIDIA L4／Ollama。看圖 21/36、20/36；文字特徵各 15/36。看圖同題的拼圖格式與 API 兩圖有差異。 | 看圖 p50 1.44／1.70 s，文字 0.54／0.70 s；無 API 帳單。 | [裁決 §3.2](https://github.com/Polalalabear/amidst/blob/a488875436bfa1aeee38148e8ae778710c74aee6/docs/evaluation/LIVE_MODE_ADJUDICATION_20261116.md#32-colab-本機視覺模型使用者在-colab-執行) |
| 同一歷史裁決，載入相容性 | Llama 3.2 Vision 11B | 36 題 × 看圖與文字兩條件全為 HTTP 500。覆蓋 0/72，正確率為 `UNKNOWN`。 | Ollama 0.40.16 無法載入 `mllama`；無可用推論延遲。 | [裁決 §3.2](https://github.com/Polalalabear/amidst/blob/a488875436bfa1aeee38148e8ae778710c74aee6/docs/evaluation/LIVE_MODE_ADJUDICATION_20261116.md) |
| r004 W1 逐格／W2 主動追蹤 | OpenAI terra；W1 另有 sol | W1 422 格。W2 A4／B4 兩段，統一評分的離線召回率為 A4 90.4%→96.0%、B4 88.9%→98.1%；按實測到達重播等同該試跑規則組。 | W1 呼叫 p50 2.6–3.0 s、歷史 USD 6.4；W2 p50 約 4.3 s、p95 約 6.2 s、歷史 USD 8.904。 | [W1](W1_FRAME_EVAL_20261120.md) · [W2](https://github.com/Polalalabear/amidst/blob/a488875436bfa1aeee38148e8ae778710c74aee6/docs/evaluation/W2_ACTIVE_AGENT_20261120.md) |
| E7 無狀態純文字逐 tick | Laya text／typed 與 Baseline | E3 16 段，模型沒有影格、目標條件與前一狀態，召回率 49.3%／54.1%，Baseline 75.9%。 | 約 0.04 s，無 API 帳單。 | [E7](E7_LAYA_ANALYSIS_20261128.md) |
| E8 r1 同級單點與追蹤 | Laya typed、歷史 Qwen 3B／7B、Baseline | D424 對 116 個抽樣答題點套用 8 個 `NO_SEED` 一律計錯的預登規則；主單點 Laya typed L1 與最近紅色對照同為 55/116。L1 閉迴路缺件，H2 未檢定。原凍結 L2 57/116 保留作歷史；28 段探索性回放另報 Baseline 75.34%、Laya L2 即採 53.89%、Qwen 3B L2 56.17%、7B L3 59.80%。 | Colab L4；Qwen 兩組的實測延遲閉迴路缺件。7B L0 只有 p0，L3F 因記憶體跳過。 | [E8 Colab 分析](../operations/E8_COLAB_R1_ANALYSIS_20261128.md) · [獨立核對](../operations/E8_R1_INDEPENDENT_20261129.md) |
| E8b 看圖巡檢 | OpenAI、歷史 Qwen 7B、Vega-U r2 | P1 OpenAI 102/119、Qwen 46/119。Vega-U r2 為多候選拼圖設定，3 段、129 次，至少 2 候選時全棄權。Laya 的純文字結果另見上列。 | 題型與成對 Re-ID 有別。D448 後原始 E8b 回覆本機缺件，保留釘選報告及帳本來源。 | [E8b 固定報告](https://github.com/Polalalabear/amidst/blob/df526abc53ac8e31802c910f0136837515de2262/docs/operations/E8B_VISPATROL_REPRO_20261129.md) · [#837](https://github.com/Polalalabear/amidst/pull/837) · [#812](https://github.com/Polalalabear/amidst/pull/812) |
| N5 成對 Re-ID，原始快取 | OpenAI terra high，每對交換兩次 | E 1,403、K 389 對，3,584 次合法。固定排程 #957 的 867/1,375 個合格鍵在段內有回覆，另有段末後與未命中。 | 原 API 單次 p50/p95 6.75／15.28 s，段內重播成對 p50/p95 7.2／16.6 s。歷史 ApiGuard 估計 USD 4.707397。 | [N5](TRACKER_N5_CLOUD_20261201.md) · [#957](https://github.com/Polalalabear/amidst/pull/957) |
| 160 對同題，Proposal B 低延遲 | OpenAI terra low，單次／原 N5 同 160 對 | low 160/160 有效，有答準確 82.80%，作答率 58.13%；原 high 分別 82.48%、85.62%。 | low p50/p95 2.05／3.30 s，原 high 為 7.11／16.91 s；每百對 USD 0.0569／0.2479。歷史帳本 USD 0.121145（180 筆，含前置檢查）。 | [#937](https://github.com/Polalalabear/amidst/pull/937) |
| 全量 E/K，Proposal B 真實回答 | OpenAI terra low，單次 | 1,792/1,792 有效，含 E 1,403 與 K 389，沿用 160 對、補問 1,632 對。有效含合法棄答；E 棄答 649/1,403，K 為 231/389。 | E p50/p95 2.095／3.227 s，K 2.080／3.072 s。全量有效答覆成本 USD 1.025589，本次新增帳本 USD 0.939650（含三筆送出前錯誤保守占額）。 | [#950](https://github.com/Polalalabear/amidst/issues/950) · [#951 固定報告](https://github.com/Polalalabear/amidst/blob/b740f506fb193aa53119eb19dd5daabb58f38652/docs/engineering/OPENAI_FULL_950.md) |
| 全量 E/K，自監督家族校準 | Vega-U 0.8B | E 1,403、K 389 對，N3-L 28 段回放。同批 τ＝0.2 校準組召回率 78.97%、鎖定錯誤率 12.64%；加 DT 為 74.24%、11.75%。 | E 配對回答 p50/p95 0.1399／0.16018 s（Colab Tesla T4），無 API 帳單。DT 的跟對變化 −4.73 pp，95% CI −7.96 至 −2.34 pp。 | [#946 固定資料](https://github.com/Polalalabear/amidst/blob/629533e14ea02f96d82ddfad4094d6a725020808/report/tracker/data/calibrated-open-vlm-vega-u/summary.json) · [#956 逐段診斷](https://github.com/Polalalabear/amidst/pull/956) |
| 全量 E/K，成對 Re-ID | Qwen2.5-VL 7B（Q4_K_M） | 同批 1,792 對有效回答，E 1,403、K 389；單對回答及延遲用於 Mac 的 28 段離線回放。 | Colab Tesla T4，E 回答 p50／p95 為 2.558／2.674 s。權重 digest、Ollama 版本及各次重啟環境未確認。 | [#946 Qwen 全量 JSON](https://github.com/Polalalabear/amidst/blob/142d060479552c60c29b5e8a0e2dc187a031b46a/report/tracker/data/calibrated-open-vlm-qwen25vl/summary.json) |
| 本機外觀特徵 | OSNet-AIN ONNX，N3-L 暫時 LR | 既有 N6 同批凍結分數，#916 帶回實測延遲，τ＝0.5 召回率 68.11%→65.78%。 | Mac M3 CPU 單執行緒。單候選 p50/p95 90.9／139.2 ms，三候選批次 238.8／330.8 ms。模型延遲與當下追蹤動作的到達時間分開記。 | [N3-L](TRACKER_N3_REID_20261201.md) · [#916](https://github.com/Polalalabear/amidst/pull/916) |

## 同批 28 段追蹤，供工程選組

下表的召回率以 5,450 個可見 tick 為分母，鎖定錯誤以 7,058 ticks 為分母，包含可見時錯人／錯鏡和誤報。研究名義同為 N3-L 時，問答覆蓋、LR 校準、到達時序、DT anchor、平滑和候選觸發仍可能不同。固定詢問下的因子結論採 #957。

| 組別 | 召回率／鎖定錯誤率 | 來源與解讀 |
| --- | --- | --- |
| Baseline／N1 | 75.34%／17.53%；42.20%／9.82% | Baseline 是展示使用的規則方向及研究對照；此表的 Baseline 數字來自 E3/E6 凍結研究重播。N1 為研究骨架主組。 [#957 結果](https://github.com/Polalalabear/amidst/blob/35fbc9169f83d3057f5eb3f720287d9cc6fa9373/report/tracker/data/agent-dt-factorial/summary.json) |
| OpenAI N5，高細節雙次／N3-L，τ＝0.2 | 76.86%／11.24% | 實測 OpenAI 快取按原時序重播，固定排程 #957 的 OpenAI 開、DT 關組。 [#957](https://github.com/Polalalabear/amidst/pull/957) |
| #937 Proposal B 混合重播，τ＝0.2 | 76.72%／10.29% | 160 對實測 LR 替換與其餘對的延遲縮放，錯鎖 145.2 s ÷ 1,411.6 s。 [#937](https://github.com/Polalalabear/amidst/pull/937) |
| #940 Integrated v2 online，τ＝0.2 | 79.03%／9.63% | N5 快取、0.2645× 延遲縮放和 DT；USD 0.74 是推估。與固定延遲平滑另列。 [#940](https://github.com/Polalalabear/amidst/pull/940) |
| #957 OpenAI＋DT 固定排程，τ＝0.2 | 76.44%／10.05% | 跟對與鎖定錯誤的交互作用區間均含零。隨信念重選詢問的 #929 屬另一估計。 [#957](https://github.com/Polalalabear/amidst/pull/957) |
| #951 OpenAI 全量實答，τ＝0.2 裸接／校準／校準＋DT | 73.58%／13.32%；76.06%／12.72%；76.57%／11.28% | 以逐對實測時間回放。校準及校準＋DT 通過研究 C1–C5。τ＝0.5 的三組分別為 62.83%／9.15%、66.64%／9.00%、68.77%／8.59%，均為 `PARTIAL`。 [#951 固定資料](https://github.com/Polalalabear/amidst/blob/b740f506fb193aa53119eb19dd5daabb58f38652/report/tracker/data/openai-full-950/summary.json) |
| Vega-U 0.8B，同批校準／校準＋DT，τ＝0.2 | 78.97%／12.64%；74.24%／11.75% | 兩組沿用同一批 Vega 實答。#951 的 OpenAI 與 Vega 共用追蹤器和 DT 實作。候選 LR、答覆到達時序與重新發問後信念及 DT anchor 的路徑是待驗機制；可固定候選並交叉互換 LR 與到達時序做受控重播。 [#946](https://github.com/Polalalabear/amidst/pull/946) · [#956](https://github.com/Polalalabear/amidst/pull/956) |
| Qwen2.5-VL 7B，τ＝0.2 | 原始 77.38%／13.50%，校準 74.99%／12.26%，校準＋DT 78.50%／9.51% | 校準＋DT 相對 Baseline 的跟對與鎖定錯誤率差值區間均含零。誤報以盲區時間為分母，較 Baseline 減少 19.96 個百分點（16 家族配對 95% CI −25.29 至 −3.77）。此結論限於同批回放。 [#946 Qwen 全量 JSON](https://github.com/Polalalabear/amidst/blob/142d060479552c60c29b5e8a0e2dc187a031b46a/report/tracker/data/calibrated-open-vlm-qwen25vl/summary.json) |

#951 用相同凍結 E/K、觀測、追蹤器與 DT 參數，兩模型各用自己的回覆及實測到達。τ＝0.2 校準＋DT 的 OpenAI 比 Vega 跟對多 2.33 pp（家族配對 95% CI −3.29 至 +9.82 pp），鎖定錯誤差 −0.47 pp（−8.95 至 +6.57 pp）。兩者的區間均涵蓋零。OpenAI 單次 E 集 AUC T/A 0.8610、T/B 0.8467，Vega 為 0.6739、0.7780；這是單對排序結果。 [#951 固定報告](https://github.com/Polalalabear/amidst/blob/b740f506fb193aa53119eb19dd5daabb58f38652/docs/engineering/OPENAI_FULL_950.md)

展示目前仍使用核定的 Baseline 規則。若要選下一輪研究組，先固定同一候選／裁切格式、Re-ID、回答掛接、DT anchor、門檻和統計分母，再在未參與調整的場景比較。沿用 #951 真實 OpenAI 和 #946 固定 Vega 回覆時，可以另外交換延遲分布為受控條件，同時保留各模型實測時序結果。Qwen 全量回放的資料與時序依 #946 固定提交解讀。 [展示 pin](../operations/DEMO_8785_PIN.md) · [#956 受控設計](https://github.com/Polalalabear/amidst/pull/956) · [#951 全量入口](https://github.com/Polalalabear/amidst/pull/951)
