# 證據通道掃描：模擬答案品質 × 追蹤器的操作範圍圖（預先登記草稿，2026-12-01）

- Issue [#884](https://github.com/Polalalabear/amidst/issues/884)（落地方向第一步，D475；上游 [#845](https://github.com/Polalalabear/amidst/issues/845)；基礎 N3 [#876](https://github.com/Polalalabear/amidst/issues/876)／PR #879，已合併 main `1e4fe2ec`；答案品質參照 N5 [#873](https://github.com/Polalalabear/amidst/issues/873)／[#878](https://github.com/Polalalabear/amidst/issues/878)）。D485（寫入名額已滿，本階段只讀、暫存區預登）。
- **狀態：預先登記定稿候選（協調者 D487 確認，2026-12-01；確認留言：[#884](https://github.com/Polalalabear/amidst/issues/884#issuecomment-7307542949)；已併入 D487 的裁定，見 §5.1）。** 協調者貼 SHA-256 凍結後，§1–§10 逐字進文件，之後只能加附註並標時間。實作等 N3 系列（#890、#880）定稿、協調者通知有寫入名額；不建 clone。
- 全部是**描述性、探索性**分析：同一批 28 段，沒有多重比較校正，E3 GT 是重建檔（`gt_pinned_to_e8_r1: false`）。**0 USD**：不呼叫任何 API、不渲染、不做模型推論；**不改 `tracker_n1.py`、`tracker_n3.py`**（凍結，見 §9 雜湊閘門）。身分一律 `UNCONFIRMED`，實體可通行 `UNKNOWN`。
- **本文件的所有結果一律標「模擬證據通道，不是模型能力」。** 掃描回答的是「答案要多好、多快、多完整，追蹤器（N1＋N3 似然比接入）才過得了 B1 判準」；**不宣稱任何實際模型（含 N5 的雲端看圖模型）通過**。

## 0. 撰寫時點與已看過的資料（誠實聲明）

撰寫時間 2026-12-01。撰寫者**看過**：#884 本文與協調者留言（D485）；P2 定稿預登（#886，D484）；main `93ed0727` 的 `tracker_n3.py`、`tracker_n3_eval.py`（`OracleSource`、`ORACLE`）與 `TRACKER_N3_20261201.md` 全文（含 §9 的主組、描述組、oracle 與 oracle-full 的全部數字）；`TRACKER_N5_CLOUD_20261201.md` 的指標定義與結果（AUC 0.919／0.938、ECE 0.016、順序一致 0.766、作答率 0.846、K 與 E 的 LR 比較）；#880 的預登本文與 D472 確認（沒有看它的結果）；#890（N3-L）PR 描述與 Codex 審查摘要中的結果數字（跟對率 68.11%、對 N3 +16.57 pt）；#886 留言。

**沒有**：跑任何模擬器、任何格點或任何追蹤器重播；試算任何模擬參數；看任何 N3 逐 tick 輸出列。**§2–§3 的所有常數與格點值都由 N5／N3 已公布的量測值或物理先驗事先固定，不是由任何模擬結果挑出。** 預登內的「估計執行時間」是由 #890 PR 描述的 A12L 約 31 分鐘（多組 28 段重播）粗估，**UNKNOWN**，實作後第一個閘門實測（§3.4）。

## 1. 問題與讀法

N3 實測（真實 N5 快取，覆蓋 0.803、延遲 p50 8.1 s／p95 17.2 s）對 B1 為「部分」（C3 跟對率 51.54% 未過）；N3-oracle（完美答案、同樣遮罩與延遲）53.85% 也未過 C3；N3-oracle-full（完美答案、無遮罩、0 延遲）75.72% 五條全過。差距來自答案的**品質、覆蓋、延遲**三者的組合，N3 §9.7 只能把它們整團比較。

**本掃描**：用評分端產生的模擬答案，把這幾個量**逐一**調動（再挑少數二維組合），每個格點照 N3 的規則重播並照 C1–C5（含 D459）機械評分，畫出「C1–C5 全過」的區域。主要用途：回答 #884 的「要多好、多快、多完整」，決定後三步（封存新場景測試集、公開真實資料集、8791 即時實跑）要不要做、怎麼做。**結果是追蹤器對證據通道的需求曲線，不是對任何模型的判定。**

## 2. 模擬答案模型（定死）

### 2.1 資料流與 GT 隔離

- 模擬答案由**評分端**的 `SimSource`（與 `tracker_n3_eval.OracleSource` 同位置、同介面：`lookup(case_id, tick, members)`）產生，**原樣交給凍結的 `N3Tracker`**。`SimSource` 只用 GT 做一件事：用 `tracker_n6_eval.label_of` 把問題的代表框（`N3.representative`）標成 T 或非 T，得到一個位元 y。**y 是模擬器唯一的 GT 輸入**，等同 oracle 組。
- 追蹤器（`tracker_n3.py`、`tracker_n1.py`）不讀 GT、不匯入評分模組、不改。傳回追蹤器的字典只有 `valid`、`lr`、`lr_raw`、`class`（固定為字串 `'SIM'`，**不帶標籤**；`OracleSource` 的 `ORACLE_T` 會把標籤寫進推論端日誌，本掃描不這樣做）、`latencies_s`。
- 純模擬數學（生成、擬合、品質指標）放在**不匯入任何追蹤器或評分模組**的 `evidence_channel_sim.py`，只接收 y 與鍵值；AST 測試保證（§6）。
- 本掃描**不使用 N5 回答內容**；N5 的量測值只當作參照點的設定值（§2.3、§3.1）。

### 2.2 單題生成（每個 (case, tick, members) 一次，決定性）

固定常數：先驗 π_ref = 859／1403（N5 的 E 評估對中標籤 T 的比例；其餘 A、B、C、NONE 都算非 T）。每題 y = 1（T）或 0。四個獨立標準常態 g、e₀、e₁、h 與一個均勻變數 u_cov、u_lat（§2.7 的雜湊決定性亂數）。對兩個順序 o ∈ {0, 1}：

- 分數：`x_o = (y − ½)·m + √ρ·(√κ·h + √(1−κ)·g) + √(1−ρ)·e_o`。在給定 y 下 x_o ~ N((y−½)m, 1)（邊際分布與 ρ、κ 無關）；兩個順序在同一題內的相關是 ρ。
  - m：鑑別力（由 AUC 目標擬合，§2.4）；ρ：兩個順序共享雜訊的比例（由順序一致率目標擬合）；κ：共享雜訊中「同一 (rep, case, 標籤類別 T/A/B/C/NONE) 的所有問題共用同一個 h」的比例（**時間持續性**，§2.6）。
- 單次回答的報告：`ℓ_o = c·(m·x_o + logit π_ref)`（c = 1 為校準：x_o 的後驗對數勝算；c > 1 過度自信），`p_o = sigmoid(ℓ_o)`。
  - 類別：`SAME` 若 p_o ≥ 0.5 + w；`DIFFERENT` 若 p_o ≤ 0.5 − w；否則 `CANNOT_TELL`。w 為不確定帶（§2.4 在參照點擬合一次後凍結）。
  - 信心：`conf_o = max(p_o, 1−p_o)`（SAME／DIFFERENT 兩類）；N5 的單次 `p_same,o` = `p_o`（SAME、DIFFERENT）或 0.5（CANNOT_TELL）。**這與 N5 §1 的定義逐字一致**（`SAME` c → max(c, 0.5)；`DIFFERENT` c → 1 − max(c, 0.5)；`CANNOT_TELL` → 0.5）。
- 一對的 `p̂ = (p_same,0 + p_same,1) ÷ 2`（N5：兩次有效回答的平均）。
- **LR（和 N3 用的 LR 欄位一致）**：`lr = lr_raw = clip(p̂ ÷ (1 − p̂), 1/20, 20)`。這與 N3-raw／N5 的 `lr_raw` 同一規則（夾 [1/20, 20]）。**不是** N3 主組的「五類 K 表」LR：那張表是 N5 該批回答在校準對 K 上擬合的，與模擬器沒有對應；N3 實測中 raw 與主組接近（51.05% vs 51.54%，N3 §9.5），差異列入限制（§10）。有效旗標：`valid = True`（可得性只由覆蓋決定，§2.5）。
- **完美模式**（AUC = 1.0）：不用上式，`lr = 20`（y = 1）或 `1/20`（y = 0）；與 `OracleSource` 的數值逐位元相同。ECE、順序一致率、作答率在完美模式下不適用。

### 2.3 品質指標的定義（逐字沿用 N5 §5）

- **AUC**：一對的 p̂ 對 y（Mann–Whitney，平均名次處理同分）。與 N5 的 T 對 A、T 對 B 不同：模擬器的非 T 是一個類別，所以是 T 對全部非 T 的合併 AUC。參照值取 N5 兩者的平均 **0.93**（0.919、0.938 的算術平均 0.9285，四捨五入至 0.93；這是設定值，不是量測值）。
- **ECE**：SAME／DIFFERENT 單次回答，正確 = SAME 且 y = 1，或 DIFFERENT 且 y = 0；信心分 5 桶 [0.5, 0.6)…[0.9, 1.0]，題數加權 |準確率 − 平均信心|（N5 §5-C1）。參照值 **0.016**。
- **順序一致率**：兩個順序的回答類別（SAME／DIFFERENT／CANNOT_TELL）相同的比例（N5 §5-D）。參照值 **0.766**；「順序不一致率」= 1 − 一致率。
- **作答率**：非 CANNOT_TELL 的單次回答比例。參照值 **0.846**。
- **覆蓋率**：有效答案 ÷ 發問數（不含 `TOO_SMALL`；N3 §2.3、§4.3 同定義）。參照值 **0.803**。
- **延遲**：一對的到達延遲 L（N3 用「兩個順序中有效回答的較大者」）；參照 p50 **8.1 s**、p95 **17.2 s**。

### 2.4 擬合（只用合成樣本，不碰追蹤器、不碰 28 段 GT）

- **擬合樣本**：N_fit = 200,000 個虛擬問題，y ~ Bernoulli(π_ref)，種子 884001，用 §2.2 的同一生成器（無 κ、無覆蓋、無延遲）。**獨立檢驗樣本**：N_test = 200,000，種子 884002。
- **參照點擬合（一次）**：未知 (m, c, ρ, w)，目標 (AUC 0.93、ECE 0.016、順序一致率 0.766、作答率 0.846)；循環座標二分法（m↔AUC、c↔ECE、ρ↔一致率、w↔作答率，各自單調），最多 60 輪，收斂容差 AUC ≤ 0.005、ECE ≤ 0.005、一致率 ≤ 0.01、作答率 ≤ 0.01。得到 (m_ref, c_ref, ρ_ref, w_ref)，**w_ref 之後在整個格點中凍結**；四個值在任何重播之前寫進文件附註 1。**參照點擬合失敗 → 停止條件 1（§7）。**
- **各掃描軸的擬合規則**（其餘結構參數固定在參照值；沒被指定為目標的指標只報**實測值**，不調整）：

  | 軸 | 擬合的未知數 | 目標 | 固定 |
  | --- | --- | --- | --- |
  | AUC（< 1.0） | m | AUC | c_ref、ρ_ref、w_ref |
  | ECE | c | ECE（0.00 → c = 1，不擬合） | m_ref、ρ_ref、w_ref |
  | 順序一致率 | ρ 與 m（內層保持 AUC 0.93） | 一致率與 AUC | c_ref、w_ref；一致率 1.0 → ρ = 1（兩個順序完全相同） |
  | κ、覆蓋、延遲 | 無 | — | 邊際分布不變，不重擬合 |

  每個擬合都在 N_fit 上收斂（上表容差），再在 N_test 上檢驗（容差 AUC ≤ 0.01、ECE ≤ 0.01、一致率 ≤ 0.02）。**任一不過 → 該格點標 `INFEASIBLE`，列在文件裡並從掃描中移除，不放寬容差、不調目標值、不用相鄰值代替。** 預期可能 INFEASIBLE（先公開，非事後）：一致率 0.55（可能需要比獨立順序更不一致，同時要保持 AUC 0.93）、一致率 0.65 或 ECE 0.20 也有可能；AUC 軸不會 INFEASIBLE（只擬合 m）。
- 每個格點的**實測品質**（AUC、ECE、一致率、作答率、LR 夾值比例）依 N_test 寫進 `fit.json`；重播時再依「追蹤器實際問到並被回答的問題」（含 y 與 p̂）另算一份**重播實測品質**（描述）。

### 2.5 覆蓋與延遲

- **覆蓋** `cov`：每題以均勻變數 u_cov < cov 為「有答案」，否則 `lookup` 回傳 `None`（= N3 的 `NOT_CACHED`，LR = 1，不佔延遲、不佔佇列）。覆蓋與標籤、品質無關（N5 快取的覆蓋也由信念軌跡決定，不由答案好壞決定）。cov = 0 時沒有任何答案。
- **延遲** L：對有答案的題，`L = p50 · exp(σ·z_lat)`，z_lat = Φ⁻¹(u_lat)，`σ = ln(ratio) ÷ Φ⁻¹(0.95)`，ratio = p95 ÷ p50；參照 ratio = 17.2 ÷ 8.1 = 2.1235（σ = 0.4582）。傳回 `latencies_s = [L₀, L₁]` 與 `orders = [{'valid': True, 'api_s': L₀}, {'valid': True, 'api_s': L₁}]`（兩個順序各一次呼叫，與 N5 快取記錄同形）：L₀、L₁ 之一等於 L（較長者，哪個順序較長由雜湊位元 `u_ord` 決定），另一個等於 `L·(0.5 + 0.5·u_f)`（u_f 為雜湊均勻變數，stream `lat_f`）。所以 `measured` 模式的到達只看 `max = L`（與只傳 `[L]` 完全相同），而 `queue` 模式（§3.2 的描述點）每對佔兩個 FIFO 名額，與 N3-queue 一致。`p50 = 0` 傳回全 0（N3 的 `_arrival` 得 t_a = t_e，與 `spec['latency']='zero'` 同路徑）。**不截斷**（超過 W = 150 tick 的由 N3 自己記 `LATE_DROPPED`，到達時段落已結束的記 `ARRIVES_AFTER_END`）。延遲模式：除 §3.2 的兩個 **queue 描述點**（R0-queue、S-queue；D487 新增）外一律 `measured`（沿用 N3 `DEFAULT_SPEC`）。queue 模式照 N3-queue 原樣：每次呼叫依 FIFO 每秒最多 1 次送出（`queue_calls_per_s` = 1.0，ApiGuard 每分鐘 60 次），排隊延遲加在 L 上；沒有答案（None）的題不送呼叫、不佔名額。
- N3 的其他設定全部凍結：α = 1、1 Hz 發問、p′ ≥ 0.02 取前 3、`min_crop_rows` 20、W = 150、`τ_show` 0.5（待定見 §5）、`lost_after` 15、發問觸發 `always`。

### 2.6 時間持續性 κ

N5 的真實錯誤在同一個人身上會持續（N3 §6）；獨立錯誤讓追蹤器對多個 tick 的答案取平均，會高估操作範圍。κ ∈ [0, 1]：在 §2.2 的分數中，共享雜訊的 κ 比例來自 h，h 由 (rep, case, 標籤類別) 的雜湊決定，所以**同一段落內同一類別（T、A、B、C 或 NONE）的所有問題用同一個 h**。邊際分布不變（AUC、ECE、一致率與 κ 無關，不重擬合），但錯誤在時間上相關。主組 κ = 0（獨立）；κ 只作為從 S 基底出發的描述性單軸掃描（§3.2）。

### 2.7 亂數（決定性，共同亂數）

每個隨機量 = `SHA-256("884|rep|stream|case|tick|members")` 前 52 位元換成 (0, 1) 的均勻數，常態用 `statistics.NormalDist().inv_cdf`。stream ∈ {`cov`, `lat`, `lat_f`, `u_ord`, `g`, `e0`, `e1`}；h 的 stream = `h:<case>:<標籤類別>`（無 tick、members）；y 不是隨機量。**雜湊不含任何品質參數**：同一題在所有格點、所有參數下使用同一組均勻變數（共同亂數），所以覆蓋集合隨 cov 單調巢狀、延遲隨 p50 單調縮放、各格點的差異只來自參數，不來自抽樣雜訊。重複編號 rep ∈ {1,…,5} 改變雜湊字首，是互相獨立的重複。

## 3. 基準點、格點與重播數

### 3.1 兩個基準點

| 基準 | AUC | ECE | 一致率 | 覆蓋 | 延遲 p50／p95 | κ | 意義 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **R0（參照）** | 0.93 | 0.016 | 0.766 | 0.803 | 8.1／17.2 s | 0 | 對應 N5 與 N3 實測的設定值。模擬 R0 與真實 N3 的差距是**表面效度檢查**（§4.5）。 |
| **S（系統理想）** | 0.93 | 0.016 | 0.766 | 1.0 | 0（全部立即到達） | 0 | 模型品質同 N5，但答案完整、立即：回答「只剩模型品質時過不過」。 |

另外兩個**參照結果**（不是格點，直接引用 `entry_b.json` SHA-256 `c472a723…ac08` 的已發布值，在圖上標出）：N1（42.20%）、N3 主組（51.54%）、N3-0lat（60.83%）、N3-oracle（53.85%）、N3-oracle-full（75.72%）、B1（75.34%）。

### 3.2 一維掃描（每個參數單獨掃；其餘固定在基準值）

**從 R0 出發（「只改善一個量」會怎樣）：**

| 軸 | 值 | 點數 |
| --- | --- | ---: |
| AUC | 0.60、0.70、0.80、0.85、0.90、**0.93**、0.96、0.98、1.00（完美） | 9 |
| 覆蓋 | 0（= N1）、0.2、0.4、0.5、0.6、0.7、**0.803**、0.9、1.0 | 9 |
| 延遲 p50（ratio 固定 2.1235） | 0、1、2、4、**8.1**、12、16 s | 7 |
| 延遲形狀（p50 = 8.1 s） | ratio = 1.0（無散布）、4.0（重尾）；2.1235 即 R0 | 2 |

**從 S 出發（「只劣化一個量」會怎樣）：**

| 軸 | 值 | 點數 |
| --- | --- | ---: |
| AUC | 同上 9 點 | 9 |
| ECE（過度自信） | 0.00（c = 1）、**0.016**、0.05、0.10、0.20 | 5 |
| 順序一致率（不一致率） | 1.0（0）、0.95（0.05）、0.90（0.10）、**0.766**（0.234）、0.65（0.35）、0.55（0.45；可能 INFEASIBLE） | 6 |
| κ | **0**、0.25、0.5、0.75 | 4 |
| 覆蓋 | 0.2、0.4、0.5、0.6、0.7、0.803、0.9、**1.0** | 8 |
| 延遲 p50（ratio 2.1235） | **0**、1、2、4、8.1、12、16 s | 7 |

**queue 描述點（D487 新增）**：

| 點 | 設定 | 重複 |
| --- | --- | ---: |
| R0-queue | R0 的全部參數，`latency = 'queue'`（`queue_calls_per_s` = 1.0） | 5 |
| S-queue | S 的全部參數（覆蓋 1.0、p50 0），`latency = 'queue'` | 5 |

兩點都只作描述（量「ApiGuard 速率限制的排隊」把通道推離 measured 多遠，對照 N3 §9.7 的 N3-queue：跟對率 44.62%、744 個答案逾窗），照 §4 機械評分，但**不計入操作範圍的一維臨界值判讀**（延遲 p50 軸仍是 measured 模式），在圖上以獨立標記畫出。

唯一格點數：R0 側 27 − 2（R0 重複）= **25**；S 側 39 − 5（S 重複）= **34**；一維共 **59**；加 queue 描述點 2 個 = **61**。（延遲形狀與 κ 兩條掃描標為 OPTIONAL：D487 裁定保留，縮減階梯見 §3.4。）

### 3.3 二維圖（在看結果前挑定）

| 圖 | 軸 | 其餘固定 | 新增格點 |
| --- | --- | --- | ---: |
| **A 覆蓋 × 延遲** | 覆蓋 {0.2, 0.4, 0.6, 0.803, 1.0} × 延遲 p50 {0, 2, 4, 8.1, 12} | AUC 0.93（其餘品質 ref）；ratio 2.1235 | 9（25 格中 16 格已在一維掃描） |
| **B AUC × 延遲** | AUC {0.70, 0.80, 0.90, 0.93, 1.0} × 延遲 p50 {0, 2, 4, 8.1, 12} | 覆蓋 1.0 | 16 |
| **C AUC × 覆蓋** | AUC {0.70, 0.80, 0.90, 0.93, 1.0} × 覆蓋 {0.2, 0.4, 0.6, 0.803, 1.0} | 延遲 0 | 16 |

選法理由（先驗）：N3 §9.7 顯示延遲與覆蓋是壓住跟對率的主因（oracle 53.9% → oracle-full 75.7%），A 檢驗兩者的交互作用；B、C 把「模型品質」放進去，分別在「完整答案但有延遲」與「立即答案但不完整」的情況下看需要多少 AUC。二維圖的格點若與一維掃描相同，**沿用同一組重複的前 3 次**（rep 1–3）。

### 3.4 重播數與估計執行時間

| 項目 | 格點 | 重複 | 重播（28 段全重播）次數 |
| --- | ---: | ---: | ---: |
| 一維（59 格，其中覆蓋 0 只重播 1 次，因為等於 N1） | 59 | 5 | 291 |
| queue 描述點（R0-queue、S-queue） | 2 | 5 | 10 |
| 二維新增格點 | 41 | 3 | 123 |
| 閘門（§6.2：N1、N3-oracle-full 重產、完美 S 的 G1 對照；5 個決定性第二次重播；其餘） | — | — | 約 15 |
| **合計** | **102 格**（61 一維＋41 二維新增） | | **約 440** |

估計時間（**UNKNOWN，以下是粗估**）：#890 PR 描述寫 A12L（null、mock、真實快取、5 個 N3-L 組）約 31 分鐘，換算每個 28 段重播約 1.5–3 分鐘（N3-L 較 N3 重，取 2 分鐘為規劃值，含回溯重播）；評分每個重播另加數秒到 1 分鐘（**UNKNOWN**）。單程序 440 × 2 min ≈ **14.7 小時**；本機 8 核心，用 **4 個平行程序**（每格獨立、無共享狀態）≈ **3.7 小時**（範圍 2.8–5.5 小時；queue 點的逾窗答案多、回溯較少，不另估）。擬合階段（純數學）預計 < 30 分鐘（**UNKNOWN**）。

**縮減階梯（事先固定；開跑前以第一個閘門實測的每次重播時間決定，只有「預計牆鐘 > 8 小時」才啟動，並先回報協調者）：** ① 一維重複 5 → 3（−約 116 次重播；**queue 描述點固定 5 次，不降**）；② 刪 OPTIONAL 的延遲形狀與 κ 兩條掃描（−約 30–40 次，依①是否已套用）；③ 二維重複 3 → 2。階梯順序與內容是預登的，不依結果調整。

磁碟：只存每次重播的逐段 tick 計數與雜湊（約每次 < 100 KB），逐 tick 列只存閘門與參照格點（R0、S、完美、cov 0；約 10 次 × 2.5 MB）。目前磁碟剩餘約 10 GiB（撰寫時 `df`），開工前要求 ≥ 9 GiB，低於 5 GiB 停止。

## 4. 判準與讀法（機械套用；描述性）

### 4.1 每個格點的評分

每個 (格點, 重複) 當成一個「組」，**用 `tracker_n1_eval.evaluate` 同一函式**（逐 tick 0.2 s、28 段全部、`e3_scoring.classify`；錯人秒含錯鏡；同色混淆秒；盲區誤鎖秒；跟對率以可見 tick 加權）得到逐段計數；格點的逐段計數 = 各重複的算術平均（非整數；每段可見 tick 數相同）。對 B1（C1–C5 的門檻值取自 N1／N3 程式，不另寫常數，已發布值：C1 ≤ 104.2 s、C2 < 44.8 s、C3 ≥ 73.34%、C4 ≤ 117.2 s、C5 ≤ 247.4 s）：

- **格點判定**：C1–C5 機械套用於**重複平均**的合計 → 有效／部分／無效（`verdict` 函式，同 N3 §4.1）。
- **全重複判定**：每個重複各自套用；`ALL_REPEATS_EFFECTIVE` = 每個重複都五條全過。
- 覆蓋閘門（N3 §4.3，覆蓋 < 0.50 → `UNDETERMINED`）**不套用**（覆蓋是掃描軸），但在表中標 `below_N3_coverage_gate`，總結不寫「有效」於該列時加註。
- 對 N1 的 D1、D2（同 `versus_n1` 函式）照算，描述。

### 4.2 區間

每個格點的跟對率、錯人秒、盲區誤鎖秒、（錯人＋盲區誤鎖）秒，以及對 B1 的差：**16 家族 cluster bootstrap 95%**（seed 660、2000 次，沿用 `cluster_bootstrap`；cluster 內是該家族各段的重複平均計數）。重複之間的模擬變異另報：各重複點估計的最小、最大與標準差。區間只描述家族抽樣不確定性，不含模擬抽樣（那在重複間變異）；兩者分開報。

### 4.3 操作範圍的定義（定死）

- **可行格點** = 格點判定為「有效」（C1–C5 全過，重複平均）**且** `ALL_REPEATS_EFFECTIVE`。
- **安全可行格點** = 可行，**且**（錯人＋盲區誤鎖秒 − B1 的同一量）的 16 家族 bootstrap 95% 區間**上界 ≤ 0**（錯誤合計不多於 B1 有統計支持；呼應 D459：不能用錯人減少抵銷盲區誤鎖增加，所以盲區誤鎖單獨也要求：盲區誤鎖秒的點估計 ≤ B1 的 117.2 s，C4 已含）。
- **操作範圍** = 可行格點的集合；**安全操作範圍** = 安全可行格點的集合。一維軸報「在其餘固定於該基準時，通過與未通過的**相鄰測試值**（臨界值落在其間）」，不內插；沒有任何通過格點時寫「在測試範圍內沒有通過」。二維圖用顏色標跟對率（平均）、以粗框標可行、雙框標安全可行、標 `INFEASIBLE` 與 `below_N3_coverage_gate`。
- 不報「最小需求」的內插值，只報被測試值夾住的區間；不外推到測試範圍外。

### 4.4 預先固定的讀法（描述；不入判定）

總結句型（不得變動）：「在模擬證據通道〔品質＝…，覆蓋＝…，延遲 p50＝…〕下，追蹤器對 B1 判準〔有效／部分／無效〕；這不代表任何實際模型通過。」

結果的預先固定讀法（描述）：

- **S 基底的 AUC 掃描**回答「系統理想時模型品質要多好」。若 S（N5 品質、覆蓋 1、延遲 0）本身即「有效」→ 瓶頸在覆蓋與延遲，不在模型品質；若 S 不是「有效」→ 寫明 N5 級模型品質（含順序不一致與 ECE）本身不足，並引用 S 側各軸找出主要劣化因子。
- **R0 側各軸**回答「單獨改善一個量是否足夠」；若沒有任何單軸通過 → 寫「沒有單一軸足以通過，需要同時改善」，再看二維圖 A、B、C 的可行區域。
- **A 圖**的可行邊界回答「延遲最多可到多少、覆蓋至少要多少」（互相交換的邊界）；**B、C 圖**回答 AUC 的需求如何隨延遲、覆蓋而變。
- **κ 掃描**：κ > 0 使可行區域縮小的程度，是「獨立錯誤假設」的樂觀程度量。若可行區域在 κ = 0.5 時消失，結論寫「操作範圍對錯誤時間持續性敏感」。
- 這些讀法不是對模型的判定；後三步要不要做，由協調者依結果裁定。

### 4.5 描述（不入判定）

- 每格：失聯、錯鏡、決策點正確數／116、同色混淆、逐段與逐家族、盲區誤鎖組成（鎖到誰、怎麼開始）、發問數與各狀態計數（`ANSWERED`／`NOT_CACHED`／`ARRIVES_AFTER_END`／`LATE_DROPPED`／`TOO_SMALL`）、實測覆蓋、實測延遲 p50／p95、重播實測品質（§2.4）、回溯次數與深度。
- **queue 描述點**（R0-queue、S-queue）：與同基準的 measured 格點並列（R0 vs R0-queue、S vs S-queue），另報排隊造成的額外到達延遲（同題在 queue 與 measured 的 t_a 差，只在兩模式都問到的題上算）、`LATE_DROPPED`、`ARRIVES_AFTER_END` 計數；對照 N3-queue 的真實結果（跟對率 44.62%）。
- **表面效度檢查（不是閘門）**：模擬 R0（5 次重複平均）與真實 N3 主組（51.54%）、N3-raw（51.05%）、N3-oracle（53.85%）逐項並排：跟對率、錯人＋盲區誤鎖秒、失聯秒、到達時段落已結束的比例。**預先固定的讀法**：若 R0 的跟對率與 N3 主組差 > 5 個百分點，總結須寫「模擬通道在參照點未重現真實 N3；操作範圍圖的絕對位置不可直接類比」；任何情形都**不據此調整模擬器或參數**。
- **對照真實**：S 與 R0 側的 AUC＝1.0 點對應「完美答案 + 本通道的覆蓋與延遲」，與 N3-oracle 的差異（它的遮罩與延遲來自 N5 快取）列入說明。

## 5. 待定參數（交協調者在對應結果出來後裁定；預登先寫預設值與決定規則）

| # | 參數 | 等什麼 | 預設值（本預登主組） | 決定規則（建議，協調者裁定） | 若改變的成本 |
| --- | --- | --- | --- | --- | --- |
| P-1 | 顯示門檻 τ_show | #880 τ 掃描（D472 已確認，實作中） | **0.5**（N1 凍結值＝N3 主組＝#880 的 G1 參照） | τ 只改顯示，不改信念與發問（#880 G2）。#880 的 `N3-LOFO` 若 16 折中 ≥ 12 折選同一個 τ* ≠ 0.5，加跑 **τ-變體集 K**（R0、S、完美 S 基底、地圖 A 與 B 的全部格點，約 45 格、各 3 次重複）於 τ*；否則維持 0.5，只在文件寫「τ 的影響見 #880」。主組判定與操作範圍圖永遠以 τ = 0.5 為主，τ* 結果並列、不取代。 | 約 +135 次重播（+31%） |
| P-2 | 是否含 N3-L 暫時證據（本機 re-ID，#890／#882） | #890 修正後合併 | **不含**（只掃 N3） | #890 合併進 main、修正後主結果與審查發現相同（E1、E2 仍通過）、且協調者確認把「暫時本機證據」納入「證據通道」時，在 **K 集**上以 N3-L 追蹤器重跑（同一個 `SimSource`；暫時證據用 N6 `L_reid` 分數，不受模擬器影響，不是 GT）。圖例標 `N3-L`，操作範圍分開畫、不與 N3 混算。 | 約 +135 次重播，N3-L 較重（A12L 31 min），估 ×1.5 時間 |
| P-3 | 是否疊 P2 延續（#886） | #886 結果 | **不疊** | #886 判 `EFFECTIVE` 且 P2-oracle 非 `HARMFUL`、協調者確認後，在 K 集上疊 `P2Tracker`（k = 10 主參數，凍結）。若 P2 `NO_GAIN`、`SAME_DIRECTION` 或 `HARMFUL`，不疊。 | 約 +135 次重播 |
| P-4 | OPTIONAL 掃描（延遲形狀、κ） | 協調者確認時 | **含** | 協調者可在確認時刪；刪後寫入附註 | −約 30–40 次重播 |

預登鎖定後，P-1 至 P-3 的決定**只能新增格點／追蹤器變體，不能改主組**；新增的結果標「後加」並寫進附註（時間、決定者、依據）。

### 5.1 協調者 D487 裁定（2026-12-01，[#884 留言](https://github.com/Polalalabear/amidst/issues/884#issuecomment-7307542949)）

1. P-1 τ_show：照上表的決定規則（預設 0.5）。
2. P-2 N3-L：預設不含；#890 合併後由協調者另外裁定，要加也**分開畫**。
3. P-3 疊 P2：照上表的規則（預設不疊）。
4. P-4 OPTIONAL 掃描（延遲形狀、κ）：**保留**；縮減階梯照 §3.4。
5. **新增**：R0 與 S 各加一個 `latency = 'queue'` 描述點（速率照 N3-queue：每秒 1 次、ApiGuard 每分鐘 60 次；5 次重複）。格點 59 → 61、唯一格點 100 → 102、重播數約 430 → 約 440（§3.2、§3.4、§9）；新增反例測試 `test_queue_arrival_never_earlier_than_measured`（§6.1）。

## 6. 關卡與反例測試（D481，必要）

測試檔 `tests/evaluation/test_evidence_channel_sweep.py`，合成資料（沿用 N3 測試的 `frame`／`Fixed`／`crossing` 輔助），不依賴 LOCAL 資料；LOCAL 閘門在 `--entry gates`。**每個關卡至少一個「條件不對就失敗」的測試。**

### 6.1 程式測試（pytest）

| 關卡 | 測試名稱（預定） | 預期（正例）與反例（條件不對時必須失敗／翻轉） |
| --- | --- | --- |
| 退化到 oracle-full | `test_perfect_cov1_lat0_equals_n3_oracle_full` | `SimSource`（完美、cov 1、p50 0）與 N3 + `OracleSource(base=None)`（`spec={'latency':'zero'}`）的**輸出列與信念紀錄逐位元相同**（日誌的 `class` 欄位除外，因為 `'SIM'` 對 `'ORACLE_T'`）。**反例**：把 cov 改 0.99、或完美 LR 20 → 10，必須不同。 |
| 退化到 N1 | `test_cov0_equals_n1_rows_and_beliefs`、`test_cov0_comparator_detects_an_acting_source` | cov = 0 的輸出列與信念等於 N1（任何品質、延遲參數）。**反例**：cov = 0.5 時比較器必須回報差異（證明比較不是空檢查）。 |
| 品質實測在容差內 | `test_simulated_quality_matches_targets_on_independent_sample` | 用 N_test（種子 884002，測試用縮小樣本 N = 40,000、容差照 §2.4）：參照點與每個軸的代表格點，AUC、ECE、一致率、作答率落在容差內。**反例**：把擬合出的 m 放大 20%（或 c 放大 50%），檢查函式必須回報超出容差。 |
| 擬合收斂與 INFEASIBLE | `test_fit_converges_or_marks_infeasible_without_relaxing`、`test_infeasible_target_is_dropped_not_adjusted` | 可達目標收斂；不可達（例如一致率 0.0 或 ECE 5.0）回傳 `INFEASIBLE`，且目標、容差、其他參數未被改動。**反例**：若實作偷偷放寬容差，斷言失敗。 |
| 完美模式與擬合模式分離 | `test_perfect_mode_returns_exact_oracle_lr_and_ignores_quality_knobs` | AUC = 1.0 時 LR 恰為 20／0.05，ECE、一致率、κ 任意值輸出不變；AUC = 0.999 時不是完美模式（LR 不全為端點）。 |
| 一致率 1.0 | `test_consistency_one_gives_identical_orders` | ρ = 1：兩個順序類別逐題相同。**反例**：ρ = 0.5 時有不同。 |
| 覆蓋實測 | `test_realised_coverage_within_tolerance_and_nested` | 大樣本實測覆蓋與設定差 ≤ 0.01；cov 0.4 的有答案集合是 cov 0.6 的子集。**反例**：改變雜湊含 cov（使共同亂數失效）時，巢狀斷言失敗。 |
| 延遲分布 | `test_latency_quantiles_and_monotone_scaling` | 大樣本 p50、p95 與設定的相對誤差 ≤ 3%；同一題在 p50 = 4 的 L ≤ p50 = 8.1 的 L（共同亂數）。**反例**：ratio 改 3.0，檢查函式失敗。 |
| 持續性 κ | `test_kappa_keeps_marginals_and_correlates_errors_within_group` | κ = 0.5 與 κ = 0 的 AUC、ECE、一致率差在容差內；同 (case, 類別) 內答案分數的相關在 κ = 0.5 顯著 > κ = 0（κ = 0 時 ≈ 0）。**反例**：把 h 的雜湊改成含 tick，相關斷言失敗。 |
| 決定性與共同亂數 | `test_answer_is_a_function_of_key_not_call_order`、`test_deterministic_replay_and_rep_independence` | 同一鍵在亂序、重複呼叫下答案相同；同一格點同一 rep 兩次重播逐位元相同；不同 rep 輸出不同。 |
| GT 隔離（模擬模組） | `test_sim_module_imports_nothing_banned`、`test_import_checker_flags_banned_sources` | `evidence_channel_sim.py` 通過 AST 檢查：不匯入 `tracker_n1`、`tracker_n3`、`tracker_stage0`、`tracker_n6_eval`、`tracker_n1_eval`、`e3_*`、`e8_*`、`api_budget`、`openai`、`urllib`、`requests`、`http`，不含 `gt-boxes`、`a-log`、`ground_truth`、`label_of` 字串。**反例**：把含上述匯入／字串的文字餵給同一檢查函式，必須被標出。 |
| 標籤只經 y | `test_label_enters_only_through_y_and_not_in_returned_fields` | 兩個 `SimSource`，GT 標記把某題 T↔A 對調：該題 LR 分布翻轉（證明標籤有作用）；傳回追蹤器的字典沒有任何標籤字串（`class` 恆為 `'SIM'`）。**反例**：加入標籤字串的實作會被欄位白名單測試擋下。 |
| 追蹤器未被改 | `test_frozen_files_hash` | N1、N3、N3-eval、N1-eval、N6-appearance、stage0、N6-eval 的 SHA-256 等於 §9 的記錄值；`entry_b.json` 等於 `c472a723…`。**反例**：對檔案內容加一個空白位元組，比對函式必須失敗。 |
| queue 模式（D487） | `test_queue_arrival_never_earlier_than_measured`、`test_queue_points_use_two_fifo_slots_per_answered_pair` | 同一個答案（含兩個順序的 `orders`）在任何發問 tick 與任何 FIFO 佔用狀態下，`queue` 模式的到達 tick **≥** `measured` 模式（直接呼叫凍結 `N3Tracker._arrival` 的兩種模式，亂數 5,000 組 (tick, L₀, L₁, 佇列佔用)）；佇列空且 L = 0 時兩者相等。**反例**：把 `queue` 換成「忽略等待、只加延遲」的偽實作（或把速率改成無限大再把延遲減 1 s）時，比較器必須回報 `queue` 早於 `measured`；另一個反例：每對只傳一個順序（`orders` 長度 1）時，佔用的 FIFO 名額必須少一個，斷言兩個順序各佔一個名額會失敗。 |
| 判準函式 | `test_c1_c5_boundaries_via_the_frozen_functions`、`test_feasible_requires_all_repeats_and_mean`、`test_safe_requires_upper_bound_le_zero` | 合成計數：C1–C5 各自邊界值（正好等於／差 1 tick）逐一斷言；有一個重複不過 → 不可行；區間上界 +0.2 s → 不安全。**反例**：改變任一條件，判定翻轉。 |
| 格點與預登一致 | `test_grid_and_constants_equal_the_preregistration_block` | `SWEEP_PARAMS`（§9 JSON）逐值相等；唯一格點數 = 102、一維 59＋queue 描述點 2、二維新增 41；**反例**：改任何一值或刪一格，測試失敗。 |
| 聚合與區間 | `test_repeat_mean_and_family_bootstrap_are_deterministic` | 同樣輸入兩次逐位元相同（seed 660）。**反例**：改 seed 區間必須不同。 |
| 0 付費、不連網 | `test_no_network_or_apiguard_import_and_ledger_unchanged` | 不匯入呼叫路徑；ApiGuard 帳本列數前後相同。**反例**：檢查函式對含 `openai` 的字串報錯。 |

### 6.2 LOCAL 閘門（`--entry gates`，看任何成效數字之前）

- **G0a–G0d**：pack 雜湊、B1 重播 28/28 相同、B1 加總等於 E8 r1、E3 16 段等於凍結 F4 報告（沿用 N1／N3 評分端，同一函式）。
- **G1 退化到 oracle-full（28 段）**：`SimSource`（完美、cov 1、p50 0、rep 1）與 N3-oracle-full 的輸出列、信念逐段逐位元相同；跟對率 75.72%、失聯 243.2 s、錯人 21.4 s、盲區誤鎖 17.2 s。
- **G2 退化到 N1**：cov = 0 的 28 段輸出列、信念等於 N1。
- **G3 凍結檔案雜湊**：§9 全部相符。
- **G4 格式與因果**：每個重播（所有格點與重複）A2–A7（`check_format`）與 A10（`check_causal`）0 失敗；檢查結果寫進 `gates.json`。**任何一格不過 → 停止條件 2。**
- **G5 決定性**：指定 5 個格點（R0 rep 1、S rep 1、AUC 0.70 cov 1 lat 0 rep 1、cov 0.4 lat 12 rep 1、κ 0.5 S rep 1）各重播兩次逐位元相同，評分兩次相同。
- **G6 擬合閘門**：§2.4 所有擬合在 N_fit 收斂、在 N_test 通過；未通過者的 `INFEASIBLE` 清單在**任何重播之前**寫進 `fit.json`。
- **G7 0 付費**：ApiGuard 帳本列數前後相同。
- **G8 時間實測**：R0 rep 1 的單次重播牆鐘時間（推論＋評分），用於 §3.4 縮減階梯。

## 7. 停止條件（任一成立即停下，回報協調者，不自行處理）

1. 參照點擬合不收斂，或 G6 對 R0／S 本身不過（掃描沒有可用的參照）；
2. G1、G2、G3 任一不過，或 G4 在任何格點有失敗，或任一個反例測試**沒有**失敗（關卡是空的）；
3. 任何 ApiGuard 拒絕或出現付費呼叫痕跡（D470）；G7 帳本列數改變；
4. 凍結檔案雜湊不符（G3；main 上這些檔案在實作前改變，先回報協調者，不自行改 §9）；
5. 剩餘磁碟 < 5 GiB（開工前 ≥ 9 GiB）；
6. G8 預計牆鐘超過 8 小時且縮減階梯三步都用完仍超過 12 小時。

## 8. 檔案規劃

| 內容 | 位置 |
| --- | --- |
| 模擬模組（GT-free：生成、擬合、品質指標、亂數） | `scripts/evaluation/evidence_channel_sim.py` |
| 評分端（`SimSource`、格點執行、聚合、判準、圖；`--entry fit|gates|sweep|report`） | `scripts/evaluation/tracker_evidence_sweep.py` |
| 測試 | `tests/evaluation/test_evidence_channel_sweep.py` |
| 文件 | `docs/evaluation/TRACKER_EVIDENCE_CHANNEL_SWEEP_<date>.md`（本預登逐字為 §0–§10，結果另節） |
| 摘要數據 | `docs/evaluation/tracker_evidence_channel_sweep_<date>/`：`fit.json`、`gates.json`、`cells.json`（每格：參數、重複點估計、重複平均、家族區間、C1–C5、判定、可行／安全標記）、`summary.json`（各軸臨界值夾區間、可行範圍）；之後由 #888 搬到 `report/tracker/` |
| 圖 | 同資料夾 `figures/`：一維折線（跟對率與錯人＋盲區誤鎖，標參照點）、二維圖 A／B／C（`.png`＋`.svg`；標題、圖例都有「模擬證據通道，不是模型能力」） |
| LOCAL | `local/evidence/tracker-evidence-sweep-<date>/cells/<cell_id>/rep<k>.json`（逐段計數、雜湊；可決定性重產）；閘門與參照格點的逐 tick 列 |
| 分支與 PR | `claude/feat-tracker-evidence-sweep`，Draft PR base `main`；不改推論輸入，但新增評分端與擬合程式：Codex CLI 審查（D450，read-only）、Opus 裁定；push／開 PR 前先給使用者看（經協調者） |

不改：`src/`、前端、8785、`tracker_n1.py`、`tracker_n3.py`、任何已發布的 N3 結果檔。

## 9. 凍結輸入的雜湊與參數區塊

main `93ed0727766caaf651365aa737d61acb42b01bfc`（2026-12-01 09:39 UTC，撰寫時 `gh api` 讀取；與 #886 定稿預登 §9 的表相同）：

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

`SWEEP_PARAMS`（`test_grid_and_constants_equal_the_preregistration_block` 對照）：

```json
{
  "master_seed": 884, "fit_seed": 884001, "test_seed": 884002, "n_fit": 200000, "n_test": 200000,
  "pi_ref": "859/1403", "lr_clip": 20.0, "perfect_lr": 20.0, "ece_bins": [0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
  "ref": {"auc": 0.93, "ece": 0.016, "consistency": 0.766, "answer_rate": 0.846, "coverage": 0.803,
          "lat_p50_s": 8.1, "lat_p95_s": 17.2, "lat_ratio": 2.1235, "kappa": 0.0},
  "fit_tol": {"auc": 0.005, "ece": 0.005, "consistency": 0.01, "answer_rate": 0.01},
  "test_tol": {"auc": 0.01, "ece": 0.01, "consistency": 0.02, "answer_rate": 0.02},
  "realised_tol": {"coverage_abs": 0.01, "latency_quantile_rel": 0.03},
  "max_fit_sweeps": 60,
  "bases": {"R0": {"auc": 0.93, "ece": 0.016, "consistency": 0.766, "coverage": 0.803, "lat_p50_s": 8.1, "lat_ratio": 2.1235, "kappa": 0.0},
            "S":  {"auc": 0.93, "ece": 0.016, "consistency": 0.766, "coverage": 1.0, "lat_p50_s": 0.0, "lat_ratio": 2.1235, "kappa": 0.0}},
  "sweeps_from_R0": {"auc": [0.60, 0.70, 0.80, 0.85, 0.90, 0.93, 0.96, 0.98, 1.00],
                     "coverage": [0.0, 0.2, 0.4, 0.5, 0.6, 0.7, 0.803, 0.9, 1.0],
                     "lat_p50_s": [0.0, 1.0, 2.0, 4.0, 8.1, 12.0, 16.0],
                     "lat_ratio_at_p50_8.1": [1.0, 2.1235, 4.0]},
  "sweeps_from_S": {"auc": [0.60, 0.70, 0.80, 0.85, 0.90, 0.93, 0.96, 0.98, 1.00],
                    "ece": [0.0, 0.016, 0.05, 0.10, 0.20],
                    "consistency": [1.0, 0.95, 0.90, 0.766, 0.65, 0.55],
                    "kappa": [0.0, 0.25, 0.5, 0.75],
                    "coverage": [0.2, 0.4, 0.5, 0.6, 0.7, 0.803, 0.9, 1.0],
                    "lat_p50_s": [0.0, 1.0, 2.0, 4.0, 8.1, 12.0, 16.0]},
  "maps": {"A": {"x": "coverage", "x_values": [0.2, 0.4, 0.6, 0.803, 1.0], "y": "lat_p50_s", "y_values": [0.0, 2.0, 4.0, 8.1, 12.0], "fixed": {"auc": 0.93}},
           "B": {"x": "auc", "x_values": [0.70, 0.80, 0.90, 0.93, 1.0], "y": "lat_p50_s", "y_values": [0.0, 2.0, 4.0, 8.1, 12.0], "fixed": {"coverage": 1.0}},
           "C": {"x": "auc", "x_values": [0.70, 0.80, 0.90, 0.93, 1.0], "y": "coverage", "y_values": [0.2, 0.4, 0.6, 0.803, 1.0], "fixed": {"lat_p50_s": 0.0}}},
  "queue_points": {"bases": ["R0", "S"], "latency": "queue", "queue_calls_per_s": 1.0, "repeats": 5, "descriptive_only": true,
                   "exempt_from_reduction_ladder": true},
  "order_latency_split": {"longer_order_by": "u_ord", "other_factor": "0.5 + 0.5 * u_f"},
  "repeats_one_d": 5, "repeats_maps": 3, "unique_cells": 102, "one_d_cells": 59, "queue_cells": 2, "map_new_cells": 41,
  "total_replays_planned": 440,
  "tau_show": 0.5, "n3_params": "frozen (tracker_n3.N3_PARAMS)", "latency_mode": "measured (queue only for queue_points)",
  "bootstrap": {"seed": 660, "n": 2000, "cluster": "family"},
  "optional_sweeps": ["lat_ratio_at_p50_8.1", "kappa"], "optional_sweeps_kept": true,
  "decisions": {"D487": "tau 0.5 default with LOFO rule; N3-L excluded (separate ruling after #890 merges, drawn separately); P2 per rule; optional sweeps kept; queue points added"}
}
```

## 10. 預先聲明的限制

- **模擬證據通道，不是模型能力。** 可行區域是「若有一個答案分布恰為此模型的通道」的需求；真實模型的答案不是這個生成模型，AUC、ECE、順序一致率、延遲彼此的相依也不同。
- **LR 規則是 `lr_raw`（p̂ 的勝算夾 [1/20, 20]），不是 N3 主組的五類 K 表**；N5 已觀察 K 表的 `SAME_LOW` 偏高（13.8 對實際 4.2，N3 §10）。真實 N3 主組的 LR 與模擬不同，只能用 R0 的表面效度檢查（§4.5）粗略對照。
- **AUC 是 T 對全部非 T 的合併值**，N5 的 0.919／0.938 是 T 對 A、T 對 B 分開；我取平均 0.93 作設定值，非量測值。非 T 的難度（A 與 B 的外觀差異、NONE）在模擬器中不分。
- **錯誤的時間相關**只由 κ 近似（同一 (rep, case, 類別) 共用 h）。主組 κ = 0 是樂觀的：追蹤器可平均多個 tick 的獨立答案。
- 模擬的 LR 對所有問題品質相同；真實答案的品質隨框大小、遮擋變化（N3 有 `TOO_SMALL` 但無連續的品質變化）。
- 延遲獨立於問題內容與前一次問題；一維與二維格點是 `measured` 模式（無排隊、無速率限制）。排隊只由 R0-queue、S-queue 兩個描述點粗略代表（沿用 N3-queue 的 FIFO 模型：每秒 1 次呼叫，每對 2 次呼叫；兩個順序的呼叫長度由 §2.5 的簡化規則產生，非 N5 實測的逐呼叫分布）。實際部署的並行與排隊要另測。
- 順序不一致率的擬合假設兩個順序的分數在給定 y 下共享一個高斯雜訊成分；N5 實測的不一致可能有系統性成分（例如偏好左邊）。
- 同一批 28 段、探索性、無多重比較校正；E3 GT 為重建檔；合成影像、離線重播、零偵測延遲；一維與二維格點是離散測試值，臨界值只報被夾住的區間。
- 二維圖的格點 3 次重複、一維 5 次重複：模擬抽樣變異以重複間最小／最大／標準差報告，家族區間不含它。
- 身分一律 `UNCONFIRMED`；D340：評估端探針，不是產品 Agent 決策。

## 11. 費用

**0 USD**：不呼叫任何 API、不用 N5 回答內容；ApiGuard 帳本列數前後相同（G7）。

（Claude Sonnet 5.5 / high，#884 證據通道掃描預登子 session）
