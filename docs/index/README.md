# docs/index — 程式碼↔文件對應索引

> **整理總帳：[CLEANUP_LEDGER.md](CLEANUP_LEDGER.md)**（D409）。專案整理的盤點、刪除、搬移、更新、新增都只記在那一份；動手前先查。

本資料夾存放 Amidst Q1–Q5 專案的**程式碼 ↔ 規格／文件 ↔ 索引**對應紀錄，以及每次檢索的紀錄，供之後：

1. 更新主規格（`docs/specs/Q1Q5_PRODUCT_SPEC.md`）與對應文件；
2. 整理研究紀錄；
3. 撰寫完整版論文時，快速找到模組、文件章節與素材來源。

## 規則

- **只記區段**（模組、檔案、文件章節名稱），不記行號；每項只寫「哪裡需要動、為什麼」，不寫修法細節。
- **檢索紀錄只記錄，不修改**。依紀錄修改規格與文件時另開 issue／PR（例如 D338），並在下方「修改紀錄」追加一筆；檢索紀錄本身只追加補記，不改寫原文。標為「可刪候選」或「可模組化」的項目，刪除或合併都需要使用者授權後另開工作。
- 2026-11-27 起（D409），盤點與整理都記在 [CLEANUP_LEDGER.md](CLEANUP_LEDGER.md)：§2 加一列執行紀錄，§3 更新盤點，不再另開 `SWEEP_*` 檔。既有的 SWEEP 檔保留原樣。
- 文件內不放絕對家目錄路徑。

## 類別標籤

| 標籤 | 意思 |
| --- | --- |
| 文件過時 | 文件描述與現況不符，或引用已退役的路徑 |
| 無文件 | 程式模組沒有對應的規格或工程文件 |
| 冗餘 | 同一邏輯在多處各自實作，或同名不同實作 |
| 可模組化 | 可抽成共用模組，但目前不急 |
| 可刪候選 | 無引用或只有一次性用途；只標記，不刪 |
| spec 缺漏 | 主規格缺少現行功能或與現況矛盾 |

## 檢索紀錄

| 檔案 | 日期 | 範圍 | 狀態 |
| --- | --- | --- | --- |
| [CLEANUP_LEDGER.md](CLEANUP_LEDGER.md) | 2026-11-27 | 整理總帳（D409）：路徑對照、執行紀錄、全專案大整理盤點、待辦 | 現行；之後的整理都記在這裡 |
| [DEMO_INDEX.md](DEMO_INDEX.md) | 2026-11-30 | demo 索引（#843、D448）：8785、8791、Agent gateway 的啟動入口、埠、pin、前端、資料來源、gate，以程式碼核對 `origin/main` `55c8b825`；文件與程式不一致表 | 現行 |
| [LOCAL_DELETION_RECORD_20261130.md](LOCAL_DELETION_RECORD_20261130.md) | 2026-11-30 | 本機 `local/` 刪除紀錄（D448，約 5.0 GiB）：每項的功能、目的、刪除原因 | 已執行 |
| [SWEEP_D319_PASS1_20261119.md](SWEEP_D319_PASS1_20261119.md) | 2026-11-19 | D319 冗餘清理第一次檢索：src/、frontend/、scripts/、tests/、docs 各主要資料夾 | 已完成並經 Sonnet 全面核對修正（issue #626）；2026-11-19 補記 §2.3（D338） |

## 對應表

| 檔案 | 內容 |
| --- | --- |
| [CODE_DOC_MAP_DELTA_20261124.md](CODE_DOC_MAP_DELTA_20261124.md) | `ea31b643`..`d52ce2f0` 的逐檔差異（91 檔，UNKNOWN 20）；歷史紀錄，LIVE 的 UNKNOWN 列已在 2026-11-30 併入 `CODE_DOC_MAP.md` §2 |
| [CODE_DOC_MAP.md](CODE_DOC_MAP.md) | 程式碼 ↔ 規格／文件對應表（主規格章節、LIVE 模組、執行入口 §5、評估與報告入口 §6）；2026-11-30 以程式碼核對，`origin/main` `55c8b825`；同日 #854 補追蹤架構與第 0 階段兩列（`4e8be7fe`） |
| [DEMO_INDEX.md](DEMO_INDEX.md) | demo 索引（見上） |
| [CODE_DOC_MAP_INACTIVE.md](CODE_DOC_MAP_INACTIVE.md) | 非現行部分（其他套件、D319 第一輪處理結果） |

