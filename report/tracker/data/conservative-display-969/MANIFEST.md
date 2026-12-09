# #969 來源與重現產物

- [預登方法與門檻](../../../../docs/operations/TRACKER_CONSERVATIVE_DISPLAY_969_PREREG.md)，提交 `7115f18c05f1f5dfd3cbe8c7968db69e97188877`，SHA-256 `f593a0b87f0e540251e10dd24523505521a93925b73b3b90fdac82e21aefd99d`。
- [評分結果與重現](../../../../docs/operations/TRACKER_CONSERVATIVE_DISPLAY_969_RESULTS.md)。歷史 OpenAI 回覆、E8 pack、N6 Re-ID、配對及 GT sidecars 的檔數、大小、雜湊及重建方式記於 [#965 來源清單](../coverage-ceiling/MANIFEST.md)。
- Git `report/tracker/data/conservative-display-969/summary.json` 為單檔 98,188 B，SHA-256 `42d3a3e58f7408f5802e7196d177f05e6b0fb9645db4c8bc0869e58172cba136`。匯總分母、每場摘要、信念及詢問收據、盲區／可見度轉移、配對家族區間、每折訓練分母與退路狀態均已記錄。

| LOCAL 路徑 | 檔案數 | Bytes | SHA-256 | 可否重建 |
| --- | ---: | ---: | --- | --- |
| `local/evidence/tracker-conservative-display-969/replay.json` | 1 | 8,687,331 | `39a175f2554f937bb7cd6dd3aa7afdbb36f6d85054dd49698f77e79a5ecb0f75` | 本腳本以同一 #951 回覆、時鐘及凍結軟體重播，內含 4 組共 28,232 列，GT 欄位只進後續 scorer。 |
| `local/evidence/tracker-coverage-ceiling-965/ticks.csv` | 1 | 5,863,355 | `052041f7b373d7f19ba13a01751b42e70bb765740aa65bc0d7295b9fd72cfde0` | #965 腳本依來源清單重建。只在本實驗評分端用。 |
