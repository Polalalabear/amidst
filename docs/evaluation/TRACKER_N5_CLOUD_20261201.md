# N5 雲端看圖模型兩兩比對（2026-12-01，追蹤架構步驟 8a，D465）

- Issue [#873](https://github.com/Polalalabear/amidst/issues/873)（上游 [#845](https://github.com/Polalalabear/amidst/issues/845)）。前兩輪：[N6／N5](TRACKER_N6_N5_20261130.md)（D459）、[N1](TRACKER_N1_20261130.md)（D461）；設計背景：[追蹤架構](../specs/TRACKING_ARCHITECTURE.md) §7。
- 狀態：**§0–§8 是預先登記**（#873 本文逐字收錄，協調者 Opus 確認 D466），附註 1–2 在付費呼叫之前寫入；結果在 §10 之後，不回頭改 §0–§8。
- 全部是**探索性**：同一批 28 段合成影像、沒有多重比較校正、E3 GT 是重建檔（`gt_pinned_to_e8_r1: false`）。身分一律 `UNCONFIRMED`；實體可通行是 `UNKNOWN`。不動 demo（只新增 `scripts/evaluation/`、`tests/evaluation/`、`docs/evaluation/`）。

## 0. 為什麼做、和前兩輪的關係

- N6／N5（#858，D459）：N5 只用分數模擬回答者，沒有呼叫模型；ECE 0.107、兩個候選都不是目標時 60.1% 回 `HIGH`。判定「部分通過，未構成改善證據」，並要求之後的追蹤預登納入盲區誤鎖秒與「錯人＋盲區誤鎖」合計。
- N1（#862 `f392a8ec`，D461）：錯人、盲區誤鎖、合計都低於 B1，但跟對率 42.20%（B1 75.34%），改善來自不顯示。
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

**參考圖**：與 N6 §5 相同（`reference_of`：凍結 B1 第一個 `ACQUIRE` 當下或之後第一個有框的顯示框）。E6-S04、S07 沒有參考圖 → 不問，該段 N1+V 等於 N1。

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
| B1 | 凍結 B1 在評分集合上的值 | 基準 |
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

**E. 顯示覆寫代理（N1+V 對 B1，在評分集合上；條件同 N1 §7.3，含 D459 的兩條）**：

| # | 條件 |
| --- | --- |
| C1 | 錯人秒 ≤ 0.80 × B1 |
| C2 | 同色混淆秒 < B1 |
| C3 | 跟對率 ≥ B1 − 2.0 個百分點 |
| C4 | **盲區誤鎖秒 ≤ B1**（D459） |
| C5 | **錯人秒＋盲區誤鎖秒 ≤ B1**（D459） |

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
- 參考圖只有一張（B1 取得時的框），且取得錯誤會傳下去。
- 代理是開迴路、零延遲、只改 1 Hz 時點的顯示；**不是 N3**（沒有信念回饋、沒有晚到回溯）。只能說明「答案若接進來，方向上有沒有希望」。
- （D467，2026-12-01 加入；在正式呼叫之前、看到任何評估對 E 的模型回答之前寫入。當時已看過的模型回答只有附註 3 技術檢查的 5 個，都是校準對 K。）1 Hz 開迴路代理即使答案完美，C3 也到不了 B1 − 2 pt（N1+oracle 跟對率 65.9%，見附註 2），所以**總判定上限是「部分」**；oracle 只當描述性參照，C3 留給 N3 回答。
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
- **管線檢查**（決定性假回答 `mock_reader`，評分端讀 GT，只檢查流程，沒有任何真實回答）：發現 **N1+oracle（§4 參照上限）在 1 Hz 評分集合上的跟對率 65.9%，低於 B1 75.7% − 2 pt**（錯人 70 s、盲區誤鎖 26 s、合計 96 s；B1 127／115／242 s，N1 96／38／134 s，皆 1 Hz 每 tick 1.0 s）。也就是在 §4 的代理規則下，**C3 即使答案完美也達不到，代理最多「部分」，總判定最多「部分」**。已回報協調者（#873 留言 7286322630）；依 D466「其餘照草稿」維持預登不改，oracle 只作描述性參照，不因看過它而調整任何規則。
- 實作 commit `7da97ee7`（付費呼叫之前）。

### 附註 3（2026-12-01，技術檢查之後、正式呼叫之前；D467、D468）

- **技術檢查**（§6 的「≤ 5 次」，`local/evidence/tracker-n5-cloud-20261201/tech/`，獨立帳本，不入結果）：5 次中 4 次 `VALID`、1 次 `ERROR FINISH_length`；`gpt-6.1-terra` 的推理 token 160–500（輸出上限 500 用完）；實際 prompt 303 tokens；API 7.6–17.9 s；花費 0.0101 USD。
- **D467**：維持預登照跑，代理規則與判準不改；§8 加入「總判定上限是部分」那一條（標明寫入時點）。
- **D468**：`max_completion_tokens` 500 → **1500**，本組 ApiGuard 上限 13 → **30 USD**。只依傳輸行為調整，沒有看任何評估對的回答或 GT；提示、樣本、判準都不改。不採 `reasoning_effort: low`（會改變模型行為，與 E8b 不可比）。最壞每次 0.0078 USD → 3,589 次最壞約 28 USD；累計最壞約 77 ≤ 90。超過組上限 30 或累計 90 即停。
