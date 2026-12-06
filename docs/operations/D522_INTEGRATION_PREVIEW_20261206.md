# D522 正式樹與遠端 main 整合預演

2026-12-06，依 [#999](https://github.com/Polalalabear/amidst/issues/999) 在隔離副本預演。[D522](https://github.com/Polalalabear/amidst/issues/93#issuecomment-7452835233) 核准的本機部署與正式冒煙見 [#998](https://github.com/Polalalabear/amidst/issues/998#issuecomment-7452892399)。

## 比對版本

| 用途 | 提交 |
| --- | --- |
| 正式 HEAD、D522 核准 pin | `db0daddc0e99482c8d85e30554bc7a1e74ad02df`，tree `8d4cc0150415fbb7f61446f9d15c1aaad129b84b` |
| 遠端 main | [`db83db91e258e1c79a2f15996a1070877fae6807`](https://github.com/Polalalabear/amidst/commit/db83db91e258e1c79a2f15996a1070877fae6807) |
| #963 文件更新版 | [`b18bdc7b511ab5068385e91be1cbbbeabcc2713c`](https://github.com/Polalalabear/amidst/pull/963/commits/b18bdc7b511ab5068385e91be1cbbbeabcc2713c) |
| #963 部署來源與正式提交的唯一父提交 | [`fa1ba71b7cc673557823c1daf559822e9c01cf32`](https://github.com/Polalalabear/amidst/pull/963/commits/fa1ba71b7cc673557823c1daf559822e9c01cf32) |
| #919 部署來源及受測 PR head | [`9fe92c8d962642e392efac8797620c80ce993666`](https://github.com/Polalalabear/amidst/pull/919/commits/9fe92c8d962642e392efac8797620c80ce993666) |
| 共同基準 | [`ecf6caf1a52f155083cff40976adc8165e0126f1`](https://github.com/Polalalabear/amidst/commit/ecf6caf1a52f155083cff40976adc8165e0126f1) |

正式 HEAD 與遠端 main 分別有 19、9 個獨有提交。從共同基準算，兩邊變更 48、12 個路徑，交集為 0。#963 與 #919 有兩個共同修改的路徑，`frontend/workbench-v2/ui-shell.mjs` 與 `frontend/workbench-v2/ui.css`。正式提交以完整差異納入 #919 的六個檔案，但 #919 的 head 在正式提交的祖先檢查回傳 1。

## 兩種順序

| 遠端 main 起點後的順序 | 第一步 tree | 第二步 tree |
| --- | --- | --- |
| #963 → #919 | `3af055312ccb5e3b1491761f92f1599b4b4a674d` | `81014ffe839128272825433a4c8feeeb2512ca33` |
| #919 → #963 | `67cc563b1a5f706f566625159dc67f9954161f74` | `81014ffe839128272825433a4c8feeeb2512ca33` |

四步 `git merge-tree --write-tree` 均回傳 0，末樹完全相同。比正式樹多 16 個差異路徑，其中 12 個來自遠端 main 的 #992／#994／#996（交接、Phase 1 清理與權威 pin 清單），另 4 個是 #963 的 #998 文件更新（索引、pin 手冊、升級收據及預錄入口）。`frontend/`、`src/`、`tests/`、`launchers/` 的差異為 0，兩個末樹對正式樹的 `git diff --check` 皆通過。若用部署時的 #963 `fa1ba71b` 重跑，兩種順序同得 `abc325a4c7b82b18be5adae5c24ec22bd6f08ee6`，只剩遠端 main 的 12 路徑差異。本文與手冊連結屬於 `b18bdc7b` 之後的文件提交，表中固定樹以 `b18bdc7b` 為準。

## 祖先與下次換版

兩個模擬末提交都以遠端 main 與兩個 PR head 為祖先，正式 `db0daddc` 的祖先檢查都回傳 1。兩個 PR 依預演順序進入 main 後，正式 checkout 仍無法直接快轉。

待 Claude 複審及使用者核准遠端整合後，先在隔離副本核對實際的遠端 main、兩份 PR 和產品差異。若實際 main 已承接正式 HEAD，可直接選精確的 main 提交做換版候選。若仍分歧，另案核准後可準備一個以正式 HEAD 為第一父、實際整合後 main 為第二父的部署候選。在兩種固定預演中，這個做法都無衝突、產生與相應的模擬 main 完全相同的樹，且 `git merge-base --is-ancestor` 對正式 HEAD 與模擬 main 均回傳 0。若實際樹有衝突或額外差異，先記錄路徑與原因，重新審查候選。

取得候選的精確 SHA、樹與父提交，並確認之後能透過已核准的交付途徑取得完整物件，再走[換 pin 流程](DEMO_8785_PIN.md#2-換-pin-流程)。單獨留在部署候選的 commit 不會隨 `fetch origin main` 取得。用當時正式 pin 作為 gate 基準，在同一候選重跑全項 gate、A4 工具列與 B4 時間軸回歸。取得使用者的換版核准後，在停機前照手冊驗 `FAST_FORWARD_OK`、核對收據時效及至少 8 GiB 可用空間。換版後用同一 SHA 做正式 Red B1、規則查詢及 A4／B4 冒煙。此次只有 Git 預演，未執行新候選 gate 或瀏覽器驗收。

## 重跑固定預演

在自己的 `git clone --shared --no-checkout` 中取得上述四個完整提交。動態 PR refs 適合取得歷史，重跑時仍用下列固定 SHA。指令僅產生樹與無 ref 的模擬提交物件。

```bash
set -e
demo=db0daddc0e99482c8d85e30554bc7a1e74ad02df
main=db83db91e258e1c79a2f15996a1070877fae6807
upgrade=b18bdc7b511ab5068385e91be1cbbbeabcc2713c
timeline=9fe92c8d962642e392efac8797620c80ce993666
git rev-list --objects --missing=error "$demo" "$main" "$upgrade" "$timeline" >/dev/null
git merge-base "$demo" "$main"
git rev-list --left-right --count "$demo...$main"

preview_commit() {
  git -c user.name='D522 preview' -c user.email=d522-preview@example.invalid \
    commit-tree "$1" -p "$2" -p "$3" -m 'D522 preview only'
}

preview_order() {
  local first_tree first end_tree end bridge_tree bridge
  first_tree=$(git merge-tree --write-tree "$main" "$1") || return
  first=$(preview_commit "$first_tree" "$main" "$1") || return
  end_tree=$(git merge-tree --write-tree "$first" "$2") || return
  end=$(preview_commit "$end_tree" "$first" "$2") || return
  printf '%s\n' "$first_tree" "$end_tree"
  test "$end_tree" = 81014ffe839128272825433a4c8feeeb2512ca33 || return
  git diff --check "$demo" "$end" || return
  git diff --name-status "$demo" "$end"
  git merge-base --is-ancestor "$main" "$end" || return
  git merge-base --is-ancestor "$1" "$end" || return
  git merge-base --is-ancestor "$2" "$end" || return
  if git merge-base --is-ancestor "$demo" "$end"; then return 1; else test "$?" = 1 || return; fi
  bridge_tree=$(git merge-tree --write-tree "$demo" "$end") || return
  test "$bridge_tree" = "$end_tree" || return
  bridge=$(preview_commit "$bridge_tree" "$demo" "$end") || return
  git merge-base --is-ancestor "$demo" "$bridge" || return
  git merge-base --is-ancestor "$end" "$bridge"
}

preview_order "$upgrade" "$timeline"
preview_order "$timeline" "$upgrade"
```
