# 研究分支的歷史來源

## D176 分支封存
原檔：docs/history/RESEARCH_TIMELINE.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 當時有 106 分支、30 tags，刪 88、留 18、增 17 tags。
2. 當次驗證 328 個被引 commit 均可達。
3. `archive/*-end` 可指向合成 merge commit，讓已移除分支的末端成為 parents。它只掛在 tag 上，tree 取其中最新 parent。
4. Phase 1 用 `phase1-scoped-case123-20261014`、`archive/p1-school-scene-end`；Office 用 `archive/office-demo-visualization`、`archive/office-k1-k7-end`；r004／yyin 用 `archive/r004-yyin-main-pack`、`archive/r004-controlled-scene-end`；Q1–Q5 轉向用 `archive/q1q5-pivot-end`；暫停 3D 用 `archive/paused-3d-line`。
5. 查 [branch archive map](../branch_archive_map.csv) 的 `restore` 欄，或用 `python3 scripts/history/branch_archive.py restore --map docs/history/branch_archive_map.csv --branch <branch>` 列出還原命令。
