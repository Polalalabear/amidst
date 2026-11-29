# 預錄 8CAM 室內跨鏡腳點投影（#825）

以 main `0c4906d4` 為基線，在獨立 loopback 服務對 A4-1-8CAM 0–50 s 及 B4-1-8CAM 0–42 s 執行紅衣 RULE_ONLY 查詢。來源時鐘為 2026-11-01 Asia/Taipei 的 14:00:00 及 14:10:00。只使用核准的 8CAM 相機內外參、凍結 RT-DETR／HSV 索引，以及逐筆框的來源 RGB。未讀 GT、軌跡、visibility 或 depth。

## 量測方法

- `association_audit` 中實際採用的 `DEMO_ASSOCIATION_HYPOTHESIS` 跨鏡列，以前一 track 最後的觀測時刻 `timestamp_us - gap_us - 200000` 和下一 track 的當格觀測為端點，將框底中點投到 z=0，算平面距離。Δt 使用兩筆觀測的實際時間差。基線 15 筆，候選 15 筆，同時出現於兩版的 10 筆端點一致。
- 用 960×540 來源影格逐筆看框底與門框／牆緣，並算 bbox 底對畫面下邊及框對最近側邊的像素間距。端點可緊鄰門洞或受牆緣遮擋。這批端點的畫底間距為 93.8–283.1 px，沒有落入既有畫底 4 px 截斷區。
- 同步重疊取換鏡前後各 1 秒、5 Hz。兩鏡各保留分數 ≥0.4、HSV 紅衣、框底可投影，且投到 z=0 後重新投影仍在對鏡畫幅內的候選。兩側都只剩一個才計該格的平面差。畫幅相交與候選相似度僅提供投影差的代理量，遮擋、bbox 定位、不同候選及校正各自的誤差無法由此拆分。無同步配對時記 `UNKNOWN`。

## 逐筆換鏡距離

兩表分別列出 `baseline-handoffs.json`／`candidate-handoffs.json` 實際採用的跨鏡。省略相機名稱的 `CAM_` 前綴。用收據內兩端 bbox、來源時間和相同的凍結校正重算 `r_from`、`r_to` 與候選 `limit`，各欄獨立四捨五入。基線室內對室內會略過 gate，所以基線表的 `limit` 是用候選公式重算的對照值，當時未套用。「gate 結果」記該版實際行為。兩版共同採用的 10 筆使用同一組端點。

### 基線（15 筆）

