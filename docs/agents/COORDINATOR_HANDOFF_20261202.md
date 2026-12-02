# 協調者交接 2026-12-02

> 寫入者：Claude Opus 5.5（協調對話，2026-12-01c 接手者）。使用者 2026-12-02 因 context 與額度將盡要求交接。**新的協調對話全程用繁體中文回覆**（D255）。
> 下一個決策號：**D499**。D490–D498 都在 [#93](https://github.com/Polalalabear/amidst/issues/93) 留言；更新紀錄追加到 #674。
> 快照：`main` @ `59c1dca1`（#899）；8785 pin `a4888754`（2026-12-01 晚使用者重啟後兩個 200）。
> 上一份：`COORDINATOR_HANDOFF_20261201c.md`（PR #896 → `ab8322df`；已刪，見 `docs/index/CLEANUP_LEDGER.md` §6）。

## 0. 先讀

1. 本文件。
2. #93 本文與留言 D490–D498。
3. N 系列總覽：[#845 留言](https://github.com/Polalalabear/amidst/issues/845#issuecomment-7307654975)。P2、τ 掃描、N3-L 的最終結果，以 `docs/evaluation/` 的結果文件和 `report/tracker/`（PR #891）為準。
4. CLAUDE.md「Codex through the codex CLI」（D446）。D450 仍有效，審查用 Codex CLI；`codex exec` 結尾一定要加 `< /dev/null`。

**使用者偏好（沿用）**：
- 改完先給使用者看，同意後才 push、開 PR、回填 issue。
- 合併要使用者在對話裡明確同意，之後用 `gh pr merge --merge --match-head-commit <完整 SHA>`；Draft 要先 `gh pr ready`。合併後給使用者刪分支指令。
- 決定先發 GitHub，再開工。
- Codex 指出的問題，協調者自己讀程式碼查證。
- D481 精簡審查：一輪審查＋一輪定點複審；沒修完整的點由協調者讀 diff 確認，不另開新一輪；關卡要有反例測試。
- 實驗結論開頭先用五句以內講完。
- 子 session 遇 ApiGuard 拒絕必須停（D470）。
- 寫入 session 最多 3 個；開第三個前磁碟要 ≥ 9 GiB（目前約 9.4 GiB）。
- 子 session 碰到五小時額度上限會以錯誤結束。重置後要傳訊請它從中斷處接著做：先用 `list_events` 看最後一則，確認是不是額度錯誤。

## 1. 本輪已完成

| 合併 | SHA | 內容 | 決策 |
|---|---|---|---|
| #896（交接 2026-12-01c） | `ab8322df` | 交接文件；#895 關閉 | D492 |
| #890（N3-L，#882） | `a60eb5ae` | 判定為部分。對 N3 有改善證據：跟對率 +16.57 pt（區間 +6.88 至 +23.53）；錯人＋盲區誤鎖的區間上界 > 0 | D494 |
| #894（τ_show 掃描，#880） | `9edb6143` | 8 個 τ 都沒讓 N3 過 C3；LOFO 16 折都選 τ0.2；判定為部分，對 N1 有改善證據 | D497 |
| #899（P2 確認延續，#886） | `59c1dca1` | 主比較與延遲線都是 SAME_DIRECTION（+1.43 pt，區間含 0；錯人＋盲區誤鎖 +11.0 s）；不進真實答案、不疊加 | D495、D496、D498 |
| 預登凍結 | — | #897 提案 A `c5b6b0bc…` | D493 |

- 已刪的遠端分支（使用者執行）：`claude/docs-handoff-20261201c`、`claude/feat-tracker-n3-reid`、`claude/feat-tracker-n3`。
- **待使用者刪除**：`claude/feat-tracker-p2`（#899 已合併）。
- 付費：本輪 0；累計約 **53.43 USD**，上限 90。

## 2. 所有工作（依類型）

### 2.1 研究：N 系列（#845）

| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| P1＋P3（#887） | 同鏡頭重複框去重＋答案延伸到 3 m 內 | 分支 `claude/feat-tracker-p1p3`，只在本機 clone。第一個 commit `80238efe` 是定稿預登，`01735b41` 是程式與 122 項測試，8 個反例都有檢驗力。LOCAL 閘門在背景跑；**還沒有成效數字**；主組不疊 P2 | `tracker-p1p3`：閘門 → 重播 → 評分 → 五句結論交協調者 → 給使用者看 → push 與 Codex 一輪審查 |
| 證據通道掃描（#884） | 品質 × 覆蓋 × 延遲的操作範圍圖（約 440 次重播） | 預登凍結 `55e54965…`。K 集加 τ0.2；N3-L 不加、P2 不疊（D497） | 等寫入名額，**下一個就輪到它**。4 個平行程序要 3–5 小時，避開 P1＋P3 的重播；`evidence-sweep` 待命 |
| 提案 A：預取與價值導向發問（#897） | 呼叫數相同或更少時，答案更常及時到達 | 預登凍結 `c5b6b0bc…`（D493）。新增 N3-S 對照、E5 用 Y′ | 排在證據通道掃描之後；`proposal-a-prereg` 待命 |
| 提案 B：每對只問一次、較快的模型 | 減少延遲與排隊 | 未開始 | 需付費小樣本；ApiGuard dry-run 算出金額後再問使用者 |
| P2 已知限制 | — | 回溯窗邊界有 `KeyError`（延遲接近 150 tick 才觸發） | 日後疊加 P2 之前必須先修 |

### 2.2 報告與文件

| 項目 | 進度 | 卡點 |
|---|---|---|
| N 系列報告 v1.0（#888，PR #891） | 已 push（head `e8b69bfc`），CI 綠。25 頁 PDF，含總覽章與每個實驗的五句結論，τ 掃描用最終數字 | P2 一節還標「初步」，要改用 #899 合併版數字。之後協調者讀 diff（文件 PR 不派 Codex），使用者同意後合併；tag `tracker-report` 打之前先問 |
| PROGRESS 補列（PR #898） | 已 push `00ed1184`，補了 authority pin 收據，CI 跑中 | 綠燈後請使用者同意合併。下一批要補 #898、#899 與本交接 |
| 全專案文件整理（#889）、CI 補 `tests/report` | 延後 | 等 #888 v1.0 |
| 海報（#870，PR #871） | 使用者自己處理 | — |

### 2.3 流程與整理

- **寫入名額**：P1＋P3 佔一個；#888 的 clone 若還在，再佔一個（push 後應已刪）；本交接 PR 的 clone 開完 PR 就刪。
- **封存**：可以封存 `tracker-n3-reid`、`tracker-n3-prereg`（#890、#894 已合併）。舊協調對話 `coordinator-1201b`（local_d87201f1）是 `tracker-p1p3`、`evidence-sweep`、`progress-rows` 的發起者，封存時可能把閒置中的這幾個一起封存，所以等它們做完再封。
- **延後**：重現包 #733、#728，LIVE（8791）#589，#676、#675、#566、#672、#795。

### 2.4 8785 demo

pin `a4888754`。使用者在終端機分頁前景執行，分頁要一直開著。重啟方式照 [`DEMO_8785_PIN.md`](../operations/DEMO_8785_PIN.md) §2.4。

## 3. 子 session

| name | id | 狀態 | 處置 |
|---|---|---|---|
| `tracker-p1p3` | local_455ad777-a33c-41f2-be56-4c9d897599e0 | 跑 LOCAL 閘門（#887） | 結果交新協調者 |
| `888-n-report-tracker` | local_0fef0d6a-0ad5-4b29-9974-3c4b0fd887a4 | v1.0 已 push（PR #891） | 通知它把 P2 一節改成最終版 |
| `evidence-sweep` | local_57135b54-933b-4459-9340-8d621ad15237 | 待命（#884） | 寫入名額空出就通知 |
| `proposal-a-prereg` | local_4a69a3a0-4013-4041-884b-00521d6a82a3 | 待命（#897） | 排在證據通道掃描之後 |
| `progress-rows` | local_59d050ef-aa66-4c2e-baf3-7ac174c5ada0 | #898 已 push | #898 合併後可封存，或接下一批 PROGRESS |
| `tracker-p2` | local_6f5a22e9-5697-4814-97c8-786f4dc56972 | 完成（#899 已合併） | 可封存 |
| `tracker-n3-reid`、`tracker-n3-prereg` | local_10f56427-…、local_1cc9b520-… | 完成 | 可封存 |

傳訊範本：

```text
協調者已交接給新的協調對話（docs/agents/COORDINATOR_HANDOFF_20261202.md）。之後的報告、ApiGuard 拒絕與需要裁定的事項，請改向本對話回報（回覆本訊息的 from 即可）。任務範圍不變；審查照 D481；實驗結論先用五句以內講完；push 或開 PR 前先問；遇 ApiGuard 拒絕先停（D470）。請先簡短回報目前狀態。
```

## 4. 待使用者決定

1. #898（PROGRESS）在 CI 綠燈後合併。
2. #891（報告 v1.0）：P2 一節更新完、協調者看過後合併；`tracker-report` tag 首次要打時先問。
3. #887 P1＋P3 結果出來後：push、開 PR。
4. 刪除分支 `claude/feat-tracker-p2`。
5. 提案 B 的付費小樣本（金額 dry-run 後再問）。

協調者自己決定、不必問：預登確認、D481 下的審查分類與裁定、寫入名額的分配。

## 5. 交接訊息（貼給新協調對話）

```text
你是 Amidst Q1–Q5 第一版 demo 的新協調者。全程用繁體中文回覆（D255）。

先讀：
1. docs/agents/COORDINATOR_HANDOFF_20261202.md（PR 未合併時用 gh api 讀分支 claude/docs-handoff-20261202）
2. #93 本文與留言 D490–D498（下一個決策號 D499）
3. #845 的 N 系列總覽留言（五句結論在前）
4. CLAUDE.md「Codex through the codex CLI」（D446）；D450 仍有效；codex exec 結尾一定要加 < /dev/null

現況：main @ 59c1dca1（#899 P2 已合併）。8785 pin a4888754，正常運作。付費累計約 53.43 USD，上限 90。開著的 PR：#898（PROGRESS，CI 跑中）、#891（報告 v1.0，P2 一節待更新）、#871（海報，使用者處理）、本交接 PR。

接手後先做：
1. 用 SendMessage 通知交接 §3 的進行中子 session，請它們改向你回報（範本在 §3）。
2. 確認 §4 的待決定事項。
3. #887 P1＋P3 結果出來後，先給使用者看；push 之後跑 Codex 一輪審查，協調者查證並依 D481 分類，Opus 裁定後請使用者同意合併。
4. 寫入名額空出時，依序給證據通道掃描（#884）、提案 A（#897）。
5. 通知 888-n-report-tracker 把 P2 一節改用 #899 的合併版數字。

規則：改完先給使用者看，同意才 push、開 PR、回填 issue；決定先發 GitHub；實驗結論先五句；合併要使用者明確同意；給使用者的 gh 指令加 GH_PAGER=cat；子 session 遇 ApiGuard 拒絕必須停下等你（D470）；context 達 80% 就照 CLAUDE.md 交接。
```
