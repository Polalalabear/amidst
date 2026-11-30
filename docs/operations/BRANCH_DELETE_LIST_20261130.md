# 遠端分支刪除清單（2026-11-30，#865）

查詢方式：`gh api repos/Polalalabear/amidst/branches --paginate`（共 15 個分支）、`gh pr list --state open`、逐一 `gh api repos/Polalalabear/amidst/compare/main...<branch>` 取 `ahead_by`。查詢時間：2026-11-30，`main` 為 `350b0dd6`（本文件的 PR 合併後會再往前）。刪除由使用者在終端機執行，本文件的作者沒有刪除任何分支。

## 可刪（已合併到 main、`ahead_by == 0`、無開啟中 PR）

| 分支 | 對應 PR | 合併 SHA | ahead／behind main |
| --- | --- | --- | --- |
| `claude/docs-poster-revision-20261130` | [#860](https://github.com/Polalalabear/amidst/pull/860) | `350b0dd6` | 0／6 |
| `claude/feat-tracker-n6-n5` | [#858](https://github.com/Polalalabear/amidst/pull/858) | `a9eaef30` | 0／41 |
| `claude/feat-workbench-home-shader` | [#864](https://github.com/Polalalabear/amidst/pull/864) | `a4888754` | 0／20 |

## 保留

| 分支 | 理由 |
| --- | --- |
| `main`、`mainline/q1q5` | 整合分支與凍結的歷史分支 |
| `archive/*`（5 個） | 封存分支，依 AGENTS.md 保留 |
| `claude/feat-e4`（ahead 3）、`claude/feat-e8`（ahead 2） | 使用者指定保留；含未進 main 的證據提交 |
| `claude/docs-handoff-20261124`（ahead 1）、`claude/docs-handoff-20261128b`（ahead 2） | 使用者指定保留；ahead 不為 0 |
| `claude/feat-tracker-n1` | 有開啟中的 PR（[#862](https://github.com/Polalalabear/amidst/pull/862)） |
| `claude/docs-carryover-20261130` | 本批作業分支（#865）；PR 合併後再刪 |

## 刪除指令（一條，使用者在終端機執行）

```bash
for b in claude/docs-poster-revision-20261130 claude/feat-tracker-n6-n5 claude/feat-workbench-home-shader; do gh api -X DELETE "repos/Polalalabear/amidst/git/refs/heads/$b" && echo "deleted $b"; done
```
