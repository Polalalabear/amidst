/* Amidst Offline Presenter Console — Standalone JS (zero external dependencies) */
(() => {
  // A frozen older glossary can display only on unchanged screen content.
  const compatibleGlossary = window.AMIDST_PRESENTER_CONFIG?.glossaryCompatibleSlideIds;
  if (Array.isArray(compatibleGlossary)) {
    const compatibleIds = new Set(compatibleGlossary);
    Object.defineProperty(window, 'AMIDST_CODE_GLOSS', {
      configurable: true,
      set(glossary) {
        const visibleGlossary = Object.fromEntries(
          Object.entries(glossary).filter(([id]) => compatibleIds.has(id))
        );
        Object.defineProperty(window, 'AMIDST_CODE_GLOSS', { value: visibleGlossary, configurable: true });
      },
    });
  }

  const configuredBundle = window.AMIDST_PRESENTER_CONFIG?.bundleId;
  const bundleId = typeof configuredBundle === 'string' && /^[A-Za-z0-9._-]{1,80}$/.test(configuredBundle) ? configuredBundle : 'v18';

  let bc = null;
  try {
    if (typeof BroadcastChannel !== 'undefined' && location.protocol !== 'file:') {
      bc = new BroadcastChannel(`amidst-slides-sync-${bundleId}`);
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
  let lastCurId = '';
  let lastNextIdx = -999;
  let followUpOrigin = null;

  const connEl = document.getElementById('conn');
  const curLabel = document.getElementById('cur-label');
  const curStep = document.getElementById('cur-step');
  const nextLabel = document.getElementById('next-label');
  const curFrame = document.getElementById('cur-frame');
  const nextFrame = document.getElementById('next-frame');
  const curWrap = document.getElementById('cur-wrap');
  const nextWrap = document.getElementById('next-wrap');
  const notesArea = document.getElementById('notes-area');
  const followUpPanel = document.createElement('section');
  followUpPanel.className = 'presenter-followups';
  followUpPanel.setAttribute('aria-label', '問題與對應頁');
  followUpPanel.hidden = true;
  notesArea.after(followUpPanel);
  const filterInput = document.getElementById('filter');
  const filterStatus = document.createElement('p');
  filterStatus.className = 'presenter-search-status';
  filterStatus.setAttribute('role', 'status');
  filterStatus.textContent = '沒有符合的投影片。';
  filterStatus.hidden = true;
  document.getElementById('slide-navigator').prepend(filterStatus);
  const defPanel = document.createElement('section');
  defPanel.className = 'presenter-defs';
  defPanel.setAttribute('aria-label', '符號與代號定義');
  defPanel.setAttribute('aria-live', 'polite');
  defPanel.hidden = true;
  document.getElementById('slide-navigator').prepend(defPanel);
  filterInput.placeholder = '頁碼、內容或變數';
  filterInput.setAttribute('aria-label', '搜尋投影片頁碼、標題、正文、代號或講稿');
  filterInput.title = '按 / 聚焦，Enter 跳至第一筆結果；可搜變數，例如 tau、p*、IoU';

  // Keep the time markers proportional, with checkpoint labels in a wrapping row.
  const consoleStyle = document.createElement('style');
  consoleStyle.textContent = `
    .presenter-search-status { margin: 14px 9px; color: var(--muted); font-size: 13px; }
    .presenter-defs { margin: 6px 9px 12px; display: grid; gap: 8px; }
    .presenter-defs .def-card {
      padding: 10px 12px; border: 1px solid var(--accent-line); border-radius: 8px;
      background: var(--accent-soft); color: var(--text); font-size: 15px; line-height: 1.5;
    }
    .presenter-defs .def-card.exact { border-color: var(--accent); }
    .presenter-defs .def-term { color: var(--accent); font-size: 18px; font-weight: 750; margin-inline-end: 6px; }
    .presenter-defs .def-pages { display: flex; flex-wrap: wrap; gap: 4px; margin-block-start: 6px; color: var(--muted); font-size: 12px; align-items: center; }
    .presenter-defs .def-pages button { min-height: 22px; padding: 0 6px; font-size: 12px; }
    .presenter-followups {
      flex: none; max-block-size: min(4.7rem, 24%); overflow: auto;
      border-block-start: 1px solid var(--line); padding: 5px 12px;
      scrollbar-gutter: stable;
    }
    .presenter-followups:empty { display: none; }
    .presenter-followups button {
      display: block; width: 100%; padding: 3px 6px; color: var(--accent);
      background: transparent; border: 1px solid transparent; border-radius: 5px;
      font: inherit; font-size: 13px; text-align: start; white-space: normal;
      overflow-wrap: anywhere; cursor: pointer;
    }
    .presenter-followups button:hover, .presenter-followups button:focus-visible {
      border-color: var(--accent-line); background: var(--accent-soft);
    }
  `;
  document.head.append(consoleStyle);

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
    return sent;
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

  function applyPreviewStep(page, animEnabled, stepVal) {
    page.dataset.activeStep = String(stepVal);
    page.classList.remove('enter');
    for (const el of page.querySelectorAll('[data-step]')) {
      el.classList.remove('reveal');
      el.classList.toggle('hide', animEnabled && Number(el.dataset.step) > stepVal);
    }
  }
  function syncCurrentPreview() {
    const preview = curFrame.contentDocument;
    const page = preview?.querySelector('section.am-page');
    if (!page || page.id !== slides[state.idx]?.id) return;
    preview.documentElement.classList.toggle('anim', state.anim);
    applyPreviewStep(page, state.anim, state.step);
    page.querySelector('.v10-video')?.classList.toggle('fallback', state.videoFallback);
  }
  curFrame.addEventListener('load', syncCurrentPreview);

  function buildPreviewDoc(slide, animEnabled, stepVal) {
    if (!slide) {
      return '<!doctype html><html><body style="margin:0;background:#1e293b;color:#94a3b8;display:flex;align-items:center;justify-content:center;height:1080px;font:48px sans-serif;">已達最後一頁</body></html>';
    }
    const template = document.createElement('template');
    template.innerHTML = slide.html;
    const page = template.content.querySelector('section.am-page');
    applyPreviewStep(page, animEnabled, stepVal);
    const cls = animEnabled ? 'anim' : '';
    return `<!doctype html>
<html class="${cls}">
<head>
<meta charset="utf-8">
<base href="${deckBaseUrl}">
${styleTags}
<style>
  html, body { margin: 0; padding: 0; width: 1920px; height: 1080px; overflow: hidden; background: #f7f6f1; }
  section.am-page { display: flex !important; position: relative !important; width: 1920px !important; height: 1080px !important; opacity: 1 !important; transform: none !important; }
  section.am-page *, section.am-page { animation: none !important; transition: none !important; }
</style>
</head>
<body>${page.outerHTML}</body>
</html>`;
  }

  function noteStorageKey(slideId) {
    return `amidst-presenter-note:${bundleId}:${slideId}`;
  }

  function savedNoteFor(slide) {
    try { return localStorage.getItem(noteStorageKey(slide.id)); } catch (_) { return null; }
  }

  function loadNoteFor(slide) {
    notesArea.value = slide ? (savedNoteFor(slide) ?? slide.notes) : '';
  }

  function renderFollowUps() {
    const slide = slides[state.idx];
    followUpPanel.replaceChildren();
    if (followUpOrigin) {
      const back = document.createElement('button');
      back.type = 'button';
      back.textContent = `返回 ${followUpOrigin.id} 原步`;
      back.addEventListener('click', () => {
        if (!send({ type: 'go', idx: followUpOrigin.idx, step: followUpOrigin.step })) return;
        followUpOrigin = null;
        renderFollowUps();
      });
      followUpPanel.append(back);
    }
    for (const link of window.AMIDST_QA_LINKS?.[slide?.id] ?? []) {
      const target = slides.find(candidate => candidate.id === link.targetId);
      if (!target || target.id === slide.id || !link.question?.trim()) continue;
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = `${link.question} → ${target.id}`;
      button.addEventListener('click', () => {
        if (send({ type: 'go', idx: target.idx })) {
          followUpOrigin ??= { id: slide.id, idx: state.idx, step: state.step };
        }
      });
      followUpPanel.append(button);
    }
    followUpPanel.hidden = !followUpPanel.childElementCount;
  }

  notesArea.addEventListener('input', () => {
    const cur = slides[state.idx];
    if (!cur) return;
    try { localStorage.setItem(noteStorageKey(cur.id), notesArea.value); } catch (_) {}
    if (filterInput.value) applyFilter();
  });
  document.getElementById('btn-note-reset').onclick = () => {
    const cur = slides[state.idx];
    if (!cur) return;
    try { localStorage.removeItem(noteStorageKey(cur.id)); } catch (_) {}
    notesArea.value = cur.notes || '';
    if (filterInput.value) applyFilter();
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
      const tag = s.hasVideo ? '影片' : (s.stepCount ? `${s.stepCount}步` : '');
      btn.innerHTML = `<div class="thumb-top"><span>${s.id}</span>${tag ? `<span class="thumb-badge">${tag}</span>` : ''}</div><div class="thumb-title">${s.title || s.id}</div>`;
      btn.addEventListener('click', () => send({ type: 'go', idx: i }));
      (s.isAppendix ? ga : gm).appendChild(btn);
    });
    document.getElementById('main-sec-title').textContent = `主線簡報（${mainN} 頁）`;
    document.getElementById('app-sec-title').textContent = `附錄與問答備頁（${appN} 頁）`;
    applyFilter();
    updateUI();
  }

  function updateUI() {
    if (!slides.length) return;
    const cur = slides[state.idx] || slides[0];
    const nxt = slides[state.idx + 1] || null;

    curLabel.textContent = `當前頁：${cur.id} — ${cur.title || ''}`;
    curStep.textContent = state.stepMax ? `步驟 ${state.step}/${state.stepMax}` : '';
    nextLabel.textContent = nxt ? `下一頁：${nxt.id} — ${nxt.title || ''}` : '下一頁：已達結尾';

    const changedPage = cur.id !== lastCurId;
    if (changedPage) {
      lastCurId = cur.id;
      curFrame.srcdoc = buildPreviewDoc(cur, state.anim, state.step);
      loadNoteFor(cur);
      renderFollowUps();
    } else {
      syncCurrentPreview();
    }
    const nextIdx = nxt ? nxt.idx : -1;
    if (nextIdx !== lastNextIdx) {
      nextFrame.srcdoc = buildPreviewDoc(nxt, false, nxt ? nxt.stepCount : 0);
      lastNextIdx = nextIdx;
    }
    scaleAllFrames();

    document.getElementById('btn-anim').textContent = state.anim ? '動畫：開' : '動畫：關';
    document.getElementById('btn-anim').classList.toggle('active', !state.anim);
    document.getElementById('btn-black').classList.toggle('active', !!state.black);
    document.getElementById('btn-back').disabled = !state.canBack;

    document.getElementById('video-key-hint').hidden = !state.hasVideo;
    const btnVid = document.getElementById('btn-video');
    btnVid.textContent = state.hasVideo ? (state.videoPaused ? '▶ 播放影片' : '⏸ 暫停影片') : '▶ 影片頁';
    document.getElementById('btn-replay').disabled = !state.hasVideo;
    document.getElementById('btn-still').disabled = !state.hasVideo;
    document.getElementById('btn-still').classList.toggle('active', !!state.videoFallback);

    document.querySelectorAll('.thumb-btn').forEach(b => {
      const isCur = +b.dataset.idx === state.idx;
      b.classList.toggle('cur', isCur);
      if (isCur && changedPage) b.scrollIntoView({ block: 'nearest' });
    });

    connEl.textContent = '已同步（離線）';
    connEl.className = 'ok';
    updatePaceGuide();
  }

  // Stopwatch & pace checkpoints
  let accumulatedMs = 0;
  let startedAt = null;
  let timerIv = null;
  const stopwatch = document.getElementById('clock-remain');
  const timelineClock = document.getElementById('clock-elapsed');
  const paceBadge = document.getElementById('pace-badge');
  const paceGuide = document.getElementById('pace-guide');
  const tToggle = document.getElementById('t-toggle');
  stopwatch.setAttribute('role', 'timer');
  stopwatch.setAttribute('aria-label', '經過時間');
  // The existing layout reads this text to update its checkpoint timeline.
  timelineClock.hidden = true;

  function fmt(sec) {
    const m = String(Math.floor(sec / 60)).padStart(2, '0');
    const s = String(sec % 60).padStart(2, '0');
    return `${m}:${s}`;
  }

  function elapsedSeconds() {
    const runningMs = startedAt === null ? 0 : performance.now() - startedAt;
    return Math.floor((accumulatedMs + runningMs) / 1000);
  }

  function updatePaceGuide() {
    const elapsed = elapsedSeconds();
    const cps = (config.checkpoints || []);
    if (cps.length) {
      paceGuide.textContent = cps.map(c => `${c.label} ${fmt(c.elapsedSec)}`).join(' · ');
    } else {
      paceGuide.textContent = `目標 ${fmt(config.targetSec)}（上限 ${fmt(config.durationSec)}）`;
    }
    const rem = config.durationSec - elapsed;
    const display = fmt(elapsed);
    if (stopwatch.textContent !== display) {
      stopwatch.textContent = display;
      timelineClock.textContent = `已講 ${display}`;
    }
    stopwatch.className = rem < 0 ? 'over' : (elapsed >= config.targetSec ? 'warn' : '');

    if (startedAt === null && accumulatedMs === 0) {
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
    if (startedAt === null) {
      startedAt = performance.now();
      tToggle.textContent = '暫停';
      timerIv = setInterval(updatePaceGuide, 250);
    } else {
      accumulatedMs += performance.now() - startedAt;
      startedAt = null;
      clearInterval(timerIv);
      tToggle.textContent = '繼續';
    }
    updatePaceGuide();
  };
  document.getElementById('t-reset').onclick = () => {
    clearInterval(timerIv);
    startedAt = null;
    accumulatedMs = 0;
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
  document.getElementById('btn-home').onclick = () => send({ type: 'cmd', cmd: 'home' });
  document.getElementById('btn-closing').onclick = () => send({ type: 'cmd', cmd: 'closing' });
  document.getElementById('btn-aidx').onclick = () => send({ type: 'cmd', cmd: 'aidx' });
  document.getElementById('btn-back').onclick = () => send({ type: 'cmd', cmd: 'back' });
  document.getElementById('btn-black').onclick = () => send({ type: 'cmd', cmd: 'black' });

  // Search filter
  function normalizeSearch(value) {
    return value.normalize('NFKC').toLowerCase().replace(/[\s\p{Dash}\u00ad\u200b]/gu, '');
  }

  function indexSlide(slide) {
    const template = document.createElement('template');
    template.innerHTML = slide.html;
    for (const excluded of template.content.querySelectorAll('script, style')) excluded.remove();
    const glossary = window.AMIDST_CODE_GLOSS?.[slide.id] ?? [];
    const notes = window.AMIDST_PRIVATE_NOTES?.[slide.id] ?? '';
    const searchFields = [slide.id, slide.title, template.content.textContent, notes, ...glossary.flat(2)];
    return { ...slide, notes, searchFields: searchFields.map(normalizeSearch) };
  }

  // Symbol lookup: a query that names a variable or code shows its definition first.
  function normalizeSymbol(value) {
    return normalizeSearch(String(value)).replace(/[_{}\\]/g, '');
  }
  let symbolIndex = null;
  function buildSymbolIndex() {
    const byKey = new Map();
    const glossary = window.AMIDST_CODE_GLOSS || {};
    for (const slide of slides) {
      for (const [term, definition, aliases = []] of glossary[slide.id] ?? []) {
        const key = `${term}\u0000${definition}`;
        let entry = byKey.get(key);
        if (!entry) {
          entry = { term, definition, keys: [term, ...aliases].map(normalizeSymbol).filter(Boolean), slides: [] };
          byKey.set(key, entry);
        }
        entry.slides.push(slide);
      }
    }
    symbolIndex = [...byKey.values()];
  }
  function lookupSymbols(rawQuery) {
    const query = normalizeSymbol(rawQuery);
    if (!query || !slides.length) return [];
    if (!symbolIndex) buildSymbolIndex();
    const hits = [];
    for (const entry of symbolIndex) {
      let rank = Infinity;
      for (const key of entry.keys) {
        if (key === query) rank = Math.min(rank, 0);
        else if (query.length >= 2 && key.startsWith(query)) rank = Math.min(rank, 1);
        else if (query.length >= 2 && key.includes(query)) rank = Math.min(rank, 2);
      }
      if (rank < Infinity) hits.push({ ...entry, rank });
    }
    hits.sort((a, b) => a.rank - b.rank || a.term.length - b.term.length);
    return hits.slice(0, 6);
  }
  function renderDefinitions(rawQuery) {
    const hits = lookupSymbols(rawQuery);
    defPanel.replaceChildren();
    for (const hit of hits) {
      const card = document.createElement('div');
      card.className = `def-card${hit.rank === 0 ? ' exact' : ''}`;
      const term = document.createElement('span');
      term.className = 'def-term';
      term.textContent = hit.term;
      const text = document.createElement('span');
      text.textContent = `＝${hit.definition}`;
      const pages = document.createElement('div');
      pages.className = 'def-pages';
      pages.append('出現於');
      for (const slide of hit.slides) {
        const go = document.createElement('button');
        go.type = 'button';
        go.className = 'sm';
        go.textContent = slide.id;
        go.title = slide.title || slide.id;
        go.addEventListener('click', () => send({ type: 'go', idx: slide.idx }));
        pages.append(go);
      }
      card.append(term, text, pages);
      defPanel.append(card);
    }
    defPanel.hidden = !hits.length;
    return hits.length > 0;
  }

  function applyFilter() {
    const hasDefinitions = renderDefinitions(filterInput.value);
    const query = normalizeSearch(filterInput.value);
    let hasMatches = false;
    for (const button of document.querySelectorAll('.thumb-btn')) {
      const slide = slides[Number(button.dataset.idx)];
      const matches = !query || slide.searchFields.some(field => field.includes(query))
        || normalizeSearch(savedNoteFor(slide) ?? '').includes(query);
      button.classList.toggle('hidden', !matches);
      hasMatches ||= matches;
    }
    filterStatus.hidden = !query || hasMatches || hasDefinitions;
  }
  filterInput.addEventListener('input', applyFilter);
  filterInput.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
      e.preventDefault();
      const query = normalizeSearch(filterInput.value);
      const buttons = [...document.querySelectorAll('.thumb-btn:not(.hidden)')];
      const first = buttons.find(button => normalizeSearch(slides[Number(button.dataset.idx)].id) === query) ?? buttons[0];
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
    if (e.defaultPrevented || active === filterInput || active === notesArea) return;
    if (followUpPanel.contains(active) && ['Enter', ' '].includes(e.key)) return;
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
      const incomingSlides = data.slides || [];
      const sameDeck = slides.length > 0 && deckBaseUrl === data.deckBaseUrl && slides.length === incomingSlides.length;
      deckBaseUrl = data.deckBaseUrl || deckBaseUrl;
      styleTags = data.styleTags || styleTags;
      config = Object.assign(config, data.config || {});
      state = Object.assign(state, data.state || {});
      if (sameDeck) {
        updateUI();
      } else {
        slides = incomingSlides.map(indexSlide);
        symbolIndex = null;
        lastCurId = '';
        lastNextIdx = -999;
        renderGrid();
      }
    } else if (data.type === 'state') {
      state = Object.assign(state, data.state || {});
      updateUI();
    }
  }
  window.addEventListener('message', e => {
    if (e.source === window.opener) handleMessage(e.data);
  });
  if (bc) bc.addEventListener('message', e => handleMessage(e.data));

  // Initial handshake
  const followUps = document.createElement('script');
  followUps.src = new URL('qa-links.js', document.currentScript.src).href;
  followUps.addEventListener('load', renderFollowUps);
  document.head.append(followUps);
  updatePaceGuide();
  send({ type: 'hello' });
})();
