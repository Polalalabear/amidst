# 程式碼 ↔ 文件對應表

- 建立：2026-11-19（D338，issue [#631](https://github.com/Polalalabear/amidst/issues/631)）。來源：[`SWEEP_D319_PASS1_20261119.md`](SWEEP_D319_PASS1_20261119.md)（D319 第一輪檢索，`main` `b98fac2a` 核對）＋本次以 `main` `be4c4262` 的 `ls`／`git ls-files` 補 LIVE、workbench-v2 與 Agent 開關。
- 用途：寫論文、研究紀錄或更新規格時，從模組找到對應的規格／契約／文件章節，或反過來。
- 規則照本資料夾 [README](README.md)：只記區段（模組、檔案、文件章節），不記行號。「文件」欄有多份時，第一份是主要依據。查不到的寫 `無文件`；沒查證的寫 `UNKNOWN（原因）`。
- 非現行模組（§3 其他套件、§4 D319 第一輪處理結果）已於 2026-11-27 搬到 [`CODE_DOC_MAP_INACTIVE.md`](CODE_DOC_MAP_INACTIVE.md)（D408）。
- **2026-11-30 以程式碼重查（`origin/main` `55c8b825`，#843、D448）**：執行入口（8785、8791、Agent gateway、評估、報告）從入口追到 import、讀檔、埠號，結果在 [DEMO_INDEX.md](DEMO_INDEX.md)（demo）與 §5（入口）、§6（評估與報告）；§1、§2 逐列以程式碼核對過的修正見各列。逐檔差異清單 [CODE_DOC_MAP_DELTA_20261124.md](CODE_DOC_MAP_DELTA_20261124.md) 的 UNKNOWN 列已併入本表（見 §2 末），原檔保留為歷史。
- 2026-11-30 同日補列（#854，`origin/main` `4e8be7fe`）：§1 加追蹤架構一列、§6 加第 0 階段兩支腳本一列、§6 的 D448 清單補 E8／E8b。其他列沒有重查。
- 這是索引，不是規範；與規格或契約不一致時以規格、契約為準。

## 1. 主規格章節 ↔ 程式

| 主規格 [`Q1Q5_PRODUCT_SPEC.md`](../specs/Q1Q5_PRODUCT_SPEC.md) | 契約／專屬規格 | 主要程式 |
| --- | --- | --- |
| §1.1 Q1 依條件找相機 | `Q1_Q2_FIRST_DEMO_V1.md` §6；`Q_CORE_SEARCH_TRACK_V1.md` | `src/amidst/q1q5/core_query.py`、`detection_index.py`；`frontend/workbench-v2/core-search-track-model.mjs`、`search-dialog-model.mjs` |
| §1.1 Q2 找人／追蹤、Q5 切鏡 | 契約 §8（§8.1–§8.7）；`Q5_DECISION_WINDOW_D79.md` | `src/amidst/q1q5/linker.py`、`q5_controller.py`、`q5_agent.py`；`frontend/workbench-v2/q-playback.mjs`、`track-map-model.mjs` |
| §1.1 Q3 語意解析 | 契約 §7；`NL_QUERY_PARSE_V1.md` | `src/amidst/q1q5/nl_query_parse.py`；`frontend/workbench-v2/nl-spotlight.css` 與 Spotlight 相關 `.mjs` |
| §1.1 Q4 畫面是否含目標 | 契約 §8.3 | `src/amidst/q1q5/detection_index.py`（RT-DETR＋HSV 索引） |
| §2 兩層圖、候選排序 | 契約 §5；`configs/q1q5/graphs/r004/*_v3*.json` | `src/amidst/q1q5/graphs.py`、`attention_ranking.py`（DP4，`DP4_ATTENTION_RANKING_V1.md`） |
| §3 schema | 契約 §2–§11；`configs/architecture/schema_registry_v1.json` | `src/amidst/q1q5/store.py` 等；`frontend/workbench-v2/q-validate.mjs` |
| §4.1 後端 API | `Q_DEMO_API_BOOTSTRAP_V1.md`；規格 U-12（action 介面文件 `UNKNOWN`） | `src/amidst/q1q5/api.py`、`p1_workbench.py`；`scripts/serve_demo_integration.py`；`launchers/start_445_demo.command` |
| §4.2 workbench-v2 | `UI_REDESIGN_V1.md`（§12 為準）、`WORKBENCH_V2_Q1Q5_DESIGN.md`、`DEMO_UI_SUPPORT_V1.md` | `frontend/workbench-v2/`（`app.mjs`、`ui-shell.mjs`、`ui-target-box.mjs`（#771 目標框）、`ui-review-panel.mjs`（#772 審核決策檢視）、`ui-model.mjs`、`ui.css`、`monitor-room-model.mjs`、`live-entry.mjs`） |
| §4.2 8CAM run | `docs/operations/WORKBENCH_8CAM_D302_20261118.md`、`R004_EIGHT_CAMERA_DELIVERY_20261114.md` | `scripts/demo_eightcam.py`、`scripts/check_demo_dependencies.py` |
| §4.2 俯視圖 2D／3D | D316；#613 | `frontend/workbench-v2/topdown-model.mjs`、`scene3d-model.mjs`、`scene3d-view.mjs`；`est_xy` 來源 #612（PR #623 已合併 `f8b1a454`）；新版前台 3D 與 display_estimate：#714（`5727fc9a`），`ui-scene3d-panel.mjs`、`docs/operations/WORKBENCH_3D_710_20261124.md` |
| §4.3 Agent 與 fallback | 契約 §8.4；`AGENT_DECISION_V1.md`；`EPIC_D_AGENTIC_V1.md` | `src/amidst/q1q5/agent_decision.py`、`agent_tools.py`、`agent_wiring.py`、`agent_providers.py`、`agent_recording.py` |
| §4.3 主動 Agent 決策器（W2 #645） | `docs/evaluation/W2_ACTIVE_AGENT_20261120.md`；`AGENT_VS_RULE_HYPOTHESES_20261120.md` §4.1、§4.3；`docs/engineering/AGENT_API_WIRING_AUDIT_20261120.md` §6 | `src/amidst/q1q5/agent_service.py`、`scene_context.py`、`camera_projection.py`（標定 → 地面覆蓋多邊形，#648 從 `evaluation/live_coverage_gap.py` 搬出，後者重新匯出）；`scripts/run_w2_agent.py`；`tests/q1q5/test_agent_service.py`（8785 開關改接為第二步，`waiting:codex`） |
| §4.3 付費護欄（`ApiGuard`）與接線 | `docs/engineering/AGENT_API_WIRING_AUDIT_20261120.md`；AGENTS.md（#537、D339）；規格 §4.3、U-18 | `src/amidst/q1q5/api_budget.py`（`ApiGuard`、帳本 `AMIDST_API_USAGE_DIR`）；G7 已修正：所有付費呼叫經 ApiGuard（4f665d55）：`scripts/agent_decision/run_provider.py`、`src/amidst/q1q5/openai_prediction.py`（`OpenAIPredictionAdapter`）每次嘗試都經 `ApiGuard.run`（#655；`docs/operations/PAID_API_G7_20261120.md`） |
| 假設 H1–H6 評估（W1、先導、W2） | `docs/evaluation/AGENT_VS_RULE_HYPOTHESES_20261120.md` §0；`W1_FRAME_EVAL_20261120.md`（預先登記 `W1_FRAME_EVAL_PREREG_20261120.md`）；`VISION_AGENT_RECORDED_20261120.md`；`W2_ACTIVE_AGENT_20261120.md` | `src/amidst/evaluation/frame_eval.py`、`vision_agent.py`、`gt_scoring_r004.py`（GT 只在評分端）；`scripts/run_frame_eval.py`、`frame_eval_score.py`、`run_vision_agent.py`、`vision_agent_report.py`、`run_w2_agent.py`、`capture_agent_payloads.py`；`tests/evaluation/test_frame_eval.py`、`test_vision_agent.py`、`tests/q1q5/test_capture_agent_payloads.py` |
| E3 統一評分器與預先登記（F1 #660） | `docs/evaluation/E3_PREREGISTRATION_20261122.md`；`E3_SCORER_RECOMPUTE_20261122.md`（凍結結果重算對照） | `src/amidst/evaluation/e3_scoring.py`（純函式；GT 由評分端傳入）；`scripts/e3_recompute_frozen.py`（不花 API，重算 D325／先導／W1／W2）；`tests/evaluation/test_e3_scoring.py`（含推論端不 import `amidst.evaluation`） |
| E3 劇本與重現點錄製（#652、#663、#665） | `docs/operations/E3_CASES_20261122.md`、`E3_REAPPEARANCES_20261122.md` | `scripts/evaluation/e3_cases/`；`tests/evaluation/test_e3_cases.py`、`test_e3_reappearances.py` |
| E3 各組執行、評分與獨立重算（F4 #658、#683） | `docs/operations/F4_E3_REPORT_658.md`；`docs/evaluation/F4_INDEPENDENT_RECOMPUTE_20261123.md` | `scripts/evaluation/e3_f4_run.py`、`e3_f4_score.py`、`e3_f4_rerun_select.py`、`e3_f4_gt_spotcheck.py`；`scripts/verification/f4_independent_recompute.py` |
| F2 牆面裁切鏡頭覆蓋（#656、#664） | `docs/operations/F2_LIVE_COVERAGE_20261122.md` | `src/amidst/q1q5/camera_projection.py`、`scripts/f2_validate_wall_projection.py`；`frontend/live-mode/src/coverage.mjs`（`coverage_map.mjs`、`coverage_overlay.mjs` 的對應文件 `UNKNOWN`） |
| F3 Agent 接管 8785／LIVE（#657、#666、#686） | `docs/operations/F3_AGENT_TAKEOVER_657.md`；`CX_H6_8CAM_20261123.md` | `src/amidst/q1q5/service_agent_q5.py`、`service_agent_track.py`、`service_core_track.py`；`src/amidst/live_mode/service_decider.py` |
| E5 完全開放 Agent（#684、#685、#694） | `docs/evaluation/E5_PREREGISTRATION_20261123.md`；契約 `docs/contracts/E5_AOPEN_INTERFACE_V1.md`；報告 `docs/operations/E5_REPORT_20261123.md`；`E5_NUMBERS_TABLE_20261124.md` | `src/amidst/live_mode/aopen/decider.py`、`neutral.py`；`scripts/evaluation/e5_run.py`、`e5_score.py`；`tests/live_mode/test_aopen_*.py`、`tests/evaluation/test_e5_*.py` |
| E6 預登、答案表與 R-N（#717、#718、#723、#726） | `docs/evaluation/E6_PLAN_20261124.md`、`E6_PREREGISTRATION_DRAFT.md`（預登）、`E6_ANSWER_TABLE_20261124.md`、`E6_RN_FROZEN_20261124.md`；`DESIGN_QA_20261124.md` | `scripts/evaluation/e6_independent_diagnostics.py`、`e6_rule_neutral.py`（R-N；`--root`／`--b1-runs`，D405 無種子紀錄）、`check_e6_data_separation.py`；`configs/evaluation/e6_scenarios_spec_v1.json`；`tests/evaluation/test_e6_independent.py`、`test_e6_rule_neutral_cli.py`、`test_e6_data_separation.py` |
| E6 12 段路線與錄製（G1＋G2，#742、#745） | `docs/evaluation/e6-occlusion-routes/E6_ROUTES_DESIGN_20261127.md`（DC1–DC10）、`E6_ROUTES_DESIGN_CHECK_20261127.json`、`E6_ROUTES_RECORDING_20261127.md` | `scripts/evaluation/e3_cases/e6_routes.mjs`、`e6_design_check.mjs`、`e6_visibility_map.mjs`；`configs/evaluation/e6_routes_v1.json`、`e6_scenarios_frozen_v1.json`；`frontend/live-mode/test/e6_routes.test.mjs` |
| E6 Agent 組（去錨定／歷史／摘要）與付費路徑（G3、G6，#721、#743、#746） | `docs/operations/E6_ARMS_DRYRUN_721.md`；預登 §2.1 | `src/amidst/live_mode/aopen/arms.py`、`decider.py`、`neutral.py`；`scripts/evaluation/e6_arms_run.py`（K=1 診斷、正式 K=3、`--ablation`）；`configs/evaluation/e6_arms_v1.json`；`scripts/evaluation/e6_compare_outputs.py` |
| E6 一次跑完：偵測、選組、批 3 閘門、評分（G4、G6，#741、#748、#750） | `docs/operations/EXP_RUN_732_20261127.md` §4–§5；`docs/evaluation/E6_EXECUTION_RECORD_V1.md`（紀錄規格＋第二部正式執行紀錄）；#93 D400–D406 | `scripts/experiments/run_all.sh`（`--e6-phase`）；`scripts/evaluation/e6_detect_formal.py`、`e6_select_arm.py`（`select`／`verify-freeze`／`budget-check`）、`e6_verdict_run.py`；`src/amidst/evaluation/e6_verdict.py`（`verdict_e6`，預登 §3–§4）；`tests/evaluation/test_e6_detect_formal.py`、`test_e6_select_arm.py`、`test_e6_verdict.py`、`test_e6_verdict_run.py`、`test_e6_noseed_scoring.py`；`tests/experiments/test_run_all_control_flow.py` |
| E7 本地／Colab 決策器（#727、#737、#749、#751–#753） | `docs/evaluation/E7_COLAB_UPLOAD_PACK_SPEC_V1.md`；notebook 內版本框（pin `594268b9`） | `notebooks/e7_colab_decider_eval.ipynb`；`src/amidst/evaluation/e7_decider_eval.py`、`e7_scoring_bridge.py`；`scripts/evaluation/build_e7_colab_pack.py`；`src/amidst/experiments/versioning.py`；`tests/evaluation/test_e7_decider_eval.py`、`test_build_e7_colab_pack.py` |
| AO-L 延遲歸零重算與統一分析（#737） | `docs/operations/EXP_RUN_732_20261127.md` §1；`configs/evaluation/unified_analysis_schema_v1.json` | `scripts/evaluation/rescore_aol_zero_latency.py`、`generate_unified_analysis.py`；`tests/evaluation/test_aol_zero_latency_and_unified_analysis.py` |
| 報告資料夾（FEAT-REPORT，#734、#736） | `report/README.md`、`report/figures/FIGURES.md`；論文第 5 章入口 `report/paper/README.md` | `report/figures/build_figures.py`；`report/slides/`（open-slide）；`report/poster/poster_a1.html` |
| 重現包與 `local/` 盤點（FEAT-DELIVER，#733、#738；D407 延後） | `docs/operations/REPRODUCE_LINUX_MACOS.md`、`LOCAL_ASSET_POLICY.md` | `scripts/inventory_local_assets.py`；`scripts/reproduce/fetch_and_verify.py`、`check_symlinks.py`；`configs/reproduce/artifact_manifest_v1.json` |
| ApiGuard 快取計價（#699、#701） | `docs/operations/APIGUARD_CACHE_20261124.md` | `src/amidst/q1q5/api_budget.py` |
| §4.3 預錄 Agent 開關（OpenAI） | `docs/operations/RECORDED_AGENT_OPENAI.md`；D306、D313 | `src/amidst/q1q5/openai_gateway.py`、`api_budget.py`、`scene_graphs.py`；`frontend/workbench-v2/shell-view.mjs`；`launchers/start_agent_gateway.command`（#625 修正 scope 與 B-05 不適用；候選 0 見 #629） |
| §4.3 規則 vs LLM（預錄） | `docs/evaluation/RECORDED_RULE_VS_LLM_D325_20261118.md` | 分析結果在 LOCAL（見該文件） |
| §4.4 LIVE 即時模式 | `LIVE_MODE_AB_V1.md`（v2.1）、`LIVE_MODE_GAME_DESIGN_V2.md`、`LIVE_MODE_LLM_DECISION_V1.md` | 前端 `frontend/live-mode/src/`；後端 `src/amidst/live_mode/`；`launchers/start_live_mode.command`（8791） |
| §4.4 重新取得 R1 | `LIVE_MODE_RELOCK_V1.md`；`docs/engineering/LIVE_MODE_RELOCK_R1_20261118.md` | `src/amidst/live_mode/relock.py`、`tracker.py`（R1 由 PR #608 合併 `cfbfe4e9`；`RelockConfig` 門檻預設 `None`＝關閉，`t_short_s`、`tau_app`、`margin_app` 為 `UNKNOWN`） |
| §4.4 錄製重播 | `docs/operations/LIVE_AB_RECORDING_20261118.md`、`LIVE_AB_HANDOFF_20261118.md` | `frontend/live-mode/src/recording.mjs`（PR #617 合併 `1742ed06`；固定步長 0.05 s，輸入側確定性） |
| §4.4 難題集 | `docs/evaluation/LIVE_HARDSET_V1.md`、`LIVE_HARDSET_COMPARE_V1.md`；`configs/evaluation/live_hardset_v1.json` | `frontend/live-mode/src/script_operator.mjs`、`hardset_routes.mjs`；`scripts/live_hardset_compare.py`、`live_hardset_dryrun.py`；`scripts/live_ab_score.py` |
| §5 Line 1／Line 2、評分 | `Q5_DECISION_WINDOW_D79.md`、`Q5_SWITCH_EVAL_V1.md`、`R004_A4B4_SCENARIO_CARDS_V1.md` | `src/amidst/evaluation/q5_switch_eval.py`、`q5_script_adapter.py`、`q1q5_conformance.py` |
| 追蹤架構（Line 2 研究延伸；以世界座標信念回答 Q4／Q5，#845） | [`TRACKING_ARCHITECTURE.md`](../specs/TRACKING_ARCHITECTURE.md)（核心設計）；[對照與最小可行路徑](../evaluation/TRACKING_ARCHITECTURE_REUSE_MAP_20261130.md)；[第 0 階段預登與結果](../evaluation/TRACKER_FIRST_REDESIGN_20261130.md) §7–§8 | 設計尚未實作；現行基準是 `src/amidst/live_mode/tracker.py`；第 0 階段分析在 §6 |

## 2. LIVE 模組（2026-11-19 補）

| 程式 | 文件 | 備註 |
| --- | --- | --- |
| `frontend/live-mode/src/operator.mjs`、`sim.mjs`、`crowd.mjs`、`person.mjs`、`world.mjs`、`view.mjs`、`setup.mjs` | `LIVE_MODE_AB_V1.md` §1–§3（A 端、腳本人物、不碰撞） | `world.mjs` 的 `groundTruthVisible` 只供評估 |
| `frontend/live-mode/src/system.mjs`、`system_grid.mjs`、`hud.mjs` | `LIVE_MODE_AB_V1.md` §4–§5（B 端、A↔B 協定）；`LIVE_MODE_HANDOFF_20261116.md` §13（HUD） | 系統端不收操作者 ID／座標（D210） |
| `frontend/live-mode/src/protocol.mjs` | `LIVE_MODE_AB_V1.md` §5 | 白名單與禁止鍵 |
| `frontend/live-mode/src/llm_switch.mjs`；`src/amidst/live_mode/llm_switch.py`、`advisor.py` | `LIVE_MODE_LLM_DECISION_V1.md`；`docs/operations/LIVE_MODE_LLM_TOGGLE_20261117.md` | #563 |
| `frontend/live-mode/src/n6.mjs`、`n6-ceiling.mjs`、`exterior.mjs` | `docs/operations/N6_LIVE_ASSETS_20261115.md`、`N6_CEILING_D302_20261118.md` | N6 glTF 資產在 LOCAL |
| `frontend/live-mode/src/capture.mjs`、`capture-plan.mjs`、`sweep.mjs` | `docs/evaluation/LIVE_MODE_SPIKE_20261115.md`、`LIVE_DETECTION_20261117.md` | 偵測量測 |
| `frontend/live-mode/index.html`（無內嵌 `<style>`；載入 `src/live.css`、`/src/tokens.css`） | `UI_REDESIGN_V1.md`（只涵蓋 workbench-v2）；`docs/operations/LIVE_SHARED_STYLE_633_20261124.md` | 2026-11-30 核對：`/src/tokens.css` 與 `/shared/tokens.css` 都由 server 送出 `frontend/workbench-v2/tokens.css`；`frontend/live-mode/src/tokens.css` 內容相同但不會被送出，只是被測試守住的鏡像 |
| `src/amidst/live_mode/server.py` | `LIVE_MODE_AB_V1.md` §5.3–§5.4（`/reset`、`session_id`、`reselect`） | 8791 |
| `src/amidst/live_mode/tracker.py`、`candidates.py`、`people.py`、`color.py` | `LIVE_MODE_RELOCK_V1.md`；`LIVE_MODE_TRACKER_20261116.md`、`LIVE_MODE_PEOPLE_GROUPING_20261117.md` | 關聯 4 m（D244） |
| `src/amidst/live_mode/detector.py`、`scheduler.py` | `LIVE_SCHEDULE_20261117.md`、`LIVE_DETECTION_SCHEDULE_D273_20261118.md` | |
| LIVE Agent 接線與重新取得 R2 證據（#675、#676、#703） | `docs/operations/LIVE_AGENT_675_20261123.md`、`LIVE_AGENT_OFFLINE_20261124.md`、`LIVE_COLOR_GATE_676_20261123.md`、`LIVE_COLOR_GATE_EVIDENCE_20261124.md`、`LIVE_RELOCK_R2_PLAN_20261124.md`；契約 `docs/contracts/LIVE_TRACK_FIELDS_20261124.md` | 8791 未部署 |
| LIVE 共用樣式（#633、#705） | `docs/operations/LIVE_SHARED_STYLE_633_20261124.md` | |
| `src/amidst/live_mode/track_sentence.py` | `NL_QUERY_PARSE_V1.md`（B 句子接 Q3，D279） | |
| `frontend/live-mode/test/`、`tests/operations/test_live_launcher.py`、`tests/evaluation/test_live_ab_score.py` | `LIVE_AB_HANDOFF_20261118.md`（測試指令） | |
| `frontend/live-mode/src/coverage.mjs`、`coverage_map.mjs`、`coverage_overlay.mjs`、`ui_state.mjs`、`live.css` | [F2_LIVE_COVERAGE_20261122.md](../operations/F2_LIVE_COVERAGE_20261122.md)（`coverage.mjs`）；其餘 `UNKNOWN`（沒有專屬文件） | 2026-11-30 核對：全部在 8791 路徑上（`operator.mjs` 或 `system.mjs` 的 import 閉包）；`frontend/live-mode/src/` 26 個 `.mjs` 沒有孤兒 |
| `scripts/start_live_mode.py`、`scripts/operations/start_live_agent_8791.py`、`src/amidst/live_mode/aopen/*` | [DEMO_INDEX.md](DEMO_INDEX.md) §4 | 啟動器只接受 `--port --device --cameras --assets --models --check-only`；`start_live_agent_8791.py` 只認 runtime SHA `c988ed60`；`aopen/*` 只供評估與測試 |

## 5. 執行入口（2026-11-30 以程式碼核對）

| 入口 | 實際程式 | 說明文件 |
| --- | --- | --- |
| `launchers/start_445_demo.command`（8785） | `scripts/demo_pin.py check`、`scripts/serve_demo_integration.py`、`frontend/workbench-v2/` | [DEMO_INDEX.md](DEMO_INDEX.md) §1–§3、§5 |
| `scripts/demo_gate.py run`／`seal`（8785 換 pin gate，手動執行；#849） | `configs/demo_gate_v1.json`、`scripts/demo_gate_serve.py`、`scripts/demo_gate_playwright.mjs`、`scripts/qa_demo_update.py`、`scripts/start_q1q5_demo.py`、`tests/browser/ui-redesign/`；產出給 `scripts/demo_pin.py approve`；測試 `tests/operations/test_demo_gate.py` | [DEMO_8785_PIN.md](../operations/DEMO_8785_PIN.md)、[DEMO_INDEX.md](DEMO_INDEX.md) §5 |
| `launchers/start_live_mode.command`／`.ps1`（8791） | `scripts/start_live_mode.py`、`src/amidst/live_mode/server.py`、`frontend/live-mode/` | [DEMO_INDEX.md](DEMO_INDEX.md) §4 |
| `launchers/start_agent_gateway.command` | `scripts/openai_agent_gateway.py`（檔案佇列，無埠） | [DEMO_INDEX.md](DEMO_INDEX.md) §1 |
| `start_demo.command`、`start_all_demo.command`／`.ps1`（2026-12-02 已刪，D506；見 `docs/index/CLEANUP_LEDGER.md` §7） | `scripts/start_q1q5_demo.py`；`scripts/start_q1q5_p1.py`＋`frontend/event-viewer/server.mjs`（8766／8765／8780，舊配置） | [DEMO_INDEX.md](DEMO_INDEX.md) §1、§6 |

## 6. 評估、實驗與報告入口（2026-11-30 以程式碼核對）

靜態閱讀，沒有執行；沒有測試對應的腳本標在「測試」欄。CI 的 pytest 只跑 `tests/q1q5`、`tests/evaluation`、`tests/operations`、`tests/unit/test_paths.py`、`tests/live_mode`（另一個 job 跑 `tests/reproduce` 與 `tests/operations/test_inventory_local_assets.py`）；`tests/experiments`、`tests/report` 不在 CI 清單內。`$AMIDST_ARTIFACTS` 不被任何 `scripts/evaluation/` 腳本或 `src/amidst/evaluation/` 模組使用，輸入不是 `local/evidence/...` 預設路徑就是必填的命令列參數。

| 入口 | 做什麼 | 輸入 → 輸出 | 測試 | 文件 |
| --- | --- | --- | --- | --- |
| `scripts/experiments/run_all.sh`（預設 dry-run，`--execute` 才花錢；`--e6-phase=none\|diag\|detect\|select\|formal\|verdict\|ablation\|all`） | Mac 端六階段協調：ApiGuard 預算檢查、E6、E7 包、AO-L 重算、統一分析 | `DATAPACK_ROOT=local`、`E3_ROOT`、`E6_FORMAL_ROOT` 等環境預設 → `local/evidence/exp-run-out`、`$E6_FORMAL_OUT/*` | `tests/experiments/test_run_all_control_flow.py` | `EXP_RUN_732_20261127.md` |
| `scripts/evaluation/e3_f4_run.py`、`e3_f4_score.py`、`e5_run.py`、`e5_score.py` | E3 F4 各組重播與評分；E5 A-open 重播與評分 | 必填 `--root`、`--cameras`、`--source` → `--out` | `test_e3_f4_*`、`test_e5_*` | `F4_E3_REPORT_658.md`、`E5_REPORT_20261123.md` |
| `scripts/evaluation/e6_*.py`（`arms_run`、`detect_formal`、`rule_neutral`、`select_arm`、`verdict_run`、`independent_diagnostics`、`compare_outputs`）、`check_e6_data_separation.py` | E6 各組、偵測、R-N、選組與凍結、評分與裁決、獨立重算 | CLI 參數 → `--out` | `tests/live_mode/test_e6_arms.py`、`test_e6_*`；`e6_compare_outputs.py` 無測試 | `E6_PLAN_20261124.md`、`E6_EXECUTION_RECORD_V1.md` |
| `scripts/evaluation/build_e7_colab_pack.py`、`e7_replay_run.py`；`notebooks/e7_colab_decider_eval.ipynb` | E7 Colab 包與真實延遲重播 | `--roots`、`--e5-report` → pack | `test_build_e7_colab_pack.py`；`e7_replay_run.py` 無測試（`src/…/e7_replay.py` 有） | `E7_COLAB_UPLOAD_PACK_SPEC_V1.md` |
| `scripts/evaluation/build_e8_colab_pack.py`、`build_e8_vega_pack.py`、`e8_score_run.py`、`e8_vega_score_run.py`、`e8_vega_figures.py`、`e8_independent_r1.py`、`e8_gpt_part1.py`、`e8_w2_offline_baselines.py`；notebooks `e8_colab_eval`、`e8_vega_patrol` | E8 包、Mac 評分、Vega、獨立重算 | CLI 參數 → `--out` | 見下方測試缺口 | `E8_REPRO_20261128.md`、`E8_VEGA_REPRO_20261129.md` |
| `scripts/evaluation/tracker_stage0.py`、`e3_gt_rebuild.mjs`（#845、D451；都是評分端，讀 GT） | 第 0 階段：B1 錯誤拆解與 N4 oracle 增益上限（0 推論、0 付費）；E3 16 段 GT 的決定性重建（不是 E8 釘選原檔） | `--pack`、`--mac-index`、`--gt-dir`（用重建 GT 另加 `--allow-rebuilt-gt`、`--f4-report`）→ `--out`（已提交 `report/tracker/data/stage0/`）；`node scripts/evaluation/e3_gt_rebuild.mjs OUT ASSETS E6_ROOT` | `tests/evaluation/test_tracker_stage0.py`（合成資料）；`e3_gt_rebuild.mjs` 沒有測試 | [`TRACKER_FIRST_REDESIGN_20261130.md`](../evaluation/TRACKER_FIRST_REDESIGN_20261130.md) §7–§8 |
| `scripts/evaluation/e8b_vispatrol_run.py`、`e8b_vispatrol_score.py`；`notebooks/e8b_qwen_patrol.ipynb` | E8b 看圖巡邏（OpenAI 經 ApiGuard、Qwen 在 Colab） | `--pack`、`--run` → `--out` | `test_e8b_vispatrol.py`；Qwen notebook 無測試 | `E8B_VISPATROL_REPRO_20261129.md` |
| `scripts/evaluation/rescore_aol_zero_latency.py`、`generate_unified_analysis.py` | AO-L 延遲歸零、統一分析 | `--datapack-root`（內有寫死的 e3 路徑）→ json／md | `tests/evaluation/test_aol_zero_latency_and_unified_analysis.py` | `EXP_RUN_732_20261127.md` §1 |
| `scripts/evaluation/e3_cases/*`（`.mjs` 錄製與 GT、`.py` 像素索引／基準／凍結） | E3、E6 案例產生 | 本機 datapack | 部分有測試；`f1_probe.py` 無 | `E3_CASES_20261122.md`、`E6_ROUTES_DESIGN_20261127.md` |
| `src/amidst/evaluation/`（35 個模組） | 評分（`e3_scoring` 釘 SHA `acacce39`、`e6_verdict`、`e8_*`、`q*_eval`…）與推論端（`e7_*`、`e8_*`、`vision_agent`） | 函式庫 | `tests/evaluation/`；`gt_scoring_r004`、`r004_prereview_pack`、`r004_review_v2` 無按名稱的測試 | 見 §1 |
| `report/data/build_data.py [--check]` | 只讀已提交文件，建資料包 CSV／JSON | docs → `report/data/*` | `tests/report/test_report_skeleton.py` | `report/README.md` |
| `report/figures/build_figures.py`、`poster_figures.py` | 圖 1–12 | `report/data/*.json` → `report/figures/*` | `tests/report/*` | `report/figures/FIGURES.md` |
| `report/paper/build_paper.py`、`build_latex.py [--pdf]` | docx／LaTeX 論文 | 同上 | 同上 | `report/README.md` |
| `report/slides/build_print.py [--pdf]`、`report/poster/`、`report/video/` | 投影片、海報、demo 影片 | 本機另需 Chrome／ffmpeg | 海報數字有 `test_poster_figures.py` | 各資料夾 README |

**D448 刪除後無法直接重跑的入口**：`run_all.sh` 的 `E3_ROOT`（e3-652）與 `E6_FORMAL_ROOT`（e6-formal-det）預設、`scripts/publication/e3_figures.py`、`scripts/verification/f4_independent_recompute.py`、`rescore_aol_zero_latency.py`、`e8_w2_offline_baselines.py`、`e6_rule_neutral.py`（`--evidence` 舊版面）、`e6_independent_diagnostics.py`、`e3_cases/release_reappearances.py`（把已刪路徑寫進 release manifest）、`report/poster/build_screenshots.py`（讀已刪的 `poster-screens-20261129/raw`，要先重拍）、`build_e8_colab_pack.py` 與 `build_e8_vega_pack.py`（照原指令重建要讀已刪的 E3 資料夾與 e6-formal-det）、`e8_score_run.py`、`e8_vega_score_run.py` 與 `e8_independent_r1.py`（E8／Vega 重評要讀已刪的 E3 GT；`e8_independent_r1.py` 依原清單雜湊檢查，不能直接用重建檔，另外兩支改指向重建檔後結果是否相同沒有驗證）、`e8b_vispatrol_score.py` 對 E8b r1 的重評（本機執行輸出已刪，要先取回並核對原始輸出，沒有可取回的副本才另做新執行；評分另需 E3 GT 原檔）。`report/data/build_data.py` 只把已刪路徑當來源文字，不會開檔，不受影響。本 PR 不改這些程式，列在 PR 的不一致表。重新產生的方式見 [LOCAL_DELETION_RECORD_20261130.md](LOCAL_DELETION_RECORD_20261130.md) §3.5。

**無人引用的 `src/amidst` 模組**：`phase2_research/verification`、`research_accuracy/presentation`、`research_accuracy/taxonomy`、`research_accuracy/validation` 只出現在 `configs/*sources.json` 與 `schema_registry` 的路徑清單，沒有 import、腳本或測試；另有 38 個模組只有測試會用到。兩者都只標記，不刪（有 config 路徑登記）。
