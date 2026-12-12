# 研究與評估紀錄

這裡放所有研究與評估的原始紀錄：預登、執行紀錄、結果與診斷。整理後的結論在 [實驗資料包](../../report/data/README.md)（E 系列）與 [追蹤報告](../../report/tracker/README.md)（N 系列）；本資料夾是那些數字的來源。放置規則見 [文件新增與修改處理清單](../index/DOC_PLACEMENT_RULES.md)。

## Q1–Q5 驗收與評估

- [Q5 決策窗 D79](Q5_DECISION_WINDOW_D79.md)、[Q5 換鏡評估 v1](Q5_SWITCH_EVAL_V1.md)、[一致性工具](Q1Q5_CONFORMANCE_KIT.md)
- [r004 A4/B4 劇本卡](R004_A4B4_SCENARIO_CARDS_V1.md)、[場景 2D 幾何](R004_SCENE_GEOMETRY_2D_V1.json)、[F2 牆面收據](F2_WALL_GATE_20261122.json)
- Q1–Q3：[功能 20 題](Q1Q3_FUNCTIONAL_20_20261124.md)、[出題指南](Q1Q3_QUESTION_AUTHORING_GUIDE.md)、[查找效率](Q1Q3_SEARCH_EFFICIENCY_20261205.md)、[Spotlight 回歸](Q1Q3_SPOTLIGHT_REGRESSION_20261205.md)、[Q3 最小版審查](Q3_MINIMUM_V1_REVIEW.md)
- [B1 與 Q1–Q5 基線](BASELINE_AND_Q1Q5_20261205.md)、[模型與驗收證據](Q1Q5_MODEL_AND_ACCEPTANCE_EVIDENCE_20261205.md)、[研究驗收](Q1Q5_RESEARCH_ACCEPTANCE_20261205.md)、[展示驗收](demo-acceptance/README.md)

## Agent 與規則（E、W 系列）

主題入口：[Agent 與規則](agent-versus-rules/README.md)、[假設 H1–H6](AGENT_VS_RULE_HYPOTHESES_20261120.md)。

- W1：[預登](W1_FRAME_EVAL_PREREG_20261120.md)、[結果](W1_FRAME_EVAL_20261120.md)
- E3：[預登](E3_PREREGISTRATION_20261122.md)、[重現輸入](E3_REAPPEARANCES_INPUTS_20261122.json)、[語料](e3-corpus/README.md)、[F4 試跑清單](F4_RERUN_LIST_665_20261122.json)；正式報告、輸入與正式重跑清單是凍結文件，在 [`docs/operations/F4_E3_REPORT_658.md`](../operations/F4_E3_REPORT_658.md)、[`docs/operations/E3_INPUTS_20261122.json`](../operations/E3_INPUTS_20261122.json)、[`docs/operations/F4_RERUN_LIST_FORMAL_20261122.json`](../operations/F4_RERUN_LIST_FORMAL_20261122.json)
- E5：[預登](E5_PREREGISTRATION_20261123.md)；正式報告（凍結）在 [`docs/operations/E5_REPORT_20261123.md`](../operations/E5_REPORT_20261123.md)
- E6：[預登](E6_PREREGISTRATION_DRAFT.md)、[R-N 凍結](E6_RN_FROZEN_20261124.md)、[執行紀錄](E6_EXECUTION_RECORD_V1.md)；執行收據在 [`docs/operations/EXP_RUN_732_20261127.md`](../operations/EXP_RUN_732_20261127.md)
- E7：[Laya 分析](E7_LAYA_ANALYSIS_20261128.md)
- E8：[設計](E8_DESIGN_V1.md)、[視覺輪巡](e8-visual-patrol/README.md)；Colab r1 分析（凍結）與它引用的重現、r1 獨立複核在 [`docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md`](../operations/E8_COLAB_R1_ANALYSIS_20261128.md)、[`docs/operations/E8_REPRO_20261128.md`](../operations/E8_REPRO_20261128.md)、[`docs/operations/E8_R1_INDEPENDENT_20261129.md`](../operations/E8_R1_INDEPENDENT_20261129.md)

## 追蹤器（N 系列與 TRACKER）

