# 三分鐘 Demo 影片

1. 成片 3:00、1920×1080、30 fps，H.264／AAC，繁中旁白與字幕來自 [narration.json](narration.json)。
2. 0:28–1:43 是 8785 的 B4-1-8CAM 實錄，當時 pin `85bdf6ce`、規則模式。
3. 1:43–2:20 是有「模擬畫面」標籤的 LIVE 動畫。試錄結果在下節。
4. 成片旁白為 `tts-1-hd/nova`。重產時 `python3 report/video/build_audio.py "$OUT/audio" --tts openai` 走 ApiGuard，逐句先估價並使用旁白快取。
5. 首次 14 句的估計為 USD 0.01782；3 個試聽樣本 USD 0.00682，重錄 w3、e1 USD 0.00255，新增 e2 USD 0.00012。
6. LOCAL `local/evidence/demo-video-20261129/amidst_demo_3min.mp4`，SHA-256 `ddd6ac177bb9b7387d1626936bdce7329572002ca16728c5c0a946dc42a7e1f1`。該批素材合計約 37 MB。錄工作台用 `record_workbench.mjs`，按 [原分鏡與合成參數](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/report/video/README.md#重現步驟) 產出各段，在 repo 根合成。

   ```sh
   python3 report/video/compose.py report/video/scenes/introcard.mp4 report/video/scenes/scene12.mp4 "$OUT/wb.mp4" "$OUT/live_sim.mp4" - report/video/scenes/scene34.mp4 "$OUT/audio" "$OUT/amidst_demo_3min.mp4"
   ```

## 8791 試錄
原檔：report/video/live_trial_report_20261129.json（刪除前最後 commit 見 docs/index/CLEANUP_LEDGER.md）

1. 37 s 試錄的 33 個追蹤樣本中，B 有 22 次失聯。
2. B HUD 延遲中位 0.98 s，範圍 0.42–3.02 s。
3. A 操作往返中位約 0.93 s、最大約 2.6 s。
4. 同腳本試錄走向不穩，成片使用加註「模擬畫面」的動畫。 [原始試錄統計](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/report/video/live_trial_report_20261129.json)
