# #928（Proposal B）低延遲雲端 VLM 實測與既有 Colab VLM 綜合對照（2026-12-05）

> 範圍與聲明：本實驗之付費呼叫**全數經由 `ApiGuard`**（`configs/agent_eval/wp5_price_table_v1.json`，帳本記於 LOCAL `local/evidence/tracker-propb-20261205/ledger/usage.jsonl`，`charged_calls=180`、`denied_calls=0`、`ledger_cost_usd=0.121145`，遠低於 90 USD 總上限；其中 160 筆為正式實測 `OK` 共 USD 0.091105，另 20 筆為初次以 `reasoning_effort=minimal`、`max_completion_tokens=256` 試跑前 10 對 `FIRST_CHECK` 各 2 次嘗試均回 `HTTP_400` 中止之 `ERROR` 預估記帳共 USD 0.030040）。抽樣嚴格不讀 GT，GT 僅於評分端使用；所有 N3-L 重播皆為同一批 28 段合成影像（E3 為重建 GT `gt_pinned_to_e8_r1: false`）之探索性評估，身分一律 `UNCONFIRMED`，不改動任何 SHA 鎖定腳本與 8785 demo。

## 結論（五句）

1. **延遲降 3.47 倍、成本降 77%**：將 `gpt-6.1-terra` 由 N5 原設定（`detail=high`、左右交換問兩次，單對 p50 **7.11 s**／p95 **16.91 s**、每百對 \$0.2479）改為 Proposal B 低延遲單次設定（`detail=low`、`reasoning_effort=low`、單次不交換），實測 160 對全數有效（valid rate **100%**），延遲降至 **p50 2.05 s／p95 3.30 s**，每百對成本降至 **\$0.0569**（160 對實測計費 **USD 0.091105**）；帳本計費總額 **USD 0.121145**（`charged_calls=180`），多出的 20 筆（USD 0.030040）來自初次以 `reasoning_effort=minimal` 試跑前 10 對 `FIRST_CHECK`（每對重試 1 次共 20 筆）皆回 `HTTP_400` 中止之 `ERROR` 預估記帳。
2. **速度換取較保守作答，但高信心零誤判**：在相同 160 對上，Proposal B 的有作答準確率維持 **82.80%**（與 N5 82.48% 相當）、ECE **0.0565**、非目標高信心誤判 **0.0%**，但因 `detail=low` 降低細節解析度，作答率由 85.62% 降至 58.13%，AUC(T vs A) 由 0.8625 降至 **0.7758**、AUC(T vs B) 由 0.9255 降至 **0.8523**。
3. **帶回 N3-L 閉迴路驗證 `#906` 預測（須注意 160／1,403 對為實答、其餘為舊答縮放）**：28 段 N3-L 重播共 1,403 對中，**僅 160 對（11.4%）**採用 PropB 實測答案與延遲，**其餘 1,243 對（約 88.6%）沿用 N5 `detail=high` 舊答並僅套用 `0.2645×` 延遲縮放**（屬部分實答＋延遲縮放之混合重播，非全量 `detail=low` 重測）；在此設定下，到達延遲 p50 由 7.2 s 縮至 **2.2 s**、段內準時到達雲端答案由 867 筆增至 **994 筆**、重播開銷降 3 倍；在 `tau=0.2` 下達 **76.72% 召回率／145.2 s 錯誤**（較原 N3-L 降錯 **−13.4 s**、全面通過 C1–C5 `EFFECTIVE`），但在 `tau=0.5` 仍為 66.86%／94.0 s（`PARTIAL`），實證「只把延遲壓到 ~2 s 仍不足以在 `tau=0.5` 過 C3，須搭配降 `tau`、DT 軟先驗或回溯平滑」。
4. **跨 OpenAI API 與既有 Colab L4 本機 VLM 綜合對照**：Colab L4 上 `qwen2.5vl:7b`（1.44 s）與 `qwen3-vl:8b`（1.70 s）延遲已進入 <2 s，但 36 題看圖裁決準確率僅 58.3%／55.6%（對比 OpenAI `gpt-6.1-sol` 91.7% @ 2.93 s）；`Vega-U` 在多候選拼圖 100% 棄權、`Laya` 因無狀態純文字輸入退化至 49–54%；Mac M3 本機 `OSNet-AIN`（91–239 ms）最適合作為即時暫時證據。
5. **架構啟示**：單靠單一模型無法同時兼顧毫秒延遲與 0.9+ 鑑別力；「Mac 本機 OSNet（~0.1 s）填補即時空窗 ＋ 低延遲雲端 VLM（~2 s、\$0.06/百對）非同步仲裁 ＋ DT 軟先驗／固定延遲平滑」才是現階段最務實的邊雲混合路徑。

