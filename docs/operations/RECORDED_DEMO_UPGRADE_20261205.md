# 預錄工作台 Demo 升級候選

正式 8785 依 [D522](https://github.com/Polalalabear/amidst/issues/93#issuecomment-7452835233)及 [#998](https://github.com/Polalalabear/amidst/issues/998)啟用固定組合，預設 Baseline，供查詢、追蹤、換鏡與證據回查。部署版本、啟動入口與正式收據見 [8785 pin](DEMO_8785_PIN.md#1-目前-pin)。以下是 [#960](https://github.com/Polalalabear/amidst/issues/960) 的獨立候選操作。研究重播用同一段合成錄影比較 Baseline 與研究組，並提供返回工作台的連結。

| 入口 | 操作與來源 |
| --- | --- |
| `/workbench-v2/?run=r004-4actor-natural-walk-eightcam-20261114-b4-1&screen=case1` | B4-1-8CAM，規則 Baseline 預設。供 [#955](https://github.com/Polalalabear/amidst/issues/955) 的同條件人工計時。計時使用 54808、固定候選 `f8381a10b29126a69732560097c23c294e2bd85b`。查詢「找紅衣的人 14:10:00 到 14:10:10」，選相同命中格，再走工作台追蹤及回看證據。計時記候選完整 commit、工作台 run ID、bootstrap 時鐘與來源 SHA。 |
| `/workbench-v2/research-replay.html` | E6-S03，來源時鐘 `live-E6-S03-5hz-v1`，5 Hz、150 個顯示格、8 個相機。用同步播放頭及顯示變化清單比對研究組與同資料的凍結 Baseline。切換組別保留來源時間，點紀錄可回到該格，並顯示來源影格、追蹤框、時鐘及 SHA。 |

研究對照使用 [N3-L #890](https://github.com/Polalalabear/amidst/pull/890) 的 N5 實答量測時序，及 [#951](https://github.com/Polalalabear/amidst/pull/951) `b740f506fb193aa53119eb19dd5daabb58f38652` 的低細節 `gpt-6.1-terra` 實答量測時序。#951 的兩組畫面使用已匯出的 `calibrated-tau0.2`、`calibrated-dt-tau0.2`。以 `b740f506` 重現整檔，因較新 `7451957d` 匯出的逐格結果一致，但檔頭的產生程式 SHA 改變，整檔雜湊不同。頁面標示實答資料屬於過去採集與離線閉迴路重播。所顯示的 `N1_JOINT` 是凍結列的追蹤器決策來源，維持身分 `UNCONFIRMED`。個別格只有在同一來源 JPEG 解碼完成後才一起更新圖像和框。顯示變化清單會記錄同鏡頭框的出現與消失。來源影格缺失另有狀態。#940 的縮放時序與 #941 新 Qwen 另有研究紀錄。

## A4／B4 修正的隔離驗收（#993）

這次歷史對照固定 A4-1-8CAM 與 B4-1-8CAM，完整時段查詢「人物」，不指定顏色或手選起點。正式基準為 `9031c2cc`。研究三的 E6-S03 凍結重播另有入口，Qwen 全量與 917 格研究診斷也不作為 B4 的答案。

- **A4 畫面。** 在 1280×900、1440×900 的瀏覽器，按相同時鐘檢查開頭 0–8 秒的 41 格。原標題兩行變一行會讓鏡頭上緣移動 40.59 CSS px。隔離候選將狀態留在一行、把操作提示放在可用鍵盤開啟的說明，鏡頭上緣位移 0 px。
- **A4 研究工具列。** 研究入口與查詢進度同時出現時，原候選在 1280 px 的畫面上緣會移動 7.69 CSS px。含研究入口的桌面工具列採 8 px 控件間距和 48 px 進度刻度，並至少保留 104 px 給來源選單。無頭 Chromium 在 1280、1360、1361、1440、1920 px 的同一 0.4 秒來源格，進度提示出現前後的工具列及畫面上緣位移均為 0 px。1280 px 在進度顯示時的來源選單為 114.1 px，可聚焦並改選 B4，仍停在追蹤頁。預設 Baseline 另驗 1280 和 1440 px。
- **B4 首次錯鎖。** 第 33 格（從 0 起算，6.6 秒）原版從 W1 改追 W2 的同色干擾者 A。6.4、6.6 秒目標框分數低於原有 0.4 連結門檻，同一時刻 W1 仍觀測到另一人，其地面投影與 W2 候選重疊。候選版在這種投影不支持原目標趕到、卻支持另一人的情況下暫緩接手，維持原門檻。
- **B4 第 33 秒。** 30.4 秒的 R101_IN → W2 是兩台鏡頭同時看見目標。32.6 秒原版用失聯經過時間擴大容許距離，把相距約 8.32 m 的 WIDE 干擾者 B 接進來。前一筆 W2 觀測不在通往轉角的出口區。候選版只有在前一筆足點符合該路線出口時才使用額外距離，擋下這次錯接，33.0 秒於 R101_IN 接回目標一格；33.2 秒後仍未持續跟上。
- **同段成績。** [逐項結果與輸入雜湊](../../report/data/recorded-b4-993/summary.json)比較正式版本 `9031c2cc` 與隔離候選 `a74ca415`。同一個 42 秒查詢共 210 格，跟對為 **61/197 → 62/197**（30.96% → 31.47%），錯人框為 **15.2 → 8.2 秒**（占全片 36.19% → 19.52%）。可見但無框 **13.2 → 20.0 秒**，其中顯示 `LOST` **1.2 → 8.8 秒**。原來 6.6 秒的錯人已擋下，候選版首個剩餘錯人在 **11.8 秒**（W1 的 A）。未達可見門檻時框到干擾者仍為 1.2 秒。
- **評分限制。** 先凍結產品輸出，再獨立讀 8×210 個固定 RGB。可見代理依劇本演員 T 的投影與服裝像素判定，197 格達門檻、13 格未達；後者不能直接解讀成物理盲區。顯示框依[逐框核對記錄](../../report/data/recorded-b4-993/b4-reviewed-boxes.json)對應影格 SHA、觀測 ID 和框座標，由代理依外觀與同格多鏡頭畫面複核，沒有獨立真人盲標。這是單一合成錄製上的結果，不能替代 E3／E6 研究或 #955 真人驗收。

重建產品預測時，分別以兩個乾淨 checkout 作為 `PRODUCT`，以含下列驗證工具的 checkout 作為 `TOOLS`。使用同一份已核准的八鏡頭 `ROOT_8CAM`，每組採獨立的新 `OUT` 目錄。第一步呼叫產品的查詢與追蹤流程，不啟動服務。第二步取該產品版本前端實際會顯示的鏡頭、追蹤狀態及框，輸出 `trace.json`。完成預測並凍結雜湊後再比對獨立的評分資料。這項回放不啟動模型，也不會寫入錄製包、正式 pin 或計時環境。

```bash
PYTHONDONTWRITEBYTECODE=1 python3 "$TOOLS/scripts/evaluation/recorded_replay/predict.py" "$PRODUCT" "$ROOT_8CAM" "$OUT" --label B4-1
node "$TOOLS/scripts/evaluation/recorded_replay/display.mjs" "$PRODUCT" "$OUT"
```

對原版與候選版各執行上面兩步後，以同一份來源和逐框核對記錄評分。`EVAL` 是本次工作專用的空目錄；`BEFORE`、`AFTER` 各指向一組已凍結的產品輸出。

```bash
mkdir -p "$EVAL"
python3 "$TOOLS/scripts/evaluation/recorded_replay/score.py" labels "$TOOLS" "$ROOT_8CAM" B4-1 "$EVAL/visibility.json"
python3 "$TOOLS/scripts/evaluation/recorded_replay/score.py" score "$EVAL/visibility.json" "$BEFORE/trace.json" "$AFTER/trace.json" \
  --records "$ROOT_8CAM/indexes/B4-1/detection_index.records.jsonl" \
  --reviewed "$TOOLS/report/data/recorded-b4-993/b4-reviewed-boxes.json" \
  --summary "$EVAL/summary.json" --out "$EVAL/score.json"
```

LOCAL 收據在 `$AMIDST_ARTIFACTS/a4-b4-20261206/coordination/`。兩份 trace、可見代理與完整逐格判定共 4 檔、2,358,428 bytes。依上述命令可重建，來源和 trace SHA-256 見同節 JSON，完整逐格判定檔 `final-score.json` 的 SHA-256 為 `b1f614b89533999d037ace619bbb24174ad14a18a15560be756142ab1352c597`。

## 啟動與複查

在候選 checkout 使用既有 owned Python 環境。`AMIDST_DEMO_HOME` 指到 `local/data/demo-owned-v1`，`ROOT_8CAM` 指到 `local/data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe`，`AMIDST_ARTIFACTS` 指到輸入共用的 `local/evidence`。候選 QA 以 loopback 隨機埠啟動，執行狀態隔離於候選 checkout 的 `local/evidence`。

```bash
env -u AMIDST_RECORDED_AGENT PYTHONPATH=src:scripts PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -B scripts/qa_demo_update.py --state-parent "$PWD/local/evidence/qa-state" \
  serve --port 0 --root-8cam "$ROOT_8CAM" --research-evidence "$AMIDST_ARTIFACTS"
```

正式入口與 QA 的 `serve` 共用參數解析。啟用研究重播時必須明列 `--root-8cam`，只給自動尋找的 `--auto-root-8cam` 會在啟動前退出。QA 另須指定非 8785 的連接埠，例如用 `--port 0` 讓系統分配。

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
A4_LAYOUT_EXPECT_RESEARCH=1 A4_LAYOUT_WIDTHS=1280,1360,1361,1440,1920 \
  node tests/browser/ui-redesign/a4-track-layout.mjs "$BASE_URL" "$QA/a4-toolbar"
node tests/browser/ui-redesign/recorded-full-flow.mjs "$BASE_URL" "$QA/full-flow"
mkdir -p "$QA/query"
UI_QA_BASE_URL="$BASE_URL" UI_QA_OUTPUT="$QA/query" \
  node tests/browser/ui-redesign/recorded-query-followups.mjs
```

若候選未帶研究旗標，用其獨立 loopback URL 執行同一支 A4 測試，並設 `A4_LAYOUT_EXPECT_RESEARCH=0`、`A4_LAYOUT_WIDTHS=1280,1440`。回歸比對追蹤前 41 格的幾何、同一來源格的進度前後位置及來源選單切換。結果只涵蓋上述桌面寬度。

## 正式啟用與回退

[D522](https://github.com/Polalalabear/amidst/issues/93#issuecomment-7452835233) 核准的正式 8785 已換至下節的固定組合。工作台及 bootstrap 各 HTTP 200，六個 run、8CAM `READY`，預設 `RULE_ONLY`。組合重建與精確 SHA 見[原冊流程](https://github.com/Polalalabear/amidst/blob/0510e13109e27b3accdb4e9f7cd0391a28e5a0b7/docs/engineering/REPOSITORY_AUDIT_20261205.md#工具列與時間軸組合驗收)，正式操作與冒煙見 [#998](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399)。 正式無頭 Red Baseline 21/21，8 次規則請求均為 HTTP 200。A4 在 1280、1440 px 的四個來源樣點位移 0 px；B4 在 1440、900 px 的時間軸點擊、拖曳、鍵盤操作及 28.8 秒的 `CAM_R101_IN` 第 144 格皆通過。研究入口依預設關閉，研究五寬測試沿用本節所連的隔離組合收據。

前次 [#991](https://github.com/Polalalabear/amidst/issues/991) 的 `9031c2cc` 正式啟動與 G1 皆通過。該版工作台和 bootstrap 回 HTTP 200，載入六個 run，8CAM `READY`，切鏡模式 `RULE_ONLY`。正式 Red Baseline 無頭瀏覽器另通過 21/21，其中 8 次規則請求均回 HTTP 200。該次啟動採 [pin §2.4 的預設命令](DEMO_8785_PIN.md#24-重啟與驗證)，研究頁及四臂回放的驗證屬 [#990](https://github.com/Polalalabear/amidst/issues/990#issuecomment-7441971393) 的隔離附加檢查。

擬換 pin 的同一個乾淨 commit 先在正式 checkout 外跑 [`demo_gate.py`](DEMO_8785_PIN.md#22-跑-gate)。預設 gate 不帶研究旗標，涵蓋產品 Baseline、六個 run 和 8CAM、既有 browser suites 及回放。在相同候選 SHA 另用上述 QA 命令明確帶 `--research-evidence`，確認 Baseline／研究頁 HTTP 200、bootstrap 的來源時鐘與臂名、15 項研究回歸及 `#919` 的時間軸檢查。對應的正式 gate `RESULT.txt` 和附加研究收據各自封存並記在評審紀錄，使用者核准時一起看。兩份 PR 有後續變更時，固定新來源頭並重建預定組合，在隔離 checkout 用同一精確 SHA 驗實際頁面及重新封存 gate。

正式驗收預設維持 Baseline。只有在使用者依 [pin 流程](DEMO_8785_PIN.md#23-核准並更新-amidst) 核准精確 commit 與下表來源、需要在該次啟用研究重播時，將核對過的 `ROOT_8CAM`、`AMIDST_ARTIFACTS` 傳給正式 launcher。研究重播的運行輸入是下表凍結的逐格結果與合成 RGB 檔案，沒有即時推論或新模型呼叫。

```bash
env -u AMIDST_ROOT -u AMIDST_RECORDED_AGENT -u AMIDST_DEMO_ALLOW_UNPINNED \
  AMIDST_DEMO_HOME="$AMIDST_DEMO_HOME" ./launchers/start_445_demo.command \
  --port 8785 --root-8cam "$ROOT_8CAM" --research-evidence "$AMIDST_ARTIFACTS"
```

旗標由 launcher 傳給 `serve_demo_integration.py`，原有 pin 檢查仍先執行。來源不符會拒絕該次啟用。使用同一個已核准的 commit 與原 launcher，省略 `--research-evidence` 便可回到 Baseline 預設。研究頁仍可用既有 N3-L 時，會明示低延遲 OpenAI 匯出未就緒。回退到舊 commit 依 [pin §2.3](DEMO_8785_PIN.md#23-核准並更新-amidst) 由使用者核准。

## 時間軸修正的獨立組合

本機組合提交 `db0daddc0e99482c8d85e30554bc7a1e74ad02df` 以 #963 固定提交 `fa1ba71b` 為單親，套入 #919 `9fe92c8d` 相對共同基準的完整差異。組合與驗收的來源由[固定 JSON](https://github.com/Polalalabear/amidst/blob/0510e13109e27b3accdb4e9f7cd0391a28e5a0b7/docs/engineering/data/demo_composition.json)記錄。請在正式 checkout 以外，使用具完整歷史和物件的副本取得兩份 PR 的固定 head 及共同基準，再按[原冊重建流程](https://github.com/Polalalabear/amidst/blob/0510e13109e27b3accdb4e9f7cd0391a28e5a0b7/docs/engineering/REPOSITORY_AUDIT_20261205.md#工具列與時間軸組合驗收)核對 Git tree 及精確組合 SHA。將已重建並核對的組合提交交給正式 checkout 快轉流程。

相同組合的標準 gate 24/24、附加驗證 18/18。A4 研究模式在 1280、1360、1361、1440、1920 px 的同格位移為 0 px。B4-1-8CAM 的 16 個時間軸測點皆命中原區段；1.1 秒仍為 GAP，28.8 秒對到 CAM_R101_IN 的第 144 格，列尾為 42 秒。這一組結果的來源與精確命令見[組合驗收收據](https://github.com/Polalalabear/amidst/issues/960#issuecomment-7452037396)。

### #990 的瀏覽器覆寫（歷史）

[#919](https://github.com/Polalalabear/amidst/pull/919) 的時間軸結果來自 [#990](https://github.com/Polalalabear/amidst/issues/990#issuecomment-7441971393) 的隔離瀏覽器組合。候選測試以 `63653c22d416ab96b8d1d230cd1d4d7d59a18ba4` 的 `ui-shell.mjs`、`ui-model.mjs` 與 `ui.css` 替換該瀏覽器的三個回應。正式 8785 採用已驗收提交本身的資源。來源固定之後重跑以下命令，`OVERLAY` 是候選內用於來源程式副本的空目錄。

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

B4-1-8CAM 的來源時間 28.8 s 顯示 `CAM_R101_IN`、目標框和 `ON_CAMERA` 區段。主圖及選取框共同對到第 144 格，收據含 `frame_ref`、`observation_id`、來源時鐘、索引與像素雜湊。紅線中心 976.516 CSS px 落在 `[975.531, 1014.844)`，其左緣與區段起點相差 0.016 CSS px。同一回應內，1.1 s 落在與可見區間相鄰的 `[1.0, 1.2)` GAP，畫面不顯示目標框。#909 原回報缺少精確查詢、track SHA 及時鐘，本次記錄獨立候選的來源對照。#919 原回歸單元測試 6 通過。

## 驗收紀錄

- D522 組合的隔離 24/24 與附加 18/18 見 [#960](https://github.com/Polalalabear/amidst/issues/960#issuecomment-7452037396)。正式 G1 與 Red Baseline 收據見 [#998](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399)及[現行 pin](DEMO_8785_PIN.md#1-目前-pin)。
- 候選瀏覽器的既有預錄流程 91 項通過，包含原 A4-1／B4-1、兩個 8CAM run 和 B-05。時間查詢與預錄回歸 24 項通過。研究重播 15 項通過，涵蓋 Baseline 預設、兩種實答來源標示、同格定位、RGB 與追蹤來源 SHA、返回產品 Baseline，以及 Baseline tick 72 和 115 在同一鏡頭顯示來源影像、保留無框狀態。
- Python 11、Node 7 項 focused tests 通過。本次 headless 候選啟動列出六個 run，8CAM `READY`，獨立研究瀏覽器網路隔離記錄僅 `GUARD_ACTIVE`。模型新呼叫 0、0 USD。
- 隔離 gate 與研究收據見 [#990](https://github.com/Polalalabear/amidst/issues/990#issuecomment-7441971393)。正式服務切換與 G1 收據見 [#991 G1 紀錄](https://github.com/Polalalabear/amidst/issues/991#issuecomment-7442244794)。AC1–AC8 人工走查與 [#955](https://github.com/Polalalabear/amidst/issues/955) 的固定合成錄影計時待驗。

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
| `research-replay-reviewed/` | 3、282,394 | `checks.json` `b921f650850804e1909c1dea687747545c280710837c83e6bfa764caca6bfc75` |
| `timeline-919-reviewed/` | 3、504,892 | `timeline.json` `6a66bf644d2f3f40d8ee39528e380b6d841532a502930e3e04019e88dcb62381` |
| `research-replay-final/` | 3、275,046 | `checks.json` `6e873bfa317f55a50dc7ea079e49e374d94e19311c9c3124f2d2034a7092aef9` |
| `timeline-919-final/` | 3、504,001 | `timeline.json` `67e02a5689cfd3cfe815bad5c7a8389086a68842baaa99e6483acde178114c90` |
| `recorded-query-followups/` | 7、1,416,226 | `browser-checks.json` `512ec9bd95c3177e6dc3c68c7b8197cdf5f32a834d0a09292349ad28486d794f` |
| `recorded-full-flow/` | 57、27,733,792 | `full-flow-receipt.json` `ac74eea059b363910b485edeeddb7f9e989631605b6a42d0951132fccc284387` |

### 切換錄製時的畫面來源（#980）

監控牆切換錄製時立即清掉舊畫格。新錄製可以在前一筆請求仍未完成時開始取幀。同名鏡頭只有本次錄製的圖片解碼完成才會標為 `READY`。晚到的取幀成功、取幀失敗、圖片解碼成功或解碼失敗均不得改變新牆的狀態、來源時間或播放計數。已取得的畫格在請求結束時釋放。Event Viewer 的預載結果只更新當時建立的快取項目，畫面圖片的回呼只更新同一個圖格。

用合成鏡頭 `CAM` 先請求錄製 A 的 100,000 µs，再切到錄製 B 的 250,000 µs。測試控制舊請求完成順序，檢查 B 先保留 `PENDING`、之後顯示 B 的圖片與 0.25 s 標籤，並核對舊圖片的物件 URL 僅釋放一次。Event Viewer 則重建同 URL、清空快取與替換同鏡頭圖格，檢查舊回呼無法提前換格、影響新狀態或拋出例外。

```sh
node --test frontend/workbench-v2/monitor-room-{view,model}.test.mjs \
  frontend/event-viewer/{app-cache,grid,viewer}.test.mjs
```

七項新增案例均已先重現再修正，含既有回歸共 44 項通過。含本修正的精確提交另於 [#990](https://github.com/Polalalabear/amidst/issues/990#issuecomment-7441971393) 跑正式 pin gate，再於 [#991](https://github.com/Polalalabear/amidst/issues/991) 冒煙驗證正式服務。

### Q2 封存回查缺少可播放來源（#960）

缺少可播放的來源時，Q2 仍須顯示封存決策和 `UNKNOWN` 提示，解除等待狀態，並通知畫面已就緒。這條路徑不得要求畫格、準備緩衝或預取。來源完整時仍須進入取幀流程。

執行 `node --test frontend/workbench-v2/q2-view-unbound.test.mjs` 核對兩條路徑。測試替身直接保存行內樣式文字，因此以提交後的 `cssText` 已清空驗證暫時隱藏已解除。若只清掉等待標記而保留隱藏樣式，缺來源案例應失敗。實際瀏覽器顯示仍依候選驗收。
