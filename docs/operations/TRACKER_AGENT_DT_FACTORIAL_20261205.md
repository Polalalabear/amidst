# #948｜OpenAI Agent × Digital Twin 同條件 2×2 消融（T2）

> 同一批 28 段合成影像，固定本機 Re-ID、追蹤器、候選發問與 OpenAI 實測回覆時序。新增 API 成本為 USD 0。

## 結果

### 顯示門檻 τ = 0.2

兩項都開相對本機 Re-ID 基礎組，召回率由 **74.72%** 變為 **76.44%**，鎖定錯誤率由 **15.67%** 變為 **10.05%**。召回率交互作用為 **+1.56 [-3.39, +7.81] pp**，鎖定錯誤率為 **-0.09 [-4.67, +3.71] pp**。

| 組別 | 召回率 | 可見時錯人／錯鏡 | 誤報率 | 可見時失聯 | 鎖定錯誤率 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 本機 Re-ID | 74.72% | 11.56% | 29.60% | 13.72% | 15.67% |
| 本機 Re-ID ＋ DT | 72.73% | 11.06% | 26.43% | 16.20% | 14.57% |
| 本機 Re-ID ＋ OpenAI | 76.86% | 8.44% | 20.71% | 14.70% | 11.24% |
| 本機 Re-ID ＋ OpenAI ＋ DT | 76.44% | 8.33% | 15.86% | 15.23% | 10.05% |

成對效果以百分點表示，方括號內為 95% 家族 bootstrap CI。負的鎖定錯誤率差值代表錯鎖減少。

| 效果 | 召回率（pp） | 鎖定錯誤率（pp） |
| --- | ---: | ---: |
| Agent 效果（無 DT） | +2.15 [-0.08, +3.70] | -4.43 [-6.05, -0.12] |
| Agent 效果（有 DT） | +3.71 [-0.96, +9.76] | -4.52 [-9.94, +0.14] |
| DT 效果（無 Agent） | -1.98 [-8.01, +3.16] | -1.11 [-7.23, +4.98] |
| DT 效果（有 Agent） | -0.42 [-4.97, +2.61] | -1.19 [-3.65, +2.79] |
| Agent 平均主效應 | +2.93 [-0.46, +5.97] | -4.48 [-7.74, +0.00] |
| DT 平均主效應 | -1.20 [-5.88, +1.77] | -1.15 [-5.40, +3.44] |
| Agent × DT 交互作用 | +1.56 [-3.39, +7.81] | -0.09 [-4.67, +3.71] |

本門檻下，五個指標的交互作用區間都涵蓋零。固定排程時，有 Agent 組開啟 DT 的召回率從 76.86% 變為 76.44%。#929 在允許重選發問對象的設計中得到 79.69%，因此兩者估計的是不同條件下的效果。[#929 DT 先導](https://github.com/Polalalabear/amidst/pull/929)

### 顯示門檻 τ = 0.5

兩項都開相對本機 Re-ID 基礎組，召回率由 **65.94%** 變為 **68.48%**，鎖定錯誤率由 **11.33%** 變為 **7.06%**。召回率交互作用為 **+1.76 [-2.64, +7.46] pp**，鎖定錯誤率為 **+0.75 [-4.47, +5.40] pp**。

| 組別 | 召回率 | 可見時錯人／錯鏡 | 誤報率 | 可見時失聯 | 鎖定錯誤率 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 本機 Re-ID | 65.94% | 8.40% | 21.27% | 25.65% | 11.33% |
| 本機 Re-ID ＋ DT | 64.55% | 8.11% | 19.22% | 27.34% | 10.64% |
| 本機 Re-ID ＋ OpenAI | 68.11% | 5.34% | 12.62% | 26.55% | 7.00% |
| 本機 Re-ID ＋ OpenAI ＋ DT | 68.48% | 6.18% | 10.01% | 25.34% | 7.06% |

