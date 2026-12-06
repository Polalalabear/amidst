# 數據清單：N3-L 離線反向平滑與固定延遲平滑比較（#926）

- 狀態：**已產生**（v1.0，2026-12-05，0 USD，探索性 28 段評估，E3 GT 為重建檔 `gt_pinned_to_e8_r1: false`）。
- 規則：數字只從下列結果檔抄錄；LOCAL 產物只列 `local/…` 相對路徑與 SHA-256，不進 git。

## 文件與程式（repo）

- `docs/evaluation/TRACKER_OFFLINE_SMOOTHING_20261205.md`（SHA-256 `6f8ed17e04f7d8bf4cab9a5c5ce1b6d8b0d4e3fede4e88fe7703a9085de3214e`）
- `scripts/evaluation/tracker_offline_smoothing.py`（SHA-256 `ff79f7fe2bd57e51aeb0d223add11562eb308dc60bbd128e69e69b204cf0fc7a`）
- `tests/evaluation/test_tracker_offline_smoothing.py`（SHA-256 `4eedfd0850f7a1c01f7c4a18a6d8fbaa48576e0bea702773f8c5172c6e1c39ab`）

## 結果檔

| 路徑 | SHA-256 |
| --- | --- |
| `report/tracker/data/offline-smoothing/summary.json` | `1ebe94a67a123a1c9a3112a5018868695cf5a4785ca1c0b1e7c9bc14375e7f50` |

## LOCAL 產物（不進 git）

- 本實驗未產生額外大型 LOCAL 產物；所讀取的凍結 LOCAL 輸入清單與 SHA-256（pack、`mac_index.json`、F4 報告、N5 快取、N6 分數與 GT 清單）見 `docs/evaluation/TRACKER_OFFLINE_SMOOTHING_20261205.md` 第 4 節與 `summary.json` 的 `inputs` 欄位。
