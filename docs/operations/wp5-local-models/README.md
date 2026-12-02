# WP5 本機模型包

WP5 在 NVIDIA L4 上比較兩個 Ollama `q4_K_M` 模型的推論延遲與備援行為（D175、D218）。Windows 包用於流程、逾時與備援的工程核對。題包只含請求，評分與 GT 留在 Mac。本機推論沒有付費 API 呼叫。

## 打包與 Colab L4

以 `python scripts/agent_decision/build_wp5_packs.py --out local/data/wp5-packs --commit <git-commit>` 打包。同一來源與參數產生相同的 zip；用 `SHA256SUMS.txt` 確認下載的檔案。

1. 選 NVIDIA L4 24 GB，開啟 `wp5_colab_l4.ipynb`，將整個 Colab zip 上傳到 `/content`。也可用 `scripts/agent_decision/build_oneclick_notebook.py` 把 zip 嵌入單檔筆記本。
2. 依序執行各格。解包驗 SHA-256，確認 `tools/verify_pack.py` 回報 `VALID`。先跑 dry-run（0 次推論呼叫），設定題組（預設 `pilot`）與 Ollama 版本。使用 `AUTO_LATEST` 時，將本次解析出的版本記入 `ENV.json`，重現時使用該版本。
3. 記錄兩個模型的名稱、digest 與量化。一次只載入一個模型。暖機使用 `keep_alive: 10m`，並在 DP1 探測請求執行期間用 `ollama ps` 和 `nvidia-smi` 確認 GPU residency。模型未在 L4 上執行或 DP1 探測失敗時，停止並保留診斷。
4. 下載 `RETURN/wp5_<set>_colab_l4.zip` 到 `local/evidence/wp5/<set>/`，記錄 SHA-256。保留各模型的 `calls.jsonl`、`summary.json`、`summary.md`、`MANIFEST.json` 及 `ENV.json`。結果以 `run_status` 為準，`WARN` 附上原因，`FAILED` 只供診斷。

## Windows 與歷史結果

Windows 需要 Python 3.12 以上。解包後先執行 `python run.py --set pilot` 驗包與 dry-run，再用 `python run.py --set pilot --live` 執行 Ollama 推論。回傳 `RETURN/wp5_<set>_windows.zip`，並保留 `latency_reportable: false`。

v1 的 DP1／DP3 共 24＋24 題全數退回，結果作廢。v2 的 NL 實質四欄仍為 0/24，原因未確認。v3 以請求期間的 GPU 取樣補上先前暖機後取樣的缺口。以逐題 `calls.jsonl` 核對退回與一致率分母。

DP4 的零費用驗證與重跑指令見 #554。實機推論的模型版本、回傳檔與評分均須另有證據。
