# #939｜OpenAI API vs Colab L4（Qwen2.5-VL-7B ＋ Vega-U）160 對同題看圖正面實測（2026-12-05）

> **硬體與基準**：Colab 端實測於 `NVIDIA L4, 23034 MiB, 580.82.07`（Python `3.13.16`）；四組模型皆讀**完全相同的 160 張合成裁切圖**（14 個有效家族分層抽樣，與 `#928` Proposal B 逐張一致；GT 嚴格僅在評分端使用，身分一律 `UNCONFIRMED`）。

## 結論（四句）

1. **延遲呈現清楚四級距**：Colab L4 `Vega-U` 0.8B 最快（p50 **0.11 s**）、Colab L4 `Qwen2.5-VL-7B` 次之（**1.22 s**）、OpenAI Proposal B (`low`, 1×) 第三（**2.05 s**）、OpenAI N5 (`high`, 2×) 最慢（**7.11 s**）。
2. **問題拆解為兩兩裁切後，開源看圖模型的「排序鑑別力（AUC）」大幅躍升**：在相同 160 張兩兩裁切圖上，`Qwen2.5-VL-7B` 達 **AUC T/A 0.8091、T/B 0.9364**（超越 OpenAI `detail=low` 的 0.7758 / 0.8523），連 0.8B `Vega-U` 的原始連續機率 `P(SAME)` 也達 **AUC T/A 0.8470、T/B 0.7815**（遠勝其在 E8 複雜多鏡拼圖中 100% ABSTAIN 的表現）。
3. **真正的關鍵差距在於「校準與決策閾值偏誤」**：OpenAI `gpt-6.1-terra` 開箱即校準良好（非目標高信誤判 **0.0%**、ECE 0.029–0.057）；相對地，兩款開源模型直接取類別輸出時嚴重偏往 `SAME`——非目標誤判 `SAME` 率分別高達 **47.5%（Qwen2.5-VL）** 與 **100.0%（Vega-U，160/160 全選 SAME）**。
4. **對下一代架構的實證啟示**：在未經校準前不可直接以開源模型的離散類別取代雲端仲裁；但因兩者在兩兩裁切題目上已具備 0.78–0.94 之連續機率 AUC，未來搭配本專案既有之**自監督校準（N5 `K` 集似然比轉換）**，即可望以 **0 USD、0.11–1.22 s 延遲**在邊緣 GPU 上實現低成本替代方案。

## 1. 160 對同題看圖正面對照表（全部讀取完全相同之 160 張合成裁切圖）

| 模型 | 執行環境 | 有效數 | 延遲 p50 / p95 (s) | 作答率 | 有作答準確率 (`accuracy_decided`) | 有效全題準確率 (`accuracy_all_valid`) | AUC (T vs A) | AUC (T vs B) | 非目標誤判 SAME 率 (`nonT_same_false_pos_rate`) | 每百對費用 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| OpenAI `gpt-6.1-terra` (N5 `high`, 2×) | OpenAI Cloud | 160/160 | 7.11 / 16.91 | 85.6% | 82.5% | 70.6% | **0.8625** | **0.9255** | — | USD 0.2479 |
| OpenAI `gpt-6.1-terra` (PropB `low`, 1×) | OpenAI Cloud | 160/160 | 2.05 / 3.30 | 58.1% | 82.8% | 48.1% | **0.7758** | **0.8523** | — | USD 0.0569 |
| `qwen2.5vl:7b-q4_K_M` (image, 1×) | Colab NVIDIA L4 | 158/160 | 1.22 / 1.26 | 99.4% | 80.9% | 80.4% | **0.8091** | **0.9364** | 47.5% | USD 0.00 |
| `vega-U` 0.8B (image, 1×) | Colab NVIDIA L4 | 160/160 | 0.11 / 0.12 | 100.0% | 75.0% | 75.0% | **0.8470** | **0.7815** | 100.0% | USD 0.00 |

### 指標分母定義（對應 `scripts/evaluation/score_propb_colab_160.py` `score_recs`）

- **`accuracy_all_valid`（有效全題準確率）**：分母為有效回傳筆數 `n_valid`（排除冷啟動 timeout，含 `CANNOT_TELL`／棄權且未決題不計答對）。`qwen2.5vl:7b-q4_K_M` 有 2 筆冷啟動 timeout（`E|E3-A1|115|1`、`E|E3-A1|120|2`），故分母為 **158**（127/158 = 80.38%；若以全部 160 題為分母則為 127/160 = 79.38%）；其餘三組分母皆為 **160**（Vega-U 120/160 = 75.00%，OpenAI N5 113/160 = 70.63%，OpenAI PropB 77/160 = 48.13%）。
- **`accuracy_decided`（有作答準確率）**：分母為有效回傳中給出明確 `SAME`／`DIFFERENT` 之題數 `decided`（排除 timeout 與 `CANNOT_TELL`／棄權）。`qwen2.5vl:7b-q4_K_M` 於 158 筆有效回傳中有 1 筆 `CANNOT_TELL`，故分母為 **157**（127/157 = 80.89%）；Vega-U 為 **160**（120/160 = 75.00%）；OpenAI N5 為 **137**（113/137 = 82.48%）；OpenAI PropB 為 **93**（77/93 = 82.80%）。
- **`nonT_same_false_pos_rate`（非目標誤判 `SAME` 率）**：分母為有效回傳中真值標籤非目標（`label != 'T'`）的題數 `non_t`。160 題共含 120 筆 `T` 與 40 筆非 `T`；Qwen 之 2 筆冷啟動 timeout 皆落於 `T`，故 Qwen 與 Vega 之有效非目標分母皆為 **40**（Qwen 19/40 = 47.5%，Vega 40/40 = 100.0%）。
- **`answer_rate`（作答率）**：分母為 `n_valid`（Qwen 157/158 = 99.4%；其餘三組分母皆為 160）。

## 2. 已提交至 GitHub 之 Colab 測試檔與輸出紀錄

- `report/tracker/data/propb-colab-160/colab_run_qwen_vega_160.ipynb`（Colab L4 一鍵實測 Notebook）
- `report/tracker/data/propb-colab-160/qwen25vl_answers.jsonl`（Qwen2.5-VL-7B 160 筆原始回答，158 VALID / 2 冷啟動 timeout）
- `report/tracker/data/propb-colab-160/vega_answers.jsonl`（Vega-U 160 筆原始回答與完整 `probs`）
- `report/tracker/data/propb-colab-160/hardware.json`、`summary.json`（SHA-256: `01d74af570c210a563a27292b2a69db6215a5ceac2991e043c1ac764ff4afeb0`）
