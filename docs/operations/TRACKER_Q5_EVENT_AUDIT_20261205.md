# Q5 換鏡與重新取得事件評估

2026-12-05，T5 [#952](https://github.com/Polalalabear/amidst/issues/952)。64 個凍結事件用來比較六組逐格輸出。採用合成 E3／E6 視野與目標框，在評分端讀取 GT。身分維持 `UNCONFIRMED`，物理通行與碰撞維持 `UNKNOWN`。

## 結果

從 28 段、每組 7,058 格的同一個 5 Hz 時鐘，對齊 64 個事件錨點（分布於 25 段）。32 個事件需要換鏡，包含 11 個 E6 換鏡及 21 個原鏡頭與再現鏡頭集合互斥的再現。53 個再現事件包含上述 21 個。全部事件都有完整 3 秒的觀察窗，未遇到錨點／GT 未知或窗口設限。

| 組別 | 到正確鏡頭／32 | 相符換鏡／32 | 錨點已在目的鏡頭 | 漏切 | 多切次數（事件數） | 相符換鏡延遲中位數 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 21（65.6%） | 11（34.4%） | 8 | 13 | 6（6） | 0.2 s |
| N1，τ=0.5 | 14（43.8%） | 4（12.5%） | 4 | 24 | 9（7） | 0.0 s |
| N1，τ=0.2 | 19（59.4%） | 8（25.0%） | 10 | 14 | 14（12） | 0.0 s |
| N3，τ=0.5 | 17（53.1%） | 7（21.9%） | 6 | 19 | 7（6） | 0.0 s |
| N3，τ=0.2 | 22（68.8%） | 9（28.1%） | 10 | 13 | 13（10） | 0.0 s |
| N3-L，τ=0.5 | 25（78.1%） | 12（37.5%） | 8 | 12 | 9（8） | 0.0 s |

| 組別 | 3 秒內重取得／53 | 3 秒內未重取得 | 重取得延遲中位數 | 全部顯示換鏡 | 事件窗外 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 24（45.3%） | 29 | 0.0 s | 120 | 96 |
| N1，τ=0.5 | 16（30.2%） | 37 | 0.1 s | 154 | 129 |
| N1，τ=0.2 | 26（49.1%） | 27 | 0.0 s | 318 | 273 |
| N3，τ=0.5 | 18（34.0%） | 35 | 0.0 s | 190 | 160 |
| N3，τ=0.2 | 30（56.6%） | 23 | 0.0 s | 311 | 254 |
| N3-L，τ=0.5 | 30（56.6%） | 23 | 0.2 s | 210 | 172 |

以同一事件配對，N3-L 相對 Baseline 多在 4 個事件到正確鏡頭（8 個僅 N3-L 命中、4 個僅 Baseline 命中），相符換鏡淨增 1 件（4 對 3），重取得淨增 6 件（15 對 9）。N3-L 的多切同時由 6 次增至 9 次。這些是同批合成案例的描述性差異。延遲中位數以各組成功事件計算，0.0 s 表示命中凍結錨點那一格。原始格距為 0.2 s，中位數遇到兩個中央值時取平均。

## 評分方式

- 錨點在讀取組別結果前固定。E3 取 `REAPPEAR`、`BRANCH_RETURN`、`SCREEN_RETURN` 共 37 點。E6 依凍結 catalog 的 `GT_DETECTOR_handoff` 取 11 點，`GT_DETECTOR_reappear` 取 16 點。case、tick、type 逐一對到 E8 `mac_index` 的 `base_id`。其餘 52 個凍結點包含接近、交錯、維持與盲區拒答等，保留原有用途。評分窗沿用 E3／E6 的 `[錨點, 錨點 + 3 秒]`；遇下一個事件或段尾則截斷，未命中時標為設限。
- E6 的 11 個換鏡含 10 個連續可見事件及 1 個短盲區事件。連續可見事件的來源限錨點前連續可見的 11 格中、在錨點失去視野的鏡頭；短盲區依原 E6 偵測器定義，取前次可見與錨點的不相交鏡頭集合。對再現事件，以盲區前最後一格的可見鏡頭與錨點可見鏡頭求來源與目的地。若兩者有共同鏡頭，該點只列入重取得分母。再現的 53 件涵蓋 37 件 E3 與 16 件 E6。
- 到正確鏡頭指在事件窗內，顯示出錨點可見且當格仍可見的目的鏡頭。相符換鏡還要求上一非空顯示的鏡頭屬於事件的來源集合。畫面隱藏時保留上一非空鏡頭以辨別跨空檔切鏡，首次顯示不算切鏡。若窗內無相符換鏡，且錨點當格顯示的正確目的鏡頭與上一非空鏡頭相同，標為 `ALREADY_AT_DESTINATION`（錨點已在目的鏡頭）。兩次顯示之間可以有空白格，上一非空鏡頭的回看時間不限。觀察窗達 3.0 秒且逐格資料齊全時，兩種結果都未出現即標為漏切。每個換鏡事件最多配對一次，其餘窗內顯示換鏡計多切。窗外次數只有覆蓋意義。
- 重取得從 GT 再現錨點當格起算，至第 3.0 秒當格為止，含兩端，遇下一事件或段尾時依前述規則截斷。窗內任一格符合下列判準即成功。該格顯示的目的鏡頭在錨點與當格的 GT 均可看見目標，且該格通過固定 E3 `CORRECT` 判準。E3 支援無偵測框的定位判準，本次六組的成功事件均有框的證據，逐事件 JSON 另列首次 `CORRECT` 及首次有框 `CORRECT`。逐格資料缺失而未命中時標 `UNKNOWN`。窗截短且證據足夠但未命中時標 `CENSORED`。延遲以首次成功格時間減錨點時間計算。
- #966／#968 的配對摘要逐指標以兩臂都可評的事件為分母。任一臂的指標結果為 `UNKNOWN` 或 `CENSORED` 時，該對計入 `undetermined`。到正確鏡頭可由已觀察到的目的鏡頭顯示判定，即使相符換鏡仍未定。固定批次比較遇到未定配對即停止並回報兩臂名稱與各指標的未定件數。本批各指標的未定件數均為零。
- Baseline 來自 E8 凍結 b-log。N1 與 N3 是 #894 的既有逐格輸出，N3-L 來自 #890。N3／N3-L 都沿用 #873／#878 的真實 `gpt-6.1-terra` N5 回答，照既有閉迴路重播的量測到達時序更新。N3-L 在等待時另用本機 Re-ID。這些延遲是觀察窗內的追蹤表現；API 牆鐘耗時與實機切換延遲在本次評估均為 `UNKNOWN`。Integrated v2、#941 新 Qwen 與新 T-API 實跑的同一事件結果為 `UNKNOWN`，本次比分採確定可對齊的既有輸出。

## r004 A4-1／B4-1 正式驗收

Line 1 原始驗收範圍是 r004 A4-1（50 s）與 B4-1（42 s），使用 D79／D90 的劇本時鐘、SWITCH 決策窗與進入窗、RETURN 及 NO_SWITCH 判準，以及凍結的 Q5 已執行決策。P2 歷史工作單 [#314](https://github.com/Polalalabear/amidst/issues/314) 說明了正式程序，兩場的素材產製另有 [#115](https://github.com/Polalalabear/amidst/issues/115) 收據。T5 評估的是 E3／E6 顯示資料，即使部分研究案例引用場地或基礎路線，P2 兩場 D79 分數和產品驗收結論在本次均為 `UNKNOWN`。

## 複查

在工作分支根目錄，使用既有專案 Python 環境。`AMIDST_ARTIFACTS` 設為下列來源共用的 `local/evidence` 目錄。程式只讀取凍結索引、輸出、GT 與快取雜湊；不讀 RGB 或執行追蹤器。輸出照事件 `base_id` 對回 E8 index，含 case、run、來源 tick、窗口、允許鏡頭、各組換鏡及命中 tick。原始輸出仍由各上游 SHA 清單固定。

```bash
PYTHONPATH=.:src PYTHONDONTWRITEBYTECODE=1 python scripts/evaluation/tracker_q5_events.py \
  --evidence "$AMIDST_ARTIFACTS" > report/tracker/data/q5-events/event_audit.json
PYTHONPATH=.:src PYTHONDONTWRITEBYTECODE=1 python -m pytest -q tests/evaluation/test_tracker_q5_events.py
git diff --check
```

[逐事件與各組摘要](../../report/tracker/data/q5-events/event_audit.json) 為 144,158 bytes，SHA-256 `55eccee5335b8ba335f6f3de10c03f13af3b32545dd2e0e3ca72644ccb17d4e2`。核對 E8 的 Baseline 全量量測與凍結值吻合，重建的 16 段 E3 亦與 F4 的逐段 Baseline 數值吻合。以下 LOCAL 大小只計本次讀取的輸入與雜湊清單，單位為 bytes。

| LOCAL 輸入 | 檔數／大小 | SHA-256／重現來源 |
| --- | ---: | --- |
| `local/evidence/e8-pack-20261128/pack/part2/`、同包 MANIFEST 與 `mac_index.json` | 61／18,341,695 | 包 MANIFEST `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be`；index `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a`。沿用 E8 r1 凍結包。 |
| `local/evidence/e3-gt-rebuilt-20261130/gt-boxes/` 及 `local/evidence/e6-formal-20261127/gt-boxes/` | 16／4,547,351 與 12／742,022 | 合併清單 `d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69`。E3 依 [Stage 0 §7.7](../evaluation/TRACKER_FIRST_REDESIGN_20261130.md) 重建，E6 沿用原始凍結 GT。 |
| `local/evidence/f4-658-20261122/report.json` | 1／275,769 | `90edd70194db3fc9127286a5a8aadb8774588ad42feba11b1bc731049b31825c`。沿用 F4 凍結評分。 |
| `local/evidence/tracker-n3-tau-20261201/arms/` 四組逐格輸出 | 112／8,359,969 | [逐檔清單](../../report/tracker/data/tau-sweep/tau_report.json) `44a7155b53147f98105071a5484e44992369caac481387f37bac719d65a9a07a`。依 [#894](https://github.com/Polalalabear/amidst/pull/894) 的設定與既有快取離線重播。 |
| `local/evidence/tracker-n3-reid-20261201/arms/N3-L/` | 28／2,111,218 | [逐檔清單](../../report/tracker/data/n3-l/arms_report.json) `2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13`。依 [#890](https://github.com/Polalalabear/amidst/pull/890) 的設定、既有快取與 Re-ID 分數離線重播。 |
| `local/evidence/tracker-n5-cloud-20261201/r1/` 的 `answers.jsonl`、`apply.json`、`pairs.json` | 3／3,275,544 | 逐檔 SHA-256 取自兩份上游清單，在摘要 `inputs.n5_cache_sha256` 可複核。保留原快取才能重現相同的回答與到達時序。 |
