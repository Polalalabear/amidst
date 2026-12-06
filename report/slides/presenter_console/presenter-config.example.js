/* Optional Presenter Console Configuration (drop before presenter-bridge.js).
 * All fields are optional — presenter-bridge.js auto-detects slide IDs, titles,
 * video slides, animation steps, and appendix boundary from the DOM.
 * When v11 shifts slide IDs or adds speaker notes, update only this config file.
 */
window.AMIDST_PRESENTER_CONFIG = {
  // Path to presenter.html relative to index.html (auto-resolved if omitted)
  presenterUrl: '../presenter_console/presenter.html',

  // Key to open Presenter Console ('P' = Shift+P keeps lowercase 'p' as prev() in player.js)
  openKey: 'P',
  quickJumpKey: '/',

  // 12-minute countdown & pace checkpoints (editable for v11)
  durationSec: 720,
  targetSec: 675,
  closingId: null,         // null = auto-detect last main slide (e.g. S22)
  appendixIndexId: 'AIDX',
  checkpoints: [
    { slideId: 'S06', label: '離 Demo', elapsedSec: 202 },
    { slideId: 'S17', label: '進主成果', elapsedSec: 447 },
    { slideId: 'S20', label: '進結論', elapsedSec: 601 },
  ],

  // Optional private speaker notes map { [slideId]: "..." }
  // (Also reads data-notes="..." or <aside class="notes"> directly from each <section>)
  notes: {
    S01: '開場 12 秒：用一句「人走出鏡頭後，系統還能跟對嗎？」切入 S02。',
    S03: '先讀盲區誤鎖定義，再報 36.44% → 16.48%，暫不展開區間。',
    S17: '先規則 B1，再帶三配置，最後強調 Qwen 盲區誤鎖 −19.96 pp（顯著），跟對差 CI 含零。',
  },
};
