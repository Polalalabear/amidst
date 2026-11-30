# E8b 視覺輪巡：OpenAI 與 Qwen-VL 對照的執行與重現（#834，2026-11-29）

> **2026-11-30 本機狀態（D448）**：本文 §1、§4、§5 列的 `local/evidence/e8b-pack-20261129/`、`e8b-oai-20261129/`、`e8b-qwen-20261129/` 已永久刪除（[刪除紀錄](../index/LOCAL_DELETION_RECORD_20261130.md) §3.5），這些路徑與雜湊只剩來源標示，本機無法再核對原檔；§3 對 r1 輸出的重評指令在本機跑不了：要先取回原始執行輸出並核對 §4、§5 的雜湊（Qwen 組由 notebook 寫到使用者的 Google Drive，現在是否還在 `UNKNOWN`；OAI 組在 Mac 執行，其他副本 `UNKNOWN`），沒有可取回的副本時才另做新執行。而且評分還要 `mac_index.json` 指向的 E3-C1、E3-C2 原 GT，那兩個原檔也已刪除（改用重建檔 `local/evidence/e3-gt-rebuilt-20261130/`（`MANIFEST.json` SHA-256 `95ae62491f105a29e3f0858e6a06c1d32df1b673a4b23121f92fb3309b7db70e`） 沒有驗證）。仍在的是：輸入包資料夾 `local/evidence/e8-vega-pack-20261129/pack/`（§1 的 Colab zip 可用 `make_pack_zip` 重建，本次沒有重建驗證）、OAI 帳本副本 `local/evidence/api-usage/archived-ledgers/e8b-oai-20261129/r1/ledger/usage.jsonl`（SHA-256 `693b2810366cb84d1ef4c7008940cbc9c62a059fcd678c7726a205fb5aaf4004`），以及 repo 裡的 `report/data/e8_vega_results.json`。§1 提到的 `~/Downloads/` 副本現況 `UNKNOWN`。

