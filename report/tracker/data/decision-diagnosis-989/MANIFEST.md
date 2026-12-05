# #989 逐格追蹤決策來源

- [離線重現與分析](../../../../docs/operations/TRACKER_DECISION_DIAGNOSIS_989.md)。輸入沿用 [#965 manifest](../coverage-ceiling/MANIFEST.md) 及 [#969 manifest](../conservative-display-969/MANIFEST.md)，包含已固定的 #951 可見光合成回覆、來源提交、本機 Re-ID、鏡頭圖、時鐘及評分器。GT sidecars 只由後續 `score` 讀取。
- Git [summary.json](summary.json)，1 檔、10,061 B，SHA-256 `36e4176412f47c0eca497c7ca5cc4fd9d5049dafd9d1977954051fa0fe49c15a`。紀錄 #951/#965/#969 收據、逐場 GT 雜湊、三類失敗及交叉分母。

| LOCAL 路徑 | 檔數 | Bytes | SHA-256 | 重建 |
| --- | ---: | ---: | --- | --- |
| `local/evidence/tracker-decision-diagnosis-989/replay-initial.json` | 1 | 9,258,504 | `ad01a7e8f596c4ea4b1eee67226914170597a5e42e1c3af4bb66f278be87c268` | `infer` 搭配固定輸入。28 場、7,058 格，無 GT。輸出檔名可自訂。 |
| `local/evidence/tracker-decision-diagnosis-989/failure-ticks.jsonl` | 1 | 1,565,912 | `9c64a5b1033ea9ebf643f1d1898a5a6c971f77943d470a82e7a6f19bd24a7cda` | `score` 以完整 trace、#965 凍結 CSV 和另讀的 GT，重建 917 格的評分端診斷。 |
