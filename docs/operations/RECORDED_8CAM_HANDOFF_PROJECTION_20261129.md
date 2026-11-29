# 預錄 8CAM 室內跨鏡腳點投影（#825）

以 main `0c4906d4` 為基線，在獨立 loopback 服務對 A4-1-8CAM 0–50 s 及 B4-1-8CAM 0–42 s 執行紅衣 RULE_ONLY 查詢。來源時鐘為 2026-11-01 Asia/Taipei 的 14:00:00 及 14:10:00。只使用核准的 8CAM 相機內外參、凍結 RT-DETR／HSV 索引，以及逐筆框的來源 RGB。未讀 GT、軌跡、visibility 或 depth。

## 量測方法

- `association_audit` 中實際採用的 `DEMO_ASSOCIATION_HYPOTHESIS` 跨鏡列，以前一 track 最後的觀測時刻 `timestamp_us - gap_us - 200000` 和下一 track 的當格觀測為端點，將框底中點投到 z=0，算平面距離。Δt 使用兩筆觀測的實際時間差。基線 15 筆，候選 15 筆，同時出現於兩版的 10 筆端點一致。
- 用 960×540 來源影格逐筆看框底與門框／牆緣，並算 bbox 底對畫面下邊及框對最近側邊的像素間距。端點可緊鄰門洞或受牆緣遮擋。這批端點的畫底間距為 93.8–283.1 px，沒有落入既有畫底 4 px 截斷區。
- 同步重疊取換鏡前後各 1 秒、5 Hz。兩鏡各保留分數 ≥0.4、HSV 紅衣、框底可投影，且投到 z=0 後重新投影仍在對鏡畫幅內的候選。兩側都只剩一個才計該格的平面差。畫幅相交與候選相似度僅提供投影差的代理量，遮擋、bbox 定位、不同候選及校正各自的誤差無法由此拆分。無同步配對時記 `UNKNOWN`。

## 逐筆換鏡距離

表列基線或候選曾採用的每一次跨鏡，省略相機名稱的 `CAM_` 前綴。觀測 ID、腳點、bbox、RGB SHA-256 與各同步樣本已保存在 LOCAL 量測 JSON。門框欄為端點 RGB 目視。

| Run／來源秒 | 換鏡 | Δt（s） | 投影差（m） | 框底離畫底／側邊（px，出→入） | 門框／牆緣觀察 | 同步重疊 n；中位［範圍］m | 重播 |
| --- | --- | ---: | ---: | --- | --- | --- | --- |
| A4-1 11.2 | W2→W1 | 1.2 | 9.87 | 275.0/441.5→233.8/459.8 | W2 背景為門口 | 0；UNKNOWN | 兩版 |
| A4-1 13.6 | W1→W2 | 0.4 | 2.39 | 212.0/439.0→237.3/437.7 | W1 有人遮擋，框底可見；W2 背景為門口 | 4；0.37［0.28–2.75］ | 兩版 |
| A4-1 14.4 | W2→W1 | 0.8 | 0.76 | 237.3/437.7→180.8/376.1 | W2 背景為門口 | 4；0.37［0.28–2.75］ | 兩版 |
| A4-1 24.4 | W1→BRANCH | 0.2 | 12.34 | 113.8/349.7→242.8/356.2 | BRANCH 靠牆角，兩邊框底均可見 | 0；UNKNOWN | 基線 |
| A4-1 24.6 | W1→W2 | 0.4 | 0.24 | 113.8/349.7→256.5/428.1 | W2 背景為門口 | 0；UNKNOWN | 候選 |
| A4-1 34.0 | BRANCH→W2 | 6.4 | 18.87 | 213.9/450.0→283.1/464.5 | W2 在遠門口 | 0；UNKNOWN | 基線 |
| A4-1 44.0 | W2→W1 | 0.2 | 2.46 | 235.7/437.4→104.5/305.9 | W2 背景為門口 | 1；2.57［2.57–2.57］ | 兩版 |
| A4-1 45.6 | W1→W2 | 1.0 | 2.49 | 93.8/378.9→236.1/438.8 | W2 背景為門口 | 0；UNKNOWN | 兩版 |
| B4-1 2.4 | W2→W1 | 0.6 | 0.51 | 217.7/445.6→207.0/452.6 | W2 背景為門口 | 2；0.18［0.07–0.29］ | 兩版 |
| B4-1 6.6 | W1→W2 | 0.4 | 4.01 | 241.4/413.6→215.3/384.8 | W1 靠走廊牆緣 | 2；0.25［0.13–0.38］ | 兩版 |
| B4-1 11.8 | W2→W1 | 4.8 | 3.83 | 209.1/384.6→244.8/444.5 | 兩側沿走廊牆面，框底可見 | 0；UNKNOWN | 兩版 |
| B4-1 14.2 | W1→WIDE | 0.4 | 2.90 | 259.9/418.5→258.9/468.9 | W1 靠牆緣，WIDE 靠柱 | 0；UNKNOWN | 兩版 |
| B4-1 20.4 | WIDE→BRANCH | 0.2 | 4.56 | 195.7/447.4→216.3/441.2 | WIDE 靠柱，BRANCH 框底可見 | 1；0.01［0.01–0.01］ | 候選 |
| B4-1 21.8 | WIDE→W2 | 1.6 | 11.67 | 195.7/447.4→221.1/385.5 | WIDE 靠柱，W2 靠牆 | 0；UNKNOWN | 基線 |
| B4-1 23.4 | BRANCH→W1 | 2.0 | 2.46 | 241.7/351.7→256.0/408.8 | BRANCH、W1 框都被牆緣側向遮擋 | 0；UNKNOWN | 候選 |
| B4-1 25.6 | W2→W1 | 1.4 | 0.80 | 183.5/384.6→231.4/464.2 | 框底可見 | 0；UNKNOWN | 基線 |
| B4-1 28.8 | W1→R101_IN | 0.2 | 4.99 | 260.4/421.3→197.4/380.1 | W1 走廊盡頭，R101 在門口；框底可見 | 3；0.18［0.18–0.20］ | 兩版 |
| B4-1 30.4 | R101_IN→W2 | 0.2 | 0.04 | 181.6/376.5→176.8/372.5 | R101／W2 位於門口，W2 靠門框 | 4；0.10［0.09–0.23］ | 候選 |
| B4-1 32.6 | W2→WIDE | 2.2 | 8.32 | 176.8/372.5→262.5/440.9 | W2 靠門框，WIDE 框底可見 | 0；UNKNOWN | 候選 |
| B4-1 34.8 | R101_IN→WIDE | 4.6 | 9.02 | 181.6/376.5→243.2/425.3 | R101 門口，WIDE 框底可見 | 0；UNKNOWN | 基線 |

