# 數據清單：雲端看圖模型兩兩比對（N5 雲端）

- 狀態：**已搬入**（v1.0）。結果檔由 `docs/evaluation/` 以 `git mv` 搬到本資料夾，內容未改，SHA-256 與搬入前相同。
- 規則：數字只從下列結果檔抄錄；LOCAL 產物只列 `local/…` 相對路徑與 SHA-256，不進 git。

## 文件（repo；預登與結果的完整紀錄，留在原處）

- `docs/evaluation/TRACKER_N5_CLOUD_20261201.md`（SHA-256 `ed4657cb00a7a19779e8a2d6b46f1ac19278b42c46429d57bef4eced9e33e005`）

## 結果檔

| 路徑 | SHA-256 |
| --- | --- |
| `report/tracker/data/n5/eval.json` | `edfea64cf041e1f28fa01b833b0e7070988c0650d901400e126b8c839f19e37b` |
| `report/tracker/data/n5/rescore_review878/eval.json` | `8358b5811c938467c2593bf31c9a4f81a83309232f594de7e6757bb67ce9821d` |

## LOCAL 產物（不進 git）

| 路徑 | SHA-256 |
| --- | --- |
| `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` |
| `local/evidence/tracker-n5-cloud-20261201/r1/apply.json（原始版；重算版 c1e180dfb73adfd2176352e4393eb29eeb5131eab9bd2f5471183a71e22e1927 見 eval.json 的 inputs.apply_sha256）` | `cec1a3b19b20e260ef3efadb729993a8e18edb9d01d074727863bdb14bbbf247` |
| `local/evidence/tracker-n5-cloud-20261201/r1/pairs.json` | `f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048` |
