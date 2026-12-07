# 數據清單：N3-L 離線反向平滑與固定延遲平滑比較（#926）

- 狀態：**已產生（歷史凍結結果）**（v1.0 凍結結果 `summary.json` 產自歷史 PR head `34ca9ac4c8c6eb20486f83bd060cdf03749d8047`，2026-12-05，0 USD，探索性 28 段評估，E3 GT 為重建檔 `gt_pinned_to_e8_r1: false`；review 後已修補缺口防呆、AST 測試與文件表述，經 Codex 執行聚焦 `pytest` 通過 7 項且 `git diff --check` 通過，**未執行完整研究重跑**，歷史凍結結果與修訂後之現行程式／測試明確區分）。
- 規則：數字只從下列結果檔抄錄；LOCAL 產物只列 `local/…` 相對路徑與 SHA-256，不進 git。

## 文件與程式（repo）

> 以下明確區分產生凍結 `summary.json` 的歷史來源（PR head `34ca9ac4c8c6eb20486f83bd060cdf03749d8047` 之 v1.0 快照）與 review 修訂後之現行版本。現行修訂文件以目前 git 版本為準，不另列新 SHA-256（避免隨文件更新變動）；現行程式與測試已由 Codex 驗證聚焦 `pytest`（7 passed）與 `git diff --check`（passed），未進行完整研究重跑。

- `docs/evaluation/TRACKER_OFFLINE_SMOOTHING_20261205.md`（現行修訂版請見目前 git 版本，不另列新 SHA-256；歷史 v1.0／`34ca9ac4c8c6eb20486f83bd060cdf03749d8047` SHA-256：`6f8ed17e04f7d8bf4cab9a5c5ce1b6d8b0d4e3fede4e88fe7703a9085de3214e`）
- `scripts/evaluation/tracker_offline_smoothing.py`（現行 SHA-256：`1214e8dfef22e675b2988f56103c4c61c94dfb4c5b77a6e4b9cf8b5c6a6ac920`；歷史 v1.0／`34ca9ac4c8c6eb20486f83bd060cdf03749d8047` SHA-256：`ff79f7fe2bd57e51aeb0d223add11562eb308dc60bbd128e69e69b204cf0fc7a`，為凍結 `summary.json` 之確切產生來源）
- `tests/evaluation/test_tracker_offline_smoothing.py`（現行 SHA-256：`08051c2cabcf3503d05a2ea78087545ef883fe5803f078dd4b071815e256260f`；歷史 v1.0／`34ca9ac4c8c6eb20486f83bd060cdf03749d8047` SHA-256：`4eedfd0850f7a1c01f7c4a18a6d8fbaa48576e0bea702773f8c5172c6e1c39ab`）

## 結果檔

| 路徑 | SHA-256 |
| --- | --- |
| `report/tracker/data/offline-smoothing/summary.json` | `1ebe94a67a123a1c9a3112a5018868695cf5a4785ca1c0b1e7c9bc14375e7f50` |

- 來源與範圍：本結果檔為歷史 PR head `34ca9ac4c8c6eb20486f83bd060cdf03749d8047`（v1.0 腳本 SHA-256 `ff79f7fe2bd57e51aeb0d223add11562eb308dc60bbd128e69e69b204cf0fc7a`）產生之凍結摘要，未以現行修訂腳本（`1214e8dfef22e675b2988f56103c4c61c94dfb4c5b77a6e4b9cf8b5c6a6ac920`）執行完整研究重跑或重新產出。

## LOCAL 產物（不進 git）

- 本實驗未產生額外大型 LOCAL 產物；所讀取的凍結 LOCAL 輸入清單與 SHA-256（pack、`mac_index.json`、F4 報告、N5 快取、N6 分數與 GT 清單）見 `docs/evaluation/TRACKER_OFFLINE_SMOOTHING_20261205.md` 第 4 節與 `summary.json` 的 `inputs` 欄位。
