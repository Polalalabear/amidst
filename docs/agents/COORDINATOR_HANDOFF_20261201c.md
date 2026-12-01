# 協調者交接 2026-12-01c

> 寫入者：Claude Opus 5.5（協調對話），使用者 2026-12-01 要求交接（同一天第三份）。**新的協調對話全程用繁體中文回覆**（D255）。
> 下一個決策號：**D490**。D482–D489 都在 [#93](https://github.com/Polalalabear/amidst/issues/93) 留言；更新紀錄追加到 #674。
> 快照時點：2026-12-01 約 22:40（台北）。`main` @ `8a3116f5`（#885）；8785 pin `a4888754`（D464，未變）。
> 上一份：[`COORDINATOR_HANDOFF_20261201b.md`](COORDINATOR_HANDOFF_20261201b.md)（#892，PR #893 → `93ed0727`）。本文件 issue：[#895](https://github.com/Polalalabear/amidst/issues/895)。

## 0. 先讀

1. 本文件。
2. #93 本文與留言 D482–D489。
3. N 系列總覽（問題、解法對應、成果、客觀分析，**開頭五句結論**）：[#845 留言](https://github.com/Polalalabear/amidst/issues/845#issuecomment-7307654975)。
4. CLAUDE.md「Codex through the codex CLI」（D446）。D450 仍有效：審查用 Codex CLI；`codex exec` 結尾一定要加 `< /dev/null`。

**使用者偏好（含本輪新增）**

- 新對話全程繁體中文；給 Codex／Neon 的派工文字放 code block。
- 改完先給使用者看，同意後才 push／開 PR／回填 issue；合併要使用者在對話明確同意，同意後由協調者 `gh pr merge --merge --match-head-commit <完整 SHA>`（短 SHA 會被拒）；Draft PR 先 `gh pr ready`。合併後給使用者刪分支指令（`GH_PAGER=cat gh api -X DELETE repos/Polalalabear/amidst/git/refs/heads/<branch>`），使用者自己執行。
- 決定先發 GitHub（#93 D 號、issue／PR 留言）再開工；Codex 指出的問題協調者自己讀程式碼查證；D481 精簡審查（一輪＋定點複審，關卡要有反例測試）。
- **本輪新增（記憶 `conclusion-five-sentences-first`）**：實驗文件、報告、分析的結論，**開頭先用五句話以內講完，再詳細說明**；brief 也要寫進去。
- 子 session 遇 ApiGuard 拒絕必須停（D470）；「能／可以…嗎」只回答不執行。
- 寫入 session 最多 3 個（D87，D485 維持）；開第三個前磁碟 ≥ 9 GiB（目前約 10 GiB）。只讀、在暫存區寫草稿的工作不佔名額。
- 封存：交接好就開新協調對話放最上層，封存舊的與已完成的子 session；`archive_session` 在自動模式可能被擋，擋了就請使用者在側邊欄自己封存。
- 子 session 碰到五小時額度上限會以錯誤結束；重置後（看錯誤訊息的時間）傳訊請它從中斷處接著做。

## 1. 本輪已完成

| 合併／產出 | SHA | 內容 | 決策 |
|---|---|---|---|
| #893（交接 2026-12-01b） | `93ed0727` | 上一份交接；#892 關閉 | D483 |
| #885（失聯分解＋報告評分定義） | `8a3116f5` | Codex 一輪 NEEDS_CHANGES 七點，協調者查證全屬「要修」；修正後定點複審 APPROVE。oracle-full 失聯 243.2 s：兩次發問之間 153.2 s（63.0%）、取得前 49.2、偵測漏 21.4；同鏡頭重複框 46.2 s、跨鏡頭拆開 5.4 s | D488 |
| 預登凍結 | — | #886 P2 `9e5f9102…`（D484）、#887 P1＋P3 `ec0e7d26…`（D486）、#884 證據通道掃描 `55e54965…`（D487） | D484、D486、D487 |
| N 系列總覽 | — | #845 留言（五句結論在前） | D488 |
| 刪除的遠端分支（使用者執行） | — | `claude/docs-handoff-20261201b`、`claude/docs-tracking-defs-multicam` | — |

- 付費：本輪 0；累計約 **53.43 USD**，上限 90（D359）。Codex 週額度：使用者說不用省。

## 2. 所有工作（依類型）

### 2.1 研究：N 系列（#845）

| 項目 | 預計產出 | 進度 | 卡點（卡誰、等什麼） |
|---|---|---|---|
| N3-L（#882，PR #890 Draft） | 等雲端答案期間用本機 re-ID 降延遲 | 五點修正＋併 main（merge commit）＋移植到 `_accept(items, now)`；196 段逐段雜湊與判定全部不變（跟對率 68.11%，對 N3 +16.57 pt，區間 +6.88 至 +23.53；錯人＋盲區誤鎖 −17.4 s，上界 +7.6）。N3 參照報告改釘 main 版 `7cdfff56`（協調者已核對）。使用者已同意 push；子 session 正在 push、補五句結論、呼叫 Codex 定點複審 | `tracker-n3-reid`：Codex 結果交協調者查證（D481）→ Opus 裁定 → 使用者同意合併 |
| τ_show 掃描（#880，PR #894 Draft） | 描述性取捨曲線＋留一家族選門檻 | 完成：沒有任何 τ 讓 C3 過；τ0.9→0.2 跟對率 35.95→66.09%、錯人＋盲區誤鎖 72.8→204.2 s；同 τ 下 N3 比 N1 高 7.2–9.3 pt；LOFO 16 折都選格點下限 0.2。使用者已同意 push 與開 PR；子 session 在補五句結論、跑 Codex 一輪正式審查 | `tracker-n3-prereg`：Codex 結果交協調者查證 → 裁定 → 使用者同意合併；合併後給使用者刪 `claude/feat-tracker-n3` |
| P2 確認延續（#886） | oracle 重播量新上限（0 USD） | 預登凍結；分支 `claude/feat-tracker-p2` 本機 4 個 commit（預登、實作、測試 38 項、併 main），反例確認會失敗；LOCAL 閘門背景執行中，**還沒有成效數字**；未 push | `tracker-p2`：閘門→各組重播→評分；結果先給使用者看再 push／開 PR |
| P1＋P3（#887） | 同鏡頭巢狀去重＋答案延伸 3 m | 預登凍結（R、θ 用 #885 合併版數字，不必重算） | 排在 P2 之後（D476）；`tracker-p1p3` 等通知；需寫入名額 |
| 證據通道掃描（#884） | 模擬答案品質 × 覆蓋 × 延遲（含排隊）操作範圍圖，102 格、約 440 次重播 | 預登凍結。依規則，#880 LOFO 16/16 選 τ0.2 → K 集加跑 τ0.2 並列 | 等 N3 系列（#890、#880）定稿＋寫入名額；4 個平行程序約 3–5 小時，避開其他重播；`evidence-sweep` 等通知 |
| 書面報告 N1／N3 小節 | — | D465：先不補 | 報告 v1.0 後再決定 |

### 2.2 瓶頸與建議方法（D489，**待使用者決定**）

瓶頸：真實條件下 C3（跟對率）一次都沒過；限制在答案的**時效與覆蓋**，不在答案品質（N3-oracle 53.85%、N3-0lat 60.83%、oracle-full 75.72%；依 ApiGuard 速率排隊只剩 +2.4 pt）。降 τ 只是沿取捨曲線移動，不是解法。建議依序：

1. **先完成既有三項**：P2（每個答案用久一點）、N3-L（等待期間用本機 re-ID 補）、P1＋P3（答案涵蓋到被拆開的觀測）。0 USD。
2. **新提案 A：預取與價值導向發問**（0 USD，oracle／快取重播）。現在是 1 Hz 固定發問，答案 8–17 s 後才到。改成在「同色的人接近目標、即將發生混淆」之前先問，並依「這個答案會不會改變顯示」排序，只問有價值的。目標：同樣或更少的呼叫數，答案在需要的時候已經到了。需新預登。
3. **新提案 B：縮短單次答案延遲與呼叫數**（需付費小樣本，ApiGuard dry-run 後請使用者核准金額）。一對只問一次（目前交換左右問兩次，順序一致率 0.766）或兩個順序合成一次呼叫；比較較快的模型設定的延遲與品質。可直接減半排隊壓力。
4. **組合驗證**：上面有效的項目疊在一起，用真實答案（N5 快取＋必要時補問）重播；再到新場景驗證（架構步驟 6），才能談部署。
5. 不在合成資料上繼續調 τ 或其他參數追跟對率。

### 2.3 報告與文件

| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| N 系列報告 `report/tracker/`（#888） | LaTeX＋PDF 版本化 | 第一階段 PR #891 Draft（`3c45ae5b`，CI 綠）。第二階段只讀盤點（搬檔與改引用清單）已交 `888-n-report-tracker`；v1.0 要加「總覽與客觀分析」一章（取自 #845 留言），每個實驗的結果先放五句以內結論 | #891 先合或等 v1.0：**待使用者決定**（協調者建議等 v1.0）。搬檔等 #890 合併後通知；tag `tracker-report` 打之前先問 |
| PROGRESS 補列 | #874–#895 的列（D91-4） | 草稿完成：`side-session-notes/local_d87201f1-…/PROGRESS_rows_874_893.md`（新增 20 列、移動 5 列），還要補 #894、#895 | 寫進檔案需要寫入名額；`progress-rows`（Haiku）可接手 |
| 全專案文件整理（#889） | — | 延後 | 等 #888 v1.0 當範本 |
| CI 補 `tests/report` | — | 未做 | 跟 #888 v1.0 一起 |
| 海報（#870，PR #871） | — | 使用者自己的對話處理 | 協調者不接手 |

### 2.4 流程與整理

| 項目 | 進度 | 卡點 |
|---|---|---|
| 寫入名額 | 目前 3 個：#890、#880（push 後若無修正就刪 clone）、P2 | 空出時依序給：P1＋P3（P2 之後）、證據通道掃描（N3 系列定稿後）、PROGRESS 寫入 |
| 封存 | 舊對話「檢查 PR 和記憶,先處理海報」（local_bdb97e8d-…）封存被自動模式擋下 | 請使用者在側邊欄封存。`def-and-multicam`（#885 已合併）可封存 |
| 待刪分支 | `claude/feat-tracker-n3`（#894 合併後）、`claude/feat-tracker-n3-reid`（#890 合併後）、本交接分支 | 合併後給使用者指令 |
| 延後 | 重現包 #733／#728、LIVE（8791）#589、#676、#675、#566、#672、#795 | D407、D423 |

### 2.5 8785 demo

- pin `a4888754`。**22:40 檢查時 8785 沒有回應（curl 回 000）**，可能是筆電睡眠後停了。8785 已不依賴任何對話。重啟照 [`DEMO_8785_PIN.md`](../operations/DEMO_8785_PIN.md) §2.4，在終端機分頁前景執行：

  ```sh
  cd ~/amidst && env -u AMIDST_ROOT -u AMIDST_RECORDED_AGENT -u AMIDST_DEMO_ALLOW_UNPINNED AMIDST_DEMO_HOME="$HOME/amidst/local/data/demo-owned-v1" ./start_445_demo.command --port 8785
  ```

  再驗兩個 200：`curl --noproxy '*' -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8785/workbench-v2/` 與 `.../api/q_bootstrap`。

## 3. 子 session

| name | id | 狀態（寫入時） | 處置 |
|---|---|---|---|
| `tracker-n3-reid` | local_10f56427-c20a-46da-8670-decd7e6dffa0 | push＋Codex 定點複審中（#890） | 結果交新協調者查證裁定 |
| `tracker-n3-prereg` | local_1cc9b520-20af-4c2d-91e9-21168ba2bf93 | 開 PR #894＋Codex 一輪審查中（#880） | 同上 |
| `tracker-p2` | local_6f5a22e9-5697-4814-97c8-786f4dc56972 | LOCAL 閘門背景執行（#886） | 結果先給使用者看 |
| `tracker-p1p3` | local_455ad777-a33c-41f2-be56-4c9d897599e0 | 預登凍結，等通知 | P2 之後通知開工 |
| `evidence-sweep` | local_57135b54-933b-4459-9340-8d621ad15237 | 預登凍結，等通知 | N3 系列定稿後通知 |
| `888-n-report-tracker` | local_0fef0d6a-0ad5-4b29-9974-3c4b0fd887a4 | 只讀盤點＋總覽章準備 | #890 合併後通知搬檔 |
| `progress-rows` | local_59d050ef-aa66-4c2e-baf3-7ac174c5ada0 | 草稿完成 | 有寫入名額時請它（或新 Haiku）寫入並開 PR |
| `def-and-multicam` | local_06b9cea3-db66-4eb6-97de-e121875b1a34 | 完成（#885 已合併） | 封存 |
| 舊協調對話 | local_d87201f1-9940-4720-8e00-dff30b32af0a（本對話，2026-12-01b 接手者） | 已交接 | 新協調對話開好後封存 |

傳訊範本（新協調者用 `SendMessage`，`to` 填上面的 id）：

```text
協調者已交接給新的協調對話（交接文件 docs/agents/COORDINATOR_HANDOFF_20261201c.md，issue #895）。之後的報告、ApiGuard 拒絕與需要裁定的事項請改向本對話回報（回覆本訊息的 from 即可）。任務範圍不變；審查照 D481；實驗結論先用五句以內講完再詳述；push／開 PR 前先問，遇 ApiGuard 拒絕先停（D470）。請先簡短回報目前狀態。
```

## 4. 待使用者決定

1. **瓶頸方法（§2.2）**：同意的話，開新提案 A（預取與價值導向發問）的預登；提案 B 需要付費小樣本，金額 dry-run 後再問。
2. #890、#894 的合併（Codex 審查與 Opus 裁定之後）。
3. #891 先合或等 v1.0（協調者建議等 v1.0）。
4. 本交接 PR 的合併。
5. `tracker-report` tag 首次打（v1.0 時）；書面報告 N1／N3 小節何時補。
6. 8785 重啟（使用者在終端機執行，§2.5）。

協調者自己決定、不必問：預登確認、D481 下的審查分類與裁定、寫入名額分配。

## 5. 交接訊息（貼給新協調對話）

```text
你是 Amidst Q1–Q5 第一版 demo 的新協調者。全程用繁體中文回覆（D255）。

先讀：
1. docs/agents/COORDINATOR_HANDOFF_20261201c.md（issue #895；PR 未合併時用 gh api 讀分支 claude/docs-handoff-20261201c）
2. #93 本文與留言 D482–D489（下一個決策號 D490）
3. #845 的 N 系列總覽留言（五句結論在前）
4. CLAUDE.md「Codex through the codex CLI」（D446）；D450 仍有效；codex exec 結尾一定要加 < /dev/null

現況：main @ 8a3116f5；8785 pin a4888754，22:40 時沒有回應，請使用者照 DEMO_8785_PIN.md §2.4 重啟。付費累計約 53.43 USD，上限 90。開啟中的 PR：#890（N3-L，Codex 定點複審中）、#894（τ 掃描，Codex 審查中）、#891（報告骨架 v0.1）、#871（海報，使用者處理）、本交接 PR。

接手後先做：
1. SendMessage 給交接 §3 的七個進行中子 session，請它們改向你回報（範本在 §3）。
2. 向使用者確認 §4 待決定事項，尤其 §2.2 的瓶頸方法。
3. #890、#894 的 Codex 結果到了就讀程式碼查證、依 D481 分類、貼 PR，Opus 裁定後請使用者同意合併。
4. 寫入名額空出時，依序給 P1＋P3（P2 後）、證據通道掃描（N3 系列定稿後）、PROGRESS 寫入。
5. #890 合併後通知 888-n-report-tracker 做 #888 第二階段，出 v1.0（含總覽章、每個實驗先寫五句結論）。

規則：改完先給使用者看、同意才 push／開 PR／回填 issue；決定先發 GitHub 再開工；實驗結論先五句；合併要使用者明確同意；給使用者的 gh 指令加 GH_PAGER=cat；子 session 遇 ApiGuard 拒絕必須停下等你（D470）；context 達 80% 就照 CLAUDE.md 交接。
```
