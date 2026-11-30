# 協調者交接 2026-11-30c（第三次）

> 寫入者：Claude Opus 5.5（協調對話的分支 session），依使用者 2026-11-30 晚「交接，下個對話再討論」。**新的協調對話全程用繁體中文回覆**（D255）。
> 下一個決策號：**D465**。決策記在 [#93](https://github.com/Polalalabear/amidst/issues/93) 留言，更新紀錄追加到 #674。D462 在 #93 留言中查不到內容（D463 的留言寫「D462 已被用掉」），視為 UNKNOWN、不再使用。
> 快照時點：2026-11-30 約 16:00（UTC）。`main` @ `f392a8ec` 之後再合併 #866 `1911a307`；8785 pin **`a4888754`**（D464）。
> 上一份：[`COORDINATOR_HANDOFF_20261130b.md`](COORDINATOR_HANDOFF_20261130b.md)（#856，PR #857）。本文件 issue：[#868](https://github.com/Polalalabear/amidst/issues/868)。

## 0. 先讀

1. 本文件。
2. #93 本文與留言 D458–D464。
3. `docs/specs/TRACKING_ARCHITECTURE.md` 與 `docs/evaluation/TRACKING_ARCHITECTURE_REUSE_MAP_20261130.md` §5（追蹤架構與最小路徑）；N1 結果在 `docs/evaluation/TRACKER_N1_20261130.md`，N6／N5 在 `docs/evaluation/TRACKER_N6_N5_20261130.md`。
4. CLAUDE.md「Codex through the codex CLI」（D446）。D450 仍有效：使用者說 Neon 能用之前，**審查與輔助用 Codex CLI**；本輪實際由 Claude Sonnet 子 session 做正式審查、協調者以 Opus 裁定。

**使用者偏好（本輪確認）**

- 新對話全程繁體中文；給 Codex／Neon 的派工文字放 code block。
- **合併要使用者在對話裡明確同意**。本輪子 session 自行合併曾被權限檢查擋下（AGENTS.md「Merging needs the user's explicit approval in chat」）；使用者說「同意」後由協調者執行 `gh pr merge --merge`。
- **8785 換 pin 的 `demo_pin.py approve` 必須使用者親自在終端機執行**（等於簽核准，Claude 代簽會被擋）。協調者把每條指令各給一次，用 code block。
- **8785 要跑在獨立的終端機分頁**（目前在終端機面板分頁「8785 demo」）。在同一分頁按 Ctrl-C 會把 8785 一起停掉，本輪發生過一次。
- 使用者 shell 的 `gh` 會開分頁器：給使用者的 `gh` 指令前面加 `GH_PAGER=cat`。
- 使用者問「能／可以…嗎」只回答，不執行；刪除要明確同意。

## 1. 本輪已完成

| 合併／產出 | SHA | 內容 | 決策 |
|---|---|---|---|
| #858（N6／N5） | `a9eaef30` | N6 外觀屬性＋預訓練 OSNet-AIN re-ID（只作評估）、N5 兩兩比較（分數模擬的回答者，沒有呼叫看圖模型）。依預登門檻：N6a、N6b 各自無效；N6a+N6b 部分（閉迴路過、單點 AUC 未達 0.8）；N5 閉迴路過但信心不可用（ECE 0.107 > 0.10）。錯人秒下降區間含 0、盲區誤鎖 117.2 → 182–190 s | D459：對外寫「依預登門檻部分通過，未構成改善證據」；之後追蹤預登必須納入盲區誤鎖秒與「錯人＋盲區誤鎖」合計 |
| #860（海報＋書面報告） | `350b0dd6` | 海報改 A1 直式（594 × 841 mm、印刷模式 PDF、300 dpi），正式題目「Agent AI 驅動之智慧監控數位孿生系統」（不加 Amidst），結論與措辭依外部評價修正；書面報告同步並新增追蹤架構重設計一節（多人聯合追蹤成效當時標待補）；Codex CLI 審查多輪 | D458（計畫、Laya／Vega 補測不做） |
| #862（N1 最小追蹤器骨架） | `f392a8ec` | 多人聯合追蹤＋地面信念、只用正觀測、含「不在任何畫面」狀態；離線重播 E8 凍結偵測，0 推論、0 付費、不動 demo。入口 B：C1 錯人、C2 同色混淆、C4 盲區誤鎖、C5 合計通過，**C3 跟對率 42.20%（B1 75.34%）未過 → 判定「部分」** | D460 設計審查附條件；D461 裁定 APPROVE（附註 5：目標指定實作偏差只影響 E6-S01、E6-S03，A7 容差與措辭） |
| #864（工作台首頁 shader） | `a4888754` | 封面原生 WebGL 背景（reduced-motion 靜態、無 WebGL 降級、離開時釋放 context）、「後台」與回首頁按鈕放大、⌘K 搜尋框移除解析方式顯示（只讀後台 `nlParser`） | 使用者看預覽同意 |
| #866（上個帳號遺留雜務） | `1911a307` | PROGRESS 補列到 #866、docs/README 交接連結、論文附錄 LOCAL 證據表核對（無須改，見 #865）、分支刪除清單 `docs/operations/BRANCH_DELETE_LIST_20261130.md` | D463 |
| 8785 換 pin | — | `f382d9ba` → `a4888754`；gate 全 PASS（`local/evidence/gate-pin-20261130-a4888754/RESULT.txt`，SHA-256 `a467eb94b0139ac7e0fd5480900de1d912138a8ee96aa9df84f22f68746d8d41`）；使用者親自 approve；重啟後無頭驗證通過（`data-shader=on`、搜尋框無解析方式、console 無錯誤）；備份 `local/demo-pin.f382d9ba.bak.json` | D464；紀錄 PR #867（未合併） |
| 資料包 30e | — | `~/Downloads/amidst/amidst_資料包_20261130e/` 與同名 `.zip`（**使用者本機，不在 repo**）；來源 #860 分支 `fd4bf69d`；66 檔 SHA256SUMS 全 OK；海報改放 A1 | — |
| 分支刪除 | — | 使用者在終端機刪除：`claude/docs-poster-revision-20261130`、`claude/feat-tracker-n6-n5`、`claude/feat-workbench-home-shader`、`claude/feat-tracker-n1`、`claude/docs-carryover-20261130` | — |
| 磁碟 | — | 刪除 5 個已結束 session 的暫存 clone（使用者同意）後可用約 9.2 GiB | — |

- **關閉的 issue**：#859、#861、#863、#865。
- **保留分支**：`claude/feat-e4`、`claude/feat-e8`、`claude/docs-handoff-20261124`、`claude/docs-handoff-20261128b`、`mainline/q1q5`、五個 `archive/*`；`claude/feat-demo-pin-tidy`（PR #867 開啟中）。

## 2. 所有工作（依類型）

### 2.1 研究與報告

| 項目 | 預計產出 | 進度 | 卡點（卡誰、等什麼） |
|---|---|---|---|
| #845 追蹤架構：下一步 N5 實測 → N3 | N5：真的看圖模型做兩兩比對（只問兩人是否同一人，可答「看不出來」，附信心並校準）；N3：答案轉似然比接入 N1 追蹤器、晚到回溯套用 | N1 已合併；#858 的 N5 只是外觀分數模擬的回答者，**沒有呼叫任何模型** | **等使用者選模型**：本機 Qwen2.5-VL（免費、E8b 單點選人 46/119 不可用）或走 ApiGuard 的雲端模型（E8b 102/119 可用，p95 約 5 s）。選定後先開 issue 並預先登記（門檻含 D459 的盲區誤鎖兩項），再實作 |
| N1 跟對率未過的意義 | — | 錯人、盲區誤鎖、合計都比 B1 少，但改善主要來自「寧可不顯示」（跟對率 42.20%） | 解讀已記在 D461 與 `TRACKER_N1_20261130.md`；N3 要回答的是「外部證據能否把不顯示換回正確顯示」 |
| 海報與論文自填欄位 | 學校、系所、指導教授、姓名、學號、誌謝人名、兩個 QR 碼連結 | 依規格留空 | **使用者自己處理**（使用者 2026-11-30 說海報那邊自己處理） |
| 論文附錄 LOCAL 證據表 | — | #865 核對結果：無須改 | 若使用者要調整再開工；否則結案 |
| 海報 CMYK／PDF/X | — | 目前是 RGB 印刷模式 PDF | 印刷廠若要求 CMYK 或 PDF/X 再處理（需要新工具時先問使用者） |
| 書面報告 N1 小節 | 多人聯合追蹤成效 | 報告寫的是「進行中（待補）」，N1 已出結果 | 下次重產報告時補上（數字從 `docs/evaluation/tracker_n1_20261130/` 取，措辭照 D461）；未派工 |
| E8 GPT 正式實跑 #781（Codex） | L0–L4 GPT 組 | 實作 #788 已合併 | 延後（D423） |
| 看圖選人接回追蹤 | 新實驗設計 | 未開始 | 和 N5 實測重疊，併入 N5 的選模型決定 |
| 文字 laya B／C、116 點 A/B、Qwen 重跑 | 各組結果 | 實作保留在 `claude/feat-e8` | 延後（D423） |
| #479 報告素材、#674 更新紀錄 | 常駐 | 持續追加 | 無 |

### 2.2 8785 demo

| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| 換 pin 紀錄 PR #867 | `DEMO_8785_PIN.md` §1／§4 更新到 `a4888754` | 已開，未合併 | **等使用者同意合併**（CI 綠才合） |
| 8785 執行中 | — | 終端機面板分頁「8785 demo」前景執行，pin `a4888754` | 不要在該分頁按 Ctrl-C 或關掉；不要封存開啟該分頁的協調 session |
| 換 pin 後 AC1–AC8 人工走查 | — | 未做 | 使用者決定要不要做 |
| #735 FEAT-LIVE-FINISH（Codex） | 紅衣 B1 完整流程 | 已在 pin 內 | 藍衣（#676／#589）、Agent 預設啟動（#675）延後 |
| #762 B-05／r005 8CAM（Codex） | 8CAM run＋核准來源 | 未開始 | deferred（D411） |

### 2.3 LIVE（8791）

本輪無變化，全部延後（D423）：#589（R-4／R-5 未過）、#676（藍衣 23.5 s 事件 UNKNOWN，等 #589）、#675（Agent 預設啟動）、#566（A/B 實機 PARTIAL）、#672（Neon，等 #676）、#795（`Projector.ground` 跨平台浮點，D422）。

### 2.4 流程與整理

| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| 本交接（#868） | 本文件＋CLAUDE.md／AGENTS.md／docs/README.md 指向 20261130c（附權威收據） | PR 已開 | **等使用者在新對話同意合併** |
| PROGRESS 補列 | #867、#868 與本交接 PR 的列 | 未做 | 協調者下一批（D91-4） |
| 重現包 #733／#728／#740 | Linux／macOS 可重現、`local/` 盤點 | #738 已合併 | deferred（D407） |
| 更新測試文件 | 範圍 UNKNOWN | waiting | 使用者確認整體無誤後的第一件事 |
| 磁碟 | ≥ 9 GiB | 約 9.2 GiB | 第三個寫入 session 前要 ≥ 9 GiB |

### 2.5 Codex 與 Neon

| 代理 | 任務 | 狀態 |
|---|---|---|
| Codex（使用者轉貼） | #735、#762、#781、#589、#676、#675、#566、#795 | 全部延後；沒有開啟中的 Codex PR |
| Codex CLI（D446、D450） | 審查與輔助 | 本輪海報與書面報告由它審查；沒有網路，結果由 Claude 貼 GitHub（署名「Codex／CLI」） |
| Neon（agy） | #672、#733 | D450 起暫停，直到使用者說能用 |

## 3. 代理分工

- **Claude**：主做。協調對話規劃、決策、寫 brief、Opus 裁定複雜程式碼；子 session 實作與 Sonnet 正式審查。
- **Codex CLI**：審查與輔助，直到使用者說 Neon 可用（D450）。
- **Codex（使用者轉貼）**：Blender、感知、後端整合等歸屬不變，目前沒有派工。

## 4. 子 session（本輪）

| name | 狀態（寫入時） | 處置 |
|---|---|---|
| `poster-revision`、`paper-update`、`bundle-30e` | 完成（#860、資料包 30e） | 可封存，封存前問使用者 |
| `858-review`、`858-d459-merge` | 完成（#858） | 可封存 |
| `tracker-n1`、`862-review` | 完成（#862） | 可封存；N5／N3 開新 session |
| `shader`、`864-review-merge` | 完成（#864） | 可封存 |
| `carryover-chores` | 完成（#866） | 可封存 |
| `pin-a4888754` | 紀錄 PR #867 已開 | 等 #867 合併後可封存；8785 已不靠它的分頁 |

## 5. 待使用者決定

1. N5 實測用哪個看圖模型（本機 Qwen 或 ApiGuard 雲端），決定後預先登記再做 N3。
2. 合併本交接 PR 與 #867（8785 換 pin 紀錄）。
3. 論文附錄 LOCAL 證據表：#865 核對結果是無須改，確認是否結案；書面報告 N1 小節要不要現在補。
4. 換 pin 後 AC1–AC8 人工走查要不要做。
