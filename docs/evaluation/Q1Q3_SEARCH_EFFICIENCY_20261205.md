# Q1–Q3 查找效率與人工計時（#955）

在兩段 8CAM 合成錄影中，5 組有候選的 Q1 查找回傳 **200.8 / 648.0 鏡頭秒**，候選影片量縮減 **69.01%**。3 組 Q2 回傳 **99.8 / 320.0 鏡頭秒**，候選影片量縮減 **68.81%**。8 組結果均為 `PARTIAL`。這些分母是每題指定時窗內的鏡頭秒總和。首個正確片段順位、漏查率與人工節省時間仍為 `UNKNOWN`。

[凍結題組與評分規則](https://github.com/Polalalabear/amidst/issues/955#issuecomment-7438103015) · [A4 參考條件補記](https://github.com/Polalalabear/amidst/issues/955#issuecomment-7438170689) · [人工計時設計](https://github.com/Polalalabear/amidst/issues/955#issuecomment-7438194323)

## 離線結果

來源為 #529 的 A4-1-8CAM（8 × 50 秒，2,000 格）與 B4-1-8CAM（8 × 42 秒，1,680 格）。5 Hz 時間格完整，索引全是 `INFERRED`。執行使用產品 `ecf6caf1a52f155083cff40976adc8165e0126f1` 的 Spotlight、結構式請求模型和本機 in-process 路徑。Form bridge 轉接目前 shell 的 fresh form 與固定規則。未啟動所用 Demo 的 HTTP 服務、未解碼影像、模型呼叫 0、USD 0、GT 讀取 0。

| 題 | 功能 | 候選鏡頭秒 / 問句範圍鏡頭秒 | 候選格 / 來源格 | 縮減 |
|---|---|---:|---:|---:|
| A1 | Q1 全段找人 | 144.4 / 400 | 722 / 2,000 | 63.90% |
| A2 | Q1 牆鐘單點紅衣 | 1.8 / 8 | 9 / 40 | 77.50% |
| A3 | Q1 相對時窗紅衣 | 28.8 / 80 | 144 / 400 | 64.00% |
| A5 | Q2 相對時窗紅衣 | 53.0 / 120 | 265 / 600 | 55.83% |
| B1 | Q1 牆鐘時窗紅衣 | 16.8 / 80 | 84 / 400 | 79.00% |
| B2 | Q1 相對時窗藍衣 | 9.0 / 80 | 45 / 400 | 88.75% |
| B3 | Q2 牆鐘時窗紅衣 | 15.8 / 80 | 79 / 400 | 80.25% |
| B4 | Q2 後段牆鐘時窗紅衣 | 31.0 / 120 | 155 / 600 | 74.17% |

Q1 依原回應的卡片、卡內片段順序讀取 OBSERVED 偵測片段。200 ms 格數包含合併片段內的間隙，例如 A3 的 144 個候選格內有 138 格具符合條件的索引觀測。Q2 使用全數 sightings，包括未關聯候選，保留回應順序與選中狀態。Q2 的改選清單依播放時點變化，本回應沒有可評分的固定種子排名。兩類都以同鏡頭半開時窗裁切後的片段聯集計量。設定或圖未核定、Q2 關聯歧義與身分未確認都保留在逐題輸出。

### Q3 配對與反例

- 9 組可表達的配對中，**8 組**送出與獨立建立的結構式表單相同的請求，且兩臂的後端回應 SHA 相同。A4「查找西入口」沒有可辨識地點，表單回 `LOCATION_OR_FEATURE_REQUIRED`。改選 `OUT_W` 送出結構式查詢得到兩個靜態涵蓋項，沒有觀測候選影片量可計入。
- N1「不要紅衣人」提示未辨識「不要」後，仍查找紅衣。N2「找紅或藍衣人」解析保留兩色，表單送出紅衣單色。N4 的「西入口」未被詞表辨識，追蹤在提示後送出未限定地點的請求。N1、N2 的提示未阻止語意縮窄，N4 只能作省略地點的診斷。產品層後續見 [#962](https://github.com/Polalalabear/amidst/issues/962)。
- N3 的凍結分類假定「長頸鹿」不支援。本 run 實際有 `giraffe` 類別，原句送出長頸鹿查找，產生零張候選卡，Spotlight 模型結果是 `NO_MATCH`。保留原分類並標明詞彙前提不成立。
- N5 越界、N6 部分越界、N7 顛倒時窗都由解析／時鐘檢查阻擋。N6 只回報可選交集，未自動搜尋 45–50 秒。

[#720](https://github.com/Polalalabear/amidst/issues/720) 的 14/20、Q1 4/4 時段、Q2 3/3 種子，以及 [#828](https://github.com/Polalalabear/amidst/pull/828) 的事件時鐘與起播是不同驗收。可引用的口試結論是「兩段合成錄影的凍結題組中，系統回傳較少候選影片，並有可回查的鏡頭時碼」與上述解析結果。人物檢出、排序的正確率和實際節省人工時間仍缺各自分母。

## 回查與仍缺標註

用 `source-trace.json` 的 case ID、臂、回應 SHA、run／clock SHA、卡片或 sighting 找到 source time、frame index、frame ref 與來源 RGB SHA。RGB 相對路徑格式是 `rgb/<run_id>/<camera_id>/<frame_index:06d>.png`。例如 A3 查找首卡是 CAM_EXT_CLEAR，代表影格為來源 10.4 秒、frame 52，代表畫格 SHA-256 是 `d849e421c9307e779e1cb962f52d1a9d9e84915749077c74486d68751938e7a6`。Spotlight 的模型起播秒為 10.0，兩個時間分開。Q2 trace 保留每個觀測的 frame、track ref、關聯狀態、選中狀態與回應 single-view。

- #529 的安全來源與完整交付清冊沒有同 run 的獨立目標標註。#819／#823 的同源診斷只有局部畫格。舊 4/5 CAM 情境卡、#720 觀測答案或 E3/E6 標註不能充當這個 8CAM 題組的漏查分母。 [#529](https://github.com/Polalalabear/amidst/issues/529) · [#819](https://github.com/Polalalabear/amidst/issues/819) · [#823](https://github.com/Polalalabear/amidst/pull/823)
- **人工計時最小標註**先完成 A3 和 B1 各 400 個既定格，共 800 格。從已凍結清冊按鏡頭與時間取樣，先遮蔽系統結果及操作模式。兩位標註者確認可接受的紅衣人 camera/tick 範圍與場景難度，裁決衝突再鎖定 SHA。允許同一人同時出現在多鏡頭。
- **完整機械評分最小標註**覆蓋 A4 全段 2,000 格、B4 的 [0,10)∪[20,35) 共 1,000 格。每格記正、負、UNKNOWN 或 MISSING，記錄 class、紅／藍上衣及可追溯來源。Q2 正確種子另需能區分同色人物的目標框或等價標註。地點涵蓋是另一組人工判準。不得從系統推薦片段挑選評分格；GT 如可用只供評分。

## 離線重跑

在任務專用 checkout 切到固定的[評估提交 `98074f1b`](https://github.com/Polalalabear/amidst/commit/98074f1b266bcff563f425f3900d4b6b7c749c11)，再使用既有專案 Python 與 Node。重跑器會拒絕產品程式與 `ecf6caf1` 不同的 checkout，包含同分支後續的 #978／#979 修正。這兩個提交只用於離線重現；真人計時以後文固定的 Demo 候選為準。將 `SOURCE_ROOT` 設為 `local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe`（若由 scratch checkout 執行，傳原資料根的實際路徑）。`OUT_A`、`OUT_B` 填獨立的新 evidence 路徑。

```sh
"$PYTHON" -B scripts/verification/q1q3_search_efficiency.py --source-root "$SOURCE_ROOT" --out "$OUT_A"
"$PYTHON" -B scripts/verification/q1q3_search_efficiency.py --source-root "$SOURCE_ROOT" --out "$OUT_B"
cmp "$OUT_A/summary.json" "$OUT_B/summary.json"
cmp "$OUT_A/source-trace.json" "$OUT_B/source-trace.json"
```

兩次輸出 byte-identical。在純離線、純記憶體的 Demo 授權表使用一個固定測試 session，因為 Q1 的巢狀查詢 ID 會隨 session 變動。這個 session 不連接任何伺服器。成品可重製，報告與 trace 的本機資料夾為 `local/evidence/q1q3-search-efficiency-955/final-a/`，共 2 檔、1,024,951 bytes。

| 檔案 | bytes | SHA-256 |
|---|---:|---|
| `summary.json` | 60,698 | `5f8b8ff9a421f890ff67d851006cb5085ad4032e30c89ae718250604e762b227` |
| `source-trace.json` | 964,253 | `a03fccc7f3537f54a4a64ac25f93a4b9535945440d5dfb388f35c9c7b965467c` |

## 人工計時試跑

工具是 [本機計時頁](../../scripts/verification/q1q3_timing_955.html)。已完成合成輸入的無頭瀏覽器走查，涵蓋候選設定、起算、提交證據、找不到及匿名下載。實際節省秒數、百分比和正確率為 `UNKNOWN`。依 #960 的銜接決定，人工條件用獨立候選即時查找，涵蓋工作台送出與回覆時間；先期提案的封存候選回放只用於離線機械評估。

### 候選與入口

[#960 候選 Draft #963](https://github.com/Polalalabear/amidst/pull/963) 的本輪人工作業版本為 `f8381a10b29126a69732560097c23c294e2bd85b`。依[候選 runbook](https://github.com/Polalalabear/amidst/blob/f8381a10b29126a69732560097c23c294e2bd85b/docs/operations/RECORDED_DEMO_UPGRADE_20261205.md) 啟動獨立 loopback 工作台。已有候選進程時沿用其埠；目前查核使用 54808。舊版 56070 已有的作業紀錄保留為另一候選版本，由評分工具分開處理。每題起算前，本機助手以進程 checkout 的 HEAD、計時所用正式程式路徑的工作樹狀態及 `GET /api/q_bootstrap` 查核版本與來源。E6 研究重播的測試及介面修改不在計時路徑內。查核當下兩段均使用 8 台鏡頭，8CAM 為 READY，預設 `RULE_ONLY`，兩段皆無 Agent。

| 任務 | 工作台 run 及固定 query | 問句牆鐘／來源時窗 | Bootstrap 時鐘 content SHA-256 |
|---|---|---|---|
| A3 | `/workbench-v2/?run=r004-4actor-natural-walk-eightcam-20261114-a4-1&screen=case1` | 14:00:10–14:00:20／[10,20) 秒 | `07a589ed9a69e30eaa66d6c186297421d5ac48db8e38ed2546f929b3223271f0` |
| B1 | `/workbench-v2/?run=r004-4actor-natural-walk-eightcam-20261114-b4-1&screen=case1` | 14:10:00–14:10:10／[0,10) 秒 | `a79da1574a82472fcfb6ad875a78cedabddb1f1396ecfdb77bcc99296c8ca846` |

以相同 safe manifest 啟動 #955 本機助手。它只在 127.0.0.1 監聽，輸出 `/timing` 與 `/label` 兩個可開啟的位址。來源影格先經釘選清冊定位，顯示時再驗 SHA。研究重播 E6-S03 入口與素材不進本次計時或標註。

```sh
"$PYTHON" -B scripts/verification/q1q3_timing_local_955.py --source-root "$SOURCE_ROOT" \
  --candidate-port "$CANDIDATE_PORT" --candidate-commit "$CANDIDATE_SHA" --port 0
```

### 主持人與參與者

1. 主持人提供同一台電腦與瀏覽器、候選 loopback 位址與上表完整 Git SHA，讓兩組使用相同工作台、錄影和取樣。計時頁可貼候選 base URL 或上述任一完整入口，按分派自動切到各題固定 run。先點「開啟本題的候選 Workbench」，在畫面核對實際選中的錄影與來源 0 秒對應的牆鐘起點，把兩者填入計時頁，再點「核對、開始並顯示題目」。A3 起點是 14:00:00，B1 是 14:10:00。若 Workbench 仍在 B-05、起點不符，或 bootstrap／候選 SHA 無法核實，計時不啟動；等正確錄影就緒後重新核對。此步的等候與切換耗時不列入計時。畫面上的錄影與起點由主持人確認，伺服器檢查候選版本與凍結 run 資料。
2. 用未計分的另一個時窗教操作與來源時碼轉換。B4 的「找紅衣的人 14:10:00 到 14:10:10」是正式就緒檢查範例；主持人可用它確認候選，正式受測人員的練習請改用本研究時窗以外的錄影區間。工作台在各題前回到相同初始畫面。
3. 交錯分派組別 1–4。每人一個手動和一個輔助條件，各做一個不同事件。A3 為 A4-1-8CAM [10,20)，B1 為 B4-1-8CAM [0,10)，兩者都是 8 鏡頭、紅衣人、10 秒。四人一組輪次作可行性試跑，正式試驗另外收錄。每人只見一次同一事件，兩題結束前不回報正誤。
4. 手動只使用「查看」按固定鏡頭順序逐鏡瀏覽。輔助用 Spotlight 送出題目，再透過結果跳到來源畫面。兩組限制在當題時間窗。主持人記錄超窗、媒體載入中斷或未依組別操作為技術無效。計時頁限制可提交時碼；外部 Workbench 瀏覽時窗與實際 run 由主持人監督。開始後若畫面切成其他錄影，按「標記技術中斷」。計時自按開始顯題至首次提交證據、提交找不到，或 120 秒截止。切換兩視窗、送查詢及證據輸入屬正常操作時間。
5. 每人完成兩題後下載 `q1q3-timing-*.json`。兩題合計至多 4 分鐘，連教學與設定預留每人約 8–10 分鐘，最小平衡輪次四位受測者。已做過正式題的技術走查者不列入該輪。
6. 另由兩位標註者分開開啟 `/label`，用各自的瀏覽器設定檔獨立標記 800 格。逐格選「有紅衣人／沒有紅衣人／無法判定／畫格缺失」，可按 1–4、返回或分次下載備份。看不出上衣顏色時保留無法判定。以每格 3–6 秒估算，每人約 40–80 分鐘，可分段完成。避免先看計時紀錄、系統排序或另一人的標註。請各自交回 `q1q3-blind-*.json`；重開可載入自己的備份。
7. 主持人把匿名原檔交回同一工作聊天，或存入指定 LOCAL evidence 路徑並回報相對路徑。需有四份計時 JSON 與兩份獨立標註 JSON，無須提供姓名、原影片或截圖。先在盲於組別的情況下裁決標註差異，再固定下列格式的評分答案簿與 SHA。沒有答簿的場次只作流程走查。

答簿採 `amidst.q1q3-human-reference.v1`。根欄位為 `schema_version`、`safe_manifest_sha256`、`tasks`。`tasks` 必須有 A3 與 B1，各填 `run_id`、`window_us`、核准後才設為 true 的 `independent_review_complete`，以及由 `camera_id` 和 `range_us` 組成的 `positive_ranges`。時段為 200 ms 半開格。答簿只供評分，受測時不提供。

```sh
python3 -B scripts/verification/q1q3_score_timing_955.py \
  --reference "$ANSWER_KEY" --reference-sha256 "$ANSWER_SHA" \
  --out "$NEW_SCORE_JSON" "$RECORD_1" "$RECORD_2" "$RECORD_3" "$RECORD_4"
```

評分輸出每人兩題原始時間與正確性、每題每模式的成功率與秒數、兩題皆正確的同人差值和節省百分比。另以 120 秒計入錯誤、找不到和逾時，技術無效排除並獨立計數。候選 commit 不同的資料拒絕混用。缺逐題來源驗證或核對不符的紀錄列為技術無效。兩題難度只做先導配對；正式分析仍應同時列逐題結果、組別與分母。
