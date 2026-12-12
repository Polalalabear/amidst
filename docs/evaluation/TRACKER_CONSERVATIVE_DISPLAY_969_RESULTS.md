# 保守補顯只回收 11 個候選支持的失聯 ticks

[#969](https://github.com/Polalalabear/amidst/issues/969) · [預先登記](../operations/TRACKER_CONSERVATIVE_DISPLAY_969_PREREG.md) · [聚合數據](../../report/tracker/data/conservative-display-969/summary.json) · [來源清單](../../report/tracker/data/conservative-display-969/MANIFEST.md)

沿用 #951 的 28 段、16 家族、既有 OpenAI 回覆與實際延遲，固定種子、觀測、DT、信念、詢問和答案。只有原 τ=.2 會棄答、當下最大指派機率在 [.10, .20) 且通過三格連續觀測支持時，才考慮補顯。這一條件在全批只出現 24 次。

| 顯示規則 | 跟對／5,450 可見 ticks | 錯鏡＋錯人／5,450 | 失聯／5,450 | 盲區誤鎖／1,608 | 全片錯鎖／7,058 |
| --- | ---: | ---: | ---: | ---: | ---: |
| #951 校準＋DT，固定 τ=.2 | 4,173（76.57%） | 471（8.64%） | 806（14.79%） | 325（20.21%） | 796（11.28%） |
| #951 校準＋DT，固定 τ=.5 | 3,748（68.77%） | 375（6.88%） | 1,327（24.35%） | 231（14.37%） | 606（8.59%） |
| τ=.2 加補顯，固定 margin .06 | 4,184（76.77%） | 474（8.70%） | 792（14.53%） | 333（20.71%） | 807（11.43%） |
| τ=.2 加補顯，留一家族外退路 | 4,173（76.57%） | 471（8.64%） | 806（14.79%） | 325（20.21%） | 796（11.28%） |

固定 margin 補顯 **22 次**。11 個可見 ticks 評為正確，3 個可見 ticks 評為錯鏡，另增 8 個盲區誤鎖 ticks。#965 的 **480** 個候選支持失聯中，11 個變正確、1 個變錯鏡、468 個仍失聯。原有 4,173 個跟對 ticks 都留在正確類別。此結果描述這個連續觀測與機率門檻，其他候選或追蹤方法仍待驗證。

跟對率淨增 **0.20 pp**（16 家族配對百分位 bootstrap 95% CI **+0.04 至 +0.66 pp**），低於預先登記的 **+0.50 pp** 成效門檻。C1–C5 皆過。盲區誤鎖增加 **0.4975 pp**（95% CI **0.00 至 +1.03 pp**），全片錯鎖增加 **0.156 pp**（95% CI **+0.03 至 +0.28 pp**）。風險的點估計在預登 +0.50 pp 以內，盲區誤鎖區間跨過該門檻。整體判定未通過預登門檻。

留一家族外的每折訓練資料只有 **17–24** 個符合條件的低信心 ticks，分散於 8–9 家族，均低於 **50** 個的最低量。16 折使用預登的 margin .20 退路，沒有補顯，逐段輸出與原 τ=.2 相同。這組僅能說明在目前資料量與規則下無法估計可靠的留一家族外門檻。

## 來源、重現及驗證

先寫出推論重播列，確認兩個固定門檻均符合 #951 原發布的 28 場逐場輸出 SHA-256。四組的 28 場信念摘要、問題與實際到達、候選連續性收據皆逐場等同。重播階段只讀觀測、推論快取及凍結收據。計分端先比對程式固定的整份 `replay.json` SHA-256 `39a175f2554f937bb7cd6dd3aa7afdbb36f6d85054dd49698f77e79a5ecb0f75`，涵蓋四組輸出、逐場收據與 16 折取參紀錄。核對通過後才開啟同一 E3 重建與 E6 原凍結標註，並逐 tick 對回 #965 已核對的 480 個候選支持失聯。沒有新的模型呼叫、媒體處理或費用。身分 `UNCONFIRMED`，實體可通行性 `UNKNOWN`。

先按 [#965 重現](../operations/TRACKER_COVERAGE_CEILING_20261205.md#稽核與重現) 準備凍結依賴 `P` 和 baseline tick 稽核 `TICKS`。以下 `OUT` 為可寫目錄，其中的兩個輸出檔名須未使用。

```sh
set -eu
export PYTHONPATH=src
E="${AMIDST_ARTIFACTS:-$HOME/amidst/local/evidence}"
mkdir -p "$OUT"
python scripts/evaluation/tracker_conservative_display_969.py infer \
  --evidence "$E" --pins "$P" --replay "$OUT/replay.json"
python scripts/evaluation/tracker_conservative_display_969.py score \
  --evidence "$E" --replay "$OUT/replay.json" --baseline-ticks "$TICKS" \
  --out "$OUT/summary.json"
python -m pytest -o addopts='' -q -p no:cacheprovider \
  tests/evaluation/test_tracker_conservative_display_969.py \
  tests/evaluation/test_tracker_coverage_ceiling.py \
  tests/evaluation/test_tracker_stage0.py tests/evaluation/test_tracker_n3_reid.py
git diff --check
```
