# N3-L 離線反向平滑與固定延遲平滑比較：即時 vs. 非即時上界（2026-12-05，#926）

## 五句話結論

1. 本實驗在 0 USD、嚴格 GT 隔離且凍結所有 N1/N3/N5/N6 參數的前提下，於 28 段基準上完整重現凍結線上 N3-L（`tau=0.5`：召回率 `68.11%`、錯人＋誤報 `98.8 s`，28 段逐檔 SHA-256 與 `report/tracker/data/n3-l/arms_report.json` 完全一致），並比較固定延遲平滑（`L ∈ {2s, 5s, 10s}`）與全序列離線前向－反向平滑（HMM $\alpha$-$\beta$）。
2. 在預設門檻 `tau=0.5` 下，只要容忍 2 秒至 10 秒輸出延遲，召回率就從即時線上 `68.11%` 提升至 `74.15%`（`L=2s`，`+6.04 pp`，16 家族 bootstrap 95% CI `[+4.56, +8.71]`）、`74.94%`（`L=5s`，`+6.83 pp`，95% CI `[+5.35, +9.73]`）與 `75.05%`（`L=10s`，`+6.94 pp`，95% CI `[+4.40, +13.64]`），同時錯人＋誤報於 `L=5s` 降至 `88.0 s`（較線上 `-10.8 s`，95% CI `[-23.2, -0.8]`）、於 `L=10s` 降至 `86.6 s`（較線上 `-12.2 s`，95% CI `[-26.0, +0.8]` 含零；較 Baseline `247.4 s` 少 `65.0%`，95% CI `[-339.0, -24.6]`）；若套用既有 N1 對 Baseline 判定規則作為探索性參考標籤（非預登檢定），標籤由 `PARTIAL` 轉為 `EFFECTIVE`。
3. 在低門檻 `tau=0.2` 下，`L=10s` 固定延遲平滑將 28 段召回率推升至 `80.42%`（26 段取得後切片 `t >= t_seed` 達 `84.22%`），較線上 `N3-L (tau=0.2)` 增加 `+3.56 pp`（95% CI `[+1.44, +8.61]`）且錯人＋誤報大幅減少 `-40.8 s`（`117.8 s` vs. `158.6 s`，95% CI `[-77.2, -10.6]`），相對 Baseline（`75.34%` / `247.4 s`），召回率差為 `+5.08 pp`（95% CI `[-1.74, +8.78]`，含零），錯人＋誤報差為 `-129.6 s`（95% CI `[-273.8, -18.0]`）。
4. 在現有組別中，僅將快取雲端到達延遲設為 0 而不做反向平滑（`N3-L-0lat-fwd`，`tau=0.5`：`66.81%` / `107.4 s`，對線上差 `-1.30 pp [-5.75, +6.72]` / `+8.6 s [-19.0, +41.4]`）在點估計上略差於即時線上 N3-L，且改變了 1 Hz 發問次數（`1,446` vs. `1,426` 問）；相對地，加入全序列反向傳遞的組別均高於即時線上（`N3-L-offline-fb`：`72.39%` / `109.4 s`，對線上 `+4.28 pp [+0.62, +11.55]`，點估計高於 `0lat-fwd` `+5.58 pp`，惟未計算兩者配對 CI；實測延遲全序列反向 `N3-L-offline-fb-meas`：`74.04%` / `90.8 s`，對線上 `+5.93 pp [+3.01, +13.20]`）。此趨勢與「收益主要來自反向時間信念平滑與延遲回溯輸出，而非單純歸零到達延遲」的假說相容，但**尚未構成因果證明**（缺少「僅延遲重播、不執行反向平滑」的對照組，且 `0lat-fwd` 亦連動發問集合）。
5. 點估計上，固定延遲 `L=5s–10s` 略高於全序列 `L=∞`（`74.94%–75.05% / 88.0–86.6 s` vs. `74.04% / 90.8 s`），但**並未計算 `lag10s` 與 `offline-fb-meas` 之間的配對 bootstrap CI**，因此不足以宣稱有界視窗顯著優於全序列；「5–10 秒視窗足以回收局部證據並避免遠端雜訊 LR 反向汙染」僅列為待驗證假說。本結果為同批 28 段探索性評估（E3 GT 為重建檔，`gt_pinned_to_e8_r1: false`），不作獨立外推宣稱。