---

## 1. 同樣 160 對正面對照（N5 原設定 vs Proposal B 低延遲設定）

抽樣來源：`local/evidence/tracker-n5-cloud-20261201/r1/pairs.json`（set `E` 共 1,403 對），依 14 個有效家族（`E6-F04`/`E6-F07` 無種子）以固定 `seed=928` 分層抽取 160 對（不讀 GT）。

| 設定 | 呼叫數/對 | 有效率 | 單對延遲 p50 / p95 (s) | 作答率 | 有作答準確率 | AUC(T vs A) | AUC(T vs B) | ECE | 非 T 高信誤判 | 每百對費用 (USD) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N5 `gpt-6.1-terra` (`high`, 2× swap) | 2 | 100.0% | 7.11 / 16.91 | 85.62% | 82.48% | 0.8625 | 0.9255 | 0.0289 | 0.0% | \$0.2479 |
| N5 `gpt-6.1-terra` (`high`, order0 1×) | 1 | 100.0% | 5.92 / 13.45 | 84.38% | 84.44% | 0.8701 | 0.9032 | 0.0258 | 0.0% | \$0.1227 |
| **PropB `gpt-6.1-terra` (`low`, 1×)** | **1** | **100.0%** | **2.05 / 3.30** | **58.13%** | **82.80%** | **0.7758** | **0.8523** | **0.0565** | **0.0%** | **\$0.0569** |

> 計費對帳：上表 §1 係以正式完成的 160 對計費（`cost_usd_total = USD 0.091105`，每百對 \$0.0569）。帳本 `local/evidence/tracker-propb-20261205/ledger/usage.jsonl` 記為 `charged_calls=180`、`ledger_cost_usd=0.121145`，多出的 20 筆（USD 0.030040）來自初次以 `reasoning_effort=minimal`、`max_completion_tokens=256`（`config_fp=37d54c7cbc241ff8`）試跑前 10 對 `FIRST_CHECK` 時，每對重試 1 次（`attempts=2`，共 20 次呼叫）均回傳 `RuntimeError: HTTP_400` 並觸發 `FIRST_CHECK_LOW_VALID_RATE` 中止（記於 `FIRST_CHECK_FAILED.json`），`ApiGuard` 依單次預估上限 USD 0.001502 保守記帳（`outcome=ERROR`），故 20 × 0.001502 + 0.091105 = USD 0.121145。

---

## 2. N3-L 28 段閉迴路重播（實測延遲縮放 `0.2645×` ＋ 160 對實測 LR 替換）

> 重播組成揭露：28 段 N3-L 對應之 1,403 對快取項目中，僅 **160 對（11.4%）**以 PropB 實測答案（LR）與實測延遲替換（`substituted_pairs=160`）；**其餘 1,243 對（約 88.6%）沿用 N5 `detail=high` 舊答**，僅將單對延遲套用 `0.2645×` 縮放（`scaled_pairs=1243`，`median_propb_s / median_n5_pair_s = 2.0524 / 7.7609`）。因此下表反映的是「全量低延遲假設＋11.4% 實答」之混合重播，而非 1,403 對全量 `detail=low` 重測。

| 組別 | 到達延遲 p50 / p95 (s) | 段內到達答案數 | 召回率 | 錯人 s | 同色錯人 s | 誤報 s | 錯人＋誤報 s | 失聯 s | C1–C5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline 規則基準 | — | — | 75.34% | 130.2 | 44.8 | 117.2 | 247.4 | 138.4 | 基準 |
| N3-L 原版（`tau=0.5`） | 7.2 / 16.6 | 867 | 68.11% | 58.2 | 21.0 | 40.6 | 98.8 | 289.4 | PARTIAL |
| N3-L PropB（`tau=0.5`） | **2.2 / 4.6** | **994** | 66.86% | 53.2 | 18.8 | 40.8 | **94.0** | 308.0 | PARTIAL |
| N3-L 原版（`tau=0.2`） | 7.2 / 16.6 | 867 | 76.86% | 92.0 | 33.2 | 66.6 | 158.6 | 160.2 | EFFECTIVE |
| **N3-L PropB（`tau=0.2`）** | **2.2 / 4.6** | **994** | **76.72%** | **83.6** | **28.0** | **61.6** | **145.2** | 170.2 | **EFFECTIVE** |

