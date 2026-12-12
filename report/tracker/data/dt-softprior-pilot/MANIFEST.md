# #922｜產物與輸入清單

重播使用凍結偵測、Baseline 記錄、影格、快取外觀分數、N5 既有回答及提交的鏡頭圖。GT 只供評分。

| 產物 | 位元組 | SHA-256 |
| --- | ---: | --- |
| `report/tracker/data/dt-softprior-pilot/summary.json` | 75496 | `7df33b10fa43ed1792abb218005d1cc9437dff2272756c73c71247782994bc38` |
| `docs/evaluation/TRACKER_DT_SOFTPRIOR_PILOT_20261205.md` | 7881 | `958c554bbd4b85fa433fa1e45483ad6f931cdd09306d5ea888f75f02470e21b1` |

上列兩個檔案可由本 pilot 重產。LOCAL 原始輸入留在本機，影格重產與 N6 分數方式見 [N6 紀錄](../../../../docs/evaluation/TRACKER_N6_N5_20261130.md)，N5 既有付費回答不可由本次 0 USD 重播重產。

| 輸入 | 位元組 | SHA-256 |
| --- | ---: | --- |
| `configs/evaluation/e3_live_cases_v1.json` | 44738 | `930e85fec4362315d11cea86886f9d84ce6a5b0cee10dc3e7802c6db4b99c50d` |
| `configs/evaluation/e3_reappearances_v1.json` | 37361 | `850a232d4aca832b87262ee32ea8497ae0e6be82c9ac8ea2d5dba6177236fe49` |
| `configs/evaluation/e6_scenarios_frozen_v1.json` | 39420 | `5bab27666bddcf4c4e089f8e442d19d263540e3ff158ca17ad8565c6e601b338` |
| `configs/q1q5/graphs/r004/camera_graph_v3.json` | 25152 | `9896be113bf6e2b5f2d9344f1227484674fda2c2bb983d32a70d8ffcc4adfc7e` |
| `configs/q1q5/graphs/r004/camera_graph_v3_1.json` | 25262 | `e250413a0d0a2aeb61bd98bb1763236b1e39127f919cee1ee3ca3bd906b78409` |
| LOCAL `local/evidence/e3-frames-rebuilt-20261130/MANIFEST.json` | 2135 | `906a0ed1bba30dc2623dbf38169dbf3acba76effaeb4e9b0c73bf55ae5db2938` |
| LOCAL `local/evidence/e3-frames-rebuilt-20261130/SHA256SUMS` | 3760850 | `44ae45c9d3fd84a7c1c58868ae145816ea674ca078e28129ee16750b005a64a6` |
| LOCAL `local/evidence/e3-gt-rebuilt-20261130/SHA256SUMS` | 1630 | `e608060e8e3f944337ab86b9990c839a5d09ec62e25eb113a978043f15e83385` |
| LOCAL `local/evidence/e6-formal-20261127/MANIFEST.sha256` | 1492521 | `e929713224851394bca1adaea0008eb0076169f9b8265528a79131c3eda44efc` |
| LOCAL `local/evidence/e8-pack-20261128/mac_index.json` | 42470 | `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a` |
| LOCAL `local/evidence/e8-pack-20261128/pack/MANIFEST.sha256` | 316026 | `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be` |
| LOCAL `local/evidence/e8-vega-pack-20261129/pack/MANIFEST.sha256` | 539356 | `fa87372c950d1cb9a45b49abea15bf4a98dbd4f4df7a376ac5cd49bf3df6503f` |
| LOCAL `local/evidence/f4-658-20261122/report.json` | 275769 | `90edd70194db3fc9127286a5a8aadb8774588ad42feba11b1bc731049b31825c` |
| LOCAL `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` | 2346446 | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` |
| LOCAL `local/evidence/tracker-n5-cloud-20261201/r1/apply.json` | 157563 | `cec1a3b19b20e260ef3efadb729993a8e18edb9d01d074727863bdb14bbbf247` |
| LOCAL `local/evidence/tracker-n5-cloud-20261201/r1/pairs.json` | 771535 | `f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048` |
| LOCAL `local/evidence/tracker-n6-20261130/scores.json` | 6702398 | `2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d` |
| `report/tracker/data/n1/entry_a.json` | 7201 | `fbca7091c1f5594b88283e286c78c5847fdbe9b947700c42479e07611ccbf2cb` |
| `report/tracker/data/n1/entry_b.json` | 90686 | `8463f180d9f869287a716c5f621b911063178a2c9325dcf08b8bce65195b9a03` |
| `report/tracker/data/n3-l/arms_report.json` | 30338 | `2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13` |
| `report/tracker/data/n3-l/entry_b.json` | 211312 | `8a705d56f8dbb523bb393946a453b717d42c9c8bd3c7653a9eee56484d7f89f6` |
| `report/tracker/data/n6/closed_loop.json` | 234924 | `610f7414dc0f0909504ded8b82e68edced886b7e1c9dd7c5885576a214c74459` |
| `report/tracker/data/n6/frames.json` | 7961 | `b2db54b2d258c63a6ff157d1ce7d83ad58cf780c9987c00a64763a3c1ebb3b2e` |
| `report/tracker/data/n6/single_point.json` | 16270 | `03d8905d3e6377f1fb46854c48130b2aa47022623b9640f919e15b48d789bf39` |
| `scripts/evaluation/e3_f4_run.py` | 20180 | `b98106b52de887c8a1b27cabe72c46c02ba562df39312b6263b467167c1ec680` |
| `scripts/evaluation/e3_f4_score.py` | 28678 | `ad8007b35fb0e6749d890991f8209ffee8754aa06b7177347c4922c984e3bd50` |
| `scripts/evaluation/e3_gt_rebuild.mjs` | 12070 | `c163b770332e4e5f1253a859f70010d9ddd7c0ea2cd75e2a15cacb46ca05ec3b` |
| `scripts/evaluation/tracker_dt_softprior_pilot.py` | 35923 | `8f206fa6108c1376c06c36b7c932a809eb95dfa3944dca27a13931cd981fa0f2` |
| `scripts/evaluation/tracker_n1.py` | 36960 | `9f07a26dc65540cfc8ec401fd3f6f0f3d40b41af6e76e31ece20025e5fa6165c` |
| `scripts/evaluation/tracker_n3.py` | 31090 | `580171df7f0308fcf3fbb224f1fe6fddb54fec852aafbc76fe34fc53fb8bdf1c` |
| `scripts/evaluation/tracker_n3_reid.py` | 17584 | `f45c18ab2050f2534b7280ee9d78e0f274daeb5e1e2ec34b1bac30f85d0fb833` |
| `scripts/evaluation/tracker_n6_appearance.py` | 15118 | `37bdf9f88fb8393ae55a652d4ab17b0ee6ffa4d15372dd4f67f4220bd5f64998` |
| `scripts/evaluation/tracker_n6_eval.py` | 29019 | `3d9ecc2a9a71247b8f8fcdfbde90fc6b3c2a4a78cec553eed73ed95ced736006` |
| `scripts/evaluation/tracker_n6_frames.py` | 10248 | `111fee08035c0a0b20087f8e32a0f92645bfbe70248cdf440df2490e72229162` |
| `scripts/evaluation/tracker_n6_scores.py` | 10655 | `1b40cb121600985be7cff8bb179eda028c8a58997e18328669996baf89979f5c` |
| `scripts/evaluation/tracker_stage0.py` | 39618 | `edbd6c3487e6eaeff76fbd23707c69311be3e2e41e9fb8f8ad823cfc0536b022` |
| `src/amidst/evaluation/e8_handoff.py` | 11874 | `2385ab423d576e2a3663ac515259a8adfe32f2d57aabb5da81f87044d0266e84` |
| `src/amidst/evaluation/e8_requests.py` | 24732 | `c5ee559dbd82f0e63cbaab03a8445825b283796f2e56f11fb80c2b8f819ad828` |
| `src/amidst/live_mode/color.py` | 2032 | `9a05abff5d98faf8db7a298a368388e854126ea4f7ef5623567f49217d9496e2` |
| `src/amidst/live_mode/server.py` | 38062 | `782f0291940de11ae0f4fbce4ce0366febf2a94d2912e081ac953113dd67b30e` |
| `src/amidst/live_mode/tracker.py` | 12154 | `6e06b122f7d078380baa1c260aeca556fdf52f20a5fd49081b63bab890b75ae0` |

評分側的 28 個 GT 檔案逐檔 SHA-256 及 original／rebuilt 來源記在 summary.json。按 case ID 排序的清單雜湊為 `d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69`。
