# 實驗數據資料包（`report/data/`）

> 第一次看可從下方的[七項成果](#七項成果)開始。

專題書面報告（`report/paper/`）引用的全部實驗數字。規格見 [交付規格](../../docs/specs/report-delivery/README.md)。

## 跨模型追蹤與 Colab 證據（#995）

[同批 28 段追蹤 CSV](cross_model_tracking.csv) 可按 `comparison`、`model`、`policy`、`tau` 篩選。每列含來源 ID 及 JSON 路徑。 [完整彙總 JSON](cross_model_evidence.json) 收錄同批指標、家族配對區間及下表各項量測。 [固定來源索引](cross_model_sources.json) 列出每份輸入的提交、路徑、SHA-256 與位元組數。 [Colab 收據](colab_receipts.json) 登錄原始回傳與套件來源，可用 [收據驗證器](verify_colab_receipts.py) 核對。CSV 與 JSON 已簽入，閱讀和分析可離線進行。

| 證據 | 分母與讀法 |
| --- | --- |
| 28 段追蹤 | E3/E6 固定 28 段、16 家族、7,058 格，每格 0.2 秒。可見 5,450 格，盲區 1,608 格。跟對率、可見錯鎖和失聯採可見分母。全片錯鎖為可見時錯人／錯鏡及盲區誤鎖的總和，除以 7,058 格。盲區誤鎖另除以 1,608 格。B1 有一格留在可見分母，原有正確、錯鎖及失聯分類未列入該格。 |
| 全量模型實答 | #951 OpenAI、#946 Qwen2.5-VL 7B 和 Vega-U 0.8B 各有 E 1,403、K 389 共 1,792 個合法成對回答。合法棄答包含在有效數。Qwen 與 Vega 的逐對 ID 及 split 相同。模型回答延遲採各次實測，追蹤分數則來自相同 28 段的離線回放。 |
| 160 對先導 | #937 的 OpenAI 同題比較與 #940 的 L4 Colab 先導各以 160 對摘要。Qwen 原始回傳 158 `VALID`、2 `ERROR`。Vega 原始回傳 160 `INVALID`，來源摘要後處理仍列 160 筆評分。原始回傳狀態與來源評分都在 JSON。#937 混合回放及 #940 Integrated v2 使用歷史答覆延遲縮放。 |
| 固定問答與追蹤診斷 | #957 的 2×2 固定排程為 1,375 個合格問答鍵，其中 867 個在片段內收到答案。#917 的固定反事實另分析 867 次覆寫。#989 的 **917 格**是從已評分追蹤中選出的失敗子集，含失聯 480、錯鏡 308、錯人 129。 |
| Q5 事件 | #958 使用 64 個事件錨點、32 個換鏡機會、53 個重取得機會。JSON 同列歷史 N3-L、使用 #951 實答的回放及九個顯示確認組。事件指標保留來源時間口徑。 |
| r004 B4-1 展示 | #993 使用同一段 42 秒／210 格的預錄工作台，197 格達可見代理門檻。全片錯鎖 15.2 秒／36.19% → 8.2 秒／19.52%，兩組各據固定程式提交與來源 trace SHA。 |

### 讀判準和失誤分類

- `integrated_v2_scaled` 六列沿用 [#940](https://github.com/Polalalabear/amidst/pull/940) 凍結計數。讀取 `verdict` 的程式請改認 `C1_C3_C4_C5_PASS_C2_UNASSESSED` 和 `C1_C3_C4_C5_FAIL_C2_UNASSESSED`。原欄位名稱含 C1–C5，實際只評四項，C2 同色混淆未驗。5 秒、τ＝0.5 未過 C3。此限制同樣適用 [#936](https://github.com/Polalalabear/amidst/pull/936) 的留一家族結果。
- [#957 配對收據](https://github.com/Polalalabear/amidst/blob/95871f88be678af1331a8d8947a3c09b72644542/docs/operations/TRACKER_DECISION_DIAGNOSIS_989.md)已納入 `decision_diagnosis_917_ticks`。看輸出結果用 `classes`，看決策在哪一步未跟對用 `primary_decision_counts`。兩者都各分完同一批 917 格，不能相加。完整移除 DT 的另一臂逐格配對見 `without_dt_arm_pairing`。這些轉對格只涵蓋原本失敗的子集，整體效果另看全片。

### 28 段全量回放摘要

以下列出 B1、歷史 N3-L 與三模型的 τ＝0.2 校準＋DT 組。完整 CSV 另收裸接、僅校準、τ＝0.5 各組，以及固定排程消融和縮放歷史。比較模型時須保留各自的回答及到達排程。其餘尺度見上表。

| 組別 | 可見跟對 | 可見錯鎖 | 全片錯鎖 |
| --- | ---: | ---: | ---: |
| B1 | 75.34% | 130.2 s／11.94% | 247.4 s／17.53% |
| 歷史 N3-L，τ＝0.5 | 68.11% | 58.2 s／5.34% | 98.8 s／7.00% |
| OpenAI 校準＋DT | 76.57% | 94.2 s／8.64% | 159.2 s／11.28% |
| Qwen 校準＋DT | 78.50% | 81.2 s／7.45% | 134.2 s／9.51% |
| Vega 校準＋DT | 74.24% | 96.4 s／8.84% | 165.8 s／11.75% |

### 核對本機 Colab 回件

在含有原始回件的機器執行 `python3 report/data/verify_colab_receipts.py --root "$HOME/amidst"`。驗證器逐一核對 ZIP、解壓檔、原始狀態與配對鍵，另查 WP5 舊 ZIP 和 v3.1 清單內的每個檔案。路徑、大小與雜湊見[回件清單](colab_receipts.json)。保留原始回件才能核對當次延遲。只重建比較表可直接使用下節的固定來源。

- Qwen 全量採 1,792 筆有效回答。原本同名的 HTTP 404 回件留在 `failed/`，僅供追查。
- [WP5 兩批 L4 先導](https://github.com/Polalalabear/amidst/pull/546)分開保存。v1 的 DP1、DP3 皆走規則備援。書面紀錄 S53 引用 v3.1，Qwen 與 Llama 各有 72/72、59/72 步由模型作答，Llama 的 DP3 有 11 次無效回答轉備援。這是作答覆蓋，兩批都未評正確率。[正式 OpenAI 執行](https://github.com/Polalalabear/amidst/issues/93#issuecomment-6941051090)另列。

### 重產跨模型資料

```bash
python3 report/data/build_cross_model.py --fetch --check
python3 report/data/build_cross_model.py --inputs "$SOURCE_DIR" --check
```

`--fetch` 透過 `gh api` 讀固定 GitHub blob。離線模式先將 SOURCE_DIR 設為來源目錄，再從來源索引的 `file` 欄找輸入檔名。若本機 Git 已包含各固定提交，可在指令中省略來源旗標。省略 `--check` 即重新輸出 CSV 與彙總 JSON。生成程式以標準函式庫核對輸入雜湊，再由凍結計數及分母計算秒數和比例。舊資料包和報告自動產圖仍走各自既有入口。

## 重產

```bash
python3 report/data/build_data.py          # 重建本資料包（只用標準函式庫）
python3 report/data/build_data.py --check  # 檢查已提交的檔案與重建結果一致
python report/paper/build_paper.py         # 重建資料包、報告圖與 .docx（需 python-docx、matplotlib）
```

`build_data.py` 讀取 `main` 上已合併的實驗紀錄（`docs/evaluation/`、`docs/operations/`、`scripts/evaluation/e3_f4_run.py` 的設定、交付規格 §3.4 的裁定原文）。每個數字都經 `cite()` 檢查來源檔案確實含有該段原文，或經表格列解析取得，並記下行號；來源文件改動後原文對不上時，建置會失敗，不會悄悄產出舊數字。

## 檔案

| 檔案 | 內容 |
| --- | --- |
| `group_results.csv` | 各實驗逐組彙總：段數、K、跟對率、錯人秒、其中錯鏡秒、失聯秒、盲區誤鎖秒、決策點正確數／總數、top-1／top-3、來源檔案與行號 |
| `hard_scenario_per_segment.csv` | 困難劇本 16 段 × 各組逐段結果（73 列：前 9 段 5 組、後 7 段 4 組） |
| `e8_single_point.csv` | 資訊分級實驗第一部分：模型 × 資訊級別的多數決答對點數（/116），含規則底線與依預登 `NO_SEED` 規則的主組 |
| `hypotheses.csv` | 每個預登假設的比較、指標、估計、區間、p 值、校正與判定 |
| `e6_components.csv` | 去錨定實驗 P1／P2 的四個元件（估計、符號翻轉 p、97.5% 區間） |
| `latency.csv` | 各決策器延遲（平台另列） |
| `costs.csv` | 付費 API 費用並列 ApiGuard 帳本估計、D413 平台對帳、剩餘額度與對帳後的 E8b 支出 |
| `scoring_definitions.json` | 評分口徑（tick 分類、指標、分母、判定用語、評分器 SHA-256） |
| `hardware_versions.json` | 各實驗的平台、GPU、模型、版本、偵測器權重與評分器 SHA-256 |
| `evidence_index.csv` | LOCAL 證據的相對路徑與 SHA-256、能否重建 |
| `number_sources.csv` | 每個數字 → 來源檔案:行號 → 原文片段 |
| `datapack.json` | 同上，鍵值形式（`values.<key> = {value, source}`），報告產生程式從這裡取數 |
| `e8_vega_results.json` | 視覺輪巡實驗結果（`report.e8_vega_results.v1`，`status: COMPLETE`，最終為第二輪），由實驗流程產生；`build_data.py` 只讀不改，數字以 JSON 指標記出處（`report/data/e8_vega_results.json:/r2/...`） |
| `e8_vega_per_case.csv` | 視覺輪巡實驗第二輪：3 段 × 4 組（同時點 B1、5 Hz B1、1 Hz Vega、0.6 s 週期 Vega）與合計列；另有換看圖模型兩組（`run=e8b`） |

### 換看圖模型（E8b）在哪裡

結果在 `e8_vega_results.json` 的 `e8b` 鍵（OpenAI `gpt-6.1-terra`、本機 Qwen2.5-VL-7B；沿用視覺輪巡第二輪的 3 段與題目）。**單點選人／離線評分，不是追蹤閉迴路。** 資料包以實驗代號 `E8B` 列入 `group_results.csv`（每秒跟對率，1 Hz、假設答案即時送達）、`hypotheses.csv`（單次選人 P1、停止規則判定、擴跑門檻）、`latency.csv`（其中 Qwen 過期次數是排程模擬，非實跑觀察）、`costs.csv`、`evidence_index.csv`、`hardware_versions.json`、`number_sources.csv`／`datapack.json`，以及 `e8_vega_per_case.csv`（`run=e8b`；逐段只有跟對率，其餘欄位結果檔未列）。E8b 的原始輸出與評分檔已在 2026-11-30 本機清理時刪除（[刪除紀錄（併入清理帳本 D448 節）](../../docs/index/CLEANUP_LEDGER.md) §3.5），`evidence_index.csv` 只存雜湊；API 帳本有封存副本。

海報與簡報的費用出處見 [`costs.csv`](costs.csv)。`build_data.py` 從 E6 執行紀錄與 E8b 結果生成這張表。各組結果見 `group_results.csv`，E8 單點見 `e8_single_point.csv`，E7 逾期與格式退回見 `latency.csv`。

## 評分口徑（摘要，完整定義見 `scoring_definitions.json`）

- 每個 tick（200 ms）依顯示的鏡頭與框分類：`CORRECT`（框中心在正解框內或 IoU ≥ 0.3）、`WRONG_PERSON`、`WRONG_CAMERA`、`LOST`、`FALSE_LOCK`（目標全部不可見仍顯示某人）。
- 跟對率＝`CORRECT`／目標可見 tick；錯人秒＝（`WRONG_PERSON`＋`WRONG_CAMERA`）× 0.2 s，錯鏡秒另列；盲區誤鎖秒不計入可見分母。
- 決策點正確：評估窗內至少一個 `CORRECT` 且沒有錯人或錯鏡 tick；K=3 取多數決。
- 判定用語只有：成立（SUPPORTED）、不成立（NOT_SUPPORTED）、無法判斷（INCONCLUSIVE）、探索性（EXPLORATORY）；資訊分級實驗的設計主組閉迴路記為「未檢定」。
- 評分器 `src/amidst/evaluation/e3_scoring.py`，SHA-256 `acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08`。

## 推導與未取得的數字

- 換看圖模型的 `group_results.csv` 錯人秒由 `wrong_person_only_s`＋`wrong_camera_s` 相加得到（與 fig12 同一算法），不是結果檔直接寫出的欄位。
- 去錨定實驗的 `dp_correct` 由來源列的 `full_track_dp_acc` × 48 四捨五入得到（例如 B1 0.7083 → 34/48），不是來源直接寫出的計數。
- 去錨定實驗與資訊分級實驗的逐段（逐案）數字只在 LOCAL verdict 檔中，main 上沒有逐段表，`hard_scenario_per_segment.csv` 只收困難劇本對照實驗；其餘寫「未取得」。
- 平台對帳值無法拆出各實驗單獨的費用（`UNKNOWN`）。
- 資訊分級實驗的設計主組（`laya_typed@L1`，55/116）沒有閉迴路紀錄。

## LOCAL 產物

原始影像、逐 tick 紀錄、模型輸出、權重與 Ground Truth 不進 git，只在 `evidence_index.csv` 列出 `local/…` 相對路徑與 SHA-256。

2026-11-30（#854）依[刪除紀錄（併入清理帳本 D448 節）](../../docs/index/CLEANUP_LEDGER.md)與本機現況更新了「能否重建」欄：已刪除或找不到的檔案不再寫成可重建，另加一列 E3 GT 重建檔（非原檔）。「檔案仍在」是 2026-11-30 在 Mac 上核對的狀態，產生程式不讀本機檔案。已提交的 `report/paper/` docx、LaTeX 與 PDF 沒有重產，附錄的 LOCAL 證據表仍是更新前的文字；下次重產論文才會同步。

## 七項成果
原檔：report/data/成果摘要.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. E3 依附整合的 16 段困難劇本，B1 75.9%、A2 66.5%。 [F4 正式結果](../../docs/operations/F4_E3_REPORT_658.md)
2. E5 模擬即時 AO-L 的 186 次呼叫有 98 次過期。 [E5 結果](../../docs/operations/E5_REPORT_20261123.md)
3. E6 正式比較的 P1 無法判斷、P2 不成立。 [執行紀錄](../../docs/evaluation/E6_EXECUTION_RECORD_V1.md)
4. E7 當時的設計下 laya_text／laya_typed 跟對率為 49.3%／54.1%。 [錯誤拆分](../../docs/evaluation/E7_LAYA_ANALYSIS_20261128.md#1-錯誤秒數拆分e3-16-段可見-8256-s)
5. E8 設計指定 L1 為 55/116；該組未跑閉迴路，H2 未檢定。 [D424 裁定](../../docs/specs/report-delivery/README.md)
6. Vega r2 觸發事前停止準則（STOP）。 [Vega 結果](e8_vega_results.json)
7. E8b 雲端 102/119、本機 46/119，為三段 1 Hz 離線單點評分。 [E8b 與硬體](../../docs/evaluation/e8-visual-patrol/README.md#e8b-模型對照與重評)

## F5 草稿中可引用的 E3 與 E5 結果
原檔：report/agent-versus-rules/F5_PAPER_DRAFT.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. E3 有 16 段、68 決策點；B1 跟對率 75.9%、A2 66.5%，錯人 114.0→243.8 s。 [F4](../../docs/operations/F4_E3_REPORT_658.md)
2. E5 AO 65.1%、AO-L 24.8%，AO-L 98/186 答案過期。 [E5](../../docs/operations/E5_REPORT_20261123.md)
3. AO-L 歸零近似重播跟對率 57.41%。 [#732](../../docs/operations/EXP_RUN_732_20261127.md)
4. H4 的 33 點來自擴充語料和圖材宣告，37 點來自 F4 計分與 E5 預登；兩者逐點對應 `UNKNOWN`。 [語料](../../docs/evaluation/e3-corpus/README.md) [F4](../../docs/operations/F4_E3_REPORT_658.md) [E5 預登](../../docs/evaluation/E5_PREREGISTRATION_20261123.md)
5. E5 H8a／H8b／H8d 不成立、H8c 無法判斷。

## E6 正式組 CSV 對照
原檔：report/data/e6_formal_results.csv（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 12 段／48 決策點的結果在 [group_results.csv](group_results.csv) 的 E6 新劇本各組。
2. `in_holm`、`visible_dp_acc`、`full_blind_dp_acc` 與 D406 敏感度列用 [E6 執行紀錄](../../docs/evaluation/E6_EXECUTION_RECORD_V1.md#r3-指標預登-3每組-12-段家族彙總agent-組-k3) 的 R3。
3. `single_dp_acc` 未執行（X12）；S3／S4 未計算（X13）。
4. `TRUE_DEPARTURE` 無樣本（X2）；可見、全盲組各有 43、5 點。
5. P1 `INCONCLUSIVE`、P2 `NOT_SUPPORTED`；NO_IMAGE 與 NO_SPATIAL 為探索性消融，未進 Holm。 [假設](hypotheses.csv)

## E7 錯誤拆分與逾期
原檔：report/data/e7_laya_results.csv（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 16 段可見分母為 825.6 s。
2. laya_text 錯鏡 280.8 s、同鏡錯人 94.4 s。
3. laya_typed 錯鏡 254.0 s、同鏡錯人 69.8 s。 [逐組結果](group_results.csv)
4. 兩組過期分別為 55/601、50/602，格式退回率均為 0。 [逾期與格式資料](latency.csv)

## E8 r1 單點與閉迴路
原檔：report/data/e8_r1_results.csv（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 28 段、116 個單點決策。
2. `laya_typed@L1` 原評分 56/116，D424 依設計重評 55/116。#785 評分器原選 L2 為 57/116。 [單點結果](e8_single_point.csv)
3. 探索性閉迴路的跟對率為 B1 75.34%、加入 `laya_typed@L2` 53.89%。 [逐組結果](group_results.csv)
4. laya B／C 重播延後，設計主組 L1 的 H2 未檢定。 [判定](hypotheses.csv)
