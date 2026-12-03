# LIVE 難題集

[H1–H5 答案表](../../../configs/evaluation/live_hardset_v1.json) 是 D331 的腳本化測試計畫，狀態為 `PLAN_V1_NOT_RECORDED`。按難題家族各自報告結果。答案表限離線評分與 A 端案例產製使用，B 端即時推論只消費相機觀測與當下可用的候選證據。

[LIVE A/B 介面](../../specs/LIVE_MODE_AB_V1.md) · [難題集計畫的固定版本](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/evaluation/LIVE_HARDSET_V1.md)

## ENTRY 偵測門檻
原檔：docs/evaluation/LIVE_DETECTION_20261117.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 固定 RGB 比較 ENTRY 0.05／0.15。
2. A4 跟錯率差 0.010526、跟對率差 0，通過 0.02 容許值，預設沿用 0.05。
3. 非 ENTRY 影格的偵測批次差 0；B4 錄製無 ENTRY，作不變對照。
4. 後續 [R-4／R-5 重播](../../engineering/live-relock/README.md#adaptive-entry-補掃) 為不同驗證。

## D273 近期候選排程
原檔：docs/evaluation/LIVE_DETECTION_SCHEDULE_D273_20261118.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 近期候選保留 2 s，現行鍵名 `recent_candidate_s`。
2. 固定 RGB 下 A4／B4 跟對率為 0.705263／0.966667，調整前後相同。
3. 當輪兩臂的 ENTRY 自動正確起鎖均為 `null`。
4. D282 接受排程。後續 #808 的 R-4／R-5 均未過，#809 實機為 `PARTIAL/MISPICK`。 [D422 收據](../../operations/LIVE_AB_HANDOFF_20261118.md)

## LIVE 難題集 v1
原檔：docs/evaluation/LIVE_HARDSET_V1.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. H1 長盲後重現、H2 同色並行後分開、H3 折返、H4 跳鏡、H5／H5c 為盲區及干擾對照。
2. H1／H4 正式判定採 graph 的覆蓋讀法。
3. 前 3 s 依模式標註，得列為 `excluded_window`。
4. D331 六類按腳本錄製；舊手動 smoke 的身分是工程試跑。
5. 固定目標 T，A-log 只作評分輸入。

## LIVE 室外覆蓋缺口
原檔：docs/evaluation/LIVE_OUTDOOR_COVERAGE_GAP_630_20261120.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. graph 未覆蓋 151/545 tick，其中室外 82、室內 69。
2. 前 3 s 只有 H1-1／H1-3 的 8/35 tick 缺少 14 m 內的鏡頭。
3. 只剩 W2 時距離 27.6 m，人物框高 13–15 px。
4. 其餘案例優先按起鎖／重鎖排查；鏡頭圖沿用 D74／D81 的授權範圍。