設計見 [追蹤架構](../specs/TRACKING_ARCHITECTURE.md)、[重用對照](TRACKING_ARCHITECTURE_REUSE_MAP_20261130.md) 與 [重設計與 LIVE 盤點草案](TRACKER_REDESIGN_AND_LIVE_AUDIT_20261205.md)，總整理見 [追蹤報告](../../report/tracker/README.md)。

- 重設計與 N 系列：[重設計](TRACKER_FIRST_REDESIGN_20261130.md)、[N1](TRACKER_N1_20261130.md)、[N3](TRACKER_N3_20261201.md)、[N3 重識別](TRACKER_N3_REID_20261201.md)、[N3 τ 掃描](TRACKER_N3_TAU_SWEEP_20261201.md)、[N5 雲端](TRACKER_N5_CLOUD_20261201.md)、[N6／N5](TRACKER_N6_N5_20261130.md)、[N6 S3 矩陣](TRACKER_N6_S3_MATRIX_20261205.md)
- 失聯與續接：[失聯分解](TRACKER_LOST_DECOMP_MULTICAM_20261201.md)、[P1P3 預登](TRACKER_P1P3_20261201.md)、[P1P3 結果](TRACKER_P1P3_RESULTS_20261201.md)、[P2 延續](TRACKER_P2_CONTINUATION_20261201.md)、[證據通道掃描](TRACKER_EVIDENCE_CHANNEL_SWEEP_20261202.md)
- 模型與先驗：[OpenAI 全量實答](OPENAI_FULL_950.md)、[校準開源看圖模型](TRACKER_CALIBRATED_OPEN_VLM_20261205.md)、[Qwen2.5-VL](TRACKER_CALIBRATED_OPEN_VLM_QWEN25VL_20261205.md)、[低延遲看圖](TRACKER_PROPB_LOWLAT_VLM_20261205.md)、[Agent×DT 消融](TRACKER_AGENT_DT_FACTORIAL_20261205.md)、[Vega-U 與 DT 診斷](TRACKER_VEGA_DT_DIAGNOSIS_20261205.md)、[DT 軟先驗](TRACKER_DT_SOFTPRIOR_PILOT_20261205.md)、[A–E 消融](TRACKER_ABLATION_AE_20261205.md)
- 穩健性與延遲：[留一家族](TRACKER_ROBUSTNESS_LOFO_20261205.md)、[重識別延遲帕累托](TRACKER_PARETO_REID_LAT_20261205.md)、[離線平滑](TRACKER_OFFLINE_SMOOTHING_20261205.md)、[片段原型](TRACKER_TRACKLET_PROTOTYPE_20261205.md)
- Q5 與顯示：[決策診斷](TRACKER_DECISION_DIAGNOSIS_989.md)、[換鏡事件稽核](TRACKER_Q5_EVENT_AUDIT_20261205.md)、[種子與 OpenAI](TRACKER_Q5_SEED_AND_OPENAI_20261205.md)、[顯示確認](TRACKER_Q5_DISPLAY_CONFIRMATION_20261205.md)、[保守顯示結果](TRACKER_CONSERVATIVE_DISPLAY_969_RESULTS.md)；保守顯示預登（凍結）與覆蓋上限在 [`docs/operations/TRACKER_CONSERVATIVE_DISPLAY_969_PREREG.md`](../operations/TRACKER_CONSERVATIVE_DISPLAY_969_PREREG.md)、[`docs/operations/TRACKER_COVERAGE_CEILING_20261205.md`](../operations/TRACKER_COVERAGE_CEILING_20261205.md)
- 數據資料夾：[證據通道掃描](tracker_evidence_channel_sweep_20261202/PREREG_FROZEN.md)、[P1P3](tracker_p1p3_20261201/)

## 不在這裡的研究文件

標為凍結的文件，以及凍結文件引用的文件，依 [處理清單 §4](../index/DOC_PLACEMENT_RULES.md#4-凍結文件) 留在原路徑。OpenAI 全量實答在 [`docs/evaluation/OPENAI_FULL_950.md`](OPENAI_FULL_950.md)；即時模式驗證在 [`docs/live-mode/`](../live-mode/README.md)。
