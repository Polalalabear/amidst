# Agent AI驅動之智慧監控數位孿生系統

**口試簡報 v19（暫定）** · [下載公開播放包](report/slides/Amidst-oral-v19.zip) · [閱讀 PDF](report/slides/amidst_oral_slides.pdf) · [使用、大綱與手動修改](docs/operations/ORAL_PRESENTATION.md)

[自己改簡報或交給其他助理](docs/operations/ORAL_HANDOFF.md) · 含可複製的交接指令、私人筆記備份和驗收清單。

[檔案目錄](docs/index/README.md) · [簡報資料夾](report/slides/README.md) · 手動修改請完整解壓後開啟 `editor.html`。

解壓後用 Chrome 開啟 `index.html`，按 Shift+P 開講者窗。共 52 頁（主線 21 頁、附錄與目錄 31 頁），公開版講稿欄留白。要改動請先看[使用與修改手冊](docs/operations/ORAL_PRESENTATION.md)。

**多攝影機監控畫面的調查輔助原型：用條件「查找」畫面，選定目標後跨鏡頭「追蹤」，目標離開所有鏡頭時標出推測路線；每個答案都能追溯到來源證據。**

[繁體中文](#繁體中文) | [English](#english)

> **狀態（2026-12-02）：** 研究原型，全部資料來自合成的受控場景（Blender 渲染與 LIVE WebGL 引擎），不是部署系統，也不是身分辨識或實體安全的驗收。
> 下方系統與研究概況的快照為 `main` @ `61fa735c`。[協調者交接](docs/agents/COORDINATOR_HANDOFF_20261206b.md) · [展示版本](docs/operations/DEMO_8785_PIN.md)。現行工作與版本請從[用途導覽](#用途導覽)查詢。

## 繁體中文

### 這個專案在做什麼

大樓裡的攝影機很多，調查人員常常要一支一支回看。本專案問的是：**在不確定的畫面裡，系統能多可靠地幫人找到目標？** 它把問題拆成五件事（Q1–Q5）：

| 代號 | 問題 | 系統的回答 |
| --- | --- | --- |
| **Q1** | 哪些鏡頭符合這個條件（時段、地點、人物特徵）？ | 符合條件的鏡頭與畫面，排成結果牆 |
| **Q2** | 這個人在影片裡的哪裡？ | 目標在各鏡頭出現的片段與框 |
| **Q3** | 使用者問句的意思是什麼？ | 把句子解析成查詢選項，使用者確認後才執行 |
| **Q4** | 這一格裡有沒有目標？ | 有／沒有／無法判斷，附證據 |
| **Q5** | 目標離開時，何時換鏡頭、換到哪一台？ | 切換決策與紀錄；全部鏡頭都看不到時，在俯視圖畫出盲區的推測路線 |

這是**合成場景上的研究原型**：畫面是 Blender 渲染或 WebGL 引擎產生的，沒有任何真實人物。系統是輔助，目的是讓使用者快速知道目標大概在哪，不追求精確。三條原則貫穿所有輸出：

- **身分一律 `UNCONFIRMED`：** 串起來的片段是「條件相符的候選」，不代表同一個人。
- **證據不足回 `UNKNOWN`：** 不用猜測補上。`OBSERVED`（看到）、`INFERRED`（推測）、`MISSING`、`UNKNOWN` 在資料層分開保存，不合併。
- **盲區路線是推測（`INFERRED`）：** 實體是否走得通是 `UNKNOWN`。

### 系統架構

資料流（細節見[產品規格 §2](docs/specs/Q1Q5_PRODUCT_SPEC.md)，程式在 `src/amidst/q1q5/`）：

```text
來源 RGB 畫面（渲染或 LIVE，綁定來源、時鐘與 hash）
        │  RT-DETR 物件偵測、人物上半身 HSV 顏色（detection_index.py、hsv_color.py）
        ▼
   偵測索引 ──▶ 兩層鏡頭圖與場景設定（graphs.py、scene_graphs.py）
        │
        ├─ 查找（Q1／Q2）：q1_search.py、core_query.py
        ├─ 追蹤與換鏡（Q4／Q5）：service_core_track.py、q5_controller.py、linker.py
        └─ 問句解析（Q3）：q3_parse.py、nl_query_parse.py
        ▼
   HTTP API（api.py）──▶ workbench-v2 前端（frontend/workbench-v2/）
```

- **規則模式是預設和退路；Agent 模式預設關（D340）。** Agent 模式可以看渲染畫面、從所有偵測中選人，回答「選這個框」「自己畫框」「仍在這台但被遮住」或「不在畫面，下一台看哪台」。每個請求都附場景上下文（區域連通、鏡頭圖、鏡頭位置／朝向／視角、由標定投影的涵蓋範圍），內容只來自已提交的設定與標定。模型逾時、格式錯誤或被拒絕時，退回規則答案。程式：`agent_service.py`、`scene_context.py`、`camera_projection.py`，介面見[產品規格 §4.3](docs/specs/Q1Q5_PRODUCT_SPEC.md)。
- **付費模型呼叫一律經 `ApiGuard`（`api_budget.py`）：** 預設關閉、預算 0 美元，伺服端明確開啟並設上限才會呼叫；被拒絕不會報錯，而是退回規則。
- **Ground Truth 隔離：** GT、渲染軌跡、可見性、深度圖不進推論、排序或重建；帶這些欄位的請求會被拒絕。這是架構守門（`scripts/check_architecture_guard.py`）與測試共同把關。
- 規則、資產與不確定性的完整規定見[開發規則](docs/specs/DEVELOPMENT_RULES.md)。

### 畫面

前端在 `frontend/workbench-v2/`（純靜態 ES 模組，由 `scripts/serve_demo_integration.py` 提供，預設埠 8785）：

| 頁面 | 檔案 | 內容 |
| --- | --- | --- |
| 工作台 | `index.html` | 封面（WebGL shader 背景）→ 選擇入口 → 三個前台畫面：**查找**（查詢窗、進度、結果牆、放大檢視）、**追蹤**（單畫面或多畫面播放、自動切鏡、俯視圖的盲區路線、追蹤紀錄）、**查看**（依事件同時看各鏡頭）。側欄可切換「規則（預設）／Agent」 |
| 後台 | `admin.html` | 概況、鏡頭播放、紀錄、設定 |
| Q5 雙模式比較 | `event-modes.html` | 規則與 Agent 的切換決策並排（工程檢視） |
| 長時間檢視 | `long-timeline.html` | 多鏡頭長時間線 |
| 核心畫面展示 | `core-screens-demo.html` | 以合成資料展示查找與追蹤畫面（`SYNTHETIC`） |

前台預設只顯示事件名稱與白話狀態，技術標籤收在 ⓘ；後台顯示全部欄位。舊的 `frontend/workbench/` 已下線（D268）。另有 `frontend/live-mode/`（即時模式，WebGL 引擎，獨立埠，預設 8791）、`frontend/event-viewer/`、`frontend/product/`；`frontend/phase2/` 只有型別與契約檔，不是 UI。

### 研究現況與結論

所有實驗皆在合成場景完成，數字只引用連結文件，不外推至真實影像或未見場景。早期 W／E 系列採預先登記門檻，近期同批 28 段重播（16 家族）則混有預先登記門檻與探索性分析。「不成立」指檢定未通過，「無法判斷」不等於沒有差異。

- **預設與退路**：系統與展示預設仍是規則基準 **B1**（Agent 模式預設關閉）。
- **研究轉向**：早期困難劇本中，看圖模型直接決策常在目標不在時誤選或選錯鏡頭，規則基準整體較穩，因此轉向「追蹤器為主、模型作證據」的離線合成比較。
- **時序與邊界**：近期離線重播僅納入實測或快取的模型回覆時間，尚未量測串流、擷取、排隊與介面的端到端延遲，真實部署的時序與表現仍屬未知；身分一律維持 `UNCONFIRMED`，實體可通行性維持 `UNKNOWN`。

| 系列 | 問題 | 重點結果 | 來源 |
| --- | --- | --- | --- |
| **W1／H5** | 逐格看圖能否勝過規則？ | 有條件成立：目標在畫面時較佳，不在時不比規則好 | [W1](docs/evaluation/W1_FRAME_EVAL_20261120.md)、[假設計畫 §0](docs/evaluation/AGENT_VS_RULE_HYPOTHESES_20261120.md) |
| **E3／E5** | 關鍵介入（E3）或全權決策（E5）在 16 段困難劇本能否更好？ | 均不成立（外觀相似或目標不在時易誤認；E5 的 H8c 無法判斷） | [E3 報告](docs/operations/F4_E3_REPORT_658.md)、[E5 報告](docs/operations/E5_REPORT_20261123.md) |
| **E6** | 去錨定並加歷史摘要後，12 段新劇本能否追上規則？ | P1 無法判斷、P2 不成立（仍未證實優於規則） | [E6 執行紀錄](docs/evaluation/E6_EXECUTION_RECORD_V1.md) |
| **E7／E8／E8b** | 本機小模型、視覺輪巡與雲端模型表現 | 本機小模型遜於規則（D416 決議 LIVE demo 只用規則）；雲端模型單次選人可用，閉迴路效益未驗證 | [E7](docs/evaluation/E7_LAYA_ANALYSIS_20261128.md)、[E8 r1](docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md)、[E8 設計](docs/evaluation/E8_DESIGN_V1.md) |
| **N 系列**（Line 2，#845） | 世界座標信念追蹤器加上模型證據的表現 | 同批合成場景的探索性比較，各組須依報告條件判讀 | [N 系列報告](report/tracker/README.md) |
| **OpenAI 全量實答**（#950） | 28 段 1,792/1,792 對實答與實測延遲下，校準＋數位孿生空間先驗（DT）相對 B1 如何？ | 預先登記 `tau=0.5`：跟對 **68.77% vs B1 75.34%**（−6.57 pp，95% CI [−22.67, −0.32]），盲區誤鎖 **14.37% vs 36.44%**（−22.08 pp，[−29.51, −6.56]），可見時失聯 +11.65 pp（[+6.30, +24.08]）。探索性 `tau=0.2`：跟對 **76.57%**（與 B1 差 +1.23 pp，95% CI [−12.10, +6.07]，區間涵蓋零），盲區誤鎖 20.21%（−16.23 pp，[−23.79, −3.30]） | [OpenAI 全量實答](docs/engineering/OPENAI_FULL_950.md) |
| **Agent × DT 2×2 消融**（#948） | 固定發問排程與實測 OpenAI（N5）回覆時序下，Agent 與 DT 的各自表現與交互作用？ | 同批 28 段探索比較：`tau=0.2` 下五項指標交互作用區間皆涵蓋零（有 Agent 加 DT 跟對 76.44% vs 無 DT 76.86%，條件異於 #929 動態重選發問的 79.69%）；`tau=0.5` 僅可見時失聯交互作用未跨零（−2.90 pp，95% CI [−6.03, −0.72]） | [Agent × DT 消融](docs/operations/TRACKER_AGENT_DT_FACTORIAL_20261205.md) |
| **Vega-U 校準與 DT 診斷**（#947） | 開源模型 Vega-U 自監督校準與加 DT 的閉迴路比較 | 同批 28 段探索重播（`tau=0.2`）：留一家族自監督校準組跟對 78.97%（裸接 71.72%，差 +7.25 pp，95% CI [+0.63, +13.05]）；再加 DT 組跟對 74.24%（差 −4.73 pp，[−7.96, −2.34]）、可見時失聯 16.92%（無 DT 12.06%，差 +4.86 pp，[+1.27, +7.73]）。退化集中在五段，與位移降權、歷史信念偏離、anchor 更新及詢問分流同時出現 | [Vega-U 與 DT 診斷](docs/operations/TRACKER_VEGA_DT_DIAGNOSIS_20261205.md) |
| **Qwen2.5-VL-7B 校準與 DT**（#946） | 開源模型 Qwen2.5-VL-7B 在同批 28 段的表現 | 同批 28 段探索重播：跟對 **78.50%**（分母 5,450 可見格，B1 75.34%）、全片錯鎖 **9.51%**（分母 7,058 全部格，B1 17.53%）、盲區誤鎖 **16.48%**（分母 1,608 盲區格，B1 36.44%） | [PR #946](https://github.com/Polalalabear/amidst/pull/946) |

其餘相關紀錄：同鏡頭去重與答案延續（#887／#903）、證據通道掃描（#884）、預取與價值導向發問（#897）、覆蓋與觀測上限（[覆蓋上限分析](docs/operations/TRACKER_COVERAGE_CEILING_20261205.md)），以及歷史延遲縮放重播（#940）與動態 DT 先導（#929）。更多研究入口見[文件導覽](docs/README.md)與[程式碼與文件索引](docs/index/README.md)。

### 快速開始

需要 [`uv`](https://docs.astral.sh/uv/) 與 Node.js（Python 3.12，見 `.python-version`；Node 版本見 `.node-version`）。

```bash
git clone https://github.com/Polalalabear/amidst.git
cd amidst
scripts/setup_env.sh            # 建立 .venv，照鎖定檔安裝 Python 與 node 依賴
.venv/bin/pytest tests/q1q5     # 後端聚焦測試
AMIDST_REQUIRE_IMPL=1 node --test frontend/workbench-v2/*.test.mjs frontend/event-viewer/*.test.mjs
```

**跑 workbench-v2 demo。** clone 只含程式、設定與文件。渲染畫面、模型權重與偵測索引另存於 Git 忽略的本機目錄。預設位置為 `local/data/demo-owned-v1`，可用 `AMIDST_DEMO_HOME` 指定。目錄內容依安裝而異，單一雜湊不適用，重現時請核對各項素材的收據。資料夾備妥後：

```bash
export AMIDST_DEMO_HOME="${AMIDST_DEMO_HOME:-$PWD/local/data/demo-owned-v1}"
PYTHONPATH=src uv run --offline --no-project \
  --python "$AMIDST_DEMO_HOME/runtime/python/bin/python3.12" \
  python -B scripts/setup_owned_demo.py        # 第一次，或鎖定檔變了之後才需要
./launchers/start_445_demo.command --port 8785
```

然後開 `http://localhost:8785/workbench-v2/`（後台 `…/workbench-v2/admin.html`）。`launchers/start_445_demo.command` 會呼叫 `scripts/serve_demo_integration.py`，需要 checkout 自有的 `.venv`；若存在 `local/demo-pin.json`，會要求 HEAD 等於 pin 且工作樹乾淨（見 [8785 pin](docs/operations/DEMO_8785_PIN.md)）。細節見[錄製 demo 操作說明（依賴、驗收與事件）](docs/operations/recorded-demo/README.md)。目前只驗證過 macOS（darwin-arm64）。

其他入口（啟動腳本都在 [`launchers/`](launchers/)）：`launchers/start_live_mode.command`／`.ps1`（即時模式，預設埠 8791，不可用 8785，advisor 關閉、不讀 API key）、`launchers/start_agent_gateway.command`（錄製 demo 的 OpenAI Agent 閘道，需自行設定金鑰與預算）。舊的 `start_all_demo`／`start_demo` 已刪除（見[清理帳本](docs/index/CLEANUP_LEDGER.md) §7）；pinned replay 改用 `python3 scripts/start_q1q5_demo.py`（見 [錄製 demo 啟動與驗收](docs/operations/recorded-demo/README.md)）。

### 目錄導覽

| 路徑 | 內容 |
| --- | --- |
| `src/amidst/q1q5/` | Q1–Q5 主程式：偵測索引、查找、追蹤與換鏡、Agent 服務、場景上下文、API、`ApiGuard` |
| `src/amidst/live_mode/` | 即時模式後端（追蹤器、候選、換鏡、relock、LLM 建議者） |
| `src/amidst/`（其餘） | 早期 Phase 1／2 的幾何、物理授權、盲區假設、重建、評估等模組（Line 0 歷史與共用工具） |
| `frontend/` | 前端：`workbench-v2/`（主 UI）、`live-mode/`、`event-viewer/`、`product/`、`phase2/`（型別契約） |
| `scripts/` | 啟動、建索引、評分、評估與檢查腳本；`scripts/evaluation/` 是 E 系列與 N 系列的實驗程式 |
| `configs/` | pinned 設定：鏡頭圖、時鐘、參數、評估與架構守門設定（`configs/q1q5/` 是 Q1–Q5 現行設定） |
| `tests/` | pytest 測試（`tests/q1q5/`、`tests/evaluation/`、`tests/report/` 等）；前端測試在 `frontend/*/` 內 |
| `docs/` | 文件，入口見 [docs/README.md](docs/README.md) |
| `report/slides/` | [口試簡報下載區](report/slides/README.md) · [大綱、風格、操作與修改手冊](docs/operations/ORAL_PRESENTATION.md) |
| `report/` | 交付物：海報、簡報、書面報告（docx＋LaTeX/PDF）、實驗數據資料包與共用圖，見 [report/README.md](report/README.md)  |
| `notebooks/` | E7／E8 的 Colab 評估 notebook |
| `human_review/` | Phase 1 人工審查紀錄與核准（歷史） |
| `data/` | [早期工程資料與收據](data/README.md) |
| `local/`（不在 git） | 本機資料、證據與封存。程式經 `amidst.paths` 定位，文件以相對路徑加 SHA-256 引用。見[本機資產規則](docs/operations/LOCAL_ASSET_POLICY.md) |
| `.github/` | CI（`checks`） |

### 用途導覽

| 我要找 | 從這裡開始 |
| --- | --- |
| 工程規格、契約與程式入口 | [文件導覽](docs/README.md)、[程式碼與文件索引](docs/index/README.md) |
| 正式預錄展示、操作與分支候選 | [8785 pin 手冊](docs/operations/DEMO_8785_PIN.md)、[Demo 與操作導覽](docs/README.md#demo-與操作) |
| HTML 簡報開發 | 其他 HTML 簡報可參考[獨立講者控制台接用手冊](docs/operations/ORAL_SLIDES_PRESENTER_CONSOLE_20261206.md)。口試版已內建 Shift+P。 |
| 口試簡報 v19 | [播放包與 PDF](report/slides/README.md)、[風格、大綱、Shift+P 與手動修改](docs/operations/ORAL_PRESENTATION.md) |
| 報告、簡報入口與實驗數字 | [交付導覽](report/README.md)、[簡報版本與來源](docs/README.md#交付與歷史)、[數字來源表](report/data/number_sources.csv)、[N 系列報告](report/tracker/README.md)、[OpenAI 全量實答](docs/engineering/OPENAI_FULL_950.md)、[Agent × DT 消融](docs/operations/TRACKER_AGENT_DT_FACTORIAL_20261205.md)、[Vega-U 與 DT 診斷](docs/operations/TRACKER_VEGA_DT_DIAGNOSIS_20261205.md)、[覆蓋上限分析](docs/operations/TRACKER_COVERAGE_CEILING_20261205.md) |
| 本機來源、原始證據與雜湊 | [本機資料與證據導覽](docs/README.md#本機資料與證據) |
| 早期工程收據、舊位置與退役紀錄 | [歷史資料盤點](data/README.md)、[清理帳本](docs/index/CLEANUP_LEDGER.md) |
| 工作、決策與協作 | [任務板 #93](https://github.com/Polalalabear/amidst/issues/93)、[進度導覽（12 月 5 日快照）](docs/operations/Q1Q5_PROGRESS.md)、[AGENTS.md](AGENTS.md)、[CLAUDE.md](CLAUDE.md) |

整合分支為 `main`，PR 使用 merge commit。`mainline/q1q5` 已凍結，供歷史查閱。

## English

### What it is

**An investigation-aid prototype for multi-camera surveillance footage:** *search* frames by a condition, *track* a chosen target across cameras, and mark an inferred route when the target leaves every camera. Every answer traces back to source evidence. All data is synthetic (Blender renders and a WebGL engine); this is a research prototype, not a deployed system, and not an identity or physical-safety acceptance.

The work is organized around five questions: **Q1** which cameras match a condition; **Q2** where the person is in the footage; **Q3** what the user's question means (parsed into options the user confirms); **Q4** whether a frame contains the target; **Q5** when to switch cameras as the target leaves, and to which one.

Principles: identity is always `UNCONFIRMED`; missing evidence yields `UNKNOWN`; `OBSERVED`, `INFERRED`, `MISSING` and `UNKNOWN` stay separate in the data layer; blind-interval routes are `INFERRED` and physical walkability is `UNKNOWN`. Ground Truth never enters inference, ranking or reconstruction.

### Architecture

Source frames → RT-DETR detections and upper-body HSV colour → a detection index bound to source, clock and hash → search (`q1_search.py`, `core_query.py`), tracking and camera switching (`service_core_track.py`, `q5_controller.py`, `linker.py`) and question parsing (`q3_parse.py`) → HTTP API (`api.py`) → the workbench-v2 front end. Code is in `src/amidst/q1q5/`; the data flow is in the [product specification](docs/specs/Q1Q5_PRODUCT_SPEC.md) §2.

**Rule mode is the default and the fallback; Agent mode is off by default (D340).** In Agent mode the model may look at rendered frames and choose among all detections; every request carries the scene context (region connectivity, camera graph, camera position/heading/FOV and calibration-projected coverage). On timeout, a malformed answer or a refusal, the rule answer stands. Every paid model call goes through `ApiGuard` (`api_budget.py`): off by default with a USD 0 budget, and a denial falls back to rules instead of raising.

### Screens

`frontend/workbench-v2/` (static ES modules served by `scripts/serve_demo_integration.py`, default port 8785): `index.html` (cover → search, track and view screens, with a rules/Agent switch), `admin.html` (overview, camera playback, logs, settings), `event-modes.html` (rule vs Agent switching side by side), `long-timeline.html`, and `core-screens-demo.html` (synthetic demo of search and track). Live mode (`frontend/live-mode/`, WebGL engine) runs on a separate port, default 8791.

### Research status

All experiments use synthetic scenes; numbers come only from linked reports and do not extrapolate to real footage or unseen scenes. Earlier W/E evaluations used preregistered thresholds, while later tracker-led studies on the same 28 clips (16 families) mix preregistered thresholds with exploratory offline replays.

- **Default:** The demo and system default remain rule-based **B1** (Agent mode off by default).
- **Direction:** In early hard scenarios, rule-based B1 was most reliable overall; direct vision-model control often picked a person when the target was absent or chose the wrong camera, motivating offline tracker-led, model-as-evidence studies.
- **Timing & scope:** Recent offline replays use measured or cached model latencies only; end-to-end streaming, capture, queuing, and UI timing is unmeasured, so deployed timing and performance remain unknown. Identity stays `UNCONFIRMED` and physical walkability stays `UNKNOWN`.

- **W1** — frame-level recognition holds with conditions ([W1](docs/evaluation/W1_FRAME_EVAL_20261120.md)).
- **E3 / E5 / E6** — model-assisted and open Agent control are not supported on the 16 hard scenarios; E6 P1 is inconclusive and P2 is not supported ([E3](docs/operations/F4_E3_REPORT_658.md), [E5](docs/operations/E5_REPORT_20261123.md), [E6](docs/evaluation/E6_EXECUTION_RECORD_V1.md)).
- **E7 / E8 / E8b** — local small models underperform rules (D416 keeps live demo rules-only); cloud single-shot selection is usable, while closed-loop gain over rules is unverified ([E7](docs/evaluation/E7_LAYA_ANALYSIS_20261128.md), [E8 r1](docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md)).
- **N series (Line 2, #845)** — exploratory belief-tracker evaluations with model evidence on the same synthetic scenes ([N-series report](report/tracker/README.md)); deduplication/continuation (#887/#903), evidence profiling (#884), and prefetching/value queries (#897) are documented separately.
- **OpenAI full replay (#950)** — 1,792/1,792 real answer pairs with measured latency on the 28 clips ([OpenAI full replay report](docs/engineering/OPENAI_FULL_950.md)). For calibrated + digital-twin spatial prior (DT) vs B1: at preregistered `tau=0.5`, follow is **68.77% vs 75.34%** (−6.57 pp, 95% CI [−22.67, −0.32]), blind false locks are **14.37% vs 36.44%** (−22.08 pp, [−29.51, −6.56]), and visible lost is +11.65 pp ([+6.30, +24.08]). At exploratory `tau=0.2`, follow is **76.57%** (+1.23 pp vs B1, 95% CI [−12.10, +6.07], difference interval includes zero) and blind false locks are 20.21% (−16.23 pp, [−23.79, −3.30]).
- **Agent × DT 2×2 ablation (#948)** — fixed-schedule exploratory replay with measured OpenAI (N5) reply timing on the 28 clips ([Agent × DT ablation report](docs/operations/TRACKER_AGENT_DT_FACTORIAL_20261205.md)): at `tau=0.2`, all five Agent × DT interaction CIs include zero (Agent+DT follow 76.44% vs Agent-only 76.86%, distinct from dynamic re-querying 79.69% in #929); at `tau=0.5`, only visible lost has an interaction CI excluding zero (−2.90 pp, 95% CI [−6.03, −0.72]).
- **Vega-U calibration & DT diagnosis (#947)** — closed-loop exploratory 28-clip replay of open-source Vega-U at `tau=0.2` ([Vega-U & DT diagnosis report](docs/operations/TRACKER_VEGA_DT_DIAGNOSIS_20261205.md)): leave-one-family-out self-supervised calibration records 78.97% follow vs 71.72% raw (+7.25 pp, 95% CI [+0.63, +13.05]); with DT added, follow is 74.24% (−4.73 pp, [−7.96, −2.34]) and visible lost is 16.92% vs 12.06% (+4.86 pp, [+1.27, +7.73]). The degradation is concentrated in five clips alongside displacement down-weighting, belief drift, anchor updates, and query divergence.
- **Qwen2.5-VL-7B (#946)** — exploratory 28-clip replay ([PR #946](https://github.com/Polalalabear/amidst/pull/946)): follow **78.50%** (5,450 visible ticks, vs B1 75.34%), overall false lock **9.51%** (7,058 total ticks, vs B1 17.53%), and blind false lock **16.48%** (1,608 blind ticks, vs B1 36.44%).

See [coverage ceiling analysis](docs/operations/TRACKER_COVERAGE_CEILING_20261205.md) for the 28-clip detection and observation bounds. Historical latency-scaled (#940) and dynamic DT pilot (#929) runs remain under their own conditions; the demo defaults to B1. More studies: [documentation guide](docs/README.md) and [code & doc index](docs/index/README.md).

### Quick start

Requires [`uv`](https://docs.astral.sh/uv/) and Node.js (Python 3.12).

```bash
git clone https://github.com/Polalalabear/amidst.git
cd amidst
scripts/setup_env.sh
.venv/bin/pytest tests/q1q5
```

A clone has code, configuration and documents only. Rendered frames, weights and the detection index live in a Git-ignored directory. Set `AMIDST_DEMO_HOME` to override the default `local/data/demo-owned-v1`. Contents vary by installation, so a single directory hash is not applicable. Verify each asset against its receipt. With that folder in place, run `scripts/setup_owned_demo.py` once as shown in the Chinese section, then `./launchers/start_445_demo.command --port 8785` and open `http://localhost:8785/workbench-v2/`. Only macOS (darwin-arm64) has been verified.

### Where to look

The [navigation table](#用途導覽) links to engineering documents, the approved demo, reports and experiment data, local evidence, historical receipts, and the task board. Oral slides guides: [usage, outline & manual editing](docs/operations/ORAL_PRESENTATION.md) and [slide editing & handoff](docs/operations/ORAL_HANDOFF.md). The integration branch is `main` and PRs use merge commits.
