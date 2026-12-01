# 協調者交接 2026-12-01

> 寫入者：Claude Opus 5.5（協調對話的分支 session），依使用者 2026-12-01 要求交接。**新的協調對話全程用繁體中文回覆**（D255）。
> 下一個決策號：**D474**。D465–D473 都在 [#93](https://github.com/Polalalabear/amidst/issues/93) 留言（D472、D473 是 #880、#882 的預登確認，見下）。更新紀錄追加到 #674。
> 快照時點：2026-12-01 約 04:30（UTC）。`main` @ `98e08cd7`（#872）；8785 pin **`a4888754`**（D464，未變）。
> 上一份：[`COORDINATOR_HANDOFF_20261130c.md`](COORDINATOR_HANDOFF_20261130c.md)（#868，PR #869）。本文件 issue：[#881](https://github.com/Polalalabear/amidst/issues/881)。

## 0. 先讀

1. 本文件。
2. #93 本文與留言 D465–D473。
3. 追蹤架構：`docs/specs/TRACKING_ARCHITECTURE.md`、`docs/evaluation/TRACKING_ARCHITECTURE_REUSE_MAP_20261130.md` §5；N1 結果 `docs/evaluation/TRACKER_N1_20261130.md`。N5（#878）與 N3（#879）的結果文件還在各自分支（`claude/feat-tracker-n5-cloud`、`claude/feat-tracker-n3` 的 `docs/evaluation/TRACKER_N3_20261201.md`），用 `gh pr view`／`gh api` 讀，不要在 `~/amidst` fetch。
4. CLAUDE.md「Codex through the codex CLI」（D446）。D450 仍有效：使用者說 Neon 能用之前，**審查與輔助用 Codex CLI**（`codex exec -s read-only`），結果由 Claude 貼 GitHub，署名「（Codex／CLI）」。

**使用者偏好（本輪確認）**

- 新對話全程繁體中文；給 Codex／Neon 的派工文字放 code block。
- **改完先給使用者看，同意後才 push／開 PR／回填 issue**。使用者說「可以，開 PR」才算同意；自動權限檢查曾擋下未明確同意的 push。（交接 PR 例外：使用者要求交接即同意交接 PR 的 push／開 PR。）
- **合併要使用者在對話裡明確同意**；同意後由協調者執行 `gh pr merge --merge`（只用 merge commit）。
- **8785 換 pin 的 `demo_pin.py approve` 由使用者親自在終端機執行**。
- 給使用者的 `gh` 指令前面加 `GH_PAGER=cat`；每條指令只給一次。
- **子 session 遇到任何 ApiGuard 拒絕（含速率上限）必須停下、傳訊給協調者，收到回覆前不續跑**（D470）。
- 使用者問「能／可以…嗎」只回答，不執行；刪除要明確同意。

## 1. 本輪已完成

| 合併／產出 | SHA | 內容 | 決策 |
|---|---|---|---|
| #867（8785 換 pin 紀錄） | `7590a323` | `DEMO_8785_PIN.md` 更新到 `a4888754` | D465 |
| #869（交接 2026-11-30c） | `25d3ad7e` | 上一份交接與 CLAUDE.md／AGENTS.md／docs/README.md 指向 | D465 |
| #874（#740 盤點修正） | `254d56ad` | `inventory_local_assets`：補分開寫的 `local/` 引用、path map 只命中改判 UNCERTAIN；Codex CLI 實作、Claude 修正（相對路徑遇冒號停止） | — |
| #872（PROGRESS 補列） | `98e08cd7` | 補列 #867–#873，#865／#866 移到已完成 | D465（D91-4 批次） |
| N5 實跑（#873，PR #878） | — | 雲端看圖兩兩比對 3,584 次全 VALID，4.7074 USD；總判定**部分** | D465–D468、D470 |
| N3 正式重播（#876，PR #879） | — | 用 N5 快取，0 新呼叫、0 USD；對 B1 **部分**、對 N1 **有改善證據** | D469、D471 |
| τ_show 掃描預登確認（#880） | — | 預登照草稿登記，可實作與重播（0 USD） | D472 |
| N3-L 預登確認（#882） | — | 預登照草稿登記，可實作與重播（0 USD） | D473 |

- **關閉的 issue**：#868、#740。
- **本輪決策**（全在 #93 留言）：
  - D465：使用者四項決定——N5 用 ApiGuard 雲端看圖模型（不用本機 Qwen）；合併 #867／#869；書面報告 N1 小節先不補；換 pin 後 AC1–AC8 不走查。
  - D466：N5 預登確認，附 ECE 補充（信心 < 0.5 計入 [0.5, 0.6) 桶）與帳本回貼要求。
  - D467：N5 oracle 上限（1 Hz 開迴路代理即使答案完美 C3 也達不到）→ 維持預登照跑，C3 留給 N3。
  - D468：N5 `max_completion_tokens` 改 1500、本組 ApiGuard 上限 13 → 30 USD（只依傳輸行為調整）。
  - D469：N3 預登確認，A12 與覆蓋率先貼再放行。
  - D470：追認 N5 遇速率上限後以 2 個併發續跑；程序提醒：之後遇 ApiGuard 拒絕一律先停。
  - D471：N3 正式重播放行（快取 SHA 相符、A12 28/28 逐位元重現 N1、覆蓋率 0.803）。
  - D472：#880 τ_show 掃描預登確認（N3／N1 各 8 組 τ ∈ {0.2…0.9}，只改顯示；描述性取捨曲線，不宣稱任何 τ 通過）。
  - D473：#882 N3-L 預登確認（LR_temp = exp(L_reid) 夾 [1/20, 20]，來源 N6 推論端 `scores.json`；雲端答案到達後覆寫並回溯；對 B1 用 C1–C5，對 N3 用 E1／E2；A12-L 閘門）。
- **付費累計**：約 **53.43 USD**（48.7097＋N5 4.7074＋技術檢查 0.0101），上限 90（D359）。

## 2. 所有工作（依類型）

### 2.1 研究與報告

| 項目 | 預計產出 | 進度 | 卡點（卡誰、等什麼） |
|---|---|---|---|
| N5 雲端兩兩比對（#873，PR #878 Draft） | 看圖模型只答「兩人是否同一人」＋信心，接成追蹤器證據 | 總判定**部分**：A 可用率過（3,584／3,584 VALID）；B 鑑別過（AUC T對A 0.919、T對B 0.938）；C 信心過（ECE 0.016、信心 ≥ 0.9 準確率 96.4%）；**D 順序不過**（交換左右一致 0.766 < 0.90）；E 代理 N1+V 對 B1 部分（C2／C4／C5 過，C1 錯人 108 > 101.6、C3 跟對率 58.2% < 73.7% 不過）。CI 綠 | 子 session `tracker-n5-cloud` 跑 Codex CLI 審查；之後**協調者 Opus 裁定**（複雜程式碼）＋**使用者同意合併** |
| N3 似然比閉迴路接入 N1（#876，PR #879 Draft） | 答案轉似然比接入 N1 信念、晚到回溯 | 對 B1 **部分**（C1／C2／C4／C5 過；C3 跟對率 51.54% < 73.34%）；對 N1 **有改善證據**（跟對率 +9.34 pt，16 家族 95% 區間 +2.32 至 +18.07；錯人＋盲區誤鎖 −22.4 s）。oracle（同遮罩同延遲）53.85%、oracle-full 75.72%（五條全過）、0 延遲 60.83%。瓶頸是覆蓋（0.803）與延遲（p50 8.1 s、p95 17.2 s；13.0% 答案到時段落已結束），不是答案品質。CI 綠 | 子 session `tracker-n3-prereg` 跑 Codex CLI 審查；之後**協調者 Opus 裁定**＋**使用者同意合併** |
| τ_show 門檻掃描（#880） | 描述性取捨曲線＋留一家族選門檻，0 USD | 預登已確認（D472），子 session `tracker-n3-prereg` 可實作與重播 | push／開 PR 前要先問使用者（D472、本輪偏好） |
| N3-L：本機 OSNet-AIN re-ID 當暫時證據（#882） | 雲端答案未到前用本機 re-ID 降有效延遲，0 USD | 預登已確認（D473），子 session `tracker-n3-reid` 實作與重播中 | push／開 PR 前要先問使用者 |
| 書面報告 N1／N3 小節 | 多人聯合追蹤成效 | D465：先不補 | 等 N3 系列（#879、τ 掃描、N3-L）結果再決定何時補 |
| 海報 fig12 標籤（#870，PR #871） | 組別括號改白話 | Codex CLI 審查 **NEEDS_CHANGES**：Laya A/B 的「即時回答」措辭、投影片 fig12_wide、重匯 `poster_a1.pdf` | **使用者在自己的對話（「括號內的意思」）回去改**；協調者不接手 |
| 海報與論文自填欄位、海報 CMYK／PDF/X | — | 依規格留空／RGB 印刷模式 | 使用者自己處理；CMYK 延後 |
| E8 GPT 正式實跑 #781、文字 laya B／C、116 點 A/B、Qwen 重跑 | 各組結果 | 實作保留 | 延後（D423） |
| #479 報告素材、#674 更新紀錄 | 常駐 | 持續追加 | 無 |

### 2.2 8785 demo

| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| 8785 執行中 | — | pin `a4888754`，在終端機面板分頁「8785 demo」前景執行 | 不要在該分頁按 Ctrl-C。舊協調對話「檢查 PR 和記憶,先處理海報」（local_bdb97e8d-7342-4596-8003-4dd2abeb1cb0）未封存、可能開著該分頁，**不要封存** |
| AC1–AC8 人工走查 | — | D465：不走查 | 無 |
| #735 紅衣 B1、#762 B-05／r005 8CAM（Codex） | — | #735 已在 pin 內；#762 未開始 | 延後（D411、D423） |

### 2.3 LIVE（8791）

本輪無變化，全部延後（D423）：#589、#676、#675、#566、#672、#795（`Projector.ground` 跨平台浮點；建議等 N3 系列結束再交 Codex CLI）。

### 2.4 流程與整理

| 項目 | 預計產出 | 進度 | 卡點 |
|---|---|---|---|
| #875 盤點副本判定（PR #877） | 副本只認內容雜湊、`git grep -z` 拆欄位 | Codex CLI 審查 `a22cc336` **NEEDS_CHANGES**；協調者修正並 push `cedd1455`（MANIFEST 相同只加註、不改判；git grep 失敗標為盤點不完整），審查與回應都已貼 PR。寫入時 `cedd1455` 的 CI 執行中 | **CI 綠後請使用者同意合併**。未修的低優先項目（PermissionError、非 UTF-8 解碼、更多測試）記為 #875 後續限制 |
| 本交接（#881） | 本文件＋CLAUDE.md／AGENTS.md／docs/README.md 指向 20261201（附權威收據） | PR 已開 | **等使用者在新對話同意合併** |
| PROGRESS 補列 | #874–#882 與本交接 PR #883 的列（#880 τ 掃描、#881 本交接 issue、#882 N3-L） | 未做 | 協調者下一批（D91-4） |
| 已合併待刪分支 | — | 遠端還在：`claude/docs-handoff-20261130c`、`claude/feat-demo-pin-tidy`；#877 合併後加 `claude/fix-inventory-875`、本交接合併後加 `claude/docs-handoff-20261201` | 使用者在終端機刪除 |
| 重現包 #733／#728、更新測試文件 | — | — | 延後（D407）；更新測試文件範圍 UNKNOWN |
| 磁碟 | ≥ 9 GiB 才開第三個寫入 session | 寫入時約 8.9 GiB 可用 | 第三個寫入 session 前先 `df -h ~` |

### 2.5 Codex 與 Neon

| 代理 | 任務 | 狀態 |
|---|---|---|
| Codex（使用者轉貼） | #735、#762、#781、#589、#676、#675、#566、#795 | 全部延後；沒有開啟中的 Codex PR |
| Codex CLI（D446、D450） | 審查與輔助；#874 由它實作 | #877 已審（NEEDS_CHANGES → 已修 `cedd1455`）；#878、#879 審查由各自子 session 跑；#871 已審（NEEDS_CHANGES） |
| Neon（agy） | #672、#733 | D450 起暫停，直到使用者說能用 |

## 3. 代理分工

- **Claude**：主做。協調對話規劃、決策、寫 brief、Opus 裁定複雜程式碼（#878、#879 屬此類）；子 session 實作。
- **Codex CLI**：正式審查與輔助，直到使用者說 Neon 可用（D450）。
- **Codex（使用者轉貼）**：Blender、感知、後端整合等歸屬不變，目前沒有派工。

## 4. 子 session

| name | id | 狀態（寫入時） | 處置 |
|---|---|---|---|
| `tracker-n5-cloud` | local_5f459675-e0b6-4e18-bbfb-d633280603f6 | 完成一輪（PR #878），跑 Codex CLI 審查 | 新協調者傳訊請它改向新協調者回報 |
| `tracker-n3-prereg` | local_1cc9b520-20af-4c2d-91e9-21168ba2bf93 | 進行中：#879 審查＋#880 τ_show 掃描 | 同上；τ 掃描 push／PR 前先問 |
| `tracker-n3-reid` | local_10f56427-c20a-46da-8670-decd7e6dffa0 | 進行中：#882 N3-L 實作與重播（D473） | 同上；push／PR 前先問 |
| `progress-867-871` | local_2cc76435-2398-49d4-ad61-ed9b397a624a | 完成（#872） | 可封存，封存前問使用者 |

傳訊範本（新協調者用 `SendMessage`，`to` 填上面的 id）：

```text
協調者已交接給新的協調對話（交接文件 docs/agents/COORDINATOR_HANDOFF_20261201.md，issue #881）。之後的報告、ApiGuard 拒絕與需要裁定的事項請改向本對話回報。你目前的任務範圍不變；push／開 PR 前先問，遇 ApiGuard 拒絕先停（D470）。
```

## 5. 待使用者決定

1. #877 合併（`cedd1455` CI 綠之後）。
2. #878（N5）與 #879（N3）合併（Codex CLI 審查＋協調者 Opus 裁定之後）。
3. 本交接 PR 合併。
4. 書面報告 N1／N3 小節何時補（D465 先不補，等 N3 系列結果）。
5. 已合併分支刪除（§2.4 清單）。

協調者自己決定、不必問使用者：τ_show 掃描（#880，D472）與 N3-L（#882，D473）的預登確認都已做完；之後新預登照同樣方式由協調者確認。

## 6. 交接訊息（貼給新協調對話）

```text
你是 Amidst Q1–Q5 第一版 demo 的新協調者。全程用繁體中文回覆（D255）。

先讀：
1. docs/agents/COORDINATOR_HANDOFF_20261201.md（本交接，issue #881）
2. #93 本文與留言 D465–D473（下一個決策號 D474）
3. CLAUDE.md「Codex through the codex CLI」（D446）；D450 仍有效，審查用 Codex CLI

現況：
- main @ 98e08cd7；8785 pin a4888754，跑在終端機面板分頁「8785 demo」，不要停它；舊協調對話 local_bdb97e8d-7342-4596-8003-4dd2abeb1cb0 不要封存。
- 付費累計約 53.43 USD，上限 90（D359）。
- 開啟中的 PR：#871（海報 fig12，NEEDS_CHANGES，使用者自己的對話修）、#877（#875 盤點，Codex 審查 NEEDS_CHANGES 已修 cedd1455，等 CI 綠）、#878（N5 Draft，總判定部分）、#879（N3 Draft，對 B1 部分、對 N1 有改善證據）。
- 進行中子 session：tracker-n5-cloud（#878 審查）、tracker-n3-prereg（#879 審查＋#880 τ_show 掃描）、tracker-n3-reid（#882 N3-L 實作與重播）。先傳訊請它們改向你回報。

接手後先做：
1. 傳訊三個子 session 改向你回報。
2. #877 在 cedd1455 的 CI 綠後請使用者同意合併；低優先項目（PermissionError、非 UTF-8 解碼、更多測試）記為 #875 後續限制。
3. 等 #878、#879 的審查結果，Opus 裁定後請使用者同意合併。
4. 等 #880 τ 掃描與 #882 N3-L 的結果（兩者 push／PR 前先問使用者）。
5. PROGRESS 補列 #874–#882 與交接 PR #883（D91-4）。

規則：改完先給使用者看、同意才 push／開 PR／回填 issue；合併要使用者在對話明確同意；demo_pin.py approve 使用者親自執行；給使用者的 gh 指令加 GH_PAGER=cat；子 session 遇 ApiGuard 拒絕必須停下等你（D470）。

待使用者決定：#877／#878／#879 與本交接 PR 的合併；書面報告 N1／N3 小節何時補；已合併分支刪除。
```
