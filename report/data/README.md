# 實驗數據資料包（`report/data/`）

> **第一次看？先讀 [成果摘要](成果摘要.md)**：用白話說明要解決的問題、做了哪七個實驗（第七個是換看圖模型的補充實驗）、各自證明了什麼，以及對系統設計的意義（約兩頁，不需要先懂實驗代號）。以下是給要查數字或重建資料包的人看的技術說明。

專題書面報告（`report/paper/`）引用的全部實驗數字。規格見 [`docs/specs/REPORT_DELIVERABLE_SPEC.md`](../../docs/specs/REPORT_DELIVERABLE_SPEC.md) §3。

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
| `costs.csv` | 付費 API 費用：ApiGuard 帳本估計（上界）與平台對帳值並列，不合併 |
| `scoring_definitions.json` | 評分口徑（tick 分類、指標、分母、判定用語、評分器 SHA-256） |
| `hardware_versions.json` | 各實驗的平台、GPU、模型、版本、偵測器權重與評分器 SHA-256 |
| `evidence_index.csv` | LOCAL 證據的相對路徑與 SHA-256、能否重建 |
| `number_sources.csv` | 每個數字 → 來源檔案:行號 → 原文片段 |
| `datapack.json` | 同上，鍵值形式（`values.<key> = {value, source}`），報告產生程式從這裡取數 |
| `e8_vega_results.json` | 視覺輪巡實驗結果（`report.e8_vega_results.v1`，`status: COMPLETE`，最終為第二輪），由實驗流程產生；`build_data.py` 只讀不改，數字以 JSON 指標記出處（`report/data/e8_vega_results.json:/r2/...`） |
| `e8_vega_per_case.csv` | 視覺輪巡實驗第二輪：3 段 × 4 組（同時點 B1、5 Hz B1、1 Hz Vega、0.6 s 週期 Vega）與合計列；另有換看圖模型兩組（`run=e8b`） |

### 換看圖模型（E8b）在哪裡

結果在 `e8_vega_results.json` 的 `e8b` 鍵（OpenAI `gpt-6.1-terra`、本機 Qwen2.5-VL-7B；沿用視覺輪巡第二輪的 3 段與題目）。**單點選人／離線評分，不是追蹤閉迴路。** 資料包以實驗代號 `E8B` 列入 `group_results.csv`（每秒跟對率，1 Hz、假設答案即時送達）、`hypotheses.csv`（單次選人 P1、停止規則判定、擴跑門檻）、`latency.csv`（其中 Qwen 過期次數是排程模擬，非實跑觀察）、`costs.csv`、`evidence_index.csv`、`hardware_versions.json`、`number_sources.csv`／`datapack.json`，以及 `e8_vega_per_case.csv`（`run=e8b`；逐段只有跟對率，其餘欄位結果檔未列）。E8b 的原始輸出與評分檔已在 2026-11-30 本機清理時刪除（[刪除紀錄](../../docs/index/LOCAL_DELETION_RECORD_20261130.md) §3.5），`evidence_index.csv` 只存雜湊；API 帳本有封存副本。

同目錄的 `e6_formal_results.csv`、`e7_laya_results.csv`、`e8_r1_results.csv`、`api_cost_summary.csv` 屬海報與簡報流程（見 [`report/README.md`](../README.md)）。本資料包不讀也不改前三個；`api_cost_summary.csv` 其餘列手寫，`build_data.py` 只維護末尾的 E8b 列。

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

2026-11-30（#854）依[刪除紀錄](../../docs/index/LOCAL_DELETION_RECORD_20261130.md)與本機現況更新了「能否重建」欄：已刪除或找不到的檔案不再寫成可重建，另加一列 E3 GT 重建檔（非原檔）。「檔案仍在」是 2026-11-30 在 Mac 上核對的狀態，產生程式不讀本機檔案。已提交的 `report/paper/` docx、LaTeX 與 PDF 沒有重產，附錄的 LOCAL 證據表仍是更新前的文字；下次重產論文才會同步。
