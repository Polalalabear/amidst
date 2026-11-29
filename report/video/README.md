# 三分鐘 demo 影片（海報 QR「展示影片」）— #836 / #734

3:00、1920×1080、30 fps、H.264＋AAC、繁中配音＋燒入字幕。**成片與錄影、音訊不進 git**（LOCAL，見下表）；這裡只放分鏡、旁白、字幕規則、錄製與合成腳本。

## 分鏡（每段來源）

| 時間 | 內容 | 來源 | 產生方式 |
| --- | --- | --- | --- |
| 0:00–0:25 | Scene 1 多鏡追蹤三大難題＋Scene 2 系統流程 | **示意動畫** | `scenes/scene12.html`（f(frame) 驅動，Neon／Gemini 產出，Claude 驗收）→ `scenes/render_scene12.mjs` |
| 0:25–1:40 | 工作台：一句話查詢 → 八鏡同步 → 查找結果 → 追蹤 → 多畫面換鏡與缺口時間軸 → 樓層圖推測路線 → 回看證據 | **8785 真實畫面**（pin `85bdf6ce`，B4-1-8CAM，規則模式，固定句型，0 次模型呼叫） | `record_workbench.mjs`（headless Chrome＋CDP 螢幕串流，滑鼠移動為 minimum-jerk 曲線） |
| 1:40–2:20 | LIVE 左右分割（A 操作者／B 系統追蹤，右上角「模擬畫面」，系統延遲約 1 秒） | **示意動畫**（不是 8791 錄影） | `scenes/live_sim.html` → `render_frames.mjs` |
| 2:20–3:00 | Scene 3 規則 vs AI＋Scene 4 倫理聲明與收尾（QR 預留區） | **示意動畫** | `scenes/scene34.html`（Neon）→ `scenes/render_scene34.mjs` |

旁白稿與時間：[`narration.json`](narration.json)（`start`／`end` 為影片絕對秒數）。字幕由同一份稿切句、按字數比例分配時間（`build_audio.py` 產出 `subs.srt`）。

## 為什麼 LIVE 段不錄 8791

實測（2026-11-29，headless）：操作端 round-trip 0.6–1.4 s（多半約 1 s）、B 畫面「目前延遲」0.4–1.3 s、約 1 tick/s；規則模式可鎖定並切鏡，但目標會失聯（#676），紅衣多人時要點選候選；8791 是 11/23 的舊 runtime。依使用者決定改用示意動畫；延遲數字（約 1 秒）取自上述實測。

## 重現步驟

前置：8785 已在 pin 版本上執行；`.venv` 的 `imageio_ffmpeg`；codex runtime 的 `playwright-core`＋系統 Chrome（路徑可用 `PLAYWRIGHT_CORE_DIR`、`CHROME_BIN`、`FFMPEG_BIN` 覆寫）。磁碟至少留 6.5 GiB。

```bash
export VIDEO_WORK=<scratch dir>            # 暫存幀，編碼後自動刪除
node report/video/record_workbench.mjs <out>/wb.mp4                          # 75 s，真實 8785
node report/video/render_frames.mjs report/video/scenes/live_sim.html <out>/live_sim.mp4   # 40 s
(cd report/video/scenes && node render_scene12.mjs && node render_scene34.mjs)  # 25 s / 40 s（在 scenes/ 內輸出 mp4）
python3 report/video/build_audio.py <out>/audio                              # 配音＋字幕
python3 report/video/compose.py scenes/scene12.mp4 <out>/wb.mp4 <out>/live_sim.mp4 scenes/scene34.mp4 <out>/audio <out>/amidst_demo_3min.mp4
```

## 配音（目前是暫代）

目前用 macOS `say -v Meijia`（zh_TW），0 費用。使用者規格要求 OpenAI TTS＋Whisper 對齊字幕，但 **ApiGuard 只支援按 token 計價（`api_budget.py` 的 `input/output_usd_per_mtok`），不支援音訊計價**，依規則未自行改計價，因此尚未呼叫。待決定後替換 `build_audio.py` 的 TTS 與字幕時間來源。

## 待確認

- （已解決）Scene 3 的 AI 介入數字：規格寫 66.5%／−9.4%，在海報、`report/README.md`、`report/data/` 都找不到來源；已確認並採用 PR #833 分支 `report/data/成果摘要.md` 第 3 節 ①：16 段困難劇本規則 75.9%、模型介入後 66.5%（−9.4 點）（`scenes/scene34.html` 常數 `AI_PCT`、`DELTA`），旁白「大約七成六」「降到大約六成七」。
- 影片中的 75.9% 為困難劇本 16 段規則基準跟對率（海報）；「186 次回答 98 次過期、中位約 4.8 秒」為模擬即時 Agent（海報）。

## LOCAL 素材（不進 git）

`local/evidence/demo-video-20261129/`：`amidst_demo_3min.mp4`、各段 mp4（`scene12`、`wb`、`live_sim`、`scene34`）、`narration.m4a`、`subs.srt`、`cue_report.json`、`SHA256SUMS`。成片 `amidst_demo_3min.mp4` SHA-256 `34ac25cc65c9b8fedaa0605bd66f5bb88a16af12587d34fec9920e0a2eca2f9d`（37 MB 全部素材；成片另放使用者的 Downloads/amidst/）。可重建（上述指令），不可逐位元重現（螢幕串流時間點會變）。

## 事故記錄

測試 8791 時誤切「LLM 決策」開關，產生 2 次 OpenAI 呼叫（est. USD 0.001529），記在該伺服器自己的 scratch 帳本，已關回；詳見 #836 留言。
