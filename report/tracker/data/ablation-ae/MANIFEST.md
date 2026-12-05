# #910 資料清單

本次離線重播使用既有推論輸入與評分檔，新增付費呼叫 0 次。

| 結果檔 | SHA-256 |
| --- | --- |
| `entry_b.json` | `db2556187670fc4fe2367e1f3d015d672153a6d84422a8e50254c77615b333d5` |
| `summary.json` | `c5505c364e202aa873c008c244ef75e3f026250902b7f75805d14820d75bc9a1` |

| 輸入或參照 | SHA-256 |
| --- | --- |
| `local/evidence/e8-pack-20261128/pack/MANIFEST.sha256` | `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be` |
| `local/evidence/e8-pack-20261128/mac_index.json` | `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a` |
| `local/evidence/f4-658-20261122/report.json` | `90edd70194db3fc9127286a5a8aadb8774588ad42feba11b1bc731049b31825c` |
| `local/evidence/tracker-n6-20261130/scores.json` | `2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d` |
| `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` |
| `local/evidence/tracker-n5-cloud-20261201/r1/apply.json` | `cec1a3b19b20e260ef3efadb729993a8e18edb9d01d074727863bdb14bbbf247` |
| `local/evidence/tracker-n5-cloud-20261201/r1/pairs.json` | `f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048` |
| `report/tracker/data/n1/entry_b.json` | `8463f180d9f869287a716c5f621b911063178a2c9325dcf08b8bce65195b9a03` |
| `report/tracker/data/n3/entry_b.json` | `c472a723edd548a6d0337bfaa59fee518f57f45c28f734bb9961014e66edac08` |
| `report/tracker/data/n3-l/entry_b.json` | `8a705d56f8dbb523bb393946a453b717d42c9c8bd3c7653a9eee56484d7f89f6` |
| `report/tracker/data/n3/arms_report.json` | `7cdfff56224e4d6f125e26274c42c1fe7de700de9b9aac8f751a4b091031c173` |
| `report/tracker/data/n3-l/arms_report.json` | `2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13` |
| `configs/q1q5/graphs/r004/camera_graph_v3.json` | `9896be113bf6e2b5f2d9344f1227484674fda2c2bb983d32a70d8ffcc4adfc7e` |
| `src/amidst/evaluation/e3_scoring.py` | `acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08` |
| 按段排序的 28 筆 GT 檔案雜湊清單 | `d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69` |

N5 回答檔是歷史付費產物，重現本報告需沿用同一快取。其餘結果可用報告中的命令重產。
逐段 rows 的雜湊與程式雜湊見 `entry_b.json`。逐 tick rows、GT 與影像資料留在 LOCAL。
