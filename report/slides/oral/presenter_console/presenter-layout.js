(() => {
  const workspace = document.querySelector('.workspace');
  const toggle = document.getElementById('btn-nav-layout');
  const storageKey = 'amidst-presenter-nav-layout:v15';

  function setExpanded(expanded) {
    workspace.classList.toggle('is-nav-expanded', expanded);
    toggle.setAttribute('aria-pressed', String(expanded));
    toggle.textContent = expanded ? '收合' : '展開全部';
  }

  try { setExpanded(localStorage.getItem(storageKey) === 'expanded'); } catch (_) {}
  toggle.addEventListener('click', () => {
    const expanded = !workspace.classList.contains('is-nav-expanded');
    setExpanded(expanded);
    try { localStorage.setItem(storageKey, expanded ? 'expanded' : 'compact'); } catch (_) {}
  });

  const curLabel = document.getElementById('cur-label');
  const codeGloss = document.getElementById('code-gloss');
  const glossEntries = document.getElementById('code-gloss-entries');
  const codeGlossBySlide = window.AMIDST_CODE_GLOSS || {};
  let previousSlideId = null;

  function updateCodeGloss() {
    const slideId = /^當前頁：([A-Z][A-Z0-9]*)\s+—/.exec(curLabel.textContent)?.[1];
    if (slideId === previousSlideId) return;
    previousSlideId = slideId;

    const codes = codeGlossBySlide[slideId] || [];
    const entries = document.createDocumentFragment();
    for (const [code, definition] of codes) {
      const row = document.createElement('div');
      const term = document.createElement('strong');
      term.textContent = code;
      row.append(term, `＝${definition}`);
      entries.append(row);
    }

    glossEntries.replaceChildren(entries);
    codeGloss.hidden = !codes.length;
    codeGloss.scrollTop = 0;
  }

  new MutationObserver(updateCodeGloss).observe(curLabel, { childList: true, characterData: true, subtree: true });
  updateCodeGloss();

  const glossScrollKeys = ['ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', ' '];
  codeGloss.addEventListener('keydown', event => {
    if (glossScrollKeys.includes(event.key)) event.stopPropagation();
  });

  const { durationSec, targetSec, checkpoints = [] } = window.AMIDST_PRESENTER_CONFIG || {};
  if (!Number.isFinite(durationSec) || durationSec <= 0) return;

  const timeline = document.getElementById('pace-timeline');
  const list = document.getElementById('checkpoint-marks');
  const countdown = document.getElementById('checkpoint-countdown');
  const clockElapsed = document.getElementById('clock-elapsed');

  function formatTime(seconds, minuteDigits = 2) {
    const minutes = String(Math.floor(seconds / 60)).padStart(minuteDigits, '0');
    const remainder = String(seconds % 60).padStart(2, '0');
    return `${minutes}:${remainder}`;
  }

  function percentage(seconds) {
    return `${Math.min(100, Math.max(0, seconds / durationSec * 100))}%`;
  }

  document.getElementById('checkpoint-start').textContent = formatTime(0, 1);
  document.getElementById('checkpoint-limit').textContent = formatTime(durationSec);
  document.getElementById('checkpoint-goal').textContent = `目標 ${formatTime(targetSec)}`;
  document.getElementById('checkpoint-goal').title = `目標講完時間 ${formatTime(targetSec)}，上限 ${formatTime(durationSec)}`;
  timeline.style.setProperty('--checkpoint-target', percentage(targetSec));

  const marks = [...checkpoints].sort((a, b) => a.elapsedSec - b.elapsedSec).map(checkpoint => {
    const { slideId, label, elapsedSec } = checkpoint;
    const topic = label.replace(/^(?:離|進)\s+\S+\s*/, '');
    const action = label.startsWith('離 ')
      ? `${topic === 'Demo' ? '影片' : topic}結束`
      : `進入${topic}`;
    const marker = document.createElement('li');
    marker.className = 'checkpoint-mark';
    marker.style.setProperty('--checkpoint-at', percentage(elapsedSec));

    const caption = document.createElement('span');
    caption.className = 'checkpoint-label';
    caption.textContent = `${slideId} ${formatTime(elapsedSec, 1)}`;
    marker.title = `${slideId} ${action}，${formatTime(elapsedSec)} 前`;
    marker.append(caption);
    list.append(marker);
    return { slideId, elapsedSec, marker };
  });

  function updateProgress() {
    const time = /^已講\s+(\d+):([0-5]\d)$/.exec(clockElapsed.textContent.trim());
    if (!time) return;

    const elapsed = Number(time[1]) * 60 + Number(time[2]);
    const next = marks.find(mark => mark.elapsedSec > elapsed);
    timeline.style.setProperty('--checkpoint-progress', percentage(elapsed));
    for (const mark of marks) {
      mark.marker.classList.toggle('is-past', mark.elapsedSec <= elapsed);
      mark.marker.classList.toggle('is-next', mark === next);
    }
    countdown.textContent = next ? `${next.slideId} 還有 ${formatTime(next.elapsedSec - elapsed, 1)}` : '';
  }

  new MutationObserver(updateProgress).observe(clockElapsed, { childList: true, characterData: true, subtree: true });
  updateProgress();
  timeline.classList.add('is-ready');
})();
