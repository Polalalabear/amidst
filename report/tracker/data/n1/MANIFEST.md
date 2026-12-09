# 數據清單：最小追蹤器骨架（N1）

- 狀態：**已搬入**（v1.0）。結果檔由 `docs/evaluation/` 以 `git mv` 搬到本資料夾，內容未改，SHA-256 與搬入前相同。
- 規則：數字只從下列結果檔抄錄；LOCAL 產物只列 `local/…` 相對路徑與 SHA-256，不進 git。

## 文件（repo；預登與結果的完整紀錄，留在原處）

- `docs/evaluation/TRACKER_N1_20261130.md`（SHA-256 `53fa3b678f6305b86d7d04ed4e4b9297056a82c3f65010bff7e4f9ab3fa419b1`）

## 結果檔

| 路徑 | SHA-256 |
| --- | --- |
| `report/tracker/data/n1/entry_a.json` | `fbca7091c1f5594b88283e286c78c5847fdbe9b947700c42479e07611ccbf2cb` |
| `report/tracker/data/n1/entry_b.json` | `8463f180d9f869287a716c5f621b911063178a2c9325dcf08b8bce65195b9a03` |

## LOCAL 產物（不進 git）

| 路徑 | SHA-256 |
| --- | --- |
| `local/evidence/ 下的逐 tick 輸出（暫存，可由 tracker_n1.py --entry arms 決定性重產）；逐段 SHA-256 在 arms_report.json，其 SHA-256 記在 entry_b.json 的 inputs.arms_report_sha256` | `UNKNOWN（暫存，未在文件列出路徑）` |