| Run／來源秒 | 換鏡 | Δt（s） | 投影差（m） | r_from（m） | r_to（m） | limit（m） | gate 結果 | 框底離畫底／側邊（px，出→入） | 門框／牆緣觀察 | 同步重疊 n；中位［範圍］m |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| A4-1 11.2 | W2→W1 | 1.2 | 9.866 | 4.550 | 2.164 | 10.713 | 略過（採用） | 275.0/441.5→233.8/459.8 | W2 背景為門口 | 0；UNKNOWN |
| A4-1 13.6 | W1→W2 | 0.4 | 2.390 | 1.446 | 1.792 | 7.238 | 略過（採用） | 212.0/439.0→237.3/437.7 | W1 有人遮擋，框底可見；W2 背景為門口 | 4；0.37［0.28–2.75］ |
| A4-1 14.4 | W2→W1 | 0.8 | 0.765 | 1.792 | 0.913 | 6.706 | 略過（採用） | 237.3/437.7→180.8/376.1 | W2 背景為門口 | 4；0.37［0.28–2.75］ |
| A4-1 24.4 | W1→BRANCH | 0.2 | 12.341 | 0.439 | 0.417 | 4.856 | 略過（採用） | 113.8/349.7→242.8/356.2 | BRANCH 靠牆角，兩邊框底均可見 | 0；UNKNOWN |
| A4-1 34.0 | BRANCH→W2 | 6.4 | 18.865 | 0.335 | 5.972 | 22.308 | 略過（採用） | 213.9/450.0→283.1/464.5 | W2 在遠門口 | 0；UNKNOWN |
| A4-1 44.0 | W2→W1 | 0.2 | 2.458 | 1.738 | 0.410 | 6.147 | 略過（採用） | 235.7/437.4→104.5/305.9 | W2 背景為門口 | 1；2.57［2.57–2.57］ |
| A4-1 45.6 | W1→W2 | 1.0 | 2.493 | 0.366 | 1.751 | 6.117 | 略過（採用） | 93.8/378.9→236.1/438.8 | W2 背景為門口 | 0；UNKNOWN |
| B4-1 2.4 | W2→W1 | 0.6 | 0.512 | 1.258 | 1.329 | 6.587 | 略過（採用） | 217.7/445.6→207.0/452.6 | W2 背景為門口 | 2；0.18［0.07–0.29］ |
| B4-1 6.6 | W1→W2 | 0.4 | 4.009 | 2.554 | 1.218 | 7.772 | 略過（採用） | 241.4/413.6→215.3/384.8 | W1 靠走廊牆緣 | 2；0.25［0.13–0.38］ |
| B4-1 11.8 | W2→W1 | 4.8 | 3.827 | 1.104 | 2.756 | 15.859 | 略過（採用） | 209.1/384.6→244.8/444.5 | 兩側沿走廊牆面，框底可見 | 0；UNKNOWN |
| B4-1 14.2 | W1→WIDE | 0.4 | 2.902 | 4.065 | 2.271 | 10.337 | 略過（採用） | 259.9/418.5→258.9/468.9 | W1 靠牆緣，WIDE 靠柱 | 0；UNKNOWN |
| B4-1 21.8 | WIDE→W2 | 1.6 | 11.674 | 0.839 | 1.342 | 6.180 | 略過（採用） | 195.7/447.4→221.1/385.5 | WIDE 靠柱，W2 靠牆 | 0；UNKNOWN |
| B4-1 25.6 | W2→W1 | 1.4 | 0.803 | 0.770 | 2.059 | 6.829 | 略過（採用） | 183.5/384.6→231.4/464.2 | 框底可見 | 0；UNKNOWN |
| B4-1 28.8 | W1→R101_IN | 0.2 | 4.995 | 4.126 | 0.361 | 8.487 | 略過（採用） | 260.4/421.3→197.4/380.1 | W1 走廊盡頭，R101 在門口；框底可見 | 3；0.18［0.18–0.20］ |
| B4-1 34.8 | R101_IN→WIDE | 4.6 | 9.022 | 0.325 | 1.693 | 13.518 | 略過（採用） | 181.6/376.5→243.2/425.3 | R101 門口，WIDE 框底可見 | 0；UNKNOWN |

### 候選（15 筆）

| Run／來源秒 | 換鏡 | Δt（s） | 投影差（m） | r_from（m） | r_to（m） | limit（m） | gate 結果 | 框底離畫底／側邊（px，出→入） | 門框／牆緣觀察 | 同步重疊 n；中位［範圍］m |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| A4-1 11.2 | W2→W1 | 1.2 | 9.866 | 4.550 | 2.164 | 10.713 | 通過（採用） | 275.0/441.5→233.8/459.8 | W2 背景為門口 | 0；UNKNOWN |
| A4-1 13.6 | W1→W2 | 0.4 | 2.390 | 1.446 | 1.792 | 7.238 | 通過（採用） | 212.0/439.0→237.3/437.7 | W1 有人遮擋，框底可見；W2 背景為門口 | 4；0.37［0.28–2.75］ |
| A4-1 14.4 | W2→W1 | 0.8 | 0.765 | 1.792 | 0.913 | 6.706 | 通過（採用） | 237.3/437.7→180.8/376.1 | W2 背景為門口 | 4；0.37［0.28–2.75］ |
| A4-1 24.6 | W1→W2 | 0.4 | 0.241 | 0.439 | 2.730 | 7.169 | 通過（採用） | 113.8/349.7→256.5/428.1 | W2 背景為門口 | 0；UNKNOWN |
| A4-1 44.0 | W2→W1 | 0.2 | 2.458 | 1.738 | 0.410 | 6.147 | 通過（採用） | 235.7/437.4→104.5/305.9 | W2 背景為門口 | 1；2.57［2.57–2.57］ |
| A4-1 45.6 | W1→W2 | 1.0 | 2.493 | 0.366 | 1.751 | 6.117 | 通過（採用） | 93.8/378.9→236.1/438.8 | W2 背景為門口 | 0；UNKNOWN |
| B4-1 2.4 | W2→W1 | 0.6 | 0.512 | 1.258 | 1.329 | 6.587 | 通過（採用） | 217.7/445.6→207.0/452.6 | W2 背景為門口 | 2；0.18［0.07–0.29］ |
| B4-1 6.6 | W1→W2 | 0.4 | 4.009 | 2.554 | 1.218 | 7.772 | 通過（採用） | 241.4/413.6→215.3/384.8 | W1 靠走廊牆緣 | 2；0.25［0.13–0.38］ |
| B4-1 11.8 | W2→W1 | 4.8 | 3.827 | 1.104 | 2.756 | 15.859 | 通過（採用） | 209.1/384.6→244.8/444.5 | 兩側沿走廊牆面，框底可見 | 0；UNKNOWN |
| B4-1 14.2 | W1→WIDE | 0.4 | 2.902 | 4.065 | 2.271 | 10.337 | 通過（採用） | 259.9/418.5→258.9/468.9 | W1 靠牆緣，WIDE 靠柱 | 0；UNKNOWN |
| B4-1 20.4 | WIDE→BRANCH | 0.2 | 4.557 | 0.839 | 0.341 | 5.179 | 通過（採用） | 195.7/447.4→216.3/441.2 | WIDE 靠柱，BRANCH 框底可見 | 1；0.01［0.01–0.01］ |
| B4-1 23.4 | BRANCH→W1 | 2.0 | 2.464 | 0.413 | 3.660 | 9.073 | 通過（採用） | 241.7/351.7→256.0/408.8 | BRANCH、W1 框都被牆緣側向遮擋 | 0；UNKNOWN |
| B4-1 28.8 | W1→R101_IN | 0.2 | 4.995 | 4.126 | 0.361 | 8.487 | 通過（採用） | 260.4/421.3→197.4/380.1 | W1 走廊盡頭，R101 在門口；框底可見 | 3；0.18［0.18–0.20］ |
| B4-1 30.4 | R101_IN→W2 | 0.2 | 0.040 | 0.325 | 0.710 | 5.035 | 通過（採用） | 181.6/376.5→176.8/372.5 | R101／W2 位於門口，W2 靠門框 | 4；0.10［0.09–0.23］ |
| B4-1 32.6 | W2→WIDE | 2.2 | 8.321 | 0.710 | 2.456 | 8.666 | 通過（採用） | 176.8/372.5→262.5/440.9 | W2 靠門框，WIDE 框底可見 | 0；UNKNOWN |

