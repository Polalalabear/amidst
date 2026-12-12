# 起追重試與 OpenAI 實答的 Q5 事件評估

[#966](https://github.com/Polalalabear/amidst/issues/966) 使用同一批 28 段合成觀測和 64 個 T5 凍結事件。起追重試保留候選的來源時鐘、鏡頭與框，在選擇完成後才讀評分 GT。OpenAI 部分沿用 [#951](https://github.com/Polalalabear/amidst/pull/951) 已取得的 `gpt-6.1-terra` 實答和逐題回覆時間。這次新增模型請求 0 次、費用 USD 0，身分維持 `UNCONFIRMED`。

## 待選後再起追

Baseline 以紅色查詢人框和地面投影。每格只有一個同色候選群時自動選定，多個同色群時進入 `NEEDS_PICK` 並等待選框。凍結的 E6-S04／E6-S07 第一格分別有 2／4 群，後續無人選框，因此兩段全程沒有 `ACQUIRE`。N1、N3-L 及 #951 的六臂都沿用 Baseline `ACQUIRE`。N3-L 和 #951 的成對比對還需要 Baseline 起追後首個顯示框當參考。兩段的 243 個目標可見格中，239 格已有目標框且進入 N 觀測，因此有候選時仍須先辨別哪個同色群符合查詢。可見分母、逐格目標框及其他硬限制見 [#965](https://github.com/Polalalabear/amidst/issues/965)。

在 28 段上執行 [事先固定的重試規則](https://github.com/Polalalabear/amidst/issues/966)。規則只在當下的未起追 `NEEDS_PICK` 檢查紅色候選。沿用原 `Projector` 與 `group_candidates`，使用凍結偵測原始框、HSV 和分數，與獨立標定計算地面投影。零群、多群或時鐘中斷會清除候選序列，群代表的相鄰位移達 1.5 m 時從當格重計。只有連續三格各有一個紅群，且各相鄰群代表移動小於 1.5 m 時，才把當格代表位置交給 N1。既有 `ACQUIRE` 在該格優先。兩段以外的 26 段及兩段重試前的輸出保持逐格一致。

| 原無種子片段 | 首次重試選定 | 首個框經評分 | N1 τ=.5 正確追蹤時長 | N1 τ=.5 套用重試後全段失聯 |
| --- | --- | --- | ---: | ---: |
| E6-S04 | CAM_W1、tick 7（1.4 s） | 正確 | 9.0 s／25.6 s 可見 | 16.2 s |
| E6-S07 | CAM_EXT_CAR、tick 51（10.2 s） | 正確 | 3.0 s／23.0 s 可見 | 20.0 s |

| N1 重試相對同門檻原 N1 | 兩段跟對增量 | 兩段失聯減量 | 錯鏡增量 | 誤報增量 | 全 28 段召回率 | T5 三秒重取得 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| τ=.5，主組 | +12.0 s | 12.4 s | +0.4 s | +0.0 s | 42.20% → 43.30% | 16 → 17／53 |
| τ=.2，敏感度 | +19.0 s | 28.8 s | +9.8 s | +2.2 s | 58.61% → 60.35% | 26 → 27／53 |

兩段從沒有種子變成各有一個正確起追框。主組仍在兩段累計失聯 36.2 s，且全批召回率低於 Baseline 的 75.34%。E6-S10 原本在 tick 3（0.6 s）合法起追，前三格沒有可評的正確凍結框，重試未提早它。唯一紅群有可能是另一名紅衣或出現在目標盲區，兩段的結果只涵蓋本次合成資料。新參考框沒有與舊 E/K、N5、Re-ID 回覆共用，故新種子結果限於 N1。

## OpenAI 實答的換鏡與重新取得

以 #951 的實答與其回覆到達時間離線重播六臂，各 7,058 格。全部 168 個逐段 canonical 逐格 SHA-256 和各臂詢問計數均與 #951 原收據相同。事件用 [#958 的同一套評分](TRACKER_Q5_EVENT_AUDIT_20261205.md)，含 32 個需換鏡與 53 個再現事件，兩者可重疊。相符換鏡必須從事件來源集合切到目的集合，停留於目的鏡頭可單列為已在目的鏡頭。重新取得需要三秒內在允許鏡頭顯示正確目標。另記三秒內有到該鏡頭但沒有跟對，以及沒有在允許鏡頭顯示兩類。

| 固定組別 | 到正確鏡頭／32 | 相符換鏡／32 | 換鏡事件窗內多切 | 再現三秒內重取得／53 | 已選對鏡頭但未追蹤到目標 | 未在允許鏡頭顯示 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rule Baseline | 21 | 11 | 6 | 24 | 4 | 25 |
| OpenAI 裸接，τ=.2 | 25 | 8 | 16 | 34 | 2 | 17 |
| OpenAI 校準，τ=.2 | 26 | 8 | 19 | 34 | 2 | 17 |
| OpenAI 校準＋DT，τ=.2 | 26 | 8 | 25 | 32 | 2 | 19 |
| OpenAI 裸接，τ=.5 | 20 | 9 | 10 | 28 | 1 | 24 |
| OpenAI 校準，τ=.5 | 21 | 8 | 10 | 28 | 2 | 23 |
| OpenAI 校準＋DT，τ=.5 | 21 | 9 | 12 | 28 | 2 | 23 |

OpenAI 校準＋DT（τ=.2）對 Baseline，7 個事件僅 OpenAI 到對鏡頭，2 個僅 Baseline。14 個再現僅 OpenAI 跟回，6 個僅 Baseline 跟回。相符換鏡只在 1 個事件由 OpenAI 單獨命中，另有 4 個事件只有 Baseline 命中。換鏡窗內多切從 6 次增至 25 次，整段顯示換鏡從 120 次增至 264 次。該臂仍未重取得的 21 個再現中，19 個在三秒內未到允許鏡頭，2 個到了仍未跟對。OpenAI 校準 τ=.2 以 34／53 的重取得和 19 次多切，兩個數字都優於同門檻加 DT。此差異是同批事件的描述性結果。

本文的比較依合成片段和已量測回覆到達的離線重播。r004 A4-1／B4-1 D79 驗收、實機端到端延遲及真人操作仍待各自驗證。

## 重現與來源

在本 Draft PR 的 clone 中執行，使用既有專案 Python 環境並將 `AMIDST_ARTIFACTS` 指向 LOCAL evidence 根目錄。固定相依檔案可經 GitHub 取回。以下使用空的 LOCAL 工作目錄保存新產出。

```sh
set -eu
D="$(mktemp -d "$AMIDST_ARTIFACTS/tracker-q5-seed-repro.XXXXXX")"
G="$D/graph-root"
mkdir -p "$G/configs/q1q5/graphs/r004"
pin() {
    gh api -H 'Accept: application/vnd.github.raw+json' \
        "repos/Polalalabear/amidst/contents/$1?ref=$2" > "$3"
}
OAI=7451957da8e5d8ae8da768c223af41a3acff1718
pin scripts/evaluation/openai_full_950.py "$OAI" "$D/openai_full_950.py"
pin scripts/evaluation/tracker_propb_lowlat_vlm.py \
    7df2325f2e326f680029a749d1f53da625205f6f "$D/tracker_propb_lowlat_vlm.py"
pin scripts/evaluation/tracker_calibrated_open_vlm.py \
    629533e14ea02f96d82ddfad4094d6a725020808 "$D/tracker_calibrated_open_vlm.py"
for graph in camera_graph_v3 camera_graph_v3_1; do
    rel="configs/q1q5/graphs/r004/$graph.json"
    pin "$rel" "$OAI" "$G/$rel"
done
export PYTHONPATH=.:src:scripts/evaluation PYTHONDONTWRITEBYTECODE=1
python scripts/evaluation/tracker_q5_seed_retry.py replay-openai \
    --evidence "$AMIDST_ARTIFACTS" --graph-root "$G" --deps "$D" --openai-rows "$D/openai-951-rows.json"
python scripts/evaluation/tracker_q5_seed_retry.py score \
    --evidence "$AMIDST_ARTIFACTS" --graph-root "$G" --openai-rows "$D/openai-951-rows.json" \
    > "$D/seed_and_openai.json"
cmp "$D/seed_and_openai.json" report/tracker/data/q5-events/seed_and_openai.json
python -m pytest -o addopts='' -q -p no:cacheprovider \
    tests/evaluation/test_tracker_q5_events.py tests/evaluation/test_tracker_q5_seed_retry.py
git diff --check
```

兩部分共用的 60 個 E8 Part 2 檔案、時鐘、索引、評分 GT 和 F4 來源大小、雜湊及補建步驟見 [原 T5 來源清單](TRACKER_Q5_EVENT_AUDIT_20261205.md#複查)。N1 基準的 56 個逐段檔案位於 `local/evidence/tracker-n3-tau-20261201/arms/N1-tau0.5/` 和 `local/evidence/tracker-n3-tau-20261201/arms/N1-tau0.2/`，逐段 SHA-256 與重建來源沿用該清單的 tau report。採用的 #951 答案、E/K 題庫、N6 Re-ID 分數、原逐段 SHA 評分收據、v3.1 鏡頭圖見 [#951 固定清單](https://github.com/Polalalabear/amidst/blob/7451957da8e5d8ae8da768c223af41a3acff1718/report/tracker/data/openai-full-950/MANIFEST.md)。v3 圖 SHA-256 為 `9896be113bf6e2b5f2d9344f1227484674fda2c2bb983d32a70d8ffcc4adfc7e`。兩張歷史鏡頭圖可從上述固定提交取得。

| LOCAL 固定重播程式 | 大小 | SHA-256 |
| --- | ---: | --- |
| `local/evidence/tracker-t5-q5-events-20261205/openai-951-deps/openai_full_950.py` | 15,485 B | `9248e7290cf5f7d3e905c69627268f290135ed0ec50d3093b5f487e03e3eef6e` |
| 同目錄 `tracker_propb_lowlat_vlm.py` | 52,680 B | `d6247461da25383e5892757c0d5d2f8675e32995c2be2f6d6bcf1ea203b69ba7` |
| 同目錄 `tracker_calibrated_open_vlm.py` | 32,954 B | `15ca2ea83bc57687b90e7c6d7a0068f92b8694facdbc13dcefc95bc3d13bd2d6` |

LOCAL `local/evidence/tracker-t5-q5-events-20261205/openai-951-rows.json`（1 檔，12,874,514 B，SHA-256 `44c9c2dad7cf758781acb40ecaa174718cfe54d58e2670b7ef16c65abdaa1bb7`）由上述 `replay-openai` 重建。Git [逐事件結果](../../report/tracker/data/q5-events/seed_and_openai.json)（290,964 B，SHA-256 `9618964a3850bdc5ca9319b7e4e20607a7f7694eaef8246338124e28120a5aad`）含配對、換鏡、重取得和起追證據。
