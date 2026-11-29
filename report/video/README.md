# 三分鐘 demo 影片（海報 QR「展示影片」）— #836 / #734

3:00、1920×1080、30 fps、H.264＋AAC、繁中配音＋燒入字幕。**成片與錄影、音訊不進 git**（LOCAL，見下表）；這裡只放分鏡、旁白、字幕規則、錄製與合成腳本。

## 分鏡（每段來源）

| 時間 | 內容 | 來源 | 產生方式 |
| --- | --- | --- | --- |
| 0:00–0:03 | 組別介紹卡「組別 A3」＋系統名稱 | **示意動畫** | `scenes/introcard.html` → `scenes/render_introcard.mjs` |
| 0:03–0:28 | Scene 1 多鏡追蹤三大難題＋Scene 2 系統流程 | **示意動畫** | `scenes/scene12.html`（f(frame) 驅動，Neon／Gemini 產出，Claude 驗收）→ `scenes/render_scene12.mjs` |
| 0:28–1:43 | 工作台：一句話查詢 → 八鏡同步 → 查找結果 → 追蹤 → 多畫面換鏡與缺口時間軸 → 樓層圖推測路線 → 回看證據 | **8785 真實畫面**（pin `85bdf6ce`，B4-1-8CAM，規則模式，固定句型，0 次模型呼叫） | `record_workbench.mjs`（headless Chrome＋CDP 螢幕串流，滑鼠移動為 minimum-jerk 曲線） |
| 1:43–2:20 | LIVE 左右分割（A 操作者／B 系統追蹤，右上角「模擬畫面」，延遲約 1 秒） | **示意動畫**（實錄試過但不穩，見下） | `scenes/live_sim.html` → `render_frames.mjs`（取前 1110 幀＝37 秒） |
| 2:20–3:00 | Scene 3 規則 vs AI（75.9% vs 66.5%，−9.4）＋Scene 4 倫理聲明與結尾「本系統」（無 QR） | **示意動畫** | `scenes/scene34.html`（Neon）→ `scenes/render_scene34.mjs` |

示意動畫色系取自工作台 `tokens.css`／`style.css`（背景 #141413、面板 #1f1e1d、文字 #faf9f5、觀測綠 #7fb59a、強調／目標 #d97757、警告 #E39B2F）。

旁白稿與時間：[`narration.json`](narration.json)（`start`／`end` 為影片絕對秒數）。字幕由同一份稿切句、按字數比例分配時間（`build_audio.py` 產出 `subs.srt`）。

## LIVE 段為什麼仍用示意動畫（實錄試過）

`record_live.mjs` 可在 8791 上同時錄 A（操作者，合成鍵盤事件＋頁內 eased 滑鼠拖曳轉向）與 B（系統追蹤，規則模式；腳本會在 LLM 開關不是「關閉」時拒絕執行，也不碰該開關）。2026-11-29 試錄一次（37 s，`live_trial_report_20261129.json`）：

- 延遲：B「目前延遲」中位數 0.98 s（0.42–3.02 s）；操作端 round-trip 中位數 0.93 s（最大 2.6 s）。
- 追蹤：每秒取樣 33 次中 **22 次顯示「失聯」**（目標長時間不在可見鏡頭，#676 類問題）；角色走向不固定（同一腳本兩次試錄走到不同位置），未能穩定走進有鏡頭覆蓋的走廊。
- 結論：不穩，不放進成片，保留示意動畫；實錄片段（`live_trial_A/B.mp4`）留在 LOCAL。付費呼叫 0 次。

## 重現步驟

前置：8785 已在 pin 版本上執行；`.venv` 的 `imageio_ffmpeg`；codex runtime 的 `playwright-core`＋系統 Chrome（路徑可用 `PLAYWRIGHT_CORE_DIR`、`CHROME_BIN`、`FFMPEG_BIN` 覆寫）。磁碟至少留 6.5 GiB。

```bash
export VIDEO_WORK=<scratch dir>            # 暫存幀，編碼後自動刪除
node report/video/record_live.mjs <out>/la.mp4 <out>/lb.mp4   # 選用：8791 實錄（本版未採用）
node report/video/record_workbench.mjs <out>/wb.mp4                          # 75 s，真實 8785
node report/video/render_frames.mjs report/video/scenes/live_sim.html <out>/live_sim.mp4   # 40 s
(cd report/video/scenes && node render_introcard.mjs && node render_scene12.mjs && node render_scene34.mjs)  # 3 s / 25 s / 40 s（在 scenes/ 內輸出 mp4）
python3 report/video/build_audio.py <out>/audio                              # 配音＋字幕
python3 report/video/compose.py scenes/introcard.mp4 scenes/scene12.mp4 <out>/wb.mp4 <out>/live_sim.mp4 - scenes/scene34.mp4 <out>/audio <out>/amidst_demo_3min.mp4
```

