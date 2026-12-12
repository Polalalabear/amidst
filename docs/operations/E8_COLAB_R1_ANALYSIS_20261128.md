# E8 Colab r1 實跑分析（2026-11-28）

[#803 分析交付](https://github.com/Polalalabear/amidst/issues/803)供 [#780](https://github.com/Polalalabear/amidst/issues/780) 和 [PR #785](https://github.com/Polalalabear/amidst/pull/785) 參考。用 #785 的 Mac 評分器對使用者匯出的 Colab 紀錄離線重評，結論為 **INCONCLUSIVE**。暫選的 `laya_typed@L2` 在 Mac 評分後仍獲選，但單點只比同級規則多答對 1 題，進入閉迴路後比 Baseline 多 **300.8 秒錯人、228.0 秒錯鏡**。Qwen 3B 則呈現另一種代價，錯人秒下降，失聯秒大幅增加。身分維持 `UNCONFIRMED`。

## 2026-11-28 使用者確認的決定

1. **Demo 繼續以純規則 Baseline 為預設。** 在這批 28 段重播，Baseline 跟對率為 75.34%，立即採用 laya_typed@L2 建議為 53.89%。非劣性判定為 INCONCLUSIVE，結論限於這批場景與配置。
2. **下一輪集中測 laya 的換鏡採用時機。** 沿用 28 段，比較 Baseline、laya 立即採用、laya 跨鏡前多一次觀測確認。第三組待實測。Qwen 3B／7B 已完成 E8 主要比較，本題沿用既有結果。7B 的 L0 只完成 p0、探索性 L3F 因記憶體不足跳過，兩個 Qwen 的實測延遲閉迴路仍缺。
3. **把等待時間拆開記。** r1 單點作答的逐筆呼叫累計 191.3 分鐘，其中 Qwen 的 L4 圖像組與 L0 舊格式共 148.3 分鐘。laya_typed@L2 零延遲閉迴路的 530 次呼叫合計 36.97 秒。下次分別記錄 Colab 安裝與下載、模型載入、逐筆推論、整段重播及打包輸出，另列 Mac 評分和各階段起訖時間。整段重播已包含其中的推論，報總耗時時避免重複加總。

**後續文件更新要求。** 更新 E8 相關的實驗設計、結果或交接文件時，附上上述三項決定、支撐數據及仍待驗證的項目，並連回本節。後續結果若改變決定，註明日期、所用場景與對照組，以及取代舊決定的依據。

## 資料與重評範圍

- 執行紀錄是 NVIDIA L4、bf16、notebook `2026-11-28-e8-r4`，輸出標籤為 `r1`，推論程式 pin `62981f08ce4fc3a4ba329171fea7fb242474938f`。`RUN_NOTES.json` 和 `RUN_NOTES_r1.json` 完全相同。
- 64 個單點 checkpoint 共 7,424 筆作答。48 組讀回前次的 laya／Qwen 3B 成果，16 組是本次的 Qwen 7B。4.28 小時是 L4 估時。7B 的 L0 因四小時規則只留 `p0`，`L3F/p0` 因記憶體不足跳過；7B 的 L4 三種順序都有紀錄。
- 7 組閉迴路各有 28 段、7,058 列。Colab 的 `b1_gate` 紀錄為 28/28 全等，第二部分使用 D421 的固定投影加總順序。這次在 Mac 以凍結 Baseline 當對照重評各組重播；Colab 閘門的通過數取自執行紀錄。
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

- Baseline 為 54/116，`FIRST_RED` 為 46/116，`NEAREST_RED` 為 56/116。暫選組的 57/116（49.1%）比同級 `NEAREST_RED` 的 56/116（48.3%）多 0.86 個百分點，S2 的 Holm 調整後 p=1.000。H1a–d 皆為 `INCONCLUSIVE`，調整後 p 依序為 0.8767、0.2325、0.8767、0.8767。
- laya_typed 的三種順序在 L2 有 66/116 點作答一致，`NEAREST_RED` 有 114/116 點一致。laya_typed@L2 在有選候選的回答中，各順序選第一個的比率為 58.3%、42.6%、50.9%。L0c 同時改了呈現和合併選項，這級的結果可反映整體介面變化。
- Qwen 3B 的 L0 有 50/348 筆 `UNKNOWN_DETECTION`。L0c 的 348 筆皆通過解析，模型在 **321/327 筆可見情境**回答 `NOT_VISIBLE`，L2 仍有 **244/327**。可見情境包含 109 點 × 3 種順序。這組的低分主要伴隨過多的 `NOT_VISIBLE`，值得先查提示、選項和模型回答是否一致。
- Qwen 7B 從 L3 到 L4 是 54 → 50 題，S1 調整後 p=1.000。這批資料裡加圖的觀察值下降，影像與文字級的效果仍未定。兩個 laya 版本在 L0c–L3 共 2,784 筆截斷稽核全為 `UNKNOWN_NO_TOKENIZER`，L0 沒有截斷欄位。

## 完整追蹤與切鏡

秒數為 28 段加總。跟對率依 5,450 個可見 tick 加權。決策點欄位是完整追蹤在評分視窗內的結果，與上表的單點作答是兩個度量。除標示實測延遲外，介入組皆用零延遲。

| 組別 | 跟對率 | 錯人秒 | 其中錯鏡秒 | 失聯秒 | 盲區誤鎖秒 | 決策點正確 / 116 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 75.34% | 130.2 | 84.4 | 138.4 | 117.2 | 62 |
| Baseline + FIRST_RED | 63.65% | 320.6 | 241.6 | 75.4 | 193.4 | 56 |
| Baseline + NEAREST_RED | 74.61% | 199.6 | 115.0 | 76.8 | 192.2 | 58 |
| Baseline + laya_text@L2 | 56.99% | 382.6 | 305.8 | 83.6 | 194.0 | 43 |
| Baseline + laya_typed@L2（SELECTED） | 53.89% | 431.0 | 312.4 | 71.4 | 199.0 | 42 |
| Baseline + laya_typed@L2（實測延遲） | 54.13% | 420.2 | 294.0 | 79.6 | 191.8 | 46 |
| Baseline + Qwen 3B@L2 | 56.17% | 111.6 | 77.6 | 365.8 | 86.4 | 68 |
| Baseline + Qwen 7B@L3 | 59.80% | 366.4 | 259.2 | 71.6 | 196.6 | 42 |

- **H2 未建立非劣性。** 以 16 個場景家族平均，SELECTED 跟對率差為 −11.81 個百分點，錯人秒 +300.8，盲區誤鎖秒 +81.8。預登容許值分別為 −5 個百分點、+14 秒、+5 秒，調整後 p=0.9750，官方判定 `INCONCLUSIVE`。表中的可見 tick 加權跟對率落差為 −21.45 個百分點，與 H2 使用的家族平均不同。
- **選錯鏡頭佔 SELECTED 新增錯人秒的 75.8%。** E3 貢獻 +217.2 錯鏡秒，E6 貢獻 +10.8 秒。E3-C2、E3-C4、E3-A2、E3-C5 四段合計 +102.6 秒，占總增量 45%。可先對齊這四段的觸發、套用和後續 Baseline 追蹤列，查錯鏡維持多久以及由哪些介入引起。下節以 E3-C2 的時間線檢查介入前後的差異。
- **Qwen 3B 的錯人秒改善伴隨失聯增加。** 它在 634 次介入中有 520 次回答 `NOT_VISIBLE`、111 次 `KEEP`、3 次 `SELECT`。相對 Baseline，錯人少 18.6 秒，失聯多 227.4 秒，跟對率下降 19.17 個百分點。它的 68/116 視窗正確點數也高於 Baseline 的 62/116。這組適合用來說明為什麼要同時看整段狀態占比與視窗正確率。
- **切對鏡頭未見提早。** SELECTED 在 109 個可見決策點的首個 CORRECT tick 相對 Baseline 是 17 點較早、62 點同時、30 點較晚。中位差 0 秒，平均提早量 −0.130 秒（負值代表較晚），S4 調整後 p=1.000。S3 的錯人秒比較也為 `INCONCLUSIVE`（調整後 p=0.2080）。

## 這批數據支持的判斷

就這 28 段離線重播而言，目前的 Baseline + laya_typed@L2 在跟對率和錯鏡秒上都比純 Baseline 差。即使答案立即生效仍可觀察到落差。這足以支持 Demo 繼續以 Baseline 為預設。H2 的研究問題是非劣性，預登判定為 INCONCLUSIVE。若要回答「Agent 在複雜情況下是否劣於規則」，還需要先凍結複雜情境的定義、評估方向及指標，再到未用於設計的場景做配對驗證。可按同色候選接近、遮擋後重現、重疊鏡頭交接分層，各組共用相同的評估時點。

E8 檢查了先前 E7 資訊不足的解釋。增加顏色與最近位置後，laya_typed 從 L0c 的 49 題增加到 L2 的 57 題，但只比同級規則多答對 1 題。這使「何時採用答案」成為可以直接檢驗的問題。E8 與 E7 使用的場景集合及介入方式有差異，兩次總分無法單獨估計每項更新的因果效果。

**E3-C2 的例子。** 第 77 tick，兩組的作用中鏡頭都是 `CAM_EXT_CLEAR`。第 78 tick 因候選有歧義而詢問，laya 回答 SELECT，切到 `CAM_BRANCH`。從第 78 到 135 tick（含首尾，共 58 tick、11.6 秒），釘選評分器逐步判定 Baseline 跟對、laya 組錯鏡。第 95 tick 還有一次 SELECT，故這 11.6 秒涵蓋兩次介入。程式接受 SELECT 後會重設 active_cam、估計位置和 lost 計數，新的狀態會影響後續追蹤與提問。這個例子定位了錯誤如何延續，各次介入的個別影響仍待配對實驗。 [交接實作](https://github.com/Polalalabear/amidst/blob/62981f08ce4fc3a4ba329171fea7fb242474938f/src/amidst/evaluation/e8_handoff.py#L92-L116)

## 已經做了哪些消融

| 問題 | r1 已有的對照 | 可以回答到哪裡 |
| --- | --- | --- |
| 加哪些資訊影響單點作答？ | 同一批 116 點，L0 與 L0c 比格式及選項合併；L0c → L1 加顏色，L1 → L2 加追蹤狀態與距離，L2 → L3 加鏡頭關係，Qwen 的 L3 → L4 加參考與當下畫面 | 已做逐級增加資訊的消融。每一級有時同時增加多個欄位，只能估計整組的增量。預登 S1 的 7 個相鄰級別比較全部 INCONCLUSIVE（Holm 調整後 p 均為 1.000）。 |
| 選項順序、模型及延遲有什麼影響？ | 同題的 p0／p1／p2 順序、規則與四種模型配置的對照、選定 laya 組零延遲與實測延遲的整段重播 | 分別提供順序敏感度、模型與規則差異、延遲條件的證據。64 個單點 checkpoint 是模型、資訊級別、順序的組合，共用 116 個點。 |
| 是否要把一次跨鏡 SELECT 直接寫入追蹤狀態？ | Baseline、立即套用、帶實測延遲套用已有紀錄。後者用 IoU 串接逾時到達的框 | **尚未做「穩定追蹤時，跨鏡建議須以新觀測確認」的策略消融。** 時間延遲與採用條件是兩個變因。 |

## 11/29 建議實驗與工期（提案）

本機基準重現、短程案例和 Colab／Mac 交付規格已整理至 [11/29 重播交接](E8_HANDOFF_REPLAY_PREP_20261129.md)。

一天內可把目標放在一個工程問題：**穩定追蹤時，讓跨鏡 SELECT 多等一次可用的觀測，能否減少錯鏡，同時保有找回目標的速度？** 若四個高錯鏡片段都用來診斷，結果標為探索性。28 段都可作同批配對，包含曾從介入受益的時點；驗證泛化另用未見的場景。

| 組別 | 何時改寫追蹤 | 明天要跑的工作 |
| --- | --- | --- |
| A．Baseline | 全程規則 | 沿用凍結紀錄，先驗 Baseline 28/28 重現。 |
| B．Baseline + laya_typed@L2，立即套用 | 沿用 r1 的 SELECT 行為 | 已有零延遲結果。優先在同一環境重現，對齊詢問、回答與追蹤列；若與 r1 有差異，保留差異並用本次同環境 B 與 C 配對。 |
| C．同模型，跨鏡 SELECT 待確認 | Baseline 正在 TRACKING、lost_ticks 為 0，且建議換鏡時，先保留候選。下一個 0.2 秒 tick 檢查同一台候選鏡頭的實際偵測 | 唯一新增的策略。固定模型 revision、權重、L2、p0、觸發條件、場景和零模型延遲。另存策略版本與 checkpoint，以免續跑誤讀 B。 |

**建議先固定 C 的確認規則。** 可沿用框串接的 IoU ≥ 0.3，並要求串上的候選地面位置仍在提問時 Baseline 最近估計位置 4 m 內。缺框、無地面位置或條件未通過就丟棄建議，由 Baseline 依當下觀測繼續。Baseline 若已自行換到推薦鏡頭，不重設追蹤。實作只用當下與過去的偵測、位置和時間，GT 留給事後評分。框能串上只表示候選在下一次觀測仍存在，這個條件能否幫助跟對人需要實測。4 m 和 IoU 門檻是沿用既有常數的提案，測前固定，避免看過結果再挑值。

B 與 C 的差異回答「採用整套確認策略是否值得」，A 提供 Demo 的參考水準。若之後要拆開「純粹晚一個 tick」與「看到新證據才採用」的貢獻，可再加固定等一個 tick、無確認條件的對照。失聯後先搜尋再接回、穩定追蹤時收到 NOT_VISIBLE 先記分歧，都是獨立可測的改動，建議留到後續每次只改一項。此次問題只需上述三組，沒有重跑四種模型和全套資訊級別的必要。

**工期為工程估算。** 假設釘選的 laya 執行環境、L4 和 Mac 評分材料就緒，且方案可在當日定案，11/29 可望完成同批探索性結果。可預留 1 小時定案並核對 A／B、2–3 小時實作 C 與驗證成功／拒絕／逾期等路徑、1–2 小時跑 28 段、評分和整理差值，合計約 4–6 小時，未含等候 GPU 或審查的時間。r1 的 B 組 530 次詢問，`result.blogs[*].e8.log[*].latency_s` 加總 36.97 秒；這個數字只量模型呼叫。四個優先診斷片段可先驗流程，若控制組無法重現或 GPU 未就緒，當天可先交逐步案例與控制組差異，保留完整 28 段結果為待驗。

**跑法與判讀。** C 改寫後會產生新的追蹤狀態、觸發時點和請求；r1 的 Part 2 log 有回答、候選與套用結果，缺少可跨軌跡比對的完整請求雜湊。C 應在自己的軌跡呼叫釘選模型，不能僅按相同 case／tick 套用舊答案。按段對齊 A／B／C，主看 C−B 的錯鏡秒，並列 C−A、錯人秒、失聯秒、盲區誤鎖、跟對率、可見決策點首個 CORRECT 的時間。另列跨鏡建議、確認、拒絕的次數，以及避免錯切和延後正確接手的案例。若錯鏡下降而失聯或正確接手延遲增加，報告要列出代價。此為新問題的探索性比較，沿用 E8 評分器，原預登 H2 判定保留。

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

評分器核對 `e3_scoring.py` 的 SHA-256 為 `acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08`。重評使用既有 checkpoint，模型推論與付費 API 呼叫均為 0。表格取自結果 JSON 的 `part1.accuracy`、`part1.primary` 和 `part2.per_group`。提早量用 `part2.early_switch_s` 的正、零、負計數。逐段錯鏡差使用同一 `e3_f4_score.run_scores` 分別評分 SELECTED 與凍結 Baseline。延遲與過期統計取自各 checkpoint 的 `result.blogs[*].e8.log`，p95 用線性插值。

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
