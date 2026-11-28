# E8 Colab r1 實跑分析（2026-11-28）

[#803 分析交付](https://github.com/Polalalabear/amidst/issues/803)供 [#780](https://github.com/Polalalabear/amidst/issues/780) 和 [PR #785](https://github.com/Polalalabear/amidst/pull/785) 參考。用 #785 的 Mac 評分器對使用者匯出的 Colab 紀錄離線重評，結論為 **INCONCLUSIVE**。暫選的 `laya_typed@L2` 在 Mac 評分後仍獲選，但單點只比同級規則多答對 1 題，進入閉迴路後比 B1 多 **300.8 秒錯人、228.0 秒錯鏡**。Qwen 3B 則呈現另一種代價，錯人秒下降，失聯秒大幅增加。身分維持 `UNCONFIRMED`。

## 資料與重評範圍

- 執行紀錄是 NVIDIA L4、bf16、notebook `2026-11-28-e8-r4`，輸出標籤為 `r1`，推論程式 pin `62981f08ce4fc3a4ba329171fea7fb242474938f`。`RUN_NOTES.json` 和 `RUN_NOTES_r1.json` 完全相同。
- 64 個單點 checkpoint 共 7,424 筆作答。48 組讀回前次的 laya／Qwen 3B 成果，16 組是本次的 Qwen 7B。4.28 小時是 L4 估時。7B 的 L0 因四小時規則只留 `p0`，`L3F/p0` 因記憶體不足跳過；7B 的 L4 三種順序都有紀錄。
- 7 組閉迴路各有 28 段、7,058 列。Colab 的 `b1_gate` 紀錄為 28/28 全等，第二部分使用 D421 的固定投影加總順序。這次在 Mac 以凍結 B1 當對照重評各組重播；Colab 閘門的通過數取自執行紀錄。
- 驗過輸出 manifest 75/75、輸入 manifest 2,872/2,872，及 E3、E6 的本機 GT 28/28 雜湊。所有 checkpoint 的 fingerprint 相同。Mac 評分兩次的結果內容一致（扣除 `generated_utc`），命令退出碼 0，G6 的零延遲與實測延遲組均有資料。
- 保留前一輪 checkpoint 的 laya／Qwen 3B revision；這份執行紀錄未能取到三者的權重檔 SHA-256。7B 五個權重分片都有雜湊。GT 只在 Mac 評分時讀取。

[預登設計 v1.2](https://github.com/Polalalabear/amidst/blob/f6f70f7cb361da6009893a5f40af0e1ddadf2649/docs/evaluation/E8_DESIGN_V1.md) · [Colab 與 Mac 重現流程](https://github.com/Polalalabear/amidst/blob/f6f70f7cb361da6009893a5f40af0e1ddadf2649/docs/operations/E8_REPRO_20261128.md)

## 單點判斷

下表是每級的多數決答對點數，分母皆為 116。7B 的 L0 是單一順序，標作 `p0`。Mac 分層為 109 個 `VISIBLE`、7 個 `FULL_BLIND`，E6 凍結分層無差異。Mac 和 Colab 的正確率、分層和選組相同，Mac 將 H2 納入主假設 Holm 校正。

| 模型 | L0 | L0c | L1 | L2 | L3 | L4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| laya_text | 54 | 43 | 55 | 56 | 55 | — |
| laya_typed | 49 | 49 | 56 | **57** | 54 | — |
| Qwen 3B | 45 | 7 | 14 | 24 | 21 | 15 |
| Qwen 7B | 51（p0） | 37 | 47 | 52 | 54 | 50 |

- B1 為 54/116，`FIRST_RED` 為 46/116，`NEAREST_RED` 為 56/116。暫選組的 57/116（49.1%）比同級 `NEAREST_RED` 的 56/116（48.3%）多 0.86 個百分點，S2 的 Holm 調整後 p=1.000。H1a–d 皆為 `INCONCLUSIVE`，調整後 p 依序為 0.8767、0.2325、0.8767、0.8767。
- laya_typed 的三種順序在 L2 有 66/116 點作答一致，`NEAREST_RED` 有 114/116 點一致。laya_typed@L2 在有選候選的回答中，各順序選第一個的比率為 58.3%、42.6%、50.9%。L0c 同時改了呈現和合併選項，這級的結果可反映整體介面變化。
- Qwen 3B 的 L0 有 50/348 筆 `UNKNOWN_DETECTION`。L0c 的 348 筆皆通過解析，模型在 **321/327 筆可見情境**回答 `NOT_VISIBLE`，L2 仍有 **244/327**。可見情境包含 109 點 × 3 種順序。這組的低分主要伴隨過多的 `NOT_VISIBLE`，值得先查提示、選項和模型回答是否一致。
- Qwen 7B 從 L3 到 L4 是 54 → 50 題，S1 調整後 p=1.000。這批資料裡加圖的觀察值下降，影像與文字級的效果仍未定。兩個 laya 版本在 L0c–L3 共 2,784 筆截斷稽核全為 `UNKNOWN_NO_TOKENIZER`，L0 沒有截斷欄位。

## 完整追蹤與切鏡

秒數為 28 段加總。跟對率依 5,450 個可見 tick 加權。決策點欄位是完整追蹤在評分視窗內的結果，與上表的單點作答是兩個度量。除標示實測延遲外，介入組皆用零延遲。

| 組別 | 跟對率 | 錯人秒 | 其中錯鏡秒 | 失聯秒 | 盲區誤鎖秒 | 決策點正確 / 116 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B1 | 75.34% | 130.2 | 84.4 | 138.4 | 117.2 | 62 |
| B1 + FIRST_RED | 63.65% | 320.6 | 241.6 | 75.4 | 193.4 | 56 |
| B1 + NEAREST_RED | 74.61% | 199.6 | 115.0 | 76.8 | 192.2 | 58 |
| B1 + laya_text@L2 | 56.99% | 382.6 | 305.8 | 83.6 | 194.0 | 43 |
| B1 + laya_typed@L2（SELECTED） | 53.89% | 431.0 | 312.4 | 71.4 | 199.0 | 42 |
| B1 + laya_typed@L2（實測延遲） | 54.13% | 420.2 | 294.0 | 79.6 | 191.8 | 46 |
| B1 + Qwen 3B@L2 | 56.17% | 111.6 | 77.6 | 365.8 | 86.4 | 68 |
| B1 + Qwen 7B@L3 | 59.80% | 366.4 | 259.2 | 71.6 | 196.6 | 42 |

- **H2 未建立非劣性。** 以 16 個場景家族平均，SELECTED 跟對率差為 −11.81 個百分點，錯人秒 +300.8，盲區誤鎖秒 +81.8。預登容許值分別為 −5 個百分點、+14 秒、+5 秒，調整後 p=0.9750，官方判定 `INCONCLUSIVE`。表中的可見 tick 加權跟對率落差為 −21.45 個百分點，與 H2 使用的家族平均不同。
- **選錯鏡頭佔 SELECTED 新增錯人秒的 75.8%。** E3 貢獻 +217.2 錯鏡秒，E6 貢獻 +10.8 秒。E3-C2、E3-C4、E3-A2、E3-C5 四段合計 +102.6 秒，占總增量 45%。可先對齊這四段的觸發、套用和後續 B1 追蹤列，查錯鏡維持多久以及由哪些介入引起。這次只定位差值集中在哪幾段。
- **Qwen 3B 的錯人秒改善伴隨失聯增加。** 它在 634 次介入中有 520 次回答 `NOT_VISIBLE`、111 次 `KEEP`、3 次 `SELECT`。相對 B1，錯人少 18.6 秒，失聯多 227.4 秒，跟對率下降 19.17 個百分點。它的 68/116 視窗正確點數也高於 B1 的 62/116。這組適合用來說明為什麼要同時看整段狀態占比與視窗正確率。
- **切對鏡頭未見提早。** SELECTED 在 109 個可見決策點的首個 CORRECT tick 相對 B1 是 17 點較早、62 點同時、30 點較晚。中位差 0 秒，平均提早量 −0.130 秒（負值代表較晚），S4 調整後 p=1.000。S3 的錯人秒比較也為 `INCONCLUSIVE`（調整後 p=0.2080）。

## 延遲與後續查核

- laya_typed@L2 實測延遲組共 524 次詢問，p50 **41 ms**、p95 **44 ms**。427 次 `SELECT` 中有 33 次框串接過期，其中首段 E3-A1 的第一次詢問耗時 11.433 秒，其他 523 次都低於 0.054 秒。與零延遲組相比，錯人時間由 431.0 到 420.2 秒，失聯由 71.4 到 79.6 秒。這是兩條閉迴路軌跡的對照；延遲改變何時生效，也會改變後續的觸發和選項。
- Qwen 7B@L3 的零延遲重播仍有記錄推論時間，p50 1.057 秒、p95 1.201 秒，497/546 次超過 1 秒。該組用即時套用來量決策品質。實測延遲閉迴路只有 laya_typed@L2。
- 可優先確認 laya 截斷稽核能否讀到實際 tokenizer，並看高錯鏡段的逐步時間線。把第一筆延遲與其餘延遲分開呈現，便於確認首次載入對耗時的影響。目前只有 L4 紀錄，A100 與 LIVE 延遲、獨立複核 [#782](https://github.com/Polalalabear/amidst/issues/782) 仍是各自的驗證項目。

## 重現與證據

在 #785 的 `f6f70f7cb361da6009893a5f40af0e1ddadf2649` checkout 執行。下列命令以 `AMIDST_ARTIFACTS` 指向解壓後匯出的父目錄，`E8_EVIDENCE_ROOT` 指向原 checkout 的 `local/evidence`。Mac 索引及其本機 GT 依 [重現文件 §2](https://github.com/Polalalabear/amidst/blob/f6f70f7cb361da6009893a5f40af0e1ddadf2649/docs/operations/E8_REPRO_20261128.md#2-mac評分與出圖一條指令) 使用。當次使用 Python 3.12.12 的既有環境。

```bash
uv run --no-sync --offline python scripts/evaluation/e8_score_run.py \
  --run "$AMIDST_ARTIFACTS/e8-run-20261128-r1" \
  --pack "$E8_EVIDENCE_ROOT/e8-pack-20261128/pack" \
  --mac-index "$E8_EVIDENCE_ROOT/e8-pack-20261128/mac_index.json" \
  --out "$E8_EVIDENCE_ROOT/e8-run-20261128-r1-codex/score"
```

評分器核對 `e3_scoring.py` 的 SHA-256 為 `acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08`。重評使用既有 checkpoint，模型推論與付費 API 呼叫均為 0。表格取自結果 JSON 的 `part1.accuracy`、`part1.primary` 和 `part2.per_group`。提早量用 `part2.early_switch_s` 的正、零、負計數。逐段錯鏡差使用同一 `e3_f4_score.run_scores` 分別評分 SELECTED 與凍結 B1。延遲與過期統計取自各 checkpoint 的 `result.blogs[*].e8.log`，p95 用線性插值。

| LOCAL 產物 | 檔數／大小 | SHA-256 | 重建方式 |
| --- | --- | --- | --- |
| `$AMIDST_ARTIFACTS/e8-run-20261128-r1/` | 76 檔／21,496,299 B | MANIFEST `fc0045b54d7cde96884588328119edd73cab1c0b9815d39191696c0a9bc239cb` | 保存原匯出。另一次 GPU 推論不保證逐位元重建。 |
| `local/evidence/e8-pack-20261128/pack/` | 2,873 檔／85,483,067 B | MANIFEST `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be` | 用 #785 重現文件 §3 重建。 |
| `local/evidence/e8-pack-20261128/e8-colab-pack.zip` | 1 檔／85,948,671 B | `6c20eae367b2abeb2597d37b3315666870e1255cfef66eb30e95a3d7fc69e8f6` | 同 §3，重建後 ZIP 的檔案時間可能改變。 |
| `local/evidence/e8-pack-20261128/mac_index.json` | 1 檔／42,470 B | `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a` | 同 §3。 |
| `local/evidence/e8-run-20261128-r1-codex/score/E8_RESULTS_20261128.json` | 1 檔／191,187 B | `5111298bd48c33cc67f88810fc86fb4b84176c549f602eab523a359e9716f55e` | 用上列命令重評。產出時間是動態值。 |
| `local/evidence/e8-run-20261128-r1-codex/score/E8_RESULTS_20261128.md` | 1 檔／7,347 B | `3ea2c516bfdeb3220da7e3bcf926c7305c4daab4645338f5f74e909a14acd47d` | 用上列命令重評。 |
| `local/evidence/e8-run-20261128-r1-codex/score/unified_e8_section.json` | 1 檔／16,820 B | `74e3cc347d5dfa7076ff647e2927b6c7c450195502c26da13a4aa43b552e4e9f` | 用上列命令重評。 |

GT 的 28 檔合計 5,447,166 B，保留在 `local/evidence/{e3-652-20261122,e3-reappearances-20261122,e6-formal-20261127}/gt-boxes/`。E3 依兩份 `CORPUS.json` 核對，E6 依該資料夾的 `MANIFEST.sha256` 核對。按 case ID 排序，以 `case_id SHA-256` 加換行串接的清單 SHA-256 為 `bea9a8fe84d8b3ce30c08f1e339ce9e29f53e78b4f068b431a229d2eefb06f8f`。評分使用這批凍結檔案。
