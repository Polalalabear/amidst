# P1＋P3 結果（#887，預登 `TRACKER_P1P3_20261201.md`，SHA-256 `ec0e7d26…2856e60`，D486）

## 結論（五句以內）

1. 所有閘門通過（G0–G7、A12、A14／A15、G5 決定性、0 付費），基準與 N3 逐段相同，所以以下數字可信地只來自 P1／P3。
2. **P1 與 P13（P1＋P3）判 HARMFUL，原因是 H5（P1 錯併率）**：全部去重決策的錯併率 12.1%（門檻 10%），涉及目標的決策錯併率 35.4%（307 次刪掉的是目標框）；H1–H4 都沒成立。
3. P1 在 oracle-full 線仍使跟對率 75.72% → 78.46%（Δ＋2.73 pt，區間 [−0.94, ＋11.59]，下界 < 0），所以 E1 不成立；錯人＋盲區誤鎖從 38.6 s 降到 25.8 s，但區間也跨過 0。
4. **P3 單獨：SAME_DIRECTION，實質無作用**（Δfollow＋0.02 pt，117 次延伸、正向錯誤率 4.5%、0 條 H 成立）；預登已說它的換算上限只有 0.50 pt（`CEILING_BELOW_FLOOR`），結果與此一致。
5. 依預登 §4.3：P13-oracle-full 為 HARMFUL、且 P1 與 P3 單獨沒有任何一個 EFFECTIVE 且非 HARMFUL，所以結案為「無效／有害，不進真實答案」；協調者裁定。

（全部探索性，同一批 28 段，無多重比較校正；GT 為重建檔，`gt_pinned_to_e8_r1: false`；身分一律 `UNCONFIRMED`；oracle 答案是完美的，真實答案下風險更高。）

## 1. 閘門（看任何成效之前，全過）

| 閘門 | 結果 |
| --- | --- |
| 程式測試 `tests/evaluation/test_tracker_p1p3.py` | 全過（含反例測試） |
| A12（`tracker_p1p3.py --entry A12`，null／mock／帶延遲 mock／N5 快取 lr=1） | passed；28/28 段 G1、G1b、G1c、G1d 無差異，P1 確實有作用（28 段與 N1 不同） |
| G0a 包雜湊 2872 檔；G0b B1 重播 28 段；G0c B1 加總（跟對率 75.34%）；G0d F4 16 段相同 | 全過 |
| G3 凍結檔雜湊 | 8 個檔檢查，全過 |
| G1／G2 基準重產（N3-oracle、N3-oracle-full 兩旗標皆關） | 與已發布 N3 結果逐段相同；跟對率 53.85%、75.72%，失聯 431.0 s、243.2 s |
| G4：A2–A7、A10、A14、A15 | 各組 0 失敗 |
| G5 決定性（兩次重播逐位元相同） | 全部組別 `deterministic: true` |
| G7 帳本列數 | 前後都是 12,736（0 USD） |

## 2. 主表（oracle-full 為決策線；秒 ＝ tick ÷ 5，可見 5,450 tick ＝ 1,090 s）

| 組 | 跟對率 | 錯人 s | 盲區誤鎖 s | 錯人＋誤鎖 s | 失聯 s | 判定 |
| --- | --- | --- | --- | --- | --- | --- |
| N3-oracle-full（基準 B） | 75.72% | 21.4 | 17.2 | 38.6 | 243.2 | — |
| P1-oracle-full | 78.46% | 16.8 | 9.0 | 25.8 | 218.0 | **HARMFUL（H5）** |
| P3-oracle-full | 75.74% | 21.4 | 17.2 | 38.6 | 243.0 | SAME_DIRECTION |
| P13-oracle-full | 78.46% | 16.8 | 9.0 | 25.8 | 218.0 | **HARMFUL（H5）** |
| N3-oracle（基準 A） | 53.85% | 72.0 | 55.4 | 127.4 | 431.0 | — |
| P1-oracle | 65.34% | 84.4 | 38.8 | 123.2 | 293.4 | HARMFUL（H5） |
| P3-oracle | 53.89% | 74.0 | 57.0 | 131.0 | 428.6 | SAME_DIRECTION |
| P13-oracle | 64.95% | 86.8 | 38.8 | 125.6 | 295.2 | HARMFUL（H5） |
| 描述：P1-gate-oracle-full（P1＋地面 ≤ 1.5 m） | 79.74% | 25.4 | 23.8 | 49.2 | 195.4 | HARMFUL（H5） |
| 描述：P3-w1-oracle-full（權重 1.0） | 75.89% | 21.2 | 17.2 | 38.4 | 241.6 | SAME_DIRECTION |
| 描述：P3-pos-oracle-full（只延伸正向） | 75.72% | 21.4 | 17.2 | 38.6 | 243.2 | NO_GAIN |
| 描述：N1＋P1（無答案） | 64.35% | 110.4 | 60.8 | 171.2 | 278.2 | — |

### 2.1 對基準的配對差異（16 家族 cluster bootstrap 95%，seed 660，2000 次；單位 tick，5 tick ＝ 1 s）

