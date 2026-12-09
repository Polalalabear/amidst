# #911 實驗 B／C 產物清單

探索性評估，28 段、16 家族，支出 USD 0。

| 檔案 | 位元組 | SHA-256 |
| --- | ---: | --- |
| `summary.json` | 36114 | `5154e42e92ef9cd4100188472675be39bf431bb73cfefd50229cb8af6aca3476` |
| `tau_sweep.json` | 281262 | `93fa8d4066c7faaf5dffb95554a67781bfe0b45701c80ff2c111a6741d85713e` |
| `latency_bench.json` | 4314 | `f534e9b4cb02203f9140ef1b28e44a47f19c58deba2ee431d1e73d7513679ad3` |
| `fig_pareto_n3l.svg` | 95990 | `89f4b99c79bf00be752283e493804566e026f224f8cc1d7e17abb06dde193feb` |
| `fig_pareto_n3l.png` | 347944 | `68334145fc3b625c0ec2dc0cccf03faf1779327dd2c8f199166ebeedc24cf681` |

圖與掃描可由凍結輸入重產。重新量測的 wall-clock 時間會浮動。

## 輸入

| 檔案或來源 | SHA-256 |
| --- | --- |
| `approved_gt_file_list` | `d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69` |
| `configs/q1q5/graphs/r004/camera_graph_v3.json` | `9896be113bf6e2b5f2d9344f1227484674fda2c2bb983d32a70d8ffcc4adfc7e` |
| `local/data/reid-osnet-ain-20261130/osnet_ain_x1_0_msmt17.onnx` | `f11a8fa82c3980f13f563210ddf197346bbd8d1bd0dca364c4ad6c4e39794116` |
| `local/evidence/e8-pack-20261128/mac_index.json` | `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a` |
| `local/evidence/e8-pack-20261128/pack/MANIFEST.sha256` | `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be` |
| `local/evidence/f4-658-20261122/report.json` | `90edd70194db3fc9127286a5a8aadb8774588ad42feba11b1bc731049b31825c` |
| `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` |
| `local/evidence/tracker-n5-cloud-20261201/r1/apply.json` | `cec1a3b19b20e260ef3efadb729993a8e18edb9d01d074727863bdb14bbbf247` |
| `local/evidence/tracker-n5-cloud-20261201/r1/pairs.json` | `f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048` |
| `local/evidence/tracker-n6-20261130/scores.json` | `2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d` |
| `report/tracker/data/n3-l/arms_report.json` | `2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13` |
| `report/tracker/data/n3-l/entry_b.json` | `8a705d56f8dbb523bb393946a453b717d42c9c8bd3c7653a9eee56484d7f89f6` |
| `report/tracker/data/tau-sweep/tau_eval.json` | `962ffa8c524fc7ae73a3786219d5add6a0c1bec9558de1ae834660410fe41141` |
| `report/tracker/data/tau-sweep/tau_report.json` | `44a7155b53147f98105071a5484e44992369caac481387f37bac719d65a9a07a` |
| `src/amidst/evaluation/e3_scoring.py` | `acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08` |
| 本機 ONNX Runtime C ABI 動態庫 | `033c67e1b06420827a00cffe9e6c63895b3fd0ef5d2044e392822a35b354d48d` |

影格裁切座標、單檔大小與 SHA-256 見 `latency_bench.json`。凍結 N1／N3 逐段列的 SHA-256 見 `../tau-sweep/tau_report.json`。GT 檔案保留於 LOCAL，評分讀取的清單以整體 SHA-256 綁定。
