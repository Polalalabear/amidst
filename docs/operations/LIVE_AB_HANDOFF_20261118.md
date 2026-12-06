# LIVE A／B 接回交接

## D422 ENTRY 與 A／B 驗收
原檔：docs/operations/LIVE_ENTRY_D422_20261129.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 8791 展示延後。#589 的 R-4 未過，#566 實機結果 `PARTIAL/MISPICK`。
2. D273 凍結題在 tick 62 補掃由 7 台到 8 台，ENTRY 0→1 筆；正確自動接回仍 `null`。
3. 藍衣合成案例在 5 m 時需確認：tick 47 提示，48 人工接回；原 23.5 s 事件原因 `UNKNOWN`。

## D422 A／B 同局
原檔：docs/operations/LIVE_MODE_AB_HANDOFF_20261129.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

4. A/B 實機同局為 11／10 ticks，7 個 UNKNOWN，B 有兩筆缺 `t_display`。
5. A／B 匯出要屬同 session，用 `.venv/bin/python -B scripts/live_ab_score.py --operator-json "$A_JSON" --system-json "$B_JSON" --out "$SCORE_JSON"` 評分；A 的 GT 只供評分。凍結重播與來源見 [#789](../engineering/live-relock/README.md#adaptive-entry-補掃)。D422 ENTRY 收據 `local/evidence/d422-live-entry-20261129/` 7 檔／10,611 bytes，`SHA256SUMS` SHA-256 `fc72abdc011a4864f5205f3a2ae3c811250cbf776351c3e690427bf4dd6fca82`；A/B 收據 `local/evidence/d422-live-ab-20261129/` 60 檔／3,124,256 bytes，`57cfd899a3bda5954cd1890bd6c0fa073607c5b06d8af2cec35e5cee5c7c00e7`。
