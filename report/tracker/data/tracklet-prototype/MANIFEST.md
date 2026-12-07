# 數據清單：M3-a（#925）Tracklet 單次查詢證據傳播與 ByteTrack 低分框保留離線原型

- 狀態：**已完成**（歷史 v1.0 凍結結果，2026-12-05，0 USD 離線原型，身分維持 `UNCONFIRMED`；凍結 `summary.json` 之精確產出來源為歷史 PR head commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`。#932 審查僅修訂程式、測試與文件，未進行 28 段完整研究重跑，凍結 `summary.json` 數值與檔案皆未變動）。
- 驗證狀態（#932 修訂版）：Codex 已執行 focused pytest（`9 passed`）且 `git diff --check` 通過；未重跑完整 28 段離線原型，因此現行程式碼與未來重跑輸出應與歷史凍結 `summary.json` 明確區分。
- 規則：所有數字只從下列歷史凍結結果檔抄錄；LOCAL 產物只列 `local/…` 相對路徑與 SHA-256，不進 git。
- 探索性與 GT 聲明：重用 28 段凍結測試集、未做多重比較校正；E3 之 16 段使用重建 GT（`gt_pinned_to_e8_r1: false`）。

## 文件（repo）

- `docs/evaluation/TRACKER_TRACKLET_PROTOTYPE_20261205.md`（#932 審查修訂版以現行 git 版本為準，不列新檔雜湊以免隨文件編修變動；歷史凍結 v1.0 版位於 commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`，雜湊 `0ce72ba197201b3ea22328cf6a17021793528fe28100bb183f7454a6cb7927ca`）
- 本清單 `MANIFEST.md`（#932 審查修訂版以現行 git 版本為準，不列新檔雜湊）

## 結果檔與程式

| 路徑 | SHA-256 | 備註 |
| --- | --- | --- |
| `report/tracker/data/tracklet-prototype/summary.json` | `f8269c43032f633b1b6057b20ebe977d7095c27878fd6cc5093589db2c497b26` | 歷史凍結 v1.0 結果檔（未改動；精確來源為歷史 PR head commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`，非 #932 新版程式重跑產出） |
| `scripts/evaluation/tracker_tracklet_prototype.py` | `a77227a5a436820a36dfe2b9747106265847635a5ad9e15ea003a087bd71c794` | #932 現行修訂版（未執行 28 段完整研究重跑，重跑輸出將屬新版程式碼產出而非歷史凍結 `summary.json`）；歷史凍結 v1.0 執行版（commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`）雜湊為 `21473be750a54ada29a71393685521eab730a77e444ea0b77b7db83402e9843b` |
| `tests/evaluation/test_tracker_tracklet_prototype.py` | `a8e7005746512a4bbd86f4e786252d0b38625eff62566d98a22ed405bbeb6072` | #932 現行修訂版（Codex 執行 focused pytest `9 passed`，`git diff --check` 通過）；歷史凍結 v1.0 測試版（commit `0a0e63d236c3d5e3d9e3da12b6faa0f7dde4d3cf`）雜湊為 `5cbccd0c5c02190989622ef62cb542f045b41f70059caae8fadf05ac1cf0a128` |

## LOCAL 產物（不進 git）

- 完整清單（`local/…` 相對路徑、SHA-256、能否重建）見 `docs/evaluation/TRACKER_TRACKLET_PROTOTYPE_20261205.md` 第 4 節。
