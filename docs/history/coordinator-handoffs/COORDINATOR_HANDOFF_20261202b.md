# 協調者交接 2026-12-02b

> 寫入者：Claude Opus 5.5（協調對話，2026-12-02 D501 接手者）。使用者 2026-12-02 因 context 將滿要求交接。**新的協調對話全程用繁體中文回覆**（D255）。
> 下一個決策號：**D511**。D501–D510 都在 [#93](https://github.com/Polalalabear/amidst/issues/93) 留言；更新紀錄追加到 #674。
> 快照：`main` @ `10f2df26`（#904）；8785 pin `a4888754`（`~/amidst` 停在此 commit，工作樹乾淨）。
> 上一份：[`COORDINATOR_HANDOFF_20261202.md`](../../agents/COORDINATOR_HANDOFF_20261202.md)。

## 0. 先讀

1. 本文件。
2. #93 留言 D501–D510（本輪全部決策）。
3. CLAUDE.md「Codex through the codex CLI」（D446）；D450 仍有效，審查用 Codex CLI；`codex exec` 結尾加 `< /dev/null`。

**使用者偏好（本輪新增或重申）**：
- 整理文件（D508）：先查內容正確性，再判斷必要性；不必要**直接刪除不封存**，必要但冗長的**只留重點**；每筆記 `docs/index/CLEANUP_LEDGER.md`。
- 解耦（D509）：被程式／測試／CI 綁住**不是**保留理由；依賴不必要就改程式與測試（CI 同步）後刪檔，不留冗餘檔。
- Phase 1 舊線（`data/finalization`、`human_review/`、Phase 1 模組）等報告交出後再決定，使用者傾向刪掉、只留重要或重現文件。
- commit email 只用 `polalalabear@gmail.com`；`peter49710538@gmail.com` 也是使用者本人；其他 contributor（`noreply`、`PyGuy2`、`xxxxxxxxxxxxx`）是 session 用假 email 造成，沒有任何權限。歷史不改寫。
- 改完先給使用者看，同意才 push／開 PR；合併要使用者明確同意（`gh pr merge --merge --match-head-commit <SHA>`）；合併後刪分支與 clone。
- Codex 指出的問題，協調者自己讀程式碼查證；D481 精簡審查（一輪＋定點複審）。
- 實驗結論先用五句以內講完。

## 1. 本輪已完成

| 項目 | 結果 | 決策 |
|---|---|---|
| 接手、救回本機工作 | #887 與 #891 的本機 commit 救回並推上 | D501 |
| #891 N 系列報告 v1.0 | 合併 `b01367bc`；`report/tracker/` 在 main | D505 |
| #902 README 重寫 | 合併 `50f697e4`；標題「Agent AI驅動之智慧監控數位孿生系統」 | D502、D505 |
| #887 P1＋P3 | 閘門全過；P1／P13 HARMFUL（H5，錯併 12.1%、涉及目標 35.4%），P3 SAME_DIRECTION 無作用；**結案：無效／有害，不進真實答案**；PR #903 | D505 |
| #904 整理第一批 | 合併 `10f2df26`：刪 44（11 份舊交接、27 份 archive、3 份舊稿、3 支舊啟動腳本）、搬 22（F5 → `report/agent-versus-rules/`、實驗紀錄 → `report/experiment-record/`、E6 路線 → `docs/evaluation/e6-occlusion-routes/`、啟動腳本 → `launchers/`） | D504、D506、D510 |
| 遠端分支／tag | 刪 `claude/docs-handoff-20261124`、`claude/docs-handoff-20261128b`、9 個 `checkpoint/*` tag（main 祖先）、已合併的 `feat-tracker-report`、`docs-readme-20261202`、`docs-cleanup-889` | D504 |
| 本機 | 刪舊 clone、`.DS_Store`、`__pycache__`、`tests/browser/core-preview/node_modules`、`local/demo-pin.74b84463.bak.json`（SHA `9a14e02d…`）；兩份舊 gate 壓縮為 tar.gz（原位留 RESULT.txt、SHA256SUMS） | D504 |
| 舊 session 封存 | 11-29／11-30 的 9 個 session | — |

付費：本輪 0；累計約 **53.43 USD**，上限 90。

## 2. 所有工作（依類型）

### 2.1 研究（#845）

| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| #903 P1＋P3 | 審查修正後合併 | Codex 一輪 NEEDS_CHANGES（4 blocking 已查證：`ENTRY_B_N3` 舊路徑、A12 未綁輸入、score 未綁 `label_of`／GT 清單、A14 → 記已知限制）。`tracker-p1p3-r` 已改完，焦點測試 61 項通過，正在重跑 A12／gates／score（不重跑 arms、0 付費） | 等它回報數字是否不變並 push；協調者讀 diff 定點確認 → 使用者同意合併。數據之後併入 `report/tracker/data/p1p3/` |
| #884 證據通道掃描 | 品質×覆蓋×延遲操作範圍圖（約 440 次重播） | 預登凍結 `55e54965…` | #903 合併後開工（寫入名額） |
| #897 提案 A | 預取與價值導向發問 | 預登凍結 `c5b6b0bc…` | 排在 #884 之後 |
| 提案 B | 每對只問一次＋較快模型 | 未開始 | 需付費小樣本；ApiGuard dry-run 後問使用者 |
| P2 已知限制 | — | 回溯窗邊界 `KeyError` | 日後疊加 P2 前必修 |

### 2.2 報告

- #888：v1.0 已合併；`tracker-report` tag 首次要打時先問使用者；P1＋P3 結果併入下一版。
- 海報 #870／PR #871：使用者自己處理（CI 綠）。

### 2.3 整理 #889 第二批（D507–D509）

- **Codex 第一版對照表**：`codex-889b.md`（109 搬移、5 刪除）**太保守**，把「有引用」當保留理由，不符 D508／D509，只作引用索引參考。
- **四份 D508／D509 判定（背景執行中，舊協調對話啟動）**：`judge-eval.md`（docs/evaluation）、`judge-ops.md`（operations／index／agents／specs／contracts）、`judge-eng.md`（engineering／history／research／design／archive／docs 根）、`judge-data.md`（data、report、notebooks、configs）。完成時 `judge-done.txt` 會有四行 `exit=`。路徑都在舊協調對話的 scratchpad：`/private/tmp/claude-501/-Users-polalabear--claude-spares-spare-1FeO3K/6edc34c8-c6ce-4fb2-ab8e-0c4de6e22036/scratchpad/`（同處有唯讀 checkout `ro/` 與 `judge-common.md` 判定標準）。若檔案不見或為空，用 `judge-common.md` 重跑。
- **下一步**：讀四份判定 → 協調者查證高風險項（pin、解耦的程式改動）→ 彙整「刪除／濃縮／保留／解耦後刪除」清單給使用者看 → 使用者同意後在 clone 由 Codex CLI（workspace-write）執行，Claude 檢查 diff、跑 `scripts/check_architecture_guard.py` 與受影響測試 → Codex 一輪審查 → 開 PR。時間估計：同意清單後約 3–4 小時。
- 同批：導覽文件內容更新（`docs/README.md`、`docs/index/*`、`CODE_DOC_MAP`、`Q1Q5_PROGRESS.md` 補列 #898–#904、編號對照表）、`AGENTS.md`／`CLAUDE.md` 交接指向改為本文件（受 pin，需權威收據）。
- 不動：契約 B 與雜湊鎖住的檔、authority pin 檔內容、LOCAL 原始資產、Phase 1。

### 2.4 流程

- 建議（未做）：CI 加作者 email 檢查，擋非 `polalalabear@gmail.com` 的新 commit。
- 剩餘遠端分支：`archive/*`（5 條，證據）、`claude/feat-e4`、`claude/feat-e8`（證據）、`claude/feat-poster-labels`（#871）、`claude/feat-tracker-p1p3`（#903）、`main`、`mainline/q1q5`（凍結）。
- 延後：重現包 #733、#728，LIVE（8791）#589、#676、#675、#566、#672、#795；#479 範圍待收尾。

### 2.5 8785 demo

pin `a4888754`，啟動仍用根目錄 `./start_445_demo.command`（該 commit 的結構）。**換 pin 到含 `launchers/` 的 commit 後**改用 `./launchers/start_445_demo.command`（`DEMO_8785_PIN.md` 已註明）。換 pin 要使用者授權。磁碟約 9.1 GiB。

## 3. 子 session

| name | id | 狀態 | 處置 |
|---|---|---|---|
| `tracker-p1p3-r` | local_230e1ddf-f021-4a7e-9819-2bf9730cb8f8 | 重跑 gates／score 中（#903） | 結果交新協調者 |
| `repo-cleanup-889` | local_5c7a90c1-e69d-4888-8990-d7e359c05fda | 完成（#904 已合併） | 可封存 |
| `readme-rewrite` | local_a1c240db-2242-480a-b14c-8ce9c537fec0 | 完成（#902 已合併） | 可封存 |

前協調對話（本文件作者）不要在四份判定完成前封存（判定是它的背景程序）。

傳訊範本：

```text
協調者已交接給新的協調對話（docs/history/coordinator-handoffs/COORDINATOR_HANDOFF_20261202b.md）。之後的報告與需要裁定的事項請改向本對話回報（回覆本訊息的 from 即可）。任務範圍不變；審查照 D481；push 或開 PR 前先問。請先簡短回報目前狀態。
```

## 4. 待使用者決定

1. #903 修正完成後合併。
2. 第二批整理清單（彙整後給使用者看）。
3. `tracker-report` tag 首次打。
4. 提案 B 付費小樣本（dry-run 後）。
5. 是否加 CI 作者 email 檢查。
6. 換 8785 pin 到最新 main（非必要；前端未變）。

## 5. 交接訊息（貼給新協調對話）

```text
你是 Amidst Q1–Q5 第一版 demo 的新協調者。全程用繁體中文回覆（D255）。

先讀：
1. docs/history/coordinator-handoffs/COORDINATOR_HANDOFF_20261202b.md（PR 未合併時用 gh api 讀分支 claude/docs-handoff-20261202b）
2. #93 留言 D501–D510（下一個決策號 D511）
3. CLAUDE.md「Codex through the codex CLI」（D446）；D450 仍有效；codex exec 結尾加 < /dev/null

現況：main @ 10f2df26（#904 整理第一批已合併）。8785 pin a4888754 正常。付費累計約 53.43 USD，上限 90。開著的 PR：#903（P1＋P3，審查修正重跑中）、#871（海報，使用者處理）、本交接 PR。

接手後先做：
1. 用 SendMessage 通知 tracker-p1p3-r（local_230e1ddf-f021-4a7e-9819-2bf9730cb8f8）改向你回報。
2. 等它 push 後讀 diff 定點確認 #903，請使用者同意合併；之後開 #884。
3. 讀四份整理判定（交接 §2.3 路徑），依 D508／D509 彙整清單給使用者看，同意後執行第二批。
4. 封存 repo-cleanup-889、readme-rewrite 前先問使用者。

規則：改完先給使用者看，同意才 push、開 PR；決定先發 GitHub（#93 D 號）；實驗結論先五句；合併要使用者明確同意；Codex 的問題自己查證；commit email 用 polalalabear@gmail.com；context 達 80% 就照 CLAUDE.md 交接。
```
