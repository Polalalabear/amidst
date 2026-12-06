# OpenAI 低延遲模型在 28 段追蹤中的表現

本實驗補足 [#940](https://github.com/Polalalabear/amidst/pull/940) 只縮放 N5 延遲的限制。沿用 [#937](https://github.com/Polalalabear/amidst/pull/937) 單次、固定左右順序、低細節的 gpt-6.1-terra 請求，逐對使用實答與實測等待時間。追蹤器在離線重播中依到達時間採用證據。未測攝影機串流、擷取、排隊與 UI 的端到端時間。

OpenAI 共有 **1,792/1,792 對有效回答**。同批 28 段、`tau=0.2` 的校準＋DT 組達 **76.57% 跟對、11.28% 全片錯鎖**。校準＋DT 相對校準單獨組的跟對差為 +0.51 pp（95% CI [−3.26, +3.12]）。

## 設計

- 對齊 [#946 的固定版本](https://github.com/Polalalabear/amidst/blob/629533e14ea02f96d82ddfad4094d6a725020808/scripts/evaluation/tracker_calibrated_open_vlm.py)。以凍結 pairs.json 為準，E 有 1,403 對供追蹤使用，K 有 389 對供校準。沿用的 160 對逐一核對設定、成員指紋、圖像及來源影格 SHA。其他題重新詢問。合成裁切圖不含評分標籤。
- 比較直接採用類別、用 K 校準、校準後加入 DT 空間權重。兩個顯示門檻為預登 0.5 及探索 0.2。校準逐一留出整個劇本家族，以其餘家族的自監督 P1/N1 建表。棄答依固定規則映為 0.5，再套用校準表。無效回覆不提供證據。
- 六組決策完成後才讀 GT。沿用 E3 重建與 E6 原始標籤，驗證 B1 與逐段時間覆蓋。相比區間由 16 家族成對重抽樣。身分維持 UNCONFIRMED，實體通行性 UNKNOWN。這是既有合成場景的探索性比較。
- 模型回覆費用、這次新增帳本費用、單次部署成本各有不同分母。全題庫含校準和重播不一定會觸發的候選。雲端請求計時包含網路，Colab 計時需另列硬體。開源的零 API 費未計硬體成本。

## 實答、延遲與成本

1,792 對均有有效回答，其中 160 對 E 沿用已核對的 [#937 先導](https://github.com/Polalalabear/amidst/pull/937)，1,632 對為新回覆。有效包括結構合法的 CANNOT_TELL。E 有 649 對棄答（46.3%），K 有 231 對（59.4%）。兩組 OpenAI 都用 gpt-6.1-terra，呼叫配置各自列在下表。N5 的雙順序計時取每對兩次完成時間的較大值，對應它在 N3-L 回放的到達規則。

| 實測來源與硬體 | E 對數 | E p50／p95（秒） | K p50／p95（秒） | 1,792 對有效回答成本 |
| --- | ---: | ---: | ---: | ---: |
| OpenAI 低延遲，low detail／低推理／單順序 | 1,403 | 2.095／3.227 | 2.080／3.072 | USD 1.025589 |
| 歷史 OpenAI N5，high detail／雙順序 | 1,403 | 7.761／17.037 | 8.392／16.480 | USD 4.707397 |
| Vega-U 0.8B，Colab Tesla T4 | 1,403 | 0.140／0.160 | 未列 | USD 0 API |

有效回答成本的分母為全量 E＋K 題庫。OpenAI 新作答 USD 0.934484，先導沿用 USD 0.091105，合計 USD 1.025589。本次新增 ApiGuard 帳本為 USD 0.939650，含三筆缺 schema 在送出前失敗紀錄的 USD 0.005166 保守占額。這三筆不進有效回答集合。初次嘗試的封存回覆檔留有兩筆 schema 失敗，第三筆保守占額見帳本。最後一份乾跑從 163 個既有 ID 起算，剩 1,629 對估 USD 3.095100，單組上限 USD 5，守門累計上限 USD 90。

本次守門沿用的累計起點是 USD 58.2455899，加本組帳本為 USD 59.1852399。協調者核對舊 N5 原跑／重評共用同一筆 USD 4.707397，按已知重複項扣除後的累計是 USD 54.4778429，另扣本次送出前保守占額是 USD 54.4726769。帳本累計是專案內以權限守門記錄核算的值。歷史全量 N5 數字見 [重評收據](../../report/tracker/data/n5/rescore_review878/eval.json)。Vega 計時見 [#946 固定摘要](https://github.com/Polalalabear/amidst/blob/629533e14ea02f96d82ddfad4094d6a725020808/report/tracker/data/calibrated-open-vlm-vega-u/summary.json)。

## 28 段閉迴路

同一批 16 家族、7,058 tick、每 tick 0.2 秒，包含可見 5,450 tick、全盲 1,608 tick、GT 未知 0 tick。跟對、錯人與失聯除以可見 tick，盲區誤鎖除以全盲 tick，全片錯鎖是錯人（含錯鏡）和盲區誤鎖除以全部有判定 tick。C1–C5 沿用原 scorer 對 B1 的門檻。下列兩模型同用凍結 E/K、觀測、追蹤器和 DT 參數，各用自己的回答與實測到達時間。

| `tau=0.2` 組別 | 跟對 | 錯人含錯鏡 | 失聯 | 盲區誤鎖 | 全片錯鎖 | C1–C5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rule B1 | 75.34% | 11.94% | 12.70% | 36.44% | 17.53% | 基準 |
| 歷史 N5 N3-L | 76.86% | 8.44% | 14.70% | 20.71% | 11.24% | — |
| 歷史 N5 N3-L＋DT（#929） | 79.69% | 7.03% | 13.28% | 13.31% | 8.46% | — |
| OpenAI 低延遲 裸接 | 73.58% | 10.11% | 16.31% | 24.19% | 13.32% | PARTIAL |
| Vega-U 裸接 | 71.72% | 14.46% | 13.82% | 37.31% | 19.67% | NOT_EFFECTIVE |
| OpenAI 低延遲 校準 | 76.06% | 9.16% | 14.79% | 24.81% | 12.72% | EFFECTIVE |
| Vega-U 校準 | 78.97% | 8.97% | 12.06% | 25.06% | 12.64% | EFFECTIVE |
| OpenAI 低延遲 校準＋DT | 76.57% | 8.64% | 14.79% | 20.21% | 11.28% | EFFECTIVE |
| Vega-U 校準＋DT | 74.24% | 8.84% | 16.92% | 21.58% | 11.75% | EFFECTIVE |

| `tau=0.5` 組別 | 跟對 | 錯人含錯鏡 | 失聯 | 盲區誤鎖 | 全片錯鎖 | C1–C5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rule B1 | 75.34% | 11.94% | 12.70% | 36.44% | 17.53% | 基準 |
| 歷史 N5 N3-L | 68.11% | 5.34% | 26.55% | 12.62% | 7.00% | PARTIAL |
| 歷史 N5 N3-L＋DT（#929） | 72.02% | 5.27% | 22.72% | 8.02% | 5.89% | — |
| OpenAI 低延遲 裸接 | 62.83% | 7.06% | 30.11% | 16.23% | 9.15% | PARTIAL |
| Vega-U 裸接 | 63.28% | 11.06% | 25.65% | 30.22% | 15.43% | PARTIAL |
| OpenAI 低延遲 校準 | 66.64% | 6.84% | 26.51% | 16.29% | 9.00% | PARTIAL |
| Vega-U 校準 | 65.78% | 6.04% | 28.18% | 15.67% | 8.23% | PARTIAL |
| OpenAI 低延遲 校準＋DT | 68.77% | 6.88% | 24.35% | 14.37% | 8.59% | PARTIAL |
| Vega-U 校準＋DT | 64.29% | 6.59% | 29.12% | 16.04% | 8.74% | PARTIAL |

低延遲 OpenAI 的 `tau=0.2` 裸接、校準、校準＋DT 跟對率分別為 **73.58%、76.06%、76.57%**。相對 Rule B1，校準＋DT 的跟對差為 +1.23 pp［−12.10, +6.07］、全片錯鎖差為 −6.25 pp［−9.44, +1.91］，兩項 95% 區間都含零，不能下結論；點估計的方向不構成顯著改善。唯一區間不含零的是盲區誤鎖（−16.23 pp［−23.79, −3.30］），來源為彙整 JSON 的 `openai.arms["calibrated-dt-tau0.2"].comparisons.B1`（既有數字，未改動）。校準臂扣除太小裁切後詢問 1,379 次，段內實際接到 995 筆快取回答。加 DT 為 1,292 次及 911 筆。這些是閉迴路重播的詢問與到達數，全量採集的 1,792 次覆蓋校準集與可能未被追蹤器詢問的候選。合體 #940 的 79.03% 基於推估的 Proposal B 到達時間，保留為 [歷史整合結果](https://github.com/Polalalabear/amidst/pull/940)。

| `tau=0.2` 差值（pp，家族配對 95% CI） | 跟對 | 錯人含錯鏡 | 失聯 | 盲區誤鎖 | 全片錯鎖 |
| --- | ---: | ---: | ---: | ---: | ---: |
| OpenAI 校準 − 裸接 | +2.48 [-2.88, +6.35] | -0.95 [-2.89, +1.41] | -1.52 [-3.66, +2.25] | +0.62 [-0.62, +2.01] | -0.60 [-1.94, +1.02] |
| OpenAI 加 DT − 校準 | +0.51 [-3.26, +3.12] | -0.51 [-3.21, +3.63] | +0.00 [-0.50, +0.36] | -4.60 [-11.19, +1.03] | -1.45 [-4.74, +2.93] |
| OpenAI 校準＋DT − Rule B1 | +1.23 [-12.10, +6.07] | -3.30 [-6.51, +3.71] | +2.09 [-1.32, +11.08] | -16.23 [-23.79, -3.30] | -6.25 [-9.44, +1.91] |
| OpenAI 校準 − Vega 校準 | -2.92 [-9.76, +5.03] | +0.18 [-6.39, +5.49] | +2.73 [-0.17, +6.64] | -0.25 [-15.63, +16.30] | +0.09 [-8.66, +7.66] |
| OpenAI 校準＋DT − Vega 校準＋DT | +2.33 [-3.29, +9.82] | -0.20 [-6.64, +4.92] | -2.13 [-3.52, +0.39] | -1.37 [-16.19, +13.49] | -0.47 [-8.95, +6.57] |

家族配對使用 2,000 次重抽樣（seed 660），以同一重抽樣計算成對差值。「校準＋DT − Rule B1」列取自彙整 JSON 既有的 B1 比較區間，跟對與全片錯鎖兩欄區間含零，僅盲區誤鎖欄不含零。Vega 和 OpenAI 的比較包含回答規則、校準 LR、硬體及量到的回覆時間等差異。校準及 DT 的效果以同模型內配對為準。歷史 N5 的 N3-L/DT 來源為 [#929 固定實驗](https://github.com/Polalalabear/amidst/blob/3c7c5d19bdb1851d87f58bbabb615a1c03c51224/docs/evaluation/TRACKER_DT_SOFTPRIOR_PILOT_20261205.md)。

## E 集單點排序

T 為目標，A 與 B 為干擾者。評分端標記候選框，其中 T 859、A 239、B 226；其餘評分類別不進下表。AUC 同分各給半分。

| 組別／分數 | T 對 A AUC | T 對 B AUC |
| --- | ---: | ---: |
| 歷史 OpenAI N5，雙順序 P(SAME) | 0.9190 | 0.9380 |
| OpenAI 低延遲，單順序 P(SAME) | 0.8610 | 0.8467 |
| OpenAI 低延遲，離散 LR | 0.8423 | 0.8450 |
| OpenAI 低延遲，分箱校準 LR | 0.7591 | 0.8309 |
| Vega-U，單順序 P(SAME) | 0.6739 | 0.7780 |
| Vega-U，離散 LR | 0.5000 | 0.5000 |
| Vega-U，分箱校準 LR | 0.6642 | 0.7345 |

追蹤評分、單點 AUC、回覆／預算收據見 [彙整 JSON](../../report/tracker/data/openai-full-950/summary.json)。原始回答、帳本、乾跑與完整逐段輸出的位置及 SHA-256 見 [LOCAL 清單](../../report/tracker/data/openai-full-950/MANIFEST.md)。

## 重現

在包含本 PR 的獨立 clone 執行。需專案 Python 環境與下列 LOCAL 輸入。依賴與歷史摘要從固定提交取回並核對 SHA-256。`score` 自既有回覆重播六組，再由組裝器用這次的逐段評分、固定歷史比較、原始帳本與 [截止快照](../../report/tracker/data/openai-full-950/budget-snapshot.json) 計算完整彙整。組裝完成才將結果與 Git 中的彙整逐位元核對，預期 SHA-256 為 `56599c39df9bf7afb55e4fc6328a2e3f42cddb074b333760d8c784ad0f71294f`。

```sh
set -eu
export PYTHONPATH=src
E="${AMIDST_ARTIFACTS:-$HOME/amidst/local/evidence}"
D="$E/openai-full-950-deps"
R="$(mktemp -d "$E/openai-full-950-repro.XXXXXX")"
mkdir -p "$D"
get_pin() {
  if [ -e "$D/$3" ]; then
    return
  fi
  gh api -H 'Accept: application/vnd.github.raw+json' \
    "repos/Polalalabear/amidst/contents/$1?ref=$2" > "$R/$3"
  mv "$R/$3" "$D/$3"
}
get_pin scripts/evaluation/tracker_propb_lowlat_vlm.py 7df2325f2e326f680029a749d1f53da625205f6f tracker_propb_lowlat_vlm.py
get_pin scripts/evaluation/tracker_calibrated_open_vlm.py 629533e14ea02f96d82ddfad4094d6a725020808 tracker_calibrated_open_vlm.py
get_pin report/tracker/data/calibrated-open-vlm-vega-u/summary.json 629533e14ea02f96d82ddfad4094d6a725020808 vega-summary.json
get_pin report/tracker/data/dt-softprior-pilot/summary.json 3c7c5d19bdb1851d87f58bbabb615a1c03c51224 n5-dt-summary.json
run() { python scripts/evaluation/openai_full_950.py "$@" --deps "$D" --evidence "$E"; }
python -m pytest -q tests/evaluation/test_openai_full_950.py
run score --output "$R/score.json"
python scripts/evaluation/openai_full_950_summary.py --deps "$D" --evidence "$E" \
  --score "$R/score.json" --output "$R/summary.json" --verify-published
run export --case-id E6-S03 --output "$R/E6-S03-replay.json"
```

帳本快照先由 D413 對帳收據取出基準金額及時間，將證據清單中至 2026-12-05 12:21:36 UTC 的歷史列納入守門起點。本組帳本另截到同日 12:42:03 UTC。程式只計算已登錄的來源及區間，跳過之後追加的列，並核對區間內容雜湊。兩份 N5 帳本的區間內容一致才扣掉其一，仍保留正式守門採用的未去重值。

### 未來另行獲准的收集

確認本次用途及金額另有授權後，用新的 `--run-id` 明確區隔，例如 `run dry --run-id next01`。以相同 ID 執行 `run ask --run-id next01 --limit 3`。程式依凍結題庫順序選出前三個新配對，已知先導 ID 與標成沿用的回答都排除。健康檢查逐筆執行。三筆都有 VALID 才能以 `run ask --run-id next01` 執行其餘 ID。每次發送前仍重跑估算、由 ApiGuard 記帳，同一 evidence 根目錄的 #950 收集以檔案鎖（`.openai-full-950-collect.lock`）互斥，第二個程序會被拒絕。健康檢查對每筆回答套用與評分相同的驗證（`valid_answer`：模型、細節、選項、計時、機率），模型或計時欄位不符即視為失敗。

若中斷而已記錄的健康回答均有效，用同一 ID 重跑 `ask --limit 3` 可接續缺少的健康配對，完成後重跑該指令只報已通過。只要任一健康配對記錄為錯誤，該批次保留原 `answers.jsonl` 與 `ledger/usage.jsonl`，健康和批次指令都停止。修復問題並重新取得額度授權後，以另一個 `--run-id` 重新乾跑與做健康檢查，前次帳本照樣納入累計。既有成功回覆、失敗回覆、乾跑與帳本保存在各自原目錄。

輸入根目錄為 LOCAL evidence。使用 tracker-n5-cloud-20261201/r1 的 pairs.json、tracker-propb-20261205 的試跑回答與原裁切來源、tracker-n6-20261130 的 Re-ID 分數、e8-pack-20261128 的 pack 和 mac_index.json、tracker-n3-reid-20261201 的凍結輸出、e3-gt-rebuilt-20261130、e6-formal-20261127 與 f4-658-20261122 的評分資料。來源 pin 沿用上述兩份程式。缺少 LOCAL 輸入時不能僅由 GitHub 重新評分。


### 付費批次序列化（D520）

USD 90 累計上限的守門只讀批次開始時的帳本快照，不涵蓋同時進行的其他程序。跨程序原子預留實作合併前，付費批次一律序列化：**同時只跑一個付費執行器**：不得與其他付費腳本、其他 evidence 根目錄的收集或另一個 #950 `--run-id` 並行。同一 evidence 根目錄由檔案鎖拒絕重複啟動；不同根目錄或不同腳本之間沒有鎖，由操作者序列化。#976 只是回歸證據與暫行手冊，合併後仍不解除序列化。

### E6-S03 推論端匯出

`export` 從固定輸入及同一批回答重播單一片段，在評分前匯出。每組 150 筆（tick 0–149），時鐘 `live-E6-S03-5hz-v1`、每 tick 200,000 微秒，身分 `UNCONFIRMED`。保留合成 RGB index、來源記錄、輸入觀測、追蹤程式與模型回覆雜湊。六組 canonical row digest 均與全量 `score` 的 `traces[arm].rows_sha256["E6-S03"]` 相同。既有輸出檔以唯讀方式留存。重現輸出會記下執行時的腳本 SHA，整檔可能隨修訂改變。逐組 canonical rows SHA、來源時鐘及影格索引雜湊供跨版本對照。

`schema` 為 `amidst.tracker-openai-full-950.replay.v1`。要逐列驗證，可使用 N1 的 `dump_bytes(rows)`（JSON sort keys，分隔符 `(',', ':')`，禁止 NaN）計算 SHA-256。供 #960 使用的 JSON、各組 digest 與來源時鐘見 [清單](../../report/tracker/data/openai-full-950/MANIFEST.md)。
