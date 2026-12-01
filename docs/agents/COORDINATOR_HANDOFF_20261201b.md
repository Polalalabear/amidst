# 協調者交接 2026-12-01b

> 寫入者：Claude Opus 5.5（協調對話的分支 session），依使用者 2026-12-01 要求交接（同一天第二份）。**新的協調對話全程用繁體中文回覆**（D255）。
> 下一個決策號：**D482**。D474–D481 都在 [#93](https://github.com/Polalalabear/amidst/issues/93) 留言。更新紀錄追加到 #674。
> 快照時點：2026-12-01 約 09:40（UTC）／17:40（台北）。`main` @ `1e4fe2ec`（#879）；8785 pin **`a4888754`**（D464，未變）。
> 上一份：[`COORDINATOR_HANDOFF_20261201.md`](COORDINATOR_HANDOFF_20261201.md)（#881，PR #883）。本文件 issue：[#892](https://github.com/Polalalabear/amidst/issues/892)。

## 0. 先讀

1. 本文件。
2. #93 本文與留言 D474–D481。
3. 追蹤架構：`docs/specs/TRACKING_ARCHITECTURE.md`；N 系列結果：`docs/evaluation/TRACKER_N1_20261130.md`、`TRACKER_N5_CLOUD_20261201.md`（#878 已合併）、`TRACKER_N3_20261201.md`（#879 已合併）。N3-L（#890）、失聯分解（#885）、報告骨架（#891）還在各自的 PR 分支，用 `gh pr view`／`gh api` 讀，不要在 `~/amidst` fetch。
4. CLAUDE.md「Codex through the codex CLI」（D446）。D450 仍有效：使用者說 Neon 能用之前，審查與輔助用 Codex CLI。

**使用者偏好（含本輪新規則）**

- 新對話全程繁體中文；給 Codex／Neon 的派工文字放 code block。
- **改完先給使用者看，同意後才 push／開 PR／回填 issue**。使用者說「可以，開 PR」才算同意（交接 PR 例外：要求交接即同意交接 PR 的 push 與開 PR）。
- **合併要使用者在對話裡明確同意**；同意後由協調者執行 `gh pr merge --merge --match-head-commit <head>`（只用 merge commit）。合併後把要刪的分支指令給使用者，使用者自己在終端機刪。
- **8785 換 pin 的 `demo_pin.py approve` 由使用者親自執行**。給使用者的 `gh` 指令前面加 `GH_PAGER=cat`；每條指令只給一次。
- 子 session 遇到任何 ApiGuard 拒絕必須停下、傳訊給協調者（D470）。使用者問「能／可以…嗎」只回答，不執行。
- **本輪新增**：
  - **Codex 指出的問題，協調者要自己讀實際程式碼查證**（`gh api …/contents/<path>?ref=<sha>`，或派子代理），不能只看子 session 的轉述或 PR 留言；查證結果寫進裁定。
  - **決定好的工作先發到 GitHub**（開 issue、PR／issue 留言、#93 的 D 號），再開工或派 session。
  - **D481 精簡審查**：Codex 一輪正式審查 → 協調者查證，每點分兩類：「要修」（影響結果、判定、措辭宣稱、費用安全）與「已知限制」（其餘，記文件不修）→ 修完最多一輪、只看標出的點；小修正協調者直接讀 diff。只有文件或骨架的 PR 協調者看過即可，不派 Codex。**每個關卡（A12、A14、重產比對、雜湊核對等）都要附反例測試**，證明條件不對時會失敗；寫進每個實作 brief。
  - **D477／D478 文件一主題一資料夾**：N 系列報告集中在 `report/tracker/`（`latex/`、`pdf/` 每版一份、`data/<實驗>/`、README、CHANGELOG）；名稱要能看懂，編號只當副標或放對照表。**只用一個 tag `tracker-report`**，每出新版就移到新版 commit，各版 SHA 記 CHANGELOG（移 tag 要強制更新遠端 tag，每次先問使用者）。全專案文件之後照同樣做法整理（#889）。
  - **Codex 額度不用省**（使用者：有重置也有額外點數）；Codex 真的回報 usage limit 才停。
  - **封存規則**（使用者 2026-12-01）：交接一準備好就開新協調對話（放最上層），封存舊的協調對話與已完成的子 session（尤其上下文過長的），不重複使用；除非該對話壓縮後的價值仍大於開新對話。封存前確認沒有進行中的工作與未 push 的變更。
  - **`codex exec` 要關閉 stdin**（指令結尾加 `< /dev/null`），否則會停在「Reading additional input from stdin...」不動（本輪 #885 審查就卡在這裡，見 §2.4）。

## 1. 本輪已完成

| 合併／產出 | SHA | 內容 | 決策 |
|---|---|---|---|
| #877（#875 盤點副本判定） | `faff880d` | 副本只認內容雜湊、`git grep -z` 拆欄位 | D474 |
| #883（交接 2026-12-01） | `9b718d3b` | 上一份交接 | D474 |
| #878（N5 雲端看圖兩兩比對，#873） | `a033ac06` | 總判定「部分」（A 過、B 過、C 可用、D 不過、E 部分）。四輪 Codex 審查；原 `eval.json` 從未改；重算值列附註 5；三項低風險已知限制 | D479 |
| #879（N3 閉迴路接入 N1，#876） | `1e4fe2ec` | 「依預登門檻部分；對 N1 有改善證據」。Codex 三次複審 APPROVE；168 段輸出列三版相同 | D480 |
| 開出的 issue | — | #884 證據通道掃描、#886 P2 確認延續、#887 P1＋P3、#888 N 系列報告資料夾、#889 全專案文件整理、#892 本交接 | D475–D478 |
| 開出的 PR | — | #885（失聯分解＋報告定義，Draft）、#890（N3-L，Draft）、#891（N 系列報告骨架 v0.1，Draft） | — |

- **關閉的 issue**：#875、#881、#873、#876。
- **刪除的遠端分支**（使用者執行）：`claude/fix-inventory-875`、`claude/docs-handoff-20261201`、`claude/docs-handoff-20261130c`、`claude/feat-demo-pin-tidy`、`claude/feat-tracker-n5-cloud`。
- **本輪決策**（全在 #93 留言）：
  - D474：合併 #877、#883；#875 低優先項目（PermissionError、非 UTF-8 解碼、更多測試）記為後續限制。
  - D475：落地方向先只做第一步「證據通道掃描」（#884），後三步不開工。
  - D476：#885 開 Draft；提高 oracle-full 上限先做 P2（#886），再做 P1＋P3（#887），P4 多視角裁切不做；程序：決定先發 GitHub、Codex 指出的問題協調者查證。
  - D477：N 系列報告 `report/tracker/`（既有數據搬入、每版保留 PDF、骨架先做，#879／#878 合併後出 v1.0）。tag 規則後來修正為單一 `tracker-report`（#888 留言）。
  - D478：全專案文件比照 D477 整理（#889，延後）。
  - D479：合併 #878；審查收斂規則。
  - D480：合併 #879；#884／#886／#887 改 ready。
  - D481：精簡審查規則（見 §0）。
- **付費累計**：約 **53.43 USD**，上限 90（D359）；本輪 0 新增。
- **Codex 週額度**：76% 已用（2026-12-01 17:18 讀取；重置 2026-12-06 11:29 台北），使用者說不用省。

## 2. 所有工作（依類型）

### 2.1 研究：N 系列（追蹤器為主架構，#845）

| 項目 | 預計產出 | 進度 | 卡點（卡誰、等什麼） |
|---|---|---|---|
| N3-L 本機 re-ID 暫時證據（#882，PR #890 Draft） | 等雲端答案期間用 re-ID 降延遲 | 依預登門檻**部分**；對 N3 跟對率 +16.57 pt（95% 區間 +6.88 至 +23.53，E1 過），錯人＋盲區誤鎖 −17.4 s（區間 −48.0 至 +7.6，上界 > 0，不宣稱「不增加錯人」）。Codex 正式審查 NEEDS_CHANGES 五點，協調者查證屬實、**全修**（A14 自比自且 `t_e < t_a` 誤判零延遲→改 `<=`＋非中性 LR 反例測試；N3 重產比對要求 28 段＋參照報告 SHA；wait 組改「限快取命中」並列永久保留數；兩處措辭；重複鍵拒絕）。分支從 `66001b06` 拉出，少了 #879 後續修正（對這批資料輸出無影響） | 子 session `tracker-n3-reid` 修正中；D481 定點複審；數字或 56 筆逐段雜湊變了就停。不得自行 merge main／rebase，需要時先回報。之後 Opus 裁定＋使用者同意合併 |
| τ_show 門檻掃描（#880） | 描述性取捨曲線＋留一家族選門檻，0 USD | 預登已確認（D472）；用 `3ad601d8` 的 N3 程式在背景跑（`cb5b7387` 只改文件） | 子 session `tracker-n3-prereg`；G2 不過就停；提交到 `claude/feat-tracker-n3` 另開 PR，push 前先問；D481 一輪審查 |
| 失聯分解＋報告指標定義（PR #885 Draft） | 報告「評分方法」定義；oracle-full 失聯 243.2 s 分解 | 完成。兩次發問之間 153.2 s（63.0%）、取得前 49.2 s、偵測漏 21.4 s、其他 19.4 s；同鏡頭重複框 48.6 s；1 pt ≈ 10.9 s（協調者已核加總與換算）。docx／PDF 未重產（無 python-docx） | **Codex 正式審查卡住**（§2.4），要重跑；結果協調者查證後貼 PR，要修時交回 `def-and-multicam`。#879 已合併，依賴已滿足 |
| N5（#878）、N3（#879） | — | 已合併（D479、D480） | — |
| 書面報告 N1／N3 小節 | 多人聯合追蹤成效 | D465：先不補 | N 系列報告 v1.0 後再決定 |

### 2.2 提高 oracle-full 75.72% 上限（使用者要求）

| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| **P2 確認延續（#886，ready）** | 答案在之後幾個 tick 保留部分 LR；oracle 離線重播量新上限（0 USD），之後再預登用真實答案 | **未開工——目前研究上的瓶頸**。最多約 +14.1 pt（失聯原因最大的「兩次發問之間」63%） | **建議新協調者第一件事**：開 Sonnet high（或 Opus）子 session 寫預登（k、衰減、保留上限、判準 C1–C5＋錯人與盲區誤鎖上界），協調者確認後實作；brief 要含 D481 反例測試 |
| P1＋P3（#887，ready） | 同鏡頭重複框去重＋答案延伸到 3 m 內被拆開的觀測 | 未開工，約 +3.7／+0.3 pt | 排在 P2 之後（避免兩項改動混在一起） |
| 證據通道掃描（#884，ready） | 模擬答案品質 × 追蹤器的操作範圍圖，0 USD | 未開工（D475 落地方向第一步） | 建議 N3 系列（#890、#880）定稿後 |
| P4 多視角裁切 | — | 不做（全重問最壞 32–43 USD） | P1–P3 後再議 |

### 2.3 報告與文件

| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| N 系列報告 `report/tracker/`（#888） | LaTeX＋PDF 版本化報告，每實驗四段：硬體與環境、目標、過程、結果 | **第一階段**：PR #891 Draft（`3c45ae5b`，CI 綠），v0.1 PDF 13 頁（stage0、N1、N6、N5），只新增檔、沒搬檔；使用者看過 PDF 並同意開 PR。**第二階段**（搬數據＋更新引用，含 N5 程式 `--frames-report` 預設路徑；補 N3、N3-L、τ、失聯分解；出 v1.0、打 `tracker-report` tag 前先問） | #891 要先合還是等 v1.0 一起合，**待使用者決定**（只新增檔，依 D481 不必派 Codex）。第二階段**等 #890、#885 合併**後通知 `888-n-report-tracker` |
| 全專案文件整理（#889，deferred） | 一主題一資料夾、描述性命名、編號對照表（`docs/index/`） | 延後 | 等 #888 v1.0 當範本；走清理流程（Haiku 盤點→Sonnet 查引用→Opus 定清單→使用者同意），記 CLEANUP_LEDGER |
| CI 補 `tests/report` | — | 未做（#885 的 17 個報告測試只在本機跑） | 建議在 #888 v1.0 時一起加 |
| 海報 fig12（#870，PR #871） | — | Codex CLI 審查 NEEDS_CHANGES | **使用者在自己的對話（「括號內的意思」）處理**；協調者不接手 |

### 2.4 流程與整理

| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| **#885 的 Codex 審查（卡住）** | Codex CLI 唯讀正式審查 | 前任協調者 17:19 啟動 `codex exec -s read-only`，沒有關 stdin，停在「Reading additional input from stdin...」，`-o` 結果檔 `codex-885.md` **沒有產生**。brief 與輸入在前任協調者 session 的暫存資料夾 `codex885/`（`brief.md`、`pr885.diff`、`n3/`；暫存路徑不進版控，記在協調者共用筆記 `handoff-20261201b.md`）。`n3/` 是 #879 合併前的 `tracker_n3*.py`，現在 main 上已有同內容。暫存資料夾若已被清掉，用 `GH_PAGER=cat gh pr diff 885 --repo Polalalabear/amidst` 重存 diff，brief 照 §2.1 那一列的範圍重寫 | 新協調者用同一份 brief 重跑，結尾加 `< /dev/null`；若 #885 head 不是 `4f04a2ab` 就重存 diff。卡住的舊 `codex exec` 程序若還在，請使用者在終端機結束（AGENTS：程序由使用者結束） |
| PROGRESS 補列 | #874–#892 的列（D91-4） | 未做 | 協調者下一批；Haiku low 子 session |
| 已合併待刪分支 | — | `claude/feat-tracker-n3`（#879 已合併，ahead 0）**先不刪**：#880 τ 掃描還要在這條分支提交並另開 PR | τ PR 合併後再給使用者刪除指令；本交接合併後加 `claude/docs-handoff-20261201b` |
| 磁碟 | ≥ 9 GiB 才開第三個寫入 session | 寫入時約 11 GiB 可用 | 第三個寫入前先 `df -h ~` |
| 重現包 #733／#728、LIVE（8791）#589、#676、#675、#566、#672、#795 | — | 全部延後（D407、D423） | #795 建議 N3 系列結束後交 Codex CLI |

### 2.5 8785 demo

- 8785 執行中，pin `a4888754`，在終端機面板分頁「8785 demo」前景執行；不要在該分頁按 Ctrl-C。
- **8785 已不依賴任何對話**（使用者 2026-12-01）：舊對話「檢查 PR 和記憶,先處理海報」（local_bdb97e8d-7342-4596-8003-4dd2abeb1cb0）不必為了 8785 保留，可以封存。
- 8785 若停了（例如筆電睡眠後沒有反應），照 [`DEMO_8785_PIN.md`](../operations/DEMO_8785_PIN.md) §2.4 在終端機分頁前景執行（完整指令以該節為準）：

  ```sh
  cd ~/amidst && env -u AMIDST_ROOT -u AMIDST_RECORDED_AGENT -u AMIDST_DEMO_ALLOW_UNPINNED AMIDST_DEMO_HOME="$HOME/amidst/local/data/demo-owned-v1" ./start_445_demo.command --port 8785
  ```

  再用另一個分頁驗兩個 200（本機 shell 有代理，要加 `--noproxy '*'`）：`curl --noproxy '*' -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8785/workbench-v2/` 與 `.../api/q_bootstrap`。

### 2.6 Codex 與 Neon

| 代理 | 任務 | 狀態 |
|---|---|---|
| Codex CLI（D446、D450） | 正式審查（D481 一輪）＋唯讀輔助 | #885 審查要重跑（§2.4）；#890 定點複審由 `tracker-n3-reid` 呼叫；#880 審查由 `tracker-n3-prereg` 呼叫。可選：#886 P2 設計前置（唯讀整理 N3 答案套用位置） |
| Codex（使用者轉貼） | #735、#762、#781、#589、#676、#675、#566、#795 | 全部延後 |
| Neon（agy） | #672、#733 | D450 起暫停，直到使用者說能用 |

## 3. 代理分工

- **Claude**：主做。協調對話規劃、決策、寫 brief、Opus 裁定複雜程式碼（#890、#880 屬此類）；子 session 實作。
- **Codex CLI**：正式審查與輔助（D450、D481）。
- **Codex（使用者轉貼）**：Blender、感知、後端整合等歸屬不變，目前沒有派工。

## 4. 子 session

| name | id | 狀態（寫入時） | 處置 |
|---|---|---|---|
| `tracker-n3-reid` | local_10f56427-c20a-46da-8670-decd7e6dffa0 | 進行中：#890 五點修正（D481 定點複審） | 傳訊改向新協調者回報；數字變就停；不自行 merge main |
| `tracker-n3-prereg` | local_1cc9b520-20af-4c2d-91e9-21168ba2bf93 | 進行中：#880 τ 掃描背景執行 | 同上；push／PR 前先問 |
| `888-n-report-tracker` | local_0fef0d6a-0ad5-4b29-9974-3c4b0fd887a4 | 第一階段完成（PR #891），等通知 | #890、#885 合併後通知它做第二階段 |
| `def-and-multicam` | local_06b9cea3-db66-4eb6-97de-e121875b1a34 | 完成（PR #885） | #885 審查要修時交回它 |
| `tracker-n5-cloud` | local_5f459675-e0b6-4e18-bbfb-d633280603f6 | 完成（#878 已合併） | 照 §0 封存規則封存 |
| 舊協調對話 | local_ca305f56-c45f-49b1-b6a2-7b11cf8871ee（交接 2026-12-01 前的協調者）、local_3ae575b9-bd5d-4f3c-9fe7-81376ff8455a（本交接前的協調者） | 已交接 | 新協調對話開好、確認沒有進行中的工作與未 push 的變更後封存 |
| 舊對話「檢查 PR 和記憶,先處理海報」 | local_bdb97e8d-7342-4596-8003-4dd2abeb1cb0 | 不再為 8785 保留 | 可以封存 |

傳訊範本（新協調者用 `SendMessage`，`to` 填上面的 id）：

```text
協調者已交接給新的協調對話（交接文件 docs/agents/COORDINATOR_HANDOFF_20261201b.md，issue #892）。之後的報告、ApiGuard 拒絕與需要裁定的事項請改向本對話回報（回覆本訊息的 from 即可）。你目前的任務範圍不變；審查照 D481（一輪＋定點複審，關卡要有反例測試）；push／開 PR 前先問，遇 ApiGuard 拒絕先停（D470）。請先簡短回報目前狀態。
```

## 5. 待使用者決定

1. #891（N 系列報告骨架 v0.1）先合併，還是等 v1.0 一起合。
2. #890（N3-L）、#885（失聯分解）、#880 τ 掃描 PR 的合併（審查與 Opus 裁定之後）。
3. 本交接 PR 合併。
4. 書面報告 N1／N3 小節何時補（D465 先不補）。
5. `tracker-report` tag 第一次打（v1.0 時）。
6. 已合併分支刪除（§2.4）。（已完成子 session 與舊協調對話照 §0 封存規則處理，不必再問。）

協調者自己決定、不必問使用者：新預登的確認（P2、P1＋P3、證據通道掃描）、D481 下的審查分類與裁定。

## 6. 交接訊息（貼給新協調對話）

```text
你是 Amidst Q1–Q5 第一版 demo 的新協調者。全程用繁體中文回覆（D255）。

先讀：
1. docs/agents/COORDINATOR_HANDOFF_20261201b.md（本交接，issue #892）
2. #93 本文與留言 D474–D481（下一個決策號 D482）
3. CLAUDE.md「Codex through the codex CLI」（D446）；D450 仍有效，審查用 Codex CLI；codex exec 結尾要加 < /dev/null

現況：
- main @ 1e4fe2ec（#879 N3 已合併；#878 N5 已合併 a033ac06）；8785 pin a4888754，跑在終端機面板分頁「8785 demo」，不要停它；8785 已不依賴任何對話，停了就照 DEMO_8785_PIN.md §2.4 前景重啟並用 curl --noproxy '*' 驗兩個 200。
- 付費累計約 53.43 USD，上限 90（D359）；Codex 週額度 76%（12/6 重置），使用者說不用省。
- 開啟中的 PR：#890（N3-L Draft，五點修正中）、#885（失聯分解 Draft，Codex 審查卡住要重跑）、#891（N 系列報告骨架 v0.1 Draft）、#871（海報，使用者自己處理）、本交接 PR。
- 子 session：tracker-n3-reid（#890）、tracker-n3-prereg（#880 τ 掃描）、888-n-report-tracker（#891 完成，等第二階段）、def-and-multicam（#885 要修時交回）、tracker-n5-cloud（完成）。先傳訊請它們改向你回報（範本在交接 §4）。

接手後先做：
1. 傳訊子 session 改向你回報。
2. 研究瓶頸：開 #886 P2 確認延續的子 session（Sonnet high 或 Opus）寫預登，0 USD oracle 重播（D476）；確認預登後再實作。先在 #886 留言記下決定再開工。
3. 重跑 #885 的 Codex 審查（brief 的本機路徑見交接訊息附註；找不到就照交接 §2.4 用 gh pr diff 重建；指令結尾加 < /dev/null）；讀程式碼查證後依 D481 分類裁定、貼 PR。
4. 等 #890 定點複審與 #880 τ 掃描結果；Opus 裁定後請使用者同意合併。
5. #890、#885 合併後通知 888-n-report-tracker 做 #888 第二階段（搬數據、出 v1.0）；tag 前先問使用者。
6. PROGRESS 補列 #874–#892（D91-4）。

規則：改完先給使用者看、同意才 push／開 PR／回填 issue；決定先發 GitHub 再開工；Codex 指出的問題要自己讀程式碼查證；D481 精簡審查（一輪＋定點複審，關卡要有反例測試）；合併要使用者在對話明確同意；demo_pin.py approve 使用者親自執行；給使用者的 gh 指令加 GH_PAGER=cat；子 session 遇 ApiGuard 拒絕必須停下等你（D470）。

待使用者決定：#891 先合或等 v1.0；#890／#885／τ PR 與本交接 PR 的合併；書面報告 N1／N3 小節何時補；tracker-report tag 首次打；已合併分支刪除。

封存：新協調對話開好後，封存舊協調對話（local_ca305f56-c45f-49b1-b6a2-7b11cf8871ee、local_3ae575b9-bd5d-4f3c-9fe7-81376ff8455a）、舊對話 local_bdb97e8d-7342-4596-8003-4dd2abeb1cb0 與已完成的子 session（tracker-n5-cloud 等）；封存前確認沒有進行中的工作與未 push 的變更。
```
