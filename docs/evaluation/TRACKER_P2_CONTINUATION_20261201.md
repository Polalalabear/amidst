# P2 確認延續：答案在之後幾個 tick 沿觀測軌跡保留部分 LR（預先登記，2026-12-01）

- Issue [#886](https://github.com/Polalalabear/amidst/issues/886)（上游 [#845](https://github.com/Polalalabear/amidst/issues/845)；基礎 N3 [#876](https://github.com/Polalalabear/amidst/issues/876)／PR #879，main 檔案雜湊見 §9；動機：[失聯分解](TRACKER_LOST_DECOMP_MULTICAM_20261201.md)，PR #885）。決策 D476（先做 P2）、D482（開工，先預登）。
- **狀態：預先登記定稿（協調者 D484 確認，2026-12-01；確認留言：[#886](https://github.com/Polalalabear/amidst/issues/886#issuecomment-7307152086)）。** §1–§10 逐字進文件，之後只能加附註並標時間。實作等協調者通知有寫入名額；開工後第一個 commit 只放本定稿預登。
- 全部是**探索性**分析：同一批 28 段，沒有多重比較校正，E3 GT 是重建檔（`gt_pinned_to_e8_r1: false`）。**0 USD**：不呼叫任何 API、不渲染、不做模型推論。身分一律 `UNCONFIRMED`，實體可通行 `UNKNOWN`。
- 不動目前的 demo：只新增 `scripts/evaluation/`、`tests/evaluation/`、`docs/evaluation/` 的檔案；不改 `src/`、前端與 8785；**不改 `tracker_n1.py`、`tracker_n3.py`**（N1、N3 凍結，見 §9 雜湊閘門）。

## 0. 撰寫時點與已看過的資料（誠實聲明）

撰寫時間 2026-12-01（協調者交付 brief 之後）。撰寫者**看過**：N3 完整結果文件（`TRACKER_N3_20261201.md` §9，含 oracle 與 oracle-full 的全部數字）、PR #885 的失聯分解（`BETWEEN_QUESTIONS` 153.2 s 等）、`tracker_n1.py`、`tracker_n3.py`、`tracker_n3_eval.py` 與 N3 測試的程式碼。**沒有**：跑任何 P2 變體、試算任何延續參數、看任何逐 tick 輸出列、看觀測軌跡的位移分布或連結率。所有 P2 參數（§2）都是由 N1 既有常數或物理先驗**事先固定**，不是由任何結果挑出。敏感度格點（§3）只作描述，不得取代主組（§2.4）。

## 1. 問題與假設

**現象**：oracle-full（完美答案、0 延遲、無遮罩）失聯 243.2 s 中 153.2 s（63.0%）落在兩次發問之間（`BETWEEN_QUESTIONS`）。原因在 N3 設計：答案的 LR 只乘在證據 tick 的 r_Tj（N3 預登 §1.1、§6）；下一 tick 的指派只靠運動預測與顏色，目標附近有同色的人時，p_T 掉到 0.5 以下。全部改正最多約 +14.1 個百分點（1 pt ≈ 10.9 s）。

**假設 H-P2**：被答案確認（或否定）的那個人，在之後幾個 tick 可以由**觀測本身的逐 tick 連結**認出（同一個人在 0.2 s 內地面位置只動很少，比 N1 的運動模型位置不確定度 σ_m = 0.6 m 容易分辨）。把答案沿這條連結延續（逐 tick 衰減、有上限），能讓 `BETWEEN_QUESTIONS` 的失聯變少，同時不增加錯人與盲區誤鎖。

**反方風險（預先寫明）**：延續會把錯誤也延續；連結在兩個同色的人交錯時可能換人（swap）；答案在信念裡已經讓目標位置收斂到被確認的觀測，再乘一次有「證據重複計算」的疑慮（追蹤架構 §4、§6 的警告）。§2.3 與 §4.2 把這兩件事變成可量的守門與有害判準。

## 2. 設計（定死）

### 2.1 主方案與理由

**主方案 A：沿觀測軌跡延續（observation-lineage carry）。** 每個被答案回答的觀測（不論 LR 大於或小於 1）從證據 tick t_e 起開一條「軌跡」：在之後每個 tick u = t_e+1…t_e+k，只用觀測本身的地面點與顏色，找到前一刻那個觀測的唯一後繼觀測，把縮小過的 LR 乘在「目標 → 該後繼觀測」這條邊上。連結只用觀測（`merge_observations` 的輸出：地面點、顏色），不用任何追蹤器的信念，也不讀 GT。

**為什麼是 A，不是「在追蹤上加外觀狀態」（方案 B）：**

1. 失敗發生在「附近同色的人」：N1 對這種情況只剩運動的地面位置（σ_m = 0.6 m 是保守的量測噪音），沒有第二種區分來源。A 引進的新資訊是「逐 tick 觀測連結」（0.2 s 的位移遠小於 σ_m 假設），這是真正的新資訊；不是把同一個 LR 重算。
2. B（在追蹤上存外觀向量或顏色直方圖，之後每 tick 比對）需要 N6 外觀特徵或新的外觀模型，N6 已顯示外觀分不開 A、B 與 T（N3 §1.1 來源引用 N6／N5 的結論）；B 是另一個外觀實驗，不是「確認延續」，而且需要新的校準，不在本預登。B 列為 P2 失敗後的下一個候選（§10）。
3. A 完全由觀測與已到達答案決定（無狀態：在每個 tick 重新由 `obs_at` 與 `arrived` 算出），回溯重播時自動一致，不需要擴充 N3 的快照（§5.2）。

**重複計算的處理**：延續的 LR 是「連結可靠度 × 答案」的縮小版，不是整份證據再乘一次。縮小規則是 N3 已用的回火（power）：LR_carry = clip(LR₀, 1/c, c) ^ w(d)，w(d) = ρ^d。c = 5（比新答案的夾值 20 小）使延續永遠比新答案弱；ρ 使它隨時間降到 1。這是**有效權重的設定值，不是貝氏推導的嚴格後驗**；§4.2 的有害判準與 §6 的反例測試就是用來量與擋它的過度自信。

### 2.2 參數（定死，不依任何結果改）

| 名稱 | 值 | 來源與理由（先驗，非調參） |
| --- | --- | --- |
| `k_ticks` | 10（2 s） | 發問間隔 5 tick 的兩倍：一次發問漏掉（`TOO_SMALL`、不在前 3、p < 0.02）時，仍覆蓋到下一次，之後歸零 |
| `rho_per_tick` ρ | 0.9 | 每 tick 連結約 10% 風險；w(1)=0.90、w(5)=0.59、w(10)=0.35 |
| `lr_cap` c | 5（夾 [1/5, 5]） | 延續的證據是二手（連結不確定、可能重複計算），上限低於新答案的 20 |
| `link_gate_m` g | 1.5 m | 沿用 N1 的 `merge_m`（同一人的最大地面距離）；比行走位移（0.28 m／tick）寬很多，分辨交給比值規則 |
| `link_margin_ratio` | 2.0 | 後繼候選必須是唯一明確最近者：第二近距離 ≥ 2 × 最近距離（比值檢定） |
| `carry_negative` | true | 負向答案（LR < 1）同樣延續（「那個人不是目標」）；對稱 |
| 套用位置 | 只乘在 r_Tj（目標那一列），再經 N3 的 `alpha`（= 1）回火 | 同 N3 §1.1 |

N1 參數、N3 參數（`N3_PARAMS`：α = 1、1 Hz、p ≥ 0.02 取前 3、`min_crop_rows` 20、W = 150）、`τ_show` 0.5、`lost_after` 15 **全部凍結不改**。

### 2.3 延續的觀測（關聯條件）與中止條件

軌跡頭 = 前一 tick 的觀測 a（起點：證據 tick 被問的那個觀測，以 `members_key` 對上）。tick u 的後繼 c 必須**同時**滿足：

1. **同色**：c 與 a 的 `color` 相同（顏色不同永不連結）；
2. **在門內**：d(c, a) ≤ g（地面距離，`xy`）；
3. **唯一最近**：在 tick u 所有同色觀測中，c 是離 a 最近者，且第二近的同色觀測距離 ≥ `link_margin_ratio` × d(c, a)（只有一個候選時視為唯一）；
4. **互為最近**：在 tick u−1 所有同色觀測中，a 也是離 c 最近者（防止兩條軌跡擠向同一個後繼）。

**軌跡中止**（之後的 tick 不再延續，不重啟）：

| # | 條件 | 記錄原因碼 |
| --- | --- | --- |
| S1 | 年齡超過 k（u > t_e + k） | `AGE` |
| S2 | 後繼不存在或不滿足 1–4 任一條（含觀測消失一個 tick：離開可見區、進入盲區、偵測漏框、顏色改變）；**不跳過缺口** | `NO_LINK`／`AMBIGUOUS`／`NOT_MUTUAL`／`COLOR`／`GATE` |
| S3 | 後繼在 tick u 有新到達的答案：新答案取代延續（由新答案開新軌跡） | `FRESH_ANSWER` |
| S4 | 兩條軌跡落在同一個後繼：只保留 t_e 較新者（證據越新越優先） | `SUPERSEDED` |
| S5 | 觀測合併或拆開使後繼不唯一（同鏡頭重複框、跨鏡頭拆開）：由條件 3、4 自然判為 `AMBIGUOUS`，不特別處理 | 同 S2 |

說明：「盲區」與「追蹤分裂」都由 S2 處理：延續不跨越任何一個沒有觀測的 tick，所以不能讓答案跨過盲區把目標「搬」到重新出現的人身上（D459 的盲區誤鎖不會因此得到額外證據）。

### 2.4 參數選擇方式

**主組 = 固定先驗（§2.2）**，不從任何結果挑選。§3 的敏感度格點全部是描述，**不得**取代主組、不得以「格點中表現最好」改寫判定。留一家族選參（沿用 #880）原列為可選的描述組，已裁定不做（§10 裁定 4）；預設不做。

## 3. 組別（全部 0 USD，只用 oracle 答案離線重播）

答案來源：**oracle**（評分端用 GT 標記每個問題的代表框：目標 → LR 20，否則 1/20；與 N3 `OracleSource` 逐行相同，不改）。不呼叫任何 API，不使用 N5 回答內容。

| 組 | 內容 | 角色 |
| --- | --- | --- |
| Baseline、N1 | 凍結 Baseline；N1 主組（決定性重產） | 參照 |
| **N3-oracle** | N3 oracle：1 Hz、前 3、答案依 N5 快取的**可得性與實測延遲**遮罩（見 §10 裁定 1） | 基準 A（有遮罩有延遲） |
| **N3-oracle-full** | N3 oracle-full：不遮罩、延遲 0 | 基準 B（上限基準） |
| **P2-oracle** | 基準 A ＋ P2 主方案 | **主比較 2** |
| **P2-oracle-full** | 基準 B ＋ P2 主方案 | **主比較 1（決策用）** |
| CEIL-every-tick | oracle-full，**每個 tick** 都發問（`query_stride_ticks` = 1，前 3，0 延遲，無遮罩），不用 P2 | 天花板（描述） |
| 敏感度（只在 oracle-full 線，描述） | `P2-pos`（只延續正向）、`P2-k5`（k=5）、`P2-k25`（k=25、ρ=0.95）、`P2-k50`（k=50、ρ=0.97）、`P2-nodecay`（k=10、ρ=1.0） | 描述 |

- N3-oracle 與 N3-oracle-full 必須在本程式重產，且與已發布的 N3 結果逐段相同（§5 G2）。
- CEIL 只做 oracle-full 線：快取只覆蓋 `tick % 5 == 0`，沒有「每 tick 遮罩」可言。CEIL 不入判定，用來算「P2 追回了天花板差距的多少」：R = Δfollow(P2-oracle-full) ÷ Δfollow(CEIL − 基準 B)。
- 每組內含兩次重播（決定性檢查）。組別在評分前就固定，**不依結果增減**。

## 4. 判準（定稿；精確分子分母、逐 tick 評分、28 段全部）

評分定義與 N3 §4 相同（`e3_scoring.classify`；錯人秒含錯鏡；同色混淆秒；盲區誤鎖秒 `false_lock_s`；跟對率以可見 tick 加權）。基準 B 的已知值：跟對率 75.72%、錯人 21.4 s、同色混淆 4.6 s、盲區誤鎖 17.2 s、錯人＋盲區誤鎖 38.6 s、失聯 243.2 s、決策點 80/116。基準 A：53.85%、72.0 s、21.4 s、55.4 s、127.4 s、431.0 s、55/116。

### 4.1 每個 P2 組對 Baseline（C1–C5，照 N3 預登）

C1 錯人秒 ≤ 0.80 × Baseline（≤ 104.2 s）、C2 同色混淆 < 44.8 s、C3 跟對率 ≥ 73.34%、C4 盲區誤鎖 ≤ 117.2 s、C5 錯人＋盲區誤鎖 ≤ 247.4 s；判定「有效／部分／無效」同 N3 §4.1。機械套用，兩線都報。

### 4.2 P2 對基準的主判定（逐線；以「P2 組 − 對應基準」計）

設 Δfollow（pt）、Δcorrect_s（新增跟對秒）、Δwrong_s、Δfl_s（盲區誤鎖秒）、ΔE_s = Δwrong_s + Δfl_s、ΔBQ_s（`BETWEEN_QUESTIONS` 失聯秒，用 PR #885 的分解規則，同固定順序）。區間一律是 16 家族 cluster bootstrap 95%（seed 660、2000 次，沿用 `cluster_bootstrap`）。**每項都報告點估計與區間兩端；錯人、盲區誤鎖與兩者合計各自報上界。**

**有害 HARMFUL**（任何一條成立）：

- H1：ΔE_s 的 95% 區間**下界 > 0**（錯人＋盲區誤鎖增加有統計支持）；
- H2：Δwrong_s 的區間下界 > 0，或 Δfl_s 的區間下界 > 0（各自單獨看；D459：不能用錯人減少抵銷盲區誤鎖增加）；
- H3：基準通過的 C1–C5 中，P2 組有任何一條變成不通過（基準 B 五條全過，所以 P2-oracle-full 必須仍是五條全過）；
- H4：「延續錯誤」監測（§6.3）：延續把正向 LR（> 1）乘在非目標觀測上的 tick 數，超過延續把正向 LR 乘在目標觀測上的 tick 數的 10%（連結換人率超過 10%）。

**有效 EFFECTIVE**（沒有 HARMFUL，**且**以下全部成立；只對基準 B 線（P2-oracle-full）下此結論）：

- E1：Δfollow 點估計 > 0 且區間下界 > 0；
- E2：Δfollow 點估計 ≥ +2.0 個百分點（約 21.8 s；最大可能 +14.1 pt 的 14%，排除微小但「顯著」的差）；
- E3：交換比（沿用 N3 D2）：Δcorrect_s ≥ 2 × max(ΔE_s, 0)，且 Δcorrect_s > 0；
- E4：ΔE_s 的 95% 區間**上界** ≤ 0.5 × Δcorrect_s（連最壞情形，多出的錯誤也不超過新增跟對的一半）；
- E5：機制歸因：ΔBQ_s < 0，且 −ΔBQ_s ≥ 0.5 × Δcorrect_s（改善主要來自 `BETWEEN_QUESTIONS`，否則寫「改善不能歸因於延續」）。

**同方向 SAME_DIRECTION**：沒有 HARMFUL、Δfollow 點估計 > 0，但 E1–E5 不是全過。

**失敗 NO_GAIN**：沒有 HARMFUL，Δfollow 點估計 ≤ 0（P2 沒有提高上限）。

**有害與失敗的措辭**（預先固定）：HARMFUL →「P2 對基準有害：延續把錯誤也延續（列出 H1–H4 哪條成立）」；NO_GAIN →「P2 沒有提高基準上限」。兩者都**不**據此調任何參數重跑；改設計要另立預登（§10：方案 B）。

P2-oracle 線（基準 A）用同一套 HARMFUL／SAME_DIRECTION／NO_GAIN 判定，但**不下 EFFECTIVE**（延遲與遮罩使延續的作用受限，只描述，並報告「在 W、k 之下延續能不能越過延遲」）。

### 4.3 決策規則（交給協調者，不是自動）

- P2-oracle-full 為 EFFECTIVE 且 P2-oracle 不是 HARMFUL → 值得另立預登，用 N5 快取真實答案跑（本預登**不**做）。
- P2-oracle-full 為 SAME_DIRECTION → 報告差距，協調者裁定是否換方案 B。
- 任何一線 HARMFUL，或 P2-oracle-full 為 NO_GAIN → P2 結案為「無效／有害」，不進真實答案。

### 4.4 描述（不入判定）

- 每組：失聯、錯鏡、決策點正確數／116、逐段與逐家族、盲區誤鎖組成（鎖到誰、怎麼開始）、`BETWEEN_QUESTIONS` 與其他失聯原因秒數（PR #885 分解）。
- 對 N1：D1、D2（照 N3 §4.2，同一函式）。
- **顯示翻轉表**（評分端）：P2 組與其基準逐 tick 比較，顯示類別 × GT 類別的轉移矩陣（失聯→跟對、失聯→錯人、跟對→錯人等），看改善與傷害各從哪裡來。
- **逐 tick 延續診斷**（推論端，不含 GT）：軌跡數、延續乘上的次數（正／負）、各中止原因計數、軌跡長度分布。
- CEIL 的追回比例 R；敏感度組的同一批指標。
- 表面效度：Δfollow 的 95% 區間下界與上界一併列出，不只寫點估計。

## 5. 推論端與評分端（GT 隔離）

### 5.1 隔離

- 推論端：新檔 `scripts/evaluation/tracker_p2.py`（`gt_read: false`），**只匯入** `tracker_n1`、`tracker_n3`、`tracker_n6_appearance`（N3 已有的同一批）與標準函式庫。AST 測試套用 N3 的禁匯入清單（`tracker_stage0`、`tracker_n6_eval`、`tracker_n1_eval`、`tracker_n5_cloud`、`e3_*`、`e8_*`、`api_budget`、`openai`、`urllib`、`requests`、`http`…）與 GT 字串禁止清單（`gt-boxes`、`a-log`、`ground_truth`、`label_of`）。
- 延續規則的輸入只有：每 tick 的觀測（`merge_observations` 輸出的 `xy`、`color`、成員鍵）與已到達的答案（`members → LR`）。函式簽章不接受任何 GT 物件；§6 有反例測試。
- GT 只在評分端 `tracker_p2_eval.py`：oracle 答案由 N3 評分端的 `OracleSource`（原樣匯入，不改）產生；延續的「換人率」、顯示翻轉表用 `tracker_n6_eval.label_of`。結果標 `gt_source: rebuilt`（E3）、`gt_pinned_to_e8_r1: false`。

### 5.2 實作方式（不改 N1／N3）

`tracker_p2.py` 定義 `P2Tracker(N3Tracker)`，只覆寫 `_lr_vector(tick, obs)`：先取 N3 的新答案向量（`super()._lr_vector`），再加上延續向量（§2.3；由 `self.arrived` 與 `self.obs_at` **無狀態**重算，對同一個 (t_e, members) 結果可快取），**新答案優先，延續不覆蓋同一觀測的新答案**。`k_ticks = 0` 時延續向量恆為空，行為與 N3 逐位元相同。自己的 `replay_case`／`run_all`（因為 N3 的 `replay_case` 寫死 `N3Tracker`）；其餘（發問、回溯重播、快照、顯示）全部沿用 N3。每次延續記入日誌：`(tick, 後繼觀測成員, t_e, 年齡, LR_carry, 正或負)`；中止記入原因碼。

## 6. 關卡與反例測試（D481，必要；程式寫完後、看任何成效前全過；每個關卡對應至少一個「條件不對就失敗」的測試）

測試檔 `tests/evaluation/test_tracker_p2.py`，合成資料（沿用 N3 測試的 `frame`／`Fixed`／`crossing` 輔助），不依賴 LOCAL 資料；LOCAL 閘門寫在程式的 `--entry` 裡。

### 6.1 程式測試（pytest）

| 關卡 | 測試名稱（預定） | 預期（正例）與反例（條件不對時必須失敗／翻轉） |
| --- | --- | --- |
| G1 k=0 退化成 N3 | `test_k0_reproduces_n3_rows_beliefs_and_logs` | k=0 的 P2 與 N3 的列、信念、日誌逐位元相同（null、mock、帶延遲的 mock、同鏡頭與跨鏡頭交接場景） |
| | `test_g1_comparator_detects_an_acting_carry` | **反例**：同一場景 k=10 時，比較器必須回報有差異（證明 G1 不是空檢查） |
| G1b LR 全為 1 退化成 N1 | `test_lr_one_with_carry_reproduces_n1` | 所有 LR 強制為 1、k=10：列與信念等於 N1（1^x = 1，延續向量全是 1，不得改動任何運算） |
| 連結規則 | `test_link_requires_same_colour`、`test_link_gate`、`test_link_needs_unique_nearest_margin`、`test_link_needs_mutual_nearest` | 每條各有「滿足 → 延續乘上」與**「違反 → 無延續（且記錄原因碼）」**兩個斷言 |
| 中止 | `test_chain_ends_at_age_k_exact_boundary`、`test_chain_does_not_bridge_a_missing_tick`、`test_fresh_answer_supersedes_carry`、`test_newer_evidence_wins_on_the_same_successor` | 年齡 k 乘上、k+1 不乘（邊界）；缺一個 tick 後不再延續，**即使之後同位置又出現觀測**；新答案那一 tick 的向量等於只有新答案；較新 t_e 勝 |
| 衰減與上限 | `test_carry_is_tempered_capped_and_monotone`、`test_negative_carry_symmetric_and_pos_only_arm_drops_it` | LR_carry = clip(LR₀,1/c,c)^(ρ^d)；d 越大越接近 1；LR₀ = 20 時延續 ≤ c；負向對稱；`P2-pos` 不延續 LR < 1（反例：主組延續負向，pos 組不延續） |
| 延續過頭有界 | `test_wrong_answer_carry_is_bounded_and_overridden` | 合成：答案指錯人（LR 20 乘在非目標）→ 延續最多 k tick、強度 ≤ c；之後一個正確的新答案推翻它。**反例**：若上限或 k 被改大，斷言失敗 |
| 因果與回溯 | `test_carry_does_not_rewrite_rows_before_arrival`、`test_carry_in_replay_equals_zero_latency_belief` | 晚到答案的延續只改信念紀錄，已寫的列不變（**反例**：把答案提前到達則列改變）；亂序回溯後信念等於 0 延遲組（N3 附註 7 的同一性質，加上延續） |
| 決定性 | `test_deterministic_with_carry` | 兩次逐位元相同 |
| 參數不得事後改 | `test_params_equal_the_preregistration_block` | `P2_PARAMS` 與本文件 §2.2 的 JSON 區塊逐值相等（**反例**：改任何一值，測試失敗；測試用複製的文件文字，同 `test_settings_equal_the_preregistration`） |
| GT 隔離 | `test_inference_module_imports_nothing_banned`、`test_import_checker_flags_banned_sources`、`test_carry_is_a_function_of_observations_and_answers_only` | 真實檔案通過；**反例**：把含 `import tracker_n6_eval`、`urllib`、`label_of` 的字串餵給同一檢查函式，必須被標出；兩個 LR 相同、GT 標記不同的來源，輸出逐位元相同 |
| 0 付費 | `test_no_network_or_apiguard_import_and_ledger_unchanged` | 不匯入呼叫路徑；ApiGuard 帳本列數前後相同（**反例**：檢查函式對含 `openai` 的字串報錯） |
| oracle 與快取內容無關 | `test_oracle_arm_uses_only_cache_availability_and_latency` | 把快取每筆的 `lr`、`lr_raw`、`p_same`、`class` 全部置換，oracle 組輸出不變；**反例**：改變某筆的有效性或延遲，輸出必須改變 |
| 基準重產 | `test_baseline_gate_detects_a_changed_count` | 基準比對函式：與凍結值相同 → 通過；把任一段的一個 tick 計數加 1 → 失敗 |
| 判定函式 | `test_verdict_harmful_when_any_h_condition`、`test_verdict_effective_needs_every_condition`、`test_verdict_boundaries` | 合成計數：H1–H4 各自單獨成立 → HARMFUL；E1–E5 各自單獨不成立 → 不是 EFFECTIVE；邊界值（+2.0 pt 正好、E4 正好 0.5×）逐一斷言；P2-oracle 線永不下 EFFECTIVE |
| 換人率計算 | `test_swap_rate_counts_positive_carry_on_non_target` | 評分端函式：合成延續日誌＋標記，正確算出 H4 比例 |

### 6.2 LOCAL 閘門（`--entry`，看任何成效數字之前）

- **G0a–G0d**（評分端，同 N1／N3）：pack 雜湊、Baseline 重播逐段相同、Baseline 加總等於 E8 r1、E3 16 段等於凍結 F4 報告。
- **G2 基準重產**：N3-oracle、N3-oracle-full 在 P2 程式（k=0）下重產，與 `docs/evaluation/tracker_n3_20261201/entry_b.json`（SHA-256 `c472a723edd548a6d0337bfaa59fee518f57f45c28f734bb9961014e66edac08`）的 `oracle_reference` 逐段 tick 計數相同；跟對率必為 75.72% 與 53.85%，失聯 243.2 s 與 431.0 s。
- **G3 凍結檔案雜湊**：`tracker_n1.py`、`tracker_n3.py`、`tracker_n3_eval.py`、`tracker_n1_eval.py`、`tracker_n6_appearance.py`、`tracker_stage0.py`、`tracker_n6_eval.py` 的 SHA-256 等於 §9 記錄值。
- **G4 格式與因果**：A2–A7（`check_format`）、A10（N3 `check_causal`）、新增 **A14 延續因果**：每次延續乘上的來源答案都在該 tick 已被接受（`t_a ≤ tick` 於輸出列所在的重播）；0 失敗。
- **G5 決定性**：整批兩次逐位元相同（推論與評分各兩次）。
- **G6 A12 版**：LR 全為 1（null、mock、帶延遲 mock、N5 快取 lr=1）、k=10：28/28 段等於 N1。
- **G7 0 付費**：ApiGuard 帳本列數前後相同。

### 6.3 H4 的量法（評分端，需要 GT）

每次延續乘上的 LR（含軌跡來源 t_e、LR_carry、後繼觀測）以後繼觀測的代表框用 `label_of`：T → 「目標」，否則「非目標」。**換人率** = 正向延續落在非目標的次數 ÷ 正向延續總次數；同時報負向延續落在目標（誤壓目標）的次數。H4 用正向換人率 > 10%；負向誤壓只描述（它的後果由 H1／H2 的秒數反映）。

## 7. 停止條件（任一成立即停下，回報協調者，不自行處理）

1. G2 基準重產不相同（N3-oracle 或 N3-oracle-full 與已發布結果有任何一段不同）；
2. G1／G1b／G6 任何一個不過，或任一個**反例測試沒有失敗**（表示關卡是空的）；
3. 任何 ApiGuard 拒絕或出現付費呼叫痕跡（D470）；G7 帳本列數改變；
4. 凍結檔案雜湊不符（G3）；
5. 剩餘磁碟 < 5 GiB（開工前 ≥ 9 GiB）。

## 8. 檔案規劃

| 內容 | 位置 |
| --- | --- |
| 推論端 | `scripts/evaluation/tracker_p2.py`（`P2Tracker`、`run_all`、`--entry A12|arms|diag`） |
| 評分端 | `scripts/evaluation/tracker_p2_eval.py`（判準、判定函式、翻轉表、換人率、`BETWEEN_QUESTIONS` 分解；需 `tracker_lost_decomp`，見 §10 裁定 2） |
| 測試 | `tests/evaluation/test_tracker_p2.py` |
| 文件 | `docs/evaluation/TRACKER_P2_CONTINUATION_20261201.md`（本預登逐字為 §0–§10，結果另節） |
| 摘要數據 | `docs/evaluation/tracker_p2_continuation_20261201/`（`entry_b.json`、`arms_report.json`、`gates.json`、`diag.json`）；之後由 #888 搬到 `report/tracker/` |
| LOCAL 逐 tick 輸出 | `local/evidence/tracker-p2-20261201/arms/<arm>/<case>.{rows,log}.json`（可決定性重產；在文件內列 SHA-256） |
| 分支與 PR | `claude/feat-tracker-p2`，Draft PR base `main`；push／開 PR 前先給使用者看（經協調者）；複雜程式碼（改推論輸入）：Codex CLI 審查（D450）、Opus 裁定、使用者同意後合併 |

## 9. 凍結輸入的雜湊（2026-12-01 於 main `93ed0727` 讀取）

| 檔案 | SHA-256 |
| --- | --- |
| `scripts/evaluation/tracker_n1.py` | `9f07a26dc65540cfc8ec401fd3f6f0f3d40b41af6e76e31ece20025e5fa6165c` |
| `scripts/evaluation/tracker_n3.py` | `580171df7f0308fcf3fbb224f1fe6fddb54fec852aafbc76fe34fc53fb8bdf1c` |
| `scripts/evaluation/tracker_n3_eval.py` | `035ebd7b2f8f94451feedf29b44667b34b7fa0739e81008c1d5d2ebddf84d618` |
| `scripts/evaluation/tracker_n1_eval.py` | `70a9c569254b69f298b7615c5cef1e6126e4aa18deaea962fe41e23182add3e7` |
| `scripts/evaluation/tracker_n6_appearance.py` | `37bdf9f88fb8393ae55a652d4ab17b0ee6ffa4d15372dd4f67f4220bd5f64998` |
| `scripts/evaluation/tracker_stage0.py` | `edbd6c3487e6eaeff76fbd23707c69311be3e2e41e9fb8f8ad823cfc0536b022` |
| `scripts/evaluation/tracker_n6_eval.py` | `3d9ecc2a9a71247b8f8fcdfbde90fc6b3c2a4a78cec553eed73ed95ced736006` |
| `docs/evaluation/tracker_n3_20261201/entry_b.json` | `c472a723edd548a6d0337bfaa59fee518f57f45c28f734bb9961014e66edac08` |
| E8 pack `MANIFEST.sha256` | `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be` |

（若實作前 main 上這些檔案改變，先回報協調者，不自行改本表。）

參數區塊（`test_params_equal_the_preregistration_block` 對照）：

```json
{"k_ticks": 10, "rho_per_tick": 0.9, "lr_cap": 5.0, "link_gate_m": 1.5, "link_margin_ratio": 2.0, "carry_negative": true, "alpha": 1.0}
```

判準常數（同測試對照）：

```json
{"min_follow_gain_pt": 2.0, "trade_ratio": 2, "upper_bound_fraction_of_gain": 0.5, "mechanism_fraction": 0.5, "swap_rate_max": 0.1, "bootstrap_seed": 660, "bootstrap_n": 2000}
```

## 10. 裁定（協調者 D484，2026-12-01；原未決問題已全部裁定）

主方案 A、§2 參數、§3 組別、§4 判準、§6 測試清單都照草稿，不改。

1. **N3-oracle 線**：照 N3 的做法，只讀 N5 快取的可得性（有效性）與實測延遲，**不讀回答內容**；`test_oracle_arm_uses_only_cache_availability_and_latency` 證明置換 `lr`／`lr_raw`／`p_same`／`class` 不會改變輸出，改變有效性或延遲則會改變輸出。
2. **失聯分解**：不複製 `tracker_lost_decomp.py`；等 PR #885 合併後從 main 匯入。#885 正在重寫 `lost_reason`，但非發問 tick 那一桶（`BETWEEN_QUESTIONS`）的規則不變。**E5（`BETWEEN_QUESTIONS` 歸因）的評分等 #885 合併**；E1–E4、H1–H4 與其餘判定不依賴它，可先算。
3. **門檻**：E2 最小效果 +2.0 pt、E4 上界 ≤ 0.5 × 新增跟對秒、H4 換人率 10%，照建議值，已凍結（§9 判準常數區塊）。
4. **留一家族選參**：不做；不加 `P2-LOFO`。
5. **對稱延續為主組**（負向也延續）；`P2-pos` 為敏感度描述組。
6. **方案 B**（追蹤上的外觀狀態）不在本預登；P2 若為 NO_GAIN，另立預登。

**開工順序（協調者指示）**：先不建 clone，等通知有寫入名額。開工後第一個 commit 只放定稿預登；之後才寫程式。看任何成效數字之前，§6 的測試與 LOCAL 閘門要全部通過，這兩步之間不必再問協調者；push／開 PR 前先問協調者；0 USD，任何 ApiGuard 拒絕即停（D470）。

## 11. 預先聲明的限制

- 同一批 28 段，探索性；N3 oracle 與 oracle-full 的結果、失聯分解已被撰寫者看過（§0）；P2 參數是先驗固定值，沒有在任何 P2 輸出上試算。
- oracle 答案是完美的：換人率與誤壓率只反映「觀測連結」的錯誤，不含答案錯誤；真實答案（N5 快取）下的延續風險更高，需要另立預登。
- 延續 LR 是有效權重，不是嚴格貝氏後驗；與信念中已存在的位置證據可能重複計算（§2.1）。H1–H4 是對它的實證守門。
- 觀測連結只用地面位置與顏色：兩個同色的人貼近（< 約 0.6 m）或重疊時沒有任何延續（`AMBIGUOUS`），這類情境 P2 沒有幫助；盲區與無觀測缺口也沒有延續。
- 合成影像、離線重播、零偵測延遲；不代表即時效能；身分一律 `UNCONFIRMED`；D340：評估端探針，不是產品 Agent 決策。

## 12. 費用

**0 USD**。不新增任何付費呼叫；ApiGuard 帳本列數前後相同（G7）。真實答案（N5 快取）版本另立預登與費用裁定（N5 快取本身是已付費的回答，重播 0 USD）。

（Claude Sonnet 5.5 / high，P2 預登子 session）

<!-- RESULTS BELOW -->

---

## 附註與結果（2026-12-01，預登之後；§0–§12 逐字不變，SHA-256 `9e5f9102…b948`，由 `test_preregistration_text_before_the_results_marker_is_frozen` 檢查）

### 結論（五句；詳細在下面各節）

1. 主比較 P2-oracle-full 對 N3-oracle-full，依預登判定 **SAME_DIRECTION**（不是有效，也不是有害）：跟對率 75.72% → 77.16%，Δ +1.43 pt（95% 區間 −1.88～+6.41），E1 與 E2 沒過，C1–C5 仍全過。
2. 機制有作用，但淨效果不足：`BETWEEN_QUESTIONS` 153.2 → 125.0 s（區間 −54.2～−2.8），失聯 243.2 → 220.4 s；淨增跟對 15.6 s、錯人＋盲區誤鎖多 11.0 s（區間 −4.0～+31.2，上界超過 E4 允許的約 +7.8 s，E3、E4 沒過）；原本失聯而翻轉的 324 tick 中 277 tick 變成跟對；H1–H4 都不成立。
3. 可能的機制之一是負向延續落在真目標上（800 次中 82 次，10.3%；這個邊際計數與 204 個「跟對→失聯」tick 沒有逐 tick 對應，所以只是可能機制），正向延續換人率只有 1.4%；只延續正向（P2-pos）時，跟對與錯人＋盲區誤鎖的點估計都更高（+3.63 pt；+25.8 s，區間 −0.2～+58.2），所以「拿掉負向延續」不是乾淨的修法。
4. 天花板（每 tick 都發問）84.61%（對基準 +8.88 pt，區間 +4.72～+12.96），主組只追回約 16%；描述組 P2-nodecay +3.93 pt（+0.68～+8.13）、P2-pos +3.63 pt（+2.24～+6.32），不能取代主組。
5. 延遲線 P2-oracle 53.85% → 56.90%（+3.05 pt，區間 −0.70～+6.39）也是 SAME_DIRECTION，但 k = 10 在實測延遲下答案到達時軌跡已過期，寫列延續日誌是 0 次（H4 無法由寫列日誌估計），差異只來自回溯重播改變歷史信念。

### 附註（實作時的細節，不改預登規則）

1. **實作**：`scripts/evaluation/tracker_p2.py`（推論端 `P2Tracker(N3Tracker)`，只覆寫 `_lr_vector`、`_belief_step` 的紀錄與 `_replay` 的旗標）、`tracker_p2_eval.py`（評分端）、`tests/evaluation/test_tracker_p2.py`（審查後 52 項）。N1、N3 檔案雜湊與 §9 相同（`test_frozen_inference_files_have_the_preregistered_hashes`）。
2. **E5 的分類碼**從已合併的 #885（main `8a3116f5`）匯入 `tracker_lost_decomp.lost_reason`（`BETWEEN_QUESTIONS` 那一桶不需要發問追蹤），沒有複製；`tracker_lost_decomp.py` 的雜湊記在 `arms_report.json` 的 `code_sha256`。
3. **S4（兩條軌跡落在同一後繼，留較新者）在實作上不可能觸發**：互為最近使兩條軌跡不會共用後繼，而同一個人的新答案（S3）會先結束舊軌跡。規則保留作防禦，變異檢查中改壞它不會讓任何測試失敗（等價改動）；缺口處的連結傳遞同理（缺口處已提早中止）。其餘 21 處故意改壞的程式都有對應測試失敗。
4. **評分端標籤**：P2-oracle 線（有延遲遮罩）在 E1–E5 全過時標 `E_ALL_MET_NOT_DECIDED`（預登「不下 EFFECTIVE」的實作）；E5 在評分端算出前標 `PENDING_E5`。本次結果沒有用到這兩個標籤。
5. **P2-oracle 線的延續日誌是空的**：實測延遲（p50 約 8 s）使答案到達時，軌跡的 k = 10 tick 視窗早已過期，所以「寫出每一列」的那一次信念更新沒有套用任何延續（0 次；換人率與誤壓率的分母是 0，報表輸出 `null`，H4 無法由寫列日誌估計，不是 0%）。這條線的差異全部來自回溯重播時延續對歷史信念的作用。
6. **有收據的閘門**（逐項；沒有收據的不算「通過」）：
   - 看成效之前，LOCAL `gates.json`：G1（k=0 等於 N3，28/28 段，四個來源）、G6（LR 全為 1 等於 N1，28/28）、G5 推論兩次逐位元相同、A2–A7、A10、A14 全 0 失敗。
   - 看成效之前，LOCAL `arms_report.json`：10 組各兩次逐位元相同；G2（k=0 的 N3-oracle、N3-oracle-full 逐位元等於凍結 N3）；A2–A7、A10、A14 全 0 失敗。
   - 評分端：G0a–G0d 與 G2b（兩組 N3 oracle 的逐段 tick 計數等於已發布的 `report/tracker/data/n3/entry_b.json`，雜湊 `c472a723…`）。
   - 審查後新增的收據見「審查後修正」：log 逐段 SHA-256、評分兩次逐位元相同、ApiGuard 帳本列數。
   - **審查前沒有獨立收據**：評分步驟只跑一次（審查後補兩次）；G7 只有匯入與字串檢查，沒有帳本列數（審查後補記帳本列數）。0 USD，沒有 ApiGuard 拒絕。

### 結果（探索性；同一批 28 段，E3 GT 為重建檔 `gt_pinned_to_e8_r1: false`，沒有多重比較校正）

**判定（預登 §4.2）：主比較 P2-oracle-full 對 N3-oracle-full＝SAME_DIRECTION（同方向，不是有效，也不是有害）。** P2-oracle 對 N3-oracle 也是 SAME_DIRECTION。

| 組 | 跟對率 | 錯人 s | 同色混淆 s | 盲區誤鎖 s | 錯人＋盲區誤鎖 s | 失聯 s | `BETWEEN_QUESTIONS` s | 決策點 | 對 Baseline（C1–C5） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline | 75.34% | 130.2 | 44.8 | 117.2 | 247.4 | 138.4 | — | 62 | — |
| N1 | 42.20% | 99.6 | 26.4 | 39.0 | 138.6 | 530.4 | — | 48 | 部分（過 C1 C2 C4 C5） |
| N3-oracle（基準 A） | 53.85% | 72.0 | 21.4 | 55.4 | 127.4 | 431.0 | 289.6 | 55 | 部分（過 C1 C2 C4 C5） |
| **P2-oracle** | **56.90%** | 56.0 | 14.4 | 41.2 | 97.2 | 413.8 | 274.8 | 60 | 部分（過 C1 C2 C4 C5） |
| N3-oracle-full（基準 B） | 75.72% | 21.4 | 4.6 | 17.2 | 38.6 | 243.2 | 153.2 | 80 | 有效（C1–C5 全過） |
| **P2-oracle-full（主）** | **77.16%** | 28.6 | 5.2 | 21.0 | 49.6 | 220.4 | 125.0 | 77 | 有效（C1–C5 全過） |
| CEIL-every-tick（天花板） | 84.61% | 18.0 | 1.6 | 6.4 | 24.4 | 149.8 | —（每 tick 都是發問 tick） | 90 | 有效（C1–C5 全過） |
| 敏感度 P2-pos | 79.36% | 36.0 | 7.2 | 28.4 | 64.4 | 189.0 | 99.8 | 80 | 有效（C1–C5 全過） |
| 敏感度 P2-k5 | 77.39% | 28.8 | 5.6 | 20.0 | 48.8 | 217.6 | 123.2 | 79 | 有效 |
| 敏感度 P2-k25 | 77.30% | 28.4 | 4.6 | 19.4 | 47.8 | 219.0 | 123.4 | 79 | 有效 |
| 敏感度 P2-k50 | 77.15% | 27.6 | 4.0 | 18.6 | 46.2 | 221.4 | 125.0 | 80 | 有效 |
| 敏感度 P2-nodecay | 79.65% | 27.8 | 4.2 | 17.0 | 44.8 | 194.0 | 104.2 | 83 | 有效 |

（「錯人」含錯鏡，同 N3 §9；敏感度組只是描述，**不取代主組**。）

**P2 組對其基準的差（95% 區間：16 家族 cluster bootstrap，seed 660、2000 次）：**

| 量 | P2-oracle-full 對 N3-oracle-full（決策線） | P2-oracle 對 N3-oracle（延遲線） |
| --- | --- | --- |
| 跟對率 Δ | **+1.43 pt（−1.88 ～ +6.41）**；+15.6 s（−27.6 ～ +49.6） | +3.05 pt（−0.70 ～ +6.39）；+33.2 s（−7.8 ～ +90.8） |
| 錯人 Δ（含錯鏡） | +7.2 s（−1.6 ～ +18.2） | −16.0 s（−44.4 ～ +1.0） |
| 盲區誤鎖 Δ | +3.8 s（−3.4 ～ +14.6） | −14.2 s（−39.4 ～ +1.6） |
| **錯人＋盲區誤鎖 Δ（上界）** | **+11.0 s（−4.0 ～ +31.2）** | −30.2 s（−83.6 ～ +2.2） |
| `BETWEEN_QUESTIONS` Δ | **−28.2 s（−54.2 ～ −2.8）** | −14.8 s（−43.6 ～ +10.8） |
| 對 N1：D1／D2 | 有改善證據（+34.95 pt，+27.2 ～ +39.9） | 有改善證據（+14.70 pt，+8.7 ～ +18.9） |

**預登條件逐條（P2-oracle-full）：**

- 有害 H1：錯人＋盲區誤鎖區間下界 > 0？**否**（−4.0）。H2：錯人或盲區誤鎖各自區間下界 > 0？**否**（−1.6、−3.4）。H3：基準通過的 C1–C5 有掉的？**否**（五條全過）。H4：正向延續落在非目標的換人率 > 10%？**否**（1.36%，42／3,079）。
- 有效 E1（Δfollow 點估計 > 0 且下界 > 0）：**否**（下界 −1.88）。E2（≥ +2.0 pt）：**否**（+1.43）。E3（交換比，新增跟對 78 tick ≥ 2 × 新增錯誤 55 tick）：**否**（78 < 110）。E4（ΔE 上界 ≤ 0.5 × 新增跟對秒＝7.8 s）：**否**（上界 31.2 s）。E5（`BETWEEN_QUESTIONS` 減少 ≥ 0.5 × 新增跟對秒）：**是**（28.2 ≥ 7.8）。
- 沒有 HARMFUL、點估計 > 0、E1–E4 不成立 → **SAME_DIRECTION**。

**天花板與追回比例**：每 tick 都發問的 oracle-full（CEIL）對基準 B 是 **+8.88 pt（+4.72 ～ +12.96）**，P2 主組追回 R ≈ 1.43 ÷ 8.88 ≈ **16%**。

### 讀法（本文的解讀，不是預登判定）

1. **延續確實把「兩次發問之間」的失聯壓下來**（153.2 → 125.0 s，區間不含 0），但淨增益有限：淨增跟對 15.6 s（+1.4 pt，區間含 0）、錯人＋盲區誤鎖 +11.0 s，E3、E4 沒過。整體翻轉表（不是 `BETWEEN_QUESTIONS` 那一桶的流向）上，原本失聯而有翻轉的 324 tick 中 277 變成跟對、44 變成錯鏡、3 變成錯人；盲區誤鎖增加另有 `BLIND_OK>FALSE_LOCK` 51 tick。要描述該桶的去向，需以基準的 `BETWEEN_QUESTIONS` tick 另做交叉表。
2. **可能的機制（沒有逐 tick 證據）**：800 次負向延續中 82 次（10.3%）落在真目標上；整體翻轉表有 `CORRECT>LOST` 204 tick、`LOST>CORRECT` 277 tick。這兩個是各自的邊際計數，沒有逐 tick 對應（即使 82 次各在不同 tick、都對應當下翻轉，也只能涵蓋 204 個翻轉中的 82 個），所以本文只把負向延續的壓抑列為可能機制之一，不把它說成主因。正向延續落在非目標的比率只有 1.4%（42／3,079），這只是寫列日誌中正向延續的換人率，不衡量換人對之後信念與翻轉的影響，所以本文不據此判斷連結換人是不是原因。
3. **描述組顯示的方向**（探索性，不能取代主組，也不能據此改規則）：不衰減（P2-nodecay）+3.93 pt（+0.68 ～ +8.13）；只延續正向（P2-pos）+3.63 pt（+2.24 ～ +6.32），但錯人＋盲區誤鎖 +25.8 s（−0.2 ～ +58.2，下界貼近 0）。k = 5／25／50（k25、k50 同時改了 ρ）的跟對點估計接近（+1.4 ～ +1.7 pt），區間含 0；不衰減與只延續正向的點估計較高，只延續正向時合計錯誤的點估計也更高。這些描述組沒有做校正，不能據此選參。
4. **延遲線** P2-oracle 的錯人＋盲區誤鎖減少 30.2 s（區間上界 +2.2），跟對率 +3.05 pt（區間含 0）：延續經回溯重播改變了歷史信念，但 k = 10 在實測延遲下來不及直接作用於當下的列（附註 5）。
5. **對決策的意義**：照預登 §4.3，P2-oracle-full 不是 EFFECTIVE，所以不進入「用 N5 真實答案再跑」；是否另立預登（例如只延續正向、或延續強度與負向的設計，或方案 B）由協調者裁定。本文沒有依結果改任何參數。

### 審查後修正（Codex 一輪審查 `8904f989`＋協調者裁定，2026-12-01；推論端與重播沒有動）

審查全文與裁定：[PR #899 留言](https://github.com/Polalalabear/amidst/pull/899#issuecomment-7315497739)。以下只改評分端、測試與文件；`tracker_p2.py` 與 10 組逐 tick 輸出（`arms_report.json` 雜湊 `d42835fd…b708`）完全沒動。

1. **措辭**（裁定 1、2）：結論第 2、3、5 句與讀法第 1–4 點改成數據支持的說法（失聯去向、負向延續只是可能機制、k 的描述、「改變歷史信念」）。
2. **零分母**：換人率與誤壓率在分母為 0 時輸出 `null`（原本是 `0.0`），判定加 `h4_estimable`；延遲線與沒有正向延續紀錄的組標「H4 無法由寫列日誌估計」，不是 0%。
3. **log 完整性**：`--stage receipts` 為現有 LOCAL 的 280 個 `.log.json`（10 組，含兩個基準組）補記 SHA-256 與 carry 筆數（`log_receipts.json`，雜湊見下表）。評分入口對這 280 個檔案**全部**核對 SHA-256 與筆數，核對收據涵蓋所有組與所有段，並把已驗證 log 的正向、負向 carry 總數與 `arms_report.json` 在評分前寫下的 `carry` 總數對照（連同 log 一起被改寫的收據也會因總數不符而失敗）；被清空或改過的 log 使評分失敗。收據是事後補記，證明的是「從補記起 log 沒被改」，以及與 `arms_report.json` 的總數一致。
4. **收據**：評分入口要求 `gates.json` 存在，且必要欄位都在、都通過：四個來源（`null`、`mock`、`mock_zero_latency`、`n5_cache`）的 G1、G6、G5，每個來源的 A2–A7、A10、A14 欄位，`tracker_p2.py` 與其匯入的凍結 N1／N3 檔案的雜湊，以及 pack 雜湊；缺任何一項即失敗（不是預設通過）。評分跑兩次，結果逐位元相同（`score_run_twice_identical: true`）；ApiGuard 帳本 `usage.jsonl` 前後各 12,736 列（`unchanged: true`；沒有帳本檔或不存在時輸出 `null`，不是 `true`；這是共用帳本，其他 session 的呼叫也會改變它，本程式不匯入 ApiGuard、沒有呼叫）；報告中的路徑一律是 `local/…` 起算的相對路徑。**評分端的核對範圍**：評分端程式（`tracker_p2_eval.py`、`tracker_lost_decomp.py`）在審查後改變，所以評分入口只要求推論端（`tracker_p2.py`、`tracker_n6_appearance.py`）與凍結檔案（N1、N3、評分輔助檔）的雜湊與 `arms_report.json` 相同；評分端兩個檔案**沒有**與 arms 當時的雜湊比對（arms 當時的雜湊記在 `arms_run_eval_code_sha256`，評分當時的在 `code_sha256`）。輸出欄位因此改名為 `arms_report_passed_and_inference_side_code_equal` 並附 `scoring_side_files_not_compared_with_arms_report`。arms 階段的 10 組輸出只由推論端、凍結檔與 `OracleSource` 決定；評分端檔案中的 `arm_table`／`build_source` 在 arms 階段決定了各組怎麼跑，這部分靠 `arms_report.json` 記錄的各組設定（`p2`、`questions`）與逐段雜湊，而不是靠評分端雜湊。
5. **判定用未捨入值**：判定函式用未四捨五入的區間與點估計，報表才捨入到 6 位；E2 為 1.9999996 pt 時不判 EFFECTIVE（測試走完整的 `difference()`→`verdict_p2()`，在 `difference()` 內先捨入就會失敗）。**H4 用未捨入的分子、分母**（`Fraction`），不再用四捨五入後的比率判定：10.00001%（100,000／999,999）判 H4 成立，剛好 10% 不成立。
6. **新增反例測試**：E1 下界恰為 0 時不是 EFFECTIVE；合計錯誤下界為正、各分項下界都不為正時 H1 單獨觸發 HARMFUL；H4 的 10% 邊界；oracle 測試拆成內容置換（連 `class` 一起換）、兩個 order 都無效、`p_same=None`、只改延遲四種；S3 跨 tick 反例（新答 LR 為 1，或 P2-pos 收到新負向答案，舊軌跡不得再出現）；log 收據（含基準組、收據與 log 一起被改）、gates 收據（缺欄位、缺來源、缺雜湊都失敗）、帳本與路徑的反例。新增的反例都逐一用故意改壞的程式驗證過（oracle 的 `class` 變化除外：`OracleSource` 在凍結檔案，沒有改壞驗證）。
7. **數字與判定逐位元不變**：新舊（審查前、第一次修正後）`entry_b.json` 逐項比較，只有評分端程式雜湊、新增或改名的欄位（`api_ledger_rows`、`arms_run_eval_code_sha256`、`receipts`、`score_run_twice_identical`、`h4_note`、`h4_estimable`、`gates` 的改名）、帳本路徑改為相對路徑與零分母的 `0.0 → null` 不同；所有跟對率、秒數、區間、判定、翻轉表都相同。

### 已知限制（審查指出、依裁定不修，只記錄）

- 預登的部分診斷輸出缺漏：`chain_end` 沒有 `AGE`（超過 k 的軌跡在範圍檢查就被略過，沒有記入），也沒有軌跡總數與長度分布；補上需要重跑推論，描述性質，不影響判定。
- 回溯窗邊界：延遲接近 150 tick 且 k 視窗內的觀測已被淘汰時，S3 檢查會讀已刪除的觀測而 `KeyError`；本批最深回溯 121 tick，沒有碰到。日後要疊加 P2（組合驗證）時必須先修，另開工作。
- H4 的分母採 §6.3 的定義（非目標的正向延續 ÷ 正向延續總數）；§4.2 字面是「落在目標的次數」，本批主組兩種分母（42/3,079、42/3,037）都遠低於 10%。審查後 H4 以未捨入的分子、分母判定。
- A14 未檢查欄位缺失與 `age ≤ k`；G1 的 LOCAL 比較的 log 只涵蓋 `queries`；G5 的合成 mock 場景太短沒走到延續（LOCAL `mock_zero_latency` 有 3,144 筆延續，補到推論端的決定性）；G0a–G0d 沒有 P2 級的破壞輸入反例；零延遲重做時首算紀錄的取代沒有直接測試。

### 重現與 LOCAL 產物

```bash
PYTHONPATH=src python scripts/evaluation/tracker_p2.py --entry gates --pack local/evidence/e8-pack-20261128/pack \
  --n5-run local/evidence/tracker-n5-cloud-20261201/r1 --report local/evidence/tracker-p2-20261201/gates.json
PYTHONPATH=src python scripts/evaluation/tracker_p2_eval.py --stage arms --pack local/evidence/e8-pack-20261128/pack \
  --mac-index local/evidence/e8-pack-20261128/mac_index.json --gt-dir local/evidence/e3-gt-rebuilt-20261130 \
  --gt-dir local/evidence/e6-formal-20261127 --allow-rebuilt-gt --f4-report local/evidence/f4-658-20261122/report.json \
  --n5-run local/evidence/tracker-n5-cloud-20261201/r1 --out local/evidence/tracker-p2-20261201/arms
PYTHONPATH=src python scripts/evaluation/tracker_p2_eval.py --stage receipts ... --out local/evidence/tracker-p2-20261201/arms
PYTHONPATH=src python scripts/evaluation/tracker_p2_eval.py --stage score ... --n3-entry-b report/tracker/data/n3/entry_b.json \
  --gates local/evidence/tracker-p2-20261201/gates.json --ledger local/evidence/api-usage/usage.jsonl --out local/evidence/tracker-p2-20261201/arms
PYTHONPATH=src python -m pytest tests/evaluation/test_tracker_p2.py tests/evaluation/test_tracker_lost_decomp.py -q
```

| 產物 | 位置 | SHA-256 | 可重產 |
| --- | --- | --- | --- |
| 評分 | `report/tracker/data/p2/entry_b.json` | `eff8324dac9819ee46738794f2daa068795075d68472c1e14913ad84a7b8fdab`（審查後；審查前 `37069b56…3384`） | 可（決定性） |
| arms 報告 | `…/arms_report.json` | `d42835fd349c00ad75e87a50f5dfc8d3516d49ed7f058f72237988869b13b708` | 可 |
| log 收據（審查後新增） | `…/log_receipts.json` | `2966db2b601972f3b312bbbbda179e9688009e56c04e3feafbe3b5bdb9ad496a` | 可（由 LOCAL log 重算；之後 log 不得再變） |
| 閘門 | `…/gates.json` | `c6afaa100fe09a7419291383648301671324f7bf4789e43fba38fddf8115fcef` | 可 |
| 逐 tick 輸出（10 組 × 28 段 rows 與 log，約 27 MB） | LOCAL `local/evidence/tracker-p2-20261201/arms/<組>/<段>.{rows,log}.json`；逐段 SHA-256 在 `arms_report.json` | — | 可（決定性） |
| N5 快取（只讀可得性與延遲） | LOCAL `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` | 不可（付費回答；不重問） |

（Claude Sonnet 5.5 / high，P2 子 session）