## 門檻

- 室內跨鏡容許值為 `max(4 m, 2.5 m/s × Δt) + r_from + r_to`。各 `r` 為同一 bbox 底中點上、下各移畫高的 3% 後重投影，相對原投影的最大平面位移。960×540 下為 ±16.2 px，遠處傾斜視角自動取得較大的容許值。2.5 m/s 是缺口放寬參數。數值為這兩個 run 的工程設定，身分仍為 `UNCONFIRMED`。
- 先試固定 5.5 m 加時間放寬時，A4 10.2 s 的 CAM_W2→CAM_W1 被排除，原本有歧義的戶外候選因此成為唯一候選。其 W2 源端框底下移 10 px 就使投影移動 1.92 m。改用逐框敏感度後 10.2 s 仍為歧義，11.2／13.6／14.4 的基線換鏡保留。
- 室內候選的名義投影或任一擾動投影失效時，回 `CROSS_CAMERA_PROJECTION_UNKNOWN`，拒絕該候選並記入審計。既有室內外 4 m／圖邊檢查與短同鏡重鎖 4 m 照舊。來源輸出記錄相機校正 SHA-256、3% 與 2.5 m/s。
- A4 24.4 s 原本 12.341 m，容許 4.856 m，現在審計為 `CROSS_CAMERA_DISPLACEMENT_EXCEEDED`。24.4–24.6 s 為 GAP，24.6 s 接到 W2（0.241 m）。
- B4 28.8 s 原本 4.995 m，容許 8.487 m，保留同一筆 W1→R101。門口附近的同步代理差為 0.181–0.195 m（3 格）；W1 框底上移 16.2 px 會讓投影位移 4.126 m。兩端 RGB 可見外觀差異（W1 框為藍褲，R101 框內可見背包），因此保留進 101 的鏡位行為，身分判定維持 `UNCONFIRMED`。

## B4-1 換鏡分岔

逐筆表的兩份 `*-handoffs.json` 只收錄採用的換鏡。競爭候選以同一批收據的 `baseline-B4-1.json`／`candidate-B4-1.json` 中 `association_audit` 的相同來源秒、出鏡及入鏡 track ref 對應，兩版觀測 ID 與框一致。距離和門檻由這些觀測的凍結 bbox 重算。

