# 整理總帳（盤點／刪除／搬移／更新／新增）

> **唯一紀錄**（D409，使用者 2026-11-27）：專案整理的盤點、刪除、搬移、更新、新增，全部記在這一份文件，不另開 SWEEP 或盤點檔。以後要整理，或遇到「某個檔案、分支、資產去哪了」這類相依問題，**先查本檔再動手**，不要重新翻 repo、issue 或 `local/`。
>
> - **怎麼用**：找舊路徑看 §1（對照表）；查做過什麼看 §2（執行紀錄）；查還沒做的看 §3（目前盤點）和 §4（待辦）。
> - **怎麼寫**：每次整理做完，在 §2 最上面加一列，寫日期、決策、PR／commit、做了什麼、證據。搬移或刪除了路徑，同時在 §1 補對照。盤點結果更新到 §3，做掉的待辦從 §4 移到 §2。只追加、不改寫舊列；舊列有錯，在後面補一列「更正」。
> - **規則**：刪除分支、檔案或資產都要使用者明確授權，並由使用者在自己的終端機執行（AGENTS.md）；存有證據的分支保留；有 authority pin 的檔案不搬，必要時重新登記 pin。
> - 2026-11-27 以前的檢索紀錄 [`SWEEP_D319_PASS1_20261119.md`](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/index/SWEEP_D319_PASS1_20261119.md) 保留原樣，結果摘要列在 §2。

## 1. 路徑對照（舊位置 → 現在位置）

