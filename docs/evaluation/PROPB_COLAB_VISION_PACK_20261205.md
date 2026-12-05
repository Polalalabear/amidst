# #939｜160 對同題 Colab L4 看圖測試包（Qwen2.5-VL ＋ Vega-U）

> 本打包腳本嚴格不讀 GT（`gt_read: false`）；所有合成裁切圖與 zip 留置 LOCAL，僅提交打包腳本與本說明文件。

## 1. 產物清單（LOCAL，不進 git）

| 產物 | LOCAL 路徑 | 大小 | SHA-256 | 可重產 |
| --- | --- | ---: | --- | --- |
| 160 張合成裁切包 | `local/evidence/tracker-propb-colab-pack-20261205/propb_160_colab_pack.zip` | 1,996,664 B | `5bd4254a593dec7f95b0afc755ce415972e2c9ae6f0de1319d017db56ff715e8` | 可（本腳本） |
| Colab L4 一鍵 Notebook | `local/evidence/tracker-propb-colab-pack-20261205/colab_run_qwen_vega_160.ipynb` | 8,129 B | `dec7bb6db87146e566eeacb2df6e42ea6324442da41c869e71bb2bcdec322f30` | 可（本腳本） |

## 2. 使用方式（Colab L4）

1. 開啟 Google Colab（選擇 NVIDIA L4 GPU），上傳 `colab_run_qwen_vega_160.ipynb` 與 `propb_160_colab_pack.zip` 至 `/content/`。
2. 依序執行全部 Cell，將自動在同一批 160 張合成圖上實測 `qwen2.5vl:7b-q4_K_M`（Ollama 看圖）與 `vega-U`（`vegaml[vision]==0.20.1` 看圖）。
3. 下載產生的 `qwen25vl_answers.jsonl` 與 `vega_answers.jsonl` 放回 `local/evidence/tracker-propb-colab-pack-20261205/`，即可在 Mac 端與 `#928` OpenAI `gpt-6.1-terra` 做 100% 同題對照評分與整合重播。
