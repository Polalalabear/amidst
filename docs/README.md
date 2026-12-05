# Amidst 文件導覽

專題「Agent AI驅動之智慧監控數位孿生系統」。這是以合成場景驗證的多鏡頭查找與追蹤工程原型。

## Q1–Q5 工程與契約

1. 需求與資料流見[產品規格](specs/Q1Q5_PRODUCT_SPEC.md)，開發與 GT 隔離規則見[開發規則](specs/DEVELOPMENT_RULES.md)，程式入口見[程式碼索引](index/README.md)。
2. 第一版以 r004 A4-1／B4-1 為驗收案例。[驗收計畫](agents/Q1Q5_BASELINE_ACCEPTANCE_PLAN.md)、[契約 B](contracts/Q1_Q2_FIRST_DEMO_V1.md)、[原交付 #237](https://github.com/Polalalabear/amidst/pull/237)與[權威登錄](../configs/architecture/authority_pins_v1.json)各有版本。

## Demo 與操作

1. 第一版從 8785 的 `/workbench-v2/` 開啟，預設使用規則 B1，Agent 可選用。啟動版本見[正式 pin](operations/DEMO_8785_PIN.md)，操作及重播見[預錄展示](operations/recorded-demo/README.md)。
2. [D124](engineering/R004_D124_RERENDER_RECEIPT.json)與 [8CAM](operations/WORKBENCH_8CAM_D302_20261118.md)各有來源收據。8791 LIVE 展示延後，技術驗證見 [LIVE 收據與限制](engineering/live-relock/README.md)。

## E 系列實驗

1. 問題、判定與評分邊界見 [Agent 與規則](evaluation/agent-versus-rules/README.md)。既有報告引用的完整數字由[實驗資料包](../report/data/README.md)維護，可直接查[逐段結果](../report/data/hard_scenario_per_segment.csv)、[評分口徑](../report/data/scoring_definitions.json)與 [E8 視覺輪巡](../report/data/e8_vega_results.json)。

## N 系列、OpenAI 與本機模型

1. 複雜場景的設計見[追蹤架構](specs/TRACKING_ARCHITECTURE.md)。N 系列以同一批 28 段合成劇本探索，方法、分母與原始結果見[追蹤報告](../report/tracker/README.md)及[逐臂結果 JSON](../report/tracker/data/n3/arms_report.json)。
2. [OpenAI 全量實答](https://github.com/Polalalabear/amidst/pull/951)是獨立的 Draft 研究；[該版結果 JSON](https://github.com/Polalalabear/amidst/blob/7451957da8e5d8ae8da768c223af41a3acff1718/report/tracker/data/openai-full-950/summary.json)綁定提交。[WP5 本機模型](operations/wp5-local-models/README.md)分列本機模型與 Colab 的重現條件。

## 交付與歷史

1. 書面、簡報、海報與影片見[交付規格](specs/report-delivery/README.md)；報告數字對應[資料來源](../report/data/number_sources.csv)，本機證據對應[證據索引](../report/data/evidence_index.csv)。
2. 簡報從 [Claude 簡報起點（#944）](https://github.com/Polalalabear/amidst/blob/83df4e7010c8b1f3cee6cfaf1a435801c52036c4/docs/engineering/CLAUDE_SLIDES_START_HERE.md) 查版本、圖表和證據。該檔併入主線後，從此頁使用專案相對路徑 `engineering/CLAUDE_SLIDES_START_HERE.md`。
3. 現行工作見[進度導覽](operations/Q1Q5_PROGRESS.md)與[任務板 #93](https://github.com/Polalalabear/amidst/issues/93)。[整理總帳](index/CLEANUP_LEDGER.md)的舊盤點按記錄日期解讀，已搬移或退役的原路徑由 §8 查最後提交。
