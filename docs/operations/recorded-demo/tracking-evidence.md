# 預錄追蹤與呈現收據

## AC7 B-05 追蹤雜湊
原檔：docs/operations/AC7_B05_TRACK_HASH_20261127.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. D313 啟動 gateway 使有效逾時由 2,000／5,000 ms 變為 8,000／24,000 ms。
2. `LocalLinker` 的 `track_ref` 含整份參數集 SHA，兩邊 20 筆 sightings 的觀測一致。
3. 原 P1 設定與 gate r5 的有效設定對應如下。

| B-05 來源 | `parameter_set_sha256` | 首個 `track_ref` | `output_sha256` |
| --- | --- | --- | --- |
| 8785 AC-720 封存 | `3d3067f500fc533c4d1b26812f7be45c8c56299b7bb02b5872de8a4358938e4e` | `local:b3855c53d9e7f870` | `fb2dc77e76e247c6b240be935b4e172c16a754a0257190248088fab0e5b49533` |
| gate r5 replay 服務的規則回應 | `c1d63e2aa5b59433b1076fb6303d04e007af7d96ecc1cf5ac8bdcac3aba0ee7c` | `local:62b265eba361c1bf` | `b2b86626d556b45201f759f06e4efd1ad2b9e2e054f67e1cbf3989db9f4fd563` |

4. D419 的同 session 三次重現另見 [紅衣驗收](README.md#紅衣展示與驗收)。#773 本次比較的 8785 即時端點不可達。

## 8CAM 室內換鏡投影
原檔：docs/operations/RECORDED_8CAM_HANDOFF_PROJECTION_20261129.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 室內門檻為 `max(4 m, 2.5 m/s × Δt) + r_from + r_to`；半徑取框高 ±3% 擾動的投影偏差。
2. 框底在畫面底邊 4 px 內遭截斷，或名義／擾動投影失效時，以 `CROSS_CAMERA_PROJECTION_UNKNOWN` 拒絕候選。
3. 基線、候選均採用 15 筆換鏡，10 筆端點一致；基線投影門檻用事後重算比較。
4. A4-1 24.4 s 的 12.341 m 超過 4.856 m，候選版拒絕，24.6 s 接上 W2。
5. B4-1 20.4 s 候選 WIDE→BRANCH，基線至 21.8 s 才 WIDE→W2；30.4 s 候選 R101_IN→W2，基線至 34.8 s 才 R101_IN→WIDE。D430 LOCAL `local/evidence/d430-825-handoff-audit-20261129/` 2 檔／112,128 bytes，`SHA256SUMS` SHA-256 `29eaa67d14c40db5115140bc1909e4871a71a89630b7394544eefd445f78fab2`。

## 預錄重鎖與 Spotlight
原檔：docs/operations/RECORDED_WORKBENCH_FOLLOWUPS_20261129.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 0.6 s 寬限限同查詢窗已連結的同鏡軌跡，缺口期間照顯 `GAP`。
2. A4-1 22.2 s 的 7.06 m 與 B4-1 6.4 s 的 4.49 m 同鏡替換均遭拒。
3. B4-1-8CAM 28.8 s 進 101，30.0–30.2 s 有 GAP，之後接回既有局部軌跡。
4. Spotlight 保留明示顏色和時間；部分時窗需 `accept_partial`。
5. 真 OpenAI 呼叫四次共 USD 0.0009552，驗證 Spotlight 文字解析。追蹤本身仍依正常規則路徑。

## 預錄 2D 與 3D 估計
原檔：docs/operations/WORKBENCH_3D_710_20261124.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. `display_estimate` 僅供顯示，`NO_SIGHTING`、`GAP`、`LOST`、`UNKNOWN` 有各自狀態。
2. 2D 公尺錨點來自 `camera_map` 的 `display_position`，3D 使用同一來源。
3. UI 核對來源時鐘、`last_observed_us` 和播放頭；無適用估計時明示未知。
4. `/scene3d/` 僅允許已登錄素材。缺檔或拒絕時退回 2D。

## 缺校正的預錄估計
原檔：docs/operations/WORKBENCH_RECORDED_ESTIMATE_20261118.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

5. B-05／r005 缺綁定校正時為 `UNKNOWN`；已驗的 3D 載入見 [候選 gate 與 pin](../DEMO_8785_PIN.md)。
