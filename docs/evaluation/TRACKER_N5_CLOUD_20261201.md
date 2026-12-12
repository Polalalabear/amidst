# N5 雲端看圖模型兩兩比對（2026-12-01，追蹤架構步驟 8a，D465）

- Issue [#873](https://github.com/Polalalabear/amidst/issues/873)（上游 [#845](https://github.com/Polalalabear/amidst/issues/845)）。前兩輪：[N6／N5](TRACKER_N6_N5_20261130.md)（D459）、[N1](TRACKER_N1_20261130.md)（D461）；設計背景：[追蹤架構](../specs/TRACKING_ARCHITECTURE.md) §7。
- 狀態：**§0–§8 是預先登記**（#873 本文逐字收錄，協調者 Opus 確認 D466），附註 1–2 在付費呼叫之前寫入；結果在 §10 之後，不回頭改 §0–§8。
- 全部是**探索性**：同一批 28 段合成影像、沒有多重比較校正、E3 GT 是重建檔（`gt_pinned_to_e8_r1: false`）。身分一律 `UNCONFIRMED`；實體可通行是 `UNKNOWN`。不動 demo（只新增 `scripts/evaluation/`、`tests/evaluation/`、`docs/evaluation/`）。

## 0. 為什麼做、和前兩輪的關係

- N6／N5（#858，D459）：N5 只用分數模擬回答者，沒有呼叫模型；ECE 0.107、兩個候選都不是目標時 60.1% 回 `HIGH`。判定「部分通過，未構成改善證據」，並要求之後的追蹤預登納入盲區誤鎖秒與「錯人＋盲區誤鎖」合計。
- N1（#862 `f392a8ec`，D461）：錯人、盲區誤鎖、合計都低於 Baseline，但跟對率 42.20%（Baseline 75.34%），改善來自不顯示。
- 本次問：**雲端看圖模型看兩張裁切，能不能可靠地說「是不是同一人」**；若能，把它當一次性的似然比套在 N1 的顯示上，能不能把「不顯示」換回正確顯示，而不增加盲區誤鎖。

## 1. 問題形式（固定，不依結果改）

- 模型：`gpt-6.1-terra`（D237 預設），Chat Completions、`response_format: json_object`、`max_completion_tokens` 500（**D468 改為 1500，見附註 3**）、`detail: high`、JPEG 品質 92；傳輸與 ApiGuard 沿用 E8b 的 `e8b_vispatrol.openai_post`（`ApiGuard.run`，transport 錯誤重試 1 次）。不設 temperature（沿用 E8b）。
- 一次呼叫 = 一張合成圖：左右兩格，各 160×320 灰底，裁切（偵測框四捨五入夾在 320×180 內，同 N6 §4）等比 BICUBIC 縮放放進 150×310；兩格中間 20 px 間隔，合成圖 340×320。**只有兩張裁切，不給場景上下文、位置、時間、鏡頭名稱或目標文字描述**。
- 系統提示（定稿）：

  > You compare two person crops from fixed surveillance cameras in a synthetic 3D scene. The crops are low resolution and upscaled. Several people may wear similar red clothes. Decide whether the LEFT crop and the RIGHT crop show the same person, using any visible detail (build, clothing parts, bags, accessories, hair, trousers, shoes). If the crops do not allow a judgement, answer CANNOT_TELL. Identity is UNCONFIRMED. Reply with a JSON object only: {"answer": "SAME" | "DIFFERENT" | "CANNOT_TELL", "confidence": <number from 0 to 1: the probability that your answer is correct; use 0.5 for CANNOT_TELL>}.

  使用者訊息只有一行 `LEFT = crop 1, RIGHT = crop 2.` 加圖。
- **每一對問兩次**：參考圖在左、候選在右；再交換左右。
- 解析：JSON 的 `answer` 在三個值之一 → 有效（`confidence` 缺或不在 [0,1] 時記 `null`，該次只用於分類不用於 ECE）；其他 → `INVALID`；HTTP 錯誤（重試後）或 `finish_reason != stop` → `ERROR`。
- 單次的同一人機率 `p_same`：`SAME` c → max(c, 0.5)；`DIFFERENT` c → 1 − max(c, 0.5)；`CANNOT_TELL` → 0.5；`confidence` 缺 → `SAME` 0.75、`DIFFERENT` 0.25。一對的 `p_same` = 兩次有效回答的平均（只有一次有效就用那次；都無效 → 無答案）。

## 2. 樣本（全部不讀 GT 決定）

**輸入**：E8 凍結包 `local/evidence/e8-pack-20261128/pack`（`MANIFEST.sha256` `e55638ad…83be`）的 `part2/ticks`（凍結偵測與候選）與 `b1_frozen`；影格只用 N6 驗收過的三個來源（E3 重產 14 段 `e3-frames-rebuilt-20261130/`、E3-C1／C2 `e8-vega-pack-20261129/pack/frames/`、E6 12 段 `e6-formal-20261127/pixels/`），沿用 `tracker_n6_frames.frame_path`。N1 主組逐 tick 輸出與信念紀錄由 `tracker_n1.py --entry arms` 決定性重產（本機已重跑：`arms_report.json` SHA-256 `a8c8dfbc…52bb`，等於 `entry_b.json` 記錄值）。

**參考圖**：與 N6 §5 相同（`reference_of`：凍結 Baseline 第一個 `ACQUIRE` 當下或之後第一個有框的顯示框）。E6-S04、S07 沒有參考圖 → 不問，該段 N1+V 等於 N1。

**評估對 E（主樣本）**：N1 主組、目標已取得、`tick % 5 == 0`（1 Hz）的時點；候選 = 該時點 N1 信念中目標指派機率 `p_T(j) ≥ 0.02` 的觀測，依 `p_T` 取前 3；每個觀測的代表框 = 成員框中框高最大者。代表框高 < 20 px 的不問（記 `TOO_SMALL`，在代理中 LR = 1）。

- 已用不讀 GT 的計數確認（不含任何回答或標籤）：1 Hz 時點 1,357（顯示 601、不顯示 756；314 個沒有候選）；候選對 **1,484**，框高 ≥ 20 px 的 **1,395**（框高中位數 55.7 px，p10 22.2、p90 88.5）。

**校準對 K（自監督，不用 GT；沿用 N6 §6 的定義）**：只取 `tick % 25 == 0`（每 5 秒）、兩框都是 `red`、框高都 ≥ 20 px：

- 同一人：P1（同 tick、不同鏡頭、地面點 ≤ 0.5 m 且互為最近的跨鏡框）。
- 不同人：N1（同 tick、同鏡頭、IoU < 0.1）。
- 每段每型最多 12 對，超過時用 seed 845 的固定亂數抽；總數上限 600。左右順序：P1 依鏡頭名排序在前者放左，N1 依框左緣；同樣問兩次（交換）。
- 純度只在評分端描述（N6：P1 98.2%、N1 92.8%），不回頭改。

## 3. 校準方法

1. **模型自報信心（raw）**：用於 §5 的 ECE 與 `HIGH` 準確率，不做任何擬合。
2. **自監督似然比（給代理用）**：把一對的 `p_same` 分成 5 類：`DIFF_HIGH`（≤ 0.20）、`DIFF_LOW`（0.20, 0.45）、`CT`［0.45, 0.55］、`SAME_LOW`（0.55, 0.80）、`SAME_HIGH`（≥ 0.80）。**留一家族**：某案例用其他 15 個家族的校準對 K，LR_k = [(n_same,k + 0.5)/(N_same + 2.5)] ÷ [(n_diff,k + 0.5)/(N_diff + 2.5)]，夾在 [1/20, 20]。無答案或 `TOO_SMALL` → LR = 1。
3. **不使用 GT 擬合任何參數**；GT 只在評分端標記框（T／A／B／C／NONE，沿用 `tracker_n6_eval.label_of`）與逐 tick 分類（`e3_scoring.classify`）。

## 4. 顯示覆寫代理（N1+V，不是 N3）

只在 1 Hz 時點改顯示，不回饋到 N1 的信念（開迴路）：p′_T(j) = p_T(j)·LR_j ／ Z，Z = p_T(miss) + Σ_j p_T(j)·LR_j（沒問的觀測 LR = 1）。最大者 p′ ≥ 0.5（N1 的 `τ_show`）→ 顯示該觀測（鏡頭依 N1 規則：前一個顯示鏡頭仍在成員中就保留，否則框高最大者；`lost_ticks` 0）；否則不顯示（`lost_ticks` ≥ 1、`box` null）。零延遲（記錄實際 API 延遲，只描述）。

**評分集合**：所有 28 段的 `tick % 5 == 0` 時點（含取得前），每 tick 計 1.0 s。各組在同一集合上計算：

| 組 | 內容 | 入判定 |
| --- | --- | --- |
| Baseline | 凍結 Baseline 在評分集合上的值 | 基準 |
| N1 | N1 主組在評分集合上的值 | 對照 |
| **N1+V** | 自監督 LR | **主組** |
| N1+V-raw | LR = p_same ÷ (1 − p_same)，夾 [1/20, 20] | 敏感度，描述 |
| N1+oracle | 同一批問題、同樣的 TOO_SMALL，T → LR 20、非 T → 1/20（讀 GT） | 參照上限，描述 |

## 5. 判準（定稿；門檻用精確分子分母）

**A. 可用率**：有效回答 ÷ 實際呼叫 ≥ **0.95**（E 與 K 合計；`ERROR`、`INVALID` 都算失敗）。另報 p50／p95 API 延遲、作答率（非 `CANNOT_TELL` 比例）。

**B. 鑑別（E 的評估對，候選標籤 T 對 A、T 對 B，用一對的 `p_same`）**：AUC(T 對 A) ≥ **0.80** 且 AUC(T 對 B) ≥ **0.80**（與 N6 同）。附 16 家族 cluster bootstrap 95% 區間（描述）。

**C. 信心可用（E，每次回答各算一題，正確 = `SAME` 且候選為 T，或 `DIFFERENT` 且候選非 T）**：

1. ECE（`SAME`／`DIFFERENT` 回答，信心分 5 桶 [0.5,0.6)…[0.9,1.0]，題數加權 |準確率 − 平均信心|）≤ **0.10**；
2. 信心 ≥ 0.9 的回答準確率 ≥ **0.85**；
3. 候選非 T 時回 `SAME` 且信心 ≥ 0.9 的比例 ≤ **0.10**（N6 的過度自信問題）；
4. 作答率 ≥ **0.30**（全部回 `CANNOT_TELL` 不算可用）。

任一條件分母 < 20 → 該條件 `UNDETERMINED`。四條都過＝信心可用。

**D. 順序**：交換左右後回答類別（SAME／DIFFERENT／CANNOT_TELL）一致的比例 ≥ **0.90**；另報「左＝參考時回 SAME」與「右＝參考時回 SAME」的比例差（描述）。

**E. 顯示覆寫代理（N1+V 對 Baseline，在評分集合上；條件同 N1 §7.3，含 D459 的兩條）**：

| # | 條件 |
| --- | --- |
| C1 | 錯人秒 ≤ 0.80 × Baseline |
| C2 | 同色混淆秒 < Baseline |
| C3 | 跟對率 ≥ Baseline − 2.0 個百分點 |
| C4 | **盲區誤鎖秒 ≤ Baseline**（D459） |
| C5 | **錯人秒＋盲區誤鎖秒 ≤ Baseline**（D459） |

代理判定：C1–C5 全過＝通過；C1–C3 全過但 C4／C5 有不過，或 C4–C5 全過但 C1–C3 有不過＝部分；其餘＝未過。另報 N1+V 對 N1 的跟對率差與（錯人＋盲區誤鎖）差，附 16 家族 bootstrap 95% 區間（seed 660、2000 次，描述）。

**總判定**：通過 = A、B、C、D、E 全過；部分 = A 過且 B、C、E 至少一項過；未過 = 其餘。措辭照 D459：區間含 0 的改善寫「未構成改善證據」。

## 6. 呼叫次數與費用（dry-run 前的估計）

- 呼叫：E 1,395 對 × 2 ＋ K ≤ 600 對 × 2 ＋ 技術檢查 ≤ 5（只在 K 上、驗證傳輸與解析，不入結果）= **≤ 3,995 次**。
- 每次：圖 340×320 → high detail 1 tile（255 tokens）＋文字約 320 → 估計 prompt ≈ 575；輸出上限 500。價格表 `configs/agent_eval/wp5_price_table_v1.json`（terra 1／5 USD 每百萬 token）。
- 最壞（輸出全滿）≈ 0.003075 USD／次 → **≈ 12.3 USD**；典型（輸出約 90，E8b 中位數 87）≈ 0.001 USD／次 → **≈ 4 USD**。
- 本組 ApiGuard 上限 `max_usd_total` **13.00**（**D468 改為 30.00，見附註 3**）（獨立帳本 `local/evidence/tracker-n5-cloud-<date>/ledger/`），每次 ≤ 0.01 USD、每分鐘 ≤ 60 次。
- 累計（D413 方法）：48.22（`RECONCILIATION_20261127.json`）＋之後新帳本列 0.48（E8b 0.4495 等）≈ **48.70**；加最壞 12.3 → **≈ 61.0 ≤ 90**，不需逐次詢問。實跑前程式再算一次，超過 90 就停。

## 7. 停止與紀律

- 前 20 次有效＋無效中 ≥ 8 次 `ERROR`／`INVALID` → 停，只修解析或傳輸，整組重跑記為 r1b（同 E8b）。ApiGuard 拒絕 → 停並回報。
- 提示詞、合成圖格式、門檻、樣本規則、LR 分類、代理規則在實跑後**不改**；發現程式錯誤（不是成效不佳）只能加附註、標時間、說明重算了什麼，原結果保留。
- 回答逐筆快取（以 case／tick／框／順序為鍵，含合成圖 SHA-256），評分可重跑不重問。推論端（選樣本、呼叫、算 LR、寫 N1+V 列）不開任何 GT 檔；評分端另一支程式。
- 程式只放 `scripts/evaluation/`、`tests/evaluation/`、`docs/evaluation/`；不改 `src/`、前端、8785。身分 `UNCONFIRMED`。

## 8. 預先聲明的限制

- 28 段同一 three.js 渲染器、同一組角色模型；框很小（320×180 影格、框高中位數約 56 px），結果不能外推到真實影像。
- 參考圖只有一張（Baseline 取得時的框），且取得錯誤會傳下去。
- 代理是開迴路、零延遲、只改 1 Hz 時點的顯示；**不是 N3**（沒有信念回饋、沒有晚到回溯）。只能說明「答案若接進來，方向上有沒有希望」。
- （D467，2026-12-01 加入；在正式呼叫之前、看到任何評估對 E 的模型回答之前寫入。當時已看過的模型回答只有附註 3 技術檢查的 5 個，都是校準對 K。）1 Hz 開迴路代理即使答案完美，C3 也到不了 Baseline − 2 pt（N1+oracle 跟對率 65.9%，見附註 2），所以**總判定上限是「部分」**；oracle 只當描述性參照，C3 留給 N3 回答。
- 樣本來自 N1 的同一批 28 段；N1 參數已在同一批上看過結果（但本次不改 N1）。
- 自監督校準對與評估對分布不同（同 tick 跨鏡／同鏡 vs. 跨時間的參考對候選）。
- D340 接入條件：本次是評估端的兩兩外觀探針，不是產品 Agent 決策；**刻意不附場景上下文**（位置由 N1 提供，避免重複計入），每次請求的來源（case、tick、鏡頭、偵測代號、影格 SHA-256、裁切框）記在本機紀錄。只送合成 RGB 裁切，不送 GT、渲染軌跡、visibility、depth 或劇本。

## 附註（付費呼叫之前）

### 附註 1（2026-12-01，D466 協調者確認時的補充，算進預登）

1. §5-C1 ECE：`SAME`／`DIFFERENT` 的信心若 < 0.5，計入 [0.5, 0.6) 桶並以 0.5 計（與 §1 的 `max(c, 0.5)` 一致）；另報這類回答的數量。
2. 帳本：實跑前程式重算累計；實際花費（USD、呼叫次數、ERROR／INVALID 數）貼回 #873；超過本組上限 13 USD 或累計 90 USD 即停。

### 附註 2（2026-12-01，實作與 mock 管線檢查之後、付費呼叫之前）

- **實作細節**：代表框的「框高」依 §2 用四捨五入並夾邊界後的裁切列數（同 N6 §4）→ E 為 **1,403** 對（§2 預估的 1,395 是用原始框高算的），不問的 81 對；查詢時點 1,332（§2 的 1,357 多出的 25 個是目標追蹤不在當 tick 指派清單、`p_miss` 為 null 的時點，這些時點沒有可用的指派機率，代理也不改）。K 為 **389** 對（P1 217、N1 172；上限 600 沒有用到）。§4 代理中，同分時取 N1 信念的觀測順序在前者。
- **dry-run**（`PRECHECK.json`）：最多 3,589 次；估計 prompt 487 tokens（圖 1 tile 255＋文字）；最壞 10.72 USD、典型 3.36 USD；累計 48.22＋新列 0.48＝48.70，最壞後 59.42 ≤ 90。
- **管線檢查**（決定性假回答 `mock_reader`，評分端讀 GT，只檢查流程，沒有任何真實回答）：發現 **N1+oracle（§4 參照上限）在 1 Hz 評分集合上的跟對率 65.9%，低於 Baseline 75.7% − 2 pt**（錯人 70 s、盲區誤鎖 26 s、合計 96 s；Baseline 127／115／242 s，N1 96／38／134 s，皆 1 Hz 每 tick 1.0 s）。也就是在 §4 的代理規則下，**C3 即使答案完美也達不到，代理最多「部分」，總判定最多「部分」**。已回報協調者（#873 留言 7286322630）；依 D466「其餘照草稿」維持預登不改，oracle 只作描述性參照，不因看過它而調整任何規則。
- 實作 commit `7da97ee7`（付費呼叫之前）。

### 附註 3（2026-12-01，技術檢查之後、正式呼叫之前；D467、D468）

- **技術檢查**（§6 的「≤ 5 次」，`local/evidence/tracker-n5-cloud-20261201/tech/`，獨立帳本，不入結果）：5 次中 4 次 `VALID`、1 次 `ERROR FINISH_length`；`gpt-6.1-terra` 的推理 token 160–500（輸出上限 500 用完）；實際 prompt 303 tokens；API 7.6–17.9 s；花費 0.0101 USD。
- **D467**：維持預登照跑，代理規則與判準不改；§8 加入「總判定上限是部分」那一條（標明寫入時點）。
- **D468**：`max_completion_tokens` 500 → **1500**，本組 ApiGuard 上限 13 → **30 USD**。只依傳輸行為調整，沒有看任何評估對的回答或 GT；提示、樣本、判準都不改。不採 `reasoning_effort: low`（會改變模型行為，與 E8b 不可比）。最壞每次 0.0078 USD → 3,589 次最壞約 28 USD；累計最壞約 77 ≤ 90。超過組上限 30 或累計 90 即停。

### 附註 4（2026-12-01，正式呼叫期間；D470）

- 正式執行 r1 用 4 個 worker，2026-11-30T18:11:41Z 在第 1,218 個成功呼叫之後，ApiGuard 以 `RATE_LIMIT`（每分鐘上限 60）拒絕一次。依 §7 停下並回報。拒絕前 1,218 個回答都是 `VALID`，花費 1.5812 USD。
- D470（協調者確認）：改用 2 個 worker，從快取接續（已回答的不重問）；之後若 ApiGuard 再拒絕，一律停下等協調者回覆。接續之後沒有再遭拒。
- 提示、樣本、判準、LR 分類、代理規則都沒有改；接續只改並行數。

## 10. 執行紀錄（r1）

- 回答快取（LOCAL）：`local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl`，3,584 行，SHA-256 `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3`；`pairs.json` `f8efd93e…b048`；`apply.json` `cec1a3b1…f247`。帳本：`r1/ledger/usage.jsonl`（3,584 筆 `OK`、1 筆 `DENIED RATE_LIMIT`）。
- 呼叫：3,584 次，等於預期（E 1,403 對 × 2 ＋ K 389 對 × 2）。`VALID` 3,584、`ERROR` 0、`INVALID` 0；前 20 次檢查 0 個問題。
- 花費：**4.7074 USD**（ApiGuard 估計值加總）；技術檢查另計 0.0101 USD。累計 48.7097 ＋ 4.7074 ≈ **53.42 USD**，不到 90。
- 用量：prompt 中位數 303 tokens、completion 中位數 173 tokens；API 延遲 p50 6.7 s、p95 15.3 s。
- 決定性：`apply` 與評分各跑兩次，`apply.json`、`arms/` 所有檔案、`eval.json`（`edfea64c…e37b`）逐位元組相同。
- 評分輸出：[`report/tracker/data/n5/eval.json`](../../report/tracker/data/n5/eval.json)。四道關卡都通過：G0a 包檔 2,872 個、G0b Baseline 重現 28 段、G0c Baseline 合計（跟對率 75.34%）、G0d F4 重建 16 段相同。GT 來源：E3 16 段是重建檔，E6 12 段是原檔。

## 11. 結果（對照 §5 判準）

### A. 可用率：**過**

有效回答 3,584 ÷ 3,584 = 1.000，門檻 ≥ 0.95。作答率（不是 `CANNOT_TELL` 的比例）是 0.831。

### B. 鑑別：**過**

E 的評估對，用每一對的 `p_same`；標籤由評分端給：T 859、A 239、B 226、C 1、NONE 78。

| 比較 | AUC | 16 家族 bootstrap 95% |
| --- | --- | --- |
| T 對 A | **0.919** | [0.832, 0.966] |
| T 對 B | **0.938** | [0.891, 0.988] |
| T 對 C（只有 1 對，描述） | 1.000 | — |

平均 `p_same`：T 0.706、A 0.211、B 0.225、NONE 0.378。

### C. 信心可用：**過（四條都過）**

| 條件 | 值 | 門檻 |
| --- | --- | --- |
| C1 ECE | **0.016** | ≤ 0.10 |
| C2 信心 ≥ 0.9 的準確率 | **96.4%**（812／842） | ≥ 0.85 |
| C3 候選不是 T 卻回 `SAME` 且信心 ≥ 0.9 | **0.18%**（2／1,088） | ≤ 0.10 |
| C4 作答率 | **0.846** | ≥ 0.30 |

- 信心 < 0.5 的回答（依附註 1 以 0.5 計）有 0 個。
- 把 NONE 候選拿掉，結論相同：ECE 0.019、高信心準確率 96.4%。
- 與 N6 的模擬回答者（ECE 0.107；兩個都不是目標時 60.1% 回 `HIGH`）相比，模型自報的信心明顯比較準，也沒有 N6 那種過度自信。
- 但模型會漏認：候選是 T 的 1,718 次回答中，226 次回 `DIFFERENT`（13.2%）、266 次回 `CANNOT_TELL`。

### D. 順序：**未過**

交換左右後，回答類別一致的只有 1,373／1,792 = **0.766**（門檻 ≥ 0.90）；E 是 0.763、K 是 0.776。在 E 上，參考圖在左時回 `SAME` 的比例是 49.3%，在右時是 45.4%。兩次平均能抵掉一部分順序效應，但單次回答不穩定。

### E. 顯示覆寫代理（N1+V 對 Baseline）：**部分**

評分集合：1 Hz 時點，每 tick 計 1.0 s，共 1,099 個可見 tick。

| 組 | 跟對率 | 錯人 s | 同色 s | 盲區誤鎖 s | 錯人＋盲區誤鎖 s | 遺失 s |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | 75.71% | 127 | 40 | 115 | 242 | 140 |
| N1 | 42.49% | 96 | 29 | 38 | 134 | 536 |
| **N1+V**（主組） | **58.23%** | **108** | **27** | **48** | **156** | 351 |
| N1+V-raw（敏感度） | 52.87% | 83 | 17 | 38 | 121 | 435 |
| N1+oracle（oracle 參照結果，讀 GT；見附註 5） | 65.88% | 70 | 16 | 26 | 96 | 305 |

N1+V 對 Baseline 逐條：

| # | 條件 | N1+V | 結果 |
| --- | --- | --- | --- |
| C1 | 錯人 ≤ 0.80 × 127 = 101.6 | 108 | **不過** |
| C2 | 同色 < 40 | 27 | 過 |
| C3 | 跟對率 ≥ 73.71% | 58.23% | **不過**（§8；附註 5 限定此上限的範圍） |
| C4 | 盲區誤鎖 ≤ 115（D459） | 48 | 過 |
| C5 | 錯人＋盲區誤鎖 ≤ 242（D459） | 156 | 過 |

C4、C5 都過，C1、C3 沒過，所以代理判定為**部分**。

16 家族 bootstrap（seed 660，2,000 次，描述）：

| 差值 | 點估計 | 95% 區間 | 解讀 |
| --- | --- | --- | --- |
| N1+V − N1 跟對率 | **+15.7 pt** | [+11.7, +23.2] | 不含 0 |
| N1+V − N1 錯人＋盲區誤鎖 | +22 s | [−27, +74] | 含 0 |
| N1+V − Baseline 跟對率 | −17.5 pt | [−23.6, −11.2] | 比 Baseline 差，不含 0 |
| N1+V − Baseline 錯人＋盲區誤鎖 | −86 s | [−211, +11] | 含 0，**未構成改善證據** |

### 補充描述（不入判定）

- **把「不顯示」換回正確顯示**：
  - N1+V 比 N1 多出 173 個正確 tick（640 對 467），遺失少了 185 s。
  - 但錯人多了 12 s，盲區誤鎖多了 10 s。
  - 錯人增加最多的是 E6-S03：錯人 0 → 10、盲區誤鎖 0 → 4。E3-B5 則是錯人 19 → 8。
- **自監督 LR 和評估對分布不一致**（`lr_check_description`）：

  | 類別 | K 上校準的 LR | E 上的實際比值 |
  | --- | --- | --- |
  | `SAME_LOW` | 13.8 | 4.2 |
  | `CT` | 2.13 | 0.92 |
  | `DIFF_LOW` | 1.00 | 0.67 |

  K 的同一人對（跨鏡）有 49／217 落在 `CT`，所以 `CT` 和 `SAME_LOW` 在 K 上被推得偏向「同一人」。這可以解釋為什麼 N1+V 的錯人比 raw 版（83 s）多。這正是 §8 預先聲明的那條限制，結果不回頭改。
- **K 純度**（評分端）：P1 98.0%（200／204）、N1 97.0%（160／165）。
- **N1+oracle（oracle 參照結果）** 在 C1、C2、C4、C5 都過，只差 C3（65.9%）。這是「依代表框標籤套固定 LR」這一條已驗證代理規則的結果，不是任何合法 LR 的上限（見附註 5）。

## 12. 總判定與解讀

**總判定：部分**（A 過；B、C 過；D 未過；E 部分）。照 §8 的預先聲明，這次的上限本來就是「部分」。

- **模型本身**：看兩張低解析度裁切，能相當可靠地分辨「是不是同一人」。AUC 0.92／0.94；自報信心校準良好（ECE 0.016）；幾乎沒有高信心誤認（0.18%）。但交換左右的一致性只有 77%，而且對真的同一人有 13% 回 `DIFFERENT`。
- **接到 N1 的顯示上（開迴路代理）**：跟對率比 N1 回升 15.7 pt，區間不含 0，是這次唯一不含 0 的改善。可是錯人＋盲區誤鎖比 N1 多 22 s（區間含 0），跟對率仍比 Baseline 低 17.5 pt。對 Baseline 的錯人＋盲區誤鎖少 86 s，但區間含 0，**未構成改善證據**。
- 差異主要來自自監督 LR 的分布偏移；用模型自報的 raw LR 時，錯人反而較少。這是描述性觀察，不改主組。
- 身分一律 `UNCONFIRMED`；全部是探索性結果，只限同一批 28 段合成影像，不能外推到真實影像。

## 13. 下一步建議（N3 不在本次範圍）

1. **N3 用這份快取**：`answers.jsonl`（SHA-256 `b863bc9b…16c3`）以 case／tick／框／順序為鍵，可以直接重用，不必重問。N3 的預登要預先決定三件事：
   - 似然比回饋到信念（閉迴路）的方式；
   - 延遲模型（p50 6.7 s、p95 15.3 s）；
   - LR 來源：自監督 K，或模型 raw 信心。這次 K 的 `CT`／`SAME_LOW` 偏移已知，建議在預登時就二選一，或改用和評估對同分布的校準對，例如同鏡跨時間的對。
2. **順序效應**：維持「每對問兩次取平均」。單次回答不能當作獨立證據。
3. **在本次驗證的代理規則下，C3 達不到**：這裡說的是 1 Hz、開迴路、只改顯示、零延遲的代理規則。在這條規則下，oracle 參照結果是 65.9%（修正後 65.70%）；修正後 Codex 在評分端枚舉合法 LR 的極值，可達 761／1,099＝69.24%，仍低於 73.71%（附註 5）。其他規則（例如閉迴路的 N3）能不能過 C3，本次沒有驗證。

### 附註 5（2026-12-01，PR #878 Codex 審查 8 點修正之後；協調者裁定、使用者同意；不新增付費呼叫）

依 §7：原結果（§10–§13、`report/tracker/data/n5/eval.json`）**全部保留**。修正後的重算用同一份回答快取（`answers.jsonl` `b863bc9b…16c3`，不重問），寫在 LOCAL `local/evidence/tracker-n5-cloud-20261201/r1-rescore/`（`apply.json` 第一輪 `dad64803…b4d8`，第二輪 `bcae07b0…7221`）與 [`report/tracker/data/n5/rescore_review878/eval.json`](../../report/tracker/data/n5/rescore_review878/eval.json)（第一輪 `e990c990…d802`，第二輪 `0af284f7…baa9`）。兩次重跑逐位元組相同。

**所有判定不變**：A 過、B 過、C 可用、D 未過、E 部分（C1、C3 不過；C2、C4、C5 過）、總判定**部分**。N1+V-raw 仍是部分，N1+oracle 仍只差 C3。

| # | 修正 | 數字有變的地方（原 → 重算） |
| --- | --- | --- |
| 高 1 | 停止條件涵蓋每次送出與重試：選好裁切之後、每次嘗試之前都檢查 `stop`；已送出的請求可以收尾 | 不影響已有回答（r1 只有一次拒絕，之後沒有再送） |
| 高 2 | 執行時 guard 上限 = min(組上限 30, 90 − 執行前累計) | 不影響 r1（48.71 + 30 < 90） |
| 高 3 | 代理保留**代理自己上一次實際顯示的鏡頭**（原本讀的是前一筆原始 N1 的 `active_cam`） | N1+V：跟對率 58.23% → **57.69%**、錯人 108 → **114 s**、錯人＋盲區誤鎖 156 → **162 s**、正確 tick 640 → 634；N1+V-raw：52.87% → 52.23%、錯人 83 → 90 s、合計 121 → 128 s；N1+oracle：65.88% → **65.70%**、錯人 70 → 72 s、合計 96 → 98 s。C1 仍不過（114 > 101.6），C5 仍過（162 ≤ 242） |
| 高 3 連帶 | bootstrap（描述） | N1+V − N1 跟對率 +15.7 pt [+11.7, +23.2] → **+15.2 pt [+11.3, +21.7]**（仍不含 0）；N1+V − N1 錯人＋盲區誤鎖 +22 s [−27, +74] → +28 s [−27, +88]；N1+V − Baseline 跟對率 −17.5 pt [−23.6, −11.2] → −18.0 pt [−24.8, −11.7]；N1+V − Baseline 錯人＋盲區誤鎖 −86 s [−211, +11] → **−80 s [−208, +22]**（仍含 0，**未構成改善證據**） |
| 中 4 | B 的 bootstrap 重抽全部 16 家族（原本只重抽有該類對的 14 家族）；門檻用未四捨五入的 AUC 判定 | T 對 A 區間 [0.8320, 0.9662] → [0.8365, 0.9673]；T 對 B [0.8911, 0.9876] → [0.8914, 0.9877]；點估計不變（0.919／0.938） |
| 中 5 | 盲區誤鎖明細改用 1 Hz（每 tick 1.0 s，連續段跨 5 tick） | 明細秒數和主表一致：N1+V 9.6 → 48 s、N1 7.6 → 38 s、N1+oracle 5.2 → 26 s；`origin` 比例也變了，例如 N1+V 的 AFTER_GAP 33% → 56%、FROM_WRONG 65% → 38%。主表與 C4、C5 本來就用 1 Hz，不變 |
| 中 6 | LR 分桶用四捨五入到 9 位小數（避免 1 − 0.55 落入 `DIFF_LOW`） | r1 沒有任何對因此換桶 |
| 中 7 | 快取鍵加上 reader 與框指紋 `pair_fp`；A 依帳本計入每次實際收費的嘗試 | A：實際收費 3,584 次、拒絕 1 次、帳本 4.7074 USD；可用率仍是 1.000 |
| 中 8 | 65.88% 改稱「oracle 參照結果」；上限結論只限已驗證的代理規則 | §8 D467 那一條與附註 2 說的「上限」，指的是「依代表框標籤套固定 LR」這條規則。Codex 枚舉合法 LR 的極值：第一輪用舊鏡頭規則得到 68.97%；第二輪用修正後的鏡頭規則（保留代理自己上次顯示的鏡頭）得到 **761／1,099＝69.24%**，仍低於 73.71%。這兩個數字都是 Codex 唯讀審查時算的，沒有在本 PR 重現。結論只限本次驗證的代理規則 |

§11 的表格與 §12 的解讀維持原數字；以本附註的重算值為準時，結論的文字不變。

**第二輪修正（2026-12-01，Codex 重審之後；協調者 Opus 第二輪裁定）**：只改工程面，不重問、不改任何判定。

| # | 修正 |
| --- | --- |
| 高 1 | `guard.run` 的 `fn` 裡、`post` 之前再檢查一次 `stop`。如果某個 worker 已取得額度，另一個 worker 遭拒並設了 `stop`，前者就不送出；ApiGuard 把這次記為 ERROR，以估計值計費。補並行回歸測試 |
| 高 2 | 上限用未取位數的累計計算：`current_usd_exact`，再往下取整到 1e-6 USD。CLI 改經 `openai_guard` 建立 guard，補 CLI 接線測試 |
| 中 7a | 沒有 `pair_fp` 的舊格式回答，在 `ask` 和 `apply` 共用同一個圖片雜湊驗證，不符就不採用。評分端沿用 `apply.json` 的 `legacy_rejected`。r1 的 3,584 筆全部驗證相符（`legacy_rejected: []`） |
| 中 7b | `ask` 和 `apply` 一律要求明確指定 `--reader`；`apply` 缺答案時以狀態碼 4 結束。`apply` 也要帶 `--evidence` 才能驗證舊回答，指令是 `apply --reader openai --evidence <local/evidence> --out <run> --pack <pack> --n1-arms <dir>` |
| 中 7c | A 的分母只用該 reader 的帳本：OpenAI 回答的帳本每列都必須是本探針的 caller 與模型，mock 回答不能有收費列；帳本比回答少就拒絕 |
| 中 4、中 5 | 補回歸測試：16 家族重抽、未四捨五入的 0.79996 判不過、1 Hz 連續段與 `origin` |
| 中 8 | 見上表與 §13 第 3 點 |

驗證：56 個 arm 檔與第一輪重算逐位元組相同；`apply.json` 另有程式雜湊與 `legacy_rejected` 兩處差異。重算的 `eval.json` 只有兩個程式雜湊和 `apply_sha256` 不同，其他每個數字、區間和判定都相同。

**第三輪修正（2026-12-01，Codex 第三輪重審之後；協調者 Opus 第三輪裁定）**：同樣只改工程面，不重問、不改判定，也不改 `src/`。

| # | 修正 |
| --- | --- |
| 高 1＋本輪新增 | 第二輪在 callback 內檢查 `stop`，這有兩個問題：競態沒關乾淨；被取消的嘗試會被 ApiGuard 記成一筆 ERROR，以估計值計費。這次拿掉 callback 內的檢查，改用 `SendGate`：在 `guard.run` 之前，用同一把鎖檢查停止旗標並登記 in_flight；被拒的一方也在同一把鎖內設停止旗標。語意是 **stop 設下後不再有新的送出；已登記的請求可以收尾**。「不再有新送出」的定義：stop 設下後，不再有工作完成登記。登記在 `guard.run` 之前，和 `stop.set` 共用同一把鎖。登記早於 stop 的工作視為在途，可以走完 `guard.run` 和 post；這類工作最多 workers 個，guard 仍會逐筆檢查（放行的就在額度內，拒絕的照樣拒絕），所以不會超支，也符合 D470「被拒後不再發新的」。被取消的嘗試不進 guard，所以沒有帳本列、也沒有費用。補了五個測試：設 stop 後 0 筆新送出且沒有帳本列；已登記的請求可以收尾；遭拒會設 gate；多執行緒下 `set()` 返回後沒有任何 `begin()` 成功；設 stop 後登記數（`registered`）不再增加，在途工作走完才歸 0 |
| 中 7a | 拒絕清單只套用在沒有 `pair_fp` 的紀錄，新格式紀錄不受影響。`apply` 只要檔案裡有任何舊格式紀錄（不限最後採用的那筆），就要求 `--evidence` 驗證圖片。評分端遇到舊版 `apply.json`（沒有 `reader`／`legacy_rejected`）時，明確報錯 `APPLY_RECEIPT_OUTDATED`。補混合格式與舊收據的測試 |
| 中 7c | 評分端只讀 guard 實際寫入的 `ledger/usage.jsonl`，補測試 |
| 低 | 上面「驗證」一行改為 56 個 arm 檔的說法。CLI 說明的上限改為「min(30 USD 組上限（D468）, 90 − 執行前累計)」 |

嚴重度：高 1 與高 2 都是**低風險修正**。高 1 被放行的呼叫本來就在 guard 額度內，不會超支，問題只是違反「被拒就停」。高 2 最多超出約 0.00005 USD。兩者都不影響 r1 的任何數字或判定（r1 首次執行在 `RATE_LIMIT` 拒絕後停下；依 D470 接續後又完成 2,366 筆，之後沒有再遭拒。累計 48.71 + 30 < 90）。

第三輪驗證：
- 56 個 arm 檔與第二輪逐位元組相同。
- `apply.json` 只有程式雜湊不同，`legacy_rejected: []`、`answers_without_pair_fp` 3,584、`missing_answers` 0。
- 重算的 `eval.json` 只有兩個程式雜湊和 `apply_sha256` 不同。
- 兩次重跑逐位元組相同。
- 第三輪版本：`apply.json` `b4503fe5…a44a`、`rescore_review878/eval.json` `5a133d38…a38f`。
- 依協調者對第 1、2 點的裁定，補了 `SendGate` 的 docstring（語意、在途 ≤ workers）和 `registered` 計數，行為不變。重算後只有程式雜湊和 `apply_sha256` 變動，56 個 arm 檔逐位元組相同。最新版：`apply.json` `2c80c973…2c62`、`rescore_review878/eval.json` `2c78058e…7f94`。

**已知限制（Codex 第四輪標為低風險；依收斂規則不再修）**：
1. 多執行緒測試沒有強制交錯在 `begin()` 的檢查與登記之間。如果之後有人把這兩步拆開，這個測試可能抓不到回歸。現行實作兩步共用同一把鎖。
2. 「拒絕後沒有再送」只限 r1 的首次執行。帳本記的是完成時間，不能單獨證明拒絕當下的送出順序。
3. 高 2 的約 0.00005 USD 是舊版取整造成的邊界，前輪已修，r1 沒有碰到。

以上都不影響 r1 結果，也不會超支。

**第四輪修正（2026-12-01，協調者 Opus 最終一輪裁定）**：Codex 第四輪找到一個問題：第二輪寫出的 `apply.json` 已有 `reader` 和 `legacy_rejected` 欄位，所以能通過新版評分器的檢查。評分器用現行規則重新載入回答，卻沿用收據裡的 LR 與 arm；遇到混合格式快取時，兩邊會選到不同的回答，造成靜默的不一致。修法：`apply.json` 加 `receipt_version`（目前是 3），評分器只接受目前版本，其餘一律回 `APPLY_RECEIPT_OUTDATED`；補了測試。重算後 56 個 arm 檔逐位元組相同。`apply.json` 只有程式雜湊和 `receipt_version` 兩處不同；`eval.json` 只有兩個程式雜湊和 `apply_sha256` 不同，數字與判定不變。最新版：`apply.json` `c1e180df…1927`、`rescore_review878/eval.json` `8358b581…821d`。

## 14. 實際產出 / Actual output

- Model / effort: Claude Opus 5.5 / medium（回答者：OpenAI `gpt-6.1-terra`，經 ApiGuard）
- PR / commits: 見 PR 本文；審查修正見附註 5
- Files changed: `scripts/evaluation/tracker_n5_cloud.py`, `scripts/evaluation/tracker_n5_cloud_eval.py`, `tests/evaluation/test_tracker_n5_cloud.py`, `docs/evaluation/TRACKER_N5_CLOUD_20261201.md`, `report/tracker/data/n5/eval.json`
- Commands run and results:
  - `tracker_n5_cloud.py ask --reader openai`：先用 4 個 worker，遭 RATE_LIMIT 拒絕後依 D470 改 2 個接續 → 3,584 VALID／0 ERROR／0 INVALID，4.7074 USD
  - `apply` → N1+V 改了 247 個 tick，N1+V-raw 改了 176 個
  - `tracker_n5_cloud_eval.py` → overall PARTIAL
  - 兩次重跑逐位元組相同
  - focused tests（N5、N1、N6）107 passed；`git diff --check` 乾淨
- Artifacts（LOCAL）: `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3`; `r1/apply.json` `cec1a3b19b20e260ef3efadb729993a8e18edb9d01d074727863bdb14bbbf247`; `r1/pairs.json` `f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048`; 回答快取要重問才能重產（需付費）；`apply`／`eval` 可以從快取決定性重產
- Verified:
  - G0a–G0d 四道關卡
  - 呼叫數等於預期
  - 帳本加總
  - `apply`／`eval` 決定性重跑
  - 推論端不讀 GT（測試 `test_inference_side_imports_no_scoring_or_ground_truth`）
- Not verified:
  - 真實影像
  - 閉迴路（N3）
  - 延遲的影響
  - 多重比較校正
- Deviations, UNKNOWN items and follow-ups: 附註 2–4（E 1,403 對、D468 的輸出上限與組上限、D470 的 2 個 worker 接續）；N3 預登時要決定 LR 來源（§13）
