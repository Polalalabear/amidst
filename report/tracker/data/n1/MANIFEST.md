# 數據清單：最小追蹤器骨架（N1）

- 狀態：**第二階段搬入**（v0.1 只列出現行路徑，檔案仍在 `docs/evaluation/`，本資料夾尚無數據檔）。
- 規則：數字只從下列結果檔抄錄；LOCAL 產物只列 `local/…` 相對路徑與 SHA-256，不進 git。

## 文件（repo）

- `docs/evaluation/TRACKER_N1_20261130.md`（SHA-256 `7eb1ede77e3964572d2669ceb60c030edff10ca66b41747c8a948b51c6c94bc4`）

## 結果檔（repo，現行路徑）

| 路徑 | SHA-256 |
| --- | --- |
| `docs/evaluation/tracker_n1_20261130/entry_a.json` | `fbca7091c1f5594b88283e286c78c5847fdbe9b947700c42479e07611ccbf2cb` |
| `docs/evaluation/tracker_n1_20261130/entry_b.json` | `8463f180d9f869287a716c5f621b911063178a2c9325dcf08b8bce65195b9a03` |

## LOCAL 產物（不進 git）

| 路徑 | SHA-256 |
| --- | --- |
| `local/evidence/ 下的逐 tick 輸出（暫存，可由 tracker_n1.py --entry arms 決定性重產）；逐段 SHA-256 在 arms_report.json，其 SHA-256 記在 entry_b.json 的 inputs.arms_report_sha256` | `UNKNOWN（暫存，未在文件列出路徑）` |
