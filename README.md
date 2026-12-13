# Amidst｜多鏡頭人物搜尋與跨鏡追蹤

Amidst 將自然語言查詢、人物搜尋與跨鏡追蹤整合到同一個工作台。使用者從候選片段選取人物，即可跟隨鏡頭切換，沿時間軸回看每次判斷所依據的畫面。

[Agent 快速開始](#agent-快速開始) · [操作範例](docs/operations/workbench.md) · [系統架構](docs/architecture/README.md) · [專案導覽](docs/index/README.md) · [文件總覽](docs/README.md)

```mermaid
flowchart LR
    A["數位孿生與多視角錄影"] --> B["人物偵測與時間索引"]
    B --> C["查詢與候選片段"]
    C --> D["選取人物"]
    D --> E["追蹤與跨鏡交接"]
    E --> F["工作台與時間軸"]
    F -->|回查| B
```

預錄工作台預設使用 **Baseline** 規則追蹤。研究環境進一步比較本機外觀特徵、數位孿生空間資訊與模型回答，用來研究遮擋、錯鎖、換鏡和延遲。

## 研究結果

在 28 段合成影片中，追蹤器依人物外觀與移動方向選擇鏡頭。換鏡前最多等兩格確認，正確交接由直接切換的 **24/32 提升至 28/32**。再多等一格，成功次數維持 28 次。

換鏡延遲從交接起點算到切至指定鏡頭且追對人。在四組都成功的 24 次交接中，直接切換的延遲中位數為 **0.2 秒**，最多等兩格時增至 **0.6 秒**。

[![四種追蹤配置的召回率、正確交接與每十分鐘等效錯鎖加失聯時間，以及等待零至三格的換鏡延遲。直接切換的等效錯誤時間最短，為 48.03 秒，最多等兩格為 54.58 秒。](docs/research/tracking/figures/tracking-results.svg)](docs/research/tracking/motion.md)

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

## 從這裡開始

| 目的 | 入口 |
| --- | --- |
| 了解系統 | [架構與資料流](docs/architecture/README.md) · [功能與原始碼對照](docs/index/README.md) |
| 操作工作台 | [查詢到換鏡](docs/operations/workbench.md) · [預錄環境](docs/reproduction/full-guide.md#預錄展示) |
| 選擇追蹤方法 | [外觀與動向確認](docs/research/tracking/motion.md) · [推薦配置](docs/research/tracking/configuration.md) · [原追蹤器與系統瓶頸](docs/research/tracking/compute.md) · [外觀辨識](docs/research/tracking/evidence-role.md) · [研究比較與指標](docs/research/tracking/README.md) · [2026 模型選擇](docs/research/tracking/model-selection.md) · [方法與文獻](docs/research/tracking/methods.md) |
| 評估現場部署 | [合成與實景差距](docs/deployment/field-gaps.md) · [CUDA 與解析度實測](docs/research/tracking/cuda-resolution.md) |
| 重現研究 | [Linux 與 Windows 離線工具](docs/reproduction/README.md) · [完整指南](docs/reproduction/full-guide.md) · [研究索引](report/README.md) |
| 模擬使用情境 | [錯誤時間、誤差與系統回報](docs/deployment/field-simulation.md) |
| 規劃實地試點 | [100 路校園案例](docs/deployment/campus-sizing.md) · [場景建置](docs/deployment/digital-twin.md) · [硬體容量](docs/deployment/hardware.md) · [片段索引](docs/deployment/segments.md) |

## 資料與開發

**讓 AI Agent 接手開發**時，先讀 [AGENTS.md](AGENTS.md) 與[參與開發指南](CONTRIBUTING.md)，再用 `gh issue view 93 --repo Polalalabear/amidst` 確認工作範圍，依[專案導覽](docs/index/README.md)找到對應模組與測試。

模型權重、原始影像、逐題回答與評分標註由持有人另行保管。離線範例可使用合成情境和既有彙整表。重建追蹤軌跡的輸入與版本要求見[資料準備](docs/reproduction/full-guide.md#私有資料)。

[發行版本](https://github.com/Polalalabear/amidst/releases) · [參與開發](CONTRIBUTING.md) · [歷史文件查閱](docs/index/HISTORICAL_LINKS.md)
