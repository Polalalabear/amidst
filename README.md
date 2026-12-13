# Amidst｜多鏡頭人物搜尋與跨鏡追蹤

[專案限制](#專案限制) · [專案架構](#專案架構) · [系統架構](#系統架構) · [操作流程](#操作流程) · [研究結果](#研究結果) · [Agent 快速開始](#agent-快速開始) · [文件索引](#文件索引)

## 專案介紹

Amidst 協助使用者從多路錄影中找出符合時間、地點與衣著條件的人物，縮小需要查看的片段範圍。選取候選人物後，工作台會接續顯示不同鏡頭的畫面，並在俯視圖和時間軸標示人物位置、換鏡與失聯時段。

研究使用數位孿生場景產生多視角影片，比較不同追蹤方法在遮擋、相似衣著與跨鏡移動時的表現。系統依查詢條件篩選候選人物，並保留每次追蹤判斷的來源畫面，供使用者回查。

## 專案限制

**Amidst 依查詢條件篩選候選人物，不判定真實身分。** 跨鏡時可能追蹤到另一名衣著相似的人。使用者可從時間軸回看換鏡前後的原始畫面。

| 項目 | 限制與影響 |
| --- | --- |
| [實驗範圍](docs/research/tracking/motion.md) | 圖 3 的追蹤方法在同一批 28 段合成影片上選擇參數並評分。新場域、新人物與不同光照下的表現仍待獨立驗證。 |
| [召回率](docs/research/tracking/motion.md#整體目標與場景差異) | 換鏡前最多等待兩格時，目標可見的影格中有 **88.40%** 追蹤正確，兩組場景的召回率分別為 **93.90%** 和 **71.26%**。文字查詢能否找到目標須另行評估。 |
| [失聯與誤鎖](docs/deployment/field-gaps.md) | 追蹤依賴起始人物框。兩段影片因缺少起始框，目標可見的 243 格全部失聯。遮擋或曝光差異也可能影響後續配對。 |
| [換鏡判定](docs/research/tracking/motion.md) | 在 32 次指定換鏡中，最多等待兩格時有 **28 次**切到指定鏡頭並追對人。若再核對交接前最後顯示的人物框，兩端都正確的有 **25 次**。 |
| [現場部署](docs/deployment/campus-sizing.md) | 跨鏡追蹤需要相機校準與時鐘同步。圖 3 測量交接開始到成功換鏡的時間。100 路校園配置為容量估算，從相機曝光到工作台顯示的端到端延遲仍待現場實測。 |
| [工作台與 Agent](docs/research/tracking/configuration.md) | 預錄工作台預設使用 Baseline，外觀與動向追蹤屬於研究配置。選用 OpenAI Agent 需設定金鑰與預算，請求可能傳送合成影格並產生費用。 |
| [資料與平台](docs/reproduction/full-guide.md#私有資料) | 儲存庫未附原始影片、模型權重與完整標註。預錄工作台需另備資料包與 macOS arm64 環境。Linux 與 Windows 的離線工具可核對資料和重建比較圖。 |

## 專案架構

[![Amidst 專案架構圖，依畫面與操作、搜尋與追蹤、啟動與重現、實驗與測試、文件與成果列出主要目錄](docs/architecture/project-map.svg)](docs/index/README.md)

**圖 1　Amidst 主要目錄與功能分工。** 查詢與換鏡邏輯位於[追蹤核心](src/amidst/q1q5/)，使用者介面位於[工作台](frontend/workbench-v2/)。

[完整目錄導覽與程式對照](docs/index/README.md) · [Agent 模組分工](docs/index/README.md#選配-agent)

## 系統架構

研究團隊使用 Blender 製作場景與角色，再以 Three.js 和 WebGL 產生多視角畫面。系統將人物偵測框、衣著特徵、鏡頭位置與時間碼整理成索引，讓搜尋和追蹤共用同一批觀測資料。

[![系統架構圖。多視角影像建立人物索引，系統依查詢條件檢索片段、跨鏡追蹤，並於工作台呈現。評分標註只供離線評估使用。](docs/architecture/system-overview.svg)](docs/architecture/README.md)

**圖 2　系統架構與資料流。** 工作台透過 HTTP 取得人物框、鏡頭與來源時間碼。評分器在追蹤軌跡固定後，才讀取標註並計算各項指標。

[系統架構與資料流](docs/architecture/README.md) · [搜尋與追蹤規格](docs/specs/Q1Q5_PRODUCT_SPEC.md)

## 操作流程

在預錄工作台選擇八鏡頭範例 `B4-1-8CAM`，於 Spotlight 輸入「找紅衣的人 14:10:00 到 14:10:10」。

1. **確認條件。** 系統將查詢時間對應到影片的第 0 至 10 秒，列出符合條件的鏡頭與片段。
2. **選取人物。** 點選候選畫面中的紅衣人物框，開始跨鏡追蹤。若指定地點，系統會從該區域開始搜尋，人物離開後仍可跨區追蹤。
3. **回查換鏡。** 沿時間軸查看追蹤結果。這段範例在第 0.4 秒於 `CAM_W2` 顯示目標，第 2.4 秒切換至 `CAM_W1`。點選時間點即可回看來源畫面。

[工作台操作範例](docs/operations/workbench.md) · [查詢與換鏡流程圖](docs/architecture/README.md#查詢與換鏡流程)

## 研究結果

在 28 段合成影片的 32 次換鏡中，Baseline 成功 11 次。追蹤器結合人物外觀與移動方向後，立即換鏡成功 24 次，最多等待兩格確認則成功 **28 次**。再多等一格，成功次數維持不變。

在四種等待設定都成功的 24 次換鏡中，立即換鏡的延遲中位數為 **0.2 秒**，最多等待兩格時為 **0.6 秒**。兩種設定每 10 分鐘的追蹤錯誤時間分別為 48.03 秒與 54.58 秒。

[![跨鏡追蹤比較。立即換鏡的召回率為 89.85%，最多等待兩格時為 88.40%。兩者分別成功換鏡 24 次和 28 次。](docs/research/tracking/figures/tracking-results.svg)](docs/research/tracking/motion.md)

**圖 3　跨鏡追蹤方法與換鏡等待時間的比較。**（a–c）比較四種方法的召回率、換鏡成功次數與錯誤時間。切換至指定鏡頭並正確定位目標人物，才算換鏡成功。錯誤時間為鎖定錯誤與失聯的總時長，按每 10 分鐘換算。（d–e）以外觀與動向追蹤，將等待上限設為 0 至 3 格，每格 0.2 秒。延遲從標註的交接起點算到成功換鏡，只計入四組皆成功的 24 次。p50 與 p95 分別為中位數與第 95 百分位數。

[比較數據、評分方式與場景差異](docs/research/tracking/motion.md) · [追蹤配置建議](docs/research/tracking/configuration.md)

## Agent 快速開始

工作台預設由 **Baseline** 決定何時換鏡。切換到 **Agent** 後，模型會參考候選人物、畫面與場景資訊來判斷是否換鏡。模型逾時或回覆無效時，系統會改用 Baseline。

**先試跑換鏡決策。** 準備 [uv 與 Python 3.12](docs/reproduction/full-guide.md#環境)，在專案根目錄執行下列指令。首次執行會安裝相依套件。測試使用合成輸入與模擬回覆，無需金鑰或私有影片。

```bash
uv run --frozen python -m pytest tests/q1q5/test_service_agent_q5.py tests/q1q5/test_openai_gateway.py
```

看到 `passed` 且沒有失敗項目，就完成了換鏡、逾時回退與 Gateway 通訊的離線驗證。

<details>
<summary><strong>在預錄工作台啟動 OpenAI Agent（macOS Apple Silicon，按用量計費）</strong></summary>

先依[預錄環境指南](docs/reproduction/full-guide.md#預錄展示)在獨立目錄裝好展示環境與資料包，停在啟動服務前。兩個終端機都從這份專案的根目錄執行，使用相同的 `AMIDST_DEMO_HOME`。先執行 `.venv/bin/python scripts/demo_pin.py check` 確認展示版本。Agent 請求可能包含合成影格，請先確認可傳送的資料、[估算用量](scripts/api_budget_estimate.py)並取得預算核准。

**終端機一 · 啟動 Gateway**

只在這個終端機設定 `OPENAI_API_KEY`，並將 `AMIDST_API_MAX_USD_TOTAL` 設為核准的美元總上限。若使用共用帳本，請將 `AMIDST_API_USAGE_DIR` 指向核准的帳本目錄。

```bash
OPENAI_API_KEY="${OPENAI_API_KEY:?請先設定金鑰}" \
AMIDST_API_MAX_USD_TOTAL="${AMIDST_API_MAX_USD_TOTAL:?請先設定核准的美元總上限}" \
AMIDST_API_ENABLED=1 ./launchers/start_agent_gateway.command
```

確認啟動輸出的 `guard_approved` 和 `key_present` 都是 `true`，保持 Gateway 執行。每次請求仍受 [ApiGuard](src/amidst/q1q5/api_budget.py) 的金額與 token 上限約束。

**終端機二 · 啟動工作台**

```bash
env -u OPENAI_API_KEY AMIDST_RECORDED_AGENT=openai ./launchers/start_445_demo.command --port 8785
```

1. 開啟 [工作台](http://localhost:8785/workbench-v2/)，選擇 A4-1 或 B4-1。
2. 在「追蹤方式」切換至 **Agent**，選取人物特徵後按「開始追蹤」。這個開關控制換鏡，Spotlight 的文字解析[另行設定](docs/engineering/AGENT_API_WIRING_AUDIT_20261120.md)。
3. 結束時在兩個終端機各按一次 `Ctrl+C`。

若出現 `DEMO_PIN_MISMATCH`，請核對[展示固定版本](docs/operations/DEMO_8785_PIN.md)。若開關無法啟用，查看[來源狀態](http://localhost:8785/api/q_bootstrap)中對應來源的 `agent_unavailable_reason`，對照 [Gateway 排查指南](docs/operations/RECORDED_AGENT_OPENAI.md)。

</details>

## 文件索引

| 主題 | 延伸閱讀 |
| --- | --- |
| 安裝與操作 | [環境設定](docs/reproduction/full-guide.md#環境) · [預錄工作台](docs/reproduction/full-guide.md#預錄展示) · [資料準備](docs/reproduction/full-guide.md#私有資料) |
| 追蹤研究 | [方法與指標](docs/research/tracking/README.md) · [模型選擇](docs/research/tracking/model-selection.md) · [系統瓶頸](docs/research/tracking/compute.md) |
| 實驗重現 | [Linux 與 Windows 離線工具](docs/reproduction/README.md) · [重現指南](docs/reproduction/full-guide.md) · [研究報告與數據](report/README.md) |
| 數位孿生與部署 | [場景建置](docs/deployment/digital-twin.md) · [合成與實景差異](docs/deployment/field-gaps.md) · [硬體容量](docs/deployment/hardware.md) |
| 校園案例 | [100 路攝影機配置](docs/deployment/campus-sizing.md) · [異常與回復](docs/deployment/field-simulation.md) · [片段索引](docs/deployment/segments.md) |

[文件總覽](docs/README.md) · [研究方法與文獻](docs/research/tracking/methods.md) · [CUDA 與解析度實測](docs/research/tracking/cuda-resolution.md)

## 資料與開發

**讓 AI Agent 接手開發**時，先讀 [AGENTS.md](AGENTS.md) 與[參與開發指南](CONTRIBUTING.md)，再用 `gh issue view 93 --repo Polalalabear/amidst` 確認工作範圍，依[專案導覽](docs/index/README.md)找到對應模組與測試。

模型權重、原始影像、逐題回答與評分標註由持有人另行保管。離線範例可使用合成情境和既有彙整表。重建追蹤軌跡的輸入與版本要求見[資料準備](docs/reproduction/full-guide.md#私有資料)。

[發行版本](https://github.com/Polalalabear/amidst/releases) · [參與開發](CONTRIBUTING.md) · [歷史文件查閱](docs/index/HISTORICAL_LINKS.md)
