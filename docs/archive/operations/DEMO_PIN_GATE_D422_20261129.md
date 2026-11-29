# D422 候選 pin 驗收（2026-11-29）

候選為遠端 `main` `5d712cc1fadb981d4878e1f2d322f1d1624d1c86`，包含 #786、#787、#790、#793 與 #785。從 scratch clone 啟動回放 gate `127.0.0.1:52143` 與正式規則工作台 `127.0.0.1:52179`。8785 的 pin `5727fc9a` 繼續服務。模型呼叫 0，USD 0。候選待 Claude 審查與使用者核准。

## Gate

- 使用原版 `tests/browser/ui-redesign/real-e2e.mjs`，SHA-256 `5090fc1ea249e2c4e4a66b424d859dd162b76833cdeafd7cefb379c55656120d`。900 px、1300 px 均為 363 checks、63 PNG、0 頁面或 API 錯誤。A4-1／B4-1 `single_view` 與 D147–D150 收據一致。
- `node --test frontend/workbench-v2/*.test.mjs` 618 通過。`node --test frontend/live-mode/test/*.test.mjs` 157 通過、2 跳過。下列 pytest 469 通過。相依 smoke 的 `models_executed`、`renders`、`source_mutations` 皆為 false。
- F3 36 檢查、0 失敗。H6 6 張圖、0 失敗。A4／B4 的 8CAM 各有八張來源時間 1.0 s 的 RGB。3D 由 replay harness 供應，A4／B4 各 8 個 HTTP 資源皆可用、畫布載入，B-05 隱藏樓層圖。正式候選啟動採 production I/O guard，3D 的正式 pin 目錄佈局未重建。
- D381 B 在 A4-1-8CAM／B4-1-8CAM／B-05 的 13／6／3 個採用答案皆有 exact request-SHA 收據。三組分別命中 45/54、46/56、3/3。19 筆無收據的決策全部以 `PROVIDER_UNAVAILABLE` 回到規則。原 probe 要求全請求有收據，前兩組仍保留這兩筆斷言失敗。三組手動改選保留 track ref 與播放頭。回放程序記錄 0 次模型呼叫、0 次 outbound 嘗試。

## AC1–AC8

| AC | 結果 | 候選證據 |
| --- | --- | --- |
| AC1 | 部分通過 | 正式服務的 QA wrapper 一行指令可啟動，8CAM `READY`。候選正式 bootstrap `recordings=[]`，工作台 recorded-session 模式未驗證。D381 另有 Agent transport 回放。 |
| AC2 | 部分通過 | A4-1 中文人物、車、紅衣人物查找回傳 2／1／3 筆。兩句絕對時鐘查詢使用正確 14:00 區間，結果分別為 2／3 筆。點縮圖開大圖，點結果／框直接設為追蹤目標未成立。Spotlight 重開後空白 preview 被拒絕，5 次 HTTP 422 `FORBIDDEN_INFERENCE_INPUT`，五次有文字的實際搜尋全成功。 |
| AC3 | 通過 | A4-1、B4-1、B-05 各驗三種顯示模式，9 組均有來自 `q_track_boxes` 且時間與鏡頭相符的偵測框。A4-1 目視確認框落在人物上，時間軸與畫面時鐘可見。 |
| AC4 | 通過 | 原版 gate 驗到 ON_CAMERA、GAP、LOST 播放與切鏡。另拍 A4-1 多畫面作用中目標框和 GAP 無框，盲區持續播放最後鏡頭並顯示暫時不在畫面中。 |
| AC5 | 部分通過 | 正式服務預設規則，Agent 開關停用。離線 gate 驗到 `AGENT_SEQUENTIAL` 及回到規則。真實 Qwen 逾時未執行。 |
| AC6 | 通過 | 三場景的 `?mode=review` 都顯示逐步審核側欄並可展開決策原值與證據。展示模式、`?present=0` 均無側欄。規則回應缺決策來源時顯示 `UNKNOWN`。 |
| AC7 | D419 通過；原條款部分未驗證 | B-05 同一 session 三次完整規則回應一致。與 replay gate 的 `single_view` 相同，參數文件只差 `agent_call_timeout_ms` 2,000→8,000 ms 和 `agent_total_budget_ms` 5,000→24,000 ms。B-05 `output_sha256` 規則 `fb2dc77e…`、回放 gate `b2b86626…`。#127 合成 kit 711 通過，候選 session 的 recorded replay 與同一 session 的整包 kit 未驗證。 |
| AC8 | 通過 | 原版 gate 驗到 GAP／LOST 仍播放最後來源、無觀測標示。補拍可見估計 `UNKNOWN`、身分未確認、部分搜尋涵蓋警語。 |

