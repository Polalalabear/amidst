# E8 11/29 laya 換鏡重播交接

工作追蹤 [#803](https://github.com/Polalalabear/amidst/issues/803)，交付 [Draft #804](https://github.com/Polalalabear/amidst/pull/804)。依 2026-11-28 決定，Demo 以 B1 為預設，下一輪只比較 laya 跨鏡 SELECT 的採用時機，Colab 與 Mac 分階段計時。Qwen 3B／7B 沿用主要比較，7B 的 L0 只有 p0、L3F 缺結果，兩個 Qwen 的實測延遲追蹤尚待驗證。原 28 段中 B1 跟對率 75.34%，laya 立即採用組為 53.89%，H2 為 INCONCLUSIVE。待確認策略的效果仍待實跑。 [使用者確認的決定](E8_COLAB_R1_ANALYSIS_20261128.md#2026-11-28-使用者確認的決定)

## 11/28 已完成的本機準備

| 現在可做 | 實際產出 |
| --- | --- |
| 重現 A 組基準 | 在 Mac 用 #785 的 `b1_gate` 驗到 **28/28 段、7,058 列**逐位元與凍結 B1 相同。當次耗時 1.434 秒。 |
| 核對 r1 的立即採用組 | 用同一版 `e8_score_run.score` 重評，除 `generated_utc` 外，結果 JSON 與先前報告完全相同。當次評分耗時 4.633 秒。 |
| 選好短程驗證案例 | 比對 A 和 r1 立即採用組的逐 tick 評分類別，備好錯鏡案例與曾跟對的對照，見下節。 |
| 確認兩個新輸出可直接評分 | 用既有記錄在記憶體內測試兩個新組名。評分器能分別輸出兩組指標，歷史 SELECTED 與 H2 判定一致。這項測試驗的是評分入口，兩個新組的實際 checkpoint 尚待 Colab。 |

| r1 已有對照 | 跟對率 | 錯鏡秒 | 錯人秒 | 失聯秒 | 盲區誤鎖秒 | 視窗跟對點數 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A．凍結 B1 | 75.34% | 84.4 | 130.2 | 138.4 | 117.2 | 62/116 |
| 歷史立即採用組 | 53.89% | 312.4 | 431.0 | 71.4 | 199.0 | 42/116 |

### 先驗會錯切與會跟對的案例

- **E3-C2** 的第 78–135 tick，歷史立即採用組連續錯鏡 11.6 秒，同期 A 跟對。對照第 78、95 tick 的兩次 SELECT，核對新策略為何確認或拒絕。
- **E3-C1** 有 87 tick（17.4 秒），**E6-S03** 有 22 tick（4.4 秒），是歷史立即採用組跟對而 A 錯鏡、錯人或失聯。這是整段分散出現的 tick，先對齊實際介入時間再解讀。可用來查看新策略有沒有把原本跟對的時段一併丟掉。
- 先用這三段走通流程，28 段配對才用於整體判讀。短程案例選自已知結果，標為診斷案例。

28 段明細為 LOCAL `local/evidence/e8-run-20261128-r1-codex/handoff-preflight/ab_by_case.json`，1 檔、14,863 B，SHA-256 `f273bca648fa77dd02abc7529e9d43c388be1962dd2fdb3f40b9cf10549f3f55`。重建時使用下列版本與輸入，對凍結 B1 和 r1 零延遲 laya 的各段呼叫 `e3_f4_score.run_scores`。用 `primary` 讀秒數及跟對率，用兩組 `classes` 對齊 case／tick 計數。來源及雜湊見 [r1 重現與證據](E8_COLAB_R1_ANALYSIS_20261128.md#重現與證據)。

## Claude 與 Colab 的交付

1. **Claude** 準備供同一個 L4 session 執行的入口，讓 Colab 執行者依序跑 B（同環境立即採用）與 C（下一 tick 確認）。兩組固定同一模型 revision／權重、L2、p0、觸發條件、場景與零模型延遲。執行前在該環境驗 B1 重現。C 依自身追蹤狀態重新問模型。控制組使用 `B1+laya_typed@L2+IMMEDIATE-RERUN`，C 使用 `B1+laya_typed@L2+CONFIRMED`，兩者的 latency 都是 `ZERO_LATENCY`。用不同 checkpoint 檔名，讓 Mac 能同時保留 r1 的原組。
2. **Colab 執行者** 回傳兩個 Part 2 checkpoint、manifest 與執行紀錄。每組保存 28 個 case 的 b-log，並記錄每次跨鏡建議的詢問 tick、候選鏡頭、確認結果與理由、實際採用 tick。執行紀錄附模型 revision／權重 SHA、GPU、程式 SHA、pack manifest SHA 及 B1 閘門結果。
3. **分段計時** 記安裝／下載、模型載入、推論、整段重播、輸出，以及 Mac 評分的起訖。上一輪 laya 有 530 次呼叫，合計 36.97 秒。整段重播已包含其內的模型呼叫，報告總時間時只計一次。原單點結果沿用 r1。

## Mac 評分與交付

在 #785 的評分版本 `f6f70f7cb361da6009893a5f40af0e1ddadf2649` checkout 執行。先將 `E8_R1` 指向原輸出資料夾或 zip，`E8_FOLLOWUP` 指向新輸出，`E8_EVIDENCE_ROOT` 指向原 checkout 的 `local/evidence`。先驗兩包 manifest，確認新 B／C 都有原來 28 個 case、各 case 的 tick 與 A 相符，且與 r1 的檔名及組名各自獨立。GT 只在 Mac 評分使用。

```bash
uv run --no-sync --offline python scripts/evaluation/e8_score_run.py \
  --run "$E8_R1" "$E8_FOLLOWUP" \
  --pack "$E8_EVIDENCE_ROOT/e8-pack-20261128/pack" \
  --mac-index "$E8_EVIDENCE_ROOT/e8-pack-20261128/mac_index.json" \
  --out "$E8_EVIDENCE_ROOT/e8-handoff-replay-20261129/score"
```

- **Codex 交付三組表與配對差值。** 用 `part2.per_group` 列 A、B、C，另列 C−B（採用策略的差值）和 C−A（離 Demo 基準的差距）。主看錯鏡秒，同列錯人、失聯、盲區誤鎖、跟對率及決策點正確數。若 B 與歷史立即採用組有差異，記錄差異，核心比較仍以同環境 B／C 成對。
- **正確接手的代價。** 對相同可見決策點，用 `e3_f4_score.run_scores` 的逐 tick `classes` 和 `e8_score.early_switch_s` 比較 C 與 B，沿用 E8 的 3 秒視窗和 3.2 秒未跟對記法。報告提早、持平、延後的點數及案例。評分 JSON 的 `early_switch_s` 是各組對 A 的已排序數值，做 B／C 配對時必須用原 case 與 tick。
## 判讀規則與追加對照

**先定可接受的代價。** 實驗負責人在查看 C 的結果前，記錄下列數值、統計口徑、定案人與時間。數值目前待定。

| C 相對 B 的衡量項目 | 跑前要定的值 |
| --- | --- |
| 28 段合計減少的錯鏡秒 | 最低改善幅度（秒） |
| 28 段合計增加的失聯秒 | 最大容許增量（秒） |
| 同一批可見決策點的正確接手時間 | 單點最多可延後幾秒、超過此界線最多幾點，以及最多允許新增幾個在原視窗內未接回的點 |

1. **三段先驗流程。** E3-C2 查是否避開錯切。E3-C1 和 E6-S03 查是否擋下原本有用的接手。確認每次採用或拒絕的理由可從紀錄回查，再跑完整 28 段。三段用來診斷流程，判讀以 28 段配對為準。
2. **C 對 B 判斷改動的收益與代價。** 報告少了多少錯鏡秒、多了多少失聯秒、多少個正確接手被延後，以及哪些點在原視窗內未接回。逐項對照跑前定案的值。
3. **C 對 A 衡量與 Demo 基準的差距。** 即使 C 優於 B，若仍明顯落後純 B1，Demo 繼續以 B1 為預設。C 的改善與代價若都符合事前標準，再將固定策略帶到未見場景驗證。28 段結果是探索性比較，正式 E8 H2 使用 r1 原組。

首輪跑 A、B、C。**只有 C 相對 B 達到事先寫定的改善和代價標準，才追加 D 組。** D 對同樣符合條件的跨鏡建議固定等一個 tick（0.2 秒），到時按原建議套用，共用既有有效性檢查。比較 D 與 B 可看固定等待的效果，C 與 D 可看等待同樣時間時，以新觀測確認建議的增量。D 的啟動決定與結果另列，保留首輪三組的判讀。
