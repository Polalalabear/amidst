# 短暫換鏡確認的離線評估

九個短暫確認組中沒有一組同時滿足五個事前判準。OpenAI 校準＋DT τ=.2 的兩格確認加空檔快切保留相同 32 次重取得，換鏡窗內多切由 25 減為 19 次，相符換鏡由 8 增為 9 次。召回率由 76.57% 降至 73.91%，超過 2 個百分點的容忍幅。實驗及判準在評分前固定。 [#968](https://github.com/Polalalabear/amidst/issues/968)

## 方法

28 段、每組 7,058 格，合計 64 個 T5 事件，其中 32 個需換鏡、53 個是再現。Rule Baseline、OpenAI 校準 τ=.2、OpenAI 校準＋DT τ=.2 各自與自己的原輸出比較。OpenAI 沿用已通過 168 個逐段雜湊驗證的實答重播。先固定全部顯示列再讀 GT，模型新增請求 0 次、USD 0，身分保持 `UNCONFIRMED`。 [#966 的輸入及 T5 評分](TRACKER_Q5_SEED_AND_OPENAI_20261205.md)

- 首次顯示立即通行，已接受鏡頭上若有當格顯示也立即通行。若提出新鏡頭，兩格組需連續兩格提出同一新鏡頭，三格組需三格。當原輸出沒有顯示、時鐘中斷或新鏡頭改變時重計。等待期間關閉顯示，只有當格本身的框可以顯示。
- 空檔快切沿用兩格確認，但原輸出連續兩格沒有顯示後，本格提出的新鏡頭可以直接顯示。這裡的空檔是原追蹤輸出的狀態，與 GT 是否仍看得到人各自量測。確認位於輸出端，模型回覆及追蹤器狀態保留凍結值。實際切鏡命令待實機測試。
- 成功需同時達成五項。窗內多切嚴格減少、重取得及相符換鏡件數均不降、召回率最多降 2 個百分點、鎖定錯誤不增。召回率分母為 5,450 格，鎖定錯誤率為錯人、錯鏡或誤報除以 7,058 個有判定格。

## 結果

| 原輸出 | 顯示規則 | 到目的／32 | 相符換鏡／32 | 窗內多切 | 重取得／53 | 召回率 | 失聯秒 | 誤報秒 | 鎖定錯誤率 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 原輸出 | 21 | 11 | 6 | 24 | 75.34% | 138.4 | 117.2 | 17.53% |
| Baseline | 兩格 | 21 | 16 | 6 | 24 | 73.93% | 158.0 | 112.8 | 16.92% |
| Baseline | 三格 | 20 | 14 | 6 | 24 | 72.07% | 182.6 | 109.8 | 16.39% |
| Baseline | 兩格＋空檔快切 | 21 | 13 | 6 | 24 | 74.11% | 155.6 | 115.6 | 17.14% |
| OpenAI 校準 | 原輸出 | 26 | 8 | 19 | 34 | 76.06% | 161.2 | 79.8 | 12.72% |
| OpenAI 校準 | 兩格 | 26 | 12 | 17 | 33 | 73.12% | 203.2 | 67.8 | 11.16% |
| OpenAI 校準 | 三格 | 22 | 13 | 12 | 31 | 70.35% | 241.0 | 62.8 | 10.27% |
| OpenAI 校準 | 兩格＋空檔快切 | 26 | 8 | 16 | 33 | 73.41% | 197.2 | 75.6 | 11.92% |
| OpenAI 校準＋DT | 原輸出 | 26 | 8 | 25 | 32 | 76.57% | 161.2 | 65.0 | 11.28% |
| OpenAI 校準＋DT | 兩格 | 25 | 13 | 15 | 30 | 73.47% | 203.0 | 54.2 | 9.95% |
| OpenAI 校準＋DT | 三格 | 23 | 15 | 11 | 29 | 70.57% | 240.8 | 49.8 | 9.20% |
| OpenAI 校準＋DT | 兩格＋空檔快切 | 26 | 9 | 19 | 32 | 73.91% | 196.0 | 61.2 | 10.60% |

兩格＋空檔快切組在校準＋DT 同一批 53 個再現事件上，32 個命中及 21 個未命中逐事件維持一致，成功延遲中位數仍是 0.0 s。它少顯示 193 格，新增可見失聯 34.8 s。E3-C4 的第 306 格事件中，CAM_WIDE 的一格提議未通過確認，因此在第 310 格顯示 CAM_BRANCH 時，上一台顯示鏡頭是 CAM_W2，符合該事件的換鏡來源。此窗仍有三次顯示換鏡，因其中一次從漏切改判相符，窗內多切由 3 降為 2。

三格確認在兩個 OpenAI 組降多切最多，也各少了三次重取得。三個 Baseline 確認組皆未降低窗內六次多切。這個只處理顯示的規則能改變顯示轉換順序和錯鎖時數，也會隱藏本來已正確的畫面。因為各組沒有重新判人，觀察到的錯鎖減少應解讀為輸出顯示受到抑制。正式 D79、實機延遲、真人操作及產品控制流程均待各自驗證。

## 重現

沿用 [#966 的重現步驟](TRACKER_Q5_SEED_AND_OPENAI_20261205.md#重現與來源) 產出根目錄 `$D/openai-951-rows.json`。本次使用 LOCAL `local/evidence/tracker-t5-q5-events-20261205/openai-951-rows.json`，1 檔 12,874,514 B，SHA-256 `44c9c2dad7cf758781acb40ecaa174718cfe54d58e2670b7ef16c65abdaa1bb7`。28 段 Baseline、評分 GT、E8 時鐘及資料大小和雜湊沿用 [T5 原始清單](TRACKER_Q5_EVENT_AUDIT_20261205.md#複查)。

```sh
export PYTHONPATH=.:src:scripts/evaluation PYTHONDONTWRITEBYTECODE=1
python scripts/evaluation/tracker_q5_display_confirmation.py \
    --evidence "$AMIDST_ARTIFACTS" --openai-rows "$D/openai-951-rows.json" \
    > "$D/display_confirmation.json"
cmp "$D/display_confirmation.json" report/tracker/data/q5-events/display_confirmation.json
python -m pytest -o addopts='' -q -p no:cacheprovider \
    tests/evaluation/test_tracker_q5_events.py tests/evaluation/test_tracker_q5_seed_retry.py \
    tests/evaluation/test_tracker_q5_display_confirmation.py
git diff --check
```

Git [逐事件配對與門檻數據](../../report/tracker/data/q5-events/display_confirmation.json) 為 61,525 B，SHA-256 `4d60f283775dfc62f6accb4969c156023511c64338888352ffb825b8c061d632`。重取得與相符換鏡的延遲以各組成功事件計算，0.0 s 代表錨點當格。
