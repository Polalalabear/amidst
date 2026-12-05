# #939｜160 對同題 Colab L4 看圖測試包（Qwen2.5-VL ＋ Vega-U）

> 本打包腳本嚴格不讀 GT（`gt_read: false`）；所有合成裁切圖與 zip 留置 LOCAL，僅提交打包腳本與本說明文件。

## 1. 產物清單（LOCAL，不進 git）

| 產物 | LOCAL 路徑 | 大小 | SHA-256 | 可重產 |
| --- | --- | ---: | --- | --- |
| 160 張合成裁切包 | `local/evidence/tracker-propb-colab-pack-20261205/propb_160_colab_pack.zip` | 1,996,664 B | `e05fb428d2fe483bb6d63aae037722f98ee5a05f8d52203791befb36465a1009` | 可（本腳本） |
| Colab L4 一鍵 Notebook | `local/evidence/tracker-propb-colab-pack-20261205/colab_run_qwen_vega_160.ipynb` | 7,261 B | `ff0b108489f721e5910b21c5f5b658de533c15ff8709ffef90ff80e1584978ab` | 可（本腳本） |

## 2. 使用方式（Colab L4）

1. 開啟 Google Colab（選擇 NVIDIA L4 GPU），上傳 `colab_run_qwen_vega_160.ipynb` 與 `propb_160_colab_pack.zip` 至 `/content/`。
2. 依序執行全部 Cell，將自動在同一批 160 張合成圖上實測 `qwen2.5vl:7b-q4_K_M`（Ollama 看圖）與 `vega-U`（`vegaml[vision]==0.20.1` 看圖）。
3. 下載產生的 `qwen25vl_answers.jsonl` 與 `vega_answers.jsonl` 放回 `local/evidence/tracker-propb-colab-pack-20261205/`，即可在 Mac 端與 `#928` OpenAI `gpt-6.1-terra` 做 100% 同題對照評分與整合重播。
