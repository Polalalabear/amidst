# OpenAI 低延遲模型在 28 段追蹤中的表現

本實驗補足 [#940](https://github.com/Polalalabear/amidst/pull/940) 僅縮放 N5 延遲的限制。沿用 [#937](https://github.com/Polalalabear/amidst/pull/937) 的單次、固定左右順序、低細節（`low` detail）`gpt-6.1-terra` 請求，逐對使用實際回答與實測等待時間；追蹤器在離線重播中依到達時間採用證據，未量測攝影機串流、擷取、排隊與 UI 的端到端延遲。

OpenAI 共取得 **1,792/1,792 對有效回答**。與 Rule Baseline 比較時，預登的 `tau=0.5` 與探索性的 `tau=0.2` 應一併解讀，兩者的取捨不同：

| 校準＋DT − Rule Baseline（pp，家族配對 95% CI） | 跟對 | 錯人含錯鏡 | 失聯 | 盲區誤鎖 | 全片錯鎖 | C1–C5 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 預登 `tau=0.5` | −6.57 [−22.67, −0.32] | −5.06 [−7.81, +0.48] | +11.65 [+6.30, +24.08] | −22.08 [−29.51, −6.56] | −8.94 [−11.95, −1.12] | PARTIAL |
| 探索 `tau=0.2` | +1.23 [−12.10, +6.07] | −3.30 [−6.51, +3.71] | +2.09 [−1.32, +11.08] | −16.23 [−23.79, −3.30] | −6.25 [−9.44, +1.91] | EFFECTIVE |

- `tau=0.5` 將全片錯鎖由 Baseline 的 17.53% 降到 8.59%，盲區誤鎖由 36.44% 降到 14.37%，兩項重抽樣區間都不含零；代價是跟對由 75.34% 降到 68.77%（區間上界為 −0.32 pp），失聯增加 11.65 pp。錯人含錯鏡的區間跨零。
- `tau=0.2` 的跟對為 76.57%（+1.23 pp），全片錯鎖為 11.28%（−6.25 pp）。只有盲區誤鎖的 95% 區間不含零，其餘四項區間皆跨零，方向無法由本樣本確定。
- 整體而言，預登的 `tau=0.5` 以較低跟對與較多失聯換取較少錯鎖；探索性的 `tau=0.2` 對跟對的點估計較有利，但減少錯鎖的區間證據較弱。
- `EFFECTIVE` 與 `PARTIAL` 只是 scorer 對點估計套用固定規則的標籤，不是統計檢定（定義見〈28 段閉迴路〉）。所有比較皆屬同一批 28 段合成場景的探索性分析，未做多重比較校正，95% 家族配對區間僅呈現此 16 個家族的重抽樣不確定性，不作正式顯著性宣稱。
- 上表兩組區間取自 [發布摘要](../../report/tracker/data/openai-full-950/summary.json) 的 `openai.arms["calibrated-dt-tau0.5"].comparisons.B1` 與 `openai.arms["calibrated-dt-tau0.2"].comparisons.B1`。本文未列出其他 `tau=0.5` 組別對 Baseline 的成對區間。

## 設計

- 對齊 [#946 的固定版本](https://github.com/Polalalabear/amidst/blob/629533e14ea02f96d82ddfad4094d6a725020808/scripts/evaluation/tracker_calibrated_open_vlm.py)。以凍結的 `pairs.json` 為準，E 集 1,403 對供追蹤使用，K 集 389 對供校準使用。沿用的 160 對逐一核對設定、配對指紋、圖像與來源影格 SHA-256，其餘題目重新詢問；合成裁切圖不含評分標籤。
- 比較三種用法：直接採用類別（裸接）、以 K 集校準、校準後加入 DT 空間權重，各在預登門檻 `0.5` 與探索門檻 `0.2` 下重播。校準採用留一家族法（LOFO），逐一留出整個劇本家族，以其餘家族的自監督 P1/N1 建表；棄答依固定規則映為 `0.5` 再套用校準表，無效回覆不提供證據。
- 六組決策全部凍結後才讀取 GT。沿用 E3 重建與 E6 原始標籤，並驗證 Baseline 與逐段時間覆蓋。成對區間由 16 個家族重抽樣計算。身分維持 `UNCONFIRMED`，實體通行性為 `UNKNOWN`；本實驗屬既有合成場景的探索性比較。
- 模型有效回答費用、本次新增帳本費用與單次部署成本的分母各不相同。全題庫涵蓋校準集及重播未必觸發的候選；雲端計時包含網路往返，Colab 計時另列硬體，開源零 API 費用未計入硬體成本。

## 實答、延遲與成本

1,792 對均有有效回答，其中 160 對 E 沿用已核對的 [#937 先導](https://github.com/Polalalabear/amidst/pull/937)，1,632 對為新回覆。有效回答包含結構合法的 `CANNOT_TELL`：E 集棄答 649 對（46.3%），K 集棄答 231 對（59.4%）。兩組 OpenAI 均使用 `gpt-6.1-terra`，呼叫設定列於下表。N5 的雙順序計時取每對兩次完成時間的較大值，對應它在 N3-L 回放的到達規則。

| 實測來源與硬體 | E 對數 | E p50／p95（秒） | K p50／p95（秒） | 1,792 對有效回答成本 |
| --- | ---: | ---: | ---: | ---: |
| OpenAI 低延遲，low detail／低推理／單順序 | 1,403 | 2.095／3.227 | 2.080／3.072 | USD 1.025589 |
| 歷史 OpenAI N5，high detail／雙順序 | 1,403 | 7.761／17.037 | 8.392／16.480 | USD 4.707397 |
| Vega-U 0.8B，Colab Tesla T4 | 1,403 | 0.140／0.160 | 未列 | USD 0 API |

有效回答成本的分母為全量 E＋K 題庫：OpenAI 新作答 USD 0.934484 加上先導沿用 USD 0.091105，合計 USD 1.025589。本次新增 ApiGuard 帳本為 USD 0.939650，包含三筆缺 schema 在送出前即失敗的保守占額 USD 0.005166（不計入有效回答；初次嘗試封存檔 `initial-schema-error.jsonl` 留有兩筆 schema 失敗，第三筆保守占額僅記於帳本）。最後一份乾跑（`dry-163.json`）從 163 個既有 ID 起算，剩餘 1,629 對預估 USD 3.095100；單組上限 USD 5，守門累計上限 USD 90。

本次守門沿用的累計起點為 USD 58.2455899，加上本次帳本為 USD 59.1852399。經核對舊 N5 原跑與重評共用同一筆 USD 4.707397，扣除已知重複項後的累計為 USD 54.4778429，再扣除本次送出前保守占額為 USD 54.4726769（帳本累計均依專案內權限守門紀錄核算）。歷史全量 N5 數字見 [重評收據](../../report/tracker/data/n5/rescore_review878/eval.json)，Vega 計時見 [#946 固定摘要](https://github.com/Polalalabear/amidst/blob/629533e14ea02f96d82ddfad4094d6a725020808/report/tracker/data/calibrated-open-vlm-vega-u/summary.json)。

## 28 段閉迴路

評測範圍為 16 個家族、7,058 tick（每 tick 0.2 秒），含可見 5,450 tick、全盲 1,608 tick、GT 未知 0 tick。跟對、錯人與失聯除以可見 tick，盲區誤鎖除以全盲 tick，全片錯鎖為錯人（含錯鏡）加盲區誤鎖除以全部有判定 tick。C1–C5 沿用原 scorer 對 Baseline 的規則（見下節）。兩模型共用凍結 E/K、觀測、追蹤器與 DT 參數，各自使用自身的回答與實測到達時間。

| `tau=0.2` 組別 | 跟對 | 錯人含錯鏡 | 失聯 | 盲區誤鎖 | 全片錯鎖 | C1–C5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rule Baseline | 75.34% | 11.94% | 12.70% | 36.44% | 17.53% | 基準 |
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
| Rule Baseline | 75.34% | 11.94% | 12.70% | 36.44% | 17.53% | 基準 |
| 歷史 N5 N3-L | 68.11% | 5.34% | 26.55% | 12.62% | 7.00% | PARTIAL |
| 歷史 N5 N3-L＋DT（#929） | 72.02% | 5.27% | 22.72% | 8.02% | 5.89% | — |
| OpenAI 低延遲 裸接 | 62.83% | 7.06% | 30.11% | 16.23% | 9.15% | PARTIAL |
| Vega-U 裸接 | 63.28% | 11.06% | 25.65% | 30.22% | 15.43% | PARTIAL |
| OpenAI 低延遲 校準 | 66.64% | 6.84% | 26.51% | 16.29% | 9.00% | PARTIAL |
| Vega-U 校準 | 65.78% | 6.04% | 28.18% | 15.67% | 8.23% | PARTIAL |
| OpenAI 低延遲 校準＋DT | 68.77% | 6.88% | 24.35% | 14.37% | 8.59% | PARTIAL |
| Vega-U 校準＋DT | 64.29% | 6.59% | 29.12% | 16.04% | 8.74% | PARTIAL |

### C1–C5 與 EFFECTIVE 的意義

C1–C5 是 scorer（`tracker_n1_eval.py` 的 `verdict`）對照 Baseline 的預登規則，直接比較整數 tick 計數：

- C1：錯人 tick 不超過 Baseline 的 0.8 倍，且 Baseline 錯人 tick 大於 0。
- C2：同色混淆 tick 少於 Baseline。
- C3：跟對率不低於 Baseline 減 2 個百分點。
- C4：盲區誤鎖 tick 不超過 Baseline。
- C5：錯人加盲區誤鎖 tick 不超過 Baseline。

C1–C3 全部成立計為改善錯人，C4 與 C5 都成立計為未增加盲區誤鎖。兩者皆成立為 `EFFECTIVE`，僅成立其一為 `PARTIAL`，皆不成立為 `NOT_EFFECTIVE`。

這套規則只看點估計，沒有信賴區間，也不是統計檢定。`EFFECTIVE` 只代表點估計通過上述規則，不代表各項指標都有可靠改善。例如 `tau=0.2` 的 OpenAI 校準＋DT 標為 `EFFECTIVE`，但它對 Baseline 的跟對、錯人含錯鏡、失聯與全片錯鎖四項 95% 家族配對區間都跨零。不確定性應對照下表的 16 家族重抽樣區間，且在無多重比較校正的探索設定下，區間不含零亦不作正式顯著性宣稱。`tau=0.5` 的 OpenAI 校準＋DT 為 `PARTIAL`，與 C3 不成立一致（跟對比 Baseline 低 6.57 pp，超過 2 pp 容許）。表中未列出 C2 的同色計數，本文未重算 C2。

低延遲 OpenAI 在 `tau=0.2` 下，裸接、校準、校準＋DT 的跟對率分別為 **73.58%、76.06%、76.57%**。相對 Rule Baseline，校準＋DT 的跟對差為 +1.23 pp［−12.10, +6.07］、全片錯鎖差為 −6.25 pp［−9.44, +1.91］，兩項 95% 區間均跨零，點估計方向無法確認為實際改善；唯一區間不含零的是盲區誤鎖（−16.23 pp［−23.79, −3.30］），來源為彙整 JSON 的 `openai.arms["calibrated-dt-tau0.2"].comparisons.B1`（既有數字，未改動）。重播時扣除過小裁切後，校準臂詢問 1,379 次、段內實際接到 995 筆快取回答，校準＋DT 詢問 1,292 次、實際接到 911 筆（全量採集的 1,792 次另涵蓋校準集及未被追蹤器詢問的候選）。[#940](https://github.com/Polalalabear/amidst/pull/940) 的 79.03% 基於推估的 Proposal B 到達時間，保留為 [歷史整合結果](https://github.com/Polalalabear/amidst/pull/940)。

| `tau=0.2` 差值（pp，家族配對 95% CI） | 跟對 | 錯人含錯鏡 | 失聯 | 盲區誤鎖 | 全片錯鎖 |
| --- | ---: | ---: | ---: | ---: | ---: |
| OpenAI 校準 − 裸接 | +2.48 [-2.88, +6.35] | -0.95 [-2.89, +1.41] | -1.52 [-3.66, +2.25] | +0.62 [-0.62, +2.01] | -0.60 [-1.94, +1.02] |
| OpenAI 加 DT − 校準 | +0.51 [-3.26, +3.12] | -0.51 [-3.21, +3.63] | +0.00 [-0.50, +0.36] | -4.60 [-11.19, +1.03] | -1.45 [-4.74, +2.93] |
| OpenAI 校準＋DT − Rule Baseline | +1.23 [-12.10, +6.07] | -3.30 [-6.51, +3.71] | +2.09 [-1.32, +11.08] | -16.23 [-23.79, -3.30] | -6.25 [-9.44, +1.91] |
| OpenAI 校準 − Vega 校準 | -2.92 [-9.76, +5.03] | +0.18 [-6.39, +5.49] | +2.73 [-0.17, +6.64] | -0.25 [-15.63, +16.30] | +0.09 [-8.66, +7.66] |
| OpenAI 校準＋DT − Vega 校準＋DT | +2.33 [-3.29, +9.82] | -0.20 [-6.64, +4.92] | -2.13 [-3.52, +0.39] | -1.37 [-16.19, +13.49] | -0.47 [-8.95, +6.57] |

家族配對使用 2,000 次重抽樣（seed 660），以同一重抽樣計算成對差值。「校準＋DT − Rule Baseline」列取自彙整 JSON 既有的 Baseline 比較區間，僅盲區誤鎖不含零，跟對與全片錯鎖均跨零。Vega 與 OpenAI 的跨模型比較同時包含回答規則、校準 LR、硬體與實測回覆時間等差異；校準與 DT 的效果應以同模型內配對為準。歷史 N5 的 N3-L／DT 來源為 [#929 固定實驗](https://github.com/Polalalabear/amidst/blob/3c7c5d19bdb1851d87f58bbabb615a1c03c51224/docs/evaluation/TRACKER_DT_SOFTPRIOR_PILOT_20261205.md)。

## E 集單點排序

T 為目標，A 與 B 為干擾者。評分端標記候選框中 T 859、A 239、B 226，其餘評分類別不進下表；AUC 同分各給半分。

| 組別／分數 | T 對 A AUC | T 對 B AUC |
| --- | ---: | ---: |
| 歷史 OpenAI N5，雙順序 P(SAME) | 0.9190 | 0.9380 |
| OpenAI 低延遲，單順序 P(SAME) | 0.8610 | 0.8467 |
| OpenAI 低延遲，離散 LR | 0.8423 | 0.8450 |
| OpenAI 低延遲，分箱校準 LR | 0.7591 | 0.8309 |
| Vega-U，單順序 P(SAME) | 0.6739 | 0.7780 |
| Vega-U，離散 LR | 0.5000 | 0.5000 |
| Vega-U，分箱校準 LR | 0.6642 | 0.7345 |

追蹤評分、單點 AUC 與回覆／預算收據見 [彙整 JSON](../../report/tracker/data/openai-full-950/summary.json)；原始回答、帳本、乾跑與完整逐段輸出的路徑與 SHA-256 見 [LOCAL 清單](../../report/tracker/data/openai-full-950/MANIFEST.md)。

## 重現

請在已審查 PR 的 repo 根目錄執行下列指令（需專案 Python 環境、LOCAL evidence，以及本機 git 物件庫已包含固定提交 [cf65e57](https://github.com/Polalalabear/amidst/tree/cf65e5766316f7f63857f74a89e3358b19d62436)，完整 SHA `cf65e5766316f7f63857f74a89e3358b19d62436`；若是淺複製請先 fetch 該提交）。

流程會先記下已審查 repo 根目錄與 LOCAL evidence 的絕對路徑，以 `git archive` 將固定提交 `cf65e5766316f7f63857f74a89e3358b19d62436` 解入 `$E` 下的全新暫存工作目錄 `$S`，僅從已保存的 repo 根目錄覆蓋審查版 `scripts/evaluation/openai_full_950_summary.py` 與 `tests/evaluation/test_openai_full_950.py`，再切換進 `$S` 並明確設定包含 `scripts/evaluation` 與 `src` 的 `PYTHONPATH` 執行離線測試、重播、摘要組裝核對與匯出。`tests/evaluation/test_openai_full_950.py` 共 **28 項測試全數通過**；組裝完成後會依逐段評分、固定歷史比較、原始帳本與 [截止快照](../../report/tracker/data/openai-full-950/budget-snapshot.json) 產出彙整，並與固定 SHA-256 `56599c39df9bf7afb55e4fc6328a2e3f42cddb074b333760d8c784ad0f71294f` 及已發布的 `summary.json` 逐位元比對。

```sh
set -eu
REPO="$(pwd -P)"
E="$(cd "${AMIDST_ARTIFACTS:-$HOME/amidst/local/evidence}" && pwd -P)"
D="$E/openai-full-950-deps"
S="$(mktemp -d "$E/openai-full-950-cf65e57.XXXXXX")"
R="$(mktemp -d "$E/openai-full-950-repro.XXXXXX")"
mkdir -p "$D"
git -C "$REPO" archive cf65e5766316f7f63857f74a89e3358b19d62436 | tar -x -C "$S"
cp "$REPO/scripts/evaluation/openai_full_950_summary.py" "$S/scripts/evaluation/openai_full_950_summary.py"
cp "$REPO/tests/evaluation/test_openai_full_950.py" "$S/tests/evaluation/test_openai_full_950.py"
cd "$S"
export PYTHONPATH="$S/scripts/evaluation:$S/src"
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

### 輔助模組、`v.ROOT` 覆寫與驗證版本

- **固定相依與七個輔助模組**：`openai_full_950.py` 的 `pinned()` 在載入 `$D` 中的 `tracker_propb_lowlat_vlm.py`（固定於 `7df2325`）與 `tracker_calibrated_open_vlm.py`（固定於 `629533e`，本文不修改）前會先核對 SHA-256，不符即中止。`tracker_calibrated_open_vlm.py` 頂層匯入 `tracker_n1`、`tracker_n3`、`tracker_n3_reid`、`tracker_n6_appearance`，評分函式內另匯入 `tracker_n1_eval`、`tracker_n6_eval`、`tracker_stage0`；這七個模組皆不在 `$D`，而是由 `$S` 中自固定提交 `cf65e5766316f7f63857f74a89e3358b19d62436` 解出的 `scripts/evaluation` 透過明確的 `PYTHONPATH` 提供，匯入失敗即停止。
- **`v.ROOT` 覆寫與路徑邊界**：`openai_full_950.py` 以自身位置推算 `ROOT`（於 `$S` 執行即為 `$S`），進入 `replay()` 時覆寫 `v.ROOT`、`v.EVIDENCE`、`v.PACK` 後才於 `score()` 呼叫 `v.score_main(...)`，且 `pairs.json`、`scores.json` 與 DT 圖檔（`openai_full_950.py` 第 224–225 行明確以 `ROOT / "configs/q1q5/graphs/r004/camera_graph_v3_1.json"` 傳入 `v.read_pinned(..., v.DT_GRAPH_SHA)` 與 `v.camera_hops(...)`）皆以明確路徑搭配 SHA-256 核對。由於 `pinned()` 在 `replay()` 覆寫前即自 `$D` 載入 `tracker_calibrated_open_vlm.py`（且 `collect()` 與 `openai_full_950_summary.py` 不覆寫 `v.ROOT`），覆寫不會回溯改寫模組匯入期已綁定的路徑常數；`openai_full_950_summary.py` 改由 `openai_full_950` 匯入 `ROOT` 並於 `assemble()` 以明確路徑與固定 SHA-256 核對各項固定輸入。
- **摘要雜湊核對與獨佔寫入**：`cf65e57` 原有腳本不含固定雜湊檢核，因此上述流程僅從已審查 repo 根目錄覆蓋 `scripts/evaluation/openai_full_950_summary.py` 與 `tests/evaluation/test_openai_full_950.py` 到 `$S`。審查版 `openai_full_950_summary.py` 內建 `PUBLISHED_SUMMARY_SHA = "56599c39df9bf7afb55e4fc6328a2e3f42cddb074b333760d8c784ad0f71294f"`；加上 `--verify-published` 時，`verify_published()` 會先驗證 `$S/report/tracker/data/openai-full-950/summary.json` 的 SHA-256 等於該固定值，再驗證組裝結果的 SHA-256 等於該固定值且與已發布檔案逐位元完全相同，任一不符即在寫檔前中止，不留下輸出檔。`score()`、`export_case()` 與 `openai_full_950_summary.py` 的 `main()` 皆以獨佔模式（`open(..., "x")`／`open(..., "xb")`）建立輸出檔，目標路徑已存在就會失敗，因此每次重現須以 `mktemp -d` 新建 `$R`。`tests/evaluation/test_openai_full_950.py` 的 28 項離線測試涵蓋重播輸入驗證、健康檢查閘門、檔案鎖、帳本截止與 `--verify-published` 核對，全數通過。

### LOCAL 限制與歷史帳本截止

本文的重播、評分與帳本核對皆依賴 LOCAL evidence。Git 僅保存彙整 JSON、清單、[截止快照](../../report/tracker/data/openai-full-950/budget-snapshot.json)與 SHA-256，不含原始回答、帳本、乾跑與逐段輸出；缺少 LOCAL 輸入時無法僅由 GitHub 重新評分，也不能獨立確認這些輸入本身。

LOCAL evidence 需包含：`tracker-n5-cloud-20261201/r1` 的 `pairs.json`、`tracker-propb-20261205` 的試跑回答與原裁切來源、`tracker-n6-20261130` 的 Re-ID 分數、`e8-pack-20261128` 的 pack 與 `mac_index.json`、`tracker-n3-reid-20261201` 的凍結輸出，以及 `e3-gt-rebuilt-20261130`、`e6-formal-20261127`、`f4-658-20261122` 的評分資料。

帳本快照先由 D413 對帳收據取出基準金額與時間，將證據清單中至 `2026-12-05 12:21:36 UTC` 的歷史列納入守門起點，本次帳本另截止於同日 `12:42:03 UTC`。程式只計算已登錄的來源與區間、跳過之後追加的列，並核對區間內容雜湊；因此文中累計金額僅代表這兩個截止時間的快照，不代表後續實際支出。兩份 N5 帳本的區間內容完全一致才去重扣除其一，並同時保留正式守門採用的未去重值。

### 未來另行獲准的收集

確認新用途與預算另有授權後，應以新的 `--run-id` 區隔目錄，例如先執行 `run dry --run-id next01`，再以相同 ID 執行 `run ask --run-id next01 --limit 3`。程式會依凍結題庫順序挑出前三個新配對（排除已知先導 ID 與標記沿用的回答），逐筆執行健康檢查；每筆回答均套用與評分相同的驗證（`valid_answer`：模型、細節、選項、計時與機率），任一欄位不符即判失敗。三筆皆為 `VALID` 後，才能以 `run ask --run-id next01` 收集其餘配對。每次送出前仍會重跑預算估算並由 ApiGuard 記帳；同一 evidence 根目錄以檔案鎖（`.openai-full-950-collect.lock`）互斥，第二個程序會被拒絕。

若健康檢查中斷而已紀錄的回答都有效，以同一 ID 重跑 `ask --limit 3` 可接續補齊剩餘健康配對，完成後重跑僅回報已通過。只要任一健康配對紀錄為錯誤，該批次即保留原 `answers.jsonl` 與 `ledger/usage.jsonl` 並封鎖後續健康與批次指令；待排除問題並重獲預算授權後，須改用新 `--run-id` 重新乾跑與健康檢查，前次帳本照常納入累計，既有檔案均保留於原目錄。

### 付費批次序列化（D520）

USD 90 累計上限的守門僅讀取批次開始時的帳本快照，無法涵蓋同時執行的其他程序。在跨程序原子預留機制合併前，所有付費批次一律序列化：**同時只跑一個付費執行器**，不得與其他付費腳本、其他 evidence 根目錄的收集或另一個 #950 `--run-id` 並行。同一 evidence 根目錄會由檔案鎖阻擋重複啟動；不同根目錄或不同腳本之間沒有鎖，須由操作者手動序列化。#976 僅為回歸證據與暫行手冊，合併後仍不解除序列化要求。

### E6-S03 推論端匯出

`export` 以固定輸入與同一批回答重播單一片段，在評分路徑之外直接匯出。每組共 150 筆（tick 0–149），時鐘為 `live-E6-S03-5hz-v1`、每 tick 200,000 微秒、身分 `UNCONFIRMED`，並保留合成 RGB index、來源紀錄、輸入觀測、追蹤程式與模型回覆雜湊。六組 canonical row digest 皆與全量 `score` 的 `traces[arm].rows_sha256["E6-S03"]` 一致。既有輸出檔以唯讀方式留存；重現輸出會記下執行時的腳本 SHA，整檔雜湊可能隨腳本修訂改變，跨版本對照以逐組 canonical rows SHA、來源時鐘與影格索引雜湊為準。

`schema` 為 `amidst.tracker-openai-full-950.replay.v1`。逐列驗證可使用 N1 的 `dump_bytes(rows)`（JSON 排序鍵名、分隔符 `(',', ':')`、禁止 NaN）計算 SHA-256。供 #960 使用的 JSON、各組 digest 與來源時鐘見 [清單](../../report/tracker/data/openai-full-950/MANIFEST.md)。
