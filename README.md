# Amidst｜多鏡頭人物搜尋與跨鏡追蹤

Amidst 將自然語言查詢、人物搜尋與跨鏡追蹤整合到同一個工作台。使用者從候選片段選取人物，即可跟隨鏡頭切換，沿時間軸回看每次判斷所依據的畫面。

[操作範例](docs/operations/workbench.md) · [系統架構](docs/architecture/README.md) · [專案導覽](docs/index/README.md) · [文件總覽](docs/README.md)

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

模型權重、原始影像、逐題回答與評分標註由持有人另行保管。離線範例可使用合成情境和既有彙整表。重建追蹤軌跡的輸入與版本要求見[資料準備](docs/reproduction/full-guide.md#私有資料)。

[發行版本](https://github.com/Polalalabear/amidst/releases) · [參與開發](CONTRIBUTING.md) · [歷史文件查閱](docs/index/HISTORICAL_LINKS.md)
