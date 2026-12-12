# 數據清單：第 0 階段（Baseline 錯誤來源拆解與完美答案上限）

- 狀態：**已搬入**（v1.0）。結果檔由 `docs/evaluation/` 以 `git mv` 搬到本資料夾，內容未改，SHA-256 與搬入前相同。
- 規則：數字只從下列結果檔抄錄；LOCAL 產物只列 `local/…` 相對路徑與 SHA-256，不進 git。

## 文件（repo；預登與結果的完整紀錄，留在原處）

- `docs/evaluation/TRACKER_FIRST_REDESIGN_20261130.md`（SHA-256 `a535b0d7d825708b981e4f9826df51d0600c88964a9ef5be33039955916c79c4`）

## 結果檔

| 路徑 | SHA-256 |
| --- | --- |
| `report/tracker/data/stage0/breakdown.json` | `e7d3355998b459b2a47f039755ad8cba41f84ffba464420411194e2bf7d135b9` |
| `report/tracker/data/stage0/oracle.json` | `b1c10c1c664d27ffcd79030af5f32d817586855bd0232e30efc63505c7e8118c` |
| `report/tracker/data/stage0/wrong_camera_segments.json` | `8ec7e2017065750f4efb12444a7858c1d2f92f38c30e5faabfabaff47874a142` |

## LOCAL 產物（不進 git）

- 清單（路徑、大小、SHA-256、能否重建）見文件 `docs/evaluation/TRACKER_FIRST_REDESIGN_20261130.md` 的「重現與 LOCAL 產物」一節。
