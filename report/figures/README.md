# 報告共用圖材

## 來源、用圖與重產
原檔：report/figures/FIGURES.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 圖 1–3、8 讀 [`e6_formal_input.json`](e6_formal_input.json)（凍結資料包 MANIFEST SHA-256 `4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98`），逐來源檔及 SHA 見 `sources`。

   | 圖檔 | 來源與用途 |
   | --- | --- |
   | `fig1_e3_e5_summary.svg` | E5 報告與 AO-L 結果，研究紀錄 |
   | `fig2_five_way_comparison.svg` | `five_way_comparison`，未填組標 `PLACEHOLDER` |
   | `fig3_latency_breakdown.svg` | `latency_breakdown`，分列 Colab 與 local demo |
   | `fig8_e6_formal_results.svg` | `e6_formal_summary`，正式 E6 及探索消融 |

2. 圖 9 系統架構、10 決策流程、11 困難情境、12 跟對率綜合對照。圖 9／10／12 的 `_wide.svg` 供簡報，圖 12 寬版同時列錯人、錯鏡與失聯秒；圖 12 來源為 [hard_case_summary_input.json](hard_case_summary_input.json) 和 Vega 結果。
3. E5 H8a／H8b／H8d 不成立、H8c 無法判斷。E6 P1 `INCONCLUSIVE`、P2 `NOT_SUPPORTED`（改良後仍未證實優於現有規則），差值＝Agent 組 − B1。D406 敏感度偏離 X10 的判定相同。E6 費用估計新增 USD 32.57、累計 70.74。平台累計 48.22，E6 單獨費用 `UNKNOWN`。`TRUE_DEPARTURE` 樣本中無此分層，不報數字（X2）。單點未執行（X12），S3／S4 未計算（X13）。E7 結論限「這個題目設計下」，E8 r1 標「探索性；獨立複核 #782（#810）已合併 c00559d6；laya B／C 重播依 D423 延後」。E8b 為同三段 1 Hz 離線評分，圖列按即時答覆的假設計分。身分 `UNCONFIRMED`。
4. Vega 輸入 [e8_vega_results.json](../data/e8_vega_results.json) 為 `COMPLETE`、`final_run: r2`、`stop_rule: STOP`，SHA-256 `dbcba3368d26beed8c4821dad6cc7961809678b41f0b932093147da10c32d617`；圖問的是同時點 B1 與各種選框方式在指定評分條件的比較。
5. 從根目錄執行下列指令重建 SVG 與 [manifest.json](manifest.json)，用 `--raster` 加 PNG／JPG。提交圖對照基準字型 PingFang TC 和現有 manifest 的版本。

   ```sh
   python report/figures/build_figures.py --input report/figures/e6_formal_input.json --out-dir report/figures
   ```

## 12 分鐘口試簡報

使用下列指令重建兩張 16:9 主圖的 SVG 與 PNG。圖表使用已記錄的指標，重建費用為 USD 0。

```sh
PYTHONPATH=src /Users/polalabear/amidst/.venv/bin/python scripts/report/build_oral_12min_figures.py
```

- P12 `fig_robustness_lofo_compact` 採用掉框與留一家族盲測表中的跟對率和錯誤秒數。全片分母來自整合實驗摘要的 `denominators_s.total_s`。 [PR #936](https://github.com/Polalalabear/amidst/pull/936/files) · [PR #940](https://github.com/Polalalabear/amidst/pull/940/files)
- P14 `fig_vlm_4way_calibration` 採用 160 對同題對照表的延遲、AUC 和每百對費用。OpenAI 的非目標 SAME 誤判使用 `overconf_nonT_same_rate`，Colab 使用 `nonT_same_false_pos_rate`。 [PR #940](https://github.com/Polalalabear/amidst/pull/940/files)
