# WP5 本機模型包

WP5 在 NVIDIA L4 上比較兩個 Ollama `q4_K_M` 模型的推論延遲與備援行為（D175、D218）。Windows 包用於流程、逾時與備援的工程核對。題包只含請求，評分與 GT 留在 Mac。本機推論沒有付費 API 呼叫。

## 試跑診斷與正式比較限制
原檔：docs/operations/WP5_PACKS_20261115.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. v1 的 24＋24 題全 fallback，該結果作廢。
2. v3 每次只載一個模型，`keep_alive: 10m`，DP1 推論期間採 GPU residency。用 `python scripts/agent_decision/build_wp5_packs.py --out local/data/wp5-packs --commit <git-commit>` 打包，在 Colab 驗 ZIP、執行 dry-run，再按 notebook 跑 pilot。
3. 留存模型 digest、RETURN 壓縮包 SHA-256、`calls.jsonl`、`summary.json`、`MANIFEST.json` 與 `ENV.json`。缺 GPU residency 或 DP1 探測失敗時，保留診斷。
4. v2 NL 實質四欄全對為 0/24，未確認的失敗原因為 `UNKNOWN`。
5. Windows 工程核對先以 `python run.py --set pilot` 驗包，指定 `--live` 才推論。模型延遲報告用 Colab L4。
