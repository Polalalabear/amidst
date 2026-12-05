# 數據清單：M3-a（#925）Tracklet 單次查詢證據傳播與 ByteTrack 低分框保留離線原型

- 狀態：**已完成**（v1.0，2026-12-05，0 USD 離線原型，身分維持 `UNCONFIRMED`）。
- 規則：所有數字只從下列結果檔抄錄；LOCAL 產物只列 `local/…` 相對路徑與 SHA-256，不進 git。
- 探索性與 GT 聲明：重用 28 段凍結測試集、未做多重比較校正；E3 之 16 段使用重建 GT（`gt_pinned_to_e8_r1: false`）。

## 文件（repo）

- `docs/evaluation/TRACKER_TRACKLET_PROTOTYPE_20261205.md`（SHA-256 `0ce72ba197201b3ea22328cf6a17021793528fe28100bb183f7454a6cb7927ca`）

## 結果檔與程式

| 路徑 | SHA-256 |
| --- | --- |
| `report/tracker/data/tracklet-prototype/summary.json` | `f8269c43032f633b1b6057b20ebe977d7095c27878fd6cc5093589db2c497b26` |
| `scripts/evaluation/tracker_tracklet_prototype.py` | `21473be750a54ada29a71393685521eab730a77e444ea0b77b7db83402e9843b` |
| `tests/evaluation/test_tracker_tracklet_prototype.py` | `5cbccd0c5c02190989622ef62cb542f045b41f70059caae8fadf05ac1cf0a128` |

## LOCAL 產物（不進 git）

- 完整清單（`local/…` 相對路徑、SHA-256、能否重建）見 `docs/evaluation/TRACKER_TRACKLET_PROTOTYPE_20261205.md` 第 4 節。
