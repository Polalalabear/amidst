/* Optional Presenter Console Configuration (drop before presenter-bridge.js).
 * All fields are optional — presenter-bridge.js auto-detects slide IDs, titles,
 * video slides, animation steps, and appendix boundary from the DOM.
 * When a deck shifts slide IDs or adds speaker notes, update only this config file.
 */
window.AMIDST_PRESENTER_CONFIG = {
  // Path to presenter.html relative to index.html (auto-resolved if omitted)
  presenterUrl: '../presenter_console/presenter.html',

  // Key to open Presenter Console ('P' = Shift+P keeps lowercase 'p' as prev() in player.js)
  openKey: 'P',
  quickJumpKey: '/',

  // Elapsed timer limit and example checkpoints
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
  notes: {},
};