預先登記在 [#834](https://github.com/Polalalabear/amidst/issues/834) 本文（§1–§7），跑資料前寫好、之後不改。設定沿用 E8 Vega r2（[重現文件](E8_VEGA_REPRO_20261129.md)、[定案文件](E8_VEGA_VISUAL_PATROL_DECISION_20261129.md)），只換看圖模型。身分一律 `UNCONFIRMED`。

## 程式

| 檔 | 用途 |
| --- | --- |
| `src/amidst/evaluation/e8b_vispatrol.py` | 推論端（不讀 GT）。`ask` 轉接器：`openai_ask`（經 `ApiGuard.run`，caller `e8b_vispatrol`）、`qwen_ask`（`build_qwen_vl_inference_fn(...).raw`）、`mock_ask`。題目＝`build_request` 的 `instructions` 原文＋選項逐行 `- <鍵>: <說明>`，加一段 system 提示要求回 `{"choice", "confidence"}`。`first10_check`（§6）。ApiGuard 拒絕（`GuardDenied`）和 CUDA OOM（`ReaderOOM`）會停下整個流程，不會記成 ERROR。 |
| `scripts/evaluation/e8b_vispatrol_run.py` | Mac 上的 OAI 組：`--dry-run`（離線估費，不連網、不讀金鑰）、`--smoke`（mock）、`--execute`（正式組，一次）。重用 `e8_vega.quality_replay`，輸出結構和 Vega notebook 相同。 |
| `notebooks/e8b_qwen_patrol.ipynb` | Colab 上的 QWEN7B 組（由 `e8_vega_patrol.ipynb` 改，釘選 commit `d0ae8a188c383b7b6599fca7de6932149911cf25`）。 |
| `src/amidst/evaluation/e8b_vispatrol_score.py`、`scripts/evaluation/e8b_vispatrol_score.py` | Mac 評分端：先跑不改的 `e8_vega_score_run.score`（釘選 `e3_scoring` `acacce39…`），再算 P1（Poisson-binomial 單尾精確檢定、Holm m=2）、位置綁定與判定（§5）。 |
| `tests/evaluation/test_e8b_vispatrol.py` | 轉接器解析、選項 ID 對應、請求不含 GT、guard 停止、OOM 停止、前 10 次檢查、P1 判定。 |

## 1. 使用者：在 Colab 跑 QWEN7B 組

LOCAL 包：`local/evidence/e8b-pack-20261129/e8b-qwen-colab-pack.zip`（218,104,376 bytes，SHA-256 `845ab62fa2bb905eab7f417521178d711679a08fc91272a8cbfd840229f7375a`，內含 MANIFEST SHA-256 `fa87372c950d1cb9a45b49abea15bf4a98dbd4f4df7a376ac5cd49bf3df6503f`），另有一份在 `~/Downloads/`。它就是 Vega r1／r2 的同一個包，逐位元相同（zip SHA 也和 `e8-vega-pack.zip` 相同），只是檔名不同。可由 `make_pack_zip(local/evidence/e8-vega-pack-20261129/pack, …)` 重建。

1. 把 `~/Downloads/e8b-qwen-colab-pack.zip` 和 `~/Downloads/e8b-qwen-colab-pack.zip.sha256` 上傳到 Google Drive 的 `MyDrive/amidst/`（和 Vega 的包放同一層）。
2. 在 Colab 開啟 `notebooks/e8b_qwen_patrol.ipynb`：從 GitHub 分支 `claude/feat-e8b-vispatrol` 開，或上傳 `~/Downloads/e8b_qwen_patrol.ipynb`。版本 `2026-11-29-e8b-qwen7b-r1`。
3. `執行階段 → 變更執行階段類型`，選 **A100 GPU**（建議）；L4 也可以。L4 上 CUDA OOM 時 notebook 會停下，並在 Drive 的輸出資料夾留下 `OOM_ON_SMALLER_GPU.json`；這時改選 A100、**不改任何參數**，再 Run All，偏離會自動記進 `RUN_NOTES.json`。
4. **參數不用改**（`SMOKE_MODE = False`、`RUN_LABEL = "r1"`）。`執行階段 → 全部執行`（Run All）。
   - 第 2 格安裝和 E8 notebook 相同版本的 torch／transformers；若停在「重啟 runtime 後再 Run All」，照做一次。
   - 第 6 格做前 10 次檢查：選項或 ID 對應錯，或前 10 次有 8 次以上 ERROR／INVALID_ID，就停下並把那 10 筆存成 `FIRST_CHECK_FAILED.json`，這時把輸出回報給協調者，不要自己改。
   - 中途斷線就重開再 Run All，做完的段會從 Drive 續跑。
5. 跑完下載 `MyDrive/amidst/e8b-qwen-outputs/r1/e8b-qwen7b-run-<日期>-r1.zip`（和同名 `.sha256`）回 Mac，放到 `~/amidst/local/evidence/e8b-qwen-<日期>/`。第 6 格最後印的 `ORDER PROBE` 也一起回報。

預估：下載 Qwen 7B 權重約 16 GB（5–10 分鐘），每次呼叫約 0.5–2 s；品質 249 次、延遲 129 次、週期重播依實測週期而定（週期 2 s 約 65 次），合計約 20–60 分鐘。

## 2. Mac：OAI 組

```bash
python scripts/evaluation/e8b_vispatrol_run.py --dry-run --pack local/evidence/e8-vega-pack-20261129/pack --out local/evidence/e8b-oai-20261129/dry
```

```bash
python scripts/evaluation/e8b_vispatrol_run.py --execute --pack local/evidence/e8-vega-pack-20261129/pack --out local/evidence/e8b-oai-20261129/r1
```

`--execute` 需要 Mac 與環境變數 `OPENAI_API_KEY`（只在 guard 允許後讀取）。ApiGuard：總額＝`MAX_USD` 2.00、單次 0.01 USD／4,000 tokens、每分鐘 60 次、每日 400 次，帳本 `<out>/ledger/usage.jsonl`。dry-run 最壞估計超過 `MAX_USD` 或累計（48.22＋最壞）超過 90 就不開跑。

## 3. Mac：評分（兩組同一條指令）

```bash
python scripts/evaluation/e8b_vispatrol_score.py --model OAI --run local/evidence/e8b-oai-20261129/r1/e8b-openai-run-20261129-r1.zip --pack local/evidence/e8-vega-pack-20261129/pack --e8-pack local/evidence/e8-pack-20261128/pack --mac-index local/evidence/e8-pack-20261128/mac_index.json --out local/evidence/e8b-oai-20261129/score-r1 --other-p QWEN7B=none
```

QWEN 組把 `--model QWEN7B`、`--run` 換成下載回來的 zip，並用 `--other-p OAI=<OAI 的 p>` 讓 Holm 一起判定。輸出 `E8B_RESULTS.json`（P1、Holm、位置綁定、判定、P2、停止規則、次要指標、擴跑門檻）和評分器原本的 `E8_VEGA_RESULTS.json`。OAI 的延遲門檻是 §7 第 3 點的跨硬體估計（Vega r2 偵測端 p95 0.138 s＋OAI 呼叫 p95）；QWEN 用 notebook 同 GPU 的實測。

## 4. 結果（OAI r1，2026-11-29）

結果寫在 `report/data/e8_vega_results.json` 的 `e8b.groups.OAI`（Vega 既有數字不改）。LOCAL 證據：`local/evidence/e8b-oai-20261129/`（22 MB，可用 §2 指令重跑但會再花費）：

| 檔 | SHA-256 |
| --- | --- |
| `r1/e8b-openai-run-20261129-r1.zip` | `a5b34160f50121ec68bfc03a687286fa0254ec5e9f00158c8a9b544686eaa775` |
| `score-r1/E8B_RESULTS.json` | `b3330d9463faca59f0933adb33f0dbb1a74569152a6ac9229b724cf56b0e9fbb` |
| `r1/ledger/usage.jsonl`（249 列，全 OK） | `693b2810366cb84d1ef4c7008940cbc9c62a059fcd678c7726a205fb5aaf4004` |
| `dry/PRECHECK.json` | `e87c48d60a4c4ff14294698f81787123c1e65781562c7a8c1a7834437e9c8e46` |

- 判定：**可用於選人**（§5）。P1 102/119（亂猜期望 43.15、固定第一框 58、Vega r2 50），單尾 p = 4.9e-36 < Holm 第一步 0.025，不受 QWEN 結果影響。位置綁定不成立（選第一個選項 0.403、倒序新第一 0.185）；停止規則沒有觸發。
- P2：1 Hz 跟對 103/120（0.858）對同時點 B1 79/120（0.658）；錯鏡 8 s 對 27 s、失聯 2 s 對 11 s、盲區誤鎖 4 s 對 1 s。
- 錯誤：5 次 ERROR（3.9%）全是 `finish_reason=length`（推理加輸出用滿 300 token），依 §7 記為 ERROR、沿用上一個決定；INVALID_ID 0。
- 延遲：API p50 2.33 s、p95 5.09 s；跨硬體估計端到端 p95 5.23 s > 1 s，擴跑門檻 4 項只有 3 項成立，不提議 28 段。
- 花費：249 次，0.4495 USD（dry-run 最壞 0.777；`MAX_USD` 2.00）。累計約 48.22＋0.45＝48.67，低於 90。

## 5. 結果（QWEN7B r1，2026-11-29）

使用者在 Colab（NVIDIA L4、bf16）跑 `notebooks/e8b_qwen_patrol.ipynb`（釘選 `d0ae8a18`），前 10 次檢查 10/10 OK、沒有偏差、費用 0。評分指令同 §3：`--model QWEN7B --run local/evidence/e8b-qwen-20261129/e8b-qwen-outputs/r1/e8b-qwen7b-run-20261129-r1.zip --out local/evidence/e8b-qwen-20261129/score-r1 --other-p OAI=4.890803740214051e-36`。結果寫在 `e8b.groups.QWEN7B`，`e8b.groups.OAI.holm` 同步成兩組都已定案的 Holm。LOCAL 證據：`local/evidence/e8b-qwen-20261129/`（約 46 MB，重跑需要 Colab GPU）：

| 檔 | SHA-256 |
| --- | --- |
| `e8b-qwen-outputs-20261129T150647Z-1-001.zip`（Drive 下載的外層） | `500bb04f0ed4cd112dc974f6feda06a095d39cd82e1d41f3ccb859d6ea605daa` |
| `e8b-qwen-outputs/r1/e8b-qwen7b-run-20261129-r1.zip` | `6643a0ed9304a4404cd0aabc1b12e70530ed1fd7129b1af25914066b3825cb05` |
| `score-r1/E8B_RESULTS.json` | `34d096c6c9494c93319e54d7dbed06a43d96e5a15ca4c4478f8386c79e3bb372` |
| `score-r1/E8_VEGA_RESULTS.json` | `27cec35aad3bf936c6a14575ea6ed52d2f881d73640da1874e4cc90184638d94` |

- 判定：**不可用於選人**（§5）。P1 46/119（亂猜期望 43.15、固定第一框 58），單尾 p = 0.298 > Holm 第二步 0.05，命中也不高於 58。位置綁定不成立；停止規則沒有觸發。
- 倒序檢查（119 次）：選第一個選項 47/119（0.395）；倒序後維持同一人 84/119（0.706）、改選新第一 21/119（0.176）。OAI 對照：48/119（0.403）、104/119（0.874）、22/119（0.185）。
- P2：1 Hz 跟對 46/120（0.383）對同時點 B1 79/120（0.658）；錯鏡 69 s 對 27 s、錯人 5 s 對 3 s、失聯 0 s 對 11 s、盲區誤鎖 5 s 對 1 s。分段：E3-C1 0.475 對 0.407、E3-C2 0.125 對 1.000、E6-S03 0.619 對 0.714。
- 錯誤：ERROR、INVALID_ID 都是 0；2 人以上的回合信心中位數 0.90。
- 延遲（同 GPU 同程序實測，暖機 126 輪）：端到端 p50 2.14 s、p95 2.20 s（偵測端 p95 0.133 s）；1 Hz 下每輪都超時，候選週期 2.4 s 時不超時。擴跑門檻 4 項只有「失聯不多於 B1」成立，不提議 28 段。
