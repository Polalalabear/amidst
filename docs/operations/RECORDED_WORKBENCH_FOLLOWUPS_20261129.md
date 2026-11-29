# 預錄工作台重鎖、播放與自然語言查詢（2026-11-29）

適用 [#819](https://github.com/Polalalabear/amidst/issues/819)、[#820](https://github.com/Polalalabear/amidst/issues/820)、[#821](https://github.com/Polalalabear/amidst/issues/821)。基準為本機 pin `5727fc9a` 的既有回應及凍結索引。候選由 main `5f98a88d` 開發，在隔離埠使用同一份既有錄影資料重播。

## 實測

| 案例 | 基準與候選 |
| --- | --- |
| A4-1-8CAM 走廊 | 基準從 20.8 秒切室外西側並追到紅衣藍褲者，持續到 29.0 秒。候選在 20.8 秒維持追蹤中斷一格，21.0 秒沿用走廊門廳端本地軌跡。20.8–29.0 秒沒有採用室外西側，26.8–34.0 秒仍有缺口。 |
| B4-1-8CAM 101 教室 | 基準在 30.0 秒缺框後切到走廊。候選保留 28.8 秒進入 101，明示 30.0–30.2 秒缺口，30.2–30.4 秒接回同一條已連結本地軌跡。31 秒仍無人物框。32.2 秒的 0.358 框仍低於 0.4 連結分數。 |
| B-05、一般 A4-1／B4-1 | 完整錄影以正常 API 重播成功。B-05 的單畫面時間軸與 gate r5 相同。空白前段顯示尚未鎖定，首次鎖定另有跳轉按鈕。 |
| B4-1 中段紅衣 | 真 OpenAI 回覆人物、紅色與來源 20–35 秒。無頭工作台將紅色和 14:10:20–14:10:35 送到正常追蹤路徑。後端成功回傳區間結果，片段結束前仍可能丟失目標。 |
| B-05 範圍通知 | 輸入 13:00:00～13:00:10 顯示要求和錄影終點 13:00:08。使用者選擇可用區間後發出 8 秒搜尋。單一「下午一點」解析為起點 13:00，預設查一秒。 |

兩個 8CAM 的短缺口只參照該查詢視窗內已連結的同鏡軌跡，在 0.6 秒內回來才保留關聯。缺格仍顯示缺口。這項回放規則使用視窗內後續觀測，不作為即時預測。跨室內外時依已綁定鏡頭圖辨識戶外覆蓋區 `OUT_W`，使用腳點投影和 4 m 工程門檻檢查位移。缺校正或位移超限時保留未選候選。推論仍用原人物框、HSV 與來源資料，身份 `UNCONFIRMED`。全段逐人正確率與剩餘盲區的根因尚未標註。

## OpenAI 實測與啟動

候選 Demo 使用原有唯讀檔案佇列，由獨立 gateway 走 ApiGuard。只傳文字與允許詞彙。乾跑四次上界 USD 0.003614。實際四次有使用量，按帳本合計 **USD 0.0009552**。首輪三次回了 API 結果，其中紅衣查詢的模型回覆漏掉顏色。加入保留明示條件後，第 4 次從無頭瀏覽器重驗，回 `parser=API`、`["person","red"]`、來源 20–35 秒，解析 2467.82 ms，該次帳本 USD 0.0003057。完整瀏覽器實測 17 項通過，後續規則回歸 15 項通過。 [OpenAI GPT-4o mini](https://developers.openai.com/api/docs/models/gpt-4o-mini)

在候選 checkout 以 owned Python 建立其獨立 `.venv`，並指定既有 `AMIDST_DEMO_HOME`、`AMIDST_ROOT_8CAM`。用一份本地 Demo 設定將 `state_root` 指向隔離子目錄。可用下列入口重跑。 `OUT` 指向本次證據目錄，`CANDIDATE_CONFIG` 為隔離設定，`QUEUE` 是該 `state_root` 下的 `agent-gateway`。`BASE` 為伺服器印出的隔離網址。OpenAI key 只提供給 gateway。先以 ApiGuard 核對本次預算及乾跑上界，再啟用付費實測旗標。

```sh
env -u OPENAI_API_KEY AMIDST_RECORDED_NL_OPENAI=gpt-4o-mini PYTHONPATH=src \
  .venv/bin/python -B scripts/serve_demo_integration.py --port 0 \
  --config "$CANDIDATE_CONFIG" --root-8cam "$AMIDST_ROOT_8CAM"
```

```sh
AMIDST_API_ENABLED=1 AMIDST_API_MAX_USD_TOTAL=0.004 AMIDST_API_MAX_USD_PER_DAY=0.004 \
  AMIDST_API_MAX_USD_PER_CALL=0.001 AMIDST_API_MAX_CALLS_PER_DAY=4 AMIDST_API_MAX_TOKENS_PER_CALL=5256 \
  AMIDST_API_USAGE_DIR="$OUT/usage" .venv/bin/python -B scripts/openai_agent_gateway.py \
  --queue-dir "$QUEUE" --nl-model gpt-4o-mini
UI_QA_BASE_URL="$BASE" UI_QA_OUTPUT="$OUT" RECORDED_NL_VERIFY_API=1 \
  node tests/browser/ui-redesign/recorded-query-followups.mjs
```

規則回歸時省略 `RECORDED_NL_VERIFY_API`。LOCAL 收據屬單次執行，模型回覆、耗時與雜湊可變。以下為本次實測摘要引用的檔案。

| LOCAL 檔案 | bytes | SHA-256 |
| --- | ---: | --- |
| `local/evidence/recorded-workbench-20261129/dry-run.json` | 254 | `13f6e05e7cd8a302a14ef318bbf3e5f7d1affc01e2683004657913b490546e32` |
| `local/evidence/recorded-workbench-20261129/real-nl.json` | 4166 | `35e6c42c30c0262e72f6ccfdbf04d3b9e64ced2319c5dca2fa7a13b614935cdb` |
| `local/evidence/recorded-workbench-20261129/real-browser-parse.json` | 387 | `bc5990df22cc32f8ee94449688b614c82e3afa0b7715530b43c52ba192879b98` |
| `local/evidence/recorded-workbench-20261129/usage/usage.jsonl` | 832 | `02e4ff184d4109d9d60a6f88dc21c147cafd1d0f772fab9ae26727932c62a086` |
| `local/evidence/recorded-workbench-20261129/A4-1-8CAM.json` | 275770 | `5ed41ebfc5421b00db286e7467ee672e7a40f2159b990e9cda6ea30fc749871d` |
| `local/evidence/recorded-workbench-20261129/B4-1-8CAM.json` | 228471 | `eaa5e7871d6bfdeba0c7638e783a106466ad70a5ab5ecc8a7a8f82e2ea05f940` |

#817 是另一份候選，涉及相同的工作台及預錄路由。合併安排須核對共同檔案及驗收基底。本次未調整 8785 或 LIVE 服務。
