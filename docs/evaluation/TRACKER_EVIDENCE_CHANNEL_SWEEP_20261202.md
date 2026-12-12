# 證據通道掃描：模擬答案品質 × 追蹤器的操作範圍圖（#884，2026-12-02）

> **模擬證據通道，不是模型能力。** 答案是依預登模型產生的隨機數（只用「是不是目標」一個位元），不是任何實際模型的輸出；不宣稱任何實際模型通過。

## 結論（五句）

1. 在 409 次重播、99 格裡，**只有「完美答案＋覆蓋 1.0＋延遲 0」一格通過 Baseline 判準**（跟對率 75.72%，與 N3-oracle-full 逐位元相同）；其餘 98 格都「部分」，**C3（跟對率 ≥ 73.34%）在這 98 格全部沒過**；C4、C5 在所有格都過，C1 只在 7 格（AUC 0.6–0.7 的低品質格）、C2 只在 1 格（AUC 0.6）沒過。
2. 就算品質同 N5、答案完整且立即（S：AUC 0.93、覆蓋 1.0、延遲 0），跟對率只有 68.85%；AUC 0.98 也只到 72.28%，測試值中只有 1.00 通過，所以**瓶頸不只在覆蓋與延遲，答案品質本身也不夠**。
3. 從 R0（N5／N3 實測設定）單獨改善任一量都不過；依一維單軸最大增幅排序為延遲（+13.92 pt，p50 8.1 s → 0 s：52.4% → 66.4%）、AUC（+2.04 pt）、覆蓋（+1.01 pt）；二維圖 A、B、C 在主門檻 τ = 0.5 下的可行區域只有 (AUC 1.0、覆蓋 1.0、延遲 0) 一角。
4. 順序一致率、ECE 幾乎不影響（68–70%）；錯誤持續性 κ 從 0 到 0.75 讓 S 從 68.8% 降到 65.8%；排隊（每秒 1 次呼叫）讓 R0 降到 44.8%、S 降到 49.7%（對照真實 N3-queue 44.62%）。
5. 模擬 R0（52.44%）與真實 N3 主組（51.54%）差 0.9 個百分點（< 5，跟對率差未觸發預登警示）；所有結論限於這個通道模型，後續是否做新場景測試集、公開資料集、8791 即時實跑由協調者裁定。

## 範圍與依據

- 預登（凍結，SHA-256 `55e54965…`，D487）：[PREREG_FROZEN.md](tracker_evidence_channel_sweep_20261202/PREREG_FROZEN.md)；格點、門檻、判準未改。
- 程式：`scripts/evaluation/evidence_channel_sim.py`（不碰 GT 的模擬數學）、`tracker_evidence_sweep.py`（評分端：SimSource、格點、閘門、重播）、`tracker_evidence_sweep_report.py`／`_figures.py`（彙整與圖）；測試 `tests/evaluation/test_evidence_channel_sweep.py`（35 條，每個關卡與 D515 修正都有反例）。`tracker_n1.py`、`tracker_n3.py` 等凍結檔未改，雜湊相符（G3）。
- 資料（描述性、探索性）：同一批 28 段、16 家族、E3 GT 為重建檔（`gt_pinned_to_e8_r1: false`）、無多重比較校正；身分 `UNCONFIRMED`；0 USD（G7 帳本列數不變，涵蓋整場 sweep）。
- 摘要數據：[`tracker_evidence_channel_sweep_20261202/`](tracker_evidence_channel_sweep_20261202/)：`fit.json`、`gates.json`、`cells.json`（每格參數、重複點估計、家族區間、C1–C5、可行／安全標記）、`cells_tau0.2.json`（D515 K 集）、`summary.json`、`figures/`（圖檔不承諾逐位元重產）。

## 閘門（看效果數字之前）

G0a–G0d 過（pack 2,872 檔、Baseline 重播 28/28、Baseline 加總＝E8 r1、E3 16 段＝F4 報告）；G1 完美＋覆蓋 1＋延遲 0 與 N3-oracle-full 的輸出列與信念逐位元相同（跟對率 75.72%、失聯 243.2 s、錯人 21.4 s、盲區誤鎖 17.2 s）；G2 覆蓋 0 等於 N1；G3 凍結檔雜湊相符；G4 每個重播的 A2–A7、A10 0 失敗（409 個）；G5 五個格點兩次重播相同；G6 擬合在任何重播前完成；G7 帳本不變。G8：R0 單次重播約 100 s、S 約 17 s，409 次共 119 分鐘（4 程序）；未啟動縮減階梯。

