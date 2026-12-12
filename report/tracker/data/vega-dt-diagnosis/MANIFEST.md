# T3｜Vega-U DT 退化診斷資料清單

讀法與重現命令見 [T3 手冊](../../../../docs/operations/TRACKER_VEGA_DT_DIAGNOSIS_20261205.md)。T3 讀取凍結輸入與既有模型回答，重播費用 USD 0。

## 來源提交及輸出

| 用途 | Git commit | SHA-256 |
| --- | --- | --- |
| Vega-U 既有摘要 | `629533e14ea02f96d82ddfad4094d6a725020808` | `30b196f05cf27186a16e664462742915f2401d1f3f309fd1e666d0131bc48aed` |
| Vega-U 既有回答（1 檔，500,480 B） | `629533e14ea02f96d82ddfad4094d6a725020808` | `d2966c8f581fa512842c254b6cea71c730941e34bfa8cec976cd127560aecd55` |
| Vega-U 追蹤模組 `tracker_calibrated_open_vlm.py` | `629533e14ea02f96d82ddfad4094d6a725020808` | Vega-U 固定摘要的 `code_sha256` |
| OpenAI DT 既有摘要 | `3c7c5d19bdb1851d87f58bbabb615a1c03c51224` | `7df33b10fa43ed1792abb218005d1cc9437dff2272756c73c71247782994bc38` |
| OpenAI DT 追蹤模組 `tracker_dt_softprior_pilot.py` | `3c7c5d19bdb1851d87f58bbabb615a1c03c51224` | OpenAI DT 固定摘要的 `inputs_sha256` |
| 本次可重建輸出 `summary.json` | `e83f3028031e6189fd3efe7cafbd62e8446805bc` | `37f2b67a602b3e141e0c443eef3ccbdda1ed9a207192714bdfe09327aec398e9` |

上列五個輸入檔按[手冊的相對路徑](../../../../docs/operations/TRACKER_VEGA_DT_DIAGNOSIS_20261205.md#重現)備妥，再用 `--pins` 指定目錄。兩案固定程式、鏡頭圖與評分端雜湊都寫在來源摘要或本次 `summary.json`。逐段輸出在記錄後驗前逐列重播，評分端另行打開 GT 並對齊 tick。

## LOCAL 輸入

| 路徑 | 本次用到的檔數／大小 | SHA-256 | 重建來源 |
| --- | ---: | --- | --- |
| `local/evidence/e8-pack-20261128/pack/` | 60 檔／18,299,225 B | `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be`（MANIFEST） | E8 Part 2 凍結包 |
| `local/evidence/e8-pack-20261128/mac_index.json` | 1 檔／42,470 B | `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a` | E8 凍結包索引 |
| `local/evidence/tracker-n5-cloud-20261201/r1/pairs.json` | 1 檔／771,535 B | `f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048` | N5 分組、配對與裁切證據 |
| `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` | 1 檔／2,346,446 B | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` | N5 歷史推論回傳，原回傳及到達時間不可逐位元重建 |
| `local/evidence/tracker-n5-cloud-20261201/r1/apply.json` | 1 檔／157,563 B | `cec1a3b19b20e260ef3efadb729993a8e18edb9d01d074727863bdb14bbbf247` | N5 凍結校準程式及原回傳 |
| `local/evidence/tracker-n6-20261130/scores.json` | 1 檔／6,702,398 B | `2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d` | N6 凍結分數 |
| `local/evidence/e3-gt-rebuilt-20261130/gt-boxes/` | 16 GT 檔／4,547,351 B | `e608060e8e3f944337ab86b9990c839a5d09ec62e25eb113a978043f15e83385`（父層 SHA256SUMS） | #882 採用的 E3 重建 GT |
| `local/evidence/e6-formal-20261127/gt-boxes/` | 12 GT 檔／742,022 B | `e929713224851394bca1adaea0008eb0076169f9b8265528a79131c3eda44efc`（父層 MANIFEST） | E6 凍結原 GT，沿用既有收據 |
| `local/evidence/f4-658-20261122/report.json` | 1 檔／275,769 B | `90edd70194db3fc9127286a5a8aadb8774588ad42feba11b1bc731049b31825c` | F4 凍結 Baseline 評分對照 |

實際使用的 28 檔 GT 逐段雜湊清單 SHA-256 為 `d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69`，由評分端固定。相關原始來源與重建方法見主線的 [N5](../../../../docs/evaluation/TRACKER_N5_CLOUD_20261201.md) 及 [N3-L 證據](../../../../docs/evaluation/TRACKER_N3_REID_20261201.md)。

## 驗證紀錄

2026-12-07 由 Codex 於提交 `e83f3028031e6189fd3efe7cafbd62e8446805bc` 實際執行手冊所載離線命令，使用上列五個固定輸入與凍結證據完成重現。全部 140 筆案例列雜湊皆通過，完成 28 個案例評分與 5 個診斷案例；整份重建的 `summary.json` 與上列 SHA-256 完全相符，未執行推論，費用 USD 0。