---

## 0. 實驗範圍、聲明與閘門

- **Issue**：[#926](https://github.com/Polalalabear/amidst/issues/926)（上游 [#845](https://github.com/Polalalabear/amidst/issues/845)、[#882](https://github.com/Polalalabear/amidst/issues/882) N3-L）。
- **費用與 GT 隔離**：`0 USD`、0 付費 API 呼叫、0 渲染；推論函式與類別（`transition_matrix`、`emission_vector`、`backward_smooth_window`、`SmoothingN3LTracker`、`rows_from_posteriors`、`run_case_smoothing`、`run_inference_all`）不讀取任何 Ground Truth、不執行檔案讀取，且模組載入階段與推論函式／類別本體均不匯入任何評分模組，由單元測試透過 AST 靜態檢查強制驗證。身分一律 `UNCONFIRMED`。
- **探索性與資料聲明**：
  - 本分析在與 N1 / N3 / N3-L 相同的 **28 段**凍結資料包上進行，屬於**探索性**事後比較，未做多重比較校正。
  - E3 的 16 段 GT 使用重建檔（`gt_pinned_to_e8_r1: false`），已通過 stage-0 閘門 `G0d`（與凍結 F4 報告 16/16 逐段一致）。
  - 26 段取得後切片（Post-Acquisition `t >= t_seed`）排除 2 個 Baseline 從未取得目標的段落（`E6-S04`、`E6-S07`），涵蓋 26 段、14 個家族、5,204 個可見 tick（全體 28 段為 16 個家族、5,450 個可見 tick）。
- **版本與凍結結果區分**：
  - 本文所有數據均抄錄自歷史凍結結果檔 `report/tracker/data/offline-smoothing/summary.json`（SHA-256 `1ebe94a67a123a1c9a3112a5018868695cf5a4785ca1c0b1e7c9bc14375e7f50`），其確切產生來源為歷史 PR head `34ca9ac4c8c6eb20486f83bd060cdf03749d8047` 之 v1.0 腳本（SHA-256 `ff79f7fe2bd57e51aeb0d223add11562eb308dc60bbd128e69e69b204cf0fc7a`）。
  - Review 後修補的缺口防呆、AST 靜態檢查與回歸測試對應現行程式（`1214e8dfef22e675b2988f56103c4c61c94dfb4c5b77a6e4b9cf8b5c6a6ac920`）與現行測試（`08051c2cabcf3503d05a2ea78087545ef883fe5803f078dd4b071815e256260f`）；已由 Codex 執行聚焦 `pytest` 通過 7 項與 `git diff --check` 通過，**未執行完整研究重跑**，亦不宣稱現行程式已重新產生上述凍結摘要。
- **Stage-0 與 N3-L 重現閘門（v1.0 凍結結果產生時全數通過，來源 PR head `34ca9ac4c8c6eb20486f83bd060cdf03749d8047`）**：
  - `G0a`：驗證 E8 pack 2,872 檔 SHA-256 全部吻合。
  - `G0b` / `G0c`：28 段 Baseline 重播完全重現，總計 `follow_rate = 0.7534`（75.34%）、`wrong_plus_false_lock_s = 247.4 s`。
  - `G0d`：16 段重建 E3 GT 與凍結 F4 報告逐段完全一致。
  - **凍結 N3-L 重現閘門**：`N3-L-online|tau=0.5` 在 28 段上與 `report/tracker/data/n3-l/arms_report.json`（SHA-256 `2f855a8f…138b13`）**逐檔位元一致**，評分精確重現 `68.11%` 召回率與 `98.8 s` 錯人＋誤報。

---

## 1. 方法設計（零自由參數）

沿用 N3-L 凍結的 5 Hz 觀察合併（`N.merge_observations`）、N1 凍結物理參數（`N.PARAMS`）、N5 凍結雲端 LR 快取與 N6 凍結本機 Re-ID `L_reid`（夾 `[1/20, 20]`），不新增或擬合任何參數：

1. **離散狀態空間 HMM 反向平滑（$\alpha$-$\beta$）**：
   - 每個取得後 tick $u$ 的目標狀態空間為 $S_u = \{0, \dots, M_u - 1, \text{MISS}\}$（$M_u$ 個世界觀測加一個未定位狀態 `MISS`）。
   - 前向濾波後驗 $\alpha_u(s)$ 直接取自 `N3LTracker` 的多目標互斥 JPDA 關聯後驗（含已到達的雲端 LR 與暫時 Re-ID LR）。
   - 狀態轉移矩陣 $A_u(s, s')$ 以 N1 凍結常速高斯運動模型（`F, Q, initial_cov, sigma_m_m`）、存活率 $q_{\text{stay}} = e^{-\kappa \Delta t}$、偵測率 $p_d = 0.8$、顏色因子與未定位重返率 `reentry_per_tick = 0.04` 建構並逐列正規化（$\sum_{s'} A_u(s, s') = 1$）。
   - 發射似然 $E_{u+1}(s')$ 為 tick $u+1$ 當下生效的外觀 LR（`LR_cloud` 優先，否則 `LR_temp`，無發問或 `MISS` 為 `1.0`）。
   - 反向遞迴 $\beta_u(s) \propto \sum_{s'} A_u(s, s') E_{u+1}(s') \beta_{u+1}(s')$，平滑後驗 $\gamma_u(s) \propto \alpha_u(s) \beta_u(s)$。當未來無外觀證據（$E \equiv 1$）或延遲 $L=0$ 時，$\beta_u \equiv 1$ 且 $\gamma_u = \alpha_u$ 嚴格退化回線上 N3-L。若遇目標軌跡遭刪除（$\alpha_u = \text{None}$）或遺漏 tick，平滑視窗僅在連續有效區間內執行，不跨缺口做單步轉移平滑。
2. **比較組別**：
   - **即時基準**：`N3-L-online`（$L=0$ tick，嚴格因果即時輸出）。
   - **固定延遲平滑（因果，僅用 $\le t+L$ 資訊）**：`N3-L-lag2s`（10 tick）、`N3-L-lag5s`（25 tick）、`N3-L-lag10s`（50 tick）。在決策時刻 $H = \min(t+L, T-1)$，已納入所有於 $[0, H]$ 到達的雲端答案並重播前向信念，再於 $[t, H]$（遇缺口則截斷於連續有效前綴）執行反向平滑。
   - **非即時離線參考／對照**：
     - `N3-L-offline-fb-meas`：實測雲端延遲下，待段落結束後於各連續取得後區間執行全序列反向平滑（$L=\infty$ 極限）。
     - `N3-L-0lat-fwd`：所有有效快取雲端答案於 0 延遲（$t_a = t_e$）到達，僅前向濾波（不含反向平滑；作為 0 延遲前向對照，但到達時序改變亦會連動後續 1 Hz 發問集合，無法單獨構成純到達延遲消融）。
     - `N3-L-offline-fb`：0 到達延遲＋全序列 HMM $\alpha$-$\beta$ 反向平滑。

---

## 2. 主要結果：即時 vs. 固定延遲 vs. 離線平滑

### 2.1 全體 28 段（16 家族，5,450 可見 tick）— `tau_show = 0.5`

| 組別 | 輸出延遲 | 召回率 (%) | 錯人＋誤報 (s) | 錯人 (s) | 誤報 (s) | 遺失 (s) | vs. 線上 N3-L 召回率差 [95% CI] | vs. 線上 N3-L 錯誤差 [95% CI] | vs. Baseline 召回率差 [95% CI] | vs. Baseline 錯誤差 [95% CI] | 對 Baseline 參考標籤 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- | --- |
| **Baseline（凍結基準）** | 0 s | 75.34 | 247.4 | 130.2 | 117.2 | 138.4 | — | — | — | — | 基準 |
| **N3-L-online**（即時） | 0 s | 68.11 | 98.8 | 58.2 | 40.6 | 289.4 | +0.00 pp | +0.0 s | -7.23 pp [-17.94, -3.02] | -148.6 s [-316.6, -23.4] | PARTIAL |
| **N3-L-lag2s**（固定延遲） | 2 s | 74.15 | 98.0 | 58.0 | 40.0 | 223.8 | **+6.04 pp [+4.56, +8.71]** | -0.8 s [-4.6, +3.0] | -1.19 pp [-11.27, +2.81] | -149.4 s [-315.8, -24.8] | **EFFECTIVE** |
| **N3-L-lag5s**（固定延遲） | 5 s | 74.94 | 88.0 | 49.0 | 39.0 | 224.2 | **+6.83 pp [+5.35, +9.73]** | **-10.8 s [-23.2, -0.8]** | -0.40 pp [-9.70, +3.31] | -159.4 s [-335.4, -26.6] | **EFFECTIVE** |
| **N3-L-lag10s**（固定延遲） | 10 s | **75.05** | **86.6** | **48.8** | **37.8** | **223.2** | **+6.94 pp [+4.40, +13.64]** | -12.2 s [-26.0, +0.8] | -0.29 pp [-6.25, +2.63] | -160.8 s [-339.0, -24.6] | **EFFECTIVE** |
| **N3-L-offline-fb-meas**（離線） | 全段 | 74.04 | 90.8 | 51.2 | 39.6 | 231.8 | **+5.93 pp [+3.01, +13.20]** | -8.0 s [-24.6, +9.0] | -1.30 pp [-7.24, +1.72] | -156.6 s [-334.2, -20.2] | **EFFECTIVE** |
| N3-L-0lat-fwd（對照：0延遲前向） | 0 s（理想雲端） | 66.81 | 107.4 | 64.6 | 42.8 | 297.2 | -1.30 pp [-5.75, +6.72] | +8.6 s [-19.0, +41.4] | -8.53 pp [-16.22, -3.79] | -140.0 s [-315.2, -4.0] | PARTIAL |
| **N3-L-offline-fb**（0延遲離線） | 全段（理想雲端） | 72.39 | 109.4 | 66.8 | 42.6 | 234.2 | **+4.28 pp [+0.62, +11.55]** | +10.6 s [-12.4, +45.8] | -2.95 pp [-9.71, +0.50] | -138.0 s [-317.6, -0.8] | PARTIAL |

> 註：§2.1 與 §2.2 之「對 Baseline 參考標籤」僅套用既有 `tracker_n1_eval.verdict` 規則作為探索性參考指標，非本探索性分析之預登假設檢定。

### 2.2 全體 28 段（16 家族，5,450 可見 tick）— `tau_show = 0.2`

| 組別 | 輸出延遲 | 召回率 (%) | 錯人＋誤報 (s) | 錯人 (s) | 誤報 (s) | 遺失 (s) | vs. 線上 N3-L(0.2) 召回率差 [95% CI] | vs. 線上 N3-L(0.2) 錯誤差 [95% CI] | vs. Baseline 召回率差 [95% CI] | vs. Baseline 錯誤差 [95% CI] | 對 Baseline 參考標籤 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- | --- |
| **Baseline（凍結基準）** | 0 s | 75.34 | 247.4 | 130.2 | 117.2 | 138.4 | — | — | — | — | 基準 |
| **N3-L-online**（即時） | 0 s | 76.86 | 158.6 | 92.0 | 66.6 | 160.2 | +0.00 pp | +0.0 s | +1.52 pp [-8.40, +6.48] | -88.8 s [-197.2, -6.4] | EFFECTIVE |
| **N3-L-lag2s**（固定延遲） | 2 s | 79.03 | 141.6 | 76.8 | 64.8 | 151.8 | **+2.17 pp [+1.30, +3.55]** | **-17.0 s [-38.2, -0.6]** | +3.69 pp [-5.59, +8.26] | -105.8 s [-222.8, -15.4] | EFFECTIVE |
| **N3-L-lag5s**（固定延遲） | 5 s | 80.06 | 124.2 | 61.4 | 62.8 | 156.0 | **+3.19 pp [+1.75, +5.35]** | **-34.4 s [-68.8, -7.6]** | +4.72 pp [-4.03, +8.96] | -123.2 s [-259.8, -18.8] | EFFECTIVE |
| **N3-L-lag10s**（固定延遲） | 10 s | **80.42** | **117.8** | **62.6** | **55.2** | **150.8** | **+3.56 pp [+1.44, +8.61]** | **-40.8 s [-77.2, -10.6]** | +5.08 pp [-1.74, +8.78] | -129.6 s [-273.8, -18.0] | EFFECTIVE |
| **N3-L-offline-fb-meas**（離線） | 全段 | 79.74 | 123.6 | 66.0 | 57.6 | 154.8 | **+2.88 pp [+0.52, +8.68]** | **-35.0 s [-71.2, -5.4]** | +4.40 pp [-2.21, +8.15] | -123.8 s [-266.0, -12.6] | EFFECTIVE |
| N3-L-0lat-fwd（對照：0延遲前向） | 0 s（理想雲端） | 77.21 | 156.2 | 91.8 | 64.4 | 156.6 | +0.35 pp [-3.50, +7.00] | -2.4 s [-31.4, +26.0] | +1.87 pp [-4.54, +4.82] | -91.2 s [-217.4, +7.2] | EFFECTIVE |
| **N3-L-offline-fb**（0延遲離線） | 全段（理想雲端） | 77.98 | 139.0 | 81.4 | 57.6 | 158.6 | +1.12 pp [-2.34, +7.45] | -19.6 s [-55.0, +14.8] | +2.64 pp [-4.25, +5.89] | -108.4 s [-253.0, +3.6] | EFFECTIVE |

### 2.3 取得後 26 段切片（Post-Acquisition `t >= t_seed`，14 家族，5,204 可見 tick）

排除 `E6-S04` 與 `E6-S07`（Baseline 未取得目標）後，Baseline 在取得後切片的基準為 **`78.90%` 召回率 / `247.4 s` 錯人＋誤報**：

| 組別 | `tau=0.5` 召回率 (%) | `tau=0.5` 錯誤 (s) | `tau=0.5` vs. 線上 [95% CI] | `tau=0.2` 召回率 (%) | `tau=0.2` 錯誤 (s) | `tau=0.2` vs. 線上 [95% CI] |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| **Baseline（凍結基準）** | 78.90 | 247.4 | — | 78.90 | 247.4 | — |
| **N3-L-online**（即時） | 71.33 | 98.8 | +0.00 pp / +0.0 s | 80.50 | 158.6 | +0.00 pp / +0.0 s |
| **N3-L-lag2s** | 77.65 | 98.0 | +6.32 pp [+4.97, +9.61] / -0.8 s | 82.76 | 141.6 | +2.27 pp [+1.38, +3.74] / -17.0 s |
| **N3-L-lag5s** | 78.48 | 88.0 | +7.15 pp [+5.75, +10.73] / -10.8 s | 83.84 | 124.2 | +3.34 pp [+1.84, +5.73] / -34.4 s |
| **N3-L-lag10s** | **78.59** | **86.6** | **+7.26 pp [+4.48, +15.02] / -12.2 s** | **84.22** | **117.8** | **+3.73 pp [+1.36, +9.05] / -40.8 s** |
| **N3-L-offline-fb-meas** | 77.54 | 90.8 | +6.21 pp [+3.13, +14.49] / -8.0 s | 83.51 | 123.6 | +3.02 pp [+0.41, +8.87] / -35.0 s |
| N3-L-0lat-fwd | 69.97 | 107.4 | -1.36 pp [-6.24, +6.77] / +8.6 s | 80.86 | 156.2 | +0.37 pp [-3.98, +7.28] / -2.4 s |
| **N3-L-offline-fb** | 75.81 | 109.4 | +4.48 pp [+0.47, +12.72] / +10.6 s | 81.67 | 139.0 | +1.17 pp [-2.83, +7.56] / -19.6 s |

---

## 3. 關鍵發現與工程解讀

1. **本批資料上，即時與非即時的點估計差距主要在 2–5 秒固定延遲內縮小**：
   - 在 `tau=0.5` 下，即時 N3-L 落後 Baseline 達 `-7.23 pp`（`68.11%` vs. `75.34%`），但僅需 2 秒固定延遲即可縮短至 `-1.19 pp`（`74.15%`），5 秒至 10 秒點估計接近 Baseline（`74.94%`–`75.05%`，對 Baseline 召回率差 CI 皆含零），同時維持低於 Baseline 約 65% 的錯人＋誤報（`86.6–88.0 s` vs. `247.4 s`）。
   - 在事後回顧／檢索（non-real-time）或可容忍 2–5 秒緩衝的監控回放場景中，固定延遲反向平滑是 0 額外 API 成本的候選解方。
2. **待驗證假說：`N3-L-0lat-fwd` 略低於 `N3-L-online`，以及 `lag10s` 點估計略高於 `L=∞`**：
   - **已觀測事實**：在 `tau=0.5` 下，`N3-L-0lat-fwd` 點估計略低於 `N3-L-online`（`66.81% / 107.4 s` vs. `68.11% / 98.8 s`，差值 95% CI `[-5.75, +6.72]` 與 `[-19.0, +41.4]` 均寬且含零），同時雲端發問總數不同（`1,446` vs. `1,426` 問）。另外，`lag10s` 點估計略高於 `offline-fb-meas`（`75.05% / 86.6 s` vs. `74.04% / 90.8 s`），但**尚未計算 `lag10s` 與 `offline-fb-meas` 的配對 bootstrap CI**，亦未加入「等待 $L$ 秒僅做前向重播、不做反向平滑」的消融組。
   - **假說 A（發問集合改變與 N5／N6 LR 替換，未驗證）**：0 延遲讓分箱 N5 雲端 LR 於發問當下即取代連續 N6 本機 Re-ID LR（含原本在段落結束後才到的答案），並連動改變後續 1 Hz 發問集合；這**可能**在部分跨時間段落損失 N6 連續校準的區辨力或引入不同發問時點的誤差，但目前沒有逐段發問差異或「固定發問集合下 N5 vs. N6 LR」診斷佐證。
   - **假說 B（遠端 LR 反向汙染 vs. 抽樣波動，未驗證）**：全序列反向平滑（`L=∞`）允許超過 10 秒以後的遠端觀測與 LR 持續往回傳播，若遠端區段歷經交錯或誤判，**可能**造成早期信念受汙染；但此差距亦可能源於抽樣波動，在未補做 `lag10s` vs. `offline-fb-meas` 配對 CI 與遠端 LR 截斷診斷前，不視為已證實機制。
3. **兩條路線互補而非互斥**：
   - 即時部署（0 延遲）下，調低顯示門檻（`tau=0.2`：`76.86% / 158.6 s`）可使點估計超過 Baseline 召回率（95% CI 含零）並減少錯誤秒數；若允許 5–10 秒固定延遲平滑，則可在 `tau=0.2` 下進一步將召回率推進至 `80.42%`（取得後 `84.22%`）並將錯誤秒數壓低 `-40.8 s` 至 `117.8 s`。

---

## 4. 重現指令、測試與產物 SHA-256

### 重現指令（0 USD）

> 注意：本文引用之凍結 `report/tracker/data/offline-smoothing/summary.json` 係於歷史 PR head `34ca9ac4c8c6eb20486f83bd060cdf03749d8047`（v1.0 腳本 SHA-256 `ff79f7fe2bd57e51aeb0d223add11562eb308dc60bbd128e69e69b204cf0fc7a`）執行下列指令產出；review 修補缺口防呆後**未執行完整研究重跑**，凍結 `summary.json` 維持原歷史產物，與現行修訂程式明確區分。

```bash
PYTHONPATH=src python scripts/evaluation/tracker_offline_smoothing.py \
  --pack local/evidence/e8-pack-20261128/pack \
  --mac-index local/evidence/e8-pack-20261128/mac_index.json \
  --gt-dir local/evidence/e6-formal-20261127 \
  --gt-dir local/evidence/e3-gt-rebuilt-20261130 \
  --f4-report local/evidence/f4-658-20261122/report.json \
  --n5-run local/evidence/tracker-n5-cloud-20261201/r1 \
  --reid local/evidence/tracker-n6-20261130/scores.json \
  --n3l-arms-report report/tracker/data/n3-l/arms_report.json \
  --out report/tracker/data/offline-smoothing
```

### 單元測試與修訂後驗證

```bash
PYTHONPATH=src python -m pytest tests/evaluation/test_tracker_offline_smoothing.py -q
git diff --check
```

- **已執行驗證（Codex，對應現行程式與測試）**：
  - 聚焦 `pytest`（`tests/evaluation/test_tracker_offline_smoothing.py`）：**7 passed**。
  - `git diff --check`：**passed**。
  - **未執行完整研究重跑**：未重新執行 `scripts/evaluation/tracker_offline_smoothing.py` 以重產 `report/tracker/data/offline-smoothing/summary.json`。

### 檔案與輸入 SHA-256

| 類型 | 路徑 | SHA-256 |
| --- | --- | --- |
| 程式（現行，review 修補缺口防呆後；未重跑完整研究） | `scripts/evaluation/tracker_offline_smoothing.py` | `1214e8dfef22e675b2988f56103c4c61c94dfb4c5b77a6e4b9cf8b5c6a6ac920` |
| 程式（歷史 v1.0，PR head `34ca9ac4c8c6eb20486f83bd060cdf03749d8047`；凍結 `summary.json` 之確切來源） | `scripts/evaluation/tracker_offline_smoothing.py` | `ff79f7fe2bd57e51aeb0d223add11562eb308dc60bbd128e69e69b204cf0fc7a` |
| 單元測試（現行，review 補 AST 與缺口回歸後；Codex 聚焦 pytest 7 passed） | `tests/evaluation/test_tracker_offline_smoothing.py` | `08051c2cabcf3503d05a2ea78087545ef883fe5803f078dd4b071815e256260f` |
| 單元測試（歷史 v1.0，PR head `34ca9ac4c8c6eb20486f83bd060cdf03749d8047`） | `tests/evaluation/test_tracker_offline_smoothing.py` | `4eedfd0850f7a1c01f7c4a18a6d8fbaa48576e0bea702773f8c5172c6e1c39ab` |
| 本文件（現行修訂版／歷史 v1.0 對照） | `docs/evaluation/TRACKER_OFFLINE_SMOOTHING_20261205.md` | 現行修訂版以目前 git 版本為準（不另列新雜湊）；歷史 v1.0（PR head `34ca9ac4c8c6eb20486f83bd060cdf03749d8047`）：`6f8ed17e04f7d8bf4cab9a5c5ce1b6d8b0d4e3fede4e88fe7703a9085de3214e` |
| 結果檔（repo，歷史凍結未改；產自 PR head `34ca9ac4c8c6eb20486f83bd060cdf03749d8047`） | `report/tracker/data/offline-smoothing/summary.json` | `1ebe94a67a123a1c9a3112a5018868695cf5a4785ca1c0b1e7c9bc14375e7f50` |
| 凍結 N3-L 參照 | `report/tracker/data/n3-l/arms_report.json` | `2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13` |
| LOCAL 輸入（pack） | `local/evidence/e8-pack-20261128/pack/MANIFEST.sha256` | `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be` |
| LOCAL 輸入（mac_index） | `local/evidence/e8-pack-20261128/mac_index.json` | `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a` |
| LOCAL 輸入（F4 報告） | `local/evidence/f4-658-20261122/report.json` | `90edd70194db3fc9127286a5a8aadb8774588ad42feba11b1bc731049b31825c` |
| LOCAL 輸入（N5 pairs） | `local/evidence/tracker-n5-cloud-20261201/r1/pairs.json` | `f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048` |
| LOCAL 輸入（N5 answers） | `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` |
| LOCAL 輸入（N5 apply） | `local/evidence/tracker-n5-cloud-20261201/r1/apply.json` | `cec1a3b19b20e260ef3efadb729993a8e18edb9d01d074727863bdb14bbbf247` |
| LOCAL 輸入（N6 分數） | `local/evidence/tracker-n6-20261130/scores.json` | `2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d` |
| LOCAL 輸入（GT 清單） | `gt_list_sha256`（E6 原始＋E3 重建） | `d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69` |
