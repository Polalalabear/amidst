# 工程檢查

## 架構守門（#307）
原檔：docs/engineering/ARCHITECTURE_GUARD_20261102.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 權威變更比對 pin 所指來源 commit、HEAD blob 和工作樹 bytes。
2. 修改已登錄權威的收據必須對應有效 pin，要求的來源 commit 須為受檢 HEAD 的祖先。
3. GT 隔離依 import／字串靜態規則及逐路徑例外核對。
4. Schema literal 登錄表示有來源可追查，核准狀態仍以其權威紀錄為準。
5. 執行 `python scripts/check_architecture_guard.py --repo . --base "$BASE"`。PR 的 BASE 取 base SHA，其他事件按 [CI](../../.github/workflows/ci.yml) 的基準邏輯；歷史收據以原檢查版本核對。