## 擬合

參照點收斂（m=1.938、c=1.117、ρ=0.735、w=0.169；N_test 上 AUC 0.928、ECE 0.016、一致率 0.761、作答率 0.847）。**INFEASIBLE：ECE 0.20**（c 到 400 仍只達 0.16），已從掃描移除；一致率 0.55 與 0.65 皆收斂（預登預期可能 INFEASIBLE，實際沒有）。

## 結果

跟對率（%，重複平均；Baseline 75.34、C3 門檻 73.34）。「過」＝可行（C1–C5 全過且每個重複都過）。

| 軸（其餘固定在基準） | 測試值 → 跟對率 | 過 |
| --- | --- | --- |
| R0：AUC | 0.6 42.3、0.7 47.0、0.8 49.5、0.85 49.9、0.9 51.6、0.93 52.4、0.96 53.6、0.98 53.8、1.0 54.5 | 無 |
| R0：覆蓋 | 0 42.2（＝N1）、0.2 45.6、0.4 48.5、0.5 49.1、0.6 49.8、0.7 51.1、0.803 52.4、0.9 52.4、1.0 53.4 | 無 |
| R0：延遲 p50 | 0 66.4、1 62.2、2 60.3、4 56.8、8.1 52.4、12 48.9、16 46.9 | 無 |
| R0：延遲形狀 | ratio 1.0 51.5、4.0 53.0 | 無 |
| S：AUC | 0.6 49.2、0.7 56.1、0.8 62.2、0.85 65.0、0.9 68.3、0.93 68.8、0.96 71.8、0.98 72.3、**1.0 75.7** | 只有 1.0（臨界值夾在 0.98 與 1.0 之間；安全可行） |
| S：ECE | 0 69.5、0.016 68.8、0.05 69.6、0.1 70.0、0.2 INFEASIBLE | 無 |
| S：順序一致率 | 0.55 68.1、0.65 69.5、0.766 68.8、0.9 68.7、0.95 69.2、1.0 69.5 | 無 |
| S：κ | 0 68.8、0.25 68.7、0.5 67.6、0.75 65.8 | 無 |
| S：覆蓋 | 0.2 51.8 … 0.803 66.4、0.9 68.1、1.0 68.8 | 無 |
| S：延遲 p50 | 0 68.8、1 64.2、2 62.2、4 58.5、8.1 53.4、12 50.6、16 48.7 | 無 |

- 二維圖（`figures/map_A|B|C.png／.svg`）：A（覆蓋×延遲，AUC 0.93）最佳 69.6%（覆蓋 1.0、延遲 0），無可行格；B（AUC×延遲，覆蓋 1.0）與 C（AUC×覆蓋，延遲 0）只有 (AUC 1.0、延遲 0、覆蓋 1.0) 可行且安全可行（75.7%）。覆蓋 < 0.5 的格標 †（below_N3_coverage_gate）。一維圖 `figures/one_d_R0|S`。
- 「安全」：錯人＋盲區誤鎖秒與 Baseline 的差，16 家族 95% 區間上界在 96 格 < 0、3 格 > 0（AUC 0.6 覆蓋 1.0；AUC 0.7 覆蓋 0.4；AUC 0.7 覆蓋 0.803，皆延遲 0）；多數格的問題只是跟對率沒補到 Baseline −2 點。
- 對 N1（D1、D2）：91 格 `IMPROVEMENT_EVIDENCE`、7 格方向一致但未構成證據、1 格（覆蓋 0＝N1 本身）沒有改善；優於 N1 不等於過 Baseline。
- 重複間變異（跟對率標準差）：S 0.018、R0 0.011（5 次重複）；家族區間另見 `cells.json`。
- **queue 描述點**：R0-queue 44.8%（measured 52.4%），S-queue 49.7%（measured 68.8%）；排隊使同題平均晚到 24.3 s（R0）／36.9 s（S），逾窗 LATE_DROPPED 平均 621／800 個；真實 N3-queue 為 44.62%。不計入操作範圍判讀。
- 表面效度：R0 52.44%、失聯 448.1 s、錯人＋盲區誤鎖 112.6 s，對真實 N3 主組 51.54%（差 0.9 個百分點）。

