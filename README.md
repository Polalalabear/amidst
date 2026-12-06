# Agent AI驅動之智慧監控數位孿生系統

**口試簡報 v18.1（暫定）** · [下載公開播放包](report/slides/Amidst-oral-v18.1.zip) · [閱讀 PDF](report/slides/amidst_oral_slides.pdf) · [使用、大綱與手動修改](docs/operations/ORAL_PRESENTATION.md)

[檔案目錄](docs/index/README.md) · [簡報資料夾](report/slides/README.md) · 手動修改請完整解壓後開啟 `editor.html`。

解壓後用 Chrome 開啟 `index.html`，按 Shift+P 開講者窗。共 54 頁，公開版講稿欄留白。

**多攝影機監控畫面的調查輔助原型：用條件「查找」畫面，選定目標後跨鏡頭「追蹤」，目標離開所有鏡頭時標出推測路線；每個答案都能追溯到來源證據。**

[繁體中文](#繁體中文) | [English](#english)

> **狀態（2026-12-02）：** 研究原型，全部資料來自合成的受控場景（Blender 渲染與 LIVE WebGL 引擎），不是部署系統，也不是身分辨識或實體安全的驗收。
> 歷史快照：`main` @ `61fa735c`。工作清單與決策紀錄在[任務板 #93](https://github.com/Polalalabear/amidst/issues/93)；目前的接手說明在[協調者交接 2026-12-06](docs/agents/COORDINATOR_HANDOFF_20261206b.md)。正式展示版本請查 [8785 執行版本](docs/operations/DEMO_8785_PIN.md)。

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

所有實驗都在合成場景上做，每個實驗先寫預先登記（假設與判定門檻）再算；數字只引用結果文件，不外推到真實影像。判定措辭沿用專案慣例：「不成立」是有檢定且沒過，「無法判斷」不等於「沒有差異」。

**一句話：在這些困難情境（目標走出畫面、被遮住、旁邊有同色衣服的人）下，規則方法整體最可靠；看圖模型常在目標不在畫面時硬選一個人、選錯鏡頭，雲端模型還有延遲問題。** 於是研究轉向「追蹤器為主、模型當證據」。

| 系列 | 問了什麼 | 結論（白話） | 結果文件 |
| --- | --- | --- | --- |
| **W1／H5** | 看圖模型逐格判斷畫面有沒有目標，能不能比規則好？ | 有條件成立：目標在畫面時明顯較好，目標不在時不比規則好 | [W1](docs/evaluation/W1_FRAME_EVAL_20261120.md)、[假設計畫 §0](docs/evaluation/AGENT_VS_RULE_HYPOTHESES_20261120.md) |
| **E3／E5** | 讓模型在關鍵時刻介入（E3）或全權決定（E5），16 段困難劇本會更好嗎？ | 都不成立：外觀相似或目標不在時會認錯人；E5 的 H8c 無法判斷 | [E3 報告](docs/operations/F4_E3_REPORT_658.md)、[E5 報告](docs/operations/E5_REPORT_20261123.md) |
| **E6** | 去掉「被自己上一次答案綁住」並加歷史摘要，12 段新劇本能追上規則嗎？ | P1 無法判斷、P2 不成立（改良後仍未證實優於規則） | [E6 執行紀錄](docs/evaluation/E6_EXECUTION_RECORD_V1.md) |
| **E7／E8／E8b** | 本機小模型、視覺輪巡、換雲端看圖模型 | 本機模型在這個題目設計下輸給規則（D416：LIVE demo 只用規則）；雲端模型單次選人可用，但閉迴路能否勝過規則未驗證 | [E7](docs/evaluation/E7_LAYA_ANALYSIS_20261128.md)、[E8 r1](docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md)、[E8 設計](docs/evaluation/E8_DESIGN_V1.md) |
| **N 系列**（Line 2，#845） | 以世界座標信念為核心的追蹤器，加上模型證據，能不能同時降低錯人與盲區誤鎖？ | 全部探索性，同一批 28 段。下面逐項列出 | [追蹤架構](docs/specs/TRACKING_ARCHITECTURE.md)、[第 0 階段](docs/evaluation/TRACKER_FIRST_REDESIGN_20261130.md) |

N 系列各步（判定用專案措辭；跟對率門檻 C3 是「不低於規則 B1 的 75.34% 減 2 個百分點」）：

- **N6／N5**（外觀與兩兩比較，只用分數）：部分通過，未構成改善證據。[文件](docs/evaluation/TRACKER_N6_N5_20261130.md)
- **N1**（多人聯合、互斥、「不在畫面」狀態）：錯人與盲區誤鎖都比規則少，但多半靠「不顯示」，跟對率 42.20%，部分。[文件](docs/evaluation/TRACKER_N1_20261130.md)
- **N5 雲端**（雲端看圖模型兩兩比對）：判定「部分」，模型單次比對可用，但接進追蹤仍不夠。[文件](docs/evaluation/TRACKER_N5_CLOUD_20261201.md)
- **N3**（把比對答案逐 tick 接進信念，晚到回溯）：錯人與盲區誤鎖都低於規則，跟對率 51.54% 未過 C3，部分。[文件](docs/evaluation/TRACKER_N3_20261201.md)
- **N3 顯示門檻掃描**：測了 8 個門檻，沒有一個讓 N3 過 C3，降門檻是用錯人換跟對率。[文件](docs/evaluation/TRACKER_N3_TAU_SWEEP_20261201.md)
- **N3-L**（等待雲端答案時用本機 re-ID 當暫時證據）：對 N3 的跟對率多 16.57 個百分點，但仍沒過 C3。[文件](docs/evaluation/TRACKER_N3_REID_20261201.md)
- **P2**（答案沿觀測軌跡延續幾個 tick）：效果同方向但不足（+1.43 個百分點，區間含 0），不採用。[文件](docs/evaluation/TRACKER_P2_CONTINUATION_20261201.md)
- **失聯分解**（描述）：多數時間有兩台以上鏡頭看到目標；失聯多落在兩次發問之間。[文件](docs/evaluation/TRACKER_LOST_DECOMP_MULTICAM_20261201.md)

進行中（結果出來前不下結論）：P1＋P3（#887，同鏡頭重複框去重、答案延伸）、證據通道掃描（#884）、預取與價值導向發問（#897）。N 系列彙整報告已合併（#891 → `b01367bc`），在 [`report/tracker/`](report/tracker/README.md)。Demo 預設仍是規則 B1。

### 快速開始

需要 [`uv`](https://docs.astral.sh/uv/) 與 Node.js（Python 3.12，見 `.python-version`；Node 版本見 `.node-version`）。

```bash
git clone https://github.com/Polalalabear/amidst.git
cd amidst
scripts/setup_env.sh            # 建立 .venv，照鎖定檔安裝 Python 與 node 依賴
.venv/bin/pytest tests/q1q5     # 後端聚焦測試
AMIDST_REQUIRE_IMPL=1 node --test frontend/workbench-v2/*.test.mjs frontend/event-viewer/*.test.mjs
```

**跑 workbench-v2 demo。** clone 只含程式、設定與文件。渲染畫面、模型權重、偵測索引放在本機的自有資料夾（預設 `local/data/demo-owned-v1`，已被 `.gitignore`；可用 `AMIDST_DEMO_HOME` 改位置），不在 repository，所以單靠 clone 不能重現 demo。資料夾備妥後：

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
| `data/` | 早期工程資料盤點與收據（不含媒體、權重或資料庫；那些在本機 `local/`） |
| `local/`（不在 git） | 本機資料、證據與封存；程式經 `amidst.paths` 找到，文件以相對 `local/…` 路徑加 SHA-256 引用 |
| `.github/` | CI（`checks`） |

### 文件入口

- **文件索引：**[docs/README.md](docs/README.md)；程式碼 ↔ 文件對應與已刪文件對照見[docs/index/README.md](docs/index/README.md)與[清理帳本](docs/index/CLEANUP_LEDGER.md)
- **規格與規則：**[Q1–Q5 產品規格](docs/specs/Q1Q5_PRODUCT_SPEC.md)、[開發規則](docs/specs/DEVELOPMENT_RULES.md)、[追蹤架構](docs/specs/TRACKING_ARCHITECTURE.md)、[核心查找與追蹤契約](docs/contracts/Q_CORE_SEARCH_TRACK_V1.md)
- **工作與決策：**[任務板 #93](https://github.com/Polalalabear/amidst/issues/93)（工作清單與決策紀錄，唯一來源）、[進度導覽](docs/operations/Q1Q5_PROGRESS.md)
- **研究：**[Agent vs 規則假設 H1–H6](docs/evaluation/AGENT_VS_RULE_HYPOTHESES_20261120.md)、[Agent vs 規則實驗彙整](docs/evaluation/agent-versus-rules/README.md)、[Agent 接線與 ApiGuard 檢查](docs/engineering/AGENT_API_WIRING_AUDIT_20261120.md)
- **報告與資料包：**[report/README.md](report/README.md)、[資料包說明與成果摘要](report/data/README.md)
- **協作：**[AGENTS.md](AGENTS.md)（給 AI agent 的共同規則）、[CLAUDE.md](CLAUDE.md)。整合分支是 `main`，PR 只用 merge commit；`mainline/q1q5` 已凍結，只是歷史。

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

All experiments are on synthetic scenes with preregistered hypotheses and thresholds; numbers come from the linked result documents and are not extrapolated to real footage. **In the hard cases tested (target leaves the frame, is occluded, or a similarly dressed person is nearby), the rule method is the most reliable overall.** Vision models often pick someone when the target is absent or choose the wrong camera, and cloud models add latency.

- **W1:** frame-level recognition holds with conditions ([W1](docs/evaluation/W1_FRAME_EVAL_20261120.md)).
- **E3 / E5 / E6:** model-assisted and open Agent integrations are not supported on the 16 hard scenarios; E6 P1 inconclusive, P2 not supported ([E3](docs/operations/F4_E3_REPORT_658.md), [E5](docs/operations/E5_REPORT_20261123.md), [E6](docs/evaluation/E6_EXECUTION_RECORD_V1.md)).
- **E7 / E8 / E8b:** local small models lose to the rules (D416: the live demo uses rules only); a cloud vision model is usable for single-shot selection, closed-loop benefit unverified ([E7](docs/evaluation/E7_LAYA_ANALYSIS_20261128.md), [E8 r1](docs/operations/E8_COLAB_R1_ANALYSIS_20261128.md)).
- **N series (Line 2, #845):** a world-coordinate belief tracker with model evidence. N1, N5-cloud, N3, N3-L and P2 are all exploratory on the same 28 segments; each lowers wrong-person and blind-zone false-lock time versus the rules in part, but none reaches the follow-rate threshold (C3) yet. See [tracking architecture](docs/specs/TRACKING_ARCHITECTURE.md) and the `TRACKER_*` documents in [`docs/evaluation/`](docs/evaluation/). Work in progress: #887, #884, #897. The N-series report (#888) is not on `main` yet.

### Quick start

Requires [`uv`](https://docs.astral.sh/uv/) and Node.js (Python 3.12).

```bash
git clone https://github.com/Polalalabear/amidst.git
cd amidst
scripts/setup_env.sh
.venv/bin/pytest tests/q1q5
```

A clone has code, configuration and documents only. Rendered frames, weights and the detection index live in a git-ignored local folder (default `local/data/demo-owned-v1`, overridable with `AMIDST_DEMO_HOME`), so a clone alone cannot run the demo. With that folder in place, run `scripts/setup_owned_demo.py` once as shown in the Chinese section, then `./launchers/start_445_demo.command --port 8785` and open `http://localhost:8785/workbench-v2/`. Only macOS (darwin-arm64) has been verified.

### Where to look

Documents: [docs/README.md](docs/README.md) · [product specification](docs/specs/Q1Q5_PRODUCT_SPEC.md) · [development rules](docs/specs/DEVELOPMENT_RULES.md) · [tracking architecture](docs/specs/TRACKING_ARCHITECTURE.md) · [task board #93](https://github.com/Polalalabear/amidst/issues/93) · [report package](report/README.md) · [AGENTS.md](AGENTS.md). The integration branch is `main`; PRs merge with a merge commit only.
