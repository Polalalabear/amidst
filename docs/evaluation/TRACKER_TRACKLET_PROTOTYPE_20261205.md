# M3-a（#925）：Tracklet 單次查詢證據傳播與 ByteTrack 低分框保留離線原型

- 對應 Issue：[#925](https://github.com/Polalalabear/amidst/issues/925)（M3-a，0 USD 離線原型）
- 日期：2026-12-05
- 身分聲明：本報告所有追蹤與比對結果之人物身分維持 **`UNCONFIRMED`**（工程展示與研究探索，非身分確認或物理安全驗收）。
- 版本與來源聲明：本報告所載全部 28 段實測數據均抄錄自歷史凍結 v1.0 結果檔 `report/tracker/data/tracklet-prototype/summary.json`（SHA-256 `f8269c43032f633b1b6057b20ebe977d7095c27878fd6cc5093589db2c497b26`，精確產出來源為歷史 PR head commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`）。#932 審查修訂僅更新程式、測試與文件（現行修訂文件以 git 版本為準，不另列新文件雜湊），未執行 28 段完整研究重跑，僅由 Codex 執行 focused pytest（`9 passed`）與 `git diff --check` 通過；現行新版程式碼及其日後重跑輸出應與上述歷史凍結摘要明確區分。
- 探索性與 GT 聲明：本實驗屬**探索性（exploratory）**離線評估，重用同一組 28 段凍結測試集，未做多重比較校正；其中 E3 的 16 段採用重建 GT（`gt_pinned_to_e8_r1: false`，`gt_source: "rebuilt"`，GT 清單 SHA-256 `d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69`）。所有推論端程式（`OnlineTrackletBuilder`、`TrackletN3LTracker`、`ByteTrackN3LTracker`）嚴格隔離 GT（`gt_read: false`），GT 僅於推論完成後用於計分與分數分布稽核。

## 五句結論

1. **基準門檻精確重現**：本原型在 28 段凍結測試集上以 0 美元、0 次付費 API 呼叫，精確重現凍結 N3-L（`tau=0.5`）的逐格成績（跟對率 **68.11%**、錯人 **58.2 s**、盲區誤鎖 **40.6 s**、錯人＋盲區誤鎖 **98.8 s**、失聯 **289.4 s**、查詢數 **1,375**）。
2. **Tracklet 去重可大幅削減 API 查詢量，但伴隨誤鎖上升與長 tracklet 過期權衡**：凍結版 `tracklet_dedup` 採用歷史「每條未斷裂 tracklet 僅查一次」策略（`dedup_expiry_ticks=None`，單相機 `IoU >= 0.35` 且 `ground_xy <= 1.2 m` 連續 tracklet 不重複查雲端，改傳播 `0.85/s` 衰減 log-LR 最多 5 s / 25 ticks），將 API 查詢量由 1,375 降至 **508（-63.05%）**，在 `tau=0.5` 時跟對率微升至 **69.65%**（+1.54 pt，16 家族 bootstrap 95% CI `[-1.89, +5.89]` pt）、失聯減少 28.0 s，但錯人＋盲區誤鎖同步上升至 **130.0 s**（+31.2 s，CI `[-7.6, +92.6]` s）；同時，長度超過 5 s 的 4.47% tracklet（最長 148 ticks）在 25 ticks 後會失去傳播證據但仍被抑制查詢（見 §2 過期權衡）。
3. **不中斷查詢的 Tracklet 證據延續有效打擊查詢間隙失聯，惟仍具誤鎖代價**：`tracklet_persist_no_dedup`（保留原本查詢並沿 tracklet 傳播 `0.85/s` 衰減 log-LR 最多 3 s）在 `tau=0.5` 時將失聯由 289.4 s 大幅降至 **207.8 s（-81.6 s，CI `[-161.2, -10.2]` s）**、跟對率提升至 **74.39%（+6.28 pt，CI `[+0.40, +9.62]` pt）**，但錯人＋盲區誤鎖亦增至 **130.4 s**（+31.6 s，CI `[-0.8, +84.2]` s），與遞迴貝氏濾波器中逐 tick 重複乘入同一證據可能放大錯誤鎖定之機制相符。
4. **凍結資料集的低分偵測框含大量真目標，不宜直接丟棄**：全部 39,461 個偵測框中，**41.11%（16,222）** 分數 `< 0.35`、**31.80%（12,550）** 分數 `< 0.25`，但 `< 0.25` 與 `0.25–0.35` 兩區間內分別有 **30.92%（3,881）** 與 **25.03%（919）** 落在目標人物 `T` 上，合計佔全體目標框的 **38.1%（4,800 / 12,597）**。
5. **兩階段 ByteTrack 關聯在凍結離線快取回放下未勝過單階段聯合關聯，惟受快取命中下降干擾**：直接丟棄 `< 0.35` 或 `< 0.25` 框會使跟對率降至 67.25%／65.74% 且錯人增加；改用 ByteTrack 兩階段關聯（高分優先匹配並獨占 birth、低分僅救援未匹配既有軌跡且不產生 birth）在 `_belief_step` 呼叫累計中阻擋 8,483–12,675 次低分 birth（含重播與 `_accept` 後重跑，非唯一事件數）並略微挽回跟對率（67.56%／66.81%），錯人＋盲區誤鎖仍高於凍結 N3-L（119.6 s／155.4 s vs 98.8 s）。然而拆分觀測鍵值使 N5 雲端快取命中由 867 降至 523／508，與關聯結構效應彼此混淆；在缺乏快取控制消融前，Stage 1 搶先匹配是否削弱多目標互斥性僅列為待驗證假說。

---

## 1. 實驗設計與門檻檢查（Gate Check）

- 實作腳本：`scripts/evaluation/tracker_tracklet_prototype.py`（獨立腳本，未修改任何既有的 SHA 鎖定腳本；#932 現行修訂版 SHA-256 `a77227a5a436820a36dfe2b9747106265847635a5ad9e15ea003a087bd71c794`，產出凍結 `summary.json` 之歷史 v1.0 版位於 commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`）。
- 單元測試：`tests/evaluation/test_tracker_tracklet_prototype.py`（#932 現行修訂版 SHA-256 `a8e7005746512a4bbd86f4e786252d0b38625eff62566d98a22ed405bbeb6072`，涵蓋 tracklet 連續性與斷裂條件、查詢去重計數與衰減公式、超過 25 ticks 長 tracklet 之歷史一次政策與可選過期回歸、重播／`_accept` 重跑對診斷呼叫計數之影響、低分框禁止 birth、中性設定基準護欄 bit-identical 驗證、推論端 GT 隔離靜態稽核、以及全組決定性；Codex 已執行 focused pytest `9 passed` 且 `git diff --check` 通過）。
- 門檻驗證結果（歷史凍結 v1.0 執行紀錄詳見 `report/tracker/data/tracklet-prototype/summary.json`，精確來源為歷史 PR head commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`）：
  - `G0a`：E8 pack 2,872 檔 SHA-256 驗證通過（`e55638ad…`）。
  - `G0c`：B1 凍結總計精確一致（`follow_rate=0.7534`, `wrong_person_s=130.2`, `false_lock_s=117.2`, `lost_s=138.4`）。
  - **凍結 N3-L（`tau=0.5`）重現**：`follow_rate=0.6811`（3,712 / 5,450 ticks）、`wrong_person_s=58.2 s`（291 ticks）、`blind_fl_s=40.6 s`（203 ticks）、`wrong_plus_blind_fl_s=98.8 s`、`lost_s=289.4 s`（1,447 ticks）、`query_count=1375`（另 `TOO_SMALL=51`），全數精確一致。
  - **決定性檢查**：`tracklet_dedup_tau0.5` 與 `bytetrack_0.35_tau0.5` 重跑輸出位元組完全一致（`true`）。
  - **中性設定基準護欄（#932 審查修訂新增）**：現行 `tracker_tracklet_prototype.py` 與單元測試已新增 `check_neutral_baseline_guards`（驗證 `mode='none'`、`mode='dedup'` 搭配 `max_age_ticks=0, dedup_expiry_ticks=0`、以及 `ByteTrackN3LTracker` 在 `mode='bytetrack'`／`mode='drop'` 搭配 `low_thresh=0.0` 時與凍結 N3-L 位元組完全一致），以防止複製邏輯漂移被誤判為實驗效應。該護欄與 #932 回歸測試已通過 Codex focused pytest（`9 passed`，`git diff --check` 通過）；本次修訂未執行 28 段完整研究重跑，故凍結 `summary.json` 維持歷史 v1.0 原貌（不包含 #932 新版程式輸出）。

### 線上單相機 Tracklet 統計（推論端，零 GT）

條件：同相機相鄰 tick（`t - 1 -> t`），`IoU >= 0.35` 且 `ground_xy` 歐氏距離 `<= 1.2 m`，以 `(-IoU, dist, prev_tid, cur_did)` 決定性一對一貪婪配對。

| 指標 | 數值 |
| --- | --- |
| 具 `ground_xy` 偵測框總數 | 39,461 |
| 線上 Tracklet 總數 | 8,704 |
| 平均長度 | 4.53 ticks（0.91 s） |
| 中位數 / P90 / 最長長度 | 1 / 9 / 148 ticks |
| 落在多 tick（`>1`）tracklet 的偵測比例 | 86.92% |
| 長度超過 5 s（`>25` ticks）的 tracklet 比例 | 4.47% |

---

## 2. Part 1：Tracklet 證據延續與單次查詢去重結果

對照組為凍結 1 Hz `N3-L`（`tau=0.5` 與 `tau=0.2`）：
- `tracklet_dedup`（凍結版歷史策略 `dedup_expiry_ticks=None`）：同一未斷裂 tracklet 一旦取得雲端回答或暫時 Re-ID 回答即在該 tracklet 整個生命週期內不再重複查詢雲端，改將既有證據之 log-LR 以 `0.85/s` 衰減並向前傳播最多 5 s（25 ticks）；雲端回答抵達後透過既有回溯重播取代暫時 Re-ID。
- `tracklet_persist_no_dedup`：保留原本 1 Hz 查詢機制，將已抵達證據（雲端優先，否則暫時 Re-ID）沿連續 tracklet 以 `0.85/s` 衰減傳播最多 3 s（15 ticks），以直接縮小查詢間隙（63% 失聯主因）。

### 全體 28 段指標總表（Part 1）

| Arm | `tau` | Follow Rate | Wrong (s) | Blind FL (s) | Wrong + FL (s) | Lost (s) | Queries | Query 減少率 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `N3-L_tau0.5`（凍結基準） | 0.5 | **68.11%** | 58.2 | 40.6 | **98.8** | 289.4 | 1,375 | 0.00% |
| `tracklet_dedup_tau0.5` | 0.5 | 69.65% | 69.4 | 60.6 | 130.0 | 261.4 | **508** | **-63.05%** |
| `tracklet_persist_no_dedup_tau0.5` | 0.5 | **74.39%** | 71.4 | 59.0 | 130.4 | **207.8** | 1,296 | -5.75% |
| `N3-L_tau0.2`（凍結基準） | 0.2 | 76.86% | 92.0 | 66.6 | 158.6 | 160.2 | 1,375 | 0.00% |
| `tracklet_dedup_tau0.2` | 0.2 | 75.49% | 102.6 | 85.6 | 188.2 | 164.6 | **508** | **-63.05%** |
| `tracklet_persist_no_dedup_tau0.2` | 0.2 | **77.80%** | 85.2 | 79.0 | 164.2 | **156.8** | 1,296 | -5.75% |

### 相對同 `tau` 凍結 N3-L 之 16 家族 Cluster Bootstrap 95% CI（Part 1）

| 比較 | Δ Follow Rate (pt) [95% CI] | Δ Wrong+FL (s) [95% CI] | Δ Lost (s) [95% CI] |
| --- | --- | --- | --- |
| `tracklet_dedup_tau0.5` − `N3-L_tau0.5` | +1.54 `[-1.89, +5.89]` | +31.2 `[-7.6, +92.6]` | -28.0 `[-57.0, -5.0]` |
| `tracklet_persist_no_dedup_tau0.5` − `N3-L_tau0.5` | **+6.28 `[+0.40, +9.62]`** | +31.6 `[-0.8, +84.2]` | **-81.6 `[-161.2, -10.2]`** |
| `tracklet_dedup_tau0.2` − `N3-L_tau0.2` | -1.38 `[-3.43, +2.98]` | +29.6 `[-10.2, +99.4]` | +4.4 `[-16.4, +31.2]` |
| `tracklet_persist_no_dedup_tau0.2` − `N3-L_tau0.2` | +0.94 `[-3.63, +2.89]` | +5.6 `[-24.0, +49.2]` | -3.4 `[-33.6, +25.4]` |

**機制判讀**：
1. `tracklet_dedup` 跳過了 852 次重複查詢（1,375 → 508，削減 **63.05%**），顯示單相機連續 tracklet 去重對壓低雲端 VLM 呼叫成本具明顯潛力。
2. 然而，在遞迴貝氏濾波器中於每個 5 Hz tick 持續乘入衰減後的 log-LR（`propagated_applied` 呼叫累計達 16,209–28,337 次；該計數位於 `_lr_vector` 內，包含回溯重播與 `_accept` 後重跑，屬**呼叫次數而非唯一 tick 事件數**），等效於將同一份視覺回答重複獨立計入多次，因此雖然顯著縮減失聯（-28.0 s 至 -81.6 s），卻也與單次錯誤的暫時 Re-ID 或雲端回答被放大成持續鎖定之現象相符（盲區誤鎖增加 18.4–20.0 s）。後續設計應將「查詢去重」與「貝氏重複乘法」解耦（例如僅於查詢間隙施予小權重或維護 tracklet 層級單次後驗而非逐格累乘）。
3. **長 Tracklet 過期權衡（Expiry Tradeoff）**：為維持與凍結 `summary.json` 一致，程式預設保留歷史「每條 tracklet 僅查一次」政策（`dedup_expiry_ticks=None`），但傳播 log-LR 於 `max_age_ticks=25`（5.0 s）截斷；由於 4.47% 的 tracklet 長度超過 25 ticks（最長 148 ticks / 29.6 s），這些長軌跡在 5 s 後會完全失去傳播證據卻仍被抑制查詢。程式已提供可選參數 `dedup_expiry_ticks`（例如設為 `25` 令 `answered_tracklets` 於 `t_max_age` 過期重查，並以 >25 ticks 單元回歸測試覆蓋），可消除 5 s 後證據空白，但會增加長 tracklet 的雲端查詢量；該過期選項尚未於 28 段凍結資料集重跑實測，故本報告未編造其 28 段指標。

---

## 3. Part 2：低分框分布稽核與 ByteTrack 兩階段關聯敏感度

### 凍結 Pack 偵測分數分布與 GT 標籤稽核（39,461 框）

- `dets` 分數分位數：`min = 0.0500`、`p5 = 0.0826`、`p10 = 0.1538`、`p25 = 0.2035`、`p50 = 0.5285`、`p75 = 0.8360`、`max = 0.9479`。
- 低分框占比：`< 0.25` 佔 **31.80%（12,550 框）**；`< 0.35` 佔 **41.11%（16,222 框）**；`< 0.50` 佔 **48.63%（19,190 框）**。

| 分數區間 (`dets.score`) | 總框數 | 目標 `T` | `T` 占比 | 干擾者 `A` | 干擾者 `B` | 異色 `C` | 背景 `NONE` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `< 0.25` | 12,550 | 3,881 | **30.92%** | 2,528 | 897 | 3,131 | 2,113 |
| `0.25 – 0.35` | 3,672 | 919 | **25.03%** | 1,005 | 164 | 1,391 | 193 |
| `>= 0.35` | 23,239 | 7,797 | 33.55% | 6,475 | 4,383 | 3,859 | 725 |

> 關鍵發現：`< 0.35` 區間合計包含 **4,800 個目標人物 `T` 的真實偵測框（佔全體 `T` 框 12,597 個的 38.1%）**，且 `NONE`（純背景誤檢）僅佔 `< 0.25` 的 16.8% 與 `0.25–0.35` 的 5.3%。

### 低分框丟棄 vs ByteTrack 兩階段保留結果（`tau=0.5`）

| Arm | Follow Rate | Wrong (s) | Blind FL (s) | Wrong + FL (s) | Lost (s) | Queries (命中) | 低分 Birth 阻擋 / 二階救援（呼叫次數） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `N3-L_tau0.5`（凍結基準） | **68.11%** | **58.2** | 40.6 | **98.8** | 289.4 | 1,375 (867) | 0 / 0 |
| `drop_lt_0.35_tau0.5` | 67.25% | 74.4 | **30.0** | 104.4 | 282.6 | 1,042 (380) | 0 / 0 |
| `drop_lt_0.25_tau0.5` | 65.74% | 81.0 | 49.8 | 130.8 | 292.4 | 1,109 (506) | 0 / 0 |
| `bytetrack_0.35_tau0.5` | 67.56% | 74.4 | 45.2 | 119.6 | 279.2 | 1,284 (523) | 12,675 / 61,716 |
| `bytetrack_0.25_tau0.5` | 66.81% | 93.0 | 62.4 | 155.4 | **268.8** | 1,304 (508) | 8,483 / 51,313 |

> 註：上表「低分 Birth 阻擋 / 二階救援」對應 `low_births_blocked` 與 `stage2_rescues`，於 `_belief_step` 內遞增，會隨每次回溯重播（`_replay`）與 `_accept` 後重跑重複累計，屬於 **`_belief_step` 呼叫次數**，並非唯一 tick 事件數。

### 相對凍結 `N3-L_tau0.5` 之 16 家族 Cluster Bootstrap 95% CI（Part 2）

| 比較 | Δ Follow Rate (pt) [95% CI] | Δ Wrong+FL (s) [95% CI] | Δ Blind FL (s) [95% CI] |
| --- | --- | --- | --- |
| `drop_lt_0.35_tau0.5` − `N3-L_tau0.5` | -0.86 `[-9.20, +10.54]` | +5.6 `[-15.2, +33.2]` | -10.6 `[-41.2, +11.0]` |
| `drop_lt_0.25_tau0.5` − `N3-L_tau0.5` | -2.37 `[-6.76, +4.48]` | +32.0 `[-0.8, +73.8]` | +9.2 `[-1.2, +25.8]` |
| `bytetrack_0.35_tau0.5` − `N3-L_tau0.5` | -0.55 `[-7.40, +9.43]` | **+20.8 `[+0.4, +49.6]`** | **+4.6 `[+0.8, +9.8]`** |
| `bytetrack_0.25_tau0.5` − `N3-L_tau0.5` | -1.30 `[-4.22, +7.88]` | +56.6 `[-1.2, +141.8]` | **+21.8 `[+2.8, +45.2]`** |

**機制判讀**：
1. **離線快取混淆（主要已知干擾因子）**：拆分高／低分觀測導致多相機合併後的 `members` 鍵值改變，使凍結 N5 雲端快取的 `ANSWERED` 命中數由 867 降至 380–523（ByteTrack 兩組為 523 與 508，`NOT_CACHED` 由 346 升至 484–653），直接混淆了本實驗中錯人與盲區誤鎖的變化。
2. **兩階段關聯削弱互斥性僅為待驗證假說**：由於低分框中有 25.03%–30.92% 為真目標 `T`，一個可能的輔助假說是：相較於 N1 單階段聯合互斥矩陣讓所有框同場競爭，將高／低分拆成兩階段可能使高分干擾框在 Stage 1 先搶走軌跡歸屬，進而削弱多目標互斥保護。然而本實驗**尚未進行快取控制消融**（例如 Re-ID-only / `NullSource` 或快取對齊對照），無法將快取命中下降與兩階段關聯效應拆開，故上述機制僅作為假說呈現，不構成已證實的因果結論。

---

## 4. 重現指令與產物清單

### 重現指令

```bash
# 單元測試
PYTHONPATH=src python -m pytest tests/evaluation/test_tracker_tracklet_prototype.py -q

# 28 段離線原型重跑（0 USD）
PYTHONPATH=src python scripts/evaluation/tracker_tracklet_prototype.py \
  --pack local/evidence/e8-pack-20261128/pack \
  --mac-index local/evidence/e8-pack-20261128/mac_index.json \
  --gt-dir local/evidence/e6-formal-20261127 \
  --gt-dir local/evidence/e3-gt-rebuilt-20261130 \
  --n5-run local/evidence/tracker-n5-cloud-20261201/r1 \
  --reid local/evidence/tracker-n6-20261130/scores.json \
  --out report/tracker/data/tracklet-prototype
```

> 驗證與版本區分：#932 修訂版僅由 Codex 執行上述 focused pytest（`9 passed`）與 `git diff --check`（通過），未執行 28 段完整研究重跑。欲精確重現凍結 `summary.json`（`f8269c43…`）應對應歷史 PR head commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`；以現行 #932 腳本執行 28 段重跑將產生包含新版程式修訂之較新輸出，不應與歷史凍結 `summary.json` 混為同一版本。

### Repo 檔案 SHA-256

| 路徑 | SHA-256 | 備註 |
| --- | --- | --- |
| `report/tracker/data/tracklet-prototype/summary.json` | `f8269c43032f633b1b6057b20ebe977d7095c27878fd6cc5093589db2c497b26` | 歷史凍結 v1.0 結果檔（未改動；精確產出來源為歷史 PR head commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`，非 #932 新版程式重跑產出） |
| `scripts/evaluation/tracker_tracklet_prototype.py` | `a77227a5a436820a36dfe2b9747106265847635a5ad9e15ea003a087bd71c794` | #932 現行修訂版（未執行 28 段完整研究重跑）；產出凍結 `summary.json` 之歷史 v1.0 版（commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`）雜湊為 `21473be750a54ada29a71393685521eab730a77e444ea0b77b7db83402e9843b` |
| `tests/evaluation/test_tracker_tracklet_prototype.py` | `a8e7005746512a4bbd86f4e786252d0b38625eff62566d98a22ed405bbeb6072` | #932 現行修訂版（Codex focused pytest：`9 passed`，`git diff --check` 通過）；歷史凍結 v1.0 版（commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`）雜湊為 `5cbccd0c5c02190989622ef62cb542f045b41f70059caae8fadf05ac1cf0a128` |
| `docs/evaluation/TRACKER_TRACKLET_PROTOTYPE_20261205.md` | 見現行 git 版本（不列新雜湊） | #932 審查修訂版（雜湊會隨文件編修變動，以 git 版本為準）；歷史凍結 v1.0 版（commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`）雜湊為 `0ce72ba197201b3ea22328cf6a17021793528fe28100bb183f7454a6cb7927ca` |

### LOCAL 輸入產物（不進 git）

| 路徑 | SHA-256 / Manifest SHA-256 | 能否重建 |
| --- | --- | --- |
| `local/evidence/e8-pack-20261128/pack` | `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be`（manifest） | 凍結輸入 |
| `local/evidence/e8-pack-20261128/mac_index.json` | `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a` | 凍結輸入 |
| `local/evidence/e6-formal-20261127` + `local/evidence/e3-gt-rebuilt-20261130` | `d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69`（28 檔清單） | E6 凍結；E3 由 `e3_gt_rebuild.mjs` 重建 |
| `local/evidence/tracker-n5-cloud-20261201/r1/pairs.json` | `f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048` | 凍結 N5 快取 |
| `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` | 凍結 N5 快取（不可免費重建） |
| `local/evidence/tracker-n5-cloud-20261201/r1/apply.json` | `cec1a3b19b20e260ef3efadb729993a8e18edb9d01d074727863bdb14bbbf247` | 可由 `tracker_n5_cloud.py` 重建 |
| `local/evidence/tracker-n6-20261130/scores.json` | `2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d` | 可由 `tracker_n6_scores.py` 重建 |
