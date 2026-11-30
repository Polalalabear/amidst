# 文件導覽 / Documentation

[繁體中文](#繁體中文) | [English](#english)

## 繁體中文

本頁是 Q1–Q5 第一版 Demo 的現行文件索引（2026-10-27，D91）。過去的資料（Office Demo、3D 線、Phase 1／2、早期討論稿）已封存，見[封存](#封存)。即時狀態以[任務板與決策記錄 #93](https://github.com/Polalalabear/amidst/issues/93) 為準。

兩條線並行（D87）：**Line 1** 是 r004 A4-1／B4-1 baseline（D89）；**Line 2** 是複雜場景。

### 規則

- [開發規則](specs/DEVELOPMENT_RULES.md)（根目錄 [DEVELOPMENT_RULES.md](DEVELOPMENT_RULES.md) 是指向它的符號連結）
- [追蹤架構（核心設計，Line 2 研究延伸）](specs/TRACKING_ARCHITECTURE.md)
- [AGENTS.md](../AGENTS.md)、[CLAUDE.md](../CLAUDE.md)：共同規則與 Claude Code 的閱讀順序
- [Q1–Q5 產品規格](specs/Q1Q5_PRODUCT_SPEC.md)（取代已封存的 PRD、系統設計、資料結構與介面文件）

### 契約

- [Demo bootstrap 偵測類別統計](contracts/Q_DEMO_API_BOOTSTRAP_V1.md)：D139 `detected_class_counts`、索引 pin 與衍生統計邊界。
- [Q1–Q5 第一版契約](contracts/Q1_Q2_FIRST_DEMO_V1.md)：現行版在 `codex/q1q5-staging`（契約 B，[#237](https://github.com/Polalalabear/amidst/pull/237)）；mainline 的副本不手改。

### Line 1：r004 baseline

- [Baseline 驗收計畫](agents/Q1Q5_BASELINE_ACCEPTANCE_PLAN.md)：驗收條件 AC1–AC8、工作分配（§4）
- [D79 決策窗文件](evaluation/Q5_DECISION_WINDOW_D79.md)：Q5 逐事件評分範圍
- [A4／B4 情境卡 v1](https://github.com/Polalalabear/amidst/pull/253)（D89；#253 合併後在 `docs/evaluation/R004_A4B4_SCENARIO_CARDS_V1.md`）
- [Workbench v2 設計](agents/WORKBENCH_V2_Q1Q5_DESIGN.md)

### Line 2：複雜場景

- [兩條線計畫](https://github.com/Polalalabear/amidst/pull/252)（D87；#252 合併後在 `docs/agents/Q1Q5_TWO_LINE_PLAN_20261027.md`）
- [複雜情境卡 v2](https://github.com/Polalalabear/amidst/pull/261)（#261）、[Q5 評分規則 v2 設計稿](https://github.com/Polalalabear/amidst/pull/258)（#258）：Draft，尚未合入

### 評估

- **Agent vs 規則（D340、D341，2026-11-20）**：[假設計畫 H1–H6](evaluation/AGENT_VS_RULE_HYPOTHESES_20261120.md)（§0 目前證據狀態）、[W1 逐格評估](evaluation/W1_FRAME_EVAL_20261120.md)（[預先登記](evaluation/W1_FRAME_EVAL_PREREG_20261120.md)）、[看圖 Agent 先導](evaluation/VISION_AGENT_RECORDED_20261120.md)、[W2 主動 Agent 與快取比較](evaluation/W2_ACTIVE_AGENT_20261120.md)、[規則 vs LLM（預錄與 LIVE，覆核架構）](evaluation/RULE_VS_LLM_RECORDED_AND_LIVE_20261120.md)、[D325 預錄規則 vs LLM（含更正說明）](evaluation/RECORDED_RULE_VS_LLM_D325_20261118.md)
- **E3／E5／E6（現行實驗線）**：E3 [預先登記](evaluation/E3_PREREGISTRATION_20261122.md)、[F4 報告](operations/F4_E3_REPORT_658.md)；E5 [預先登記](evaluation/E5_PREREGISTRATION_20261123.md)、[報告](operations/E5_REPORT_20261123.md)、[數字總表](evaluation/E5_NUMBERS_TABLE_20261124.md)；[E6 計畫（D377）](evaluation/E6_PLAN_20261124.md)；[設計問答](evaluation/DESIGN_QA_20261124.md)
- [Agent 接線與 ApiGuard 檢查](engineering/AGENT_API_WIRING_AUDIT_20261120.md)：所有模型呼叫路徑、付費護欄覆蓋；G7 已修正：所有付費呼叫經 ApiGuard（4f665d55）
- [評估文件資料夾](evaluation/)：其他評估文件（D79 決策窗、LIVE 難題集等）。
- [程式碼 ↔ 文件對應表](index/CODE_DOC_MAP.md)、[索引與檢索紀錄](index/README.md)

### 營運與交接

- [C／#486 自有依賴與主線交接](operations/DEMO_OWNED_DEPENDENCIES_20261108.md)：單一設定、鎖定、manifest、舊路徑對照與驗證命令
- [最新協調者交接（2026-11-30c）](agents/COORDINATOR_HANDOFF_20261130c.md)（快照；前一份 [2026-11-30b](agents/COORDINATOR_HANDOFF_20261130b.md)）；之後的決策在 [#93](https://github.com/Polalalabear/amidst/issues/93)
- [8785 demo pin 與換 pin 流程](operations/DEMO_8785_PIN.md)、[demo 索引](index/DEMO_INDEX.md)
- [Q1–Q5 進度導覽](operations/Q1Q5_PROGRESS.md)：全部 PR 與 issue 的分類
- [本機測試設定](operations/Q1Q5_LOCAL_TEST_SETUP.md)
- [D133 LOCAL 播放代理與 Mac 切鏡量測](engineering/D133_PLAYBACK_PROXY_MEASUREMENT_20261108.md)：#444／#479 的工程收據，無整合 merge

### 封存

- [非現行索引](archive/ARCHIVE_20261027.md)：已封存、搬移或併入歷史文件的 Office、3D 線、Phase 1／2、早期交接與舊規格（含 2026-11-27 搬移對照表，D408）；非現行程式模組見 [CODE_DOC_MAP_INACTIVE.md](index/CODE_DOC_MAP_INACTIVE.md)。

### 資料夾與符號連結

| 資料夾 | 內容 |
| --- | --- |
| [specs/](specs/) | 開發規則與產品規格；舊 PRD 等已封存 |
| [contracts/](contracts/) | 契約 |
| [agents/](agents/) | 現行計畫、現行協調者交接、設計文件 |
| [evaluation/](evaluation/) | 評估與決策窗文件 |
| [engineering/](engineering/) | 工程紀錄（多數已封存，見封存索引） |
| [operations/](operations/) | 進度導覽、測試設定、營運文件 |
| [research/](research/) | 研究紀錄（已封存） |
| [history/](history/) | 歷史 checkpoint 紀錄、協調者交接合集、舊截圖 |
| [archive/](archive/) | 非現行索引與已封存的 Office 文件（`archive/office/`） |

此頁是唯一文件索引。根目錄另保留 exact corridor review 與 runtime 使用的 checkpoint JSON；三個符號連結維持 locked protocol、核准 review 與歷史 geometry reports 的原路徑。正文位於分類資料夾，不另建逐檔轉址文件。

## English

This page is the current documentation index for the Q1–Q5 first demo (2026-10-27, D91). Older material (the Office demo, the 3D line, Phase 1/2 and early discussion drafts) is archived; see [Archive](#archive). Live status is on the [task board and decision log #93](https://github.com/Polalalabear/amidst/issues/93).

Two lines run in parallel (D87): **Line 1** is the r004 A4-1/B4-1 baseline (D89); **Line 2** covers complex scenes.

- **Rules:** [development rules](specs/DEVELOPMENT_RULES.md) (the root [DEVELOPMENT_RULES.md](DEVELOPMENT_RULES.md) is a symlink to it), [AGENTS.md](../AGENTS.md), [CLAUDE.md](../CLAUDE.md), and the [Q1–Q5 product specification](specs/Q1Q5_PRODUCT_SPEC.md), which replaces the archived PRD, system design, data schema and interfaces.
- **Contract:** [Q1–Q5 first-demo contract](contracts/Q1_Q2_FIRST_DEMO_V1.md). The current version is on `codex/q1q5-staging` (contract B, [#237](https://github.com/Polalalabear/amidst/pull/237)); the mainline copy is not edited by hand.
- **Line 1:** [baseline acceptance plan](agents/Q1Q5_BASELINE_ACCEPTANCE_PLAN.md), [D79 decision-window document](evaluation/Q5_DECISION_WINDOW_D79.md), [A4/B4 scenario cards v1](https://github.com/Polalalabear/amidst/pull/253) (#253), [workbench v2 design](agents/WORKBENCH_V2_Q1Q5_DESIGN.md).
- **Line 2:** [two-line plan](https://github.com/Polalalabear/amidst/pull/252) (#252), [complex scenario cards v2](https://github.com/Polalalabear/amidst/pull/261) (#261) and the [Q5 scoring v2 design](https://github.com/Polalalabear/amidst/pull/258) (#258); all Draft PRs, not yet merged.
- **Current experiments:** E3 [preregistration](evaluation/E3_PREREGISTRATION_20261122.md), E5 [report](operations/E5_REPORT_20261123.md), [E6 plan (D377)](evaluation/E6_PLAN_20261124.md).
- **Evaluation (D340, D341):** [Agent vs rule hypotheses H1–H6](evaluation/AGENT_VS_RULE_HYPOTHESES_20261120.md) (§0 current evidence), [W1 frame evaluation](evaluation/W1_FRAME_EVAL_20261120.md), [vision-agent pilot](evaluation/VISION_AGENT_RECORDED_20261120.md), [W2 active Agent](evaluation/W2_ACTIVE_AGENT_20261120.md), [Agent wiring and ApiGuard audit](engineering/AGENT_API_WIRING_AUDIT_20261120.md), [code ↔ document map](index/CODE_DOC_MAP.md).
- **Operations:** [latest coordinator handoff (2026-11-30c)](agents/COORDINATOR_HANDOFF_20261130c.md), [8785 demo pin](operations/DEMO_8785_PIN.md), [progress guide](operations/Q1Q5_PROGRESS.md), [local test setup](operations/Q1Q5_LOCAL_TEST_SETUP.md).
- **Tracking architecture (core design, Line 2 research extension):** [TRACKING_ARCHITECTURE](specs/TRACKING_ARCHITECTURE.md).

### Archive

The [non-current index](archive/ARCHIVE_20261027.md) lists archived, moved or merged documents (Office demo, 3D line, Phase 1/2, early handoffs, old specs; includes the 2026-11-27 move table, D408); inactive code modules are in [CODE_DOC_MAP_INACTIVE.md](index/CODE_DOC_MAP_INACTIVE.md).

This is the only documentation index. The root retains the exact corridor review, the runtime checkpoint JSON and three symlinks required by locked protocol, review and geometry-report references; the body text lives in the category folders, with no per-file redirect documents.
