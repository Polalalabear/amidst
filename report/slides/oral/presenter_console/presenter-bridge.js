/* Amidst Offline HTML Slides — Presenter Bridge & Quick Jump (Independent Module)
 * Works completely offline under file:// (window.open + postMessage) and http:// (BroadcastChannel).
 * Receives a single player event after each player paint; discovery remains DOM-based.
 */
(() => {
  if (window.__AMIDST_PRESENTER_BRIDGE__) return;

  const cfg = Object.assign(
    {
      presenterUrl: null,          // auto-resolved relative to this script's directory
      openKey: 'P',                // Shift+P (keeps lowercase 'p' as prev() in player.js)
      altOpenKey: null,            // optional extra key e.g. 'C'
      quickJumpKey: '/',
      durationSec: 720,            // 12:00 countdown
      targetSec: 675,              // 11:15 target
      closingId: null,             // auto-detected as last non-appendix slide
      appendixIndexId: 'AIDX',
      checkpoints: [
        { slideId: 'S14', label: '進 研究結果', elapsedSec: 450 },
        { slideId: 'S17', label: '進 DEMO', elapsedSec: 540 },
        { slideId: 'S19', label: '進 結語', elapsedSec: 663 },
      ],
      notes: {},                   // optional { S01: "...", ... }
    },
    window.AMIDST_PRESENTER_CONFIG || {}
  );

  const scriptEl = document.currentScript;
  const moduleBase = scriptEl && scriptEl.src
    ? scriptEl.src.replace(/[^/]*$/, '')
    : './';
  const presenterUrl = cfg.presenterUrl || (moduleBase + 'presenter.html');
  const deckBaseUrl = location.href.replace(/[#?].*$/, '').replace(/[^/]*$/, '');

  const stage = document.getElementById('stage');
  if (!stage) return;

  function getPages() {
    return [...stage.querySelectorAll(':scope > section.am-page')];
  }

  function extractTitle(p) {
    const h = p.querySelector('h1, .v8-title, .v8-question, h2, .v8-chapter, .v18-conclusion p, .v18-qa-prompt');
    if (h) return h.textContent.replace(/\s+/g, ' ').trim();
    return p.id || '';
  }

  function extractNotes(p) {
    if (cfg.notes && typeof cfg.notes[p.id] === 'string') return cfg.notes[p.id];
    if (p.dataset && p.dataset.notes) return p.dataset.notes;
    const aside = p.querySelector('aside.notes, .speaker-notes, [data-speaker-notes]');
    return aside ? aside.textContent.trim() : '';
  }

  function collectStyleTags() {
    const parts = [];
    document.querySelectorAll('link[rel="stylesheet"]').forEach(l => {
      const href = l.getAttribute('href');
      if (!href || href.includes('presenter-bridge')) return;
      const abs = new URL(href, deckBaseUrl).href;
      parts.push(`<link rel="stylesheet" href="${abs}">`);
    });
    document.querySelectorAll('style').forEach(s => {
      parts.push(`<style>${s.textContent}</style>`);
    });
    return parts.join('\n');
  }

  function buildSlideMeta() {
    const pages = getPages();
    return pages.map((p, i) => {
      const stepEls = [...p.querySelectorAll('[data-step]')];
      let stepCount = stepEls.reduce((m, e) => Math.max(m, +e.dataset.step || 0), 0);
      const hasVideo = !!p.querySelector('video');
      if (hasVideo) stepCount = Math.max(stepCount, 1);
      const isAppendix = p.classList.contains('v8-appendix') || /^A/i.test(p.id);
      return {
        idx: i,
        id: p.id || `P${i + 1}`,
        title: extractTitle(p),
        isAppendix,
        stepCount,
        hasVideo,
        notes: extractNotes(p),
        html: p.outerHTML,
      };
    });
  }

  const slidesMeta = buildSlideMeta();
  const byId = Object.fromEntries(slidesMeta.map(s => [s.id.toUpperCase(), s.idx]));
  const closingIdx = (() => {
    if (cfg.closingId && cfg.closingId.toUpperCase() in byId) return byId[cfg.closingId.toUpperCase()];
    const mainSlides = slidesMeta.filter(s => !s.isAppendix);
    return mainSlides.length ? mainSlides[mainSlides.length - 1].idx : slidesMeta.length - 1;
  })();
  const appendixIdx = (() => {
    if (cfg.appendixIndexId && cfg.appendixIndexId.toUpperCase() in byId) {
      return byId[cfg.appendixIndexId.toUpperCase()];
    }
    const firstApp = slidesMeta.find(s => s.isAppendix);
    return firstApp ? firstApp.idx : -1;
  })();

  const historyStack = [];
  let lastRecordedIdx = -1;
  let presenterWin = null;
  let handshakeTimer = null;
  const configuredBundle = window.AMIDST_PRESENTER_CONFIG?.bundleId;
  const bundleId = typeof configuredBundle === 'string' && /^[A-Za-z0-9._-]{1,80}$/.test(configuredBundle) ? configuredBundle : 'v18';

  let bc = null;
  try {
    if (typeof BroadcastChannel !== 'undefined' && location.protocol !== 'file:') {
      bc = new BroadcastChannel(`amidst-slides-sync-${bundleId}`);
    }
  } catch (_) { bc = null; }

  function readState() {
    const pages = getPages();
    const player = window.__AMIDST_PLAYER__?.getState?.();
    const idx = player?.idx ?? Math.max(0, pages.findIndex(p => p.classList.contains('cur')));
    const p = pages[idx];
    const anim = player?.anim ?? document.documentElement.classList.contains('anim');
    const black = document.getElementById('black')?.style.display === 'block';
    const stepMax = player?.stepMax ?? slidesMeta[idx]?.stepCount ?? 0;
    const dotsOn = document.querySelectorAll('#dots i.on').length;
    const step = player?.step ?? (anim && stepMax ? Math.max(0, dotsOn - 1) : stepMax);
    const vid = p?.querySelector('video');
    const videoWrap = vid?.closest('.v10-video');
    return {
      idx,
      id: p ? p.id : '',
      step,
      stepMax,
      anim,
      black,
      hasVideo: !!vid,
      videoPaused: vid ? vid.paused : true,
      videoFallback: !!videoWrap?.classList.contains('fallback'),
      canBack: historyStack.length > 1,
      closingId: slidesMeta[closingIdx] ? slidesMeta[closingIdx].id : '',
      appendixIndexId: appendixIdx >= 0 ? slidesMeta[appendixIdx].id : '',
    };
  }

  function recordHistory(idx) {
    if (idx !== lastRecordedIdx) {
      if (historyStack[historyStack.length - 1] !== idx) {
        historyStack.push(idx);
        if (historyStack.length > 50) historyStack.shift();
      }
      lastRecordedIdx = idx;
    }
  }

  function sendToPresenter(payload) {
    const msg = { __amidst: true, ...payload };
    if (presenterWin && !presenterWin.closed) {
      try { presenterWin.postMessage(msg, '*'); } catch (_) {}
    }
    if (bc) {
      try { bc.postMessage(msg); } catch (_) {}
    }
  }

  function pushInit() {
    recordHistory(readState().idx);
    const st = readState();
    sendToPresenter({
      type: 'init',
      deckBaseUrl,
      styleTags: collectStyleTags(),
      config: {
        durationSec: cfg.durationSec,
        targetSec: cfg.targetSec,
        checkpoints: cfg.checkpoints,
      },
      slides: slidesMeta,
      state: st,
    });
  }

  function pushState() {
    const st = readState();
    recordHistory(st.idx);
    st.canBack = historyStack.length > 1;
    sendToPresenter({ type: 'state', state: st });
  }

  // Dispatch keyboard events to player.js cleanly (or use optional window.__AMIDST_PLAYER__ hook)
  function sendKey(key) {
    window.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
  }

  function jumpToIdx(targetIdx, step = 0) {
    if (targetIdx < 0 || targetIdx >= slidesMeta.length) return;
    const id = slidesMeta[targetIdx].id;
    if (window.__AMIDST_PLAYER__ && typeof window.__AMIDST_PLAYER__.go === 'function') {
      if (location.hash !== '#' + id) history.pushState(null, '', '#' + id);
      window.__AMIDST_PLAYER__.go(targetIdx, step);
    } else if (window.amidstDeck && typeof window.amidstDeck.go === 'function') {
      window.amidstDeck.go(id, 'max');
    } else {
      location.hash = '#' + encodeURIComponent(id);
    }
  }

  function jumpByQuery(raw) {
    const q = String(raw || '').trim();
    if (!q) return false;
    const up = (cfg.pageAliases?.[q.toLowerCase()] || q).toUpperCase();
    // Exact ID match (e.g. S17, A16, AIDX, AP1)
    if (up in byId) { jumpToIdx(byId[up]); return true; }
    // Bare number matches a zero-padded main slide
    if (/^\d+$/.test(up)) {
      const padded = 'S' + up.padStart(2, '0');
      if (padded in byId) { jumpToIdx(byId[padded]); return true; }
      const n = parseInt(up, 10) - 1;
      if (n >= 0 && n < slidesMeta.length) { jumpToIdx(n); return true; }
    }
    // Single-digit S or A shorthand (e.g. s6 -> S06, a4 -> A04)
    const m = up.match(/^([SA])(\d)$/);
    if (m) {
      const padded = m[1] + '0' + m[2];
      if (padded in byId) { jumpToIdx(byId[padded]); return true; }
    }
    // Title / ID substring match
    const low = q.toLowerCase();
    const hit = slidesMeta.find(s => (s.id + ' ' + s.title).toLowerCase().includes(low));
    if (hit) { jumpToIdx(hit.idx); return true; }
    return false;
  }

  function handleCommand(msg) {
    if (!msg || !msg.__amidst) return;
    if (msg.type === 'hello') {
      clearInterval(handshakeTimer);
      handshakeTimer = null;
      pushInit();
      return;
    }
    if (msg.type === 'go' && Number.isInteger(msg.idx)) {
      const step = Number.isInteger(msg.step) && msg.step >= 0 ? msg.step : 0;
      jumpToIdx(msg.idx, step);
      return;
    }
    if (msg.type !== 'cmd') return;
    const st = readState();
    const curPage = getPages()[st.idx];
    const vid = curPage ? curPage.querySelector('video') : null;
    switch (msg.cmd) {
      case 'next': sendKey('ArrowRight'); break;
      case 'prev': sendKey('ArrowLeft'); break;
      case 'anim': sendKey('a'); break;
      case 'black': sendKey('b'); break;
      case 'home': jumpToIdx(0); break;
      case 'closing': jumpToIdx(closingIdx); break;
      case 'aidx': if (appendixIdx >= 0) jumpToIdx(appendixIdx); else sendKey('g'); break;
      case 'back':
        if (historyStack.length > 1) {
          historyStack.pop(); // remove current
          const prevIdx = historyStack.pop();
          if (typeof prevIdx === 'number') jumpToIdx(prevIdx);
        }
        break;
      case 'videoToggle':
        if (vid) sendKey('v');
        else {
          const vSlide = slidesMeta.find(s => s.hasVideo);
          if (vSlide) jumpToIdx(vSlide.idx);
        }
        break;
      case 'videoReplay':
        if (vid) sendKey('0');
        break;
      case 'videoStill':
        if (vid) sendKey('s');
        break;
      case 'videoMute':
        if (vid) sendKey('m');
        break;
    }
    if (!window.__AMIDST_PLAYER__) setTimeout(pushState, 40);
  }

  window.addEventListener('message', e => {
    if (e.source === presenterWin) handleCommand(e.data);
  });
  if (bc) bc.addEventListener('message', e => handleCommand(e.data));

  function openPresenter() {
    if (presenterWin && !presenterWin.closed) {
      presenterWin.focus();
      pushInit();
      return;
    }
    presenterWin = window.open(
      presenterUrl,
      `amidst-presenter-console-${bundleId}`,
      'width=1280,height=820,menubar=no,toolbar=no,location=no,status=no,resizable=yes'
    );
    if (!presenterWin) {
      const t = document.getElementById('toast');
      if (t) { t.textContent = '請允許瀏覽器開啟彈出視窗以使用演講者控制台'; t.style.opacity = 1; setTimeout(() => t.style.opacity = 0, 2600); }
      return;
    }
    // Retry init only until the new presenter sends its hello message.
    let tries = 0;
    clearInterval(handshakeTimer);
    handshakeTimer = setInterval(() => {
      tries++;
      if (!presenterWin || presenterWin.closed || tries > 15) {
        clearInterval(handshakeTimer);
        handshakeTimer = null;
        return;
      }
      pushInit();
    }, 200);
  }

  if (window.__AMIDST_PLAYER__) {
    document.addEventListener('amidst:state', pushState);
  } else {
    // Compatibility with standalone decks that predate the explicit player event.
    const observer = new MutationObserver(pushState);
    observer.observe(stage, { attributes: true, subtree: true, attributeFilter: ['class'] });
    const dots = document.getElementById('dots');
    if (dots) observer.observe(dots, { childList: true });
    const black = document.getElementById('black');
    if (black) observer.observe(black, { attributes: true, attributeFilter: ['style'] });
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
    window.addEventListener('hashchange', pushState);
    window.addEventListener('amidst:state', pushState);
  }
  for (const video of document.querySelectorAll('video')) {
    video.addEventListener('play', pushState);
    video.addEventListener('pause', pushState);
  }

  // Build Quick Jump Overlay (/) dynamically (zero edits to index.html)
  const backdrop = document.createElement('div');
  backdrop.id = 'ap-jump-backdrop';
  backdrop.setAttribute('role', 'dialog');
  backdrop.setAttribute('aria-label', '快速跳頁');
  backdrop.innerHTML = `
    <div id="ap-jump-box">
      <div id="ap-jump-head">
        <span>/ 跳頁</span>
        <input id="ap-jump-input" type="text" autocomplete="off" spellcheck="false"
               placeholder="輸入頁碼（如 S17、A16、17）或標題關鍵字…">
      </div>
      <div id="ap-jump-list"></div>
      <div id="ap-jump-foot">
        <span>↑↓ 選擇 · Enter 跳轉 · Esc 關閉</span>
        <span>Shift+P 開啟演講者控制台</span>
      </div>
    </div>`;
  document.body.appendChild(backdrop);

  const jInput = backdrop.querySelector('#ap-jump-input');
  const jList = backdrop.querySelector('#ap-jump-list');
  let jMatches = [], jSel = 0;

  function renderJumpList() {
    const q = jInput.value.trim().toLowerCase();
    jMatches = slidesMeta.filter(s => {
      if (!q) return true;
      const hay = (s.id + ' ' + s.title).toLowerCase();
      if (hay.includes(q)) return true;
      if (/^\d+$/.test(q) && s.id.toLowerCase() === ('s' + q.padStart(2, '0'))) return true;
      return false;
    }).slice(0, 12);
    jSel = Math.min(jSel, Math.max(0, jMatches.length - 1));
    jList.innerHTML = '';
    jMatches.forEach((s, i) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ap-jump-item' + (i === jSel ? ' sel' : '');
      btn.innerHTML = `<span class="ap-jump-id">${s.id}</span><span class="ap-jump-title">${s.title || s.id}</span><span class="ap-jump-tag">${s.isAppendix ? '附錄' : '主線'}</span>`;
      btn.addEventListener('click', () => { closeJump(); jumpToIdx(s.idx); });
      jList.appendChild(btn);
    });
  }

  function openJump() {
    backdrop.classList.add('open');
    jInput.value = '';
    jSel = 0;
    renderJumpList();
    setTimeout(() => jInput.focus(), 10);
  }
  function closeJump() {
    backdrop.classList.remove('open');
    jInput.blur();
  }

  backdrop.addEventListener('click', e => { if (e.target === backdrop) closeJump(); });
  jInput.addEventListener('input', () => { jSel = 0; renderJumpList(); });

  // Capture-phase keydown so Quick Jump suppresses player.js hotkeys while open
  window.addEventListener('keydown', (e) => {
    if (backdrop.classList.contains('open')) {
      if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); closeJump(); return; }
      if (e.key === 'ArrowDown') { e.preventDefault(); e.stopImmediatePropagation(); jSel = Math.min(jMatches.length - 1, jSel + 1); renderJumpList(); return; }
      if (e.key === 'ArrowUp') { e.preventDefault(); e.stopImmediatePropagation(); jSel = Math.max(0, jSel - 1); renderJumpList(); return; }
      if (e.key === 'Enter') {
        e.preventDefault();
        e.stopImmediatePropagation();
        const raw = jInput.value.trim();
        closeJump();
        if (jMatches[jSel] && raw) jumpToIdx(jMatches[jSel].idx);
        else jumpByQuery(raw);
        return;
      }
      e.stopImmediatePropagation();
      return;
    }

    if (e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === cfg.quickJumpKey) {
      e.preventDefault();
      e.stopImmediatePropagation();
      openJump();
      return;
    }
    if (e.key === cfg.openKey || (cfg.altOpenKey && e.key.toUpperCase() === cfg.altOpenKey.toUpperCase())) {
      e.preventDefault();
      e.stopImmediatePropagation();
      openPresenter();
    }
  }, true);

  // Append shortcut hint to existing #help overlay if present
  const helpEl = document.getElementById('help');
  if (helpEl && !helpEl.textContent.includes('快速跳頁')) {
    helpEl.textContent += '\n/：快速跳頁（輸入 S17、A16 或關鍵字）\nShift+P：開啟雙視窗演講者控制台';
  }

  // Expose minimal clean API for testing & Codex integration
  window.__AMIDST_PRESENTER_BRIDGE__ = {
    openPresenter,
    openJump,
    closeJump,
    jumpByQuery,
    jumpToIdx,
    getState: readState,
    getSlides: () => slidesMeta.map(({ html, ...rest }) => rest),
  };

  // Record initial slide
  recordHistory(readState().idx);
})();
