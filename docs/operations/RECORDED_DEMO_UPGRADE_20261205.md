# 預錄工作台 Demo 升級候選

[#960](https://github.com/Polalalabear/amidst/issues/960) 的獨立候選由兩個入口組成。既有工作台做查詢、B1 追蹤、換鏡與證據回查。研究重播用同一段合成錄影比較 B1 與研究組，並提供返回原工作台的連結。正式啟用沿用 [8785 pin](DEMO_8785_PIN.md) 的 gate、審查與核准流程。

| 入口 | 操作與來源 |
| --- | --- |
| `/workbench-v2/?run=r004-4actor-natural-walk-eightcam-20261114-b4-1&screen=case1` | B4-1-8CAM，規則 B1 預設。供 [#955](https://github.com/Polalalabear/amidst/issues/955) 的同條件人工計時。查詢「找紅衣的人 14:10:00 到 14:10:10」，選相同命中格，再走工作台追蹤及回看證據。計時記候選完整 commit、工作台 run ID、bootstrap 時鐘與來源 SHA。 |
| `/workbench-v2/research-replay.html` | E6-S03，來源時鐘 `live-E6-S03-5hz-v1`，5 Hz、150 個顯示格、8 個相機。用同步播放頭及顯示變化清單比對研究組與同資料的凍結 B1。切換組別保留來源時間，點紀錄可回到該格，並顯示來源影格、追蹤框、時鐘及 SHA。 |

研究對照使用 [N3-L #890](https://github.com/Polalalabear/amidst/pull/890) 的 N5 實答量測時序，及 [#951](https://github.com/Polalalabear/amidst/pull/951) `b740f506fb193aa53119eb19dd5daabb58f38652` 的低細節 `gpt-6.1-terra` 實答量測時序。#951 的兩組畫面使用已匯出的 `calibrated-tau0.2`、`calibrated-dt-tau0.2`。頁面標示實答資料屬於過去採集與離線閉迴路重播，當前瀏覽器不發起任何模型請求。所顯示的 `N1_JOINT` 是凍結列的追蹤器決策來源，維持身分 `UNCONFIRMED`。個別格只有在同一來源 JPEG 解碼完成後才一起更新圖像和框。沒有追蹤顯示與來源影格缺失各自標示。#940 的縮放時序與 #941 新 Qwen 另有研究紀錄。

## 啟動與複查

在候選 checkout 使用既有 owned Python 環境。`AMIDST_DEMO_HOME` 指到 `local/data/demo-owned-v1`，`ROOT_8CAM` 指到 `local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe`，`AMIDST_ARTIFACTS` 指到輸入共用的 `local/evidence`。候選 QA 以 loopback 隨機埠啟動，執行狀態隔離於候選 checkout 的 `local/evidence`。

```bash
env -u AMIDST_RECORDED_AGENT PYTHONPATH=src:scripts PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -B scripts/qa_demo_update.py --state-parent "$PWD/local/evidence/qa-state" \
  serve --port 0 --root-8cam "$ROOT_8CAM" --research-evidence "$AMIDST_ARTIFACTS"
```

省略 `--research-evidence` 可用同一程式啟動既有工作台，研究入口不顯示。研究有設定時，API 只接受已建立的工作台 session 及固定 E6 識別、tick 和臂名。來源只讀，逐格核對 JPEG SHA-256，瀏覽器接收所需的畫面與可顯示的追蹤欄位。GT、演算法候選排序、運行軌跡與模型回覆資料仍在其上游各自邊界內。若 #951 匯出不存在，候選顯示 N3-L 並列低延遲組未就緒，避免找代替時序。若已存在但來源雜湊不一致，候選會在啟動時回報錯誤。

```bash
AMIDST_DEMO_HOME="$AMIDST_DEMO_HOME" PYTHONPATH=.:src:scripts PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -B -m pytest -q tests/q1q5/test_demo_research_replay.py tests/q1q5/test_demo_track_boxes.py
node --test frontend/workbench-v2/research-replay.test.mjs frontend/workbench-v2/track-frames-d139.test.mjs
git diff --check
```

下列瀏覽器命令使用 [`demo_gate_playwright.mjs`](../../scripts/demo_gate_playwright.mjs) 的既有網路隔離包裝。`BASE_URL` 為候選列出的 `http://127.0.0.1:<隨機埠>/workbench-v2/`。`PLAYWRIGHT_MODULE` 是既有 Playwright Core 的 `index.mjs`，`QA` 為候選中新建的 LOCAL 收據路徑。

```bash
export PLAYWRIGHT_CORE_MODULE="$PWD/scripts/demo_gate_playwright.mjs"
export DEMO_GATE_PLAYWRIGHT="$PLAYWRIGHT_MODULE"
export DEMO_GATE_ALLOWED_ORIGINS="${BASE_URL%/workbench-v2/}"
export DEMO_GATE_PROTECTED_PORTS=8785,8791,8795,8796 HEADLESS=1
mkdir -p "$QA"
export DEMO_GATE_NETWORK_LOG="$QA/browser-network.log"
node tests/browser/ui-redesign/demo-research-replay.mjs "$BASE_URL" "$QA/research"
node tests/browser/ui-redesign/recorded-full-flow.mjs "$BASE_URL" "$QA/full-flow"
mkdir -p "$QA/query"
UI_QA_BASE_URL="$BASE_URL" UI_QA_OUTPUT="$QA/query" \
  node tests/browser/ui-redesign/recorded-query-followups.mjs
```

## 時間軸修正的獨立組合

[#919](https://github.com/Polalalabear/amidst/pull/919) 保持原 PR。候選另測 `63653c22d416ab96b8d1d230cd1d4d7d59a18ba4` 的 `ui-shell.mjs`、`ui-model.mjs` 與 `ui.css`。測試只替換該瀏覽器中的三個回應，產品候選分支和 #919 分支各自保持原狀。來源固定之後重跑以下命令，`OVERLAY` 是候選內用於來源程式副本的空目錄。

```bash
git fetch origin refs/pull/919/head
mkdir -p "$OVERLAY"
git archive HEAD frontend/workbench-v2 | tar -xf - -C "$OVERLAY"
for file in ui-shell.mjs ui-model.mjs ui.css track-frames-d139.test.mjs; do
  git show "63653c22d416ab96b8d1d230cd1d4d7d59a18ba4:frontend/workbench-v2/$file" \
    > "$OVERLAY/frontend/workbench-v2/$file"
done
node --test "$OVERLAY/frontend/workbench-v2/track-frames-d139.test.mjs"
node tests/browser/ui-redesign/demo-timeline-composition.mjs \
  "$BASE_URL" "$OVERLAY/frontend/workbench-v2" "$QA/timeline"
```

B4-1-8CAM 的來源時間 28.8 s 顯示 `CAM_R101_IN`、目標框和 `ON_CAMERA` 區段。紅線中心 976.516 CSS px 落在 `[975.531, 1014.844)`，其左緣與區段起點相差 0.016 CSS px。在 #919 合流後仍須以欲核准的精確 commit 重驗。整合前這項組合結果具自己的收據。#919 原回歸單元測試 6 通過。

## 驗收紀錄

- 候選瀏覽器的既有預錄流程 91 項通過，包含原 A4-1／B4-1、兩個 8CAM run 和 B-05。時間查詢與預錄回歸 24 項通過。研究重播 11 項通過，涵蓋 B1 預設、兩種實答來源標示、同格定位、RGB 與追蹤來源 SHA、返回產品 B1。
- Python 10、Node 7 項 focused tests 通過。本次 headless 候選啟動列出六個 run，8CAM `READY`，瀏覽器網路隔離記錄僅 `GUARD_ACTIVE`。模型新呼叫 0、0 USD。
- 同一精確提交的完整 pin gate、AC1–AC8 人工走查、#955 人工計時、正式服務切換與真實場域仍待後續核准或驗證。

### LOCAL 輸入與收據

| 路徑 | 檔數、bytes | SHA-256 與重現 |
| --- | ---: | --- |
| `local/evidence/e6-formal-20261127/E6-S03.replay1.wire.json` | 1、208,969 | `df18feb5dc334da5b88c20b6d048692b8a92abafe583d67d614cb67ac281bd42`。沿用 E6 原始凍結擷取。 |
| `local/evidence/e6-formal-20261127/pixels/E6-S03/` 的 0–149 格 | 1,200、5,924,580 | wire 逐檔釘選。以 [N6 的索引檢查](../evaluation/TRACKER_N6_N5_20261130.md) 在記憶體重算 RGB index `eb1c8ac5a5abb9169c41d120bcc179b20b8db4053da7dd1573bcb872d7316bfa`，與 E8 釘選相符。 |
| `local/evidence/e8-pack-20261128/pack/part2/b1_frozen/E6-S03.json` | 1、56,262 | `7abfb540672ff61c98fb63d0b95f829a3ff749584c3e0945e89be58333a61dfe`。沿用 E8 凍結 b-log。 |
| `local/evidence/tracker-n3-reid-20261201/arms/N3-L/E6-S03.rows.json` | 1、43,595 | `4ccbbf6e49587e46a9763d601d9196040729e37a362774ce3a029f4e783c5b84`。沿用 #890 的逐段產物，可用既有 N5 與 Re-ID 重播。 |
| `local/evidence/openai-full-950/E6-S03-replay-v1.json` | 1、274,831 | `f99b8c0075900afb7a319bf17dd00adbc819d14e5e5418b9dbabd0cbce545f04`。用 #951 的 `openai_full_950.py export` 和既有快取再生、與全量評分逐格雜湊核對。 |

瀏覽器收據位於 `local/evidence/demo-research-candidate-20261205/clone/local/evidence/`。以下各組可用同一程式、素材及上節命令重跑，截圖和時間會隨執行環境變動。

| 子目錄 | 檔數、bytes | 主收據 SHA-256 |
| --- | ---: | --- |
| `research-replay-final/` | 3、275,046 | `checks.json` `6e873bfa317f55a50dc7ea079e49e374d94e19311c9c3124f2d2034a7092aef9` |
| `timeline-919-final/` | 3、504,001 | `timeline.json` `67e02a5689cfd3cfe815bad5c7a8389086a68842baaa99e6483acde178114c90` |
| `recorded-query-followups/` | 7、1,416,226 | `browser-checks.json` `512ec9bd95c3177e6dc3c68c7b8197cdf5f32a834d0a09292349ad28486d794f` |
| `recorded-full-flow/` | 57、27,733,792 | `full-flow-receipt.json` `ac74eea059b363910b485edeeddb7f9e989631605b6a42d0951132fccc284387` |
