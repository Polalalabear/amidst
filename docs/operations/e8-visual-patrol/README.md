# E8 視覺輪巡

## Vega 定案與停止條件
原檔：docs/operations/E8_VEGA_VISUAL_PATROL_DECISION_20261129.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 按 1 Hz 跑 129 次連續判斷，E3-C1 60、E3-C2 40、E6-S03 29，共 129。人物裁圖放大到 64×128，拼圖寬 1280 px。載入預設 0.8B reader `nandakishorm/vega-U`，套件固定 `vegaml[vision]==0.20.1`。
2. r1 每輪題目 1,055–2,138 字元，靜默截在前 256 個 reader token；保守估計 129 輪的題目都在第 369 個 token 之後。r2 以前置題目（保守估計 157–159 token）及「超過 200 token 的請求直接拒送」補救；實際 tokenizer 數為 `UNKNOWN`。
3. 預定任一比例達門檻即 STOP。1 Hz 可運行的門檻是端到端 p95 ≤ 1 秒。

   - 2 個以上候選的輪中，選第一個選項的比例 ≥ 90%。
   - 倒序探針中改選新第一個選項的比例 ≥ 80%。
   - 2 個以上候選的輪中，棄答比例 ≥ 90%。

   | 項目 | 比例 | 門檻 | 是否觸發 |
   | --- | --- | --- | --- |
   | 選第一個選項 | 0/119 | 0.90 | 否 |
   | 倒序探針改選新的第一個 | 25/119 | 0.80 | 否 |
   | 棄答 | 119/119 | 0.90 | **是** |

   r1 的第一項和第三項均 1.000、無倒序探針；r2 端到端 p95 0.510 s（r1 為 0.656 s）。

## Vega 評分與版本
原檔：docs/operations/E8_VEGA_REPRO_20261129.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

4. r2 同時點 1 Hz 品質為 Vega 跟對 24/120，Baseline 79/120。Vega／Baseline 的錯鏡 84／27 s、失聯 0／11 s、誤報 5／1 s。Vega 沿用起始框的時間計入此重播結果。r2 是最終輪（`COMPLETE`、`STOP`）；LOCAL `local/evidence/e8-vega-20261129/score-r2/E8_VEGA_RESULTS.json` SHA-256 `524f7f42092cefc73091924f26948ade0058e83385e09dcb4c679a36f154405f`。

## E8b 模型對照與重評
原檔：docs/operations/E8B_VISPATROL_REPRO_20261129.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

5. OpenAI 102/119、Qwen-VL 46/119 為同三段、1 Hz 的離線評分。端到端 p95 分別為跨硬體估計 5.23 s、Colab L4 實測 2.20 s。
6. 各次評分與來源 SHA 在 [e8_vega_results.json](../../../report/data/e8_vega_results.json)（`r2`／`e8b`）。r2 評分入口為 `scripts/evaluation/e8_vega_score_run.py`；E8b 重評用 `scripts/evaluation/e8b_vispatrol_score.py --model <OAI|QWEN> --run <回傳 zip> --pack <e8-vega pack> --e8-pack <e8 pack> --mac-index <mac_index.json>`（產 P1、Holm 與 `E8B_RESULTS.json`）。D448 已刪原 E8b 執行及評分包；重評需先取回符合雜湊的來源和 GT，重建 GT 需另標來源。