成對效果以百分點表示，方括號內為 95% 家族 bootstrap CI。負的鎖定錯誤率差值代表錯鎖減少。

| 效果 | 召回率（pp） | 鎖定錯誤率（pp） |
| --- | ---: | ---: |
| Agent 效果（無 DT） | +2.17 [+0.09, +3.46] | -4.34 [-6.40, -0.03] |
| Agent 效果（有 DT） | +3.93 [-0.17, +9.84] | -3.58 [-8.35, +0.06] |
| DT 效果（無 Agent） | -1.39 [-6.32, +2.06] | -0.69 [-7.28, +5.92] |
| DT 效果（有 Agent） | +0.37 [-2.06, +2.73] | +0.06 [-1.96, +2.94] |
| Agent 平均主效應 | +3.05 [+0.48, +6.07] | -3.96 [-6.28, +0.01] |
| DT 平均主效應 | -0.51 [-3.53, +1.02] | -0.32 [-4.59, +4.11] |
| Agent × DT 交互作用 | +1.76 [-2.64, +7.46] | +0.75 [-4.47, +5.40] |

本門檻下僅可見時失聯的交互作用區間未跨零，其差值為 −2.90 pp（95% CI −6.03 至 −0.72 pp）。

### 歷史參照

| 組別 | 召回率 | 可見時錯人／錯鏡 | 誤報率 | 可見時失聯 | 鎖定錯誤率 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 75.34% | 11.94% | 36.44% | 12.70% | 17.53% |
| N1 | 42.20% | 9.14% | 12.13% | 48.66% | 9.82% |

完整結果含每格 95% CI、五項指標的成對差值與 CI、各家族分子分母及逐段列 SHA-256。
[結果資料](../../report/tracker/data/agent-dt-factorial/summary.json)

[簡報圖 PNG](../../report/figures/fig_tracker_agent_dt_factorial.png) · [向量圖 SVG](../../report/figures/fig_tracker_agent_dt_factorial.svg)

## OpenAI API 與 Proposal B

| 證據 | 實測規模與延遲 | 費用與評估方式 |
| --- | --- | --- |
| 本消融的 OpenAI N5 原設定（`gpt-6.1-terra`、`detail=high`、每對交換兩次） | 歷史 3,584 次成功呼叫與 1 次遭拒，每次 API p50/p95 6.75/15.28 s。固定表段內到達 867/1,375 對，重播按 5 Hz 到達的 p50/p95 7.2/16.6 s。 | 歷史 ApiGuard 費用估計 USD 4.707397。四格與兩門檻重播新增 USD 0。 |
| Proposal B 的 OpenAI 實測（同模型 `detail=low`、每對一次） | 正式 160/160 對有效，單對 API p50/p95 2.05/3.30 s。相同 160 對的 N5 兩次設定為 7.11/16.91 s。 | 歷史 ApiGuard 記錄 USD 0.121145／180 筆，含前置檢查。正式取樣每百對 USD 0.0569，N5 同題每百對 USD 0.2479。 |
| Proposal B 帶回追蹤與 Integrated v2 | #937 的 28 段追蹤混用 160 對實測 LR 與縮放延遲；#940 的 Integrated v2 使用 N5 快取回答、按 0.2645× 縮放時序，並疊加 DT 或平滑。 | 兩者是獨立的離線情境。延遲縮放及圖上的推估花費無法證明全量真實 Proposal B 部署結果。 |

固定表有 **1,375** 對套用本機暫時 LR。OpenAI 段內涵蓋 **63.05%**，另有 162 對於段末後到達、346 對缺快取、0 對其他未採用。小於裁切門檻的 51 個候選排除於詢問分母。

#937 的實測樣本與 T2 固定表重疊 **140/1,375** 對，其中 **106** 對在 T2 的 N5 時序段內到達。覆蓋原 N5 快取支援範圍還差 **889** 對，覆蓋全部固定詢問則還差 **1235** 對。全量補跑由 #950 另行追蹤。