| 來源秒（出→入） | 競爭換鏡 | 競爭 track ref | 投影差（m） | limit（m） | 基線審計 | 候選拒絕理由 |
| --- | --- | --- | ---: | ---: | --- | --- |
| 20.2→20.4 | CAM_WIDE→CAM_W2 | `local:afed9bf608d78843` | 17.994 | 9.114 | `AMBIGUOUS_HANDOFF` | `CROSS_CAMERA_DISPLACEMENT_EXCEEDED` |
| 20.2→20.4 | CAM_WIDE→CAM_W2 | `local:ce2167a272e48a47` | 13.232 | 6.669 | `AMBIGUOUS_HANDOFF` | `CROSS_CAMERA_DISPLACEMENT_EXCEEDED` |
| 20.2→20.4 | CAM_WIDE→CAM_W2 | `local:ddaa0db6516f6354` | 18.019 | 9.128 | `AMBIGUOUS_HANDOFF` | `CROSS_CAMERA_DISPLACEMENT_EXCEEDED` |
| 30.2→30.4 | CAM_R101_IN→CAM_BRANCH | `local:6dc3333c613530f2` | 6.693 | 4.746 | `AMBIGUOUS_HANDOFF` | `CROSS_CAMERA_DISPLACEMENT_EXCEEDED` |

- **20.4 s**：基線的 `CAM_WIDE→CAM_BRANCH` 與上表三筆 `CAM_WIDE→CAM_W2` 同列為 `AMBIGUOUS_HANDOFF`。單畫面 20.4–21.8 s 為 GAP，21.8 s 才採用 `CAM_WIDE→CAM_W2`。候選版拒絕三筆 W2，20.4 s 即採用 `CAM_WIDE→CAM_BRANCH`（4.557 m，limit 5.179 m），之後 23.4 s 接到 W1。基線在 25.6 s 由 W2 接到 W1。
- **30.4 s**：基線將 `CAM_R101_IN→CAM_W2` 和上表的 `CAM_R101_IN→CAM_BRANCH` 同列為 `AMBIGUOUS_HANDOFF`。單畫面 30.4–34.8 s 為 GAP，34.8 s 才採用 `CAM_R101_IN→CAM_WIDE`。候選版拒絕 BRANCH，30.4 s 即採用 `CAM_R101_IN→CAM_W2`（0.040 m，limit 5.035 m），32.6 s 由 W2 接到 WIDE。

## 限制

- `projection_radius` 沒有上限。框底靠近地平線時，上移 3% 畫高可使腳點在地面投影移得更遠，半徑與 `limit` 都變大，檢查變鬆。A4-1 11.2 s W2→W1 的投影差為 **9.866 m**，實際 `r_from` **4.550 m**、`r_to` **2.164 m**、`limit` **10.713 m**，兩版都採用。
- 往上擾動的射線若到達地平線或在其上方（`d[2] >= -1e-6`），或地面交點的射線參數 `t > 80 m`，`Projector.ground` 回 `None`。門檻回 `CROSS_CAMERA_PROJECTION_UNKNOWN` 並拒絕該候選（fail-closed）。
- 室內對室內的候選若框底被畫面底邊截斷（`y2 >= height - 4`），基線會略過投影檢查，候選版會以 `CROSS_CAMERA_PROJECTION_UNKNOWN` 拒絕。A4/B4 的兩版各 15 筆已採用換鏡都沒有截斷框底。候選 A4 審計沒有此拒絕理由。候選 B4 的七筆截斷拒絕集中在 31.4–32.6 s，同為 W2→WIDE 的 `local:818825156f29a5c7`。該段全部落在基線的 30.4–34.8 s GAP 內。候選版 GAP 為 30.6–32.6 s，32.6 s 已從 WIDE 的另一筆候選接回，所以逐時段對照未見畫底截斷新增基線未有的缺口。

## 重現與收據

由已安裝 demo 依賴的 scratchpad clone 執行。設定 `AMIDST_DEMO_HOME` 為核准 owned bundle、`AMIDST_ROOT_8CAM` 為凍結 8CAM 的 `bundle/safe`。服務由 localhost 隨機埠啟動，`$BASE` 為 origin，`$OUT` 為本次證據目錄。