| 組（線） | Δcorrect | Δwrong | Δfalse_lock | Δfollow 區間（比例） | Δwrong 區間 | Δfalse_lock 區間 | ΔE 區間 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P1（full） | ＋149 | −23 | −41 | [−0.0094, ＋0.1159] | [−75, ＋26] | [−106, ＋6] | [−155, ＋1] |
| P13（full） | ＋149 | −23 | −41 | 同上 | 同上 | 同上 | 同上 |
| P3（full） | ＋1 | 0 | 0 | [0, ＋0.0007] | [0, 0] | [0, 0] | [0, 0] |
| P1（遮罩線 A） | ＋626 | ＋62 | −83 | [＋0.0186, ＋0.2100] | [−120, ＋220] | [−387, ＋116] | [−494, ＋324] |
| P13（遮罩線 A） | ＋605 | ＋74 | −83 | [＋0.0181, ＋0.2063] | [−108, ＋245] | [−387, ＋116] | [−488, ＋354] |
| P3（遮罩線 A） | ＋2 | ＋10 | ＋8 | [0, ＋0.0008] | [0, ＋30] | [0, ＋20] | [0, ＋50] |

H1、H2（錯人、盲區誤鎖各自的區間下界）都沒有成立（區間下界皆 ≤ 0）。**錯人＋誤鎖的上界**：P1／P13 full 為 ＋1 tick（≈ ＋0.2 s），遮罩線 P1 ＋324、P13 ＋354 tick（≈ 65–71 s，區間很寬）。

## 3. 判定細節

### 3.1 P1／P13：H5 成立，E1 不成立

| 量 | 值 | 門檻 |
| --- | --- | --- |
| 去重決策數 | 6,015（涉及目標 1,794） | — |
| 全部決策錯併（兩框標籤不同） | 728（**12.1%**） | > 10% 即 H5 |
| 涉及目標的決策錯併 | 635／1,794（**35.4%**） | > 10% 即 H5 |
| 標籤對（錯併分項） | A\|T 360、B\|T 218、C\|T 57、A\|B 53、A\|C 35，含 NONE 共 4 | — |
| 刪掉目標框、保留非目標框（`target_box_dropped`） | 307 | 描述 |
| 因去重而改變成員組合的觀測 | 542 | 描述 |

- **P1-gate**（只在地面點 ≤ 1.5 m 才併；描述組）：決策 2,340，錯併 141（6.0%），涉及目標 128／806（15.9%）；仍超過 10%，也是 HARMFUL，且失聯更低（195.4 s）、錯人＋誤鎖較高（49.2 s）。
- E 條件（full 線，若沒有 H5）：E1 不成立（下界 −0.94 pt）；E2（≥ θ_P1 0.593 pt）成立；E3、E4、E5 成立（挽回 182 tick 來自同鏡頭重複框桶）。所以**即使不看 H5，P1 也只到 SAME_DIRECTION**。
- 顯示翻轉（P1 對基準 B）：失聯→跟對 537、跟對→失聯 434（淨＋103 tick 跟對；另有跟對→錯鏡 17、失聯→錯鏡 33、失聯→錯人 12）。高流動：P1 同時挽回與丟掉目標，淨增益小，與目標框被刪 307 次一致。
- P13 與 P1 在 full 線的對基準指標完全相同（P3 在 P1 觀測集合上只多延伸 126 次，沒有改變任何顯示結果）。

### 3.2 P3：延伸很少、很準，但沒有可挽回的量

- full 線：117 次延伸（正向 110、負向 7），正向落在非目標觀測 5 次（**4.5%**，H4 門檻 10%，未成立），負向落在目標觀測 0 次。拒絕原因計數：X1 91、X2 679、X3 177、X4 5、X5 29、X6 44、NO_OTHER 219。
- 效果：Δcorrect ＋1 tick、Δfollow ＋0.02 pt（區間 [0, 0.07] pt）。預登已預告 R_P3 ＝ 0.495 pt（`CEILING_BELOW_FLOOR`），本結果與之一致：P3 單獨不能下 EFFECTIVE，判 SAME_DIRECTION（不是 NO_GAIN，因點估計 > 0）。
- 敏感度（描述）：權重 1.0 的 P3-w1 ＋9 tick（＋0.17 pt，區間 [−0.03, ＋0.69] pt）仍遠低於 0.5 pt 的下限。

### 3.3 對 B1 與 N1（C1–C5、D1、D2）

- P1／P13 full 與 P3 full：C1–C5 全過（EFFECTIVE，與基準 B 相同）；遮罩線 P1／P13／P3：PARTIAL（C3 跟對率未達 B1 − 2 pt，與基準 A 同）。
- 對 N1：P13 full 的 D1、D2 成立（follow 差 ＋36.3 pt，區間 [27.8, 43.4]），但這是基準 B（oracle）本身的貢獻，不是 P1／P3 的功勞。

### 3.4 答案覆蓋（遮罩線，§4.5）

