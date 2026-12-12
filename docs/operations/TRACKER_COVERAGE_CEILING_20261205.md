# 追蹤召回率、種子與觀測上限

[#965](https://github.com/Polalalabear/amidst/issues/965) · [Draft #957](https://github.com/Polalalabear/amidst/pull/957) · [聚合資料](../../report/tracker/data/coverage-ceiling/summary.json) · [圖](../../report/figures/fig_tracker_coverage_ceiling.svg)

## 種子缺口集中在兩段

凍結 E3/E6 的 28 段、16 家族、共 7,058 ticks，每 tick 0.2 秒。主召回率的分母是 5,450 個 GT 可見 ticks（1,090 秒），另有 1,608 盲區 ticks。追蹤身分為 `UNCONFIRMED`，實體可通行性為 `UNKNOWN`。

| 首次 Baseline `ACQUIRE` | 全 tick | 可見 ticks（佔 5,450） | 可見時有正確凍結偵測／N3 觀測成員 |
| --- | ---: | ---: | ---: |
| E6-S04，全段無種子 | 155 | 128 | 126／126 |
| E6-S07，全段無種子 | 150 | 115 | 113／113 |
| 有種子的場景，首次鎖定前 | 3 | 3 | 0／0 |
| 共有啟動扣分 | 308 | **246（4.51%）** | **239／239** |
| 含首次鎖定及後續 | 6,750 | 5,204（95.49%） | 5,093／5,090 |

兩段無種子共 243 個可見 ticks，其中 239 ticks（98.35%）已存在可評正確的框，且進入 N 系列觀測。另 3 個種子前 ticks 全屬 E6-S10，當時沒有可判對的凍結框。此處 `ACQUIRE` 指 Baseline 首次自動鎖定事件，N3-L 等組沿用該事件；外觀比較還依賴 Baseline 取得的參照裁切圖。上表的 GT 命中只供事後描述。Baseline 自動選擇遇到多個同色群組會進入 `NEEDS_PICK`，待人工點選，因此單純增加外觀答案覆蓋無法改變既定種子時鐘。因果重試另見 [#966](https://github.com/Polalalabear/amidst/issues/966)。

移除 246 ticks 後，Baseline 同一個跟對分子 4,106 的分數由 75.34% 變為 78.90%，歷史 N3-L 同一個跟對分子 3,712 由 68.11% 變為 71.33%。兩組皆與 #920 所發佈的全段、鎖定後召回率與失聯秒數相符。這是重切分母。#915 引用的 20.2% 是模擬 N3-oracle-full 的失聯 243.2 秒中，取得前的 49.2 秒。153.2 秒（63.0%）同樣採用該模擬組的失聯分母，描述兩次發問之間的分桶。 [#920](https://github.com/Polalalabear/amidst/pull/920) · [#915](https://github.com/Polalalabear/amidst/pull/915) · [既有失聯分解](../evaluation/TRACKER_LOST_DECOMP_MULTICAM_20261201.md)

## 全段錯誤與可選證據

每列下方的前十個欄位是互斥計數，和為 5,450。先分無種子與種子前，再記錄實際成功，然後把其餘種子後錯誤分成「沒有任何正確偵測」、「有偵測但經 N3 合併後無正確成員」或「候選支持的錯誤」。因此「錯鏡／錯人／失聯」欄只計入有候選支持的錯誤。Baseline 的候選支持以任一凍結原始框認定，N3 系列採實際合併後的觀測成員。完整原始評分類別保存在 JSON 的 `visible_scorer_classes`；誤報另列，以 1,608 為分母。

| 組別 | 無種子 | 種子前 | 無正確偵測 | 有偵測，無正確觀測成員 | 錯鏡 | 錯人 | 失聯 | 位置偏差 | 正確框 | 正確位置 | 召回率 | 誤報率 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 243 | 3 | 104 | 0 | 387 | 224 | 382 | 1 | 4,018 | 88 | 75.34% | 586 (36.44%) |
| 歷史 N3-L τ=.5 | 243 | 3 | 111 | 3 | 170 | 104 | 1,104 | 0 | 3,712 | 0 | 68.11% | 203 (12.62%) |
| #929 N3-L τ=.2 | 243 | 3 | 111 | 3 | 265 | 167 | 469 | 0 | 4,189 | 0 | 76.86% | 333 (20.71%) |
| #929 N3-L＋DT τ=.5 | 243 | 3 | 111 | 3 | 180 | 86 | 899 | 0 | 3,925 | 0 | 72.02% | 129 (8.02%) |
| #929 N3-L＋DT τ=.2 | 243 | 3 | 111 | 3 | 237 | 117 | 393 | 0 | 4,343 | 0 | 79.69% | 214 (13.31%) |
| #951 裸接 τ=.5 | 243 | 3 | 111 | 3 | 233 | 135 | 1,298 | 0 | 3,424 | 0 | 62.83% | 261 (16.23%) |
| #951 裸接 τ=.2 | 243 | 3 | 111 | 3 | 342 | 183 | 555 | 0 | 4,010 | 0 | 73.58% | 389 (24.19%) |
| #951 校準 τ=.5 | 243 | 3 | 111 | 3 | 235 | 116 | 1,107 | 0 | 3,632 | 0 | 66.64% | 262 (16.29%) |
| #951 校準 τ=.2 | 243 | 3 | 111 | 3 | 312 | 157 | 476 | 0 | 4,145 | 0 | 76.06% | 399 (24.81%) |
| #951 校準＋DT τ=.5 | 243 | 3 | 111 | 3 | 269 | 83 | 990 | 0 | 3,748 | 0 | 68.77% | 231 (14.37%) |
| **#951 校準＋DT τ=.2** | 243 | 3 | 111 | 3 | 308 | 129 | 480 | 0 | 4,173 | 0 | 76.57% | 325 (20.21%) |

Baseline 的 994 個候選支持錯誤是 `387 + 224 + 382 + 1`，為全部可見 ticks 的 **18.24%**，或實際未跟對的 1,344 ticks 中的 **73.96%**。其餘 350 是種子扣分 246 和種子後無正確偵測且實際未跟對 104。88 個無框位置成功中，7 個當下沒有正確凍結框。Baseline 原始錯鏡、錯人、失聯、位置偏差分別為 422、229、692、1；這些原始類別同時涵蓋在前層被截走的 ticks。

#951 校準＋DT 的 τ=.2 組有 **1,277** 個實際未跟對 ticks，其中種子扣分 **246**、種子後無正確框或觀測成員 **114**、存在正確觀測成員 **917**（佔未跟對 **71.81%**、佔全部可見 **16.83%**）。最大單一分桶是 **480** 個候選支持的失聯 ticks（96.0 秒）。其中 **478** 個即使沿用實際上一鏡，仍存在符合原顯示規則的正確選項。候選支持的錯鏡為 308，固定上一鏡後尚可選對 244；129 個候選支持的錯人全部仍有原規則可顯示的正確選項。候選存在描述可測空間，實際的追蹤器仍須以可用證據分辨人與鏡頭。

接續試驗可沿用 #951 實際到達時鐘、答案、種子及 DT，只在相鄰 ticks 有連續同一 tracklet 支持且第一、第二觀測指派分數差距夠大時放寬顯示。與固定 τ=.2 與 .5 對照，以家族隔離的留一家族外法預先決定門檻。τ=.5 降至 .2 已多跟對 425 ticks，同時多 94 個誤報 ticks。試驗應同時記候選支持的失聯、其餘錯誤新舊流向、誤報與鎖定錯誤，並以凍結的 C1–C5 和家族配對差作判斷。

## 這些上限的約束

| 可見分母均 5,450 | 最大正確 ticks | 上限 |
| --- | ---: | ---: |
| 任一凍結偵測框，每 tick 可跨鏡自由挑選 | 5,332 | **97.83%** |
| 只允許在同一種子出現後輸出任一凍結框 | 5,093 | **93.45%** |
| N3 只可展示同一種子後的合併觀測成員，允許任意挑鏡 | 5,090 | **93.39%** |
| N3 保持原本的種子鎖定、觀測與持續鏡頭規則 | 5,089 | **93.38%** |
| Baseline 保留已記錄且評為正確的位置輸出，同一種子後放寬到任一凍結框 | 5,100 | **93.58%** |

- **凍結框界。** 118 個可見 ticks 無任何框通過同一主評分器的框條件（對可見攝影機使用中心落在 GT box 內或 IoU ≥ 0.3）。這是只允許展示現有框時的有限樣本硬限制。若能新增偵測、補插框或輸出新位置估計，適用的限制會變。Baseline 的主跟對包含無框位置分數，且 1.5 m 規則可以在無正確框時給分；表中 93.58% 固定既有可計位置成果，屬混合輸出條件界。
- **N3 的序列界。** 固定首次鎖定時間和位置、同色與地面投影過濾、跨鏡合併。沿用 seed tick 半徑內最近觀測。後續每 tick 可棄答或任選一筆觀測，沿用先留在前鏡、否則挑最高框的攝影機規則。動態規劃將上一個活動鏡頭作為狀態，允許不跟對的框改變後續鏡頭，最大化正確追蹤數；這個上界不額外限制誤報、身份指派、顯示門檻、因果證據、發問頻率或答覆到達。不同可行序列的未來鏡頭狀態會改變，因此另記錄「固定實際上一鏡頭」時的單 tick 可用性。兩者是不同限制下的量。
- **模擬工作點。** #906 在 N3 原先的發問、觀測、更新及顯示閾值下，模擬完美、零延遲、全覆蓋回覆得到 75.72%。該值描述這一特定模擬工作點。#929 的歷史回覆和 #951 的實收回覆都保留各自的延遲、校準和動態題列。候選數與序列上界使用 GT 做離線計分，沒有聲稱模型能實際找到所有可選框。 [#906](https://github.com/Polalalabear/amidst/pull/906) · [#929](https://github.com/Polalalabear/amidst/pull/929) · [#951](https://github.com/Polalalabear/amidst/pull/951)

## 稽核與重現

先完成推論列核對，再打開 GT sidecars。Baseline 從 E8 凍結 pack 讀取並以 F4 的 16 段和整批 E8 結果驗證。歷史 N3-L 逐段讀原檔並核對凍結報告。本次重播 #929 的三個尚未涵蓋組和 #951 六組，各逐段與原報告 canonical rows SHA-256 比對；沒有付費 API、模型推論或處理 RGB。E3 GT 使用核准的重建 sidecars，E6 沿用原凍結 sidecars。來源大小、校驗和、重建說明見[來源清單](../../report/tracker/data/coverage-ceiling/MANIFEST.md)。

依既有 `#957` clone 執行。下列 `P`、`OUT` 都是可寫入且無同名輸出的目錄。

```sh
set -eu
export PYTHONPATH=src
E="${AMIDST_ARTIFACTS:-$HOME/amidst/local/evidence}"
P="${TRACKER_AUDIT_PINS:-../coverage-ceiling-pins}"
OUT="${TRACKER_AUDIT_OUT:-$(mktemp -d "$E/coverage-ceiling-repro.XXXXXX")}"
mkdir -p "$P" "$OUT"
get_pin() {
  gh api -H 'Accept: application/vnd.github.raw+json' \
    "repos/Polalalabear/amidst/contents/$1?ref=$2" > "$P/$3"
}
get_pin scripts/evaluation/tracker_dt_softprior_pilot.py 3c7c5d19bdb1851d87f58bbabb615a1c03c51224 tracker_dt_softprior_pilot.py
get_pin report/tracker/data/dt-softprior-pilot/summary.json 3c7c5d19bdb1851d87f58bbabb615a1c03c51224 dt-summary.json
get_pin report/tracker/data/post-acq-slice/summary.json 4c0dd29bc5c496423caea64113b6d1719e3b01b0 post-acq-slice.json
get_pin scripts/evaluation/openai_full_950.py 7451957da8e5d8ae8da768c223af41a3acff1718 openai_full_950.py
get_pin scripts/evaluation/tracker_propb_lowlat_vlm.py 7df2325f2e326f680029a749d1f53da625205f6f tracker_propb_lowlat_vlm.py
get_pin scripts/evaluation/tracker_calibrated_open_vlm.py 629533e14ea02f96d82ddfad4094d6a725020808 tracker_calibrated_open_vlm.py
python scripts/evaluation/tracker_coverage_ceiling.py --evidence "$E" --pins "$P" \
  --out "$OUT/summary.json" --ticks "$OUT/ticks.csv"
MPLCONFIGDIR="$OUT/mpl-cache" python scripts/evaluation/plot_tracker_coverage_ceiling.py \
  "$OUT/summary.json" "$OUT/fig_tracker_coverage_ceiling"
python -m pytest -o addopts='' -q -p no:cacheprovider tests/evaluation/test_tracker_coverage_ceiling.py \
  tests/evaluation/test_tracker_stage0.py tests/evaluation/test_tracker_n3_reid.py
git diff --check
```
