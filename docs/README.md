# Amidst 文件導覽

**口試簡報 v19** · [使用與手動修改手冊](../report/slides/ORAL_PRESENTATION.md) · [下載播放包](../report/slides/Amidst-oral-v19.zip) · [閱讀 PDF](../report/slides/amidst_oral_slides.pdf) · [簡報檔案目錄](../report/slides/README.md)

完整解壓後，用 Chrome 開 `index.html` 播放、按 Shift+P 開講者窗，或開 `editor.html` 修改。私人講稿只留本機。

專題「Agent AI驅動之智慧監控數位孿生系統」。這是以合成場景驗證的多鏡頭查找與追蹤工程原型。

## Q1–Q5 工程與契約

1. 需求與資料流見[產品規格](specs/Q1Q5_PRODUCT_SPEC.md)，開發與 GT 隔離規則見[開發規則](specs/DEVELOPMENT_RULES.md)，程式入口見[程式碼索引](index/README.md)。
2. 第一版以 r004 A4-1／B4-1 為驗收案例。[驗收計畫](agents/Q1Q5_BASELINE_ACCEPTANCE_PLAN.md)、[契約 B](contracts/Q1_Q2_FIRST_DEMO_V1.md)、[原交付 #237](https://github.com/Polalalabear/amidst/pull/237)與[權威登錄](../configs/architecture/authority_pins_v1.json)各有版本。

## Demo 與操作

1. 正式預錄展示從 8785 的 `/workbench-v2/` 開啟，使用規則 B1。現場版本讀 `local/demo-pin.json`。隨 checkout 版控的手冊 §1 可能落後於現場，依[8785 pin 手冊](operations/DEMO_8785_PIN.md)查流程、[D522 正式收據](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399)查本次核准及驗收，操作見[預錄展示](operations/recorded-demo/README.md)。
2. 預錄 B1 與研究重播的分支測試見[原 PR #963](https://github.com/Polalalabear/amidst/pull/963)。[D124 來源收據](engineering/R004_D124_RERENDER_RECEIPT.json)與 [8CAM 來源收據](operations/WORKBENCH_8CAM_D302_20261118.md)各自綁定資料版本。8791 LIVE 展示延後，技術驗證見 [LIVE 收據與限制](live-mode/relock-receipts/README.md)。

## E 系列實驗

1. 問題、判定與評分邊界見 [Agent 與規則](evaluation/agent-versus-rules/README.md)。既有報告引用的完整數字由[實驗資料包](../report/data/README.md)維護，可直接查[逐段結果](../report/data/hard_scenario_per_segment.csv)、[評分口徑](../report/data/scoring_definitions.json)與 [E8 視覺輪巡](../report/data/e8_vega_results.json)。

## N 系列、OpenAI 與本機模型

1. 複雜場景的設計見[追蹤架構](specs/TRACKING_ARCHITECTURE.md)。N 系列以同一批 28 段合成劇本探索，方法、分母與原始結果見[追蹤報告](../report/tracker/README.md)及[逐臂結果 JSON](../report/tracker/data/n3/arms_report.json)。
2. [OpenAI 全量實答](https://github.com/Polalalabear/amidst/pull/951)是獨立的 Draft 研究；[該版結果 JSON](https://github.com/Polalalabear/amidst/blob/7451957da8e5d8ae8da768c223af41a3acff1718/report/tracker/data/openai-full-950/summary.json)綁定提交。[WP5 本機模型](operations/wp5-local-models/README.md)分列本機模型與 Colab 的重現條件。

## 交付與歷史

口試請從[播放包與 PDF](../report/slides/README.md)下載。要修改內容，請看[手動修改步驟](../report/slides/ORAL_PRESENTATION.md#自己修改不需要寫程式)。

1. 書面、海報與影片從[交付導覽](../report/README.md)依版本找檔，[交付規格](specs/report-delivery/README.md)記錄格式。報告數字可在[資料來源表](../report/data/number_sources.csv)反查原文。
2. [口試簡報手冊](../report/slides/ORAL_PRESENTATION.md)列 v19 簡報、研究圖表和證據。[簡報版本說明](../report/slides/README.md)與[早期實驗紀錄](../report/experiment-record/README.md)各有交付範圍與版本。
3. 現行工作見[進度導覽（12 月 5 日快照）](operations/Q1Q5_PROGRESS.md)與[任務板 #93](https://github.com/Polalalabear/amidst/issues/93)。[歷史資料盤點](../data/README.md)按收據日期閱讀，已搬移或退役的文件從[整理總帳 §8](index/CLEANUP_LEDGER.md#8-2026-12-03-repo-整理第二批d507d509d514889)查最後提交。

## 文件放置

新增、修改、搬移或刪除文件前先看[文件新增與修改處理清單](index/DOC_PLACEMENT_RULES.md)。研究紀錄索引在 [`evaluation/`](evaluation/README.md)，即時模式在 [`live-mode/`](live-mode/README.md)，Phase 1 入口在 [`history/phase1/`](history/phase1/README.md)。

## 本機資料與證據

1. `local/data/` 存現行資料，`local/evidence/` 存可引用的驗收與研究證據，`local/archive/` 存舊世代。舊的 `local/README.md` 清冊定位及現行入口見[整理總帳 §3.8](index/CLEANUP_LEDGER.md#38-2026-12-05-本機-checkout-與-local973)。
2. E 系列從[證據索引](../report/data/evidence_index.csv)查 `local/…` 相對路徑、SHA-256 及可重建性；N 系列從[追蹤報告](../report/tracker/README.md)進入各實驗的 `MANIFEST.md`。核對實際檔案時，以收據內的相對路徑及對應雜湊為準。
3. [重現資產清單](../configs/reproduce/artifact_manifest_v1.json)登錄重現所需項目及狀態，[舊路徑對應表](../configs/local_path_map_v1.json)追查舊位置。[本機資產規則](operations/LOCAL_ASSET_POLICY.md)說明來源與保留方式。
