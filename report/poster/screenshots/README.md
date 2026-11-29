# 海報上的四張工作台畫面

從固定版本的展示服務（8785，commit `0c4906d4b5c0fff07380239441f51a7a180058ad`）以無頭瀏覽器唯讀擷取，只用固定句型解析與規則追蹤，沒有模型呼叫。身分一律 `UNCONFIRMED`。只做裁切、縮放和同底色留白，沒有修改畫面內容；每張的原始檔、裁切框與 SHA-256 記在 [`manifest.json`](manifest.json)。

| 檔案 | 內容 | 情境與查詢 |
| --- | --- | --- |
| `1_query.jpg` | 一句話查詢的解析（上）與查到的畫面（下），兩張原始截圖上下併排 | 八鏡情境 A，`14:00:15～14:00:35 找人` |
| `2_eight_cameras.jpg` | 八台鏡頭同步、目標框與候選框、時間軸 | 同上，來源時間 21.2 秒 |
| `3_camera_switch.jpg` | 由走廊鏡頭切到 101 教室，時間軸標出缺口 | 八鏡情境 B，`14:10:25～14:10:40 找人`，第一次換鏡 |
| `4_evidence_review.jpg` | 回看證據：決策紀錄與來源影格 | 八鏡情境 A，查詢範圍末端 |

畫面中的介面文字照原樣保留（例如審核面板上的規則代號）。

## LOCAL 原始檔

| 路徑 | 大小／檔數 | SHA-256 | 重建 |
| --- | --- | --- | --- |
| `local/evidence/poster-screens-20261129/raw/` | 5 張 PNG＋`capture.json` | `local/evidence/poster-screens-20261129/SHA256SUMS`：`8f734777ea835afb9a7083046c51f4f6a8d4ff25b61a5af01109105597fc5c4c` | 重新擷取（下列指令）；畫面上的解析耗時等文字每次不同，不保證逐位元相同 |

```bash
PLAYWRIGHT_CORE_MODULE="$PWD/local/data/demo-owned-v1/tooling/playwright-core/index.mjs" node report/poster/capture_screenshots.mjs "$PWD/local/evidence/poster-screens-<日期>/raw"
```

```bash
AMIDST_ARTIFACTS="$PWD/local/evidence" python3 report/poster/build_screenshots.py
```

第二個指令讀 `poster-screens-20261129/raw`；改用新擷取的資料夾時要同步改 `build_screenshots.py` 的 `CAPTURE_REL`。
