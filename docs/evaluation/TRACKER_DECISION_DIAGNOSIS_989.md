# #989 校準＋DT 的追蹤失敗從哪一步開始

[#989](https://github.com/Polalalabear/amidst/issues/989) · [Draft #957](https://github.com/Polalalabear/amidst/pull/957) · [聚合收據](../../report/tracker/data/decision-diagnosis-989/summary.json) · [來源與 SHA-256](../../report/tracker/data/decision-diagnosis-989/MANIFEST.md)

固定 #951 的 OpenAI 回覆、到達時間、B1 種子、合併觀測、Re-ID、DT 及顯示門檻 τ=.2。28 段、16 家族、7,058 格中有 5,450 個可見格，4,173 格跟對（76.57%）。可見時未跟對的 1,277 格包括 246 格無種子或在種子前、114 格缺可計正確的偵測／觀測成員，以及本次拆解的 917 格。原結果另有 325/1,608 個盲區誤鎖格。 [#951](https://github.com/Polalalabear/amidst/pull/951) · [#965 覆蓋分解](../operations/TRACKER_COVERAGE_CEILING_20261205.md)

## 917 格的互斥主因

| 第一個可驗的決策歧異 | 失聯 | 錯鏡 | 錯人 | 合計 |
| --- | ---: | ---: | ---: | ---: |
| 最高指派分數未到顯示門檻 | 480 | 0 | 0 | 480 |
| 正確觀測排輸，勝出觀測沒有正確成員 | 0 | 251 | 124 | 375 |
| 勝出觀測有正確成員，顯示選了另一個成員 | 0 | 57 | 5 | 62 |
| 合計 | 480 | 308 | 129 | 917 |

追蹤器先在 `N3Tracker.step3` 取最大目標指派機率，達到 τ 才把該觀測交給 `N1Tracker._row`。同一觀測中若有上一鏡的成員就保留，否則選框最高的鏡頭。評分只在輸出後判定該框是否對；畫面未見目標的鏡頭判錯鏡，在目標可見的鏡頭挑到錯框判錯人。初次種子走另一條路，917 格都未走種子分支。下列交叉條件描述同一格還有哪些障礙。

| 主因 | 只用當格證據的交叉條件 |
| --- | --- |
| **480 門檻** | 413 格最高分低於 .10；67 格介於 [.10, .20)。按原選鏡顯示當格最高分觀測，306 格會跟對、124 格錯鏡、50 格錯人。若允許依評分事後挑觀測，478 格照舊選鏡會有正解；另外 2 格同時受成員選擇限制。328 格仍帶 `TRACKING` 狀態、152 格達到 `LOST` 的 15 格狀態門檻，480 格都沒有顯示框。 |
| **375 排名** | 33 格有另一個既達 .20、照舊選鏡又會判對的觀測；328 格有符合原鏡頭策略的正解觀測，但其分數全低於 .20；14 格在原成員選擇規則下，任何觀測都無法輸出正確成員。 |
| **62 成員** | 61 格因保留上一鏡而挑錯成員，含 5 格留在可見鏡卻框到錯人；1 格因改選較高框而錯鏡。當中 12 格另有一個照舊選鏡可判對的觀測，只有 4 格已達 .20。另 50 格單改觀測排名無法當格判對。 |

### 三個可定位的例子

- **顯示門檻，E3-D1 tick 167（33.4 秒）**。最高分觀測 `CAM_W2:D1` 是可計分的正確成員，P=.075644，DT 權重 1.0，因此依 .20 守門棄答。
- **觀測排名，E3-C3 tick 97（19.4 秒）**。勝出 `CAM_W1:D5` 的 P=.585946，輸出錯鏡。另一觀測的 `CAM_W2:D1` 可沿用上一鏡且判對，P=.413955；兩觀測當格 DT 權重均為 1.0。
- **成員選擇，E6-S03 tick 82（16.4 秒）**。勝出觀測 P=.526417，同時有 `CAM_W1:D1` 與可計正確的 `CAM_W2:D1`；規則保留 `CAM_W1`，輸出錯鏡。

### 回覆與 DT 能解釋到哪裡

- 480 個失聯格中，395 格沒有當格詢問評估；其餘 85 格中，70 格的所有正確觀測在**發問前**均低於 .02 取問門檻，1 格具取問分數但未進前三名，14 格至少有一筆正確觀測進入詢問記錄。其中 9 格有可排定到達的有效回答；回答到達仍按原時間重播。這是證據有哪些的分解，不能單憑行為紀錄證明提早發問可以跟對。
- 固定當格更新前的信念及已到達的證據，只把當格 DT 乘數設為 1 的影子計算，在 917 格中令 7 格失聯、2 格錯鏡轉成正確。#965 的完整無 DT 校準臂也涵蓋過往信念及詢問的變化。依有 DT 臂的候選支持分桶，以場次與格號配對同一份 #965 `ticks.csv`，完整無 DT 臂在原失聯、錯鏡、錯人分別轉對 **86/480、88/308、66/129** 格。聚合收據的 `without_dt_arm_pairing` 記錄兩臂、分子分母及來源 CSV 的 SHA-256 `052041f7b373d7f19ba13a01751b42e70bb765740aa65bc0d7295b9fd72cfde0`。全批有 DT 臂的跟對率高 0.51 個百分點（家族配對 95% CI −3.26 至 +3.12）。兩種對照都沒有估計一項新政策的淨效益。 [#951](https://github.com/Polalalabear/amidst/pull/951)
- #940 與 #951 在種子時以最近觀測當 DT 錨點，#929 有 1.5 m 限制。#951 的 26 個實際種子全部在半徑內；這個分支差異沒有影響本批。合併內錯成員、分數壓低、長期信念偏離與詢問分流目前可定位到決策，但缺少獨立干預證據，還不能把錯誤各自歸因給 Re-ID、鏡頭重疊、投影、VLM 回答或 DT 累積效應。 [#929](https://github.com/Polalalabear/amidst/pull/929) · [#940](https://github.com/Polalalabear/amidst/pull/940)

## 可直接修與待驗證

這批未發現凍結追蹤器違反既定選鏡、顯示門檻或回覆因果順序。直接修的是診斷資料交接：只比對顯示輸出時，改寫指派機率仍能通過檢查，並變更影子診斷。現在計分前必須驗整份推論追溯檔 SHA-256，另核對正式輸出、實際選取的觀測與成員框。回歸測試保留同鏡錯人、成員與排名重疊、門檻邊界和機率遭修改的反例。

可能的研究對照是分開評估原觀測內的鏡頭選擇、同時達門檻的次順位觀測，以及低信心但最高分觀測。三者需要用無 GT 的決策輸入、保留盲區與錯鎖分母、依家族驗證。#969 的預登保守補顯實際只把 480 格中的 11 格轉對，整體未達預登的 +0.50 pp。 [#969 結果](TRACKER_CONSERVATIVE_DISPLAY_969_RESULTS.md)

## 離線重現

依 #965 重現步驟準備同一 `E` 與 `P`，將 `TICKS` 設為 #965 產生的 `ticks.csv` 路徑。此處的 `P` 只需三個 #951 依賴 Python 檔，`OUT` 是 #989 的新輸出目錄。乾淨的證據目錄先執行 #969 `infer`，在 #989 讀取的固定路徑寫出 replay，並核對下方列出的預期 SHA-256。若該檔已存在，直接核對同一雜湊即可。兩個 `infer` 階段均在 GT 隔離下執行。#989 `infer` 逐場核對 #951 的輸出、#969 的信念與完整問答紀錄。`score` 先核對完整追溯檔和 #965 逐格稽核，再開固定評分 sidecars，按場次與格號接合並核對每格相機與框。影子分數從同一更新前信念求值。 [#965 重現步驟](../operations/TRACKER_COVERAGE_CEILING_20261205.md#稽核與重現)

```sh
set -eu
export PYTHONPATH=src
mkdir -p "$E/tracker-conservative-display-969" "$OUT"
DISPLAY_REPLAY="$E/tracker-conservative-display-969/replay.json"
if [ ! -e "$DISPLAY_REPLAY" ]; then
  python scripts/evaluation/tracker_conservative_display_969.py infer \
    --evidence "$E" --pins "$P" --replay "$DISPLAY_REPLAY"
fi
printf '%s  %s\n' '39a175f2554f937bb7cd6dd3aa7afdbb36f6d85054dd49698f77e79a5ecb0f75' \
  "$DISPLAY_REPLAY" | shasum -a 256 -c
python scripts/evaluation/tracker_decision_diagnosis_989.py infer \
  --evidence "$E" --pins "$P" --replay "$OUT/replay.json"
python scripts/evaluation/tracker_decision_diagnosis_989.py score \
  --evidence "$E" --replay "$OUT/replay.json" \
  --baseline-ticks "$TICKS" \
  --details "$OUT/failure-ticks.jsonl" --out "$OUT/summary.json"
python -m pytest -q -o addopts='' -p no:cacheprovider \
  tests/evaluation/test_tracker_decision_diagnosis_989.py \
  tests/evaluation/test_tracker_conservative_display_969.py \
  tests/evaluation/test_tracker_coverage_ceiling.py \
  tests/evaluation/test_tracker_stage0.py tests/evaluation/test_tracker_n3_reid.py
```

重現使用 Mac 本機離線快取和現有合成資料。精確指派浮點數是 trace 收據的一部分，跨數值後端的位元相等未驗證。身分維持 `UNCONFIRMED`，實體通行性為 `UNKNOWN`。新增 API 0 次、USD 0。
