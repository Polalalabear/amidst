# Claude 簡報製作入口

## v7 轉 v8 的口試核對

頁碼依交接稿，定稿時請 Claude 按頁題核對投影片、講稿與備用頁。下方 v6 對照保留供查素材。

- **研究三的四組比較。** 建議保留 v8 指南 S18 的歸因。v7 P47 的四格都使用 N3-L 追蹤器和本機 OSNet-AIN Re-ID。兩個開關分別是 OpenAI 回答和 DT 空間先驗。這項探索性回放只比較固定條件下兩種資訊的影響，無法估計移除追蹤器的效果。[四組設定](https://github.com/Polalalabear/amidst/blob/95871f88be678af1331a8d8947a3c09b72644542/docs/operations/TRACKER_AGENT_DT_FACTORIAL_20261205.md)
- **參照值。** 請撤掉 v7 P41、P51 的「理論上限」。引用 oracle-full 75.72% 時寫「指定候選、排程與回放條件下的參照值」，並說明限制。[覆蓋分析](https://github.com/Polalalabear/amidst/blob/95871f88be678af1331a8d8947a3c09b72644542/docs/operations/TRACKER_COVERAGE_CEILING_20261205.md)
- **Qwen 全量回放。** τ＝0.2，只校準時全片錯鎖為 865/7,058（12.26%）。相對 B1 減少 5.27 個百分點，差值的 95% 區間為 [−8.35, −0.72]。可見時失聯增加 3.45 個百分點，區間為 [0.33, 9.97]。加 DT 後全片錯鎖為 671/7,058（9.51%），相對 B1 差 −8.02 個百分點，區間 [−12.15, 2.35] 含零。不能把只校準的區間套在加 DT 的結果。[配對結果](https://github.com/Polalalabear/amidst/blob/142d060479552c60c29b5e8a0e2dc187a031b46a/report/tracker/data/calibrated-open-vlm-qwen25vl/summary.json)

[同批比較表](../../report/data/cross_model_tracking.csv)的 18 列全量回放已逐列對照 #946 與 #951 的計數及五率。核對只確認轉錄一致。方法與簡報採用仍由 Claude 審查。

## 12 月 6 日交接｜從 v6 做 v7

先查[Claude 驗收順序與各 PR 待修項目](https://github.com/Polalalabear/amidst/issues/995#issuecomment-7450297364)。驗收表按提交更新，沿用原作者及已完成的審查。換來源時核對受影響的頁面與講稿。

Claude 接手先讀這一節，再按下方來源查證。沿用 [#907](https://github.com/Polalalabear/amidst/issues/907) 和[協調者交接 #996](https://github.com/Polalalabear/amidst/pull/996) 的順序。先確認 Demo 版本，再做口試包、整合與清理，最後同步紙本。舊 P01–P17 是素材對照，v7 以 v6 實際可見頁碼為準。

底稿為 LOCAL `local/evidence/oral-slides-20261206/current/amidst_oral_slides_v6.pptx`。資料包的 `MANIFEST.sha256` 雜湊為 `22822cc262b17d094bce3c967d67c89403b66971d55da281ca76fcb837a381d9`，所列 65 檔共 15,820,354 bytes，逐檔核對通過。保留可編輯原檔、講稿與工具，匯出可重做。此處已讀頁序、文字與備註文件，投影、動畫與實講仍待驗。

### 簡報逐頁

| v6 可見頁 | Claude 要處理的內容 |
| --- | --- |
| 2、各章轉場 | 依實際播放順序改 Agenda，保留三段研究的獨立轉場。正篇 23 頁、致謝與問答 2 頁、附錄 31 頁，另有 3 張隱藏。換序後同步頁腳、備註與跳頁，檢查隱藏頁殘留的舊頁碼。 |
| 9–11 工作台與影片 | 90 秒片頭標錄製版本、預錄與 B1。錄影前查正式 pin。D522 已含 A4 標題與工具列穩定修正、時間軸點選與拖曳。B4 可放附錄，同段錯鎖 36.19%（76/210）→ 19.52%（41/210），跟對 30.96%（61/197）→ 31.47%（62/197），可見無框 33.50%（66/197）→ 50.76%（100/197）。標明合成可見代理，說明暫緩接手的代價。 |
| 12–13 正解與評分 | v6 已有兩頁，保留。講稿說明劇本指定目標，模擬器記錄逐格可見鏡頭與身體框，預測固定後才對照。補框中心／IoU 判準與 B4 可見代理的例外，見下方評分稿。跟對、可見錯人／錯鏡與失聯除以 5,450，盲區誤鎖除以 1,608，全片錯鎖除以 7,058。錯誤一律顯示百分比及分子／分母，秒數留在資料表。 |
| 20–22、49、52–54 研究三與結論 | 刪除 notes §5、README 和講稿的「等 #995 校正」。校正的是本機同名 ZIP，#946 有效分數沿用。依[同批比較表](../../report/data/cross_model_tracking.csv)篩 B1、全量實測、τ＝0.2 校準＋DT，四組並列。Qwen 跟對 78.50%（4,278/5,450）、全片錯鎖 9.51%（671/7,058）、盲區誤鎖 16.48%（265/1,608）。相對 B1 盲區少 19.96 個百分點，另外兩項差值區間含零。第 53 頁分開直接接入、校準與加空間先驗，舊 3B／7B、160 對先導保留原標示。2.56 秒是 E 組回答中位延遲。 |
| 48、51、55–56 答辯 | 917 格是已有正確觀測的失敗子集。失聯 480、錯鏡 308、錯人 129 是結果分類。同一批依[決策紀錄](https://github.com/Polalalabear/amidst/blob/95871f88be678af1331a8d8947a3c09b72644542/docs/operations/TRACKER_DECISION_DIAGNOSIS_989.md)分成未達顯示門檻 480/917（52.34%）、正確觀測排輸 375/917（40.89%）、勝出觀測內選錯成員 62/917（6.76%）。兩種分類各用一張圖或分欄，勿相加。oracle-full 75.72% 限指定條件。看片量減少與真人節時分開，#955 未收齊前節時留 UNKNOWN。 |

建議第 20 頁放四組精簡對照，保留第 52、54 頁完整表和收官卡供問答。請使用者決定是否調入正篇、七處動畫及 PDF 匯出方式。提交前核對 #946、#930、#951、#957、#958 的實際審查狀態，來源仍在 Draft 就標固定提交與限制。

### 製作時請套用的勘誤

- **四組比較。** [#987](https://github.com/Polalalabear/amidst/pull/987) 已修正分母。B1 沒有模型作答。每模型 1,792 對是收集量，實際閉環只收到其中一部分。Qwen 同名 ZIP 已校正，[#941 收據](https://github.com/Polalalabear/amidst/issues/941#issuecomment-7450945819)可用。第 20、49、52–54 頁及備忘移除等待文字，數值沿用。
- **延遲及判準。** [#930](https://github.com/Polalalabear/amidst/pull/930) 已補測試雜湊。10 秒、τ＝0.2 的 80.42%（4,383/5,450）是全段，84.22%（4,383/5,204）限起追後。全段回溯只供事後比較。[#940](https://github.com/Polalalabear/amidst/pull/940) 的 79.03% 使用縮放延遲，5 秒、τ＝0.5 僅部分通過。舊圖費用採更正後表格。[#936](https://github.com/Polalalabear/amidst/pull/936) 只驗同批 16 家族留出。兩份簡化判準均未驗 C2，見[資料表讀法](../../report/data/README.md#讀判準和失誤分類)。
- **引用版本。** [#915](https://github.com/Polalalabear/amidst/pull/915) 已區分 B1 與條件參照。[#921](https://github.com/Polalalabear/amidst/pull/921) 供設計沿革，[#938](https://github.com/Polalalabear/amidst/pull/938) 保留 12 月 5 日快照。現況查驗收表。#963 的 Q2 測試修正不改正式服務，#961／#962 沿用原審查線。

### 紙本與實驗紀錄

1. **主報告**。由 `report/paper/build_paper.py` 和 `make_figures.py` 更新摘要、方法、第四章研究三比較與第五章結論。保留 §4.7／4.7.4 的 E8／E8b 原分母。新增同批 28 段結果、區間、錯鎖秒與百分比、失聯代價，另列 B4 個案。用[資料入口](../../report/data/README.md)的 CSV／JSON 讀值，缺值標 UNKNOWN。附錄三補來源定位，附錄四按 `evidence_index.csv` 和清理總帳核對可重建性。重產 DOCX、LaTeX、PDF，檢查目錄、圖表、引用與封面欄位。
2. **追蹤論文**。[#923](https://github.com/Polalalabear/amidst/pull/923) 已重編 [28 頁 PDF](https://github.com/Polalalabear/amidst/blob/2d8e95147550646ea76e51c4915d2ecb66653207/report/tracker/pdf/tracker_n_series_v1.1.pdf)。請驗收新稿。N1 重現命令明列 `--report`，N3 的 60.83% 歸到實答零延遲，D2 容許錯誤增加時須核對新增跟對秒至少為新增錯誤秒兩倍。摘要、版本表頭、README 與 PDF 已同步。引用時核對 oracle 53.85%／oracle-full 75.72% 次序，保留凍結原文與勘誤來源。
3. **實驗紀錄**。核對 `report/experiment-record/amidst_experiment_record.tex` S53 仍指 WP5 v3.1 WARN 先導，舊 v1 備援延遲不可混入。更新異動章節、來源索引與 PDF。歷史資料包維持原版，海報待數字定稿再同步。

### 交付包驗收

- [ ] v6 原件收進 `versions/v6/` 並保留舊版。由 `tools/` 更新產生與匯出流程，`current/` 只指 v7 的 PPTX、講稿、notes、PDF 和影片入口。影片另附可離線播放的檔案及備援圖。PDF 尚缺時明列待補，勿沿用舊 PDF。
- [ ] 更新 README、CHANGELOG、工具交接與來源表。記錄生成方式、固定提交、是否已審及版本差異。以[來源索引](../../report/data/cross_model_sources.json)連回 20 份來源，收錄比較表及證據 JSON，避免複製原始回件、GT、金鑰或虛擬環境。紙本成品另列版本。
- [ ] 最後重算 MANIFEST，從乾淨目錄核對雜湊、相對連結、影片、字型、分頁與講稿。驗 12 分鐘含影片、另 8 分鐘問答。無頭匯出可用時先做，PowerPoint 目視與實講獨立簽收。交付一個版本包，保留原始底稿。

### 清理交接

[總帳 §3.9](https://github.com/Polalalabear/amidst/blob/52225fde504b657699f71243ce5acd0430870878/docs/index/CLEANUP_LEDGER.md)已登記本批 8 個副本、3 個工作目錄清完，保留檔雜湊相符。D521 另案已合併。勿重跑舊清理命令。

| 待 Claude 確認 | 放行前要看到什麼 |
| --- | --- |
| A4/B4 三處 QA 暫存 | #963 審查完成，原補丁可重建。只評估總帳列出的三處 runtime／base。保留畫面、收據、比較源碼與共用環境。 |
| Colab 解壓副本 | 研究維護者驗證兩個輸入 ZIP 可在乾淨目錄重建 161／1,793 個成員，並替換所有直接讀取解壓路徑的流程。保留 ZIP、筆記本、唯一回件及失敗診斷。 |
| Phase 1 第二批 | 依 #996 從 `data/` 的 195 檔盤點起，另核 `human_review/`、舊模組與引用。先列逐路徑依賴、重建方法、保留位置和風險。原始素材、唯一研究證據、封存、GT、人工回件、正式 pin 與 #955 不動。 |
| 舊版簡報與文件 | v7 驗收後核對下載底稿、舊匯出和版本包雜湊，保留可編輯來源。#918／#935／#945／#987／#915 逐案決定整合或結案。#954 已保留 §9 並核正 D521 執行者。協調者後續批次更新進度索引與 #996 交接。 |

以上待確認項目尚無新增刪除授權。先回報清單，由使用者決定。後續改程式或數字時，同步檢查本入口、講稿、紙本、來源索引和交付包，變動或無影響都在對應 PR 說明。

## 舊逐頁稿與查證來源

以下頁碼、配速與匯出命令對應早期網頁版。只供查證，v7 沿用上方 PPTX 資料包。

**舊稿可查[本日優先上版頁](ORAL_DEFENSE_REVISION_20261205.md#本日優先上版頁)與[12 月 5 日全日小結](Q1Q5_RESEARCH_ACCEPTANCE_20261205.md#12-月-5-日全日小結)。** 當時照 [12 分鐘逐頁修訂稿](ORAL_DEFENSE_REVISION_20261205.md) 的 P01–P17 與 A1–A12 上版。正篇 610 秒含 90 秒 Demo，另留設備與轉場 90 秒、餘裕 20 秒，問答獨立 8 分鐘。優先核對 P03／P15 分母與 B1→OpenAI 的兩項指標、P06／A1 的候選量與真人口徑，以及 P12–P13 的事件和逐格分解。 [簡報工作 #907](https://github.com/Polalalabear/amidst/issues/907) · [導覽 #975](https://github.com/Polalalabear/amidst/issues/975)

#986 另有一份 12 分鐘 v3 口試提案，待審核，可供 Claude 比對。 [#987 的固定提案](https://github.com/Polalalabear/amidst/blob/f56503cdd8cb0bc38c2f51fbd2a0736972417ac6/docs/agents/ORAL_SLIDES_V3_REVISION_PROPOSAL_20261205.md)

**更新研究圖表。** 從[跨模型比較表](../../report/data/cross_model_tracking.csv)取同一批 28 段的數字，按模型、時序與組別核對。[證據索引](../../report/data/cross_model_evidence.json)分列其他分母，[回件清單](../../report/data/colab_receipts.json)固定原始檔雜湊。160 對先導、1,792 對實答、917 格失誤診斷與 B4 單段各有自己的問題。換圖時先確認分母，再沿用下方逐頁稿。Qwen 全量採 1,792 筆有效回件，HTTP 404 的舊批次只留失敗紀錄。

**先核對目前能展示的修正。** [本輪修正驗收](REPOSITORY_AUDIT_20261205.md#本輪修正驗收)直接列出候選提交、程式、測試與操作文件。[逐檔 CSV](data/repository_audit_coverage.csv)用於查證閱讀範圍，[D521 收據](https://github.com/Polalalabear/amidst/issues/977#issuecomment-7449750251)記錄 11 項 LOCAL 已移除，另 2 個 Git 路徑見 [#994](https://github.com/Polalalabear/amidst/pull/994)。本輪候選見[清理總帳 §3.10](https://github.com/Polalalabear/amidst/blob/211ef7cfea7ae27bbbee7f335f8a1cc840a0f45a/docs/index/CLEANUP_LEDGER.md)，後續整理見 [#995](https://github.com/Polalalabear/amidst/issues/995)。P06 開錄前先看[正式 8785 與固定素材的驗收狀態](#demo-播放與驗收狀態)。

要接續功能修正、正式複驗或研究缺口，從 [Q1–Q5 驗收後續交接](Q1Q5_FOLLOW_UP.md)查接工順序、責任與完成條件。

## 早期網頁版製作順序

1. **取 #918 的原版型。** 從固定 `b567e1db` 讀 `report/slides/slides/amidst-oral/`。原版為 15 分鐘、23 頁正篇＋A1–A10。用 #935 看 12 分鐘版的四轉場與配速，用 #944 逐頁稿定稿。舊 README 中更早的頁數為歷史描述。 [#918 原始 JSON](https://github.com/Polalalabear/amidst/blob/b567e1db781ff46f3f150bd5941e3fffcb274489/report/slides/slides/amidst-oral/content.json) · [#918 版型](https://github.com/Polalalabear/amidst/blob/b567e1db781ff46f3f150bd5941e3fffcb274489/report/slides/slides/amidst-oral/index.tsx) · [#935 12 分鐘藍圖](https://github.com/Polalalabear/amidst/blob/eb6f2821117e800881f60c29bc58d346d0ad1282/docs/agents/ORAL_SLIDES_12MIN_BLUEPRINT_20261205.md)
2. **在簡報工作分支改來源。** 文字、講者備註、頁序和附錄修改 `amidst-oral/content.json`；版型或共用標示需要時同步 `index.tsx`、該 deck 樣式和匯出器。圖在 `report/figures/` 維護，再用既有建置同步到 deck `assets/`；A9 掉框／LOFO、A10 歷史 160 對同題沿用 #945。保留舊 `amidst-q1q5`、海報、書面報告和凍結原始資料的各自入口。匯出 HTML、PDF、PPTX 由來源重產。 [#945 A9 SVG](https://github.com/Polalalabear/amidst/blob/23b823f219c20607d4cfa682b069f451d3f77872/report/figures/fig_robustness_lofo_compact.svg) · [#945 A10 SVG](https://github.com/Polalalabear/amidst/blob/23b823f219c20607d4cfa682b069f451d3f77872/report/figures/fig_vlm_4way_calibration.svg)
3. **從同一來源重產並走查。** 沿用簡報分支的 `python3 report/slides/build_print.py --deck amidst-oral --pdf` 及 `python3 report/slides/build_pptx.py --deck amidst-oral`。依建置文件使用無頭 Chrome 及既有匯出依賴。核對 17 正篇＋12 附錄、頁碼、來源註記、圖例分母、講者備註與 90 秒影片試播，執行 `python3 -m pytest -q tests/report/test_poster_figures.py` 和 `git diff --check`。實際上版、影音輸出與投影由簡報維護者驗收。 [PDF 匯出器](https://github.com/Polalalabear/amidst/blob/b567e1db781ff46f3f150bd5941e3fffcb274489/report/slides/build_print.py) · [PPTX 匯出器](https://github.com/Polalalabear/amidst/blob/b567e1db781ff46f3f150bd5941e3fffcb274489/report/slides/build_pptx.py) · [建置文件](https://github.com/Polalalabear/amidst/blob/b567e1db781ff46f3f150bd5941e3fffcb274489/report/slides/README.md)

## 證據按頁面目的查

| 正篇與附錄 | 要查的固定來源 |
| --- | --- |
| P08–P09／A2，W1、E3–E6 | 單格 W1 的 F1、模擬延遲、困難片段與新場景各有分母。 [W1](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/docs/evaluation/W1_FRAME_EVAL_20261120.md) · [E3 報告](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/docs/operations/F4_E3_REPORT_658.md) · [困難片段 CSV](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/report/data/hard_scenario_per_segment.csv) · [E6 CSV](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/report/data/e6_components.csv) |
| P08／A2、A10，Laya、E7／E8／E8b | E7 無狀態文字探針、E8 單點與整段、E8b 視覺巡檢分列。引用 E8 主要單點以 D424 複核選定的 L1 為準。L1 閉迴路未跑，H2 未檢定；舊 L2 結果只作探索，歷史 CSV 保留原 scorer。 [E7 Laya](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/docs/evaluation/E7_LAYA_ANALYSIS_20261128.md) · [E8 複核](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/docs/operations/E8_R1_INDEPENDENT_20261129.md) · [E8 歷史單點 CSV](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/report/data/e8_single_point.csv) · [E8b JSON](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/report/data/e8_vega_results.json) |
| P11、P16／A3、A5、A7–A9，N 系列 | N1／N3／N3-L 與外觀證據從 tracker 索引找原組。全段、起追後和固定延遲用各自資料。 [N 系列索引](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/report/tracker/README.md) · [N3-L JSON](https://github.com/Polalalabear/amidst/blob/ecf6caf1a52f155083cff40976adc8165e0126f1/report/tracker/data/n3-l/arms_report.json) · [起追後 #920 JSON](https://github.com/Polalalabear/amidst/blob/4c0dd29bc5c496423caea64113b6d1719e3b01b0/report/tracker/data/post-acq-slice/summary.json) · [固定延遲 #930 JSON](https://github.com/Polalalabear/amidst/blob/5cc324fa1e239f7329b4beff54e07ff0a352987d/report/tracker/data/offline-smoothing/summary.json) |
| P13、P15／A4、A6、A8、A10，OpenAI 實答與 DT | #951 用實收答案與實測到達，#957 固定詢問的消融、#965 候選上界與 #969 補顯各有自己的估計。 [#951 報告](https://github.com/Polalalabear/amidst/blob/7451957da8e5d8ae8da768c223af41a3acff1718/docs/engineering/OPENAI_FULL_950.md) · [#951 JSON](https://github.com/Polalalabear/amidst/blob/7451957da8e5d8ae8da768c223af41a3acff1718/report/tracker/data/openai-full-950/summary.json) · [#957 消融 JSON](https://github.com/Polalalabear/amidst/blob/35fbc9169f83d3057f5eb3f720287d9cc6fa9373/report/tracker/data/agent-dt-factorial/summary.json) · [#965 分解 JSON](https://github.com/Polalalabear/amidst/blob/14d88b3b68d8f74e36eb168513e257f1fba20ebe/report/tracker/data/coverage-ceiling/summary.json) · [#969 JSON](https://github.com/Polalalabear/amidst/blob/eeee812e3374c5ea0b03d46ad09e950a06d7fb5f/report/tracker/data/conservative-display-969/summary.json) |
| P12／A3、A11、A12，換鏡與重新取得 | #958 的 3 秒研究窗與 r004 D79 正式決策窗分列。 [#958 事件 JSON](https://github.com/Polalalabear/amidst/blob/7eb45b37ffbfd1863a90b3ad7d12bff2a1f00e5b/report/tracker/data/q5-events/event_audit.json) · [#966 起追與實答 JSON](https://github.com/Polalalabear/amidst/blob/f191d7351019f817ba0af2c96310dd83dcf781d4/report/tracker/data/q5-events/seed_and_openai.json) · [#968 顯示確認 JSON](https://github.com/Polalalabear/amidst/blob/7eb45b37ffbfd1863a90b3ad7d12bff2a1f00e5b/report/tracker/data/q5-events/display_confirmation.json) · [D79](../evaluation/Q5_DECISION_WINDOW_D79.md) |
| A8、A10，Vega 與 Qwen | Vega 全量與 160 對同題各有來源。A10 將 L4 的 160 對先導與 T4 的 1,792 對實答分面。Qwen 校準＋DT 在 28 段離線回放的盲區誤鎖較 B1 少 19.96 個百分點；跟對率與全片錯鎖率的差值區間都含零。 [#946 Qwen 全量 JSON](https://github.com/Polalalabear/amidst/blob/142d060479552c60c29b5e8a0e2dc187a031b46a/report/tracker/data/calibrated-open-vlm-qwen25vl/summary.json) · [#946 Vega 全量 JSON](https://github.com/Polalalabear/amidst/blob/629533e14ea02f96d82ddfad4094d6a725020808/report/tracker/data/calibrated-open-vlm-vega-u/summary.json) · [歷史 160 對 JSON](https://github.com/Polalalabear/amidst/blob/3b7359095175902b8d43007ef0404dd0abb443f8/report/tracker/data/propb-colab-160/summary.json) · [#941](https://github.com/Polalalabear/amidst/issues/941) |

**正確答案與評分要上版。** P03 放「指定目標 → 誰在哪個鏡頭可見 → 凍結輸出後逐格對照」。A2 保留研究主表與 B4 個案兩種答案來源、跟對與錯鎖的分母，以及 B4 未經獨立真人盲標的限制。直接用[逐頁稿的台詞與答辯備稿](ORAL_DEFENSE_REVISION_20261205.md#正確答案從哪裡來p03a2可直接朗讀)。

## Demo 播放與驗收狀態

[主線整合與工單結案順序](Q1Q5_FOLLOW_UP.md)已補。合入 main 不會自動更換展示版本。區域首播及量測工具的合成回歸見[盤點續記](REPOSITORY_AUDIT_20261205.md)，不列作 P06 正式驗收。

**P06 開錄前先選版本。** D522 已啟用[通過驗收的組合](REPOSITORY_AUDIT_20261205.md#工具列與時間軸組合驗收)。新錄可標「合成預錄 B1 · db0daddc」，開錄前再查[正式 pin](https://github.com/Polalalabear/amidst/blob/b18bdc7b511ab5068385e91be1cbbbeabcc2713c/docs/operations/DEMO_8785_PIN.md#1-目前-pin)。舊影片保留當時版本。可在 B4 點 1.1 秒盲區，再看 28.8 秒的 101 教室，核對紅線與來源影格。點選修正不改追蹤評分。

- **正式 8785｜12 月 6 日 D522。** 使用者核准啟用後，正式 8785 的無頭瀏覽器套件 21/21（含 G1），規則請求 8/8 HTTP 200。預設為預錄 B1 `RULE_ONLY`，可查六個 run，A4-1／B4-1 的 8CAM 就緒。新錄 P06 前比對實際操作版本、錄製、時鐘和 `frame_ref`，字幕跟當次錄製走。 [正式啟用與冒煙 #998](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399) · [D522 權威 pin](https://github.com/Polalalabear/amidst/blob/b18bdc7b511ab5068385e91be1cbbbeabcc2713c/docs/operations/DEMO_8785_PIN.md#1-目前-pin)
- **隔離驗收與真人計時。** #960 的組合通過標準 24/24、附加 18/18。研究重播只在隔離環境驗，正式預設不開研究旗標。#955 真人計時仍用原 `f8381a10` 的 54808，原版 gate 24/24 仍可回查。E6-S03 研究入口沿用 #951 的已收輸出。 [#960 隔離 gate](https://github.com/Polalalabear/amidst/issues/960#issuecomment-7452037396) · [#955 真人計時](https://github.com/Polalalabear/amidst/issues/955) · [舊候選操作文件](https://github.com/Polalalabear/amidst/blob/f8381a10b29126a69732560097c23c294e2bd85b/docs/operations/RECORDED_DEMO_UPGRADE_20261205.md) · [#971 歷史入口修正](https://github.com/Polalalabear/amidst/blob/8b07974c1b77dd489b06f784c1e2619ac8598976/docs/operations/recorded-demo/README.md)
- **P06／A12｜12 月 6 日同段離線重算。** A4 提示換行造成的畫面跳動已修。B4 同一段 42 秒回放，首次錯鎖從 6.6 秒延至 11.8 秒。跟對率 **30.96% → 31.47%**（197 格達可見代理門檻），錯鎖 **15.2 → 8.2 秒**（占全片 **36.19% → 19.52%**），但可見而無框 **13.2 → 20.0 秒**。口試可說「這段少錯鎖 7 秒，主要靠暫緩不可靠的接手」。資料是代理核對的合成錄製，未經獨立真人盲標。研究三的 E6-S03 部分結果可在隔離研究頁重播，Qwen 全量和 917 格診斷看上方對應研究來源。[#993 修正與重現](https://github.com/Polalalabear/amidst/blob/70cc9174532a1be9f61fdf48fda5aed33bda8f2a/docs/operations/RECORDED_DEMO_UPGRADE_20261205.md) · [B4 同段評分](https://github.com/Polalalabear/amidst/blob/70cc9174532a1be9f61fdf48fda5aed33bda8f2a/report/data/recorded-b4-993/summary.json)
- **P06 固定素材。** 既有 #838 為 3 分鐘交付，0:28–1:43 為當時的預錄工作台畫面。90 秒口試版仍待剪輯與試播，備用操作圖載於原 deck。 [3 分鐘影片與 LOCAL 收據 #838](https://github.com/Polalalabear/amidst/pull/838) · [影片來源文件](https://github.com/Polalalabear/amidst/blob/ec55e1da462bb5c68ab9aabaa47d56094671d5fd/report/video/README.md)
- **A1、A12 真人與證據範圍** 目前可引用離線候選看片量與合成操作收據。真人節時、首正順位和漏查待計時與盲標，真實場域本輪不做。人物身分 `UNCONFIRMED`。 [#961 查找與人工計時](https://github.com/Polalalabear/amidst/blob/f0fd567e63fbc49b729c339e6e6affd1d0a6e340/docs/evaluation/Q1Q3_SEARCH_EFFICIENCY_20261205.md)

**驗收措辭補充。** 切換錄製時的影格來源，以及離線 E6 缺值能否列入盲區，已有合成案例可核對。引用原實驗沿用原分母，正式展示與新情境的證據邊界另見[盤點的驗收缺口](REPOSITORY_AUDIT_20261205.md#先看會影響驗收的缺口)。

## 維護這個入口

頁序、證據、來源、素材、建置或 QA 命令、Demo 版本或驗收狀態一旦改變，隨同一 PR 更新相應連結與最後覆核。未影響這些欄位的改動沿用現有入口。跨分支導覽連穩定頁，證據連固定提交。 [#954 總導覽與交付入口](https://github.com/Polalalabear/amidst/blob/ecc7d3de263fec4e426676c0e7e0652c173f1622/docs/README.md#交付與歷史)

**目錄與清理覆核｜2026-12-05 22:16（台灣時間）** 核對 #970 的 CI 受測版本、#971 的展示入口、#972 的產物隔離與 #973 的目錄導覽。總導覽從固定 `ecc7d3de` 回連本穩定頁；簡報來源和兩個匯出命令沿用 #918。候選展示仍依原 gate 所屬提交與 #971 版本區分。截至該次快照，#977 已退役 0 項；後續實際狀態見頁首 D521 收據，引用素材維持原版本。 [#974 CI 收據指引](https://github.com/Polalalabear/amidst/blob/69da28f478b469983fb1e4cf66b7e171873b183f/docs/engineering/README.md#ci-受測版本與離線覆蓋970) · [#976 產物根指引](https://github.com/Polalalabear/amidst/blob/6b0bc8fa78bbff05b8a3bacb3879a9b978a7e7f1/docs/operations/README.md#d171-本機配置) · [#954 整理總帳](https://github.com/Polalalabear/amidst/blob/ecc7d3de263fec4e426676c0e7e0652c173f1622/docs/index/CLEANUP_LEDGER.md) · [#977 待複核清單](https://github.com/Polalalabear/amidst/issues/977)

**全日覆核｜資料截至 2026-12-05 23:24（台灣時間）** 全日交付與上版優先頁已對齊。#963 的 gate 24/24 屬 `f8381a10`，#980 的合成修正屬 `9031c2cc`。#974 已交離線診斷，評分規則待審。#976 已交共用帳本回歸，並行保留設計待審。上版有影響時依[文件同步與交接](Q1Q5_FOLLOW_UP.md#改動後同步文件)記主責檔案與收據。 [#984 PR 檢查摘要](https://github.com/Polalalabear/amidst/issues/984) · [#977 歷史清單](https://github.com/Polalalabear/amidst/issues/977) · [本輪修正驗收](REPOSITORY_AUDIT_20261205.md#本輪修正驗收)

**12 月 6 日 P13 補充。** 正篇保持 #965 的 1,277 格三段圖。若需在 A6 解釋已有正確觀測的 917 格，再加 #989 的 480／375／62 診斷與固定來源。這是原回放的分層，候選修法待獨立驗證。 [#989 固定診斷](https://github.com/Polalalabear/amidst/blob/dda3c8f328514338691aa59dd971dc8f92695975/docs/operations/TRACKER_DECISION_DIAGNOSIS_989.md)

**最後覆核｜2026-12-06（台灣時間）。** 正式 8785 的 D522 啟用已同步到 P06／A12。舊素材、隔離 gate 與真人計時各按原提交引用。 [正式冒煙收據](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399) · [P06／A12 上版核對](ORAL_DEFENSE_REVISION_20261205.md#本日優先上版頁)