## K 集補充（τ = 0.2，預登 §5 P-1／D515）

依預登 §5 P-1（`#880` `N3-LOFO` 16/16 選 `τ = 0.2`）與 D515 審查裁定，補跑 45 格 K 集（R0、S、地圖 A／B 格點，各 3 次重複，0 USD），結果存於 `cells_tau0.2.json`，與主組 `τ = 0.5` 並列呈現、不取代主組判定：

- **45 格中 7 格通過 Baseline 判準（`EFFECTIVE`）、6 格達安全可行（`safe_feasible`）**：包括 `S`（AUC 0.93、覆蓋 1.0、延遲 0：跟對率由 69.59% 升至 **79.58%**，錯人＋盲區誤鎖 115.8 s）、`AUC 0.93 × 覆蓋 0.803／0.60 × 延遲 0`、`AUC 0.90 × 覆蓋 1.0 × 延遲 0`，以及 `AUC 1.0 × 延遲 0／2 s`（`延遲 4 s` 可行但未達安全可行）。
- **R0（實測延遲 p50 8.1 s）**：跟對率由 53.15% 升至 **67.49%**，錯人＋盲區誤鎖由 112.1 s 增至 211.1 s，仍為 `PARTIAL`（未過 C3）。
- 讀法：放寬顯示門檻至 `τ = 0.2` 在**零延遲或極低延遲**下可大幅開啟安全可行區，但實測雲端延遲（8.1 s）下仍無法通過 C3。

## 預登與實作的差異（誠實聲明）

1. 一維格點依參數去重是 **57 格**，不是預登寫的 59（R0 延遲 0＝S 覆蓋 0.803、R0 覆蓋 1.0＝S 延遲 8.1 是同一格）；總格數 100（預登 102），實際重播 409 次（99 格；預登約 440 含閘門）。格點值未改，測試照實際計數。
2. 預登 §6.1「佇列空且 L=0 時 queue 與 measured 到達相等」只在單次呼叫成立；每對兩次呼叫時第二次排 1 s 名額、晚 5 tick。測試照實際行為寫。
3. 預登檔放在資料夾內的 `PREREG_FROZEN.md`（內嵌進本文件會改變雜湊）。
4. `SimSource` 另把標籤類別當 κ 的分組鍵傳給模擬模組（預登 §2.6 定義的 h 分組）；κ = 0 的主組不受影響，追蹤器收到的記錄沒有標籤（class 恆為 `SIM`）。

## 限制

見預登 §10；補充：LR 規則是 `lr_raw`（非 N3 主組 K 表）；AUC 是 T 對全部非 T 的合併值；一維與二維格點是 measured 模式；3 次（二維）／5 次（一維）重複；`scripts/check_architecture_guard.py` 在 clone 中因找不到 base ref `origin/codex/q1q5-staging` 而失敗（未改動前同樣失敗，非本變更造成）。

## 重現與 LOCAL 產物

```bash
PYTHONPATH=src python scripts/evaluation/tracker_evidence_sweep.py --entry fit --out docs/evaluation/tracker_evidence_channel_sweep_20261202
PYTHONPATH=src python scripts/evaluation/tracker_evidence_sweep.py --entry gates --pack local/evidence/e8-pack-20261128/pack \
  --mac-index local/evidence/e8-pack-20261128/mac_index.json --gt-dir local/evidence/e3-gt-rebuilt-20261130 --gt-dir local/evidence/e6-formal-20261127 \
  --allow-rebuilt-gt --f4-report local/evidence/f4-658-20261122/report.json --ledger local/evidence/api-usage/usage.jsonl \
  --local local/evidence/tracker-evidence-sweep-20261202 --out docs/evaluation/tracker_evidence_channel_sweep_20261202
# --entry sweep（同參數加 --workers 4）、--entry report（--local 與 --out）
```

LOCAL：`local/evidence/tracker-evidence-sweep-20261202/cells/<cell>/rep<k>.json`（409 個，逐段計數與雜湊，可決定性重產）、`b1_counts.json`、`n1_counts.json`、`gate_cells/`。

（Claude Sonnet 5.5，#884 執行子 session）
