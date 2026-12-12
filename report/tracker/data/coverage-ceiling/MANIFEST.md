# #965 資料與來源

- [方法、數字與重現指令](../../../../docs/operations/TRACKER_COVERAGE_CEILING_20261205.md)
- 指標 JSON 保存每場的種子時鐘、來源雜湊、全段分桶、主評分類別、上界及臂別輸出 SHA-256。逐 tick 評分稽核 CSV 留 LOCAL。
- E8 來源和 Baseline 聚合以 F4 凍結 16 場及 E8 整批數字核對。#929 和 #951 分別逐場以自己的原始 SHA-256 收據核對，共 252 筆。歷史 N3-L 凍結列另核對 28 筆。

## Git 成果

| 路徑 | Bytes | SHA-256 |
| --- | ---: | --- |
| `report/tracker/data/coverage-ceiling/summary.json` | 797,941 | `0d3467330938da422317e37cc4771eb1aee9945e902c048ff544b88b025d1801` |
| `report/figures/fig_tracker_coverage_ceiling.png` | 198,801 | `3588cfa3102e5f0987c1f9eb4e3a591988edf33a592509f71a95cb66fd995edc` |
| `report/figures/fig_tracker_coverage_ceiling.svg` | 123,752 | `91b4421709cd5a826919d236501cc15f62b041f3ff30097547410e018a743524` |

## LOCAL 輸入與逐 tick 稽核

| 路徑 | 檔案數 | Bytes | SHA-256 | 可否重建 |
| --- | ---: | ---: | --- | --- |
| `local/evidence/e8-pack-20261128/pack/MANIFEST.sha256` | 1 | 316,026 | `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be` | 依 E8 打包流程，覆蓋 2,872 個檔。 |
| `local/evidence/e8-pack-20261128/mac_index.json` | 1 | 42,470 | `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a` | 依 E8 打包索引重建。 |
| `local/evidence/f4-658-20261122/report.json` | 1 | 275,769 | `90edd70194db3fc9127286a5a8aadb8774588ad42feba11b1bc731049b31825c` | 由 F4 凍結來源計分。 |
| `local/evidence/tracker-n3-reid-20261201/arms/N3-L/` 的 `*.rows.json` | 28 | 2,111,218 | 逐檔 SHA-256 見 [N3-L 凍結報告](../n3-l/arms_report.json)，凍結報告 SHA-256 `2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13` | 由原 N3-L 歷史快取重播。 |
| `local/evidence/tracker-n5-cloud-20261201/r1/pairs.json` | 1 | 771,535 | `f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048` | 由 N5 原凍結輸入抽樣。 |
| `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` | 1 | 2,346,446 | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` | 歷史 API 回覆及時間，無法逐位元重建。 |
| `local/evidence/tracker-n5-cloud-20261201/r1/apply.json` | 1 | 157,563 | `cec1a3b19b20e260ef3efadb729993a8e18edb9d01d074727863bdb14bbbf247` | 由歷史 N5 回覆及凍結配對離線重建。 |
| `local/evidence/tracker-n6-20261130/scores.json` | 1 | 6,702,398 | `2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d` | 沿用 N6 凍結本機外觀得分。 |
| `local/evidence/openai-full-950/answers.jsonl` | 1 | 1,509,527 | `f9b8a09893ba067fac0e00b5649a72c26c8ff5589ca6f97ac81890105f6c0648` | 歷史 API 回覆及時間，無法逐位元重建。 |
| `local/evidence/openai-full-950/summary.json` | 1 | 95,308 | `1747c909e31f258c13b587f50b3afd82dc51eca0cb509244e7bb37af2426f0a6` | 由 [#951 `score`](https://github.com/Polalalabear/amidst/blob/7451957da8e5d8ae8da768c223af41a3acff1718/docs/engineering/OPENAI_FULL_950.md) 重建。 |
| `local/evidence/e3-gt-rebuilt-20261130/gt-boxes` | 16 | 4,547,351 | 依 `CASE SHA256\n` 排序匯總，`23ee6871a5cb29a0732ae6449d6c3fa56d5be72b2006afe8764daec4e77e64c6` | 按核准 E3 重建方法。 |
| `local/evidence/e6-formal-20261127/gt-boxes` | 12 | 742,022 | 依 `CASE SHA256\n` 排序匯總，`fcc9f59fd952a7dfbf99d14eaea87bdd4b0e9dc35f94bf92cd664a066b7efdfb` | 沿用 E6 原凍結 sidecars。 |
| `local/evidence/tracker-coverage-ceiling-965/ticks.csv` | 1 | 5,863,355 | `052041f7b373d7f19ba13a01751b42e70bb765740aa65bc0d7295b9fd72cfde0` | 本次腳本可重建，含 77,638 筆。 |
