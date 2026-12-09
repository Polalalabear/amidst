# N6 S3 矩陣資料清單

[實驗 D](https://github.com/Polalalabear/amidst/issues/912) 的離線重播產物，支出 0 USD。

| 輸出路徑 | SHA-256 |
| --- | --- |
| `report/tracker/data/n6-s3-matrix/summary.json` | `7546093ac12ff5ffecd5d64f5d6306447944bad3528e200ef9bf966b729e812f` |
| `report/tracker/data/n6-s3-matrix/matrix.json` | `19f8aff3cf87d1ca95c5d1b9f3d5cad55bb725cf7a89014ad87c5adbd1899ddf` |

## 來源

| 來源 | 大小／檔數 | SHA-256 | 重建方式 |
| --- | --- | --- | --- |
| `configs/evaluation/e6_scenarios_frozen_v1.json` | 39,420 B／1 檔 | `5bab27666bddcf4c4e089f8e442d19d263540e3ff158ca17ad8565c6e601b338` | repo 凍結劇本目錄 |
| `configs/q1q5/graphs/r004/camera_graph_v3.json` | 25,152 B／1 檔 | `9896be113bf6e2b5f2d9344f1227484674fda2c2bb983d32a70d8ffcc4adfc7e` | repo 釘選圖 |
| `local/evidence/e8-pack-20261128/mac_index.json` | 42,470 B／1 檔 | `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a` | E8 凍結索引 |
| `local/evidence/e8-pack-20261128/pack/MANIFEST.sha256` | 316,026 B／1 檔 | `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be` | E8 pack，以清單逐檔驗證本次讀取的 Part-2 檔 |
| `local/evidence/f4-658-20261122/report.json` | 275,769 B／1 檔 | `90edd70194db3fc9127286a5a8aadb8774588ad42feba11b1bc731049b31825c` | F4 #658 凍結評分 |
| `local/evidence/tracker-n6-20261130/scores.json` | 6,702,398 B／1 檔 | `2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d` | N6 §14.1，凍結影格及權重 |
| `local/evidence/{e3-gt-rebuilt-20261130,e6-formal-20261127}/gt-boxes/` | 5,289,373 B／28 檔 | `d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69` | 依 case_id 排序的逐檔 SHA-256 清單。E3 見第 0 階段 §7.7，E6 為原始釘選 |
| `report/tracker/data/n6/closed_loop.json` | 234,924 B／1 檔 | `610f7414dc0f0909504ded8b82e68edced886b7e1c9dd7c5885576a214c74459` | N6 §14.1 |
| `report/tracker/data/n6/frames.json` | 7,961 B／1 檔 | `b2db54b2d258c63a6ff157d1ce7d83ad58cf780c9987c00a64763a3c1ebb3b2e` | N6 §14.1 |
| `src/amidst/evaluation/e3_scoring.py` | 26,922 B／1 檔 | `acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08` | F4 釘選評分器 |

程式檔 SHA-256 與凍結權重來源見 `summary.json`。GT、凍結分數、模型權重與影格留在 LOCAL。
