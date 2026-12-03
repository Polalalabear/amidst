# LIVE 重鎖與 ENTRY 補掃

## Adaptive ENTRY 補掃
原檔：docs/engineering/LIVE_ADAPTIVE_ENTRY_DESIGN_20261128.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 原 D273 實跑 tick 62 已掃到 ENTRY；漏掃發生於同來源的 fallback 重播。
2. 補掃使首次排到 ENTRY 從 tick 64 提前到 62，該 tick 由 7 台增為 8 台。
3. 兩個 adaptive 臂各跟對 43/69、失聯 13/69、錯接 1 次；R-4、R-5 仍未過。
4. MPS 各一次的 capture→B p50／p95 為 815.6／1325.3 → 1047.3／1585.6 ms。
5. 四份 D273 凍結來源如下。重播按 [原命令](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/engineering/LIVE_ADAPTIVE_ENTRY_DESIGN_20261128.md#凍結重播) 呼叫 `replay_relock`，GT 在決策後才供評分；輸出 `$AMIDST_ARTIFACTS/MANIFEST.sha256` 涵蓋 10 檔，SHA-256 `fc6180534ed688712689ea196861b39c8dfcf86e9080fc3050ed396d06558175`。

| LOCAL 來源 | Bytes／檔數 | SHA-256 | 重建 |
| --- | ---: | --- | --- |
| `local/evidence/cx552-d-20261118/fresh/latency/adaptive-A4.t1raw.json` | 212,476／1 | `f3fce7d92315b22247f29cdf55182d5c95bf242150f7d3cd1a6e20e8774c1c69` | D273 凍結來源 |
| `local/evidence/cx552-d-20261118/fresh/latency/all-A4.t1raw.json` | 207,268／1 | `308de2c315b5e2ac696d194a9a357ca98c1a01a26fe126b346c08dfbac74d003` | D273 凍結來源 |
| `local/evidence/cx552-d-20261118/baseline-fixed/all/fixed__a4_route_baseline.t1raw.json` | 178,954／1 | `e2e0547748cd242da6d84a404235a4cf108be91cac3de0e7e96af2779fe574be` | D273 凍結來源 |
| `local/evidence/cx552-d-20261118/baseline-fixed/all/fixed__b4_route_baseline.t1raw.json` | 164,669／1 | `984481f8b6e1372507d3a6dd8f950e555b7da921ed06ae214d6eb93c3ee79483` | D273 凍結來源 |

## R1 重鎖重播
原檔：docs/engineering/LIVE_MODE_RELOCK_R1_20261118.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 同組配對的腳本位置速度 p95 1.4253 m/s。投影速度原量測行如下。

   Projected speed has N=150, p50 0.6615 m/s, p95 2.4494 m/s, maximum 5.7310 m/s.

2. D308 的 B4 跟對由 58/60 降至 23/60。
3. D331 固定觀測的 R-6 跟對恢復至 A4 67/95、B4 58/60。
4. R-5a 是 D326 的兩個固定／受控來源所定窄閘門，已接受。後續重播集的整體 R-5 自動錯接條件仍未過。 [D422](../../operations/LIVE_AB_HANDOFF_20261118.md)
5. relock 預設關閉，`t_short_s` 與外觀閾值仍 `UNKNOWN`。使用 `python -B scripts/live_mode/replay_relock.py` 讀凍結輸入；完整參數照 [原重播收據](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/engineering/LIVE_MODE_RELOCK_R1_20261118.md)。D331 LOCAL `local/evidence/cx588-d331-20261118/MANIFEST.json` 涵蓋 433 檔／55,723,922 bytes，SHA-256 `b8a9e5dd46ef583cef44ffb78a4728412a96240e5d93c90cd0d93990a77a65ad`。
