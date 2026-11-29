# LIVE A／B 操作與驗收交接（#574，D422）

在獨立 checkout 裝好 LIVE 相依套件。把下方 LOCAL 驗收輸入指給啟動器，選一個未使用的 loopback port。一般規則展示可用以下指令。`LOCAL` 為持有這批資產的 `local/` 目錄。Mac 可用 MPS，無 MPS 可指定 `--device cpu`。

```sh
npm ci --prefix frontend/live-mode
ASSETS="$LOCAL/data/live-assets-20261115"
CAMERAS="$ASSETS/cameras.catalog.json"
MODELS="$LOCAL/data/demo-owned-v1/models/rtdetr"
./start_live_mode.command --port 52774 --cameras "$CAMERAS" --assets "$ASSETS" --models "$MODELS"
```

- 同一個瀏覽器設定檔開兩個頁籤。A 使用 `http://127.0.0.1:52774/?role=operator&model=glb`，選 A4-1 或 B4-1、選角色、按「開始」。拖曳可轉動視角，WASD 隨視角移動。將 A 保持開著，回選單或開新局會重置 session。
- B 使用 `http://127.0.0.1:52774/?role=system`。選紅衣或藍衣，也可以輸入「追蹤藍衣的人」，按「開始追蹤」。有多位候選時，可從畫面框、地圖或清單選擇。用「改選目標」重新列候選，點選後繼續，完成後按「停止追蹤」。A 的角色與 B 的目標獨立。
- 要驗 ENTRY 補掃和待確認流程，以同一套離線輸入改從 `.venv/bin/python -B -m amidst.live_mode.server --port 52774 --device mps --cameras "$CAMERAS" --assets "$ASSETS" --models "$MODELS" --advisor off --relock fallback` 啟動。短距 gate 外的正確同色候選出現時，從 B 改選並確認。D273 adaptive ENTRY 仍有未呈現正確候選的情況，見 #589。一般啟動器採現行預設。

## A／B 紀錄

- A 的「下載 A 紀錄」匯出 `live-ab.a-log.v1`。每個 tick 含 capture 時鐘、各角色真實位置與可見鏡頭、停等與人群事件。這份紀錄只在 A 與 LOCAL 供事後評分。
- B 的下載匯出 `live-ab.b-log.v1`。每個 tick 有 capture／response／display 時鐘、候選和追蹤狀態、操作與 HUD 延遲。應從同一局下載兩份。評分器綁定 `session_id`、`tick` 與 capture 時間，缺證據的樣本列為 `UNKNOWN`。

```sh
.venv/bin/python -B scripts/live_ab_score.py --operator-json "$A_JSON" --system-json "$B_JSON" --out "$SCORE_JSON"
```

## 2026-11-29 無頭驗收

- 版本 `5e4c7a106d85ea72b4bcf20de8cb65bae63d791b` 含 #794、#798、#802。下載目錄修正前的整套無頭 Node 159 通過；Python 415 通過。A 選 B4-1／T、開始前後、轉視角、WASD、Esc 回選單、A 記錄下載和兩次錄製重播均驗證。A 的舊 grid／Esc 斷言按現行行為更新。B 以藍衣 RULES 句子、影像框／地圖／清單三種入口、改選／停止、下載與輪替驗收。B 測試重跑時下載移到一次性子目錄，避免讀取上一輪固定 session 的舊檔；在既有輸出目錄重跑 8/8 通過。
- 真 LIVE handler 搭配合成 JPEG 的 B 無頭驗收，藍衣先在 `left`、遺失後第 47 tick 於 `entry` 進 `NEEDS_CONFIRM`，由 B 的改選與候選按鈕接回，第 48 tick 顯示 `entry・跟蹤中`，再停止。下載記錄有 start、reselect、pick、stop，協定違規 0。#676 原事件原因 `UNKNOWN`。
- 另起獨立 LIVE port 以 B4-1／T 和本地 RT-DETR MPS 跑同一局，B 選藍衣後自動鎖定單一候選，回 TRACKING 後停止。A 11 ticks、B 10 ticks，協定違規與頁面錯誤皆 0。離線評分 `PARTIAL`，`MISPICK`，該段 7 ticks 為 `UNKNOWN`。10 筆評分器的 capture→B 延遲樣本含 2 筆缺 `t_display` 的 tick，p50／p95 為 1,240.8／1,507.3 ms，HUD 延遲同值。`/track/start`／`stop` 從瀏覽器操作到收到 HTTP headers 為 51.0／1,055.9 ms，各一次。輪詢對 `/infer` p95 的因果影響、C-7 逐步成本、人工阻擋腳本人物與正式環境表現未驗。沒有付費 LLM 呼叫，USD 0。
- 未驗：#574 §8.5 的偵測延遲 p50／p95 本次未回報。
- 未驗：#574 §8.6 的 B 紅衣雙候選→點選→追蹤→改選→停止流程本次未驗。真 RT-DETR 同局的操作紀錄只有 `start`、`stop`，由系統自動鎖定單一候選，沒有點選或改選。

