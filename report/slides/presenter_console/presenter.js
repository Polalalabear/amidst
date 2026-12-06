/* Amidst Offline Presenter Console — Standalone JS (zero external dependencies) */
(() => {
  let bc = null;
  try {
    if (typeof BroadcastChannel !== 'undefined' && location.protocol !== 'file:') {
      bc = new BroadcastChannel('amidst-slides-sync');
    }
  } catch (_) { bc = null; }

  let deckBaseUrl = '';
  let styleTags = '';
  let config = {
    durationSec: 720,
    targetSec: 675,
    checkpoints: [],
  };
  let slides = [];
  let state = {
    idx: 0, id: '', step: 0, stepMax: 0,
    anim: true, black: false, hasVideo: false,
    videoPaused: true, videoFallback: false, canBack: false,
  };
  let lastCurKey = '';
  let lastNextIdx = -999;

  const connEl = document.getElementById('conn');
  const curLabel = document.getElementById('cur-label');
  const curStep = document.getElementById('cur-step');
  const nextLabel = document.getElementById('next-label');
  const curFrame = document.getElementById('cur-frame');
  const nextFrame = document.getElementById('next-frame');
  const curWrap = document.getElementById('cur-wrap');
  const nextWrap = document.getElementById('next-wrap');
  const notesArea = document.getElementById('notes-area');
  const filterInput = document.getElementById('filter');

  function send(msg) {
    const payload = { __amidst: true, ...msg };
    let sent = false;
    if (window.opener && !window.opener.closed) {
      try { window.opener.postMessage(payload, '*'); sent = true; } catch (_) {}
    }
    if (bc) {
      try { bc.postMessage(payload); sent = true; } catch (_) {}
    }
    if (!sent) {
      connEl.textContent = '主視窗未連線（原簡報仍可獨立操作）';
      connEl.className = 'err';
    }
  }

  function scaleFrame(wrap, frame) {
    if (!wrap || !frame) return;
    const w = wrap.clientWidth;
    if (w > 0) {
      const s = w / 1920;
      frame.style.transform = `scale(${s})`;
    }
  }
  function scaleAllFrames() {
    scaleFrame(curWrap, curFrame);
    scaleFrame(nextWrap, nextFrame);
  }
  window.addEventListener('resize', scaleAllFrames);

  function buildPreviewDoc(slide, animEnabled, stepVal) {
    if (!slide) {
      return '<!doctype html><html><body style="margin:0;background:#1e293b;color:#94a3b8;display:flex;align-items:center;justify-content:center;height:1080px;font:48px sans-serif;">已達最後一頁</body></html>';
    }
    const cls = animEnabled ? 'anim' : '';
    const hideScript = animEnabled
      ? `<script>
          document.querySelectorAll('[data-step]').forEach(function(el){
            if (+el.dataset.step > ${Number(stepVal) || 0}) el.classList.add('hide');
          });
        </script>`
      : '';
    return `<!doctype html>
<html class="${cls}">
<head>
<meta charset="utf-8">
<base href="${deckBaseUrl}">
${styleTags}
<style>
  html, body { margin: 0; padding: 0; width: 1920px; height: 1080px; overflow: hidden; background: #f7f6f1; }
  section.am-page { display: flex !important; position: relative !important; width: 1920px !important; height: 1080px !important; opacity: 1 !important; transform: none !important; }
</style>
</head>
<body>${slide.html}${hideScript}</body>
</html>`;
  }

  function noteStorageKey(slideId) {
    return 'amidst-presenter-note::' + slideId;
  }

  function loadNoteFor(slide) {
    if (!slide) { notesArea.value = ''; return; }
    let local = null;
    try { local = localStorage.getItem(noteStorageKey(slide.id)); } catch (_) {}
    notesArea.value = local !== null ? local : (slide.notes || '');
  }

  notesArea.addEventListener('input', () => {
    const cur = slides[state.idx];
    if (!cur) return;
    try { localStorage.setItem(noteStorageKey(cur.id), notesArea.value); } catch (_) {}
  });
  document.getElementById('btn-note-reset').onclick = () => {
    const cur = slides[state.idx];
    if (!cur) return;
    try { localStorage.removeItem(noteStorageKey(cur.id)); } catch (_) {}
    notesArea.value = cur.notes || '';
  };

  function renderGrid() {
    const gm = document.getElementById('grid-main');
    const ga = document.getElementById('grid-app');
    gm.innerHTML = '';
    ga.innerHTML = '';
    let mainN = 0, appN = 0;
    slides.forEach((s, i) => {
      if (s.isAppendix) appN++; else mainN++;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'thumb-btn';
      btn.dataset.idx = i;
      btn.dataset.search = (s.id + ' ' + s.title + ' ' + (s.notes || '')).toLowerCase();
      const tag = s.hasVideo ? '影片' : (s.stepCount ? `${s.stepCount}步` : '');
      btn.innerHTML = `<div class="thumb-top"><span>${s.id}</span>${tag ? `<span class="thumb-badge">${tag}</span>` : ''}</div><div class="thumb-title">${s.title || s.id}</div>`;
      btn.addEventListener('click', () => send({ type: 'go', idx: i }));
      (s.isAppendix ? ga : gm).appendChild(btn);
    });
    document.getElementById('main-sec-title').textContent = `主線簡報（${mainN} 頁）`;
    document.getElementById('app-sec-title').textContent = `附錄與問答備頁（${appN} 頁）`;
    updateUI();
  }

  function updateUI() {
    if (!slides.length) return;
    const cur = slides[state.idx] || slides[0];
    const nxt = slides[state.idx + 1] || null;

    curLabel.textContent = `當前頁：${cur.id} — ${cur.title || ''}`;
    curStep.textContent = state.stepMax ? `步驟 ${state.step}/${state.stepMax}` : '';
    nextLabel.textContent = nxt ? `下一頁：${nxt.id} — ${nxt.title || ''}` : '下一頁：已達結尾';

    const curKey = `${state.idx}:${state.anim ? 1 : 0}:${state.step}`;
    if (curKey !== lastCurKey) {
      curFrame.srcdoc = buildPreviewDoc(cur, state.anim, state.step);
      lastCurKey = curKey;
      loadNoteFor(cur);
    }
    const nextIdx = nxt ? nxt.idx : -1;
    if (nextIdx !== lastNextIdx) {
      nextFrame.srcdoc = buildPreviewDoc(nxt, false, 99);
      lastNextIdx = nextIdx;
    }
    scaleAllFrames();

    document.getElementById('btn-anim').textContent = state.anim ? '動畫：開' : '動畫：關';
    document.getElementById('btn-anim').classList.toggle('active', !state.anim);
    document.getElementById('btn-black').classList.toggle('active', !!state.black);
    document.getElementById('btn-back').disabled = !state.canBack;

    const btnVid = document.getElementById('btn-video');
    btnVid.textContent = state.hasVideo ? (state.videoPaused ? '▶ 播放影片' : '⏸ 暫停影片') : '▶ 影片頁';
    document.getElementById('btn-replay').disabled = !state.hasVideo;
    document.getElementById('btn-still').disabled = !state.hasVideo;
    document.getElementById('btn-still').classList.toggle('active', !!state.videoFallback);

    document.querySelectorAll('.thumb-btn').forEach(b => {
      const isCur = +b.dataset.idx === state.idx;
      b.classList.toggle('cur', isCur);
      if (isCur) b.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    });

    connEl.textContent = '已同步（離線）';
    connEl.className = 'ok';
    updatePaceGuide();
  }

  // Countdown Timer & Pace Checkpoints
  let elapsed = 0;
  let running = false;
  let timerIv = null;
  const clockRemain = document.getElementById('clock-remain');
  const clockElapsed = document.getElementById('clock-elapsed');
  const paceBadge = document.getElementById('pace-badge');
  const paceGuide = document.getElementById('pace-guide');
  const tToggle = document.getElementById('t-toggle');

  function fmt(sec) {
    const neg = sec < 0;
    const a = Math.abs(Math.floor(sec));
    const m = String(Math.floor(a / 60)).padStart(2, '0');
    const s = String(a % 60).padStart(2, '0');
    return (neg ? '-' : '') + `${m}:${s}`;
  }

  function updatePaceGuide() {
    const cps = (config.checkpoints || []);
    if (cps.length) {
      paceGuide.textContent = cps.map(c => `${c.label} ${fmt(c.elapsedSec)}`).join(' · ');
    } else {
      paceGuide.textContent = `目標 ${fmt(config.targetSec)}（上限 ${fmt(config.durationSec)}）`;
    }
    const rem = config.durationSec - elapsed;
    clockRemain.textContent = fmt(rem);
    clockElapsed.textContent = `已講 ${fmt(elapsed)}`;
    clockRemain.className = rem < 0 ? 'over' : (elapsed >= config.targetSec ? 'warn' : '');

    if (!running && elapsed === 0) {
      paceBadge.textContent = '待開始';
      paceBadge.className = '';
      return;
    }
    if (rem < 0) {
      paceBadge.textContent = `超時 ${fmt(-rem)}`;
      paceBadge.className = 'over';
      return;
    }
    // Check if behind any checkpoint whose slide hasn't been reached yet
    const curIdx = state.idx;
    let behindCp = null;
    for (const cp of cps) {
      const targetSlide = slides.find(s => s.id.toUpperCase() === String(cp.slideId || '').toUpperCase());
      if (targetSlide && curIdx < targetSlide.idx && elapsed > cp.elapsedSec) {
        behindCp = cp;
      }
    }
    if (behindCp) {
      paceBadge.textContent = `落後（應已過 ${behindCp.slideId}）`;
      paceBadge.className = 'behind';
    } else if (elapsed >= config.targetSec) {
      paceBadge.textContent = '進入收尾緩衝';
      paceBadge.className = 'behind';
    } else {
      paceBadge.textContent = '節奏正常';
      paceBadge.className = '';
    }
  }

  tToggle.onclick = () => {
    running = !running;
    tToggle.textContent = running ? '暫停' : '繼續';
    if (running) {
      timerIv = setInterval(() => { elapsed++; updatePaceGuide(); }, 1000);
    } else {
      clearInterval(timerIv);
    }
    updatePaceGuide();
  };
  document.getElementById('t-reset').onclick = () => {
    running = false;
    clearInterval(timerIv);
    elapsed = 0;
    tToggle.textContent = '開始';
    updatePaceGuide();
  };

  // Transport buttons
  document.getElementById('btn-prev').onclick = () => send({ type: 'cmd', cmd: 'prev' });
  document.getElementById('btn-next').onclick = () => send({ type: 'cmd', cmd: 'next' });
  document.getElementById('btn-anim').onclick = () => send({ type: 'cmd', cmd: 'anim' });
  document.getElementById('btn-video').onclick = () => send({ type: 'cmd', cmd: 'videoToggle' });
  document.getElementById('btn-replay').onclick = () => send({ type: 'cmd', cmd: 'videoReplay' });
  document.getElementById('btn-still').onclick = () => send({ type: 'cmd', cmd: 'videoStill' });
  document.getElementById('btn-closing').onclick = () => send({ type: 'cmd', cmd: 'closing' });
  document.getElementById('btn-aidx').onclick = () => send({ type: 'cmd', cmd: 'aidx' });
  document.getElementById('btn-back').onclick = () => send({ type: 'cmd', cmd: 'back' });
  document.getElementById('btn-black').onclick = () => send({ type: 'cmd', cmd: 'black' });

  // Search filter
  function applyFilter() {
    const q = filterInput.value.trim().toLowerCase();
    document.querySelectorAll('.thumb-btn').forEach(b => {
      b.classList.toggle('hidden', q !== '' && !b.dataset.search.includes(q));
    });
  }
  filterInput.addEventListener('input', applyFilter);
  filterInput.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
      e.preventDefault();
      const first = document.querySelector('.thumb-btn:not(.hidden)');
      if (first) {
        send({ type: 'go', idx: +first.dataset.idx });
        filterInput.value = '';
        applyFilter();
        filterInput.blur();
      }
    } else if (e.key === 'Escape') {
      filterInput.value = '';
      applyFilter();
      filterInput.blur();
    }
  });
  document.getElementById('btn-clear').onclick = () => {
    filterInput.value = '';
    applyFilter();
    filterInput.focus();
  };

  // Hotkeys inside console (ignore while editing notes or filter)
  window.addEventListener('keydown', e => {
    const active = document.activeElement;
    if (active === filterInput || active === notesArea) return;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === '/') { e.preventDefault(); filterInput.focus(); return; }
    if (['ArrowRight', 'ArrowDown', 'PageDown', ' ', 'Enter'].includes(e.key)) { e.preventDefault(); send({ type: 'cmd', cmd: 'next' }); }
    else if (['ArrowLeft', 'ArrowUp', 'PageUp', 'Backspace'].includes(e.key)) { e.preventDefault(); send({ type: 'cmd', cmd: 'prev' }); }
    else if (e.key === 'a' || e.key === 'A') send({ type: 'cmd', cmd: 'anim' });
    else if (e.key === 'b' || e.key === 'B' || e.key === '.') send({ type: 'cmd', cmd: 'black' });
    else if (e.key === 'g' || e.key === 'G' || e.key === 't' || e.key === 'T') send({ type: 'cmd', cmd: 'aidx' });
    else if (e.key === 'z' || e.key === 'Z') send({ type: 'cmd', cmd: 'closing' });
  });

  function handleMessage(data) {
    if (!data || !data.__amidst) return;
    if (data.type === 'init') {
      deckBaseUrl = data.deckBaseUrl || deckBaseUrl;
      styleTags = data.styleTags || styleTags;
      config = Object.assign(config, data.config || {});
      slides = data.slides || [];
      state = Object.assign(state, data.state || {});
      renderGrid();
    } else if (data.type === 'state') {
      state = Object.assign(state, data.state || {});
      updateUI();
    }
  }
  window.addEventListener('message', e => handleMessage(e.data));
  if (bc) bc.addEventListener('message', e => handleMessage(e.data));

  // Initial handshake
  updatePaceGuide();
  send({ type: 'hello' });
})();