## 證據與重建

LOCAL `local/evidence/d422-main-gate-20261129/` 共 239 檔、68,199,605 bytes。`SHA256SUMS` SHA-256 `b88cd0b3d26546900fcee595d805cb0f7a9b68d52442ef43ec6c1a5bb0fbb670`。`RESULT.txt` SHA-256 `7cdb73d267ae6de88de154cd5e38bc351098f47b6a61b11f5eda926f99220978`。可用同 commit、相依與既有 D381 封存收據重建，截圖時機會影響 PNG 位元。

- 查找 `ac-browser/search-people-clock.png`，追蹤及目標框 `ac-browser/A4-1-demo-target-box.png`，多畫面 `ac-browser/A4-1-multi-target-box.png`，審核 `ac-browser/A4-1-review-sidebar.png`，跨場景補圖和瀏覽器收據同目錄。
- 規則 900／1300 px 收據見 `real-900/`、`real-1300/`。D419 見 `ac7-d419.json`。D381 見 `d381-summary.json`、`exact-replay/`。重跑腳本見證據內 `harness/`，衍生自 gate r5，刪除付費路徑、改候選 SHA 與輸出／state 路徑。

由候選 scratch clone 根目錄執行，`DEMO_HOME`、`ROOT_8CAM`、`OUT` 指向 LOCAL 套件、核准 safe bundle、證據根目錄。設定 checkout 自有 `.venv` 與 Playwright 相依。使用 `AMIDST_DEMO_HOME=$DEMO_HOME PYTHONPATH=src:scripts`。

```sh
.venv/bin/python -B scripts/qa_demo_update.py --state-parent "$PWD/local/evidence/state" dependency --smoke --root-8cam "$ROOT_8CAM"
.venv/bin/python -B scripts/qa_demo_update.py --state-parent "$PWD/local/evidence/state" serve --port 0 --root-8cam "$ROOT_8CAM"
.venv/bin/python -B -m pytest tests/q1q5/test_service_agent_track.py tests/q1q5/test_service_agent_q5.py tests/q1q5/test_demo_eightcam.py tests/q1q5/test_demo_estimate.py tests/q1q5/test_openai_gateway.py tests/q1q5/test_p1_workbench.py tests/q1q5/test_d147_acceptance.py tests/q1q5/test_cl_b16_recorded_agent.py tests/q1q5/test_demo_track_boxes.py tests/live_mode -o addopts= -q -p no:cacheprovider
.venv/bin/python -B scripts/check_q1q5_conformance.py --recorded tests/fixtures/q1q5_conformance/SYNTHETIC/valid --output "$OUT/conformance-synthetic.json"
# 在 checkout 的 local/evidence/d422-harness 放入證據中的 harness；建立鄰接 state 目錄。
# 啟動 server.py，保持 stdin 開啟；以輸出的 port 設定 REPLAY_BASE。
for height in 900 1300; do
  UI_QA_BASE_URL="$REPLAY_BASE" UI_QA_REQUIRE_8CAM=1 UI_QA_HEIGHT="$height" UI_QA_OUTPUT="$OUT/real-$height" node tests/browser/ui-redesign/real-e2e.mjs
done
node local/evidence/d422-harness/ac-browser.mjs "$RULE_BASE" "$OUT/ac-browser"
.venv/bin/python -B local/evidence/d422-harness/ac7.py "$RULE_BASE" "$OUT" "$DEMO_HOME"
```