```sh
env -u OPENAI_API_KEY PYTHONPATH=src .venv/bin/python -B \
  scripts/serve_demo_integration.py --port 0 --root-8cam "$AMIDST_ROOT_8CAM"
PYTHONPATH=src .venv/bin/python -B -m pytest -q -o addopts= -p no:cacheprovider \
  tests/q1q5/test_cross_camera_demo.py tests/q1q5/test_service_core_track.py
HEADLESS=1 UI_QA_REQUIRE_8CAM=1 node tests/browser/ui-redesign/recorded-full-flow.mjs \
  "$BASE/workbench-v2/" "$OUT/full-flow"
for height in 900 1300; do
  HEADLESS=1 UI_QA_REQUIRE_8CAM=1 UI_QA_HEIGHT="$height" UI_QA_BASE_URL="$BASE" \
    UI_QA_OUTPUT="$OUT/real-e2e-$height" node tests/browser/ui-redesign/real-e2e.mjs
done
```

8CAM 來源綁定見 [#529 凍結清單](R004_V2_4ACTOR_BUNDLE_MANIFEST.json)。下列輸入相對 `local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe/`。

| 輸入 | bytes | SHA-256 |
| --- | ---: | --- |
| `provenance/camera_catalog.json` | 12,793 | `3eba8572e5a3992b5786cb56ded79a47f00bfc2b6d0ae74878e8f4176b4b899f` |
| `provenance/camera_graph_v3_1.json` | 25,262 | `e250413a0d0a2aeb61bd98bb1763236b1e39127f919cee1ee3ca3bd906b78409` |
| `indexes/A4-1/detection_index.records.jsonl` | 2,084,761 | `9045e6b79a5bed165b304857d848096bcb066d8f8a9b201378726ebeff40d769` |
| `indexes/B4-1/detection_index.records.jsonl` | 1,579,579 | `3c32d0825c34a9d032f19c6175ce0d0f68fad04f8f6eaf589da29e1cb3c9dded` |

LOCAL 收據 `local/evidence/d426-825-8cam-20261129/`，清單列 235 檔共 74,026,152 bytes，`SHA256SUMS` SHA-256 `7f3a9b6257e32704e3b3ffeb093b223b3764497893d6928d676fe8919470353b`。重跑時瀏覽器截圖、埠及耗時可能改變。來源觀測、量測方法與規則輸出可依上述綁定重播。

- `baseline-handoffs.json` 與 `candidate-handoffs.json` 保存逐筆觀測、座標和同步樣本。`baseline-*-boxes.jpg` 與 `candidate-*-boxes.jpg` 為可重建的端點框裁圖。
- `acceptance.json` SHA-256 `9a128850a00eab3bbe3c86630bb651d3f750375458272a913ce07a5f7cb56a56`，核對基線和候選的兩組 track ref 相同，再斷言審計理由與 single view。
- `reproduce/` 含重播及量測輔助程式。從對應 scratchpad 版本執行並設定 `AMIDST_ROOT` 為擁有 `local/` 的專案目錄，`D426_REPLAY_OUT` 為新輸出目錄。對基線及候選分別執行 `replay.py baseline`／`replay.py candidate`，再以 `PYTHONPATH=src` 執行 `diagnose.py baseline`／`diagnose.py candidate`。
- 程式提交 `7a7fee1a` 共 64 個 focused Python 測試通過，`recorded-full-flow` 91 項通過，原版 `real-e2e` 的 900／1300 px 高度各 363 項通過、各 63 張圖、0 頁面或 HTTP 錯誤。`observerErrors` 各有 2／6 筆 CDP 背景回應 body 擷取失敗，記錄在各輪 `browser-results.json`。本機服務使用隔離埠，8785 的 pin 未調整。模型 API 0 次。

### D430 離線複核

LOCAL `local/evidence/d430-825-handoff-audit-20261129/` 有 2 檔、112,128 bytes，`SHA256SUMS` SHA-256 `29eaa67d14c40db5115140bc1909e4871a71a89630b7394544eefd445f78fab2`。`geometry.json` 列兩版各 15 筆採用換鏡及 B4 的競爭與截斷拒絕，包含觀測 ID、bbox、原始及擾動投影。使用相同的凍結檔與 Python 環境可重算。令 `$D430` 指到 D430 收據目錄、`$BASELINE_RECEIPTS` 指到上列 D426 收據目錄。

```sh
PYTHONPATH=src .venv/bin/python -B "$D430/measure.py" \
  "$BASELINE_RECEIPTS" "$AMIDST_ROOT_8CAM" "$D430/geometry.json"
```

D430 在同一支線補兩個測試，上述 focused 指令共 66 通過。瀏覽器 gate 結果沿用 D426。
