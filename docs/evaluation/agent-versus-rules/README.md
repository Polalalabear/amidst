# Agent 與規則評估

## 事後切段診斷
原檔：docs/evaluation/DESIGN_QA_20261124.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 相對 Baseline，A2 多出 129.8 s 錯人，其中 124.1 s 在第一個盲區前。
2. 扣掉 7 段共用開頭的前 22 s 後，錯人秒差為 A2 +10.4 s［−37.4, 45.9］、AO +54.3 s［3.7, 99.1］。切法在看完結果後選定。
3. 重現後接回率為 Baseline 0.61、A2 0.91、AO 0.81。本節為尚未獨立複核的事後診斷，另有按己方定義的 [#717 獨立重算](#e6-舊-16-段的答案診斷)。 [原診斷](https://github.com/Polalalabear/amidst/issues/684#issuecomment-7133303522)

## F1 統一評分器重算
原檔：docs/evaluation/E3_SCORER_RECOMPUTE_20261122.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 主準則為中心落框或 IoU ≥ 0.3，另報純 IoU；定義在 [E3 預登](../E3_PREREGISTRATION_20261122.md) §4–5。
2. 舊評分器的「續顯」規則在偵測不到目標的 tick 也記 CORRECT（分子多算）：A4-1 226/233 → 220/233（6 tick）、B4-1 184/203 → 182/203（2 tick）；改用 GT 可見分母後的分母變動另計。
3. 新主準則下 A4-1／B4-1 規則召回率為 0.904／0.889，失聯為 4.8／4.6 s。
4. W1 的 422 格用純 IoU 評分時，看圖 F1 0.887、規則 0.518。
5. 以 `.venv/bin/python scripts/e3_recompute_frozen.py` 重算凍結輸入，無 API 呼叫。LOCAL `local/evidence/e3-scorer-20261122/recompute.json`（215,953 bytes），SHA-256 `3d3065927adcce921b62ca16fa63d753c405ffec494fd5416815e9f1a31087f0`。

## E5 數字來源
原檔：docs/evaluation/E5_NUMBERS_TABLE_20261124.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. AO 離線 K=3、AO-L 模擬即時 K=1，均為 16 段／68 個主決策點。
2. AO-L 召回率 0.248、失聯 510.6 s、錯人 110.2 s。
3. AO-L 對 Baseline 的召回率差 −0.5106；決策點 McNemar 不一致格 0／22，p 約 4.77×10⁻⁷。
4. 正文用 [E5 正式報告](../../operations/E5_REPORT_20261123.md)。LOCAL S1 `local/evidence/e5-20261123/report.json`（65,229 bytes），SHA-256 `f000830e7023e5e8beb3338d230386967e3e700b3e54c93dd38ff012812c1bee`；S4 `local/evidence/e5-aol-20261124/report.json`（81,901 bytes），SHA-256 `edf988df08ac48c421086fa1c37394b285a4c34335e2aa23c0091a0e5439f3ad`。逐段查 `per_case`，組合計查 `per_arm`，比較查 `comparisons`。

## E6 舊 16 段的答案診斷
原檔：docs/evaluation/E6_ANSWER_TABLE_20261124.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 舊 16 段可見分母 825.6 s，全段 1044.6 s。
2. 錯人秒含錯鏡。以下為舊劇本的獨立描述性重算。

| 組 | 錯人秒 s | 誤報 s | 可見時 LOST s | 召回率 |
|---|---:|---:|---:|---:|
| Baseline | 114.0000 | 109.4000 | 85.0000 | 0.758721 |
| A2 | 243.8000 | 167.6000 | 32.8000 | 0.664971 |
| AO | 243.0667 | 174.8667 | 44.6667 | 0.651486 |
| R-N 主要 UNCERTAIN | 133.2000 | 94.0000 | 186.0000 | 0.613372 |
| R-N 敏感度 NOT_VISIBLE | 79.0000 | 41.4000 | 389.4000 | 0.432655 |

3. AO 選框或自畫框有 **1036/1765** 落在目標上。在目標可見且上一刻顯示錯人時，**254/304** 次前後的錯誤標籤相同，其中 21 次前後都無法辨認錯誤人物身分。
4. R-N 提供規則決策加中性追蹤器的底座比較。UNCERTAIN 為主版本，NOT_VISIBLE 為清除無候選時狀態的敏感度版本。
5. LOCAL `local/evidence/cx-e6-717-20261124/` （39 檔／28,089,295 bytes）的 MANIFEST SHA-256 `c584905a14b9f1c9684d0068e0f8d068ce984a92113648377409a0b7eba4926f`。 該目錄在 D448 後核對時找不到（移除時間 `UNKNOWN`），重製需 D448 已刪除的 E3 原始輸入。

## E7 Colab 上傳與隔離
原檔：docs/evaluation/E7_COLAB_UPLOAD_PACK_SPEC_V1.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 已驗環境為 Python 3.13, L4，鎖 `torch==2.7.1`、`torchvision==0.22.1`、`transformers==4.53.3`、`huggingface_hub==0.33.4`、`safetensors==0.5.3`、`accelerate==1.8.1`。
2. 上傳單一 ZIP 和 SHA sidecar；先核對 ZIP，解壓再驗 `MANIFEST.sha256`。
3. 推論請求和評分答案表隔離。laya 的 per-tick 包為 5,223 筆文字請求，`image_paths` 為空。 [E7 分析](../E7_LAYA_ANALYSIS_20261128.md)
4. Colab 付費 API 次數為 0，GPU 運算另計。

   - **No paid API calls** in Colab; Colab Pro compute cost is user-borne and recorded in hardware provenance.

5. [Colab notebook](../../../notebooks/e7_colab_decider_eval.ipynb) 從 CELL 1 Run All；laya audited commit `246177e5…`。包的產製入口為 [build_e7_colab_pack.py](../../../scripts/evaluation/build_e7_colab_pack.py)，評分在本機隔離端。

## F4 獨立重算
原檔：docs/evaluation/F4_INDEPENDENT_RECOMPUTE_20261123.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 5 組與 73 個段×組列的 478 欄在顯示精度下均相同。
2. 依附整合的 H1／H2／H4 不成立；A3 是 9 段的探索性比較。
3. A1−Baseline 錯人 +145.133333 s［58.733333, 233.733333］；決策點 McNemar 8／16，p=0.151589632。
4. A2−Baseline 採純 IoU 準則仍多錯人 122.2 s；H4 有 102/111 點 A2 無排名。
5. 重算使用 #678 `b4e6a07f` 的 F4 第二版（SHA-256 `080d6c6e7319e0f5c6f9249ab3b454fe2e95fe1925cacb89b4214de762ef6dff`）及兩批凍結語料。LOCAL `local/evidence/cx-f4-recompute-20261123/MANIFEST.json` SHA-256 `e7ea7357aac3858b4904ffcf64c1750f74b78721eb8f90237c655c7fad5d57ac`。D448 後原語料與原 GT 缺失。 [評分入口](../../../scripts/verification/f4_independent_recompute.py) [兩批語料 manifest](../../operations/e3-corpus/README.md)

## 規則候選覆核的預錄與 LIVE 診斷
原檔：docs/evaluation/RULE_VS_LLM_RECORDED_AND_LIVE_20261120.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 34 個決策點中 32 個只有 0／1 個合格候選；其餘 2 個都是同一目標同時出現在重疊鏡頭。
2. 共 35 筆請求，其中 1 筆重複。
3. 按當時評分尺，A4-1／B4-1 失聯 2.6／4.2 s，無候選片段占 1.8／3.6 s；覆核最多可補 B4-1 的 0.4 s。
4. 單次呼叫 p50 約 4.3–5.5 s，適用於當時只覆核規則候選、不看圖的架構。
5. 修正 A4 的替身目標比對容差後，0/38 段變差；LIVE 實機結果見 [D422 A/B](../../operations/LIVE_AB_HANDOFF_20261118.md)。

## 預錄覆核重算收據
原檔：docs/evaluation/rule_vs_llm_20261120/recorded_stats.json（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. A4-1、B4-1 各 17 個決策點。
2. B4-1 雙候選發生在 24.8／25.0 s。
3. A4-1 37.4 s 有一筆重複請求。
4. 2026-11-20 重算 JSON，SHA-256 `6646e674c9f128d380404608848bb04ccd0638335c9fff6fecb276d9bb884a44`。 [原始統計](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/evaluation/rule_vs_llm_20261120/recorded_stats.json)

## 看圖離線先導
原檔：docs/evaluation/VISION_AGENT_RECORDED_20261120.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 合成預錄事件 n=2、K=3；按當時評分尺 A4／B4 離線失聯為 2.6→0.8／4.2→1.2 s。
2. 同文字、不給圖的對照無改善，120 答有 119–120 答「不在」。
3. 模擬即時下各組與規則相同。
4. 舊版大於 1 的召回率已更正。LOCAL `local/evidence/vision-agent-20261120/` 約 2.0 MB、27 檔，`SHA256SUMS` 的 SHA-256 為 `79f82d6f7e2b3e270e46d8ab9ebeb6ee9be19a2b418cd6bc816e18340ca4e38b`。

## W2 主動決策與快取
原檔：docs/evaluation/W2_ACTIVE_AGENT_20261120.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 統一評分後，B4-1 離線召回率 0.889→0.981，A4-1 0.904→0.960。 [重算](#f1-統一評分器重算)
2. 模擬即時無增益；模型 API p50／p95 約 4.3／6.2 s。
3. B4-1 top-3 有／無場景資訊為 37/40／9/40，差異來自第三名；有場景資訊的 top-2 為 8/40。
4. 前綴快取從 USD 0.0085 降至 0.0049／點，命中率 58%；觀察到的延遲差未達可靠程度。

## WP5 OpenAI 校準
原檔：docs/evaluation/WP5_OPENAI_CALIBRATION_20261115.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 39 筆含 token 用量，依當時價目 USD 0.1130；ApiGuard 帳本上界 USD 0.1465。
2. 補測 8 筆中，6 筆在非 SELECT 決策夾帶 `candidate_id`。
3. DP4 費用來自配置估計，實際呼叫及實測用量都是 0。
4. LOCAL 校準包已清理，歷史實測及 D233／D237 裁定見 [原紀錄](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/evaluation/WP5_OPENAI_CALIBRATION_20261115.md)。

## E6 12 段錄製
原檔：docs/evaluation/e6-occlusion-routes/E6_ROUTES_RECORDING_20261127.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 12 段各重播 3 次，同段邏輯雜湊一致。
2. 48 點為 43 VISIBLE、5 FULL_BLIND、0 TRUE_DEPARTURE，點間至少 15 tick。
3. 7 段在錄製前調整起點，下游以 `start_xy_recorded` 為準。
4. S11-DP3／DP4 歸為 FULL_BLIND；S12 加 1.0 s，錄製為 31.0 s、156 tick（D401）。
5. DC9 五類異常均 0，同色分層 6/6。
6. LOCAL `local/evidence/e6-formal-20261127/` 為 118 MB、14,901 檔；`MANIFEST.sha256` SHA-256 `e929713224851394bca1adaea0008eb0076169f9b8265528a79131c3eda44efc`。推論只收 wire 和 pixels（及相機標定），A-log／GT 僅供評分。
