/* Amidst Offline Presenter Console — Standalone JS (zero external dependencies)
 * Features:
 * - Full-width live 16:9 Current Slide preview with real-time in-place animation step transitions
 * - Live step progress bar + Next Slide preview + Private Speaker Notes
 * - Offline full-text + multi-keyword + colloquial QA synonym search & 1-click QA chips
 * - Elapsed timer with configurable pace checkpoints
 */
(() => {
  const searchKey = value => value.normalize('NFKC').toLowerCase().replace(/re[\s‐‑‒–—−-]*id/g, 'reid');

  function makeId() {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
      return crypto.randomUUID();
    }
    return 'pc-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
  }

  function parseSessionIdFromHash() {
    const raw = String(location.hash || '').replace(/^#/, '');
    if (!raw) return '';
    const m = raw.match(/(?:^|&)ap-session=([^&]+)/);
    if (!m) return '';
    try { return decodeURIComponent(m[1]); } catch (_) { return ''; }
  }

  function isPlainObject(v) {
    return v !== null && typeof v === 'object' && !Array.isArray(v);
  }

  function isSafeUrl(raw) {
    if (typeof raw !== 'string' || !raw) return false;
    try {
      const u = new URL(raw);
      return u.protocol === 'file:' || u.protocol === 'http:' || u.protocol === 'https:';
    } catch (_) {
      return false;
    }
  }

  function escapeAttr(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }

  const expectedOrigin = location.protocol === 'file:' ? 'null' : location.origin; // 'null' under file://, exact origin under http(s)://
  const postTargetOrigin = expectedOrigin && expectedOrigin !== 'null' ? expectedOrigin : '*';
  const expectedSessionId = parseSessionIdFromHash();
  const senderId = makeId();
  let msgSeq = 0;
  const seenMsgIds = new Set();


  let deckBaseUrl = '';
  let styleLinks = [];
  let inlineStyles = [];
  let config = {
    durationSec: 720,
    targetSec: 675,
    checkpoints: [],
  };
  let slides = [];
  let state = {
    idx: 0, id: '', step: 0, stepMax: 0, activeStep: 0,
    anim: true, black: false, hasVideo: false,
    videoPaused: true, videoFallback: false, canBack: false,
    closingId: '', appendixIndexId: '',
  };
  let initialized = false;
  let deckSignature = '';
  let loadedCurIdx = -999;
  let loadedNextIdx = -999;

  // Offline oral-defense colloquial synonym groups (pure client-side, <1 ms)
  const SYNONYMS = [
    ['成本', '費用', '花費', '錢', '貴', '免費', 'usd', 'api費'],
    ['速度', '快', '慢', '延遲', '時間', 'p50', 'p95', '毫秒', '即時'],
    ['上限', '最高', '理論', '極限', '75.72', '93', '98', '參照'],
    ['門檻', '保守', '少顯示', '不顯示', '失聯', 'tau', 'τ'],
    ['換鏡', '多切', '抖動', '穩定', '重新取得', '相符換鏡', '3秒'],
    ['消融', 'dt', '空間先驗', '交互作用'],
    ['校準', '裸接', '偏誤', '誤判', '自監督', '389', 'vega', 'qwen'],
    ['查詢', '自然語言', '省時', '看片', '69%', '解析', '找鏡頭', '找人'],
    ['文獻', '現有', 'mtmc', 'deepsort', 'bytetrack', 'osnet', 'ristani'],
    ['真值', 'gt', '隔離', '標準答案', '評分'],
    ['直播', '實機', '預錄', 'demo', 'b4-1'],
    ['平滑', '回查', '未來', '10秒', '80.42'],
  ];

  function expandToken(tok) {
    const t = tok.toLowerCase();
    const out = [t];
    for (const grp of SYNONYMS) {
      if (grp.some(w => w === t || (t.length >= 2 && w.includes(t)) || (w.length >= 2 && t.includes(w)))) {
        for (const w of grp) { if (!out.includes(w)) out.push(w); }
      }
    }
    return out;
  }

  function isDuplicateMsgId(msgId) {
    if (typeof msgId !== 'string' || !msgId) return false;
    if (seenMsgIds.has(msgId)) return true;
    seenMsgIds.add(msgId);
    if (seenMsgIds.size > 256) {
      const first = seenMsgIds.values().next().value;
      seenMsgIds.delete(first);
    }
    return false;
  }

  const connEl = document.getElementById('conn');
  const curLabel = document.getElementById('cur-label');
  const curStep = document.getElementById('cur-step');
  const stepBar = document.getElementById('step-bar');
  const nextLabel = document.getElementById('next-label');
  const curFrame = document.getElementById('cur-frame');
  const nextFrame = document.getElementById('next-frame');
  const curWrap = document.getElementById('cur-wrap');
  const nextWrap = document.getElementById('next-wrap');
  const notesArea = document.getElementById('notes-area');
  const filterInput = document.getElementById('filter');

  function send(msg) {
    const payload = {
      __amidst: true,
      sessionId: expectedSessionId,
      msgId: `${senderId}:${++msgSeq}`,
      ...msg,
    };
    let sent = false;
    if (window.opener && !window.opener.closed) {
      try {
        window.opener.postMessage(payload, postTargetOrigin);
        sent = true;
      } catch (_) {}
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
      frame.style.transform = `scale(${w / 1920})`;
    }
  }
  function scaleAllFrames() {
    scaleFrame(curWrap, curFrame);
    scaleFrame(nextWrap, nextFrame);
  }
  window.addEventListener('resize', scaleAllFrames);
  if (typeof ResizeObserver !== 'undefined') {
    const ro = new ResizeObserver(scaleAllFrames);
    ro.observe(curWrap);
    ro.observe(nextWrap);
  }

  function buildStyleMarkup() {
    const parts = [];
    for (const href of styleLinks) {
      parts.push(`<link rel="stylesheet" href="${escapeAttr(href)}">`);
    }
    for (const css of inlineStyles) {
      const safeCss = css.replace(/<\/style/gi, '<\\/style');
      parts.push(`<style>${safeCss}</style>`);
    }
    return parts.join('\n');
  }

  function buildPreviewDoc(slide, animEnabled) {
    if (!slide) {
      return '<!doctype html><html><body style="margin:0;background:#1e293b;color:#94a3b8;display:flex;align-items:center;justify-content:center;height:1080px;font:48px sans-serif;">已達最後一頁</body></html>';
    }
    const cls = animEnabled ? 'anim' : '';
    const baseTag = deckBaseUrl ? `<base href="${escapeAttr(deckBaseUrl)}">` : '';
    return `<!doctype html>
<html class="${cls}">
<head>
<meta charset="utf-8">
${baseTag}
${buildStyleMarkup()}
<style>
  html, body { margin: 0; padding: 0; width: 1920px; height: 1080px; overflow: hidden; background: #f7f6f1; }
  #stage { position: relative !important; inset: 0 !important; left: 0 !important; top: 0 !important; width: 1920px !important; height: 1080px !important; transform: none !important; }
  section.am-page { display: flex !important; position: relative !important; width: 1920px !important; height: 1080px !important; opacity: 1 !important; transform: none !important; }
  html.anim [data-step] { transition: opacity 0.25s ease, transform 0.25s ease !important; }
  html.anim [data-step].hide { opacity: 0 !important; visibility: hidden !important; pointer-events: none !important; }
</style>
</head>
<body><div id="stage">${slide.html}</div></body>
</html>`;
  }

  function applyPreviewState(doc, { anim, step, stepMax, activeStep, videoFallback }) {
    if (!doc || !doc.documentElement) return;
    const effectiveStep = anim
      ? (Number.isInteger(activeStep) ? activeStep : step)
      : stepMax;
    doc.documentElement.classList.toggle('anim', !!anim);
    const page = doc.querySelector('section.am-page');
    if (page) {
      page.classList.add('cur');
      page.classList.remove('enter');
      page.dataset.activeStep = String(effectiveStep);
    }
    doc.querySelectorAll('[data-step]').forEach(el => {
      const s = Number(el.dataset.step) || 0;
      const hidden = !!anim && s > effectiveStep;
      el.classList.toggle('hide', hidden);
      el.classList.remove('reveal');
    });
    const vwrap = doc.querySelector('.v10-video');
    if (vwrap) vwrap.classList.toggle('fallback', !!videoFallback);
  }

  // Live in-place animation step sync inside curFrame (zero reload flicker!)
  function applyStepToPreview() {
    try {
      applyPreviewState(curFrame.contentDocument, state);
    } catch (_) {
      // Fallback if iframe hasn't finished initial load yet
    }
  }

  function applyNextPreview() {
    try {
      const nxt = slides[loadedNextIdx];
      if (!nxt) return;
      applyPreviewState(nextFrame.contentDocument, {
        anim: false,
        step: nxt.stepCount || 0,
        stepMax: nxt.stepCount || 0,
        activeStep: nxt.stepCount || 0,
        videoFallback: false,
      });
    } catch (_) {}
  }

  curFrame.addEventListener('load', () => {
    scaleFrame(curWrap, curFrame);
    applyStepToPreview();
  });
  nextFrame.addEventListener('load', () => {
    scaleFrame(nextWrap, nextFrame);
    applyNextPreview();
  });

  function renderStepBar() {
    stepBar.replaceChildren();
    if (!state.stepMax) {
      const sp = document.createElement('span');
      sp.className = 'step-pill done';
      sp.textContent = '靜態頁（無頁內步驟）';
      stepBar.appendChild(sp);
      return;
    }
    if (!state.anim) {
      const sp = document.createElement('span');
      sp.className = 'step-pill done';
      sp.textContent = '動畫已關（顯示整頁最終狀態）';
      stepBar.appendChild(sp);
      return;
    }
    for (let k = 0; k <= state.stepMax; k++) {
      const sp = document.createElement('span');
      sp.className = 'step-pill' + (k === state.step ? ' now' : (k < state.step ? ' done' : ''));
      sp.textContent = k === 0 ? '起始 (0)' : (state.hasVideo && k === state.stepMax ? `影片播放 (${k})` : `步驟 ${k}`);
      stepBar.appendChild(sp);
    }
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
    gm.replaceChildren();
    ga.replaceChildren();
    let mainN = 0, appN = 0;
    slides.forEach((s, i) => {
      if (s.isAppendix) appN++; else mainN++;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'thumb-btn';
      btn.dataset.idx = String(i);
      btn.dataset.idlow = (s.id || '').toLowerCase();
      btn.dataset.search = (
        (s.id || '') + ' ' + (s.title || '') + ' ' + (s.bodyText || '') + ' ' + (s.notes || '')
      ).toLowerCase();

      const tag = s.hasVideo ? '影片' : (s.stepCount ? `${s.stepCount}步` : '');
      const topDiv = document.createElement('div');
      topDiv.className = 'thumb-top';
      const idSpan = document.createElement('span');
      idSpan.textContent = s.id;
      topDiv.appendChild(idSpan);
      if (tag) {
        const badge = document.createElement('span');
        badge.className = 'thumb-badge';
        badge.textContent = tag;
        topDiv.appendChild(badge);
      }
      const titleDiv = document.createElement('div');
      titleDiv.className = 'thumb-title';
      titleDiv.textContent = s.title || s.id;
      btn.append(topDiv, titleDiv);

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

    if (state.idx !== loadedCurIdx) {
      loadedCurIdx = state.idx;
      curFrame.srcdoc = buildPreviewDoc(cur, state.anim);
      loadNoteFor(cur);
    } else {
      // Same slide -> smoothly update live animation step without reloading iframe!
      applyStepToPreview();
    }

    const nextIdx = nxt ? nxt.idx : -1;
    if (nextIdx !== loadedNextIdx) {
      loadedNextIdx = nextIdx;
      nextFrame.srcdoc = buildPreviewDoc(nxt, false);
    }
    renderStepBar();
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
  let elapsed = 0, accumulatedMs = 0, startedAt = 0;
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
    clockRemain.textContent = fmt(elapsed);
    clockElapsed.textContent = `上限 ${fmt(config.durationSec)}`;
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
      startedAt = performance.now();
      timerIv = setInterval(() => {
        elapsed = Math.floor((accumulatedMs + performance.now() - startedAt) / 1000);
        updatePaceGuide();
      }, 200);
    } else {
      accumulatedMs += performance.now() - startedAt;
      elapsed = Math.floor(accumulatedMs / 1000);
      clearInterval(timerIv);
    }
    updatePaceGuide();
  };
  document.getElementById('t-reset').onclick = () => {
    running = false;
    clearInterval(timerIv);
    accumulatedMs = elapsed = 0;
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

  // Multi-keyword + full-text + colloquial synonym QA search
  function applyFilter() {
    const raw = filterInput.value.trim().toLowerCase();
    const tokens = raw ? raw.split(/\s+/).filter(Boolean) : [];
    const expanded = tokens.map(expandToken);
    document.querySelectorAll('.thumb-btn').forEach(b => {
      if (!tokens.length) { b.classList.remove('hidden'); return; }
      const hay = b.dataset.search || '';
      const idlow = b.dataset.idlow || '';
      const ok = expanded.every(alts => alts.some(w => {
        if (searchKey(hay).includes(searchKey(w))) return true;
        if (/^\d+$/.test(w) && idlow === ('s' + w.padStart(2, '0'))) return true;
        return false;
      }));
      b.classList.toggle('hidden', !ok);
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
  document.querySelectorAll('.qa-chip').forEach(ch => {
    ch.addEventListener('click', () => {
      filterInput.value = ch.dataset.q || '';
      applyFilter();
      filterInput.focus();
    });
  });

  // Global hotkeys inside console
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

  function sanitizeConfig(raw) {
    const out = {
      durationSec: config.durationSec,
      targetSec: config.targetSec,
      checkpoints: config.checkpoints,
    };
    if (!isPlainObject(raw)) return out;
    if (typeof raw.durationSec === 'number' && Number.isFinite(raw.durationSec) && raw.durationSec > 0) {
      out.durationSec = raw.durationSec;
    }
    if (typeof raw.targetSec === 'number' && Number.isFinite(raw.targetSec) && raw.targetSec >= 0) {
      out.targetSec = raw.targetSec;
    }
    if (Array.isArray(raw.checkpoints)) {
      out.checkpoints = raw.checkpoints
        .filter(c => isPlainObject(c)
          && typeof c.slideId === 'string' && c.slideId.length > 0
          && typeof c.label === 'string'
          && typeof c.elapsedSec === 'number' && Number.isFinite(c.elapsedSec) && c.elapsedSec >= 0)
        .map(c => ({ slideId: c.slideId, label: c.label, elapsedSec: c.elapsedSec }));
    }
    return out;
  }

  function sanitizeSlides(raw) {
    if (!Array.isArray(raw) || raw.length === 0) return null;
    const out = [];
    for (let i = 0; i < raw.length; i++) {
      const s = raw[i];
      if (!isPlainObject(s)) return null;
      if (typeof s.id !== 'string' || !s.id.trim()) return null;
      if (s.idx !== undefined && (!Number.isInteger(s.idx) || s.idx < 0)) return null;
      const stepCount = Number.isInteger(s.stepCount) && s.stepCount >= 0 ? s.stepCount : 0;
      out.push({
        idx: i,
        id: s.id,
        title: typeof s.title === 'string' ? s.title : '',
        isAppendix: typeof s.isAppendix === 'boolean' ? s.isAppendix : false,
        stepCount,
        hasVideo: typeof s.hasVideo === 'boolean' ? s.hasVideo : false,
        notes: typeof s.notes === 'string' ? s.notes : '',
        bodyText: typeof s.bodyText === 'string' ? s.bodyText : '',
        html: typeof s.html === 'string' ? s.html : '',
      });
    }
    return out;
  }

  function sanitizeState(raw, slideList) {
    if (!isPlainObject(raw)) return null;
    if (!Number.isInteger(raw.idx) || raw.idx < 0 || raw.idx >= slideList.length) return null;
    const targetSlide = slideList[raw.idx];
    if (raw.id !== undefined && typeof raw.id !== 'string') return null;
    if (raw.stepMax !== undefined && (!Number.isInteger(raw.stepMax) || raw.stepMax < 0)) return null;
    const stepMax = Number.isInteger(raw.stepMax) ? raw.stepMax : targetSlide.stepCount;
    if (!Number.isInteger(raw.step) || raw.step < 0) return null;
    if (typeof raw.anim !== 'boolean') return null;
    const clampedStep = Math.min(stepMax, raw.step);
    const activeStep = (Number.isInteger(raw.activeStep) && raw.activeStep >= 0)
      ? Math.min(stepMax, raw.activeStep)
      : (raw.anim ? clampedStep : stepMax);
    return {
      idx: raw.idx,
      id: typeof raw.id === 'string' && raw.id ? raw.id : targetSlide.id,
      step: clampedStep,
      stepMax,
      activeStep,
      anim: raw.anim,
      black: typeof raw.black === 'boolean' ? raw.black : false,
      hasVideo: typeof raw.hasVideo === 'boolean' ? raw.hasVideo : targetSlide.hasVideo,
      videoPaused: typeof raw.videoPaused === 'boolean' ? raw.videoPaused : true,
      videoFallback: typeof raw.videoFallback === 'boolean' ? raw.videoFallback : false,
      canBack: typeof raw.canBack === 'boolean' ? raw.canBack : false,
      closingId: typeof raw.closingId === 'string' ? raw.closingId : '',
      appendixIndexId: typeof raw.appendixIndexId === 'string' ? raw.appendixIndexId : '',
    };
  }

  function computeDeckSignature(baseUrl, links, inline, slideList) {
    return JSON.stringify([
      baseUrl,
      links,
      inline,
      slideList.map(s => [s.idx, s.id, s.title, s.isAppendix, s.stepCount, s.hasVideo, s.notes, s.html]),
    ]);
  }

  function handleMessage(data) {
    if (!isPlainObject(data) || data.__amidst !== true) return;
    if (!expectedSessionId || typeof data.sessionId !== 'string' || data.sessionId !== expectedSessionId) return;
    if (data.msgId !== undefined) {
      if (typeof data.msgId !== 'string' || !data.msgId || data.msgId.length > 128) return;
      if (isDuplicateMsgId(data.msgId)) return;
    }
    if (typeof data.type !== 'string') return;

    if (data.type === 'init') {
      if (data.deckBaseUrl !== undefined && !isSafeUrl(data.deckBaseUrl)) return;
      const nextBaseUrl = typeof data.deckBaseUrl === 'string' ? data.deckBaseUrl : deckBaseUrl;
      if (data.styleLinks !== undefined && (!Array.isArray(data.styleLinks) || !data.styleLinks.every(isSafeUrl))) return;
      if (data.inlineStyles !== undefined && (!Array.isArray(data.inlineStyles) || !data.inlineStyles.every(s => typeof s === 'string'))) return;
      const nextStyleLinks = Array.isArray(data.styleLinks) ? data.styleLinks.slice() : styleLinks;
      const nextInlineStyles = Array.isArray(data.inlineStyles) ? data.inlineStyles.slice() : inlineStyles;
      const nextSlides = sanitizeSlides(data.slides);
      if (!nextSlides) return;
      const nextState = sanitizeState(data.state, nextSlides);
      if (!nextState) return;
      const nextConfig = sanitizeConfig(data.config);

      deckBaseUrl = nextBaseUrl;
      styleLinks = nextStyleLinks;
      inlineStyles = nextInlineStyles;
      config = nextConfig;
      const nextSig = computeDeckSignature(deckBaseUrl, styleLinks, inlineStyles, nextSlides);
      slides = nextSlides;
      state = nextState;

      // Acknowledge receipt so bridge stops handshake retries immediately
      send({ type: 'ack' });

      if (!initialized || nextSig !== deckSignature) {
        initialized = true;
        deckSignature = nextSig;
        loadedCurIdx = -999;
        loadedNextIdx = -999;
        renderGrid();
      } else {
        updateUI();
      }
    } else if (data.type === 'state') {
      if (!initialized || !slides.length) return;
      const nextState = sanitizeState(data.state, slides);
      if (!nextState) return;
      state = nextState;
      updateUI();
    }
  }

  window.addEventListener('message', e => {
    if (!window.opener || window.opener.closed) return;
    if (e.source !== window.opener) return;
    if (e.origin !== expectedOrigin) return;
    handleMessage(e.data);
  });

  updatePaceGuide();
  if (expectedSessionId) {
    send({ type: 'hello' });
  } else {
    connEl.textContent = '主視窗未連線（請由簡報頁按 Shift+P 開啟）';
    connEl.className = 'err';
  }
})();