- full 線：1,037（P1）／1,361（P3）個被問的問題全部命中（cache_hit_rate 1.0）。
- 遮罩線 P1：cache_hit_rate 69.35%（ANSWERED 608、ARRIVES_AFTER_END 107、NOT_CACHED 316）；P13 69.25%（NOT_CACHED 317）。去重改變成員組合造成的快取鍵變化（§10 裁定 7）如預登所述列為限制，未調規則。
- 基準 A 的快取覆蓋參照值不在本表（`question_status` 只對本次各組計算）。

## 4. 預先聲明的限制（補充實際觀察）

1. 主要風險如預登 §1 反方風險 1 所述：**P1 的影像巢狀規則會把同鏡頭裡的不同人併掉**。標籤對顯示錯併集中在「目標框被刪、另一個人的框被留下」（A\|T、B\|T、C\|T 合計 635）。這不是 GT 隔離問題：GT 只在評分端統計錯併。
2. 錯併率是 oracle 線量到的；真實答案（N5 快取）下目標框被刪的後果不會更輕。
3. E5 桶分類使用 clone 內 `tracker_lost_decomp` 的 `split_kind`；其是否與 #885 合併後 main 上的版本逐位元相同，**未核對**（預登 §10 裁定 2 要求合併後從 main 匯入）。
4. 數字為探索性；θ_X 取自 #885 `6a34ace8` 的 summary，#885 合併時是否更動，未核對。

## 5. 重現與 LOCAL 產物

```sh
PYTHONPATH=src python scripts/evaluation/tracker_p1p3.py --entry A12 --pack local/evidence/e8-pack-20261128/pack \
  --n5-run local/evidence/tracker-n5-cloud-20261201/r1 --report local/evidence/tracker-p1p3-20261201/a12.json
PYTHONPATH=src python scripts/evaluation/tracker_p1p3_eval.py --stage gates --pack local/evidence/e8-pack-20261128/pack \
  --mac-index local/evidence/e8-pack-20261128/mac_index.json --gt-dir local/evidence/e3-gt-rebuilt-20261130 \
  --gt-dir local/evidence/e6-formal-20261127 --allow-rebuilt-gt --f4-report local/evidence/f4-658-20261122/report.json \
  --n5-run local/evidence/tracker-n5-cloud-20261201/r1 --ledger local/evidence/api-usage/usage.jsonl \
  --arms-dir local/evidence/tracker-p1p3-20261201/arms --a12-report local/evidence/tracker-p1p3-20261201/a12.json \
  --out local/evidence/tracker-p1p3-20261201/gates.json
PYTHONPATH=src python scripts/evaluation/tracker_p1p3_eval.py --stage score <同上> --gates local/evidence/tracker-p1p3-20261201/gates.json \
  --out local/evidence/tracker-p1p3-20261201/score
PYTHONPATH=src python -m pytest tests/evaluation/test_tracker_p1p3.py -q
```

| 產物 | 位置 | SHA-256 | 可重產 |
| --- | --- | --- | --- |
| A12 報告 | LOCAL `tracker-p1p3-20261201/a12.json` | `6e7844d02299319bf3ea098f06532b7446f21957f0a1e627cd6986d7224d1701` | 可（決定性） |
| 閘門 | `docs/evaluation/tracker_p1p3_20261201/gates.json`（LOCAL 同名） | `56f80dca68bbb8d1183c5a4ac25d7e278f9498d20c57cd25ce867cdf89564007` | 可 |
| 評分結果 | `docs/evaluation/tracker_p1p3_20261201/results.json`（LOCAL `score/results.json`） | `471e6a3be163050e3453012011716922f493a13d4c3582a0e046bea2d2a963d9` | 可 |
| 逐 tick 輸出（12 組 × 28 段 rows／log，約 30 MB） | LOCAL `tracker-p1p3-20261201/arms/<組>/<段>.{rows,log}.json` | 全部 json 逐檔雜湊再雜湊：`25657fff4fddcb5b9232c7797692893ba4724fccf398e33886ddf82305a1d646` | 可（決定性） |
| N5 快取（只讀可得性與延遲） | LOCAL `tracker-n5-cloud-20261201/r1/answers.jsonl` | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` | 不可（付費回答；不重問） |

## 6. 實際產出 / Actual output
- Model / effort: Claude Sonnet 5.5（接續 session；效果等級 UNKNOWN）
- PR / commits: 無 PR；分支 `claude/feat-tracker-p1p3`：`80238efe`（預登）、`01735b41`（程式＋測試）、`e0723bd2`（診斷補強）；本結果文件待提交
- Files changed: `docs/evaluation/TRACKER_P1P3_RESULTS_20261201.md`、`docs/evaluation/tracker_p1p3_20261201/{gates,results}.json`
- Commands run and results: 見 §5；閘門全過、評分完成
- Verified: 閘門 G0–G7、A12、決定性、0 付費（帳本 12,736 列不變）
- Not verified: E5 桶分類與 #885 main 版的一致；#885 的 θ 數字是否變動；未跑 `STACK-P2`（預登規定待協調者裁定）；pytest 輸出只見逐項通過點，未記總數
- Deviations, UNKNOWN items and follow-ups: 未 push、未開 PR、未在 issue 留言
