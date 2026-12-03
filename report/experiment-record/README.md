# 早期實驗紀錄（LaTeX）

## 實驗紀錄 v4.2
原檔：report/experiment-record/README.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 最後版為 v4.2（2026-11-17）。 [TeX](amidst_experiment_record.tex) [PDF](amidst_experiment_record.pdf)
2. D147 為原評分；#498 為後續驗收，已合併 `42fc0a8`。兩次來源見 [原紀錄](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/report/experiment-record/README.md) §6.2 的版本說明與 TeX 附錄來源。
3. 量測 B 使用 8785 `89a73e6`，3 指標×3 事件×30 次＝270 筆，0 errors；`paint_ms` 未取得。 [#479 量測](https://github.com/Polalalabear/amidst/issues/479#issuecomment-6737298718)
4. #498 單畫面切鏡為 A4 96.47%、B4 91.58%。
5. WP5 formal 用合成題，每題型只有一個答案，「與規則一致」不足以區分能力。
6. 圖 5–6 源自無頭展示截圖（`89a73e6` 與 `eceed45`）。以下為原 PNG SHA-256，JPEG 另有轉碼。根目錄執行 `report/experiment-record/build.sh` 重建 PDF。

| 來源 PNG | SHA-256 |
| --- | --- |
| `screen_a4_track_single.png` | `a152c77f6aec7a93d1a53a9d71747f4023bd51fe4d12bf36bf75e2f400e6a98b` |
| `screen_a4_blind.png` | `4ac8ffd0b0c713495a2ac2e2f4b2c4b5a57a2df4c7be148df18193cccc8582a9` |
| `screen_r005_search.png` | `1e679662a538b86384895f3cd1d1b07fa6c8d142bf796cc2f0f58a40ec34dd36` |

## D133 播放代理與量測設計
原檔：docs/engineering/D133_PLAYBACK_PROXY_MEASUREMENT_20261108.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 同一來源原 PNG／JPEG90／WebP90 大小分別為 1,253,126,920／110,611,318／61,637,852 bytes。
2. 多鏡 27 組、單鏡 9 組，每組執行一次。
3. B-05b 多鏡頭約 25 fps／鏡頭上限；單鏡頭 2× 約 39 fps。

## D133 換鏡與產物
原檔：docs/engineering/D133_PLAYBACK_MEASURED_RESULTS_20261108.md（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

4. 完整 headless legacy 30 次，ready p50／p90 為 15.4／16.8 ms，native 為 48.5／51.4 ms。
5. 計時從錄影新鏡頭的 5.15 s 開始。ElementTiming 為瀏覽器渲染時鐘，decode 等待可含載入；此收據未量測實體顯示延遲。
6. 播放用 #408 的 `eb10d4c62ce09a765488cdd0548cfdd3abfd5109`。LOCAL `$AMIDST_ARTIFACTS/d133-playback-proxies-v2/manifest.json` SHA-256 `48668dcfc5ca8282c1eeb8f057fd8d464cbd56db9232c7780f2f2e69202a6fab`。由 `scripts/media_bench/build_proxies.py`、`measure_playback.mjs` 和 `measure_switch_latency.mjs` 重跑。 [量測 JSON](../../docs/engineering/d133_playback_latency_20261108.json) [原命令](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/engineering/D133_PLAYBACK_PROXY_MEASUREMENT_20261108.md)