| 舊路徑 | 現在位置 | 動作 | 依據 |
| --- | --- | --- | --- |
| `docs/agents/COORDINATOR_HANDOFF_<日期>.md`（20261025、20261026、20261115、20261116、20261117、20261118、20261122、20261123、20261123b、20261123c、20261124、20261124b、20261126、20261127，共 14 份） | [`docs/history/COORDINATOR_HANDOFFS_20261025_20261127.md`](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/history/COORDINATOR_HANDOFFS_20261025_20261127.md) 的 `#h<日期>` 段落（全文） | 合併後刪除原檔 | D408，[#757](https://github.com/Polalalabear/amidst/pull/757) `ba7f74f6` |
| `docs/agents/COORDINATOR_HANDOFF_20261027.md` | 原位（authority pin A5），只把連到 10-25、10-26 的連結改指向合併文件，pin 已重新登記 | 更新 | D408，#757 |
| `docs/agents/{OFFICE_DEMO_MVP,OFFICE_DEMO_PLAN_20261101,OFFICE_DEMO_SCRIPT,OFFICE_DEMO_TASKS,K1_BLOCKERS_DECISION_20261016}.md` | `docs/archive/office/` 同名 | 搬移 | D408，#757 |
| `screenshots/d128_w_a5_*.png`（3 張） | `docs/history/screenshots/` 同名 | 搬移 | D408，#757 |
| `docs/index/CODE_DOC_MAP.md` §3（其他套件）、§4（D319 處理結果） | [`docs/index/CODE_DOC_MAP_INACTIVE.md`](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/index/CODE_DOC_MAP_INACTIVE.md) | 拆出 | D408，#757 |
| `local/` 下 D394 清單的項目（uv 快取、pytest 暫存、PR 預覽 checkout、e3 preflight v1／v2、D115 原始 run、r004 八鏡頭原始 PNG、第一版 baseline 原錄製、demo-owned 舊驗證截圖、D133 proxy、P1 clean-room、office-canonical、舊 PR／relock 證據） | **已永久刪除**，文件裡引用的 SHA 收據已經核對不到原檔 | 刪除 | D394；清單 LOCAL `local/evidence/local-necessity-20261127/`（`SHA256SUMS` 的 SHA-256 `fcf339190c5de70eabd97624e482cf41df22f039f7357f54c0c700c1b4b18fd2`），腳本 `local/evidence/delete-20261127/delete.sh`（SHA-256 `e835eac9…6dfe`） |
| `docs/operations/{CLAUDE_INITIAL_HANDOFF,D131_459_MAC_CORE_PREVIEW,D131_464_LOCAL_REVIEW_PAGE,D139_CLASS_COUNTS_AND_REVIEW_20261108,DEMO_UI_F_LIVE_TRACKING_20261102,FEAT5_UIF_INTEGRATION_20261103,FEAT6_RESPONSE_V2_INTEGRATION_20261102,PR487_REVIEW_FIXES_20261108,TEAM_EVAL_PACK_20261102,UI05_P1_SCOPE_DIAGNOSIS_20261102}.md`＋`{DEMO_UI_F_BROWSER_COMPOSITION_20261102,UI05_P1_SCOPE_AUDIT_20261102}.json`（10 md＋2 json） | `docs/archive/operations/` 同名 | 搬移 | D448，#843 |
| `docs/engineering/{CONTROLLED_SCENE_BACKEND_BATCH2_20261020,CONTROLLED_SCENE_BACKEND_FIRST_BATCH_20261018,WORKBENCH_AUDITORIUM_DISPLAY_REPAIR,WORKBENCH_OFFICE_DEMO_VISUAL_ACCEPTANCE}.md`（4 份） | `docs/archive/engineering/` 同名 | 搬移 | D448，#843 |
| `local/evidence/` 149 項、`local/data/demo-owned-v1/models/ollama/`、`~/amidst-scratchpads/` | 已刪（約 5.0 GiB）；逐項清單（文件 SHA-256 `2d1282321902d8f8f8bd2fb38b8e53fc8326e2a63bbb6270bc6eaeb61230dd96`）與理由見 [`LOCAL_DELETION_RECORD_20261130.md`](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/index/LOCAL_DELETION_RECORD_20261130.md) | 刪除 | D448 |
| `docs/operations/{DEMO_8785_PIN_85bdf6ce_20261129,DEMO_8785_RESTART_20261129,DEMO_PIN_GATE_D422_20261129,AC1_AC8_PIN_5727FC9A_20261127,DEMO_8785_UPDATE_PLAN_20261115,DEMO_8785_UPDATE_PLAN_20261117,GATE_PIN_20261124}.md`＋`demo_update_20261117/receipt.json`（7 md＋1 json） | `docs/archive/operations/` 同名；現行紀錄改為 [`DEMO_8785_PIN.md`](../operations/DEMO_8785_PIN.md)；逐項見 [`ARCHIVE_20261027.md`](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/archive/ARCHIVE_20261027.md) §9 | 搬移 | [#849](https://github.com/Polalalabear/amidst/issues/849) |
| `docs/operations/{LOCAL_FOLDER_FINALIZE_20261115,DEMO_RUNBOOK_20261104}.md`（2 份） | `docs/archive/operations/` 同名；見 [`ARCHIVE_20261027.md`](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/archive/ARCHIVE_20261027.md) §10 | 搬移 | D453，[#847](https://github.com/Polalalabear/amidst/issues/847) |
| `local/evidence/tracker-open-vlm-full-20261205/colab_outputs/qwen25vl_full_outputs.zip`（原 HTTP 404 回件） | 同一 `colab_outputs` 下的 `failed/qwen25vl_full_outputs.zip`，原檔名現放成功全量回件 | 保留原回件並校正入口 | [#995](https://github.com/Polalalabear/amidst/issues/995)，舊檔 SHA-256 `8388985bd7597a71823b0cfc5dfa0cedcf816fb8ef65170eb26af5e72de634b0`，兩版見 §3.9 |

D91 時期（2026-10-27）的封存是**原地加檔頭、不搬**，清單在 [`docs/archive/ARCHIVE_20261027.md`](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/archive/ARCHIVE_20261027.md) §1–§6；D408 的搬移也記在同一份的 §7。

## 2. 執行紀錄（新的在上）

| 日期 | 決策 | PR／commit | 動作 | 內容與證據 |
| --- | --- | --- | --- | --- |
| 2026-12-06 | [#995](https://github.com/Polalalabear/amidst/issues/995) | [#954](https://github.com/Polalalabear/amidst/pull/954)、[#944](https://github.com/Polalalabear/amidst/pull/944) | 盤點＋回件入口校正 | Qwen 成功、失敗兩件各自保留，WP5 舊 ZIP 備份。§3.9 記實際路徑、SHA-256 和新候選，預覽後使用者已清掉 8 個副本與 3 個工作目錄。D521 由 [#994 §9](https://github.com/Polalalabear/amidst/blob/005f44bcfda714291a5e0f1f100d295f08a71fdd/docs/index/CLEANUP_LEDGER.md#9-2026-12-06-d521-刪除977) 記錄，11 個 LOCAL 已核對不在原位，兩個 Git 路徑以 #994 的變更為準。 |
| 2026-12-05 | [#973](https://github.com/Polalalabear/amidst/issues/973) | [#954](https://github.com/Polalalabear/amidst/pull/954) | 唯讀盤點＋導覽更新 | §3.8 記核定 checkout、四個工作副本與 LOCAL 分區的用途、依賴、可重建快取和待交接項；§4 記後續核對條件。文件首頁按系列連到既有導覽、CSV／JSON。此次未刪除、搬移或換 pin。 |
| 2026-12-05 | 使用者指定同步 CI 與索引 | [#954](https://github.com/Polalalabear/amidst/pull/954) | 盤點＋更新 | 核對開放清單、修正進度導覽並連結研究入口。CI 依 PR 當前提交查核，快照放 #93。暫存 clone 優先沿用同一分支的乾淨副本及既有環境，核對遠端提交、未提交檔與唯一證據後再列為可回收。此次未刪除檔案、分支、凍結依賴或原始資產。 |
| 2026-11-30 | 使用者 2026-11-30（#854） | [#854](https://github.com/Polalalabear/amidst/issues/854) 的 PR（`claude/docs-sync-20261130`） | 更新 | 當日合併（#846、#848、#850–#853）後的內文同步：追蹤架構三份文件併入第 0 階段結果；索引、`docs/README.md`、`Q1Q5_PROGRESS.md`、三份 E8 重現文件、`REPRODUCE_LINUX_MACOS.md`、`EXP_RUN_732_20261127.md`、`E8_GPT_PART1_DESIGN_20261128.md`、`report/paper/README.md` 的本機現況附註；`LOCAL_DELETION_RECORD_20261130.md` §3.5 加更正二（E3 14 段影格漏列，重產中）；追蹤架構兩個分岔改記為 D456 已決定；`report/data/build_data.py` 更正 `evidence_index.csv` 已刪或找不到的列（另加 E3 GT 重建檔一列）。沒有刪除或搬移任何檔案。核對時發現 `$AMIDST_ARTIFACTS/e8-run-20261128-r1/`（E8 r1 原匯出）與 `local/evidence/cx-e6-717-20261124/` 在本機找不到，兩者都不在 D448 刪除清單（無法重建；移除時間 `UNKNOWN`） |
| 2026-11-30 | D453、D454 | [#847](https://github.com/Polalalabear/amidst/issues/847) 的收尾 PR（`claude/feat-demo-pin-tidy`） | 搬移＋更新 | 8785 換 pin 到 `f382d9ba`（D454，gate `local/evidence/gate-pin-20261130-f382d9ba/`，`RESULT.txt` SHA-256 `77c91874c30f34fae2e46e7affbdfb3ed50e7b6efe62a2b7771608897258ab52`）；舊 pin 檔備份 `local/demo-pin.85bdf6ce.bak.json`（SHA-256 `e9634938b1cdfe8d892aa3a6176afee2f2fe3b98f21aef291ea4cdc56c370617`）。再封存 2 份舊操作文件（沒有刪除）。上一次 gate `gate-pin-20261129-85bdf6ce` 保留 |
| 2026-11-30 | 使用者 2026-11-30 同意（#849） | [#849](https://github.com/Polalalabear/amidst/issues/849) 的 PR（`claude/feat-demo-pin-tidy`） | 新增＋搬移＋更新 | 換 pin gate 腳本化（`scripts/demo_gate.py`、`configs/demo_gate_v1.json`、`tests/operations/test_demo_gate.py`）；8785 pin 紀錄併為一份 [`DEMO_8785_PIN.md`](../operations/DEMO_8785_PIN.md)；7 份逐次收據＋1 json 搬到 `docs/archive/operations/`（沒有刪除）；`DEMO_INDEX.md`、`RED_B1_DEMO_20261129.md`、`LOCAL_LAYOUT_D171.md` 改連到該檔 |
| 2026-11-30 | D448 後續更正（協調者派工） | [#734](https://github.com/Polalalabear/amidst/issues/734) 後續 PR（`claude/feat-report-sync`） | 更新 | `LOCAL_DELETION_RECORD_20261130.md` §3.5 補記 E3 GT 被 E8 重評依賴與重建檔（沒有刪除或搬移任何檔案）；`Q1Q5_PROGRESS.md` 補列 #839–#851 |
| 2026-11-30 | D448（使用者指示：大整理） | [#843](https://github.com/Polalalabear/amidst/issues/843) 的 PR（`claude/feat-repo-tidy`） | 刪除（LOCAL，協調對話已執行）＋搬移＋更新 | 刪除紀錄文件 [`LOCAL_DELETION_RECORD_20261130.md`](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/index/LOCAL_DELETION_RECORD_20261130.md)（約 5.0 GiB）；`check_demo_dependencies.py` 對已刪 ollama 模型記 `SKIPPED_NOT_EXECUTED`；`configs/reproduce/artifact_manifest_v1.json` 標 e3 兩包與 neon-datapack 已刪；搬 14 份已封存文件到 `docs/archive/{operations,engineering}/`；索引（README、CODE_DOC_MAP、DEMO_INDEX）以程式碼重查，核對 commit 見各檔頭。刪除候選表見 PR 描述（等使用者看過才合併） |
| 2026-11-28 | D409、D420 | [#799](https://github.com/Polalalabear/amidst/issues/799) 的 Draft PR | 唯讀盤點 | §3.7 記錄文件、程式碼、本機資產與針對性測試。264 項資產，18 個初步候選尚待用途核對，5,650,440,038 邏輯 bytes 同內容副本。 |
| 2026-11-27 | D411 | [#764](https://github.com/Polalalabear/amidst/pull/764) `c96196cb`；本總帳 PR `claude/docs-ledger-progress-d411` | 新增＋更新 | #720 換 pin 後 AC1–AC8（子 session ac720-acceptance，Sonnet，零付費、無頭）：AC8 通過、AC6 未通過、AC5 RULE_ONLY 通過（Agent 未驗證）、其餘部分通過；紀錄 `docs/operations/AC1_AC8_PIN_5727FC9A_20261127.md`，LOCAL `local/evidence/ac-720-20261127/`（`SHA256SUMS` SHA-256 `5e53b7d9171764f7c59a75af5a3e1b0a770bf84fc5e67bbb01f7102c3e5ebb04`）。#720 關閉；後續 issue #770（AC2 絕對時鐘解析）、#771（AC3／AC4 目標框）、#772（AC6 審核面板）、#773（AC7 B-05 hash）。#93 本文：8785 收尾、LIVE 第二段、est_xy＋8CAM 三列改寫，新增 #762、#770–#773 五列 |
| 2026-11-27 | D411 | [#761](https://github.com/Polalalabear/amidst/pull/761) `16a35980` | 更新 | #633 tokens 鏡像部分退役：`ab_flow.test.mjs`、`ab_menu.test.mjs`、`n6_ceiling_compare.mjs` 改讀正本 `frontend/workbench-v2/tokens.css`；鏡像 `frontend/live-mode/src/tokens.css` **保留**，因為 E3 凍結錄製器 `scripts/evaluation/e3_cases/record.mjs` 從 `frontend/live-mode/src/` 讀它，而 `record.mjs` 的 SHA 釘在 `configs/evaluation/e3_reappearances_v1.json`；`tokens-css-mirror.test.mjs` 改寫理由並加來源檢查。要刪鏡像，得等 E3 凍結解除或重新登記。#633 關閉 |
| 2026-11-27 | D411 | — （GitHub issue） | 更新＋新增 | #594 關閉（D302 只要求加一個 8CAM run，A4-1-8CAM、B4-1-8CAM 已由 #623 交付）；B-05、r005 8CAM 沒有素材，另開 #762（`owner:codex`、`deferred`） |
| 2026-11-27 | D413、D414（E6 協調對話請託） | — （#93 本文） | 更新 | #754 合併（`54df53d8`）後同步 #93 本文：更新行、FEAT-EXP-RUN、FEAT-REPORT、FEAT-LIVE-FINISH（#675：D414 預設規則，Agent 選項等 #727）、E6-2（#721 已關閉）；其他內容沒動 |
| 2026-11-27 | D410（使用者指示） | — （GitHub issue 與標籤）；本總帳更新在 PR `claude/docs-cleanup-ledger-d410` | 更新 | 大整理第 2 步提前：關閉 #717（#723）、#718（#726）、#719（#724）、#710（#714）、#700（gate r5，pin `5727fc9a`）、#612（#623＋#714）、#729（#738）、#659（not planned，併入 #734），每個都留言寫明完成處並清掉狀態標籤。#720、#594、#633 核對後還有未完成項目，留言說明後保持開啟（§3.1.1）。標籤：#733 `ready`＋`in-progress` → `deferred`；#728 `ready` → `deferred`；#740 加 `deferred`（三者依 D407 延後）；#734 移除 `ready`；#732 `owner:codex` → `owner:claude`（D396）；#594 移除 `needs-claude-review`；#479 移除 `pull:ready`；#675 `blocked-user` → `blocked`（卡在 E6 選組，不是等使用者）。開著的 issue 29 → 21 |
| 2026-11-27 | D410 | — | 更正 | 下一列（D409）的「本 PR」是 [#758](https://github.com/Polalalabear/amidst/pull/758)，merge `285ab8cb` |
| 2026-11-27 | D409 | 本 PR | 新增 | 建立本總帳；§3 是全專案大整理的盤點（只讀，main `ba7f74f6`） |
| 2026-11-27 | D408（使用者指示） | — （GitHub 標籤） | 更新 | 已關閉 issue 移除狀態標籤：`in-progress` 17 個（#577–#660）、`ready` 46 個、`blocked` 25 個、`needs-auth` 1 個；複查後四種都是 0 個。#742 的 `in-progress` 在同一天先移除 |
| 2026-11-27 | D408 | [#757](https://github.com/Polalalabear/amidst/pull/757) `ba7f74f6`（issue #756） | 刪除＋搬移＋新增＋更新 | 刪 14 份舊交接（全文已併入合併文件）；搬 5 份 Office 文件、3 張截圖；新增 `COORDINATOR_HANDOFFS_20261025_20261127.md`、`CODE_DOC_MAP_INACTIVE.md`；`docs/README.md`、`CODE_DOC_MAP.md` 只留現行導覽；`ARCHIVE_20261027.md` 加 §7 對照；CLAUDE.md、20261027 交接的 pin 重新登記 |
| 2026-11-27 | D407 | [#755](https://github.com/Polalalabear/amidst/pull/755) `84dbbc44` | 更新 | 交接指向改為 20261127b（CLAUDE.md、AGENTS.md、`docs/README.md`）；`Q1Q5_PROGRESS.md` 補到 #755；CODE_DOC_MAP 加 E6／E7、報告、重現包；pin 登記 |
| 2026-11-27 | D407 | — （#93 本文） | 更新 | 工作清單同步；`real-e2e.mjs` 多畫面格數列關閉（已由 #709 `579b431a` 與 #700 gate r3–r5 涵蓋） |
| 2026-11-27 | D394 | — （本機） | 刪除 | `local/` 約 8 GB，使用者執行 `delete.sh`，清單見 §1 最後一列；之後的 #729 盤點（LOCAL `local/evidence/cl-inventory-729-20261127/`，`MANIFEST.sha256` 的 SHA-256 `f20319cc7f34b273b4beffd40bd3d8c5381b1dfd8995f8b8b385bdce81fa0a54`）結論是剩下的可刪項目只有約 9.6 MB |
| 2026-11-19 | D319／D338 | [#632](https://github.com/Polalalabear/amidst/pull/632) `7ef1426b` | 盤點＋更新 | 第一輪檢索 `SWEEP_D319_PASS1_20261119.md`；處理結果見 `CODE_DOC_MAP_INACTIVE.md`（原 CODE_DOC_MAP §4） |
| 2026-10-27 | D91 | #263 | 封存（原地） | 91 份歷史文件加「已封存」檔頭，清單在 `ARCHIVE_20261027.md` |

## 3. 目前盤點（D409；2026-11-27，main `ba7f74f6`）

依據 #93 D408 第 6 點：目前的大工作（E6 結果、E7、報告）**完成後**才開始大整理，GitHub 和本機要一起更新。本節只盤點、不執行；數字取自 2026-11-27 的 `gh`、`git ls-files` 和 `du`。執行時照 §3.6 的順序做，做完一項就移到 §2。

### 3.1 GitHub issue（D409 盤點時開著 29 個；D410 關 8 個後是 21 個；2026-11-27 晚上新開 #762、#765–#773 等之後是 26 個）

#### 3.1.1 工作已合併、issue 還開著

**全部處理完畢。** D410 關 8 個（#717、#718、#719、#710、#700、#612、#729、#659）。D411 關 #633（#761 部分退役）、#594（D302 已滿足，B-05／r005 8CAM 另開 #762）、#720（AC1–AC8 已跑，#764；後續 #770–#773）。#721 由 E6 協調對話在 #754 合併後關閉。細節見 §2。

#### 3.1.2 等主線（E6／E7）
- #732（FEAT-EXP-RUN，執行中）、#734／#730（報告）、#727（E7，使用者在 Colab 跑）、#675（LIVE Agent 預設設定，等 E6 選組）、#735（FEAT-LIVE-FINISH，只剩 #675）。

#### 3.1.3 延後或 blocked
- D407 延後：#733、#728、#740（重現包）。
- blocked：#566、#574（等 R2 #589）、#589、#672（等 #676）。
- 開著但沒有狀態標籤：#676（LIVE bug）。

#### 3.1.4 常設
- #93（任務板）、#674（更新紀錄）、#479（報告 epic）。#479 和 #734 的範圍重疊，大整理時決定是否把 #479 併進 #734。

#### 3.1.5 開著的 issue 上不一致的標籤

D410 已全部修正，見 §2；複查後開著的 issue 上 `ready`＋`in-progress` 並存、`needs-claude-review`、`blocked-user`、`pull:ready` 都是 0 個。repo 裡 `needs-claude-review`、`blocked-user`、`pull:ready`、`pull:waiting` 這幾個標籤定義本身還在，要不要刪留到大整理決定。

### 3.2 PR
開著的只有 #754（E6 結果紀錄骨架，Draft，等 E6 協調對話回填）。不需要整理。

### 3.3 遠端分支（27 支）與 tag

| 類別 | 分支 | 建議 |
| --- | --- | --- |
| 已全部合併（main 上沒有缺的 commit，PR 皆 MERGED） | `claude/docs-handoff-20261123`、`claude/feat-ci-live`、`claude/feat-demo-fixes`、`claude/feat-e3`、`claude/feat-e3-run`、`claude/feat-e5`、`claude/feat-f5-paper`、`codex/feat-apiguard-cache`、`codex/feat-e3-figures`、`codex/feat-f4-recompute`、`codex/feat-h6-8cam`、`codex/feat-live-agent`、`codex/feat-live-fixes`、`codex/feat-live-style`、`codex/feat-support-data`、`codex/feat-workbench-8cam`、`codex/fix-live-state-fixture`（17 支） | 刪除候選（D249：已合併的直接刪，不另打 tag）。由使用者執行刪除 |
| 比 main 多 1 個 commit | `claude/docs-handoff-20261124`：`c37a0cc4`，在 #712 合併 44 秒後才推上去，只改了 `COORDINATOR_HANDOFF_20261124.md`。這份交接已在 #757 併入 `docs/history/COORDINATOR_HANDOFFS_20261025_20261127.md`，**這個 commit 的內容不在 main 上** | 先決定要不要把 `c37a0cc4` 的差異補進合併文件的 20261124 段落，之後再刪分支 |
| 存有證據，保留 | `claude/feat-e4`（3 個 commit：E4 預登、實作、停止紀錄；D388 決定保留）、`archive/amidst-claude-wip-20261109`、`archive/finalization-uncommitted-20261109`、`archive/canonical-uncommitted-20261109`、`archive/local/codex/controlled-scene-real-v2-2a`、`archive/local/phase1/physical-policy-approval` | 保留；或改打 `archive/*` tag 後刪分支（要使用者決定） |
| 進行中 | `claude/feat-exp-run`（#754） | 等 E6 結果 PR |
| 固定 | `main`、`mainline/q1q5`（凍結在 `8c741451`） | 保留 |

tag 共 47 個（`archive/*`），保留。

### 3.4 本機 `local/`（12 GB；磁碟剩 16 GiB）

| 資料夾 | 大小 | 說明 |
| --- | ---: | --- |
| `local/data` | 6.0 GB | 最大的幾項：`demo-owned-v1` 2.6 GB（8785 demo）、`r004-4actor-natural-walk-eightcam-20261114` 1.8 GB（8CAM）、`r004-cx7r-20261104-01a19f8b` 1.0 GB、`q1q5-dynamic-baseline-v1_20261025` 442 MB、`live-assets-20261115` 71 MB（8791／8785 的 3D 資產） |
| `local/evidence` | 5.1 GB（187 項） | 最大的幾項：`neon-datapack-20261126` 1.6 GB（E7／報告的資料來源）、`e3-reappearances-20261122` 947 MB、`e3-652-20261122` 651 MB、`e6-formal-det-20261127` 504 MB、`coordinator-20261109` 126 MB、`e6-formal-20261127` 118 MB、`e7-colab-pack-20261127` 115 MB、`gate-pin-*` 4 份共約 209 MB |
| `local/runtime` | 238 MB | `live-main` 是 8791 的執行目錄，不能動 |
| `local/manifests`、`archive`、`logs` | 57 MB、69 MB、0.1 MB | 有引用（見 #729 盤點） |

- 既有盤點：LOCAL `local/evidence/cl-inventory-729-20261127/`（MANIFEST SHA-256 `f20319cc7f34b273b4beffd40bd3d8c5381b1dfd8995f8b8b385bdce81fa0a54`；`inventory.json`、`DELETE_LIST.md`、`deletable_candidates_xref.json`）。那次的結論是 77 個可刪候選裡有 59 個其實有被引用，最確定可刪的只有 9 項、約 9.6 MB；D394 已經清過一次。
- 大整理時建議：
  1. E6 結果 PR 合併後，先用 `scripts/inventory_local_assets.py` 重新盤點一次，再做 GitHub 引用反查，流程照 cl-inventory-729。
  2. E6 的所有輸出（`e6-*`）、E7 的上傳包、`neon-datapack`、gate r5 都要保留。舊的 gate 資料夾（`gate-pin-20261123`、`gate-pin-20261124-r3`、`gate-pin-20261127`）是壓縮封存的候選，前提是確認文件引用的 SHA 都還能查到。
  3. 刪除流程照 CLAUDE.md：Haiku 盤點 → Sonnet 逐項技術核對 → Opus 讀原始證據後決定 → 使用者執行刪除。

### 3.5 repo 內的文件與資料夾

- `git ls-files`：tests 681、docs 654、data 505、src 424、scripts 342、frontend 304、configs 138、human_review 95、report 16、notebooks 3。
- `docs/**/*.md` 依引用分類：「現行」表示被 history／archive／SWEEP／PROGRESS／provenance 以外的檔案引用；「封存檔頭」表示前 600 字內有已封存、已被取代或放棄的字樣。

| 資料夾 | 現行 | 無現行引用 | 已有封存檔頭 |
| --- | ---: | ---: | ---: |
| `docs/engineering` | 31 | **37** | 50 |
| `docs/operations` | 58 | 7 | 23 |
| `docs/evaluation` | 48 | 3 | 2 |
| `docs/specs` | 5 | 0 | 10 |
| `docs/research` | 1 | 0 | 12 |
| `docs/contracts` | 12 | 0 | 4 |
| `docs/history` | 11 | 6 | 0 |
| 其他（agents 7、design 4、index 5、paper 1、report 1、archive 6、根目錄 5） | — | — | — |

- **無現行引用的 47 份**（不含 history）是封存搬移的主要候選：
  - `docs/engineering`：`ARCHITECTURE_GUARD_20261102`、`CQ27T_HANDOFF_PACK_CHECKER_20261029`、`CQ27_YYIN_MAIN_PACK_20261029`、`CQ28_YYIN_REVIEW_PACK_20261030`、`CQ37_LONG_TIMELINE_20261030`、`CQ42T_DEMO_CHECKERS_20261031`、`CX7T_EVENT_BUNDLE_CHECKER_20261029`、`CX8T_BASELINE_FREEZE_CHECKER_20261029`、`D127_412_ARGON_411_REVIEW_20261104`、`D127_413_SPEED_INCREMENT_REVIEW_20261104`、`D127_418_STATIC_PREVIEW_V2_20261105`、`D127_418_STATIC_SCENE_20261105`、`D127_420_ARGON_411_SPLIT_MAPPING_20261104`、`D129_457_R005_GRAPH_LOADER`、`D129_464_R005_DETECTION_PROBE`、`D78_ENGINEERING_RECEIPT`、`FEAT1_BASELINE_INTEGRATION_20261102`、`LIVE_FAR_TARGET_619_20261119`、`P1_REPORTED_GAP_DIAGNOSIS_20261027`、`Q1Q5_AB_GAP_REVIEW`、`Q1Q5_BASELINE_ACCEPTANCE`、`Q1Q5_BASELINE_INTEGRATION`、`Q1Q5_EVENT_MODES_EXPERIMENT`、`Q1Q5_LINKED_ACCEPTANCE`、`Q1Q5_MERGED_REVIEW_NOTES_20261027`、`Q1Q5_PLAYBACK_CONTINUITY`、`Q1Q5_RESPONSE_V2_CONSUMER_COMPATIBILITY`、`Q1Q5_REVIEW_403_DIAGNOSIS_20261103`、`Q1Q5_REVIEW_CLOSEOUT`、`Q1Q5_REVIEW_FIXES_20261026`、`Q1Q5_SCOPE_PINS_RC4_20261027`、`R004_A4B4_SCRIPT_FREEZE_20261029`、`R004_A4_1_SCRIPT_DRAFT_20261027`、`R004_B4_1_SCRIPT_DRAFT_20261027`、`R004_BUILD_RECEIPT`、`R004_GRAPH_CHECK`、`R004_RUN_CLOCK_DECLARATIONS_20261026`。
  - `docs/operations`：`CODEX_W_SUPPORT_20261124`、`ISSUES_AND_FIXES_20261115`、`LOCAL_FOLDER_FINALIZE_20261115`、`LOCAL_LAYOUT_D171`、`Q1Q5_QUERY_ALIAS_458_HANDOFF`、`Q1Q5_RC3_RERECORD`、`YYIN_S2_V0_PILOT_20261102`。
  - `docs/evaluation`：`LIVE_OUTDOOR_COVERAGE_GAP_630_20261120`、`Q4_PRESENCE_EVAL_V1`、`live_mode_adjudication_20261116/COLAB_REPORT`。
  - 限制：只用檔名比對，沒有逐份讀內容。同名 JSON 收據、authority pin 和 CI 檢查的引用，都要在搬之前逐份核對（照 D408 的做法：`git grep -F`、pin、連結檢查）。
- 已有封存檔頭的 101 份（engineering 50、operations 23、specs 10、research 12、contracts 4、evaluation 2）：D91 規定原地加檔頭。大整理時可以照 D408 的做法搬到 `docs/archive/<領域>/`，附舊路徑對照表；有 authority pin 的不搬。
- `data/`（505 檔、95 MB：finalization 196、engineering 167、scene_audit 66、reports 32、mock 30）和 `human_review/`（95 檔、3.6 MB）：都是 Phase 1／2 時期的東西，但 `src/` 和 `tests/` 還有引用（例如 `src/amidst/reviewed_input_hydration.py`），要先做程式層級的引用審查，屬於程式整併，不是單純搬文件。
- `docs/` 根目錄的 3 個符號連結和 `PHASE1_*` 兩個檔案都有程式或資料引用，不動。
- 大整理收尾時要一起更新：`docs/operations/Q1Q5_PROGRESS.md` 補列、`docs/index/CODE_DOC_MAP.md` 與 `CODE_DOC_MAP_INACTIVE.md`、`docs/README.md`、`docs/archive/ARCHIVE_20261027.md` 的對照表。

### 3.6 建議執行順序（大工作完成後）

1. **觸發條件**：E6 結果 PR（#754）合併、#732 回填完成、E7 分析完成、#734 報告數字補上。
2. **GitHub**（Haiku 執行、協調者核對）：~~關閉 §3.1.1 的 issue、修正 §3.1.5 的標籤~~（D410、D411 已做完）；#93 工作清單改為只列現行工作。
3. **分支**：協調者寫好一條刪除指令（17 支已合併分支），使用者執行；`claude/docs-handoff-20261124` 先處理 `c37a0cc4`；archive 類的分支由使用者決定保留或改成 tag。
4. **`local/`**：照 §3.4 的流程重新盤點、核對、決定，由使用者刪除。
5. **文件**：照 §3.5，以 D408 的做法分批搬移，每批一個 PR，附對照表、pin 重新登記、連結檢查。
6. **收尾**：更新 PROGRESS、CODE_DOC_MAP、README 和交接文件，並在 #93 記決策、在 #674 追加一則。

### 3.7 文件、程式碼與本機資產唯讀盤點（2026-11-28）

`main` 基線為 `7dbd2ac084600a86b03710cb9eedd6647667c078`。依使用者指示完成盤點與現行基線的針對性測試。#794、#796、#798 當時待 Claude 審查，跳過其後續變更。#781 等 #785 合併。零付費，未執行模型推論或瀏覽器互動。 [#799](https://github.com/Polalalabear/amidst/issues/799)

#### 本機資產

現行工具在 `local/` 找到 264 項、301,609 筆檔案項目、13,201,742,587 邏輯 bytes。13 個頂層資產包有保護標記，GitHub 與 Git 分支引用查詢均完成，輸出未截斷。 [盤點工具](../../scripts/inventory_local_assets.py)

| 工具分類 | 項目 | 檔案項目 | 邏輯 bytes |
| --- | ---: | ---: | ---: |
| `KEEP` | 188 | 282,067 | 12,844,429,853 |
| `DELETABLE_CANDIDATE` | 49 | 1,063 | 100,028,742 |
| `UNCERTAIN` | 27 | 18,479 | 257,283,992 |

- 補查 76 個工具未判為 `KEEP` 的項目，涵蓋 799 份 issue／PR 本文、4,386 則留言、`origin/main` 與 6 個開啟 PR 的精確 head。49 個初步候選中，31 個有額外名稱線索（54,752,000 bytes），18 個在兩次掃描皆無命中（45,276,742 bytes，仍待核對）。名稱線索包括可能無關的一般檔名，並逐項列於候選複查表。 [#740](https://github.com/Polalalabear/amidst/issues/740)
- 已人工確認三個原列候選的用途。`e8-smoke-20261128` 對應 E8 smoke 的 Colab 包，`e6-rn-old16-20261127` 是 E6 R-N 預設輸入，`e7-colab-pack-pertick-20261127` 是 E8 仍引用的逐 tick 請求包。 [E8 重現文件](https://github.com/Polalalabear/amidst/blob/f6f70f7cb361da6009893a5f40af0e1ddadf2649/docs/operations/E8_REPRO_20261128.md#L124) [E6 腳本](https://github.com/Polalalabear/amidst/blob/f6f70f7cb361da6009893a5f40af0e1ddadf2649/scripts/experiments/run_all.sh#L154) [E8 設計](https://github.com/Polalalabear/amidst/blob/f6f70f7cb361da6009893a5f40af0e1ddadf2649/docs/evaluation/E8_DESIGN_V1.md#L50-L67)
- 逐檔 SHA-256 掃描涵蓋 301,607 個一般檔案路徑，略過 138 個 symlink 及兩個 FIFO。一個執行中的 gateway 狀態 JSON 在讀取時變動，已跳過雜湊。找到 2,052 組 hardlink（合計 2,052 個額外名稱），另有 20,566 組跨 inode 同內容檔案（18,028 組跨資產包），合計 231,882 個額外 inode、5,650,440,038 邏輯 bytes。PNG／JPEG 約占這個量的 91.5%，不少是不同時間點或資產包所需的影格。磁碟可回收位元組未量測，原始資產、路徑與收據皆未更動。

#### 程式碼

掃描 3,189 個 tracked 路徑。全檔相同的 Git blob 有 41 組（含非程式檔）。1,554 個程式／介面檔案與 3 份 notebook 的 22 個程式碼 cell 納入掃描。Python AST 找到 72 組相同函式，跨檔正規化文字則找到 241 組重複區塊（Python 226、JavaScript 4、HTML 11）。兩種偵測可命中同一段，語意重複仍需核對呼叫點。

| 檢視項目 | 目前判定 |
| --- | --- |
| Workbench v2 `hms`、`windowText` 與三個顯示文字常數 | 兩套現行實作在 182 組輸入和 3 個常數對照均一致，屬顯示層重複。 [track-map](../../frontend/workbench-v2/track-map-model.mjs) [topdown](../../frontend/workbench-v2/topdown-model.mjs) |
| Workbench v2 `playbackBounds` | app 組合 Q1、Q2、core 等資料，UI shell 僅處理 core track 路徑，保留各自呼叫範圍。 [app](../../frontend/workbench-v2/app.mjs) [UI shell](../../frontend/workbench-v2/ui-shell.mjs) |
| 暴力配對與索引式相機關聯 | 重複區塊最多 106 行，測試亦有 268 行相同，兩套入口和候選配對的驗證條件有差異。 [association](../../src/amidst/engineering/association.py) [local association](../../src/amidst/engineering/local_association.py) [tests](../../tests/engineering/test_local_association.py) |
| 資料包 `frozen_scan_view` | 38 行 AST 相同。獨立 verifier 依契約只用 Python 標準函式庫，因此保留獨立入口。 [verifier](../../scripts/check_handoff_pack.py) [資料包](../../src/amidst/q1q5/team_eval_pack.py) |
| 歷史 Blender 素材版面和 r004 稽核腳本 | 版面有 141 行重複，r004 腳本共用型態的軌跡檢查約 47 行。兩邊各有獨立入口，這次只有查讀。 [association media](../../src/amidst/workbench/blender_association_media.py) [physical media](../../src/amidst/workbench/blender_physical_media.py) [四人稽核](../../scripts/audit_r004_4actor.py) [自然步行稽核](../../scripts/audit_r004_natural_walk_endpoints.py) |

#### 文件與驗證

- 核對 419 個 tracked Markdown 路徑，其中 291 份現行、125 份歷史、3 個指向受版控正本的 symlink。2,056 個 repo 相對連結中，現行文件 11 筆找不到目標，集中在人工審核 README 的 10 個本機預覽，均未出現在 checkout 且在忽略規則內。歷史文件 22 筆缺相對目標。189 個可解析的本機 Markdown 片段中，有 14 筆歷史來源連結未被近似錨點解析器匹配。外部網址只核對派工相關 issue／PR。 [人工審核 README](../../human_review/README.md) [忽略規則](../../human_review/.gitignore)
- `Q1Q5_PROGRESS.md` 在基線是 #783 的快照。協調 PR #791 的 guard 報 `AUTHORITY_CHANGED`／`AUTHORITY_DRIFT`，狀態與 pin 由原負責線處理。這次的文件變更只有本總帳。 [進度總表](../operations/Q1Q5_PROGRESS.md) [#791 的 CI](https://github.com/Polalalabear/amidst/actions/runs/46111463020/job/140875711560)
- 基線的資產盤點與 relock 回放測試 10 項通過，Workbench track-map 與 topdown 測試 28 項通過。顯示函式對照另驗 `hms` 13 組、`windowText` 169 組和常數 3 項。這次無瀏覽器或即時端點測試。

#### LOCAL 證據與重建

| 位置 | 內容 | 大小 | 檔案數 | SHA-256 | 可重建 |
| --- | --- | ---: | ---: | --- | --- |
| `$AMIDST_ARTIFACTS/cx799-project-audit-20261128/` | `local-inventory.json`、`local-exact-duplicates.json`、`local-candidate-crossrefs.json`、`local-candidate-review.md`、`tracked-code-redundancy.json`、`tracked-doc-links.json`、三支掃描器與候選名稱輸入 | 40,524,876 bytes | 11（含 MANIFEST） | `MANIFEST.sha256` 的 SHA-256 `bf8aba6e9d7e61e2d89c64fa1c89fd795b8e4a5c62de4877f53e6440ffb12792` | 同一基線和資產可重跑。LOCAL 檔案與 GitHub 留言會變動，盤點是時間快照。 |

在 scratch clone 固定到上述 commit，`AMIDST_LOCAL` 指向唯讀掃描輸入，`AMIDST_ARTIFACTS` 設為證據上層目錄。`PYTHON` 使用有專案 pytest 相依的 Python 環境。`origin/main` 與開啟 PR 的參照須保留當時的 head。候選複查表可對照 `local-candidate-crossrefs.json` 的來源欄位。

```sh
EVIDENCE_DIR="$AMIDST_ARTIFACTS/cx799-project-audit-20261128"
"$PYTHON" -B scripts/inventory_local_assets.py --repo . --local-root "$AMIDST_LOCAL" --include-github --include-git-branches --json-out "$EVIDENCE_DIR/local-inventory.json"
"$PYTHON" -B "$EVIDENCE_DIR/audit_local_duplicates.py" "$AMIDST_LOCAL" > "$EVIDENCE_DIR/local-exact-duplicates.json"
"$PYTHON" -B "$EVIDENCE_DIR/audit_local_candidate_refs.py" "$EVIDENCE_DIR" Polalalabear/amidst
"$PYTHON" -B "$EVIDENCE_DIR/audit_tracked_sources.py" . "$EVIDENCE_DIR"
PYTHONPATH=src "$PYTHON" -B -m pytest -q -o addopts= -p no:cacheprovider tests/operations/test_inventory_local_assets.py tests/live_mode/test_relock_replay.py
node --test frontend/workbench-v2/track-map.test.mjs frontend/workbench-v2/topdown.test.mjs
```


### 3.8 2026-12-05 本機 checkout 與 LOCAL（#973）

本機核定 checkout 為 `a4888754`，遠端 `main` 為 `ecf6caf1`。本機舊版文件隨核定版本使用，現行索引按遠端維護。邏輯大小及 inode 配置量都是查核快照，APFS 實際回收空間為 `UNKNOWN`。

| 位置 | 核對結果與處置 |
| --- | --- |
| `local/README.md`、`local/.git` | README 將 `data/` 定為現行來源、`evidence/` 為被引用證據、`archive/` 為舊世代、`manifests/` 為逐檔雜湊。nested Git sentinel 可辨識，零 refs、無追蹤檔，保留並維持禁止清理共用 checkout 的規則。README 所寫 `configs/local_manifest_v1.json` 在核定 checkout 和遠端 main 都查不到。改由 [path map](../../configs/local_path_map_v1.json) 找歷史路徑、[重現資產清單](../../configs/reproduce/artifact_manifest_v1.json) 查登錄項目、[證據索引](../../report/data/evidence_index.csv) 查報告證據。三者各有範圍，全量本機清冊仍為 `UNKNOWN`。 |
| `local/demo-pin.json` 與兩份備份 | 現行 `a4888754`，備份 `f382d9ba`、`85bdf6ce`，各 182 bytes。三份 commit 和各自 `RESULT.txt` 的本機定位已核對；權威 SHA 與置回流程見 [pin 手冊](../operations/DEMO_8785_PIN.md)。全部保留。54808 的 `f8381a10` 是 #955 隔離計時候選。 |
| `local/data/` | 保留現行來源。R004 `safe_bundle` 有 manifest 和服務引用；2,056 個檔共 1,105,936,480 邏輯 bytes，其中 2,050 個 inode 在目錄外仍有硬連結。所有名稱都在本目錄內的 inode 配置量僅 839,680 B。 |
| `local/evidence/` | 保留 gate、研究回放、真人計時／盲標與來源收據；兩個舊 gate 壓縮包約 140.80 MiB，旁邊的回執 SHA 與手冊一致，未驗封存內內容。E8 r1 原匯出與 E6 舊證據定位仍缺，沿用 §2。新暫存輸出用工作副本專用 `AMIDST_ARTIFACTS`，避免 shared clone 的預設落到共用證據。 |
| `local/runtime/`、`.venv` | `live-main` 約 233.67 MiB inode 配置量；查核時 8791 無監聽，啟動器仍依賴它。主 checkout 的環境有程序開檔，也是 demo gate 複製依賴來源。保留兩者。 |
| `local/archive/` | 保留可經 [path map](../../configs/local_path_map_v1.json) 追到的舊世代、唯一的本機差異及復原資料。E8 notebook patch 仍保存原本未提交的改動；逐件核對，勿整區當過期副本。 |
| `local/manifests/` | D169 遷移前後兩組收據共 170 檔、59,609,077 邏輯 bytes。保留原歷史收據；僅對現存且已登錄項目查個別 SHA，整份歷史快照未驗重產。 |
| 可重建快取 | 定向檢查的 `.pytest_cache` 與程式 `__pycache__` 共 709,412 邏輯 bytes、811,008 B inode 配置量。12-04 先前清過的兩個專案 uv 快取查核時仍不存在。候選僅限個別快取，待程序結束且使用者同意。 |

| 工作副本（相對於 `local/evidence/`） | Inode 配置量 | 保留原因與處置條件 |
| --- | ---: | --- |
| `demo-research-candidate-20261205/clone` | 838.87 MiB | #963 的 `f8381a10` 已在遠端；54808 的程序 cwd、開檔與本機 QA 仍依賴此處。保留。 |
| `ci-reproducibility-20261205/clone` | 158.21 MiB | 基線 `ecf6caf1` 已在 main，實作分支查無遠端 ref；本機有 5 個 tracked 變更、2 個未追蹤檔。交件前保留。 |
| `tracker-t3-vega-dt-20261205/clone` | 160.42 MiB | tracked clean，精確 head 已在 Draft #956。clone 中 53 個 ignored 均為可重建快取；父層另有 3 份工作稿。待 owner 確認。 |
| `tracker-t5-q5-events-20261205/clone` | 25.48 MiB | tracked clean，精確 head 已在 Draft #958。clone 中 4 個 ignored 均為 pytest 快取；父層另有工作稿和 JSON 收據。待 owner 確認。 |

四者均借共用 Git object store。四者未見範圍外硬連結，七個定點 repo 未見反向 alternates；完整外部依賴仍為 `UNKNOWN`。T3、T5 查核當下無可見 cwd 或開檔。#955 另有活躍工作副本，保留至真人回收完成。

**本機文件。** 權威手冊、tracked 歷史文件、工作稿和交接分開維護。E8 舊操作引用原本的匯出；現行導讀應標本機缺席、保留原結果與 hash。T3／T5 的草稿由各 owner 保留；定向範圍未確認真正 LOCAL-only 交接，仍為 `UNKNOWN`。Telemetry 的 LOCAL `USAGE.md` 與受版控說明相同，交付 manifest 和 bundle README 仍引用原件；以受版控說明作查閱入口。案例 README 與場景候選收據的同內容檔各有來源入口，保留原位。Baseline telemetry 與 protocol 的共用量測定義可在現行契約核對後交叉指向，兩邊的專屬步驟與收據仍保留。 舊 linked-baseline 套件的交接 Markdown 與相鄰 ZIP 同名成員位元相同；保留原套件，尚未核對 ZIP 其他成員。根 README 與書面 README 統一導向 N 系列報告，書面成品保留原交付時點。

### 3.9 2026-12-06 本機退役與回件核對（#995）

§3.8 和 §4.1 是 12-05 快照。D521 由 [#994](https://github.com/Polalalabear/amidst/pull/994) 執行。已在本機核對當批 11 個 LOCAL 路徑均不存在，兩個 T3／T5 父目錄和 `openai-951-rows.json` 仍在。[#994 已合併](https://github.com/Polalalabear/amidst/commit/265c20f289d13cdbb30fa738e512f1d4e62cc459)。依 [協調者交接 §2.4](https://github.com/Polalalabear/amidst/pull/996)，D521 是協調者經授權代為執行，執行紀錄見 §9。

**本批已結案。** 使用者回報已清理。逐路徑核對下表 8 個副本（下載 5、診斷 3）及 3 個工作目錄均已離開原位，8 組保留檔 SHA-256 全部相符。僅計列出的 clone 子目錄，父目錄內的證據仍保留。未量測實際回收空間。與 D521 分批記帳。

| 已移除的副本 | 保留的位置（每項 1 檔） | 副本 bytes | 兩份共用 SHA-256 |
| --- | --- | ---: | --- |
| 下載資料夾的 `vega_full_outputs.zip` | `local/evidence/tracker-open-vlm-full-20261205/colab_outputs/vega_full_outputs.zip` | 55,117 | `e46230021d28b6bd78f33d9160ed54c572c920246773e2c42111bf16e595b8bd` |
| 下載資料夾的 `propb_160_colab_outputs.zip` | `local/evidence/tracker-propb-colab-pack-20261205/colab_outputs/propb_160_colab_outputs.zip` | 10,709 | `3946777f9edee55cc8a0688c315e4d04a27f491f7324127467fb2ec565fc3491` |
| 下載資料夾的 `qwen25vl_full_outputs.zip`（舊 HTTP 404） | `local/evidence/tracker-open-vlm-full-20261205/colab_outputs/failed/qwen25vl_full_outputs.zip` | 9,605 | `8388985bd7597a71823b0cfc5dfa0cedcf816fb8ef65170eb26af5e72de634b0` |
| 下載資料夾的 `qwen25vl_full_outputs (1).zip`（1,792 答） | `local/evidence/tracker-open-vlm-full-20261205/colab_outputs/qwen25vl_full_outputs.zip` | 15,629 | `5bd7c8be056d5af477d4c4ccb0fd8b73cdb008601784302316eca0ad260018ef` |
| 下載資料夾的 `wp5_pilot_colab_l4.zip` | `local/evidence/colab-995/wp5/wp5_pilot_colab_l4.zip` | 11,269 | `477ceea9f44cc09ad37cc8f968455d44e10097cc1ace99aa6d29dd0721a88dcf` |
| #989 的 `failure-ticks-verify.jsonl`、`failures.jsonl` | `local/evidence/tracker-decision-diagnosis-989/failure-ticks.jsonl` | 各 1,565,912 | `9c64a5b1033ea9ebf643f1d1898a5a6c971f77943d470a82e7a6f19bd24a7cda` |
| #989 的 `replay-verify.json` | `local/evidence/tracker-decision-diagnosis-989/replay-initial.json` | 9,258,504 | `ad01a7e8f596c4ea4b1eee67226914170597a5e42e1c3af4bb66f278be87c268` |

#989 的三個副本與保留檔位於同一目錄，兩個保留檔由 [#957 的 manifest](https://github.com/Polalalabear/amidst/blob/dda3c8f328514338691aa59dd971dc8f92695975/report/tracker/data/decision-diagnosis-989/MANIFEST.md) 明確引用。其餘不同 SHA 的中間輸出仍保留。八個副本合計 12,492,657 邏輯 bytes。回件的研究口徑與實際內容見 [#995 的資料清單](https://github.com/Polalalabear/amidst/pull/944)。

| 已退役的工作副本（相對於 `local/evidence/`） | 本機 head 與遠端 | 已配置 bytes | 目錄指紋 SHA-256 |
| --- | --- | ---: | --- |
| `ci-reproducibility-20261205/clone` | `de816998529fdcbfd394e608bcf50d57d67ab457` 已包含於 [#974](https://github.com/Polalalabear/amidst/pull/974) `3caa829e` | 166,223,872 | `581bca15563f0016cc70409ca5e39206fa34d0e640acab8abf47eddbb871dffe` |
| `tracker-decision-diagnosis-989/clone` | `dda3c8f328514338691aa59dd971dc8f92695975` 已存於 [#957](https://github.com/Polalalabear/amidst/pull/957) | 35,098,624 | `6736dfd6b883ec2f03ea30a442ef0ccef80490cee0ed8318ccd7e1458c4cf073` |
| `q1q5-index-973/clone` | `f0fd567e63fbc49b729c339e6e6affd1d0a6e340` 已存於 [#961](https://github.com/Polalalabear/amidst/pull/961)，另有已存於 [#954](https://github.com/Polalalabear/amidst/pull/954) 的 `ecc7d3de` | 27,844,608 | `f21eca9d54666900a625fc98b3efe952465c5ac15ecf71af343097ed92f69043` |

三個 clone 無工作樹差異、未追蹤文件或 stash，ignored 均為 pytest、Ruff 或 Python 快取。預覽確認 GitHub 仍保有提交，查核範圍內找不到依賴這三處的反向 alternates、符號連結或開檔，且逐檔目錄指紋一致。clone 借用共用 checkout 的物件庫，父層證據和共用物件庫需保留。實際 APFS 回收量仍為 `UNKNOWN`。

| 保留／另候確認 | 核對及依賴 |
| --- | --- |
| A4/B4 `local/evidence/a4-b4-20261206/` 的證據 | 保留畫面、輸出、baseline、追蹤補丁、評分與收據。審查版的 `layout/review-head/source-receipt.json` 為 1 檔、1,552 B，SHA-256 `930724a246ce45ae15d30a5fdbddaa40921b4cab11a175d1dd4550499cb405da`。只含暫存程式和 QA registry 的 `layout/base`、`layout/final-integrated/runtime`、`layout/review-head/runtime` 分別配置約 20,320、20,328、20,360 KiB，確定 review 完成後才評估退役。測試可用 `9031c2cc` 加原補丁，以及 `a74ca415`、`0f3044eb` 重建對應程式。三處 `.venv` 是至共用環境的符號連結。另保留仍含比較用修改的 `tracker/source`（20,728 KiB）。正式 8785、#955 真人計時副本及安全來源不在操作範圍。 |
| 160／1,792 題輸入 | Colab notebook 仍按原檔名讀 ZIP。保留 `local/evidence/tracker-propb-colab-pack-20261205/propb_160_colab_pack.zip`（1,996,664 B，`5bd4254a593dec7f95b0afc755ce415972e2c9ae6f0de1319d017db56ff715e8`）及 `local/evidence/tracker-open-vlm-full-20261205/full_ek_colab_pack.zip`（22,259,122 B，`ea04da6f443efeff19e03404bdfdb58cbc4342a11b60b592e01e4d9c8e51ffa6`）。各 ZIP 的 161／1,793 個成員與工作目錄逐檔 SHA 相同。解開的 `images/` 和 manifest 仍供本機重現與閱覽，待研究 owner 確認替代流程再處理。 |

本批工具 LOCAL `local/evidence/cleanup-995/retire.py`（1 檔，9,819 B，SHA-256 `5d14e9ecd4cb2cc699bf95cc808a2f8b8cbc4ce40322bec1c13718593be1ec85`）綁定清理前清冊，僅留作紀錄，勿再執行。後續審上表兩類、§3.10 後續候選與 Phase 1 第二批。先查實際讀取者、重建方式、唯一副本和固定引用，列出保留位置並取得使用者逐批授權，再記實際動作。原始素材、GT、封存回答、人工回件及正式環境維持原位。

### 3.10 2026-12-06 後續整理候選（#995）

這批僅盤點。[D521（#977）](https://github.com/Polalalabear/amidst/issues/977#issuecomment-7449855102) 已完成的 2 個 Git 項目與 11 個 LOCAL 項目維持 §9；§3.9 的另外一批亦已結案。下列項目須由各 owner 核對下游、Claude 審查名單，最後由使用者決定是否處理。各列的容量是查核時的檔案 inode 配置量或 `du -sk`，實際 APFS 回收量為 `UNKNOWN`。

| 優先確認的工作副本（相對於 `local/evidence/`） | 檔數／inode 配置 bytes | 保留提交、用途、重建與 owner |
| --- | ---: | --- |
| `cleanup-995/clone` | 3,102／241,274,880 | [#954](https://github.com/Polalalabear/amidst/pull/954) 原快照 `52225fde504b657699f71243ce5acd0430870878`。本輪總帳的寫入副本，先等 PR 交件與審查；Codex 清理線確認最新提交已推、父層腳本及收據保留後，再以 #954 遠端提交重建。 |
| `spotlight-962-20261206/clone` | 4,054／188,473,344 | [#961](https://github.com/Polalalabear/amidst/pull/961) `61f6b9086bf58211a8e326e0ef6b90e1e3d7d8d8`。Spotlight 工作副本；#962 owner 先確認 ignored 路徑與父層收據的用途，再由 #961 固定提交重建 Git 部分。 |
| `tracker-report-923-corrections-20261206/clone` | 99／128,684,032 | 工作副本的實際提交是 [#915](https://github.com/Polalalabear/amidst/pull/915) `dccfeefc572ce2b764b335d6c5beb2029f0cc1a2`。目錄名是歷史用途；報告 owner 按該提交重建，並另核 [#923](https://github.com/Polalalabear/amidst/pull/923) 的報告交接與父層收據。 |
| `colab-995/research-receipts/clone` | 158／38,883,328 | [#974](https://github.com/Polalalabear/amidst/pull/974) `8b4b2981903ae65d6bc7b4d7af3f3cf920c20dff`。CI owner 先確認 QA 重現使用哪份提交並保留父層收據；Git 部分由該遠端提交重建。 |

四份初查工作樹乾淨、零 stash，檔案 inode 配置量合計 597,315,584 B（約 569.64 MiB），掃描未見目錄外硬連結；可見的程序 cwd 未命中。完整開檔、反向 alternates、下游引用及 APFS 共用區塊仍須逐件確認。Git 提交提供版本定位，工作副本整目錄 SHA 不適用。複核完成前保留四個 clone。日後如核准，只處理各 `clone` 子目錄，保留父目錄與共用物件庫。

| 資料或驗收路徑 | 查核量與處置 |
| --- | --- |
| 舊 gate `local/evidence/gate-pin-20261129-85bdf6ce.tar.gz`、`local/evidence/gate-pin-20261130-f382d9ba.tar.gz` | 各 1 檔，73,815,933／73,819,956 B；旁置回執 SHA-256：`f001a2e9f6cdbb9de64d3612174a3b467f244eede7d3e9eb44f7b44134a4b22c`、`db13bfc260b2667c67b341241812c98b7664c4e1f8380023cb63735b9dd2715c`。兩個展開目錄各配置 32 KiB，先保留收據。Demo owner 依 [pin 手冊](../operations/DEMO_8785_PIN.md) 保住舊 pin 的復原入口，再評估分層存放；本輪只核回執與檔案尺寸，重跑無法重建原時點收據。 |
| E3 歷史 preflight `local/archive/e3-reappearances-preflight-20261122-v3` | 6,976 KiB；目錄 SHA 不適用。僅列為分層候選。E3 owner 確認唯一檔與 §4.3 歷史索引後再評估。重建 frames／GT 分別配置 281,184／4,484 KiB，作後續重評的可追溯輸入，兩者保留；GT manifest SHA 見 §4.3。未開原素材或 GT。 |
| R004 建置預覽 `local/data/r004-build-20261021/preview45`、`local/data/r004-build-v2-20261021/preview45` | 預覽子目錄分別配置 22,592／24,344 KiB，合計約 45.84 MiB；兩個父目錄共約 54.88 MiB，含來源及控制資料。目錄 SHA 不適用。兩組預覽為不同的歷史建置，尚未證明可逐位元重建。先由 R004 owner 核對 [path map](../../configs/local_path_map_v1.json)、固定建置版本、預覽產生方式與現行引用，確認來源、控制資料、校正和原始素材留在原位。歷史人審 pre-review 兩版位於 `local/evidence/`，是另外的工作目錄，兩版均有 RETURN 目錄並整組保留。§3.8 的 `safe_bundle` 同樣保留。 |
| `local/evidence/colab-995/q2-ci` 與隔離驗收收據 | 保留整份。快照 `fa1ba71b` 有 3 個未提交的 tracked 變更，3,169 檔配置 189,636,608 B，目錄 SHA 不適用。[組合收據](https://github.com/Polalalabear/amidst/issues/960#issuecomment-7452037396) 固定 `db0daddc`；gate RESULT SHA-256 `f2594bccdd43b4a3815cbc24bf16dc6d95134f130635bb14002f6faa3516f33b`。QA owner 核對變更與收據後再判斷是否可個別重建。先前隔離 gate 與正式恢復收據亦保留。 |
| #955 計時候選、真人回件與正式 pin | 保留 [#955](https://github.com/Polalalabear/amidst/issues/955) 固定 `f8381a10`、隔離入口 54808、匿名回件與正式 8785 的 pin、來源及復原資料。計時匯入與標註仍由真人流程 owner 驗收，本輪不量測該副本或回件。 |

## 4. 待辦（不屬於 §3 大整理、已經知道要做的）

- D394 後續：引用已刪 `local/` 項目的文件，要標「已刪除（D394）」（D394 第 5 點）。還沒做，併進 §3.6 第 5 步一次處理。
- `claude/docs-handoff-20261124` 的 `c37a0cc4`：決定是否補進合併文件（§3.3）。

- #973：T3／T5 的 owner 先確認遠端已保存、父層工作稿及收據已定位、外部引用與下游 alternates 已核對。若可處置，由使用者決定是否只處理 clone 子目錄。CI 與現場候選保留。
- #973：本機 owner 確認後更新 `local/README.md` 的失效清冊引用，指到 §3.8 的分區、path map、重現清單和證據索引。若發現真正 LOCAL-only 交接，只把可公開的操作說明交回原受版控文件。
- #973：現行導讀補 E8 原匯出與 E6 缺席證據的可得性，保留原 hash；找到同來源且核對 SHA 後再更新可重建狀態。

### 4.1 #977 退役候選（審查前快照，已結案）

以下保留原判定依據。13 項均已依 D521 處理，實際去向見 §9。後續 #995 另見 §3.9。

待確認期間不刪除、不搬移。過時的一次性交接和工具日後有需要可重寫；現行主線、重要研究、原始來源和唯一收據保留。有執行依賴的產物先解耦並確認可重現，才評估冗餘副本。兩個 tracked 項目當時皆在 `main ecf6caf1` 與本 Draft；合計 42,262 Git blob bytes。LOCAL 共 11 個候選，合計 195,571,712 B（186.51 MiB）inode 配置量，未計入親目錄，APFS 實際可回收空間仍為 `UNKNOWN`。

| 候選 | 大小 | 供 Claude 核對 |
| --- | ---: | --- |
| `docs/operations/PHASE1_NEXT_CHAT_PROMPT.md` | 37,379 B | 2026-10 封存的一次性續作 prompt，內容可從 [main 固定版本](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/docs/operations/PHASE1_NEXT_CHAT_PROMPT.md)查閱。現有連結在 `CODEX_HANDOFF.md`、Phase 1 release handoff、restored runtime 與 work log；先判斷現行入口和歷史引用。保留 `CODEX_HANDOFF.md` 與凍結 checkpoint，需改受保護來源時另走權威流程。 |
| `scripts/history/branch_inventory.py` | 4,883 B | D176 舊分支盤點的一次性工具。[Main 固定版本](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/scripts/history/branch_inventory.py)。在定向掃描裡只命中腳本自己的 usage；Claude 複核開放 PR、維護 runbook 與現用 CI，再確認是否退役。 |
| T3 的 `tracker-t3-vega-dt-20261205/clone`（§3.8） | 160.42 MiB | Draft #956 的提交已保存。ignored 為快取；同層工作稿與原研究證據保留。 |
| T5 的 `tracker-t5-q5-events-20261205/clone`（§3.8） | 25.48 MiB | Draft #958 的提交已保存。ignored 為快取；同層的維護稿和副本逐項複核，OpenAI 951 實答與其他研究收據保留。 |

兩個 LOCAL 前綴都在 §3.8。除兩個 clone 外，其餘九項是：

- T3 的 `issue-body.md`、`issue-result.md`、`pr-body.md`，已發布工作稿。
- T5 的 `pr-body-958-7eb45b37.md`、`pr-body-958-f191d735.md`，Draft 內已有文字。
- T5 的 `event-regression.json`、`seed-and-openai-regression.json`、`q5-display-confirmation-regression.json`，與 #958 固定結果逐位元一致。
- T5 的 `openai-951-deps/`，三個測試副本對到提交 `7451957d`、`7df2325f`、`629533e1`。同層 `openai-951-rows.json`（12,874,514 B）有重現依賴，保留。

初次盤點時已刪 0 項。12-06 由 Claude 逐項核對當時的 main／相關 Draft、權威／manifest、現行入口和歷史引用，回報「退役、保留或待證」與理由。LOCAL 候選還要取得各 owner 交接，重查程序、開檔、硬連結與下游 alternates；clone 項目只審其子目錄；其餘九項仍須逐件確認。任何後續動作需等使用者確認；核准退役才記實際最後含檔提交。#975 的固定簡報入口已檢查，四個候選均無直接引用。

## 5. 2026-11-29 清理與 LOCAL 變動（D441）

表中保留當時去向。E8 包的完整雜湊分別取自[重現文件](../operations/E8_REPRO_20261128.md)與[結果 JSON](../../report/data/e8_vega_results.json)，本次未重新下載。上傳收據檔本身的 SHA-256 為 `7aae7f235bf052a72f56609c28defeeca6cc4c4d4dee8dc42dc65686e6eafae4`。

| 項目 | 處置 | 位置或路徑（相對） | 大小／檔案數 | SHA-256 | 可否重建 |
| --- | --- | --- | --- | --- | --- |
| E8 Colab 包 `e8-colab-pack.zip` | 上傳私人 Google Drive，本機副本已刪除 | 收據 `local/evidence/DRIVE_UPLOAD_20261129.txt`、對應 `.sha256` | UNKNOWN | `6c20eae367b2abeb2597d37b3315666870e1255cfef66eb30e95a3d7fc69e8f6` | 可由 `local/evidence` 內的產生流程重建（UNKNOWN，待確認） |
| E8 Vega 包 `e8-vega-pack.zip` | 上傳私人 Google Drive，本機副本已刪除 | 收據 `local/evidence/DRIVE_UPLOAD_20261129.txt` | UNKNOWN | `845ab62fa2bb905eab7f417521178d711679a08fc91272a8cbfd840229f7375a`（與 E8b Qwen 包逐位元相同） | 同上（UNKNOWN） |
| E7 Colab 包資料夾 `e7-colab-pack-20261127` | 上傳私人 Google Drive，本機副本已刪除；`pack/` 與 `mac_index.json` 保留 | 原收據 `local/evidence/e7-colab-pack-20261127.SHA256SUMS` 已列入 [D448 刪除紀錄](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/index/LOCAL_DELETION_RECORD_20261130.md#L219) | 當時 4,255 個檔 | 原收據雜湊 UNKNOWN。刪除紀錄文件 SHA-256 `2d1282321902d8f8f8bd2fb38b8e53fc8326e2a63bbb6270bc6eaeb61230dd96` | 能否由 `pack/` 與 `mac_index.json` 重建仍待驗證 |
| 已結束 session 的 scratchpad clone | 刪除（各 HEAD 已確認在 GitHub 上） | 不入庫（非 repo 內容） | UNKNOWN | — | 可由 GitHub 重新 clone |
| e8 clone 未提交的 notebook 改動 | 存成 patch 後保留 | `local/archive/cleanup-20261129/e8-clone-4ba20a8c-notebook.patch` | 1 檔 | `574f0186ed038a088a5af2c8cde123b540e317b0a96683bb199c98ccbd336204` | 可由 patch 套用重建 |
| `~/Library/Caches` 系統快取 | 清除（使用者授權） | 不入庫（系統快取） | 約 2 GiB | — | 系統快取，可重建 |
| Codex 的系統 TMPDIR 工作目錄 | 未動，留給 Codex 自己清 | 不入庫 | 約 2.5 GB | — | 未處理（UNKNOWN） |

說明：上傳與刪除都有使用者在對話中的明確同意（D441）。本表只記錄「已做」的事實；未驗證的重建與大小以 UNKNOWN 標示。

## 6. 2026-12-02 repo 整理第一批（D504，#889）

使用者授權（[D504](https://github.com/Polalalabear/amidst/issues/93#issuecomment-7342937696)）：舊交接與過時版本直接刪除、不封存；內容可由列出的最後 commit 取回（`git show <SHA>:<路徑>`）。留下的連結一律改成文字加「已刪除，見本帳本 §6」。

### 6.1 刪除（41 檔）

| 原路徑 | 最後 commit | 原因 | 決策 |
| --- | --- | --- | --- |
| `docs/agents/COORDINATOR_HANDOFF_20261127b.md` | `ceaf43c2` | 舊交接，已被 `COORDINATOR_HANDOFF_20261202.md` 取代（現行狀態在 #93） | D504 |
| `docs/agents/COORDINATOR_HANDOFF_20261127c.md` | `ceaf43c2` | 舊交接，已被 `COORDINATOR_HANDOFF_20261202.md` 取代（現行狀態在 #93） | D504 |
| `docs/agents/COORDINATOR_HANDOFF_20261128.md` | `8a31e8ad` | 舊交接，已被 `COORDINATOR_HANDOFF_20261202.md` 取代（現行狀態在 #93） | D504 |
| `docs/agents/COORDINATOR_HANDOFF_20261129.md` | `5c88b2e5` | 舊交接，已被 `COORDINATOR_HANDOFF_20261202.md` 取代（現行狀態在 #93） | D504 |
| `docs/agents/COORDINATOR_HANDOFF_20261129b.md` | `64ff4a2e` | 舊交接，已被 `COORDINATOR_HANDOFF_20261202.md` 取代（現行狀態在 #93） | D504 |
| `docs/agents/COORDINATOR_HANDOFF_20261130.md` | `c4952e54` | 舊交接，已被 `COORDINATOR_HANDOFF_20261202.md` 取代（現行狀態在 #93） | D504 |
| `docs/agents/COORDINATOR_HANDOFF_20261130b.md` | `7a048230` | 舊交接，已被 `COORDINATOR_HANDOFF_20261202.md` 取代（現行狀態在 #93） | D504 |
| `docs/agents/COORDINATOR_HANDOFF_20261130c.md` | `66e8ef5f` | 舊交接，已被 `COORDINATOR_HANDOFF_20261202.md` 取代（現行狀態在 #93） | D504 |
| `docs/agents/COORDINATOR_HANDOFF_20261201.md` | `7201500a` | 舊交接，已被 `COORDINATOR_HANDOFF_20261202.md` 取代（現行狀態在 #93） | D504 |
| `docs/agents/COORDINATOR_HANDOFF_20261201b.md` | `6d9b9111` | 舊交接，已被 `COORDINATOR_HANDOFF_20261202.md` 取代（現行狀態在 #93） | D504 |
| `docs/agents/COORDINATOR_HANDOFF_20261201c.md` | `b051277e` | 舊交接，已被 `COORDINATOR_HANDOFF_20261202.md` 取代（現行狀態在 #93） | D504 |
| `docs/archive/engineering/CONTROLLED_SCENE_BACKEND_BATCH2_20261020.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/engineering/CONTROLLED_SCENE_BACKEND_FIRST_BATCH_20261018.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/engineering/WORKBENCH_AUDITORIUM_DISPLAY_REPAIR.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/engineering/WORKBENCH_OFFICE_DEMO_VISUAL_ACCEPTANCE.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/office/K1_BLOCKERS_DECISION_20261016.md` | `54265f03` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/office/OFFICE_DEMO_MVP.md` | `54265f03` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/office/OFFICE_DEMO_SCRIPT.md` | `54265f03` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/office/OFFICE_DEMO_TASKS.md` | `54265f03` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/AC1_AC8_PIN_5727FC9A_20261127.md` | `1f0d6518` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/CLAUDE_INITIAL_HANDOFF.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/D131_459_MAC_CORE_PREVIEW.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/D131_464_LOCAL_REVIEW_PAGE.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/D139_CLASS_COUNTS_AND_REVIEW_20261108.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/DEMO_8785_PIN_85bdf6ce_20261129.md` | `1f0d6518` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/DEMO_8785_RESTART_20261129.md` | `1f0d6518` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/DEMO_8785_UPDATE_PLAN_20261115.md` | `1f0d6518` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/DEMO_PIN_GATE_D422_20261129.md` | `1f0d6518` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/DEMO_UI_F_BROWSER_COMPOSITION_20261102.json` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/DEMO_UI_F_LIVE_TRACKING_20261102.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/FEAT5_UIF_INTEGRATION_20261103.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/FEAT6_RESPONSE_V2_INTEGRATION_20261102.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/GATE_PIN_20261124.md` | `1f0d6518` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/LOCAL_FOLDER_FINALIZE_20261115.md` | `16c796ee` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/PR487_REVIEW_FIXES_20261108.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/TEAM_EVAL_PACK_20261102.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/UI05_P1_SCOPE_AUDIT_20261102.json` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/archive/operations/UI05_P1_SCOPE_DIAGNOSIS_20261102.md` | `3a85addd` | 封存文件，src／scripts／tests／frontend／configs／.github 都沒有引用（逐檔 `git grep` 確認）；內容留在 git 歷史 | D504 |
| `docs/operations/DOCS_CLEANUP_HANDOFF_20261127.md` | `27c33afc` | 2026-11-27 的文件整理交接，已執行完畢，被本帳本取代 | D504 |
| `docs/report/CH5_CONCLUSION_DRAFT.md` | `b5cb6748` | 舊課程報告第五章草稿；WP5 數字（0.854、10.7%、20.0%、35.6%、2.96）已在 `report/experiment-record/` 與 `docs/evaluation/E5_NUMBERS_TABLE_20261124.md`；入口改指 `report/paper/README.md` | D504 |
| `docs/history/CLEANUP_EXECUTE_D163.sh` | `1eba6b21` | 一次性清理腳本，D163 清理已執行完畢，只有 `CLEANUP_GATE_D163.md` 文字提到 | D504 |

保留的例外：`docs/archive/ARCHIVE_20261027.md`；`docs/archive/office/OFFICE_DEMO_PLAN_20261101.md`（authority pin）；`docs/archive/operations/DEMO_RUNBOOK_20261104.md`（`start_all_demo.command`、`EVENT_NAMES.md`、artifact ledger 引用）；`docs/archive/operations/DEMO_8785_UPDATE_PLAN_20261117.md` 與 `demo_update_20261117/receipt.json`（`scripts/demo_update_receipt.mjs`、`schema_registry_v1.json`、`demo_dependencies_manifest_v1.json` 引用）；`docs/agents/COORDINATOR_HANDOFF_20261027.md`（pin A5）、`COORDINATOR_HANDOFF_20261202.md` 與 `docs/history/COORDINATOR_HANDOFFS_20261025_20261127.md`。

### 6.2 搬移（`git mv`，引用已同步）

| 原路徑 | 新路徑 |
| --- | --- |
| `docs/paper/F5_PAPER_DRAFT.md` | `report/agent-versus-rules/F5_PAPER_DRAFT.md`（加 README） |
| `docs/research/experiment_record/` | `report/experiment-record/`（PDF 未重編） |
| `docs/evaluation/E6_ROUTES_DESIGN_20261127.md`、`E6_ROUTES_DESIGN_CHECK_20261127.json`、`E6_ROUTES_RECORDING_20261127.md` | `docs/evaluation/e6-occlusion-routes/`（加 README） |

## 7. 2026-12-02 根目錄啟動腳本整理（D506，#889）

- 搬到 `launchers/`（`git mv`，腳本內的 repo 根改成上一層，從 `launchers/` 執行仍以 repo 根為工作目錄）：`start_445_demo.command`、`start_agent_gateway.command`、`start_live_mode.command`、`start_live_mode.ps1`。
- 現行 pin `a4888754` 的 `~/amidst` 仍是舊結構（根目錄版本），換 pin 後才用新路徑（見 `docs/operations/DEMO_8785_PIN.md`）。
- 保留原文：`docs/archive/`、`docs/history/`、`docs/engineering/` 的 JSON 與審查紀錄、`configs/provenance/artifact_ledger_v1.json`（只記當時路徑的歷史說明）、帶日期的 `docs/operations/` 驗收紀錄（D134、D135、DEMO_OWNED、DEMO_PY312、WORKBENCH_8CAM、DEMO_SCRIPT_ACCEPTANCE、ISSUES_AND_FIXES、LIVE_MODE_AB_HANDOFF）。
- 刪除 `tests/q1q5/test_cross_platform_scripts.py` 中 `start_all_demo.ps1` 的兩個測試（腳本已刪）。

| 原路徑 | 最後 commit | 原因 | 決策 |
| --- | --- | --- | --- |
| `start_demo.command` | `fd2dafb8` | 舊配置：三程序展示或 pinned replay 啟動器，現行入口是 `launchers/start_445_demo.command`、`scripts/start_q1q5_demo.py` | D506 |
| `start_all_demo.command` | `16c796ee` | 舊配置：三程序展示或 pinned replay 啟動器，現行入口是 `launchers/start_445_demo.command`、`scripts/start_q1q5_demo.py` | D506 |
| `start_all_demo.ps1` | `f6d7e8ff` | 舊配置：三程序展示或 pinned replay 啟動器，現行入口是 `launchers/start_445_demo.command`、`scripts/start_q1q5_demo.py` | D506 |

## D448 LOCAL 刪除收據
原檔：docs/index/LOCAL_DELETION_RECORD_20261130.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 2026-11-30 的 D448 共移除 149 個 LOCAL evidence 項目、舊 Ollama 模型和舊 scratchpad，實測淨釋出約 5.0 GiB。
2. 原 E3 語料 `e3-652-20261122`、`e3-reappearances-20261122` 包含凍結索引、RGB 和 GT。E5／E8 重評也依賴原來源；重建 GT 的 manifest SHA-256 為 `95ae62491f105a29e3f0858e6a06c1d32df1b673a4b23121f92fb3309b7db70e`，原 GT 雜湊無法逐位元重製。 [重建證據](../evaluation/TRACKER_FIRST_REDESIGN_20261130.md)（§7.7）
3. E6 移除 `e6-run-20261127`、`e6-formal-det-20261127` 及舊 `neon-datapack-20261126`，保有 [正式執行紀錄](../evaluation/E6_EXECUTION_RECORD_V1.md)。E8 移除 `e8-offline-b-20261128`、`e8-run-20261128-r1-codex`，E8b 移除 `e8b-pack-20261129`、`e8b-oai-20261129`、`e8b-qwen-20261129`；彙總留在 [報告資料包](../../report/data/README.md)。15 個舊 gate（約 477 MB）的原執行收據一併移除。原品重評依賴凍結輸入和原輸出。
4. D448 保留當時 pin `85bdf6ce` 的 gate、原始資產與必要校正。23 份 API 帳本先封存並驗 SHA。現行展示狀態另查 [pin](../operations/DEMO_8785_PIN.md)。
5. [逐項清單與更正](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/index/LOCAL_DELETION_RECORD_20261130.md) 固定於濃縮前快照。

## D91 封存與 D408 搬移
原檔：docs/archive/ARCHIVE_20261027.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. D91 封存採原地加檔頭；[原始索引](https://github.com/Polalalabear/amidst/blob/3d012ff/docs/archive/ARCHIVE_20261027.md) 留在 `3d012ff`。
2. D268 下線舊 `frontend/workbench/`；現行使用 Workbench v2。 [#486](https://github.com/Polalalabear/amidst/issues/486)
3. D408 的 [完整舊新對照](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/archive/ARCHIVE_20261027.md#7-2026-11-27-搬移與合併d408) 保留當時路徑。以下列目前仍在 checkout 的目的地。

| 舊路徑 | 現址 |
| --- | --- |
| `docs/agents/COORDINATOR_HANDOFF_20261025.md`、`20261026`、`20261115`–`20261127` 的 D408 合併批次 | 歷史交接合刊 `docs/history/COORDINATOR_HANDOFFS_20261025_20261127.md`（已刪，見 §8） |
| `docs/agents/OFFICE_DEMO_PLAN_20261101.md` | `docs/archive/office/OFFICE_DEMO_PLAN_20261101.md`（已刪，見 §8） |
| `screenshots/d128_w_a5_tracking_topdown_synthetic.png` | `docs/history/screenshots/d128_w_a5_tracking_topdown_synthetic.png`（已刪，見 §8） |
| `screenshots/d128_w_a5_core_screens_synthetic.png` | `docs/history/screenshots/d128_w_a5_core_screens_synthetic.png`（已刪，見 §8） |
| `screenshots/d128_w_a5_search_wall_synthetic.png` | `docs/history/screenshots/d128_w_a5_search_wall_synthetic.png`（已刪，見 §8） |

4. D448、#904 的搬移和刪除依本總帳歷史列和 §6。
5. D453 將 8785 的換 pin 流程和歷史集中至 [DEMO_8785_PIN.md](../operations/DEMO_8785_PIN.md)。


## 8. 2026-12-03 repo 整理第二批（D507–D509、D514，#889）

共刪除 524 檔（濃縮後移除（重點併入主題 README） 65、直接刪除 358、解耦後刪除 90、退役（解耦後刪除：彩排格式／experiment-env） 11）。每筆「最後 commit」是該檔最後一次被修改的 commit；內容可用 `git show <commit>:<路徑>` 取回。另有 85 份濃縮來源中 20 份原位改寫、65 份併入新 README（分類為「濃縮後移除」）。`data/` 的 195 檔、Phase 1 文件、契約 B 與 authority pin 保留檔本批不動。

**凍結檔內的死連結（不改，以本節對照）**：被 SHA 鎖定或屬 authority／Phase 1 的檔仍會連到下表的舊路徑，包括 `configs/q1q5/{baseline_v1_protocol,baseline_v1_sources,linked_baseline_v1_sources,linked_playback_v2_sources}.json`、`configs/q1q5/scripts/r004_a4_1_script_draft_v1.json`、`docs/evaluation/{TRACKER_*,E6_PREREGISTRATION_DRAFT,E8_DESIGN_V1}`、`report/tracker/**`、`src/amidst/live_mode/server.py` 與 `blind_hypothesis/__init__.py`（help／docstring 字串）、`src/amidst/q1q5/agent_*.py`（docstring）、`docs/contracts/schemas/q-core.agent-decision*.json`、`configs/provenance/artifact_ledger_v1.json`、`notebooks/e8_vega_patrol.ipynb`、`scripts/evaluation/e3_cases/*` 的 regeneration 字串。查路徑時照下表找最後 commit。

| 舊路徑 | 最後 commit | 處置 |
| --- | --- | --- |
| `report/README_讀者版.md` | `e8ac32ad` | 濃縮後移除（重點併入主題 README） |
| `report/data/成果摘要.md` | `d843a69d` | 濃縮後移除（重點併入主題 README） |
| `configs/evaluation/e3_reappearances_design_v1.json` | `de32fae6` | 直接刪除 |
| `configs/office_demo_presets_person_v1.json` | `1826dab5` | 解耦後刪除 |
| `configs/q1q5/agent_scoring_params_v1.json` | `ca85b9fc` | 解耦後刪除 |
| `configs/q1q5/baseline_integration_sources.json` | `3a87bc52` | 濃縮後移除（重點併入主題 README） |
| `configs/q1q5/graphs/office_expanded_r005/current_preview.json` | `39b9c432` | 解耦後刪除 |
| `configs/q1q5/prompts/q5_agent_v1.txt` | `50a506d5` | 解耦後刪除 |
| `docs/agents/COORDINATOR_HANDOFF_20261202.md` | `64f7aae6` | 解耦後刪除 |
| `docs/agents/Q1Q5_BROWSER_ACCEPTANCE.md` | `662847bc` | 直接刪除 |
| `docs/agents/Q1Q5_DEMO_SCRIPT.md` | `cf325aa9` | 解耦後刪除 |
| `docs/agents/schemas/demo-checklist.v1.json` | `1ffabe60` | 解耦後刪除 |
| `docs/agents/schemas/demo-rehearsal-record.v1.json` | `1ffabe60` | 解耦後刪除 |
| `docs/archive/ARCHIVE_20261027.md` | `64f7aae6` | 濃縮後移除（重點併入主題 README） |
| `docs/archive/office/OFFICE_DEMO_PLAN_20261101.md` | `54265f03` | 直接刪除 |
| `docs/archive/operations/DEMO_8785_UPDATE_PLAN_20261117.md` | `1f0d6518` | 解耦後刪除 |
| `docs/archive/operations/DEMO_RUNBOOK_20261104.md` | `16c796ee` | 直接刪除 |
| `docs/archive/operations/demo_update_20261117/receipt.json` | `1f0d6518` | 直接刪除 |
| `docs/contracts/AGENT_EVAL_TOOLCHAIN_GATES_V1.md` | `b0ff390d` | 解耦後刪除 |
| `docs/contracts/OFFICE_BLIND_HYPOTHESIS_V1.md` | `54265f03` | 解耦後刪除 |
| `docs/contracts/OFFICE_DEMO_TARGET_V1.md` | `3d012ff9` | 直接刪除 |
| `docs/contracts/OFFICE_FRAME_RETRIEVAL_V1.md` | `54265f03` | 解耦後刪除 |
| `docs/contracts/OFFICE_INTERVAL_OBSERVATION_V1.md` | `54265f03` | 解耦後刪除 |
| `docs/contracts/examples/amidst.experiment-env.v1.example.json` | `629d9c56` | 解耦後刪除 |
| `docs/contracts/schemas/amidst.experiment-env.v1.schema.json` | `629d9c56` | 解耦後刪除 |
| `docs/design/AGENT_DECISION_V1.md` | `46f0a71f` | 解耦後刪除 |
| `docs/design/LIVE_MODE_GAME_DESIGN_V1.md` | `e07f44cc` | 直接刪除 |
| `docs/design/img/live-mode-game-v1/make_scene_data.py` | `ad58c241` | 直接刪除 |
| `docs/design/img/live-mode-game-v1/mockup-common.js` | `ad58c241` | 直接刪除 |
| `docs/design/img/live-mode-game-v1/operator-mockup.html` | `ad58c241` | 直接刪除 |
| `docs/design/img/live-mode-game-v1/operator-mockup.png` | `ad58c241` | 直接刪除 |
| `docs/design/img/live-mode-game-v1/scene-data.js` | `ad58c241` | 直接刪除 |
| `docs/design/img/live-mode-game-v1/system-mockup.html` | `ad58c241` | 直接刪除 |
| `docs/design/img/live-mode-game-v1/system-mockup.png` | `ad58c241` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/capture.mjs` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/live-render.html` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/minimap-ab.html` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/minimap-ab.png` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/minimap-v2.js` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/operator-lost.png` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/operator-main.png` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/realism-after-cam-w2.png` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/realism-after-ots.png` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/realism-before-cam-w2.png` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/realism-before-ots.png` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/realism-compare.html` | `e367c10c` | 直接刪除 |
| `docs/design/img/live-mode-game-v2/realism-compare.png` | `e367c10c` | 直接刪除 |
| `docs/engineering/ARCHITECTURE_GUARD_20261102.md` | `067bf8f1` | 濃縮後移除（重點併入主題 README） |
| `docs/engineering/ARCHITECTURE_GUARD_D114_REPORTS_20261103.json` | `9450f59a` | 直接刪除 |
| `docs/engineering/ARCHITECTURE_GUARD_FEATURE_REPORTS_20261102.json` | `1f0a710f` | 直接刪除 |
| `docs/engineering/ARCHITECTURE_GUARD_REGISTERED_CHANGES_20261103.json` | `b6f5a28b` | 直接刪除 |
| `docs/engineering/C4A_D17_D18_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/C4A_FOOT_RAY_PIXEL_BAND_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/C4A_HYBRID_CONTACT_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/C4A_OFFICE_ENDPOINTS_20261017.json` | `2096937c` | 直接刪除 |
| `docs/engineering/C4A_OFFICE_PERSON_D17_PREDICTIONS_20261017.json` | `099513ec` | 直接刪除 |
| `docs/engineering/C4A_OFFICE_PERSON_D17_SUMMARY_20261017.json` | `099513ec` | 直接刪除 |
| `docs/engineering/C4A_OFFICE_PERSON_D17_TABLE_20261017.json` | `099513ec` | 直接刪除 |
| `docs/engineering/C4A_OFFICE_PERSON_PREDICTIONS_20261017.json` | `46dd4dfd` | 直接刪除 |
| `docs/engineering/C4A_OFFICE_PERSON_RESULTS_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/C4A_OFFICE_PERSON_SUMMARY_20261017.json` | `46dd4dfd` | 直接刪除 |
| `docs/engineering/C4A_OFFICE_PERSON_TABLE_20261017.json` | `46dd4dfd` | 直接刪除 |
| `docs/engineering/C4A_OFFICE_PREDICTIONS_20261017.json` | `2096937c` | 直接刪除 |
| `docs/engineering/C4A_PERSON_FOOT_BAND_SUMMARY_20261017.json` | `a6ce40c2` | 直接刪除 |
| `docs/engineering/C4A_PERSON_FOOT_BAND_TABLE_20261017.json` | `a6ce40c2` | 直接刪除 |
| `docs/engineering/C4B_DEPENDENCIES_20261017.json` | `86b9b243` | 解耦後刪除 |
| `docs/engineering/C4B_OFFICE_PERSON_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/C4B_OFFICE_PERSON_RESPONSE_20261017.json` | `ad0be6d5` | 直接刪除 |
| `docs/engineering/C5_D21_OFFICE_PERSON_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/C5_DEPENDENCIES_20261017.json` | `148e1a0c` | 直接刪除 |
| `docs/engineering/C5_INDEX_SCALE_20261017.json` | `148e1a0c` | 直接刪除 |
| `docs/engineering/C5_K1_K5_SYNC_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/C5_OFFICE_PERSON_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/C5_PERSON_C4B_REAL_EVIDENCE_VERIFIED_20261017.json.gz` | `148e1a0c` | 直接刪除 |
| `docs/engineering/C5_PERSON_D19_20261017.json.gz` | `ad0be6d5` | 直接刪除 |
| `docs/engineering/C5_PERSON_D19_RECEIPT_20261017.json` | `ad0be6d5` | 直接刪除 |
| `docs/engineering/C5_PERSON_D21_20261017.json.gz` | `5ed536c7` | 直接刪除 |
| `docs/engineering/C5_PERSON_D21_RECEIPT_20261017.json` | `5ed536c7` | 直接刪除 |
| `docs/engineering/C5_PERSON_K1_SYNC_D19_20261017.json.gz` | `0cb2c228` | 直接刪除 |
| `docs/engineering/C5_PERSON_K1_SYNC_D19_RECEIPT_20261017.json` | `0cb2c228` | 直接刪除 |
| `docs/engineering/C5_PERSON_RESULT_RECEIPT_20261017.json` | `148e1a0c` | 直接刪除 |
| `docs/engineering/C5_PERSON_VISIBILITY_INDEX_FINAL_20261017.json` | `148e1a0c` | 直接刪除 |
| `docs/engineering/C7_DEMO_SOURCE_MAP_20261017.json` | `7214ef7f` | 直接刪除 |
| `docs/engineering/C7_DEMO_SOURCE_MAP_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/C7_DEMO_SOURCE_MAP_20261017.png` | `7214ef7f` | 直接刪除 |
| `docs/engineering/C7_DEMO_VERIFICATION_20261017.json` | `7214ef7f` | 直接刪除 |
| `docs/engineering/C7_OFFICE_ANNOTATION_ORIGINS_20261017.json` | `4a692c63` | 直接刪除 |
| `docs/engineering/C7_OFFICE_SOURCE_MAP_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/C7_OFFICE_SOURCE_MAP_20261017.png` | `4a692c63` | 直接刪除 |
| `docs/engineering/C7_OFFICE_VERIFICATION_20261017.json` | `4a692c63` | 直接刪除 |
| `docs/engineering/C7_RESTRICTED_POLICY_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/C7_REVIEW_FOLLOWUP_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/CONTACT_CONTROL_VALIDATION_20261016.json` | `bb3d2823` | 直接刪除 |
| `docs/engineering/CONTACT_CONTROL_VALIDATION_20261016.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/CONTRACT_V11_CONFIRMATION_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/CQ27T_HANDOFF_PACK_CHECKER_20261029.md` | `aa319616` | 直接刪除 |
| `docs/engineering/CQ27_YYIN_MAIN_PACK_20261029.md` | `41f3462d` | 直接刪除 |
| `docs/engineering/CQ28_YYIN_REVIEW_PACK_20261030.md` | `332a717b` | 直接刪除 |
| `docs/engineering/CQ37_LONG_TIMELINE_20261030.md` | `f9aa20b4` | 直接刪除 |
| `docs/engineering/CQ42T_DEMO_CHECKERS_20261031.md` | `0e41dfe9` | 直接刪除 |
| `docs/engineering/CX7T_EVENT_BUNDLE_CHECKER_20261029.md` | `8579b861` | 直接刪除 |
| `docs/engineering/CX8T_BASELINE_FREEZE_CHECKER_20261029.md` | `be49c70c` | 直接刪除 |
| `docs/engineering/D127_412_ARGON_411_REVIEW_20261104.md` | `fe0d3335` | 直接刪除 |
| `docs/engineering/D127_413_SPEED_INCREMENT_REVIEW_20261104.md` | `5a415c44` | 直接刪除 |
| `docs/engineering/D127_418_OFFICE_EXPANSION_PARAMETERS.md` | `a366f79c` | 直接刪除 |
| `docs/engineering/D127_418_STATIC_PREVIEW_V2_20261105.md` | `39b9c432` | 直接刪除 |
| `docs/engineering/D127_418_STATIC_SCENE_20261105.md` | `e862a17d` | 直接刪除 |
| `docs/engineering/D127_420_ARGON_411_SPLIT_MAPPING_20261104.md` | `ce8d5ede` | 直接刪除 |
| `docs/engineering/D129_457_R005_GRAPH_LOADER.md` | `ea707902` | 直接刪除 |
| `docs/engineering/D129_464_R005_DETECTION_PROBE.md` | `978bf6ce` | 直接刪除 |
| `docs/engineering/D131_459_MAC_E2E_CONTACT.jpg` | `398cdbdd` | 直接刪除 |
| `docs/engineering/D131_459_MAC_E2E_RECEIPT.json` | `398cdbdd` | 直接刪除 |
| `docs/engineering/D132_417_CROSS_CAMERA_RESULTS.json` | `b487dda7` | 直接刪除 |
| `docs/engineering/D133_PLAYBACK_MEASURED_RESULTS_20261108.md` | `991abd71` | 濃縮後移除（重點併入主題 README） |
| `docs/engineering/D133_PLAYBACK_PROXY_MEASUREMENT_20261108.md` | `3b2cacf8` | 濃縮後移除（重點併入主題 README） |
| `docs/engineering/D78_ENGINEERING_RECEIPT.md` | `50a506d5` | 直接刪除 |
| `docs/engineering/DEMO_DEPENDENCY_INVENTORY_20261108.json` | `eff11e47` | 解耦後刪除 |
| `docs/engineering/E8_GPT_PART1_DESIGN_20261128.md` | `c781a3d4` | 濃縮後移除（重點併入主題 README） |
| `docs/engineering/FEAT1_BASELINE_INTEGRATION_20261102.json` | `18d1a287` | 直接刪除 |
| `docs/engineering/FEAT1_BASELINE_INTEGRATION_20261102.md` | `18d1a287` | 直接刪除 |
| `docs/engineering/K7_LATTICE_CONNECTIVITY_20261017.json` | `aaa16f39` | 直接刪除 |
| `docs/engineering/K7_MAP_VERIFICATION_20261017.json` | `1ef9bc95` | 直接刪除 |
| `docs/engineering/K7_MAP_VERIFICATION_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/LIVE_ADAPTIVE_ENTRY_DESIGN_20261128.md` | `f237a302` | 濃縮後移除（重點併入主題 README） |
| `docs/engineering/LIVE_FAR_TARGET_619_20261119.md` | `7e2a1b91` | 直接刪除 |
| `docs/engineering/LIVE_MODE_RELOCK_R1_20261118.md` | `135dca4e` | 濃縮後移除（重點併入主題 README） |
| `docs/engineering/LIVE_MODE_SPIKE_20261115.md` | `7550ac81` | 直接刪除 |
| `docs/engineering/LIVE_PROJECTOR_ARITHMETIC_DESIGN_20261128.md` | `77d614f3` | 濃縮後移除（重點併入主題 README） |
| `docs/engineering/LOCAL_PHASE2_PRODUCT.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/OFFICE_CONTACT_QA_20261016.json` | `e0bc73a9` | 直接刪除 |
| `docs/engineering/OFFICE_CONTACT_SPATIAL_QA.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/OFFICE_DEMO_REVIEW_FOLLOWUP_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/OFFICE_MARKER_DIAGNOSIS_20261016.md` | `54265f03` | 直接刪除 |
| `docs/engineering/OFFICE_MVP_AGENT_AUDIT.md` | `64f7aae6` | 直接刪除 |
| `docs/engineering/OFFICE_PERSON_PRESET_SPLIT_20261017.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/OFFICE_PIPELINE_MAP.md` | `64f7aae6` | 直接刪除 |
| `docs/engineering/OFFICE_PRESETS_20261016.json` | `84b4ba05` | 解耦後刪除 |
| `docs/engineering/OFFICE_PRESETS_20261016.md` | `54265f03` | 直接刪除 |
| `docs/engineering/OFFICE_PRESET_ISOLATION_20261016.json` | `a4d93d0b` | 直接刪除 |
| `docs/engineering/OFFICE_PRESET_ISOLATION_20261016.md` | `64f7aae6` | 直接刪除 |
| `docs/engineering/OFFICE_REHEARSAL_CHECK_20261018.json` | `f481fe0e` | 直接刪除 |
| `docs/engineering/OFFICE_REHEARSAL_CHECK_20261018.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/P1_ENGINEERING_ACCEPTANCE_20261026.md` | `784a6e40` | 直接刪除 |
| `docs/engineering/P1_REPORTED_GAP_DIAGNOSIS_20261027.md` | `6d2b4c43` | 直接刪除 |
| `docs/engineering/PHASE2_INTEGRATION.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/PHASE2_LOCAL_BATCH_ABC.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/PHASE2_LOCAL_REPAIR_0511.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/Q1Q5_AB_GAP_REVIEW.md` | `9be20ada` | 直接刪除 |
| `docs/engineering/Q1Q5_BASELINE_ACCEPTANCE.md` | `4f3cb8b6` | 直接刪除 |
| `docs/engineering/Q1Q5_BASELINE_DECISIONS.md` | `8aed1822` | 直接刪除 |
| `docs/engineering/Q1Q5_BASELINE_INTEGRATION.md` | `3a87bc52` | 直接刪除 |
| `docs/engineering/Q1Q5_DYNAMIC_BASELINE.md` | `9be20ada` | 解耦後刪除 |
| `docs/engineering/Q1Q5_DYNAMIC_BASELINE_RESULTS.json` | `9be20ada` | 直接刪除 |
| `docs/engineering/Q1Q5_EVENT_MODES_EXPERIMENT.md` | `9a56bf8f` | 直接刪除 |
| `docs/engineering/Q1Q5_LINKED_ACCEPTANCE.md` | `a8a38a74` | 直接刪除 |
| `docs/engineering/Q1Q5_LINKED_RUNTIME.md` | `9be20ada` | 解耦後刪除 |
| `docs/engineering/Q1Q5_LOCAL_MODEL_COMPARISON.md` | `9be20ada` | 直接刪除 |
| `docs/engineering/Q1Q5_MERGED_REVIEW_NOTES_20261027.md` | `d3b83000` | 直接刪除 |
| `docs/engineering/Q1Q5_PARAMETER_PROPOSAL.md` | `33eb1486` | 直接刪除 |
| `docs/engineering/Q1Q5_PLAYBACK_CONTINUITY.md` | `9be20ada` | 直接刪除 |
| `docs/engineering/Q1Q5_QWEN3_BOTTLENECKS.md` | `9be20ada` | 直接刪除 |
| `docs/engineering/Q1Q5_QWEN_CONTENTION_MIGRATION.md` | `9be20ada` | 直接刪除 |
| `docs/engineering/Q1Q5_QWEN_RUNTIME.md` | `9be20ada` | 直接刪除 |
| `docs/engineering/Q1Q5_R004_REVIEW_RETURN_STATUS.md` | `927cc353` | 直接刪除 |
| `docs/engineering/Q1Q5_RESPONSE_V2_CONSUMER_COMPATIBILITY.md` | `e23ef163` | 直接刪除 |
| `docs/engineering/Q1Q5_REVIEW_403_DIAGNOSIS_20261103.md` | `9a470165` | 直接刪除 |
| `docs/engineering/Q1Q5_REVIEW_CLOSEOUT.md` | `28653792` | 直接刪除 |
| `docs/engineering/Q1Q5_REVIEW_FIXES_20261026.md` | `06f5da47` | 直接刪除 |
| `docs/engineering/Q1Q5_SCOPE_PINS_RC4_20261027.md` | `7aed8a5b` | 直接刪除 |
| `docs/engineering/R004_A4B4_SCRIPT_FREEZE_20261029.md` | `48133c1a` | 直接刪除 |
| `docs/engineering/R004_A4_1_SCRIPT_DRAFT_20261027.md` | `20118373` | 直接刪除 |
| `docs/engineering/R004_B4_1_SCRIPT_DRAFT_20261027.md` | `5ceedac1` | 直接刪除 |
| `docs/engineering/R004_BUILD_RECEIPT.md` | `f263c3c9` | 直接刪除 |
| `docs/engineering/R004_D124_RERENDER_RECEIPT.md` | `62a89796` | 濃縮後移除（重點併入主題 README） |
| `docs/engineering/R004_D89_FEASIBILITY_20261027.md` | `c8f6f42f` | 直接刪除 |
| `docs/engineering/R004_EVENT_RUNS_RECEIPT.json` | `49fac712` | 直接刪除 |
| `docs/engineering/R004_EVENT_RUNS_RECEIPT.md` | `9394b602` | 解耦後刪除 |
| `docs/engineering/R004_GRAPH_CHECK.json` | `70291179` | 直接刪除 |
| `docs/engineering/R004_GRAPH_CHECK.md` | `b3427e0d` | 直接刪除 |
| `docs/engineering/R004_INDEX_RECEIPT.md` | `89d00a73` | 直接刪除 |
| `docs/engineering/R004_REVIEW_V2.md` | `9be20ada` | 直接刪除 |
| `docs/engineering/R004_RUN_CLOCK_DECLARATIONS_20261026.md` | `0fbdc23a` | 直接刪除 |
| `docs/engineering/RQ1_GROUND_INTERVAL_RESULTS_20261018.json` | `5672feee` | 解耦後刪除 |
| `docs/engineering/RQ1_GROUND_INTERVAL_RESULTS_20261018.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/SHARED_WORKBENCH.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/SOURCE_PRESENTATION_WORKBENCH.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/WORKBENCH_EXPERIMENT_COVERAGE.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/WORKBENCH_INVESTIGATION_GALLERY.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/WORKBENCH_RUN_STUDY.md` | `3d012ff9` | 直接刪除 |
| `docs/engineering/d127_412_baseline_20261104.json` | `fe0d3335` | 直接刪除 |
| `docs/engineering/d127_412_file_decisions_20261104.json` | `fe0d3335` | 直接刪除 |
| `docs/engineering/d127_412_repaired_results_20261104.json` | `fe0d3335` | 直接刪除 |
| `docs/engineering/d127_413_speed_review_20261104.json` | `5a415c44` | 直接刪除 |
| `docs/engineering/d127_418_preview_pixel_diagnostics.json` | `39b9c432` | 直接刪除 |
| `docs/engineering/d127_418_preview_v2_authorization.json` | `39b9c432` | 直接刪除 |
| `docs/engineering/d127_420_split_mapping_20261104.json` | `ce8d5ede` | 直接刪除 |
| `docs/engineering/figures/k7/WALK_1F_AUDITORIUM.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_CLASS101.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_CLASS102.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_CLASS103.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_CORRIDOR_01.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_CORRIDOR_02.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_CORRIDOR_03.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_CORRIDOR_04.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_MAIN_ENTRANCE.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_MEETINGROOM.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_OFFICE.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_RESTAURANT_A.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_RESTAURANT_B.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_SIDE_ENTRANCE.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/k7/WALK_1F_STORAGE.png` | `9539d8fe` | 解耦後刪除 |
| `docs/engineering/figures/rq1_distance_and_length.png` | `5672feee` | 解耦後刪除 |
| `docs/engineering/figures/rq1_plan_view.png` | `5672feee` | 解耦後刪除 |
| `docs/evaluation/AGENT_ZERO_CANDIDATES_629.md` | `38f33abc` | 直接刪除 |
| `docs/evaluation/DESIGN_QA_20261124.md` | `99fac604` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/E3_SCORER_RECOMPUTE_20261122.md` | `9d7aa237` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/E5_NUMBERS_TABLE_20261124.md` | `a0ffdc6a` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/E6_ANSWER_TABLE_20261124.md` | `30563f0f` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/E6_PLAN_20261124.md` | `ca1b396f` | 解耦後刪除 |
| `docs/evaluation/E7_COLAB_UPLOAD_PACK_SPEC_V1.md` | `6af89cd6` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/F4_INDEPENDENT_RECOMPUTE_20261123.md` | `8fcce162` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/LIVE_DETECTION_20261117.md` | `2e654b26` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/LIVE_DETECTION_SCHEDULE_D273_20261118.md` | `f237a302` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/LIVE_DETECTION_SCHEDULE_JOINT_20261117.md` | `2e654b26` | 直接刪除 |
| `docs/evaluation/LIVE_HARDSET_COMPARE_V1.md` | `29110958` | 直接刪除 |
| `docs/evaluation/LIVE_HARDSET_V1.md` | `f51c5362` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/LIVE_MODE_A4_REGRESSION_20261116.md` | `19469bbb` | 解耦後刪除 |
| `docs/evaluation/LIVE_MODE_ADJUDICATION_20261116.md` | `0f1d5d11` | 直接刪除 |
| `docs/evaluation/LIVE_MODE_ADVISOR_20261116.md` | `4520e1ac` | 解耦後刪除 |
| `docs/evaluation/LIVE_MODE_PEOPLE_GROUPING_20261117.md` | `8988440d` | 直接刪除 |
| `docs/evaluation/LIVE_MODE_SPIKE_20261115.md` | `049cb825` | 直接刪除 |
| `docs/evaluation/LIVE_MODE_T1_20261115.md` | `049cb825` | 直接刪除 |
| `docs/evaluation/LIVE_MODE_TRACKER_20261116.md` | `049cb825` | 直接刪除 |
| `docs/evaluation/LIVE_OUTDOOR_COVERAGE_GAP_630_20261120.md` | `87dd61fb` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/LIVE_SCHEDULE_20261117.md` | `341f57d4` | 直接刪除 |
| `docs/evaluation/Q4_PRESENCE_EVAL_V1.md` | `8b983392` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/R004_A4B4_SCENARIO_CARDS_V2_1_4ACTOR.md` | `2c565987` | 直接刪除 |
| `docs/evaluation/R004_A4B4_SCENARIO_CARDS_V2_4ACTOR.md` | `f2786915` | 直接刪除 |
| `docs/evaluation/R004_A4B4_SCENARIO_V2_1_4ACTOR_CLEARANCE_REPORT.json` | `2c565987` | 直接刪除 |
| `docs/evaluation/R004_A4B4_SCENARIO_V2_1_4ACTOR_DP1_ESTIMATE.json` | `f2786915` | 直接刪除 |
| `docs/evaluation/R004_A4B4_SCENARIO_V2_1_4ACTOR_DRAFT.json` | `f2786915` | 解耦後刪除 |
| `docs/evaluation/R004_A4B4_SCENARIO_V2_2_CODEX_FIXLOG.md` | `c848cf5a` | 解耦後刪除 |
| `docs/evaluation/R004_A4B4_SCENARIO_V2_3_CODEX_FIXLOG.md` | `d045df11` | 解耦後刪除 |
| `docs/evaluation/R004_A4B4_SCENARIO_V2_4ACTOR_CLEARANCE_REPORT.json` | `45353d41` | 直接刪除 |
| `docs/evaluation/R004_A4B4_SCENARIO_V2_4ACTOR_DP1_ESTIMATE.json` | `896e568a` | 直接刪除 |
| `docs/evaluation/R004_A4B4_SCENARIO_V2_4ACTOR_DRAFT.json` | `896e568a` | 解耦後刪除 |
| `docs/evaluation/R004_STATIC_QUESTIONABLE_OBJECTS_20261029.md` | `7617ffec` | 直接刪除 |
| `docs/evaluation/RECORDED_RULE_VS_LLM_D325_20261118.md` | `c3a4be43` | 直接刪除 |
| `docs/evaluation/RULE_VS_LLM_RECORDED_AND_LIVE_20261120.md` | `6c318377` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/TEAM_REVIEW_PACK_REGISTRY.md` | `c326e4e5` | 直接刪除 |
| `docs/evaluation/VISION_AGENT_RECORDED_20261120.md` | `05af7944` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/W2_ACTIVE_AGENT_20261120.md` | `9d7aa237` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/WP5_DRYRUN_ESTIMATE_20261115.md` | `b95c3bb3` | 直接刪除 |
| `docs/evaluation/WP5_OPENAI_CALIBRATION_20261115.md` | `92a4b0c7` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/e6-occlusion-routes/E6_ROUTES_DESIGN_20261127.md` | `64f7aae6` | 直接刪除 |
| `docs/evaluation/e6-occlusion-routes/E6_ROUTES_DESIGN_CHECK_20261127.json` | `64f7aae6` | 直接刪除 |
| `docs/evaluation/e6-occlusion-routes/E6_ROUTES_RECORDING_20261127.md` | `64f7aae6` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/e6-occlusion-routes/README.md` | `64f7aae6` | 直接刪除 |
| `docs/evaluation/live_detection_20261117/acceptance.json` | `70e92239` | 直接刪除 |
| `docs/evaluation/live_detection_20261117/diagnosis_frame_stats.json` | `b74bc723` | 直接刪除 |
| `docs/evaluation/live_detection_20261117/diagnosis_frames.jpg` | `b74bc723` | 直接刪除 |
| `docs/evaluation/live_detection_20261117/entry_threshold_attribution.json` | `efb2f498` | 直接刪除 |
| `docs/evaluation/live_detection_20261117/joint_schedule_validation.json` | `2e654b26` | 直接刪除 |
| `docs/evaluation/live_detection_20261118/d273_validation.json` | `8e60b13c` | 直接刪除 |
| `docs/evaluation/live_mode_a4_regression_20261116/SHA256SUMS.txt` | `557d85df` | 直接刪除 |
| `docs/evaluation/live_mode_a4_regression_20261116/asks_target_distance.txt` | `557d85df` | 直接刪除 |
| `docs/evaluation/live_mode_a4_regression_20261116/bench_oracle_sweep.json` | `557d85df` | 直接刪除 |
| `docs/evaluation/live_mode_a4_regression_20261116/bench_repro_gate3_gate4.json` | `557d85df` | 直接刪除 |
| `docs/evaluation/live_mode_a4_regression_20261116/trace_ticks.py` | `557d85df` | 直接刪除 |
| `docs/evaluation/live_mode_adjudication_20261116/COLAB_REPORT.md` | `0f1d5d11` | 直接刪除 |
| `docs/evaluation/live_mode_adjudication_20261116/ENV.json` | `0f1d5d11` | 直接刪除 |
| `docs/evaluation/live_mode_adjudication_20261116/SHA256SUMS.txt` | `0f1d5d11` | 直接刪除 |
| `docs/evaluation/live_mode_adjudication_20261116/colab_score.json` | `0f1d5d11` | 直接刪除 |
| `docs/evaluation/live_mode_adjudication_20261116/colab_summary.json` | `0f1d5d11` | 直接刪除 |
| `docs/evaluation/live_mode_adjudication_20261116/hardware.json` | `0f1d5d11` | 直接刪除 |
| `docs/evaluation/live_mode_adjudication_20261116/openai_score.json` | `0f1d5d11` | 直接刪除 |
| `docs/evaluation/live_mode_advisor_20261116/SHA256SUMS.txt` | `cdb12496` | 直接刪除 |
| `docs/evaluation/live_mode_advisor_20261116/SHA256SUMS_replay.txt` | `4520e1ac` | 直接刪除 |
| `docs/evaluation/live_mode_advisor_20261116/SHA256SUMS_round2.txt` | `4520e1ac` | 直接刪除 |
| `docs/evaluation/live_mode_advisor_20261116/nocost_t1_summary.json` | `3f14e6f9` | 直接刪除 |
| `docs/evaluation/live_mode_advisor_20261116/round2_t1_summary.json` | `4520e1ac` | 直接刪除 |
| `docs/evaluation/live_mode_advisor_20261116/t1_summary.json` | `3f14e6f9` | 直接刪除 |
| `docs/evaluation/live_mode_design_v2_20261115/SHA256SUMS_local.txt` | `049cb825` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/SHA256SUMS.txt` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/capsule_n6scene_320x180_r1.summary.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/capsule_n6scene_320x180_r2.summary.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/glb_n6scene_320x180_r1.summary.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/glb_n6scene_320x180_r2.summary.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/glb_spikescene_320x180_r1.summary.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/glb_spikescene_320x180_r2.summary.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/idle_side_by_side.png` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/load.log` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/n6_2cam_3fps_r1.latency.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/n6_2cam_3fps_r2.latency.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/n6_2cam_4fps_r1.latency.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/n6_2cam_4fps_r2.latency.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/n6_3cam_2fps_r1.latency.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/n6_3cam_2fps_r2.latency.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/n6_3cam_5fps_r1.latency.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/n6_3cam_5fps_r2.latency.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/npm_test.txt` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/run_side_by_side.png` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/shots.meta.json` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/switch_after_side_by_side.png` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/switch_before_side_by_side.png` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_n6_20261115/walk_side_by_side.png` | `971b9763` | 直接刪除 |
| `docs/evaluation/live_mode_people_grouping_20261117/SHA256SUMS.txt` | `8988440d` | 直接刪除 |
| `docs/evaluation/live_mode_people_grouping_20261117/bench_after.json` | `8988440d` | 直接刪除 |
| `docs/evaluation/live_mode_people_grouping_20261117/bench_before.json` | `8988440d` | 直接刪除 |
| `docs/evaluation/live_mode_people_grouping_20261117/per_stream_review.json` | `8988440d` | 直接刪除 |
| `docs/evaluation/live_mode_people_grouping_20261117/trace_ticks_27_34_after.txt` | `8988440d` | 直接刪除 |
| `docs/evaluation/live_mode_spike_20261115/SHA256SUMS_local.txt` | `049cb825` | 直接刪除 |
| `docs/evaluation/live_mode_spike_20261115/cpu_3cam_320_5fps.latency.json` | `5af38c2d` | 直接刪除 |
| `docs/evaluation/live_mode_spike_20261115/cpu_3cam_640_5fps.latency.json` | `5af38c2d` | 直接刪除 |
| `docs/evaluation/live_mode_spike_20261115/cpu_8cam_320_2fps.latency.json` | `5af38c2d` | 直接刪除 |
| `docs/evaluation/live_mode_spike_20261115/side_by_side_cpu_3cam_320_5fps.png` | `5af38c2d` | 直接刪除 |
| `docs/evaluation/live_mode_t1_20261115/SHA256SUMS_local.txt` | `049cb825` | 直接刪除 |
| `docs/evaluation/live_mode_t1_20261115/t1_summary.json` | `2b14a84e` | 直接刪除 |
| `docs/evaluation/live_mode_tracker_20261116/SHA256SUMS_gate.txt` | `3f406e5e` | 直接刪除 |
| `docs/evaluation/live_mode_tracker_20261116/SHA256SUMS_replay.txt` | `3f406e5e` | 直接刪除 |
| `docs/evaluation/live_mode_tracker_20261116/bench_final.json` | `3f406e5e` | 直接刪除 |
| `docs/evaluation/live_mode_tracker_20261116/gate_t1_summary.json` | `3f406e5e` | 直接刪除 |
| `docs/evaluation/live_schedule_20261117/receipt.json` | `341f57d4` | 直接刪除 |
| `docs/evaluation/rule_vs_llm_20261120/SHA256SUMS.txt` | `6c318377` | 直接刪除 |
| `docs/evaluation/rule_vs_llm_20261120/analyze_recorded.py` | `f48e3979` | 直接刪除 |
| `docs/evaluation/rule_vs_llm_20261120/charts.py` | `6c318377` | 直接刪除 |
| `docs/evaluation/rule_vs_llm_20261120/decision_point_candidates.png` | `f48e3979` | 直接刪除 |
| `docs/evaluation/rule_vs_llm_20261120/llm_latency.png` | `f48e3979` | 直接刪除 |
| `docs/evaluation/rule_vs_llm_20261120/lost_seconds_by_cause.png` | `6c318377` | 直接刪除 |
| `docs/evaluation/rule_vs_llm_20261120/recorded_stats.json` | `f48e3979` | 濃縮後移除（重點併入主題 README） |
| `docs/evaluation/vision_agent_20261120/fig_summary.png` | `b6e99c9d` | 直接刪除 |
| `docs/evaluation/w1_frame_eval_20261120/fig_f1_by_stratum.png` | `7809aa13` | 直接刪除 |
| `docs/evaluation/wp5_dp4_20261117/dry_run_report.json` | `92a4b0c7` | 直接刪除 |
| `docs/evaluation/wp5_dp4_20261117/verification.json` | `92a4b0c7` | 直接刪除 |
| `docs/history/ARTIFACT_LEDGER.md` | `ef71fc7b` | 解耦後刪除 |
| `docs/history/CLEANUP_CANDIDATES_D138.md` | `1eba6b21` | 直接刪除 |
| `docs/history/CLEANUP_GATE_D163.md` | `64f7aae6` | 直接刪除 |
| `docs/history/COORDINATOR_HANDOFFS_20261025_20261127.md` | `54265f03` | 直接刪除 |
| `docs/history/CQ37_LONG_TIMELINE_20261030.json` | `f9aa20b4` | 直接刪除 |
| `docs/history/CQ42T_DEMO_CHECKERS_20261031.json` | `1caca21c` | 直接刪除 |
| `docs/history/D78_ENGINEERING_20261026.json` | `50a506d5` | 直接刪除 |
| `docs/history/P1_ENGINEERING_ACCEPTANCE_20261026.json` | `784a6e40` | 直接刪除 |
| `docs/history/PHASE2_INTEGRATION_HARDENING.md` | `4271b2bd` | 直接刪除 |
| `docs/history/PHASE2_INTEGRATION_VALIDATION.md` | `4271b2bd` | 直接刪除 |
| `docs/history/PORTABLE_PACKAGE_20261026.json` | `875a33b1` | 直接刪除 |
| `docs/history/Q1Q5_BASELINE_PREPARATION_RECEIPT_20261024.json` | `4f3cb8b6` | 直接刪除 |
| `docs/history/Q1Q5_CONTRACT_B_ALIGNMENT_20261026.json` | `8b7e3669` | 直接刪除 |
| `docs/history/Q1Q5_CONTRACT_B_LATEST_20261026.json` | `06f5da47` | 直接刪除 |
| `docs/history/Q1Q5_LINKED_ACCEPTANCE_20261024.json` | `a8a38a74` | 直接刪除 |
| `docs/history/Q1Q5_PLAYBACK_ACCEPTANCE_20261024.json` | `9be20ada` | 直接刪除 |
| `docs/history/Q1Q5_R004_REVIEW_RETURN_20261025.json` | `927cc353` | 直接刪除 |
| `docs/history/Q1Q5_RC3_RERECORD_PREPARATION_20261026.json` | `e057a5a5` | 直接刪除 |
| `docs/history/Q1Q5_RC3_RERECORD_RESULTS_20261026.json` | `e057a5a5` | 直接刪除 |
| `docs/history/Q1Q5_RC4_RERECORD_PREPARATION_20261027.json` | `e057a5a5` | 直接刪除 |
| `docs/history/Q1Q5_RC5_RERECORD_RESULTS_20261027.json` | `cc7f5517` | 直接刪除 |
| `docs/history/Q1Q5_REVIEW_CLOSEOUT_20261025.json` | `28653792` | 直接刪除 |
| `docs/history/Q1Q5_REVIEW_FIXES_20261026.json` | `e8ff33c4` | 直接刪除 |
| `docs/history/R004_FORMAL_CONTEXT_20261026.json` | `f159ac8e` | 直接刪除 |
| `docs/history/R004_FORMAL_METADATA_STATUS_20261026.json` | `d3b83000` | 直接刪除 |
| `docs/history/R004_GRAPH_CQ01_HASHES_20261027.json` | `fc36b916` | 直接刪除 |
| `docs/history/R004_GRAPH_CQ01_HASHES_20261028.json` | `0c34287b` | 直接刪除 |
| `docs/history/R004_GRAPH_RECEIPT_HASHES_20261027.json` | `d3b83000` | 直接刪除 |
| `docs/history/R004_PREREVIEW_V2_PUBLICATION_20261024.json` | `9402c915` | 直接刪除 |
| `docs/history/RESEARCH_TIMELINE.md` | `75f4bcd6` | 濃縮後移除（重點併入主題 README） |
| `docs/history/STATUS.md` | `519e8744` | 直接刪除 |
| `docs/history/YYIN_MAIN_PACK_20261028.json` | `41f3462d` | 直接刪除 |
| `docs/history/YYIN_REVIEW_PACK_20261030.json` | `332a717b` | 直接刪除 |
| `docs/history/branch_inventory_before_20261109.csv` | `75f4bcd6` | 直接刪除 |
| `docs/history/p1_gap_diagnosis_20261027/frames.csv` | `0f8be9f2` | 直接刪除 |
| `docs/history/p1_gap_diagnosis_20261027/summary.json` | `0f8be9f2` | 直接刪除 |
| `docs/history/q1q5_ab_gap_20261025/frames.csv` | `c52cb90d` | 直接刪除 |
| `docs/history/q1q5_ab_gap_20261025/gap-timing.svg` | `c52cb90d` | 直接刪除 |
| `docs/history/q1q5_ab_gap_20261025/input-pins.json` | `c52cb90d` | 直接刪除 |
| `docs/history/q1q5_ab_gap_20261025/topdown-projections.json` | `c52cb90d` | 直接刪除 |
| `docs/history/q1q5_ab_gap_20261025/topdown-static.json` | `c52cb90d` | 直接刪除 |
| `docs/history/q1q5_ab_gap_20261025/topdown.svg` | `c52cb90d` | 直接刪除 |
| `docs/history/q1q5_ab_gap_20261025/verification.json` | `9be20ada` | 直接刪除 |
| `docs/history/screenshots/d128_w_a5_core_screens_synthetic.png` | `54265f03` | 直接刪除 |
| `docs/history/screenshots/d128_w_a5_search_wall_synthetic.png` | `54265f03` | 直接刪除 |
| `docs/history/screenshots/d128_w_a5_tracking_topdown_synthetic.png` | `54265f03` | 直接刪除 |
| `docs/index/CODE_DOC_MAP.md` | `1d481881` | 濃縮後移除（重點併入主題 README） |
| `docs/index/CODE_DOC_MAP_DELTA_20261124.md` | `64f7aae6` | 直接刪除 |
| `docs/index/CODE_DOC_MAP_INACTIVE.md` | `54265f03` | 直接刪除 |
| `docs/index/DEMO_INDEX.md` | `1d481881` | 濃縮後移除（重點併入主題 README） |
| `docs/index/LOCAL_DELETION_RECORD_20261130.md` | `68b0749e` | 濃縮後移除（重點併入主題 README） |
| `docs/index/SWEEP_D319_PASS1_20261119.md` | `4faa5327` | 直接刪除 |
| `docs/operations/AC7_B05_TRACK_HASH_20261127.md` | `32f764f7` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/ADJUDICATION_COLAB_PACK_20261116.md` | `0f1d5d11` | 直接刪除 |
| `docs/operations/APIGUARD_CACHE_20261124.md` | `b1be1874` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/BRANCH_DELETE_LIST_20261130.md` | `df31fc99` | 直接刪除 |
| `docs/operations/BROWSER_HEADLESS_20261118.md` | `c0498745` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/CODEX_W_SUPPORT_20261124.md` | `64f7aae6` | 直接刪除 |
| `docs/operations/CQ41_REPLAY_LAUNCH_RECEIPT_20261102.json` | `660c8cd8` | 直接刪除 |
| `docs/operations/CX_H6_8CAM_20261123.md` | `79a8d6d0` | 直接刪除 |
| `docs/operations/D132_417_CROSS_CAMERA_HANDOFF.md` | `a3e526ad` | 解耦後刪除 |
| `docs/operations/D134_445_MAC_INTEGRATION.md` | `a3e526ad` | 直接刪除 |
| `docs/operations/D135_487_MAC_UI_ACCEPTANCE.md` | `a3e526ad` | 直接刪除 |
| `docs/operations/D139_CLASS_COUNTS_COMPOSITION_20261108.json` | `fb490ceb` | 直接刪除 |
| `docs/operations/DEMO_720_SCREENSHOT_REVIEW_20261124.md` | `7a390e4c` | 直接刪除 |
| `docs/operations/DEMO_ACCEPTANCE_COMPOSITION_20261108.json` | `f1c28255` | 直接刪除 |
| `docs/operations/DEMO_OWNED_DEPENDENCIES_20261108.md` | `e8ac32ad` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/DEMO_PY312_LOCK_SYNC_20261108.json` | `7e97c615` | 直接刪除 |
| `docs/operations/DEMO_PY312_LOCK_SYNC_20261108.md` | `7e97c615` | 直接刪除 |
| `docs/operations/DEMO_SCRIPT_ACCEPTANCE_V1.md` | `e07f44cc` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/DEMO_ZERO_COST_720_20261124.md` | `64f7aae6` | 直接刪除 |
| `docs/operations/E3_CASES_20261122.md` | `26791730` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/E3_FIGURES_20261123.md` | `d717ba82` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/E3_REAPPEARANCES_20261122.md` | `20d7c691` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/E6_ARMS_DRYRUN_721.md` | `5a58cdbb` | 直接刪除 |
| `docs/operations/E8B_VISPATROL_REPRO_20261129.md` | `c781a3d4` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/E8_HANDOFF_REPLAY_PREP_20261129.md` | `c2bdb180` | 直接刪除 |
| `docs/operations/E8_VEGA_REPRO_20261129.md` | `c781a3d4` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/E8_VEGA_VISUAL_PATROL_DECISION_20261129.md` | `1fbbf7a9` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/EVENT_NAMES.md` | `16c796ee` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/F3_AGENT_TAKEOVER_657.md` | `ffe7add2` | 直接刪除 |
| `docs/operations/FEAT5_UIF_INTEGRATION_20261103.json` | `3f81637b` | 直接刪除 |
| `docs/operations/FEAT6_RESPONSE_V2_COMPOSITION_20261102.json` | `5f4ed678` | 直接刪除 |
| `docs/operations/ISSUES_AND_FIXES_20261115.md` | `788c915d` | 直接刪除 |
| `docs/operations/LIVE_AB_RECORDING_20261118.md` | `c8795deb` | 直接刪除 |
| `docs/operations/LIVE_AGENT_675_20261123.md` | `4d60514e` | 直接刪除 |
| `docs/operations/LIVE_AGENT_OFFLINE_20261124.md` | `7de93b93` | 直接刪除 |
| `docs/operations/LIVE_COLOR_GATE_676_20261123.md` | `4d60514e` | 直接刪除 |
| `docs/operations/LIVE_COLOR_GATE_EVIDENCE_20261124.md` | `97dad986` | 直接刪除 |
| `docs/operations/LIVE_DETECTION_HANDOFF_20261117.md` | `11a3eace` | 直接刪除 |
| `docs/operations/LIVE_ENTRY_D422_20261129.md` | `4ab69188` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/LIVE_MODE_AB_HANDOFF_20261129.md` | `77104c8b` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/LIVE_MODE_HANDOFF_20261116.md` | `85b37f2f` | 直接刪除 |
| `docs/operations/LIVE_R2_ENTRY_VALIDATION_20261128.md` | `24f11e51` | 直接刪除 |
| `docs/operations/LIVE_RELOCK_R2_PLAN_20261124.md` | `74dca6fb` | 直接刪除 |
| `docs/operations/LIVE_SCHEDULE_HANDOFF_20261117.md` | `12e58b50` | 直接刪除 |
| `docs/operations/LIVE_SHARED_STYLE_633_20261124.md` | `30023916` | 直接刪除 |
| `docs/operations/LOCAL_CAMERA_EVENT_RESEARCH_HANDOFF.md` | `3d012ff9` | 直接刪除 |
| `docs/operations/LOCAL_LAYOUT_D171.md` | `1d481881` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/N6_CEILING_D302_20261118.md` | `3c545fe5` | 直接刪除 |
| `docs/operations/OFFICE_DEMO_LAUNCHER.md` | `e07f44cc` | 解耦後刪除 |
| `docs/operations/POSTER_REVISION_PLAN_20261130.md` | `729693e2` | 直接刪除 |
| `docs/operations/Q1Q5_DEMO_LAUNCH.md` | `1d481881` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/Q1Q5_LOCAL_TEST_SETUP.md` | `fa9a199a` | 直接刪除 |
| `docs/operations/Q1Q5_P1_START.md` | `784a6e40` | 直接刪除 |
| `docs/operations/Q1Q5_P1_WALKTHROUGH_CHECKLIST.md` | `6f70e601` | 直接刪除 |
| `docs/operations/Q1Q5_QUERY_ALIAS_458_HANDOFF.md` | `38bb0aec` | 直接刪除 |
| `docs/operations/Q1Q5_RC3_RERECORD.md` | `cc7f5517` | 直接刪除 |
| `docs/operations/R004_EIGHT_CAMERA_DELIVERY_20261114.md` | `d045df11` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/RECORDED_8CAM_HANDOFF_PROJECTION_20261129.md` | `3c332731` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/RECORDED_WORKBENCH_FOLLOWUPS_20261129.md` | `9bfaefd4` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/RED_B1_DEMO_20261129.md` | `64f7aae6` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/REPRODUCE_LINUX_MACOS.md` | `1d481881` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/TEAM_EVAL_P1_C09_20261102.json` | `aaf660d7` | 直接刪除 |
| `docs/operations/TEAM_EVAL_P1_INPUTS_20261102.json` | `5442e6f3` | 解耦後刪除 |
| `docs/operations/VEGA_R1_RECORDED_WORKBENCH_AUDIT_20261129.md` | `4f78e29a` | 直接刪除 |
| `docs/operations/WORKBENCH_3D_710_20261124.md` | `e008d715` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/WORKBENCH_RECORDED_ESTIMATE_20261118.md` | `18b074c9` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/WP5_COLAB_L4_README.md` | `710154e5` | 解耦後刪除 |
| `docs/operations/WP5_DP4_HANDOFF_20261117.md` | `92a4b0c7` | 解耦後刪除 |
| `docs/operations/WP5_PACKS_20261115.md` | `d131512a` | 濃縮後移除（重點併入主題 README） |
| `docs/operations/YYIN_S2_V0_PILOT_20261102.md` | `5e8291c2` | 直接刪除 |
| `docs/operations/q1q5_local_handoff_20261025/BASELINE_READINESS.md` | `1761c70f` | 直接刪除 |
| `docs/operations/q1q5_local_handoff_20261025/CURRENT.md` | `1761c70f` | 直接刪除 |
| `docs/operations/q1q5_local_handoff_20261025/DELIVERY_COMPOSITION.json` | `1761c70f` | 直接刪除 |
| `docs/operations/q1q5_local_handoff_20261025/DEMO_V1_HANDOFF.md` | `1761c70f` | 直接刪除 |
| `docs/operations/q1q5_local_handoff_20261025/HANDOFF_REQUIREMENTS.json` | `1761c70f` | 直接刪除 |
| `docs/operations/q1q5_local_handoff_20261025/LOCAL_ARTIFACTS.json` | `1761c70f` | 解耦後刪除 |
| `docs/operations/q1q5_local_handoff_20261025/README.md` | `1761c70f` | 直接刪除 |
| `docs/specs/EPIC_D_AGENTIC_V1.md` | `c5d447fd` | 直接刪除 |
| `docs/specs/REPORT_DELIVERABLE_SPEC.md` | `de76fe88` | 濃縮後移除（重點併入主題 README） |
| `docs/specs/UI_REDESIGN_V1.md` | `546b3eeb` | 濃縮後移除（重點併入主題 README） |
| `notebooks/agent_decision/colab_l4.ipynb` | `ca85b9fc` | 解耦後刪除 |
| `report/agent-versus-rules/F5_PAPER_DRAFT.md` | `64f7aae6` | 濃縮後移除（重點併入主題 README） |
| `report/agent-versus-rules/README.md` | `64f7aae6` | 直接刪除 |
| `report/data/api_cost_summary.csv` | `d843a69d` | 解耦後刪除 |
| `report/data/e6_formal_results.csv` | `11021c0d` | 濃縮後移除（重點併入主題 README） |
| `report/data/e7_laya_results.csv` | `11021c0d` | 濃縮後移除（重點併入主題 README） |
| `report/data/e8_r1_results.csv` | `5b605a51` | 濃縮後移除（重點併入主題 README） |
| `report/figures/FIGURES.md` | `e8ac32ad` | 濃縮後移除（重點併入主題 README） |
| `report/figures/e8_vega_r1/fig_e8v_cases.png` | `50f0821e` | 解耦後刪除 |
| `report/figures/e8_vega_r1/fig_e8v_cases.svg` | `c09ec9e1` | 解耦後刪除 |
| `report/figures/e8_vega_r1/fig_e8v_e3c2_timeline.png` | `50f0821e` | 解耦後刪除 |
| `report/figures/e8_vega_r1/fig_e8v_e3c2_timeline.svg` | `c09ec9e1` | 解耦後刪除 |
| `report/figures/e8_vega_r1/fig_e8v_latency.png` | `50f0821e` | 解耦後刪除 |
| `report/figures/e8_vega_r1/fig_e8v_latency.svg` | `c09ec9e1` | 解耦後刪除 |
| `report/figures/e8_vega_r2/fig_e8v_cases.png` | `1fbbf7a9` | 直接刪除 |
| `report/figures/e8_vega_r2/fig_e8v_e3c2_timeline.png` | `1fbbf7a9` | 直接刪除 |
| `report/figures/e8_vega_r2/fig_e8v_latency.png` | `1fbbf7a9` | 直接刪除 |
| `report/figures/fig10_decision_flow.jpg` | `1d4ac038` | 解耦後刪除 |
| `report/figures/fig10_decision_flow.png` | `1d4ac038` | 解耦後刪除 |
| `report/figures/fig10_decision_flow_wide.jpg` | `978e8870` | 解耦後刪除 |
| `report/figures/fig10_decision_flow_wide.png` | `978e8870` | 解耦後刪除 |
| `report/figures/fig11_scenario_types.jpg` | `63062b81` | 解耦後刪除 |
| `report/figures/fig11_scenario_types.png` | `63062b81` | 解耦後刪除 |
| `report/figures/fig12_hard_case_summary.jpg` | `63062b81` | 解耦後刪除 |
| `report/figures/fig12_hard_case_summary.png` | `63062b81` | 解耦後刪除 |
| `report/figures/fig12_hard_case_summary_wide.jpg` | `5edd0c70` | 解耦後刪除 |
| `report/figures/fig12_hard_case_summary_wide.png` | `5edd0c70` | 解耦後刪除 |
| `report/figures/fig1_e3_e5_summary.jpg` | `9dc0e53c` | 解耦後刪除 |
| `report/figures/fig1_e3_e5_summary.png` | `f51b1882` | 解耦後刪除 |
| `report/figures/fig2_five_way_comparison.jpg` | `5b605a51` | 解耦後刪除 |
| `report/figures/fig2_five_way_comparison.png` | `5b605a51` | 解耦後刪除 |
| `report/figures/fig3_latency_breakdown.jpg` | `9dc0e53c` | 解耦後刪除 |
| `report/figures/fig3_latency_breakdown.png` | `f51b1882` | 解耦後刪除 |
| `report/figures/fig8_e6_formal_results.jpg` | `9dc0e53c` | 解耦後刪除 |
| `report/figures/fig8_e6_formal_results.png` | `f51b1882` | 解耦後刪除 |
| `report/figures/fig9_system_architecture.jpg` | `bd2e69ef` | 解耦後刪除 |
| `report/figures/fig9_system_architecture.png` | `bd2e69ef` | 解耦後刪除 |
| `report/figures/fig9_system_architecture_wide.jpg` | `978e8870` | 解耦後刪除 |
| `report/figures/fig9_system_architecture_wide.png` | `978e8870` | 解耦後刪除 |
| `report/figures/sample_placeholder_input.json` | `8137b263` | 解耦後刪除 |
| `report/slides/slides/amidst-q1q5/assets/fig10_decision_flow_wide.svg` | `978e8870` | 解耦後刪除 |
| `report/slides/slides/amidst-q1q5/assets/fig11_scenario_types.svg` | `63062b81` | 解耦後刪除 |
| `report/slides/slides/amidst-q1q5/assets/fig12_hard_case_summary_wide.svg` | `5edd0c70` | 解耦後刪除 |
| `report/slides/slides/amidst-q1q5/assets/fig9_system_architecture_wide.svg` | `978e8870` | 解耦後刪除 |
| `report/slides/slides_print.html` | `729693e2` | 解耦後刪除 |
| `report/video/live_trial_report_20261129.json` | `3e5eb78f` | 濃縮後移除（重點併入主題 README） |
| `report/video/record_live.mjs` | `3e5eb78f` | 直接刪除 |
| `scripts/check_demo_rehearsal.py` | `e8ac32ad` | 退役（解耦後刪除：彩排格式／experiment-env） |
| `scripts/check_demo_script.py` | `e8ac32ad` | 退役（解耦後刪除：彩排格式／experiment-env） |
| `scripts/demo_record_checks.py` | `e8ac32ad` | 退役（解耦後刪除：彩排格式／experiment-env） |
| `scripts/research/experiment_env.py` | `e8ac32ad` | 退役（解耦後刪除：彩排格式／experiment-env） |
| `tests/fixtures/demo_rehearsal/SYNTHETIC/checklist.SYNTHETIC.json` | `e8ac32ad` | 退役（解耦後刪除：彩排格式／experiment-env） |
| `tests/fixtures/demo_rehearsal/SYNTHETIC/fallback-not-rehearsed.SYNTHETIC.json` | `e8ac32ad` | 退役（解耦後刪除：彩排格式／experiment-env） |
| `tests/fixtures/demo_rehearsal/SYNTHETIC/missing-item.SYNTHETIC.json` | `e8ac32ad` | 退役（解耦後刪除：彩排格式／experiment-env） |
| `tests/fixtures/demo_rehearsal/SYNTHETIC/pass-without-evidence.SYNTHETIC.json` | `e8ac32ad` | 退役（解耦後刪除：彩排格式／experiment-env） |
| `tests/fixtures/demo_rehearsal/SYNTHETIC/positive.SYNTHETIC.json` | `e8ac32ad` | 退役（解耦後刪除：彩排格式／experiment-env） |
| `tests/q1q5/test_check_demo_rehearsal.py` | `e8ac32ad` | 退役（解耦後刪除：彩排格式／experiment-env） |
| `tests/unit/research/test_experiment_env.py` | `e8ac32ad` | 退役（解耦後刪除：彩排格式／experiment-env） |

## 9. 2026-12-06 D521 刪除（#977）

依 D521（[#977](https://github.com/Polalalabear/amidst/issues/977) 判定表全部 13 項同意移除）。Git 路徑 2 項由[#994](https://github.com/Polalalabear/amidst/pull/994) 刪除並修正 5 處文件連結；LOCAL 路徑 11 項相對 `local/evidence/`，由協調者於 2026-12-06 [依使用者授權代為刪除](https://github.com/Polalalabear/amidst/issues/977#issuecomment-7449750251)，可由 GitHub 固定提交重建。`openai-951-rows.json` 與兩個親目錄 `tracker-t3-vega-dt-20261205/`、`tracker-t5-q5-events-20261205/` 保留。`data/finalization/reviewed_corridor_scope_checkpoint_v1/checkpoint.json` 內的舊字串不動（資料檔）。

| 路徑 | 最後 commit／SHA-256 | 去向 |
| --- | --- | --- |
| `docs/operations/PHASE1_NEXT_CHAT_PROMPT.md` | `3d012ff9`（SHA-256 `4ebcc4e9…ad208`） | [#994](https://github.com/Polalalabear/amidst/pull/994) 刪除；5 處連結改指 `3d012ff9` 的 blob；可由 `git show 3d012ff9:docs/operations/PHASE1_NEXT_CHAT_PROMPT.md` 取回 |
| `scripts/history/branch_inventory.py` | `75f4bcd6`（SHA-256 `e53626f1…a179a7`） | [#994](https://github.com/Polalalabear/amidst/pull/994) 刪除；可由 `git show 75f4bcd6:scripts/history/branch_inventory.py` 取回 |
| `local/evidence/tracker-t3-vega-dt-20261205/clone/` | 不適用（目錄；內容在 GitHub 固定提交 #956 head `b209e9d8`，可由 `git clone` 後 checkout 該提交重建） | 協調者於 2026-12-06 依 D521 代為刪除 |
| `local/evidence/tracker-t5-q5-events-20261205/clone/` | 不適用（目錄；內容在 GitHub 固定提交 #958 head `7eb45b37`，可由 `git clone` 後 checkout 該提交重建） | 協調者於 2026-12-06 依 D521 代為刪除 |
| `local/evidence/tracker-t3-vega-dt-20261205/issue-body.md` | 不適用（已發布為 #947 本文；刪前 SHA-256 前綴 `fc8e90d8…65499`，完整值未保存） | 協調者於 2026-12-06 依 D521 代為刪除 |
| `local/evidence/tracker-t3-vega-dt-20261205/issue-result.md` | 不適用（已發布為 #947 第 2 則留言；刪前 SHA-256 前綴 `a3992f39…7ee1dc`，完整值未保存） | 協調者於 2026-12-06 依 D521 代為刪除 |
| `local/evidence/tracker-t3-vega-dt-20261205/pr-body.md` | 不適用（已發布為 #956 本文；刪前 SHA-256 前綴 `a968d183…ddc5`，完整值未保存） | 協調者於 2026-12-06 依 D521 代為刪除 |
| `local/evidence/tracker-t5-q5-events-20261205/pr-body-958-7eb45b37.md` | 不適用（已發布為 #958 本文，僅差一個空行；刪前 SHA-256 前綴 `5fc57346…5499`，完整值未保存） | 協調者於 2026-12-06 依 D521 代為刪除 |
| `local/evidence/tracker-t5-q5-events-20261205/pr-body-958-f191d735.md` | 不適用（全文包含於 #958 本文；刪前 SHA-256 前綴 `44435361…4dc`，完整值未保存） | 協調者於 2026-12-06 依 D521 代為刪除 |
| `local/evidence/tracker-t5-q5-events-20261205/event-regression.json` | SHA-256 `55eccee5335b8ba335f6f3de10c03f13af3b32545dd2e0e3ca72644ccb17d4e2`；與 #958 head 的 `report/tracker/data/q5-events/event_audit.json` 逐位元相同 | 協調者於 2026-12-06 依 D521 代為刪除 |
| `local/evidence/tracker-t5-q5-events-20261205/seed-and-openai-regression.json` | SHA-256 `9618964a3850bdc5ca9319b7e4e20607a7f7694eaef8246338124e28120a5aad`；與 #958 head 的 `seed_and_openai.json` 相同 | 協調者於 2026-12-06 依 D521 代為刪除 |
| `local/evidence/tracker-t5-q5-events-20261205/q5-display-confirmation-regression.json` | SHA-256 `4d60f283775dfc62f6accb4969c156023511c64338888352ffb825b8c061d632`；與 #958 head 的 `display_confirmation.json` 相同 | 協調者於 2026-12-06 依 D521 代為刪除 |
| `local/evidence/tracker-t5-q5-events-20261205/openai-951-deps/` | 不適用（目錄；三檔各自固定在 GitHub：`openai_full_950.py`＝提交 `7451957d`（SHA-256 前綴 `9248e729…eef6e`）、`tracker_propb_lowlat_vlm.py`＝提交 `7df2325f`（`d6247461…9ba7`）、`tracker_calibrated_open_vlm.py`＝提交 `629533e1`（`15ca2ea8…bd2d6`）；重現步驟用 `pin()` 從固定提交重抓） | 協調者於 2026-12-06 依 D521 代為刪除 |

## 10. 2026-12-09 口試簡報 v19 取代舊稿（D529，PR #944）

| 舊路徑 | 最後提交 | 原因 |
| --- | --- | --- |
| `docs/engineering/CLAUDE_SLIDES_START_HERE.md` | `32dfbcc0` | 被口試簡報 v19 取代（D529） |
| `docs/engineering/ORAL_DEFENSE_REVISION_20261205.md` | `facef3ea` | 被口試簡報 v19 取代（D529） |

## 11. 2026-12-12 文件歸位（#889 第三批）

依[文件新增與修改處理清單](DOC_PLACEMENT_RULES.md)集中同主題文件：研究紀錄從 `docs/operations/` 收進 `docs/evaluation/`，即時模式集中到 `docs/live-mode/`，口試簡報手冊放進 `report/slides/`，舊交接移到 `docs/history/coordinator-handoffs/`。全部用 `git mv`，引用同步改寫；凍結檔案（SHA-256 被其他檔案記錄者，含 `data/`、`configs/` 與程式碼）位元組不變。Phase 1 文件被 `data/finalization/` provenance、`configs/benchmarks/protocol_v1.json` 與程式碼引用，整組留在原路徑，入口集中在 [`docs/history/phase1/README.md`](../history/phase1/README.md)。`docs/engineering/data/repository_audit_coverage.csv` 是 2026-12-05 盤點快照，保留當時路徑。

| 舊路徑 | 新路徑 |
| --- | --- |
| `docs/agents/COORDINATOR_HANDOFF_20261202b.md` | `docs/history/coordinator-handoffs/COORDINATOR_HANDOFF_20261202b.md` |
| `docs/agents/COORDINATOR_HANDOFF_20261206.md` | `docs/history/coordinator-handoffs/COORDINATOR_HANDOFF_20261206.md` |
| `docs/design/LIVE_MODE_GAME_DESIGN_V2.md` | `docs/live-mode/LIVE_MODE_GAME_DESIGN_V2.md` |
| `docs/design/LIVE_MODE_LLM_DECISION_V1.md` | `docs/live-mode/LIVE_MODE_LLM_DECISION_V1.md` |
| `docs/engineering/LIVE_TARGET_COLOR_DECOUPLING_20261205.md` | `docs/live-mode/LIVE_TARGET_COLOR_DECOUPLING_20261205.md` |
| `docs/engineering/live-relock/README.md` | `docs/live-mode/relock-receipts/README.md` |
| `docs/engineering/live_mode_spike_data/capsule_320x180.summary.json` | `docs/live-mode/spike-data/capsule_320x180.summary.json` |
| `docs/engineering/live_mode_spike_data/capsule_480x270.summary.json` | `docs/live-mode/spike-data/capsule_480x270.summary.json` |
| `docs/engineering/live_mode_spike_data/capsule_640x360.summary.json` | `docs/live-mode/spike-data/capsule_640x360.summary.json` |
| `docs/engineering/live_mode_spike_data/glb_320x180.summary.json` | `docs/live-mode/spike-data/glb_320x180.summary.json` |
| `docs/engineering/live_mode_spike_data/glb_480x270.summary.json` | `docs/live-mode/spike-data/glb_480x270.summary.json` |
| `docs/engineering/live_mode_spike_data/glb_640x360.summary.json` | `docs/live-mode/spike-data/glb_640x360.summary.json` |
| `docs/evaluation/live-validation/README.md` | `docs/live-mode/validation/README.md` |
| `docs/operations/E3_REAPPEARANCES_INPUTS_20261122.json` | `docs/evaluation/E3_REAPPEARANCES_INPUTS_20261122.json` |
| `docs/operations/F4_RERUN_LIST_665_20261122.json` | `docs/evaluation/F4_RERUN_LIST_665_20261122.json` |
| `docs/operations/LIVE_AB_HANDOFF_20261118.md` | `docs/live-mode/LIVE_AB_HANDOFF_20261118.md` |
| `docs/operations/LIVE_MODE_LLM_TOGGLE_20261117.md` | `docs/live-mode/LIVE_MODE_LLM_TOGGLE_20261117.md` |
| `docs/operations/ORAL_HANDOFF.md` | `report/slides/ORAL_HANDOFF.md` |
| `docs/operations/ORAL_PRESENTATION.md` | `report/slides/ORAL_PRESENTATION.md` |
| `docs/operations/ORAL_SLIDES_PRESENTER_CONSOLE_20261206.md` | `report/slides/ORAL_SLIDES_PRESENTER_CONSOLE_20261206.md` |
| `docs/operations/TRACKER_AGENT_DT_FACTORIAL_20261205.md` | `docs/evaluation/TRACKER_AGENT_DT_FACTORIAL_20261205.md` |
| `docs/operations/TRACKER_CONSERVATIVE_DISPLAY_969_RESULTS.md` | `docs/evaluation/TRACKER_CONSERVATIVE_DISPLAY_969_RESULTS.md` |
| `docs/operations/TRACKER_DECISION_DIAGNOSIS_989.md` | `docs/evaluation/TRACKER_DECISION_DIAGNOSIS_989.md` |
| `docs/operations/TRACKER_Q5_DISPLAY_CONFIRMATION_20261205.md` | `docs/evaluation/TRACKER_Q5_DISPLAY_CONFIRMATION_20261205.md` |
| `docs/operations/TRACKER_Q5_EVENT_AUDIT_20261205.md` | `docs/evaluation/TRACKER_Q5_EVENT_AUDIT_20261205.md` |
| `docs/operations/TRACKER_Q5_SEED_AND_OPENAI_20261205.md` | `docs/evaluation/TRACKER_Q5_SEED_AND_OPENAI_20261205.md` |
| `docs/operations/TRACKER_VEGA_DT_DIAGNOSIS_20261205.md` | `docs/evaluation/TRACKER_VEGA_DT_DIAGNOSIS_20261205.md` |
| `docs/operations/e3-corpus/README.md` | `docs/evaluation/e3-corpus/README.md` |
| `docs/operations/e8-visual-patrol/README.md` | `docs/evaluation/e8-visual-patrol/README.md` |
| `docs/specs/LIVE_MODE_AB_V1.md` | `docs/live-mode/LIVE_MODE_AB_V1.md` |
| `docs/specs/LIVE_MODE_RELOCK_V1.md` | `docs/live-mode/LIVE_MODE_RELOCK_V1.md` |
| `docs/engineering/OPENAI_FULL_950.md` | `docs/evaluation/OPENAI_FULL_950.md` |
| `docs/engineering/Q1Q5_RESEARCH_ACCEPTANCE_20261205.md` | `docs/evaluation/Q1Q5_RESEARCH_ACCEPTANCE_20261205.md` |
| `docs/agents/TRACKER_REDESIGN_AND_LIVE_AUDIT_20261205.md` | `docs/evaluation/TRACKER_REDESIGN_AND_LIVE_AUDIT_20261205.md` |

綁定特定提交的引用（GitHub `blob/<SHA>/` 連結、`路徑@<SHA>`）保留舊路徑。

留在原路徑的候選（不含 Phase 1 整組）：

| 路徑 | 原因 |
| --- | --- |
| `docs/engineering/QWEN3_UNTRUNCATED_DIAGNOSTIC_20261025.md` | 凍結（SHA-256 被其他檔案記錄） |
| `docs/operations/E3_INPUTS_20261122.json` | 凍結（SHA-256 被其他檔案記錄） |
| `docs/operations/E5_REPORT_20261123.md` | 凍結（SHA-256 被其他檔案記錄） |
| `docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md` | 凍結（SHA-256 被其他檔案記錄） |
| `docs/operations/E8_R1_INDEPENDENT_20261129.md` | 被凍結檔案 `docs/operations/E8_REPRO_20261128.md` 引用 |
| `docs/operations/E8_REPRO_20261128.md` | 被凍結檔案 `docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md` 引用 |
| `docs/operations/EXP_RUN_732_20261127.md` | 被凍結檔案 `docs/evaluation/E6_EXECUTION_RECORD_V1.md` 引用 |
| `docs/operations/F4_E3_REPORT_658.md` | 凍結（SHA-256 被其他檔案記錄） |
| `docs/operations/F4_RERUN_LIST_FORMAL_20261122.json` | 被凍結檔案 `docs/operations/F4_E3_REPORT_658.md` 引用 |
| `docs/operations/TRACKER_CONSERVATIVE_DISPLAY_969_PREREG.md` | 凍結（SHA-256 被其他檔案記錄） |
| `docs/operations/TRACKER_COVERAGE_CEILING_20261205.md` | 被凍結檔案 `docs/operations/TRACKER_CONSERVATIVE_DISPLAY_969_PREREG.md` 引用 |