[N5 實測紀錄](../evaluation/TRACKER_N5_CLOUD_20261201.md) · [#937 Proposal B 實測](https://github.com/Polalalabear/amidst/pull/937) · [#940 Integrated v2](https://github.com/Polalalabear/amidst/pull/940) · [#950 全量補跑](https://github.com/Polalalabear/amidst/issues/950)

## 方法

- 28 段、16 家族、5 Hz，共 7,058 ticks（1,411.6 秒）。其中目標可見 5,450 ticks（1,090.0 秒）、盲區 1,608 ticks（321.6 秒）。E3 16 段用重建 GT，E6 12 段用凍結原 GT。追蹤及證據排程完成後才開啟 GT。
- 四格共用 N3-L 追蹤器、相同輸入、OSNet-AIN 離線分數、兩路證據鍵及顯示邏輯。從原版無 DT 的 N3-L ＋ OpenAI 凍結候選詢問、即時本機 LR、雲端 LR 及每對回答到達 tick。Agent 開啟時，段內到達的雲端 LR 按原窗口覆寫同鍵本機 LR，從發問 tick 回溯更新信念。關閉時，同一候選仍套本機 LR。早先已發布的顯示列維持其當時的因果資訊。
- DT 開啟時，直接沿用 #929 的 v3.1 有向鏡頭圖、2.5 m/s 步速軟權重、1.5 m 容差與 0.05 escape floor。回溯快照含 DT anchor；步速和圖邊只用於權重。身分維持 `UNCONFIRMED`，實體通行性為 `UNKNOWN`。
- τ = 0.2、0.5 分開呈現。兩個門檻下同組的信念與收件紀錄雜湊必須一致。Baseline 是同批既有規則輸出，N1 是同批追蹤骨架主組（τ = 0.5），兩者另列供參照。
- 召回率、錯人含錯鏡、失聯皆除以可見 ticks。誤報率以盲區 ticks 為分母。鎖定錯誤率即錯人含錯鏡加誤報，除以全片 ticks。報告的差值為百分點（pp）。CI 以 16 家族為群集，對所有組別同時有放回抽樣 2,000 次（seed 660），逐次先累加分子及分母再算率。交互作用＝有 DT 時的 Agent 效果減去無 DT 時的 Agent 效果。
- 主要估計限於從無 DT 的 OpenAI 路徑凍結的發問。換成由 DT 或純本機追蹤器自行挑詢問時，雲端涵蓋與本機 Re-ID 套用位置都可以改變。#917 的動態本機組、#929 的動態 DT 組、#940 的整合組回答各自的不同問題。同批合成場景上的區間只提供探索性的不確定性範圍，未校正多重比較。新場景、全量 Proposal B 回覆及線上部署尚待驗證。

## 重現

由 scratch clone 根目錄執行，`EVIDENCE` 指向既有 `local/evidence`，`SCRATCH` 指向獨立工作目錄。凍結 DT 腳本可從 #929 的確切提交取得，由入口驗證完整 SHA-256。

```bash
gh api 'repos/Polalalabear/amidst/contents/scripts/evaluation/tracker_dt_softprior_pilot.py?ref=3c7c5d19bdb1851d87f58bbabb615a1c03c51224' \
  -H 'Accept: application/vnd.github.raw+json' > "$SCRATCH/tracker_dt_softprior_pilot.py"
PYTHONPATH=src python scripts/evaluation/tracker_agent_dt_ablation.py \
  --evidence "$EVIDENCE" --dt-pilot "$SCRATCH/tracker_dt_softprior_pilot.py" \
  --out report/tracker/data/agent-dt-factorial/summary.json
MPLCONFIGDIR="$SCRATCH/mpl-cache" python scripts/evaluation/plot_tracker_agent_dt_ablation.py \
  report/tracker/data/agent-dt-factorial/summary.json report/figures/fig_tracker_agent_dt_factorial
```

[資料與雜湊清單](../../report/tracker/data/agent-dt-factorial/MANIFEST.md)
