# N3-L：等待雲端答案期間以本機 re-ID 當暫時證據（2026-12-01，追蹤架構 N3 延伸）

- Issue [#882](https://github.com/Polalalabear/amidst/issues/882)（上游 [#845](https://github.com/Polalalabear/amidst/issues/845)；延伸 [#876](https://github.com/Polalalabear/amidst/issues/876) N3，[`TRACKER_N3_20261201.md`](TRACKER_N3_20261201.md)；雲端答案 [#873](https://github.com/Polalalabear/amidst/issues/873) N5；re-ID 分數 [N6](TRACKER_N6_N5_20261130.md)）。
- 狀態：
  - **§0–§6 是預先登記**，逐字收錄 #882 本文，協調者 D473 確認。
  - 附註記錄預登之後、正式評分之前的事。
  - §7 之後是結果。正式重播與評分各只跑一次，之後沒有改任何規則。
- 全部是**探索性**分析，而且是**事後假設**（看過 N3-0lat 才提出）：
  - 同一批 28 段，沒有多重比較校正；
  - E3 GT 是重建檔（`gt_pinned_to_e8_r1: false`）。
- 0 付費：只重播 N5 快取與 N6 分數，不呼叫任何 API。身分一律 `UNCONFIRMED`。
- re-ID 是契約 §1 以外的評估組（D456）：只放在 `scripts/evaluation/`，不改 `src/`、前端或 8785。

---

上游 #845（追蹤架構）；延伸 #876 N3（PR #879，`claude/feat-tracker-n3` `66001b06`）；答案來源 #873 N5（PR #878）；re-ID 分數來源 N6（`docs/evaluation/TRACKER_N6_N5_20261130.md`，D459）。

**狀態：預先登記草稿，待協調者（Opus）確認。** 確認前不重播、不評分。0 USD、0 渲染、不呼叫任何 API、不送任何資料到外部服務。

**撰寫時點聲明**：2026-12-01 撰寫。撰寫者**已看過** N3 全部結果（#879 §9：主組 51.54%、N3-0lat 60.83%、oracle 53.85%、oracle-full 75.72%）、N5 結果（#878）與 N6 結果。本設計的動機就是 N3-0lat 的結果，所以是**事後提出的假設、同一批 28 段上的探索性檢驗**。寫預登時沒有跑任何 N3-L 推論，也沒有算任何 re-ID 分數在 N3 發問上的分布。

## 0. 問題

N3 的 oracle 分析顯示瓶頸是答案的覆蓋（80%）與延遲（p50 8.1 s；13.0% 的答案在段落結束後才到），不是答案品質。

**N3-L 問**：在等待雲端答案期間，用本機預訓練 re-ID（N6b，OSNet-AIN）的分數當**暫時證據**，雲端答案到達後以雲端 LR **取代**暫時證據（不疊加）。這樣降低「有效延遲」，能不能提高跟對率，而不增加錯人＋盲區誤鎖？

## 1. 設計

### 1.1 暫時 LR 的來源（不讀 GT、不在 N3-L 擬合任何東西）

- 分數：N6 推論端分數檔 `local/evidence/tracker-n6-20261130/scores.json`（SHA-256 `2d3bf1a6…920d`，`gt_read: false`），每個偵測框的 `L_reid`（`det_fields` 第 8 欄）。
- `L_reid` 是 N6 §6 的自監督校準結果：OSNet 餘弦相似度 vs. 參考圖。訓練對是 P1 跨鏡同 tick、**P2 同鏡隔 2 秒**（同一人），以及 N1 同鏡、N2 遠距（不同人）。用類別平衡的邏輯迴歸，**留一家族**，截到 ±ln 100。
- 參考圖與 N3 相同：`reference_of`，即 B1 第一個 `ACQUIRE` 的顯示框。
- 暫時 LR_temp = exp(`L_reid`(代表框))，**夾 [1/20, 20]**（與 N5／N3 同）。代表框與 N3 相同，取成員框中框高最大者。
- **不分箱**：直接用 N6 已凍結的連續校準值。理由：
  1. N5 的 K 對只有同 tick 跨鏡，已知和「參考圖 vs. 跨時間候選」的分布偏移（#878，`SAME_LOW` 13.8 vs. 4.2）。N6 的 P2 是同鏡跨時間，比較接近評估問題。
  2. 沿用凍結值，N3-L 不新增任何可調的校準參數。
- `L_reid` 為 null、無參考圖、`TOO_SMALL`（裁切 < 20 列）→ 不套暫時 LR（LR = 1）。
- 只讀分數檔的白名單：`cases[*].dets[key][7]`（`L_reid`）、`gt_read`、`identity`、`schema`。測試檢查推論端沒有讀其他欄位，也沒有匯入任何評分模組。

### 1.2 何時套用、何時撤回

- **發問 tick t_e 立即套用**：N3 在 t_e 依 §1.2 規則決定發問（1 Hz、前 3、p′_T ≥ 0.02）。對每個發問，在 t_e 把 LR_temp 乘進 r_Tj。套用機制就是 N3 的 0 延遲路徑：還原 t_e − 1 的快照，重做 t_e 的信念更新。
- 本機 re-ID 延遲假設為 0：分數已經先算好，OSNet CPU 單框約數十毫秒（N6 實測數字 `UNKNOWN`，列為限制）。
- **雲端答案到達 t_a**（N3 規則：實測延遲、取兩個順序的較大者、W = 150 tick）：把該證據 (t_e, 成員) 的 LR **改成**雲端 LR（撤回暫時 LR），還原 t_e − 1 的快照，重播到 t − 1，再算 t。這是 N3 §1.3 的同一個回溯機制，只是同一個鍵的值被覆寫。t 之前已輸出的列不改寫。
- 沒有雲端答案的發問，暫時 LR **一直留著**：`NOT_CACHED`（依組別，見 §2）、`NO_ANSWER`、`ARRIVES_AFTER_END`、`LATE_DROPPED`。
- 發問清單依「已併入所有暫時與已到達雲端 LR」的當下信念決定（同 N3）。所以 N3-L 的發問集合會和 N3 不同，快取命中率也會不同，照實報告。

### 1.3 `NOT_CACHED` 是否套用暫時 LR

**主組：套用，而且永久保留。** 理由：
1. 實際部署時，本機 re-ID 對每個發問都有分數。只在快取命中時才套用，等於用「雲端會不會回答」這個離線重播的人為條件去決定本機證據的有無。
2. 這同時測「補覆蓋」。

為了把兩種效果分開，加兩個描述組：只補 `NOT_CACHED`（純補覆蓋），以及只在等待期套用、`NOT_CACHED` 不套（純降低延遲）。

### 1.4 凍結

N1 參數（`PARAMS`、`EXACT_MAX_OBS`、`PRUNE_RATIO`）、N3 參數（`N3_PARAMS`：α = 1、1 Hz、前 3、0.02、20 列、W 150）、N5 LR 表（`apply.json` 的 `lr`）、N6 `L_reid` **全部凍結**。N3-L 只以子類別或參數擴充 `tracker_n3.py`，新增「暫時 LR 套用與覆寫」。

## 2. 組別

| 組 | 內容 | 入判定 |
| --- | --- | --- |
| B1 | 凍結 B1 | 基準 |
| N3 | #879 主組（決定性重產，列雜湊必須等於 `arms_report.json` 記錄值） | 對照 |
| **N3-L** | 每個非 `TOO_SMALL` 發問在 t_e 套 LR_temp；雲端答案到達時覆寫；沒有雲端答案的永久保留 | **主組** |
| N3-L-fill | 只對 `NOT_CACHED` 套 LR_temp（快取命中的等雲端，同 N3） | 描述：純補覆蓋 |
| N3-L-wait | 只對快取命中的發問在等待期套 LR_temp；`NOT_CACHED` 不套 | 描述：純降低延遲 |
| N3-L-stack | 雲端到達時**不撤回**：LR = LR_temp × LR_cloud | 敏感度，描述 |
| N3-L-half | LR_temp 改用 0.5 次方（N6 邏輯斜率陡，`HIGH` 過度自信，N6 §13） | 敏感度，描述 |
| 參照：N3-oracle、N3-0lat、N3-oracle-full | 引用 #879 §9.5 的數字，並在同一次評分重算確認相同 | 參照，只描述 |

## 3. 判準（定稿；門檻用精確分子分母）

逐 tick 評分，28 段，定義與 N3 §4 相同（`e3_scoring.classify`；錯人秒含錯鏡；盲區誤鎖 `false_lock_s`；跟對率以可見 tick 加權）。

### 3.1 主判定：N3-L 對 B1（同 N3 §4.1，含 D459）

| # | 條件 | B1 值 |
| --- | --- | --- |
| C1 | 錯人秒 ≤ 0.80 × B1 | ≤ 104.2 s |
| C2 | 同色混淆秒 < B1 | < 44.8 s |
| C3 | 跟對率 ≥ B1 − 2.0 個百分點 | ≥ 73.34% |
| C4 | 盲區誤鎖秒 ≤ B1 | ≤ 117.2 s |
| C5 | 錯人秒＋盲區誤鎖秒 ≤ B1 | ≤ 247.4 s |

判定：C1–C5 全過＝**有效**。C1–C3 全過但 C4 或 C5 不過，或 C4、C5 全過但 C1–C3 有不過＝**部分**。其餘＝**無效**。

### 3.2 暫時證據的價值：N3-L 對 N3

- **E1** 跟對率差（N3-L − N3）> 0，且 16 家族 cluster bootstrap 95% 區間下界 > 0（seed 660、2000 次，沿用 `cluster_bootstrap`）。
- **E2** 錯人＋盲區誤鎖不增加：（N3-L − N3）的（錯人秒＋盲區誤鎖秒）**點估計 ≤ 0 s**。另報 bootstrap 95% 區間與上界，但不入判定，理由是同批 28 段上要求上界 ≤ 0 等於要求證明減少。
- 措辭（照 D459）：
  - E1、E2 都過＝「暫時證據對 N3 有改善證據」。
  - E2 過、E1 點估計 > 0 但區間含 0＝「方向一致，未構成改善證據」。
  - E2 不過＝「以錯人或盲區誤鎖換跟對，不構成改善」。
  - 其餘＝「沒有改善」。

### 3.3 描述（不入判定）

- 失聯、錯鏡、決策點正確數、逐段與逐家族。
- 盲區誤鎖組成（鎖到誰、怎麼開始）。
- 暫時 LR 套用數、被雲端覆寫數、永久保留數（依原因）。
- LR_temp 與 LR_cloud 方向一致率：同一發問兩者都 > 1 或都 < 1（只用推論端數值，不看 GT）。
- 「暫時 LR 被撤回後顯示翻轉」的 tick 數。
- 描述組與參照組的同一批指標。

## 4. 閘門（實作後、看任何成效前）

- 沿用 N3 的 A2–A7、A10、A11、A13，以及評分端 G0a–G0d。
- **A12-L**：LR_temp 全部強制為 1 時，N3-L 的 28 段輸出列與信念紀錄**逐位元等於 N3 主組**（用真實 N5 快取）。另用 null 與 mock 來源各跑一次。A12-L 在讀入任何 `L_reid` 之前先過。
- **A14**：每個 LR_temp 只在其 t_e 生效，被覆寫後該鍵的值等於雲端 LR。stack 組另檢查乘積。
- A12-L 與 N3 重產雜湊先貼 issue。依 D469 的前例，另貼不讀 GT 的暫時 LR 覆蓋計數（發問數、有 `L_reid` 數），之後才正式重播與評分。正式重播與評分各只跑一次（各跑兩次核對決定性）。

## 5. 預先聲明的限制

- **事後假設**：本設計是看過 N3-0lat（60.8%）才提出，同一批 28 段，沒有多重比較校正。結果只能當探索性證據；確認需要新場景（步驟 6）。
- **N6 re-ID 鑑別力不足**：單點 AUC T 對 A 0.625、T 對 B 0.743，未達 0.80（D459）。N6 閉迴路中外觀組讓盲區誤鎖變多（117 → 169–190 s）。暫時 LR 很可能在同色 A 上給錯方向的證據；E2 就是為此設的。
- N6 校準斜率陡（`L_reid` 由餘弦以 w1 ≈ 16.7 放大），夾 [1/20, 20] 之後仍可能過度自信（N3-L-half 描述）。
- 暫時 LR 與雲端 LR 都是外觀證據，兩者相關。stack 組的乘法假設獨立，必然過度自信，只當敏感度。
- 本機 re-ID 延遲假設為 0，沒有實測。合成影像、MSMT17 預訓練模型沒有微調，不能外推。
- 快取是依 N1 軌跡抽的，N3-L 偏離越多，雲端覆蓋越低。主組由暫時 LR 補上，所以主組的結果混合了「補覆蓋」和「降延遲」兩個效果，分解看 fill／wait 兩個描述組。
- GT 只在評分端（E3 重建檔，`gt_pinned_to_e8_r1: false`）。身分 `UNCONFIRMED`。re-ID 是契約 §1 外的評估組（D456），只在 `scripts/evaluation/`，不進 `src/`、demo 不用。

## 6. 費用與產出

- 費用：**0 USD**。只重播 N5 快取與 N6 分數，不呼叫 API，ApiGuard 帳本不變。
- 產出：
  - `scripts/evaluation/tracker_n3_reid.py`（推論端）、`tracker_n3_reid_eval.py`（評分端，重用 `tracker_n3_eval`）；
  - `tests/evaluation/test_tracker_n3_reid.py`；
  - `docs/evaluation/TRACKER_N3_REID_20261201.md` 與 `docs/evaluation/tracker_n3_reid_20261201/` 摘要 JSON。
- 分支 `claude/feat-tracker-n3-reid`，從 `claude/feat-tracker-n3` 拉出。push 與開 PR 前先回報協調者。屬影響推論輸入的複雜程式碼：Codex CLI 審查（D450），Opus 裁定。不合併。

（Claude Opus 5.5 / medium，N3-L 子 session）



---

## 附註（預登之後、正式評分之前；時間順序）

1. **D473 確認（2026-12-01）**：照草稿實作與重播。補充兩點：
   - 限制段要明寫 N6 re-ID 單點 AUC 未達 0.8（D459）；
   - E2 只看點估計是寬鬆條件，報告要同時列上界。上界 > 0 時，措辭不宣稱「不增加錯人」。

   兩點都已照做（§5、§9 與評分端 `summary`）。
2. **實作**（`95d89947`）：
   - 檔案：
     - 推論端 `scripts/evaluation/tracker_n3_reid.py`：子類別 `N3LTracker`，覆寫 `_ask`、`_accept`、`_lr_vector`；
     - 評分端 `scripts/evaluation/tracker_n3_reid_eval.py`：重用 `tracker_n3_eval` 的 oracle 與 `versus_n1`；
     - 測試 `tests/evaluation/test_tracker_n3_reid.py`：19 項合成資料測試。
   - 實作細節（不改預登規則）：
     - 暫時 LR 走 N3 的 0 延遲路徑：在 t_e 還原 t_e − 1 的快照，重做 t_e 的信念更新。
     - 雲端 LR 存在 N3 原有的 `arrived`，暫時 LR 另存在 `temp`。取用順序：有雲端用雲端；stack 組用兩者乘積；沒有雲端用暫時 LR。
     - wait 組的「快取命中」包含 `ANSWERED`、`ARRIVES_AFTER_END`、`LATE_DROPPED`、`NO_ANSWER`。
3. **A12-L**（讀任何 `L_reid` 之前；[#882 留言](https://github.com/Polalalabear/amidst/issues/882#issuecomment-7301114979)）：暫時 LR 強制為 1 時，5 個 N3-L 組在 null、mock、真實 N5 快取三種來源下，都 28/28 段逐位元等於 N3（輸出列與信念紀錄）。真實快取下的 N3 列雜湊是 `c2d30b83…f4a154`。
4. **暫時 LR 計數**（不讀 GT、不看輸出列；[#882 留言](https://github.com/Polalalabear/amidst/issues/882#issuecomment-7301272534)）：
   - 主組發問 1,375 次，全部有 `L_reid`；
   - 雲端命中 1,029 次（0.748），`NOT_CACHED` 346 次。
   - **揭露**：正式重播的推論端和計數同時在背景啟動。貼出計數之前沒有讀任何重播輸出。
5. **與預登的偏離**：§3.3 的描述量「暫時 LR 被撤回後顯示翻轉的 tick 數」**沒有實作**，報告中列為 `NOT COMPUTED`。

## 7. 執行與閘門

- 推論端 `--entry arms` 共 7 組（N3、N3-0lat、5 個 N3-L 組），每組跑兩次，全部逐位元相同；A2–A7 格式、A10 因果、A14 都是 0 失敗。
- 評分端閘門：
  - G0a：pack 2,872 個檔案核對雜湊；
  - G0b：B1 重播 28/28 段相同；
  - G0c：B1 加總等於 E8 r1 表；
  - G0d：E3 16 段等於凍結的 F4 報告。
- **N3 與 N3-0lat 重產 28/28 段，逐段雜湊等於 #879 的 `arms_report.json`**。N3-oracle 與 N3-oracle-full 在評分端重算，數字和 #879 §9.5 相同。
- GT：E3 用重建檔、E6 用原檔，`gt_pinned_to_e8_r1: false`。

## 8. 結果

### 8.1 主判定：N3-L 對 B1（§3.1）

判定：**部分（PARTIAL）**。C1、C2、C4、C5 通過，**C3 沒過**（68.11% < 73.34%，差 5.2 個百分點）。

| # | 條件 | B1 | N3（對照） | **N3-L** | 結果 |
| --- | --- | ---: | ---: | ---: | --- |
| C1 | 錯人秒 ≤ 104.2 s | 130.2 | 76.2 | **58.2** | 通過 |
| C2 | 同色混淆秒 < 44.8 s | 44.8 | 21.0 | **21.0** | 通過 |
| C3 | 跟對率 ≥ 73.34% | 75.34% | 51.54% | **68.11%** | **未通過** |
| C4 | 盲區誤鎖秒 ≤ 117.2 s | 117.2 | 40.0 | **40.6** | 通過 |
| C5 | 錯人＋盲區誤鎖 ≤ 247.4 s | 247.4 | 116.2 | **98.8** | 通過 |

描述（不入判定）：

| 量 | N3-L | 對照 |
| --- | --- | --- |
| 失聯秒 | 289.4 s | N3 452.0 s |
| 錯鏡秒 | 36.8 s | — |
| 決策點正確 | 68／116 | N3 49、B1 62 |
| 錯人秒下降比例（對 B1） | 55.3%（16 家族 bootstrap 95% 區間 46.2%–62.2%） | — |
| （錯人＋盲區誤鎖）N3-L − B1 | −148.6 s（區間 −316.6 至 −23.4 s） | — |

### 8.2 暫時證據的價值：N3-L 對 N3（§3.2）

| 量 | 值 | 判準 |
| --- | --- | --- |
| E1 跟對率差（N3-L − N3） | **+16.57 個百分點**，16 家族 bootstrap 95% 區間 **+6.88 至 +23.53** | 下界 > 0：**通過** |
| E2（錯人＋盲區誤鎖）差，點估計 | **−17.4 s**（錯人 −18.0 s、盲區誤鎖 +0.6 s） | ≤ 0：**通過** |
| E2 的 95% 區間（只報告） | **−48.0 至 +7.6 s** | 上界 > 0 → 不宣稱「不增加錯人」 |
| 新增跟對秒 | +180.6 s | — |

### 8.3 總判定（D459、D473 措辭）

**依預登門檻部分；暫時證據對 N3 有改善證據。**

- 錯人＋盲區誤鎖的點估計減少 17.4 s，但 95% 區間上界 +7.6 s > 0，所以**不宣稱「不增加錯人」**。
- 這是同一批 28 段上的事後假設探索性結果，沒有多重比較校正，GT 為重建檔。
- 對 B1 來說，C3 仍未過。

### 8.4 描述組與參照（不入判定）

| 組 | 跟對率 | 錯人 s | 同色混淆 s | 盲區誤鎖 s | 合計 s | 失聯 s | DP／116 | 對 N3：跟對率差（95% 區間） | 對 N3：合計差 s（95% 區間） | 依 §3.2 措辭 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |
| B1 | 75.34% | 130.2 | 44.8 | 117.2 | 247.4 | 138.4 | 62 | — | — | — |
| N1 | 42.20% | 99.6 | 26.4 | 39.0 | 138.6 | 530.4 | 48 | — | — | — |
| N3（對照） | 51.54% | 76.2 | 21.0 | 40.0 | 116.2 | 452.0 | 49 | — | — | — |
| **N3-L（主）** | **68.11%** | **58.2** | **21.0** | **40.6** | **98.8** | **289.4** | **68** | **+16.6（+6.9, +23.5）** | **−17.4（−48.0, +7.6）** | 有改善證據 |
| N3-L-fill（純補覆蓋） | 53.21% | 66.8 | 17.0 | 33.6 | 100.4 | 443.2 | 59 | +1.7（−2.0, +4.0） | −15.8（−46.0, +1.6） | 方向一致，未構成證據 |
| N3-L-wait（純降延遲） | 63.34% | 55.8 | 15.6 | 30.6 | 86.4 | 343.8 | 61 | +11.8（+3.9, +17.8） | −29.8（−82.2, +5.0） | 有改善證據 |
| N3-L-stack（不撤回） | 67.98% | 58.4 | 14.0 | 43.2 | 101.6 | 290.6 | 69 | +16.4（+7.4, +22.7） | −14.6（−44.2, +10.4） | 有改善證據 |
| N3-L-half（LR_temp^0.5） | 64.13% | 52.4 | 21.0 | 36.8 | 89.2 | 338.6 | 67 | +12.6（+3.8, +19.3） | −27.0（−72.8, +6.2） | 有改善證據 |
| 參照：N3-0lat | 60.83% | 94.0 | 24.8 | 50.0 | 144.0 | 333.0 | 64 | +9.3（+6.3, +13.6） | +27.8（−12.8, +75.0） | 以錯誤換跟對 |
| 參照：N3-oracle | 53.85% | 72.0 | 21.4 | 55.4 | 127.4 | 431.0 | 55 | +2.3（−2.5, +5.7） | +11.2（−7.4, +35.0） | 以錯誤換跟對 |
| 參照：N3-oracle-full | 75.72% | 21.4 | 4.6 | 17.2 | 38.6 | 243.2 | 80 | +24.2（+10.8, +35.6） | −77.6（−197.6, −2.8） | 有改善證據 |

說明：

- 「對 B1」：所有 N3-L 組都是 C1、C2、C4、C5 通過，C3 不過；只有 oracle-full 五條全過。
- 所有組 E2 的區間上界都 > 0，只有 oracle-full 例外。
- N3-L 對 N1（描述，N3 §4.2 的 D1、D2）：跟對率 +25.9 個百分點（區間 +18.8 至 +29.0），新增（錯人＋盲區誤鎖）−39.8 s，D1、D2 都過。

暫時 LR 統計（推論端數值，不看 GT）：

- 主組套用 1,375 次：
  - 被雲端覆寫 867 次；
  - 永久保留 508 次（`NOT_CACHED` 346、段落結束後才到 162）。
- 被覆寫的 867 對中，暫時 LR 與雲端 LR 方向一致（都 > 1 或都 < 1）664 對（76.6%），方向相反 203 對（23.4%）。

盲區誤鎖組成（N3-L，40.6 s）：

- 鎖到誰：A 70.4%、B 17.2%、`TARGET_NEAR` 9.9%、沒有人 2.5%；
- 怎麼開始：`AFTER_GAP` 67.5%、`FROM_WRONG` 28.1%、`CARRIED` 4.4%。

N3 的盲區誤鎖鎖到 A 的比例是 64.5%。

## 9. 讀法（本文的解讀，不是預登判定）

**有效延遲是主要瓶頸，降下來確實有幫助。**

- 純降延遲的 wait 組比 N3 多 +11.8 pt，純補覆蓋的 fill 組只多 +1.7 pt（區間含 0）。兩者都做的主組多 +16.6 pt，大於兩組之和。可能的原因是：等待期改對的信念，讓之後的發問落在快取外的配對上，這時 fill 才有作用。
- N3-L（68.1%）高於「延遲歸 0、只用雲端答案」的 N3-0lat（60.8%），也高於同遮罩的完美答案 N3-oracle（53.9%）。原因是 N3-L 對每個發問都有證據：快取外的 346 次和段落結束後才到的 162 次，都由本機分數補上。

**re-ID 單點分不開同色的人，閉迴路卻沒有變差。**

- N6 re-ID 單點 AUC 未達 0.8（T 對 A 0.625、T 對 B 0.743，D459）。暫時 LR 有 23.4% 和雲端方向相反。
- 但 N3-L 的錯人秒比 N3 少 18.0 s，盲區誤鎖只多 0.6 s。和 N6 把 re-ID 接進 B1 的結果不同：那裡盲區誤鎖從 117 增加到 169–190 s。
- 合理的解釋是：在 N1 的聯合指派裡，運動模型與互斥限制了錯誤外觀證據的作用，LR 只能在運動上可行的候選之間重新分配機率。這個解釋**沒有被直接檢驗**。
- 而且 E2 的區間上界是 +7.6 s，同批 28 段**不能排除錯人或盲區誤鎖增加**。

**撤回比不撤回略好，但差距很小。**

- stack 組的跟對率幾乎相同（67.98%），盲區誤鎖多 2.6 s（43.2 vs. 40.6）。
- half 組錯誤合計最低（89.2 s），但跟對率低 4 pt。
- 這些都只是描述，不改主組。

**C3 仍未過，差 5.2 pt。**

- oracle-full（75.7%）可以過，所以本設計下 C3 不是結構上達不到。
- 剩下的差距來自外觀證據品質（暫時 LR 與雲端 LR 都不完美），以及段落開頭與失聯期間沒有候選可問。
- 要確認「本機 re-ID 暫時證據＋雲端取代」能過 C3，需要另立預登並在新場景評估（步驟 6），不能在這 28 段上調參數。

**部署面（不在本次範圍）。**

- 本機 re-ID 讓雲端答案主要扮演「事後校正」，降低對雲端延遲與速率上限的依賴。N3-queue 被排隊抵銷的問題（N3 §9.7）可能因此緩和，但本次沒有重跑排隊組。
- 本機 re-ID 的實際延遲沒有量。

## 10. 限制（預登 §5 之外，依實際執行補充）

- **N6 re-ID 單點 AUC 未達 0.8**（T 對 A 0.625、T 對 B 0.743；D459）。本次的改善不能歸因於「re-ID 分得開 T／A／B」。
- E2 只看點估計，是寬鬆條件；所有 N3-L 組的錯誤合計差，95% 區間上界都 > 0（+1.6 至 +10.4 s）。
- 暫時 LR 改變了發問集合，雲端覆蓋率從 0.803 降到 0.748。也就是說，N3-L 讓雲端答案用得更少，靠本機分數補上。
- 推論端正式重播和計數同時啟動（附註 4）；§3.3 的「撤回後顯示翻轉 tick 數」沒有算（附註 5）。
- re-ID 分數的參考圖與 N3 相同（B1 取得時的框），取得錯誤會傳下去。

## 11. 重現與 LOCAL 產物

```bash
PYTHONPATH=src python scripts/evaluation/tracker_n3_reid.py --entry A12L --pack local/evidence/e8-pack-20261128/pack \
  --n5-run local/evidence/tracker-n5-cloud-20261201/r1 --report <a12l.json>
```

```bash
PYTHONPATH=src python scripts/evaluation/tracker_n3_reid.py --entry counts --pack local/evidence/e8-pack-20261128/pack \
  --n5-run local/evidence/tracker-n5-cloud-20261201/r1 --reid local/evidence/tracker-n6-20261130/scores.json --report <counts.json>
```

```bash
PYTHONPATH=src python scripts/evaluation/tracker_n3_reid.py --entry arms --pack local/evidence/e8-pack-20261128/pack \
  --n5-run local/evidence/tracker-n5-cloud-20261201/r1 --reid local/evidence/tracker-n6-20261130/scores.json \
  --out local/evidence/tracker-n3-reid-20261201/arms
```

```bash
PYTHONPATH=src python scripts/evaluation/tracker_n3_reid_eval.py --pack local/evidence/e8-pack-20261128/pack \
  --mac-index local/evidence/e8-pack-20261128/mac_index.json --gt-dir local/evidence/e3-gt-rebuilt-20261130 \
  --gt-dir local/evidence/e6-formal-20261127 --allow-rebuilt-gt --f4-report local/evidence/f4-658-20261122/report.json \
  --n5-run local/evidence/tracker-n5-cloud-20261201/r1 --n3-arms-report local/evidence/tracker-n3-20261201/arms/arms_report.json \
  --arms-dir local/evidence/tracker-n3-reid-20261201/arms --out local/evidence/tracker-n3-reid-20261201/eval
```

```bash
PYTHONPATH=src python -m pytest tests/evaluation/test_tracker_n3_reid.py tests/evaluation/test_tracker_n3.py tests/evaluation/test_tracker_n1.py -q
```

執行時間（本機 CPU）：A12L 約 31 分鐘、arms 約 25 分鐘。

| 產物 | 位置 | SHA-256 | 可重產 |
| --- | --- | --- | --- |
| N5 回答快取（輸入） | LOCAL `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` | 不可（付費回答） |
| N6 re-ID 分數（輸入） | LOCAL `local/evidence/tracker-n6-20261130/scores.json` | `2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d` | 可（N6 推論步） |
| N3 arms 報告（輸入，重產比對） | LOCAL `local/evidence/tracker-n3-20261201/arms/arms_report.json` | `cf3490bf7996c0f53cb073a69cfcee6f3bf3a50175da434257e72859a51d9138`（repo 內同名檔是另一版本，雜湊 `d6650857…eaa3d`） | 可 |
| N3-L 逐 tick 輸出（7 組 × 28 段 rows 與 log，18 MB） | LOCAL `local/evidence/tracker-n3-reid-20261201/arms/` | `6627bc041485a6c4c0882b15541233c79d9bc7009939c54b4331f79919c9c220`（`arms_report.json`） | 可（決定性） |
| 評分 | `docs/evaluation/tracker_n3_reid_20261201/entry_b.json`（同 LOCAL `…/eval/entry_b.json`） | `05090a75ae839ef667978852756eb12dc32a79fee67de7259edec0227d046810` | 可 |
| A12-L | `docs/evaluation/tracker_n3_reid_20261201/a12l.json` | `e7371a64421eea09f5cbd0192a6ac8d96dc887ee4725bc2efd0cd4ea3a979956` | 可 |
| 暫時 LR 計數 | `docs/evaluation/tracker_n3_reid_20261201/counts.json` | `d9bceeae51a046f8eea42db5395d2c045e8224966d00d99dc6212240c9fa1478` | 可 |

（Claude Opus 5.5 / medium，N3-L 子 session）
