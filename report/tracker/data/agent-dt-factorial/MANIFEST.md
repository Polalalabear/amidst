# T2 數據與來源清單（#948）

- 基線程式分支點 `ecf6caf1`（#908）。DT 直接載入 #929 `3c7c5d19bdb1851d87f58bbabb615a1c03c51224` 的單檔並核對 SHA-256。
- 場景成員列表、輸入與程式 SHA、回覆排程 SHA、模型及帳本資訊、每格列雜湊均收於 `summary.json`。
- [方法與重現指令](../../../../docs/operations/TRACKER_AGENT_DT_FACTORIAL_20261205.md)

## Git 成果

| 路徑 | Bytes | SHA-256 |
| --- | ---: | --- |
| `report/tracker/data/agent-dt-factorial/summary.json` | 86,880 | `e20a9166d895dfb4007dcf4a20ea7ce5dac6766e2e30fa6336571e7e33c63171` |
| `report/figures/fig_tracker_agent_dt_factorial.png` | 200,618 | `ec8464fa34e2392c9f211f1b37a868c8a035dde898b1bdbdcf754e0476e7e5cb` |
| `report/figures/fig_tracker_agent_dt_factorial.svg` | 116,989 | `460c9cfe21158e69dfd5372b94408c6d39499b5ba15ba4dd4f61d7b4b85f03a7` |

## LOCAL 輸入

| 路徑 | 檔案數 | Bytes | SHA-256 | 可否重建 |
| --- | ---: | ---: | --- | --- |
| `local/evidence/e8-pack-20261128/pack/MANIFEST.sha256` | 1 | 316,026 | `e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be` | E8 打包流程可按已凍結輸入重建；本次僅讀偵測、Baseline 與評分索引所需成員。 |
| `local/evidence/e8-pack-20261128/mac_index.json` | 1 | 42,470 | `403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a` | 由 E8 打包索引重建。 |
| `local/evidence/f4-658-20261122/report.json` | 1 | 275,769 | `90edd70194db3fc9127286a5a8aadb8774588ad42feba11b1bc731049b31825c` | 由 F4 原評分流程重建。 |
| `local/evidence/tracker-n5-cloud-20261201/r1/pairs.json` | 1 | 771,535 | `f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048` | 由 N5 原輸入與抽樣流程重建。 |
| `local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl` | 1 | 2,346,446 | `b863bc9b1a7fc2a7101969eee4dbf352ab18eedf9c6024d79beb690cc29316c3` | 歷史 API 原始回覆及計時，無法逐位元重建。 |
| `local/evidence/tracker-n5-cloud-20261201/r1/apply.json` | 1 | 157,563 | `cec1a3b19b20e260ef3efadb729993a8e18edb9d01d074727863bdb14bbbf247` | 從凍結 N5 pairs 和 answers 離線重建。 |
| `local/evidence/tracker-n5-cloud-20261201/r1/ledger/usage.jsonl` | 1 | 766,444 | `dbcb75b31f7864fe0c945b31efae363cfc3f08fddb7bbfbdefe5ef2c2b884dec` | 歷史 ApiGuard 原始帳本，無法逐位元重建。 |
| `local/evidence/tracker-n6-20261130/scores.json` | 1 | 6,702,398 | `2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d` | 由 N6 凍結輸入重建；本次讀既有 LR，未重跑模型。 |
| `local/evidence/tracker-propb-20261205/pairs.json` | 1 | 70,014 | `c0d9ccf6b3cb37c1fc373ad3bf7ccd34cb839bd0cc404cca3a41878258b607e9` | 可用 #937 固定抽樣重建；只用於重疊計數。 |
| `local/evidence/e3-gt-rebuilt-20261130/SHA256SUMS` | 1 | 1,630 | `e608060e8e3f944337ab86b9990c839a5d09ec62e25eb113a978043f15e83385` | 由 E3 重建 GT 來源生成；本次只在評分端檢查。 |

- E8 pack 的上述 manifest 覆蓋 2,872 個檔案（85,167,041 B，不含 manifest）。
- GT 計分端讀取下列兩組，逐一核對凍結來源，合併清單摘要使用排序後的 `CASE SHA256\n`。
  - `local/evidence/e3-gt-rebuilt-20261130/gt-boxes` 中 16 個指定 sidecar，共 4,547,351 B。沿用核准的 E3 重建流程。 該組清單 SHA-256 `23ee6871a5cb29a0732ae6449d6c3fa56d5be72b2006afe8764daec4e77e64c6`。
  - `local/evidence/e6-formal-20261127/gt-boxes` 中 12 個指定 sidecar，共 742,022 B。沿用 E6 原凍結 sidecar。 該組清單 SHA-256 `fcc9f59fd952a7dfbf99d14eaea87bdd4b0e9dc35f94bf92cd664a066b7efdfb`。
- 28 份 GT sidecar 排序合併 SHA-256 `d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69`。