## 修改紀錄

每次依檢索紀錄修改規格、文件或索引時追加一列。

| 日期 | 決策／issue | 修改內容 | PR |
| --- | --- | --- | --- |
| 2026-11-19 | D338／[#631](https://github.com/Polalalabear/amidst/issues/631) | 新增 `CODE_DOC_MAP.md`；SWEEP 補記 §2.3（LIVE 樣式）；`Q1Q5_PRODUCT_SPEC.md` 補 §4.4 LIVE、§6.1 決策選錄、鏡頭數、3D 現況，關閉 U-1、U-13；修正 `DEMO_RUNBOOK_20261104.md`、`UI_REDESIGN_V1.md`、`Q1Q5_PROGRESS.md`、`WORKBENCH_V2_Q1Q5_DESIGN.md`、`docs/engineering/LIVE_MODE_SPIKE_20261115.md`；封存文件 `CURRENT_WORK_REPRODUCTION.md`、`OFFICE_DEMO_TASKS.md`（放棄）、`OFFICE_DEMO_MVP.md`、`OFFICE_DEMO_SCRIPT.md`、`SYSTEM_DESIGN.md`、`ISSUES_AND_DECISIONS.md` 只加檔頭；審查修正：§4.3 改寫 #625 已合併（`1d322837`）、後續 #629，工作 1 指向 #633／#634 | [#632](https://github.com/Polalalabear/amidst/pull/632)（Draft） |
| 2026-11-20 | D340／D341／[#649](https://github.com/Polalalabear/amidst/issues/649) | 更正過度宣稱：`RECORDED_RULE_VS_LLM_D325_20261118.md` 開頭加「更正說明」（結論限定在 LLM 覆核、不看圖的架構；「34 個決策點都只有 0／1 候選」更正為 32 個（以決策點計數，請求列 35 筆），依 #637（merge `3cdbbfc9`）；看圖結果見 #647）；`Q1Q5_PRODUCT_SPEC.md` §4.3 的同一敘述加更正；原表格數字未改。正式研究報告（Claude Docs）同步改寫並加附錄三「更正說明」 | 本 PR（Draft） |
| 2026-11-20 | W2／[#645](https://github.com/Polalalabear/amidst/issues/645) | `CODE_DOC_MAP.md` 加 §4.3 主動 Agent 決策器；`Q1Q5_PRODUCT_SPEC.md` §4.3 加 Agent 請求結構；新增 `W2_ACTIVE_AGENT_20261120.md`；`AGENT_VS_RULE_HYPOTHESES_20261120.md` §4.1 加現況對照 | W2 PR（Draft，見 #645） |
| 2026-11-20 | D342 | #648 合併後的全面文件同步：`CODE_DOC_MAP.md` §1 加 `camera_projection.py`、付費護欄與 G7、假設評估（W1、先導、W2）三列；規格 §2 資料流加 Agent 模式、§4.3 補 `ApiGuard` 路徑、G7、H1–H6 目前證據，§8 U-9 關閉、新增 U-18；假設文件新增 §0 目前證據狀態；W1 文件主結果改為多數決並補 `rule_nocolor` 說明（#647 Opus 後續 2、3）；README、AGENTS.md 來源文件清單；`Q1Q5_PROGRESS.md` 補到 #650；authority pin 補登 `docs/specs/DEVELOPMENT_RULES.md` | 本 PR |
| 2026-11-22 | D344／F1 [#660](https://github.com/Polalalabear/amidst/issues/660) | 新增 `E3_PREREGISTRATION_20261122.md`、`E3_SCORER_RECOMPUTE_20261122.md`；`CODE_DOC_MAP.md` 加 E3 統一評分器一列。W2 文件與假設文件 §0 的「IoU 準則 0.761、錯人 6.3 s」依重算結果待後續修正（本 PR 不改） | 本 PR |
| 2026-11-24 | D377／[#722](https://github.com/Polalalabear/amidst/pull/722) | 新增 `E6_PLAN_20261124.md`；`CODE_DOC_MAP.md` 加 E3、F2、F3、E5、E6、ApiGuard 快取與 LIVE 對應；`AGENT_VS_RULE_HYPOTHESES_20261120.md` §0 加 E5 結果與 E6 指向；`docs/README.md`、AGENTS.md、CLAUDE.md 改指 20261124b 交接；`Q1Q5_PROGRESS.md` 補到 #722。根目錄 `README.md` 由 #719 更新，本次不動 | [#722](https://github.com/Polalalabear/amidst/pull/722) |
| 2026-11-27 | D407 | `CODE_DOC_MAP.md` §1 的 E6 列拆成 E6 預登／R-N、路線與錄製、Agent 組、一次跑完四列，新增 E7、AO-L 延遲歸零與統一分析、報告資料夾、重現包四列，俯視圖 3D 補 #714；CLAUDE.md、AGENTS.md、`docs/README.md` 改指 `COORDINATOR_HANDOFF_20261127b.md`；`Q1Q5_PROGRESS.md` 補到 #755 | 本 PR（分支 `claude/docs-update-20261127`） |
| 2026-11-27 | D408／D409 | D408（#757）：舊交接併成 `docs/history/COORDINATOR_HANDOFFS_20261025_20261127.md`，`CODE_DOC_MAP.md` 拆出 `CODE_DOC_MAP_INACTIVE.md`。D409：新增整理總帳 `CLEANUP_LEDGER.md`，之後的盤點與整理只記在那裡；AGENTS.md 來源文件清單加連結 | 本 PR（分支 `claude/docs-bigcleanup-inventory-20261127`） |
| 2026-11-27 | D408／[#756](https://github.com/Polalalabear/amidst/issues/756) | 索引拆成現行與非現行：`CODE_DOC_MAP.md` 只留 §1、§2；§3、§4 原樣搬到新檔 `CODE_DOC_MAP_INACTIVE.md`；舊交接與 Office 文件搬移對照見 `docs/archive/ARCHIVE_20261027.md` §7 | 本 PR |

| 2026-11-30 | D448／[#843](https://github.com/Polalalabear/amidst/issues/843) | 以程式碼重查全部索引：新增 `DEMO_INDEX.md`、`LOCAL_DELETION_RECORD_20261130.md`；`CODE_DOC_MAP.md` 加 §5 執行入口、§6 評估與報告入口並修正 live-mode 列；搬 14 份已封存文件到 `docs/archive/{operations,engineering}/`（見 `CLEANUP_LEDGER.md`） | 本 PR（分支 `claude/feat-repo-tidy`） |
| 2026-11-30 | [#849](https://github.com/Polalalabear/amidst/issues/849) | 8785 換 pin gate 腳本化（`scripts/demo_gate.py`、`configs/demo_gate_v1.json`）；pin 紀錄併為 `docs/operations/DEMO_8785_PIN.md`，逐次收據搬到 `docs/archive/operations/`；`DEMO_INDEX.md` §5、§6、`CODE_DOC_MAP.md` §5 更新，現行文件不再寫死 pin SHA | 本 PR（分支 `claude/feat-demo-pin-tidy`） |
| 2026-11-30 | D453、D454／[#847](https://github.com/Polalalabear/amidst/issues/847) | `DEMO_8785_PIN.md` 記錄 pin `f382d9ba`；封存 `LOCAL_FOLDER_FINALIZE_20261115.md`、`DEMO_RUNBOOK_20261104.md`（`ARCHIVE` §10）；`DEMO_INDEX.md`、`EVENT_NAMES.md`、`LOCAL_ASSET_POLICY.md` 更新連結 | 收尾 PR（分支同上） |
| 2026-11-30 | [#854](https://github.com/Polalalabear/amidst/issues/854) | 當日合併後的內文同步：追蹤架構三份文件併入第 0 階段結果與 D456 決定；`LOCAL_DELETION_RECORD_20261130.md` §3.5 加更正二；`CODE_DOC_MAP.md`、`DEMO_INDEX.md`、`docs/README.md`、`Q1Q5_PROGRESS.md`、`report/data/` 證據索引、E8／E8 Vega／E8b 重現文件等本機現況附註（逐檔見 `CLEANUP_LEDGER.md`）、AGENTS.md／CLAUDE.md | 本 PR（分支 `claude/docs-sync-20261130`） |

## 論文素材

論文與研究紀錄先以 [CODE_DOC_MAP.md](CODE_DOC_MAP.md) 為起點（模組 → 規格章節 → 評估文件）；各章節的素材對應待第二次以後的檢索補上。報告素材另見 [#479](https://github.com/Polalalabear/amidst/issues/479)。
