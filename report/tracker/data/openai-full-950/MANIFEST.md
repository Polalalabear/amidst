# OpenAI 全量 E/K 實答與重播清單

重現命令及統計口徑見 [交付文件](../../../../docs/engineering/OPENAI_FULL_950.md)。
本目錄 [summary.json](summary.json) 為追蹤、來源及成本彙整，SHA-256 `56599c39df9bf7afb55e4fc6328a2e3f42cddb074b333760d8c784ad0f71294f`。

## 本次 LOCAL 輸出

| 路徑 | 檔數／大小 | SHA-256 | 用途與重建 |
| --- | ---: | --- | --- |
| `local/evidence/openai-full-950/answers.jsonl` | 1 檔／1,509,527 B | `f9b8a09893ba067fac0e00b5649a72c26c8ff5589ca6f97ac81890105f6c0648` | 1,792 筆有效回答與實測延遲。需保留原始回傳，無法逐位元重建 |
| `local/evidence/openai-full-950/ledger/usage.jsonl` | 1 檔／361,522 B | `a2023fe0c92ffa98154b9cafbf50c3571497a3e2ec48d639559deafe0950f500` | ApiGuard 1,635 筆帳本。需保留原始記錄 |
| `local/evidence/openai-full-950/summary.json` | 1 檔／95,308 B | `1747c909e31f258c13b587f50b3afd82dc51eca0cb509244e7bb37af2426f0a6` | 完整六組評分、逐段雜湊、校準與比較。由 `score` 離線重建 |
| `local/evidence/openai-full-950/pairs.json` | 1 檔／1,086,896 B | `99bfb4619a5c1b441c70c6ed2dd5d47d0bc0a3c10e0b3706ddade9d3c9f027e7` | 收集時綁定的題庫。可從凍結 N5 pairs 生成 |
| `local/evidence/openai-full-950/dry-160.json` | 1 檔／371 B | `daba9923ce1ad648019be351c4f820c98b857a3c32c1aa2b84499f57cb9f8cfb` | 初次預估，含當時 160 筆沿用與保守記帳狀態 |
| `local/evidence/openai-full-950/dry-163.json` | 1 檔／358 B | `d5d55d64f05bfa2a6f159569cecae0c5f4c674aee9556f84b7ba9854551d85f0` | 全量收集前預估，含前置三筆有效回答與保守記帳狀態 |
| `local/evidence/openai-full-950/initial-schema-error.jsonl` | 1 檔／137,937 B | `462d21c6cc230f8b28f9107043bc273967e1c9d9765cc9469454dbc969573574` | 封存 160 筆沿用及兩筆前置 schema 失敗回覆。第三筆保守占額留在帳本 |

## 固定輸入

| 來源 | 檔案或範圍 | SHA-256 |
| --- | --- | --- |
| N5 題庫 | `local/evidence/tracker-n5-cloud-20261201/r1/pairs.json`，1 檔 771,535 B | `f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048` |
| 歷史 OpenAI N5 回答 | `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl`，1 檔 2,346,446 B，供雙順序時計計算 | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` |
| N6 Re-ID 分數 | `local/evidence/tracker-n6-20261130/scores.json`，1 檔 6,702,398 B | `2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d` |
| v3.1 鏡頭圖 | `configs/q1q5/graphs/r004/camera_graph_v3_1.json` | `e250413a0d0a2aeb61bd98bb1763236b1e39127f919cee1ee3ca3bd906b78409` |
| E8 索引 | `local/evidence/e8-pack-20261128/mac_index.json`，1 檔 42,470 B | `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a` |
| E8 Part 2 凍結包 | `local/evidence/e8-pack-20261128/pack/`（本次用到 60 檔 18,299,225 B） | `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be`（MANIFEST） |
| 評分 | E3 重建（`local/evidence/e3-gt-rebuilt-20261130/gt-boxes/` 的 16 檔 4,547,351 B）、E6 原始（`local/evidence/e6-formal-20261127/gt-boxes/` 的 12 檔 742,022 B） | `d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69`（28 檔 SHA 清單） |
| F4 分數 | `local/evidence/f4-658-20261122/report.json`，1 檔 275,769 B | `90edd70194db3fc9127286a5a8aadb8774588ad42feba11b1bc731049b31825c` |
| N3-L | `local/evidence/tracker-n3-reid-20261201/arms/N3-L/`（逐段列 28 檔 2,111,218 B），逐檔 SHA 見 Git `report/tracker/data/n3-l/arms_report.json` | `2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13`（arms report） |

凍結 N5/E8 與 GT 的重建沿用 [N5 文件](../../../../docs/evaluation/TRACKER_N5_CLOUD_20261201.md)、[N3-L 文件](../../../../docs/evaluation/TRACKER_N3_REID_20261201.md)。固定比較來源的 commit 與摘要雜湊已隨彙整 JSON 保存。#937 沿用 160 筆的原始快取仍留在 `local/evidence/tracker-propb-20261205/answers.jsonl`（1 檔 139,853 B，SHA-256 `3587ba4f29bb710201c69a2579a48d087a63d161282c96ac9a5f6374e896d222`）。這些項目已核對來源影格與合成圖 SHA-256，重播只需要本次完整 answers。

## 帳本截止快照

[budget-snapshot.json](budget-snapshot.json) 記錄 D413 LOCAL 對帳收據、8 個歷史帳本和本次帳本的精確來源。歷史列截止 2026-12-05 12:21:36 UTC，本組截止 12:42:03 UTC。每個 ledger 的 SHA-256 都以該區間內的原始 JSONL 行計算。截止後追加的行由這份固定快照排除。獨立組裝器由原始列重算起點、重複 N5 抵扣及本次計費，並以此 manifest 上方公布的彙整雜湊做最終比對。

## E6-S03 推論端交接

- LOCAL `local/evidence/openai-full-950/E6-S03-replay-v1.json`，1 檔 274,831 B，SHA-256 `f99b8c0075900afb7a319bf17dd00adbc819d14e5e5418b9dbabd0cbce545f04`。由 `b740f506` 的 `export` 使用既有 OpenAI 回答產生。新版 `export` 所記的執行腳本 SHA 隨版本更新，下面六個逐組 rows SHA 做為對照。
- Clock `live-E6-S03-5hz-v1` 的 150 個顯示 tick 為 0–149，每 tick 200,000 µs。RGB index SHA-256 `eb1c8ac5a5abb9169c41d120bcc179b20b8db4053da7dd1573bcb872d7316bfa`。

| 組別 | E6-S03 canonical rows SHA-256 |
| --- | --- |
| `raw-tau0.2` | `40b83efee2be8428bd189cf93f5d4153acac4bffc0d7fe464d89a96c38902b83` |
| `raw-tau0.5` | `c8b50031111aeb1828003e59d67863a0bcace5415653eb2e55f043a2ac2486c1` |
| `calibrated-tau0.2` | `c540410ddd9d4bebf593d307bec2635b138d8de9faf73c43efb6d210f611f0d4` |
| `calibrated-tau0.5` | `bec1d3f44525bd117669ac1c634752fdea732669d02481b51607eddac8be3d6c` |
| `calibrated-dt-tau0.2` | `f49954b614477c193f0d4172b457c09f82beeb70eada36aa140a97ba29dac803` |
| `calibrated-dt-tau0.5` | `70b2b88517aa853ec7961cdc448c756afc12407da22013cc08168c0204ad3267` |