---

## 3. OpenAI API vs 既有 Colab L4 本機 VLM vs Mac M3 Re-ID 跨模型總表

> 注意：下列模型來自不同任務子集（兩兩比對 160/1,403 對、LIVE 36 題裁決、E8 3 段巡檢、E7 16 段無狀態快照），不可將不同任務之百分比直接相減，應就「延遲級距 × 品質層級 × 部署成本」綜合判讀。

| 類別 | 模型 | 硬體 | 測試任務 | 有效率 | 延遲 p50 (s) | 主要品質表現 | 費用 / 百次 (USD) |
| --- | --- | --- | --- | ---: | ---: | --- | ---: |
| OpenAI API | `gpt-6.1-terra` (N5 `high`, 2×) | OpenAI Cloud | 兩兩比對 (160 / 1,403 對) | 100.0% | 7.11 | AUC T/A 0.863 (全體 0.919), T/B 0.926 (0.938), ECE 0.029 | \$0.1239 (\$0.2479/百對) |
| OpenAI API | `gpt-6.1-terra` (PropB `low`, 1×) | OpenAI Cloud | 兩兩比對 (160 對) | 100.0% | **2.05** | AUC T/A 0.776, T/B 0.852, ECE 0.057, 有答準確 82.8% | **\$0.0569** |
| OpenAI API | `gpt-6.1-sol` (image) | OpenAI Cloud | 36 題看圖裁決 | 100.0% | 2.93 | Acc **91.7%** (33/36; chance 31.7%) | \$0.226 |
| OpenAI API | `gpt-6-astra` (image) | OpenAI Cloud | 36 題看圖裁決 | 100.0% | 2.95 | Acc **91.7%** (33/36) | \$1.107 |
| Colab L4 VLM | `qwen2.5vl:7b-q4_K_M` | Colab NVIDIA L4 | 36 題看圖裁決 | 100.0% | 1.44 | Acc 58.3% (21/36) | \$0.00 |
| Colab L4 VLM | `qwen3-vl:8b-instruct-q4_K_M` | Colab NVIDIA L4 | 36 題看圖裁決 | 100.0% | 1.70 | Acc 55.6% (20/36) | \$0.00 |
| Colab L4 VLM | `llama3.2-vision:11b-q4_K_M` | Colab NVIDIA L4 | 36 題看圖裁決 | 0.0% | — | 36/36 ERROR（無法穩定載入 GPU） | \$0.00 |
| Colab L4 VLM | `Vega-U` (E8-VEGA r2) | Colab NVIDIA L4 | 3 段視覺巡檢 (129 呼叫) | 3.9% | 0.34 | Follow 20.0% vs Baseline 65.8%；≥2 候選 100% ABSTAIN | \$0.00 |
| Colab L4 VLM | `Laya` (E7 text/typed) | Colab NVIDIA L4 | E3 16 段無狀態快照 (無圖) | 100.0% | 0.04 | Follow 49.3% / 54.1% vs Baseline 75.9%；72%/65% 首選項偏誤 | \$0.00 |
| Mac M3 Re-ID | `OSNet-AIN` ONNX (PR #916) | Apple M3 CPU | 28 段本機裁切 Re-ID | 100.0% | **0.091** (3 候選 0.239) | AUC T/A 0.625, T/B 0.743；作 N3-L 即時暫時證據有效 | \$0.00 |

---

## 4. 產物與雜湊

- `report/tracker/data/propb-lowlat-vlm/summary.json`（完整數據與 16 家族 bootstrap 區間）
- `report/tracker/data/propb-lowlat-vlm/MANIFEST.md`（完整產物與 LOCAL 輸入 SHA-256 清單）
- LOCAL 帳本：`local/evidence/tracker-propb-20261205/ledger/usage.jsonl`（SHA-256 `09dd701bc34eda8fd1191a28d733f049170168116d34e3faa0cb4afccf5d3f20`，計費 180 筆、USD 0.121145）
- LOCAL 回答快取：`local/evidence/tracker-propb-20261205/answers.jsonl`（SHA-256 `3587ba4f29bb710201c69a2579a48d087a63d161282c96ac9a5f6374e896d222`，不可重產）