## LOCAL 收據與重建

實際同局使用以下輸入。

| LOCAL 輸入 | 大小／檔數 | SHA-256 | 重建 |
| --- | ---: | --- | --- |
| `local/data/live-assets-20261115/cameras.catalog.json` | 12,793 bytes／1 | `3eba8572e5a3992b5786cb56ded79a47f00bfc2b6d0ae74878e8f4176b4b899f` | 取用 N6 封存 catalog |
| `local/data/live-assets-20261115/` | MANIFEST 列 38 檔、74,649,816 bytes | `d92aa7453f13903252b306b42249239168561766677a5180a85afcc4dbff7b29`（MANIFEST.json） | 按 [N6 素材記錄](N6_LIVE_ASSETS_20261115.md) 取用封存輸出，重建後需比對逐檔雜湊 |
| `local/data/demo-owned-v1/models/rtdetr/rtdetr_r18vd_dec3_6x_coco_from_paddle.pth` | 81,001,853 bytes／1 | `3ba8b5c909c9a1c4f21e96d0a7251ab1a485093955ca327d0061fef8d33c66f0` | 取用凍結權重 |
| `local/data/demo-owned-v1/models/rtdetr/source/rtdetr_pytorch/` | 219,251 bytes／71 檔 | `ba35714b59e1c995eb16b73098c34590237f9aa7f72e91e650e876affebab8c6` | 取用同一模型包的原始碼。依相對路徑順序對一般檔案產生 `<SHA-256>  <path>\n` 清單，再算清單 SHA-256，略過 `__pycache__` 與符號連結 |

`local/evidence/d422-live-ab-20261129/` 60 檔共 3,124,256 bytes，`SHA256SUMS` SHA-256 `57cfd899a3bda5954cd1890bd6c0fa073607c5b06d8af2cec35e5cee5c7c00e7`。`paired/score.json` SHA-256 `8d595a37aba5753dd11a59d58415b3ed2425f8ebf850421c96747204501fba2b`。重跑時 capture 時間與 session 會改變。原始 A／B 紀錄須保留以重算本次確切結果。

- A 選單／視角 `a-serial/{menu,before-drag,after-drag}.png`，B 候選 `b-serial/b-candidates.png`，藍衣待確認／接回 `blue/{blue-entry-confirm,blue-recovered}.png`，實際同局 `paired/{a-menu,a-running,b-live}.png`。
- 補充 harness `harness/` 放到 checkout 的 `local/evidence/d422-harness/`，`D422_AB_BLUE_OUT` 指向新輸出目錄。合成案例以 `PYTHONPATH=src:tests/live_mode .venv/bin/python -B -m pytest -q -p no:cacheprovider local/evidence/d422-harness/test_blue_b_574.py` 重跑。同局案例用上述 fallback 指令啟動後，跑 `node local/evidence/d422-harness/paired-ab.mjs "$BASE_URL" "$OUT"`，再執行離線評分器。
- 既有 A／B fixture 設 `HEADLESS=1 LIVE_AB_BROWSER=1 LIVE_BASE=http://127.0.0.1:0 AMIDST_LIVE_ASSETS=$ASSETS`，另設 `LIVE_AB_TEST_OUTPUT` 與 `LIVE_AB_B_OUTPUT` 後執行 `node --test --test-concurrency=1 frontend/live-mode/test/*.test.mjs`。Python 以 `PYTHONPATH=src .venv/bin/python -B -m pytest -q -o addopts= -p no:cacheprovider tests/live_mode tests/evaluation/test_live_ab_score.py tests/q1q5/test_nl_query_parse.py` 重跑。