## 門檻

- 室內跨鏡容許值為 `max(4 m, 2.5 m/s × Δt) + r_from + r_to`。各 `r` 為同一 bbox 底中點上、下各移畫高的 3% 後重投影，相對原投影的最大平面位移。960×540 下為 ±16.2 px，遠處傾斜視角自動取得較大的容許值。2.5 m/s 是缺口放寬參數。數值為這兩個 run 的工程設定，身分仍為 `UNCONFIRMED`。
- 先試固定 5.5 m 加時間放寬時，A4 10.2 s 的 CAM_W2→CAM_W1 被排除，原本有歧義的戶外候選因此成為唯一候選。其 W2 源端框底下移 10 px 就使投影移動 1.92 m。改用逐框敏感度後 10.2 s 仍為歧義，11.2／13.6／14.4 的基線換鏡保留。
- 室內候選的名義投影或擾動投影失效時，回 `CROSS_CAMERA_PROJECTION_UNKNOWN`。既有室內外 4 m／圖邊檢查與短同鏡重鎖 4 m 照舊。來源輸出記錄相機校正 SHA-256、3% 與 2.5 m/s。
- A4 24.4 s 原本 12.341 m，容許 4.856 m，現在審計為 `CROSS_CAMERA_DISPLACEMENT_EXCEEDED`。24.4–24.6 s 為 GAP，24.6 s 接到 W2（0.241 m）。
- B4 28.8 s 原本 4.995 m，容許 8.487 m，保留同一筆 W1→R101。門口附近的同步代理差為 0.181–0.195 m（3 格）；W1 框底上移 16.2 px 會讓投影位移 4.126 m。兩端 RGB 可見外觀差異（W1 框為藍褲，R101 框內可見背包），因此保留進 101 的鏡位行為，身分判定維持 `UNCONFIRMED`。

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
| `indexes/A4-1/detection_index.records.jsonl` | 2,084,761 | `9045e6b79a5bed165b304857d848096bcb066d8f8a9b201378726ebeff40d769` |
| `indexes/B4-1/detection_index.records.jsonl` | 1,579,579 | `3c32d0825c34a9d032f19c6175ce0d0f68fad04f8f6eaf589da29e1cb3c9dded` |

LOCAL 收據 `local/evidence/d426-825-8cam-20261129/`，清單列 235 檔共 74,026,152 bytes，`SHA256SUMS` SHA-256 `7f3a9b6257e32704e3b3ffeb093b223b3764497893d6928d676fe8919470353b`。重跑時瀏覽器截圖、埠及耗時可能改變。來源觀測、量測方法與規則輸出可依上述綁定重播。

- `baseline-handoffs.json` 與 `candidate-handoffs.json` 保存逐筆觀測、座標和同步樣本。`baseline-*-boxes.jpg` 與 `candidate-*-boxes.jpg` 為可重建的端點框裁圖。
- `acceptance.json` SHA-256 `9a128850a00eab3bbe3c86630bb651d3f750375458272a913ce07a5f7cb56a56`，核對基線和候選的兩組 track ref 相同，再斷言審計理由與 single view。
- `reproduce/` 含重播及量測輔助程式。從對應 scratchpad 版本執行並設定 `AMIDST_ROOT` 為擁有 `local/` 的專案目錄，`D426_REPLAY_OUT` 為新輸出目錄。對基線及候選分別執行 `replay.py baseline`／`replay.py candidate`，再以 `PYTHONPATH=src` 執行 `diagnose.py baseline`／`diagnose.py candidate`。
- 程式提交 `7a7fee1a` 共 64 個 focused Python 測試通過，`recorded-full-flow` 91 項通過，原版 `real-e2e` 的 900／1300 px 高度各 363 項通過、各 63 張圖、0 頁面或 HTTP 錯誤。`observerErrors` 各有 2／6 筆 CDP 背景回應 body 擷取失敗，記錄在各輪 `browser-results.json`。本機服務使用隔離埠，8785 的 pin 未調整。模型 API 0 次。