## 配音（舊：暫代方案，已被 OpenAI TTS 取代）

舊版用 macOS `say -v Meijia`（zh_TW），0 費用；`build_audio.py` 預設仍是它。使用者規格要求 OpenAI TTS＋Whisper 對齊字幕，但 **ApiGuard 只支援按 token 計價（`api_budget.py` 的 `input/output_usd_per_mtok`），不支援音訊計價**，依規則未自行改計價，因此尚未呼叫。待決定後替換 `build_audio.py` 的 TTS 與字幕時間來源。

## 待確認

- （已解決）Scene 3 的 AI 介入數字：規格寫 66.5%／−9.4%，在海報、`report/README.md`、`report/data/` 都找不到來源；已確認並採用 PR #833 分支 `report/data/成果摘要.md` 第 3 節 ①：16 段困難劇本規則 75.9%、模型介入後 66.5%（−9.4 點）（`scenes/scene34.html` 常數 `AI_PCT`、`DELTA`），旁白「大約七成六」「降到大約六成七」。
- 影片中的 75.9% 為困難劇本 16 段規則基準跟對率（海報）；「186 次回答 98 次過期、中位約 4.8 秒」為模擬即時 Agent（海報）。

## LOCAL 素材（不進 git）

`local/evidence/demo-video-20261129/`：`amidst_demo_3min.mp4`、各段 mp4（`introcard`、`scene12`、`wb`、`live_sim`、`scene34`、`live_trial_A/B`）、`narration.m4a`、`subs.srt`、`cue_report.json`、`SHA256SUMS`。成片 `amidst_demo_3min.mp4` SHA-256 `ddd6ac177bb9b7387d1626936bdce7329572002ca16728c5c0a946dc42a7e1f1`（37 MB 全部素材；成片另放使用者的 Downloads/amidst/）。可重建（上述指令），不可逐位元重現（螢幕串流時間點會變）。

## 事故記錄

測試 8791 時誤切「LLM 決策」開關，產生 2 次 OpenAI 呼叫（est. USD 0.001529），記在該伺服器自己的 scratch 帳本，已關回；詳見 #836 留言。

## OpenAI TTS（#836，經 ApiGuard）

`tts_openai.py`：`plan`＝乾跑（不連網，估價與上限檢查）、`speak`＝實跑一句。只透過 `ApiGuard.run_audio`（`src/amidst/q1q5/api_budget.py`，新增「依字元數」`usd_per_mchar` 與「依音訊分鐘」`usd_per_audio_minute` 計價；帳本列多記 `characters`／`audio_minutes`，token 欄為 null）。價格表 `configs/agent_eval/audio_price_table_v1.json`（2026-11-29 取自官方定價頁 raw markdown；`gpt-4o-mini-tts` 官方只給每 Mtok token 價且 API 不回傳用量，故以 0.015 USD／分鐘為**估計值**，表內標 `ESTIMATE`；定價頁把三個 TTS 模型都標為 Deprecated，但 `/v1/models` 仍可用）。
聲音樣本（同一句，3 個）放 `Downloads/amidst/voice_samples/`，選定前不生成全片。樣本三次呼叫合計 est. USD 0.00682，已記入主帳本。

**成片配音（使用者選 C）：** `python3 report/video/build_audio.py <out>/audio --tts openai`＝每句 `tts-1-hd`／`nova`，逐句經 `tts_openai.py` → ApiGuard（先 `plan` 乾跑：14 句、593 字、est. USD 0.0176），每句 mp3 快取在 `<out>/audio`（重跑不重複付費）；以每句音檔實際長度對齊字幕與畫面（14 句全部 ≤ 各自時段，atempo 皆 1.0）。實際花費：14 句 est. USD 0.01782（tts-1-hd 依字元計價，估計即實際計費量），加上先前 3 個樣本 0.00682，共 0.02464，皆已記入主帳本（caller `video_tts`）。本機 Whisper 核對：未做（faster-whisper 未安裝，需新增依賴與模型下載）。

**配音修正（使用者試聽後）：** w3 改寫為「接著點進去，開始追蹤。紅框是系統鎖定的目標，旁邊會標示身分未確認，表示只是依外觀追蹤。」（原句含全形冒號「標著：」，音檔在該處有 0.82 s 空白、其後語調怪異）；e1 改為「影像是電腦合成的場景……本系統，讓每一個答案都找得到來源。」（去掉前句的「都是」，全句只剩一個「都」）。只重生這 2 句（est. USD 0.00255，記入主帳本），其餘句子沿用快取。

**結尾加「謝謝觀看」：** 新增 cue e2（tts-1-hd／nova，est. USD 0.00012，記入主帳本）；e1 提早 1 秒開始（169.3 s），e2 於 178.7 s，畫面維持「本系統」結尾定格，總長 3:00。
