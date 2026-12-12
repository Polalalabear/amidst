# 即時模式（8791 LIVE）

8791 的即時模式讓使用者在即時畫面上指定目標，系統以規則或 LLM 決定追蹤與換鏡。正式展示已延後（8785 預錄展示為主），這裡集中保存它的設計、規格、收據與驗證。放置規則見[文件新增與修改處理清單](../index/DOC_PLACEMENT_RULES.md)。

| 文件 | 內容 |
| --- | --- |
| [LIVE_MODE_AB_V1.md](LIVE_MODE_AB_V1.md) | A/B 雙畫面規格與介面契約 v2.1 |
| [LIVE_MODE_RELOCK_V1.md](LIVE_MODE_RELOCK_V1.md) | 重新取得（relock）契約 v1：分段門檻 |
| [LIVE_MODE_GAME_DESIGN_V2.md](LIVE_MODE_GAME_DESIGN_V2.md) | 操作與 HUD 設計（D210） |
| [LIVE_MODE_LLM_DECISION_V1.md](LIVE_MODE_LLM_DECISION_V1.md) | LLM 決策與早期驗證 |
| [LIVE_MODE_LLM_TOGGLE_20261117.md](LIVE_MODE_LLM_TOGGLE_20261117.md) | LLM 開關（D242） |
| [LIVE_AB_HANDOFF_20261118.md](LIVE_AB_HANDOFF_20261118.md) | A／B 接回交接 |
| [LIVE_TARGET_COLOR_DECOUPLING_20261205.md](LIVE_TARGET_COLOR_DECOUPLING_20261205.md) | `target_color` 解耦設計與切換指南（#927） |
| [relock-receipts/](relock-receipts/README.md) | 重鎖與 ENTRY 補掃收據 |
| [validation/](validation/README.md) | LIVE 難題集 |
| [spike-data/](spike-data/capsule_320x180.summary.json) | 渲染解析度試驗摘要（capsule／glb，三種解析度） |

介面欄位契約在 [`docs/contracts/LIVE_TRACK_FIELDS_20261124.md`](../contracts/LIVE_TRACK_FIELDS_20261124.md)；F2 牆面覆蓋驗證在 [`docs/operations/F2_LIVE_COVERAGE_20261122.md`](../operations/F2_LIVE_COVERAGE_20261122.md)（被已登錄的場景幾何檔引用，留在原路徑）。
