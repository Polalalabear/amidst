# Linux／macOS 重現

## 重現環境與現存來源
原檔：docs/operations/REPRODUCE_LINUX_MACOS.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 用 `uv sync --frozen --no-install-project` 按鎖定檔恢復環境；執行前以 `uv` 或該 checkout 的 Python 確認版本。
2. 私有來源先用 [artifact manifest](../../../configs/reproduce/artifact_manifest_v1.json) 核對相對路徑、大小、SHA 與缺件狀態。
3. 8785 的 owned Python 3.12.12 為 `darwin-arm64`，Linux 使用自己平台的同代環境。 [pin](../DEMO_8785_PIN.md)
4. D448 已刪 E5 所需原始 E3 語料與 GT。留存 [E5 報告](../E5_REPORT_20261123.md)、[評分入口](../../../scripts/evaluation/e5_score.py) 和來源雜湊。
5. Git checkout 應保有符號連結和 LF，包路徑宜短；解包前核對平台檔案系統及路徑長度限制。
