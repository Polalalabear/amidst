# 追蹤器主架構實驗報告 CHANGELOG

只用一個 git tag `tracker-report`，每版移動；各版 commit SHA 記在這裡。舊版 PDF 保留在 `pdf/`。

## v1.1 — 2026-12-05

- 更新總覽的瓶頸歸因，並納入 12 月 5 日衝刺的去重、證據通道掃描、Agent × Re-ID 消融、N3-L 延遲與帕累托分析、N6 S3 矩陣及首次鎖定後切片。初稿內容 commit 為 `15b78ca5`。
- 2026-12-06 勘誤：N1 入口 A 重產需明確指定 `--report`。N3 的 60.83% 屬於使用實際快取答案的零延遲組，另列兩個 oracle 參照組，並依預登恢復 D2 的交換比。同步編號對照表的 v1.1 標示，重編 PDF。勘誤提交與 PDF 雜湊見 [#923](https://github.com/Polalalabear/amidst/pull/923)。
- 2026-12-09 修訂（PR #923）：總覽「限制與風險」第 1 點改為按顯示門檻分開說明（預登 $\tau=0.5$ 下最高 68.11% 未過 C3；探索性放寬至 $\tau=0.2$ 點估計 76.86%）；第 13 節（`sections/sprint_20261205.tex`）註明 #920 已關閉（D529，由 #951／#956／#957 與口試簡報 v19 取代）；重編 `pdf/tracker_n_series_v1.1.pdf`（SHA-256: `0b96c67bd191ad1813167c91e64a4e0381e17718fbd495ced8fb3be0ce994d66`）。

## v1.0 — 2026-12-01

- 新增「總覽與客觀分析」一章（問題、解法與成果對照、有證據與沒證據的部分）。
- 每個實驗的「實驗結果」開頭先放「結論（五句以內）」，再寫詳細說明。
- 新增三節：看圖答案閉迴路（N3）、本機外觀暫時證據（N3-L，合併版數字）、失聯來源分解；顯示門檻掃描採合併版數字；答案延續（P2，判定「同方向」）採合併版數字，已知限制含回溯窗邊界的 KeyError（疊加前須先修）。
- 九個實驗的結果 JSON 以 `git mv` 從 `docs/evaluation/` 搬到 `report/tracker/data/<實驗>/`，內容未改（SHA-256 不變）；引用處（文件連結、重現指令、`tracker_n1.py` 與 `tracker_n5_cloud.py` 的預設路徑、CODE_DOC_MAP、追蹤架構文件）已同步改為新路徑。歷史交接文件 `COORDINATOR_HANDOFF_20261130c.md` 內的舊路徑未改。`tracker_n1.py` 的 `--report` 預設路徑**沒有改**（P2 的測試釘死該檔雜湊），所以它仍指向舊位置；執行入口 A 時請明確帶 `--report report/tracker/data/n1/entry_a.json`。
- 注意：`tracker_n5_cloud.py` 與 `tracker_p2_eval.py` 只改了預設路徑／說明字串，所以它們的程式 SHA-256 與先前結果檔內記錄的 `code_sha256` 不同；結果數字與判定沒有任何改變（相關測試全過）。
- 建立在已合併顯示門檻掃描的 `origin/main` 之上。v1.0 內容 commit：`9034419a`（`f1eebb78` 為其前一個內容 commit；PDF 與 LaTeX 為此版）。

## v0.1（骨架）— 2026-12-01

- 建立 `report/tracker/` 結構、LaTeX 骨架（xelatex＋中文字型）、README、CHANGELOG、`data/<實驗>/MANIFEST.md`。
- 加入四個已合併的實驗：第 0 階段（B1 錯誤來源拆解與完美答案上限）、最小追蹤器骨架（N1）、外觀訊號與模擬兩兩比較（N6／第一輪 N5）、雲端看圖模型兩兩比對（N5 雲端，採審查後重算的數字）。
- 只放章節標題：晚到答案回溯套用（N3）、其延遲模型版（N3-L）、顯示門檻掃描（τ）、失聯秒來源拆解。
- 數據仍在原路徑（`docs/evaluation/`），沒有搬任何檔案；MANIFEST 列路徑與 SHA-256。
- 建立在 `origin/main` `a033ac06`（N5 雲端 PR 合併點）之上。
- v0.1 內容 commit：`3c45ae5b`。
