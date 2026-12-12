# 協調者交接（2026-12-06b）

接手的協調對話全程用**繁體中文**回覆（D255）。本文件取代 [COORDINATOR_HANDOFF_20261206.md](../history/coordinator-handoffs/COORDINATOR_HANDOFF_20261206.md)，成為最新快照。決策與工作清單仍以 [#93](https://github.com/Polalalabear/amidst/issues/93) 為準，下一個決策編號是 **D522**。

## 0. 現況快照（2026-12-06 約 10:40）

- GitHub `main`：`265c20f2`（#994）。本輪合併：#992 交接（`04d862d3`）、#994 Phase 1 清理（`265c20f2`）。
- 8785 正式 pin 仍是 `9031c2cc`（D518）。最新的 Demo 線是 Draft #963 `0f3044eb`，已含 #993 的 A4 標題修正與 B4 同色錯鎖修正，以及 Claude 的三項來源綁定修正；還沒合併，也還沒換 pin。
- 本輪決策：D519（使用者 12/6 交付順序）、D520（#976 裁定、付費批次序列化、#951／#974 審查）、D521（#977 刪除授權）。
- 磁碟剩約 9.6 GiB。
- 使用者交付順序（D519）：① 最新 Demo → ② 新簡報 → ③ main 更新與 Phase 1 清理 → ④ 論文、報告、海報。

## 1. 使用者本輪新指示（已存記憶）

1. Codex 可以多派：`codex exec -m gpt-6.2-sol -c model_reasoning_effort="high|xhigh|ultra"`。一般審查用 high，複雜修正用 xhigh，設計級才用 ultra。**背景執行一定要加 `< /dev/null`**，否則會卡在 "Reading additional input from stdin"（本輪 #963 複審因此空跑一次）。
2. 審查修正確認無誤後，**直接 push 到原 PR 分支**（含 `codex/*`），不必再問使用者。子 session push 到 `codex/*` 常被自動權限擋下；使用者已在協調對話中授權，協調者可從子 session 的 clone 代推，不要叫子 session 繞過。
3. 簡報裡的錯人、失聯、錯鏡、盲區誤鎖一律用**百分比**呈現，附分子與分母，不直接寫秒數。
4. 交付檔用**資料包**形式，不要散放在 `~/Downloads`。
5. **不要佔用使用者的視窗畫面**：不開 GUI app（包括 Keynote）、不搶前景。
6. 使用者終端機的 oh-my-zsh 更新提示會吃掉貼上指令的第一個字（`cd` 變 `d`、`git` 變 `it`），給使用者指令時要提醒，或先請使用者跑一次 `omz update`。

## 2. 所有工作（依類型）

### 2.1 8785 Demo（交付 ①）

| 項目 | 預計產出 | 進度 | 卡住 |
|---|---|---|---|
| #963 預錄 B1＋研究重播候選（含 #993） | 合併到 main，之後換 8785 pin | head `0f3044eb`。三項 finding 已修兩項半；定點複審（[#963 留言](https://github.com/Polalalabear/amidst/pull/963#issuecomment-7449944501)）剩一項：查詢頁封存回查入口 `app.mjs:228` 仍會對不可播放的錄製取幀 | 已派原 session `fix-963`（`local_659b6a63-3656-4dee-9a74-c1914213c8f4`）修，等它回報後再審，D481 不再派第二次 Codex 複審 |
| 換 8785 pin 到 #963 新 head | 正式 Demo 跟到最新 | 未開始 | #963 審查通過 → 使用者同意合併 → 照 `docs/operations/DEMO_8785_PIN.md` 換 pin，換 pin 要使用者授權 |
| Demo 要顯示哪些新研究結果 | 使用者選定清單 | 未開始 | 數據審完後列選項問使用者 |
| #919 時間軸紅線（#909） | 合併或關閉 | 未審 | 確認是否已被 `9031c2cc` 線包含 |

### 2.2 簡報（交付 ②，issue #907）

| 項目 | 預計產出 | 進度 | 卡住 |
|---|---|---|---|
| 12＋8 分鐘口試簡報 | 資料包 `local/evidence/oral-slides-20261206/`（README、CHANGELOG、MANIFEST.sha256、`current/`、`versions/`、`tools/`） | **v6 完成**：正篇 23 頁（主講約 519 秒＋影片 90 秒＋緩衝 90 秒），附錄 31 頁放在 Q&A 之後，不刪頁。已套用三份最新建議：Codex #944 `ec33d1b7`、Neon #987 `f56503cd`、Neon #935 `eb6f2821` | 見下方四點 |
| PDF | `current/amidst_oral_slides_v6.pdf` | **未產生** | 本機沒有 LibreOffice／PowerPoint。Keynote 以 AppleScript 匯出時回 `Connection is invalid (-609)`，而且使用者不准佔用畫面。可選：使用者在 Keynote 手動匯出；或經使用者同意用 Homebrew 安裝 LibreOffice，以 `soffice --headless --convert-to pdf` 無頭轉檔（約 800 MB） |
| 待使用者確認 | — | — | Agenda 是否與新正篇一致；PowerPoint 目視（v6 notes §4）；四模型對比與收官卡要放正篇還是附錄（v5 notes §2 衝突 1，目前在附錄）；動畫 7 處未做 |
| Qwen 數字 | 隨 #995 校正更新 | v6 notes §5 列出頁碼（第 20、49、52–54 頁） | Codex #995 進行中 |

簡報工具與交接說明在資料包 `tools/`（`HANDOFF.md`、`build.py`→`build2.py`、`render.py`、`check.py`、`export.py`、`kexport.sh`；venv 沒收，用 `pip install python-pptx pymupdf` 重建）。之後要改簡報，就以 `current/amidst_oral_slides_v6.pptx` 為底，開新 session，產出存 v7 並更新 CHANGELOG。使用者底稿留在 `~/Downloads/`，SHA 記在 README。

### 2.3 研究 PR 審查（簡報數據來源）

照 D481 審查：Codex 一輪＋協調者查證，最多一次定點複審。

| PR | 狀態 | 下一步 |
|---|---|---|
| #951 OpenAI 全量 | 三項已修（`90bb33b1`），定點複審剩的一行文件也已修（`cf65e576`）。點估計與 JSON 逐位元不變 | CI 綠燈後判 APPROVE；Draft 轉 Ready 與合併都要問使用者 |
| #974 E6／E8 診斷 | 修正已推上 `3caa829e`（72 測試通過） | 協調者還沒讀 diff，CI 後判定 |
| #976 ApiGuard | 手冊已補停用三個付費入口（`c467c4a5`），符合 D520 | 可合併（要問使用者）；跨程序原子預留另開 issue，先設計 |
| #958 換鏡事件 | 修正已推上 `9786a482`（Codex xhigh 產生，協調者審過），JSON 不變 | CI 後判定 |
| #957 消融 | NEEDS_CHANGES：#969 `read_inference()` 凍結核對、#989 重現步驟、#989 配對計數 | **修正還沒派** |
| #946、#956、#961、#940、#930、#929、#920、#917、#916、#937、#936、#932 | 未審 | 簡報已標「來源未審」；口試前至少審 #946（Qwen／Vega）與 #930（固定延遲） |
| #944 Codex 研究整合文件 | 文件 PR，D481 不派 Codex | 協調者讀過重點後決定是否合併 |
| #987、#935、#918、#945、#915 | 簡報建議與素材，已被 v6 吸收 | 決定關閉或合併 |

### 2.4 main 更新與 Phase 1 清理（交付 ③）

| 項目 | 進度 | 卡住 |
|---|---|---|
| #977 13 項 | **完成**：#994 合併、LOCAL 11 項已刪、issue 已關閉、分支已刪 | 清理帳 §9 寫「使用者自行刪除」，實際是協調者依授權代為執行（#977 留言有記）；下次改清理帳時順手更正 |
| `data/` 195 檔、`human_review/`、Phase 1 模組 | 未開始 | 依序 Haiku 盤點→Sonnet 驗證→Opus 決定→使用者授權 |
| #954 索引與工作板同步 | Draft，未審；和清理帳可能衝突 | 先 rebase 到現在的 main 由作者處理，或在審查時判斷 |
| #995（Codex 進行中） | Qwen 回件校正、WP5 批次、清理索引 | 等 Codex 交件後審查 |
| PROGRESS 補列 | 未做 | 批次做（D91-4） |

### 2.5 論文、報告、海報（交付 ④）

前三項完成後才開始。照 D424，數字和簡報 v6 一致。

### 2.6 其他

- 閒置子 session：slides-v4、judge-977、fix-974、fix-951、fix-976-doc、del-977-git、slides-v6 都已完成，可以問使用者是否歸檔。fix-963 正在修 #963 查詢頁。
- #931 LIVE 8791：不影響口試。

## 3. 建議的下一步順序

1. 等 fix-963 回報 → 審查 → 問使用者是否合併 #963 → 換 pin（交付 ①）。
2. 簡報 PDF：問使用者要自己用 Keynote 匯出，還是同意安裝 LibreOffice 無頭轉檔。
3. #951、#958、#974、#976 在 CI 後判定，問使用者合併；派 #957 修正（Codex xhigh）。
4. 審 #946、#930，#995 交件後更新簡報裡的 Qwen 數字（v7）。
5. Phase 1 第二批清理，最後是論文、報告、海報。

## 4. 規則提醒

- `~/amidst` 不改檔、不切分支、不 commit；寫檔用 scratchpad clone，同時最多三個寫入者。
- 合併、刪除、換 pin 都要使用者在對話裡同意；只用 merge commit；commit email 只用 polalalabear@gmail.com。
- 被 session 事件喚醒的回合不能開新 session，改用提案卡。
- 實驗結論先用五句以內講完。
