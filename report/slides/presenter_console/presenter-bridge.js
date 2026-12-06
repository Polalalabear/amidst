/* Amidst Offline HTML Slides — Presenter Bridge & Quick Jump (Independent Module)
 * Works completely offline under file:// (window.open + postMessage) and http:// (paired postMessage).
 * Zero edits required to player.js or deck HTML; dynamically reads all slides from DOM.
 */
(() => {
  if (window.__AMIDST_PRESENTER_BRIDGE__) return;

  const cfg = Object.assign(
    {
      presenterUrl: null,          // auto-resolved relative to this script's directory
      openKey: 'P',                // Shift+P (keeps lowercase 'p' as prev() in player.js)
      altOpenKey: null,            // optional extra key e.g. 'C'
      quickJumpKey: '/',
      durationSec: 720,            // 12:00 limit
      targetSec: 675,              // 11:15 target
      closingId: null,             // auto-detected as last non-appendix slide
      appendixIndexId: 'AIDX',
      checkpoints: [
        { slideId: 'S06', label: '離 S06', elapsedSec: 202 },
        { slideId: 'S17', label: '進 S17', elapsedSec: 447 },
        { slideId: 'S20', label: '進 S20', elapsedSec: 601 },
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
  const resolvedPresenterUrl = new URL(presenterUrl, location.href);
  const expectedPresenterOrigin = resolvedPresenterUrl.protocol === 'file:' ? 'null' : resolvedPresenterUrl.origin; // 'null' under file://, exact origin under http(s)://
  const postTargetOrigin = expectedPresenterOrigin && expectedPresenterOrigin !== 'null'
    ? expectedPresenterOrigin
    : '*';
  const deckBaseUrl = location.href.replace(/[#?].*$/, '').replace(/[^/]*$/, '');

  const stage = document.getElementById('stage');
  if (!stage) return;

  const ALLOWED_CMDS = new Set([
    'next', 'prev', 'anim', 'black', 'closing', 'aidx', 'back',
    'videoToggle', 'videoReplay', 'videoStill', 'videoMute',
  ]);

  const searchKey = value => value.normalize('NFKC').toLowerCase().replace(/re[\s‐‑‒–—−-]*id/g, 'reid');

  function makeId() {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
      return crypto.randomUUID();
    }
    return Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('');
  }

  function isPlainObject(v) {
    return v !== null && typeof v === 'object' && !Array.isArray(v);
  }

  function isSafeStyleUrl(rawUrl) {
    try {
      const u = new URL(rawUrl, deckBaseUrl);
      return u.protocol === 'file:' || u.protocol === 'http:' || u.protocol === 'https:';
    } catch (_) {
      return false;
    }
  }

  function getPages() {
    return [...stage.querySelectorAll(':scope > section.am-page')];
  }

  function extractTitle(p) {
    const h = p.querySelector('h1, .v8-title, .am-title, .v8-question, .v8-cover-title, h2, .v8-chapter');
    if (h) return h.textContent.replace(/\s+/g, ' ').trim();
    return p.id || '';
  }

  function extractNotes(p) {
    if (cfg.notes && typeof cfg.notes[p.id] === 'string') return cfg.notes[p.id];
    if (p.dataset && p.dataset.notes) return p.dataset.notes;
    const aside = p.querySelector('aside.notes, .speaker-notes, [data-speaker-notes]');
    return aside ? aside.textContent.trim() : '';
  }

  function collectStyles() {
    const links = [];
    const inline = [];
    document.querySelectorAll('link[rel="stylesheet"]').forEach(l => {
      const href = l.getAttribute('href');
      if (!href || href.includes('presenter-bridge')) return;
      try {
        const abs = new URL(href, deckBaseUrl).href;
        if (isSafeStyleUrl(abs)) links.push(abs);
      } catch (_) {}
    });
    document.querySelectorAll('style').forEach(s => {
      if (typeof s.textContent === 'string' && s.textContent.trim()) {
        inline.push(s.textContent);
      }
    });
    return { links, inline };
  }

  function buildSlideMeta() {
    const pages = getPages();
    return pages.map((p, i) => {
      const stepEls = [...p.querySelectorAll('[data-step]')];
      let stepCount = stepEls.reduce((m, e) => Math.max(m, +e.dataset.step || 0), 0);
      const hasVideo = !!p.querySelector('video');
      if (hasVideo) stepCount = Math.max(stepCount, 1);
      const isAppendix = p.classList.contains('v8-appendix') || /^A/i.test(p.id);
      const bodyText = p.textContent.replace(/\s+/g, ' ').trim();
      const clone = p.cloneNode(true);
      clone.classList.remove('cur', 'enter');
      clone.removeAttribute('data-active-step');
      clone.querySelectorAll('[data-step]').forEach(el => {
        el.classList.remove('hide', 'reveal');
      });
      clone.querySelectorAll('script').forEach(el => el.remove());
      return {
        idx: i,
        id: p.id || `P${i + 1}`,
        title: extractTitle(p),
        isAppendix,
        stepCount,
        hasVideo,
        notes: extractNotes(p),
        bodyText,
        html: clone.outerHTML,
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
  let sessionId = null;
  let presenterReady = false;
  let handshakeTimer = null;
  let lastSentStateJson = '';
  const bridgeId = makeId();
  let msgSeq = 0;
  const seenMsgIds = new Set();

  function stopHandshakeTimer() {
    if (handshakeTimer !== null) {
      clearInterval(handshakeTimer);
      handshakeTimer = null;
    }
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

  function readState() {
    const pages = getPages();
    let playerState = null;
    if (window.__AMIDST_PLAYER__ && typeof window.__AMIDST_PLAYER__.getState === 'function') {
      try {
        const ps = window.__AMIDST_PLAYER__.getState();
        if (isPlainObject(ps)) playerState = ps;
      } catch (_) {}
    }
    let idx = (playerState && Number.isInteger(playerState.idx) && playerState.idx >= 0 && playerState.idx < pages.length)
      ? playerState.idx
      : pages.findIndex(p => p.classList.contains('cur'));
    if (idx < 0) idx = 0;
    const p = pages[idx];
    const anim = (playerState && typeof playerState.anim === 'boolean')
      ? playerState.anim
      : document.documentElement.classList.contains('anim');
    const blackEl = document.getElementById('black');
    const black = !!(blackEl && getComputedStyle(blackEl).display !== 'none');
    const dotsEl = document.getElementById('dots');
    const dotOn = dotsEl ? dotsEl.querySelectorAll('i.on').length : 0;
    const stepMax = (playerState && Number.isInteger(playerState.stepMax) && playerState.stepMax >= 0)
      ? playerState.stepMax
      : (slidesMeta[idx] ? slidesMeta[idx].stepCount : 0);
    let step;
    if (playerState && Number.isInteger(playerState.step) && playerState.step >= 0) {
      step = Math.min(stepMax, playerState.step);
    } else if (p && p.dataset && typeof p.dataset.activeStep === 'string' && /^\d+$/.test(p.dataset.activeStep)) {
      step = Math.min(stepMax, Number(p.dataset.activeStep));
    } else {
      step = anim && stepMax ? Math.max(0, dotOn - 1) : stepMax;
    }
    const activeStep = anim ? step : stepMax;
    const vid = p ? p.querySelector('video') : null;
    const videoWrap = vid ? vid.closest('.v10-video') : null;
    return {
      idx,
      id: p ? p.id : '',
      step,
      stepMax,
      activeStep,
      anim,
      black,
      hasVideo: !!vid,
      videoPaused: vid ? vid.paused : true,
      videoFallback: !!(videoWrap && videoWrap.classList.contains('fallback')),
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
    if (!sessionId) return;
    const msg = {
      __amidst: true,
      sessionId,
      msgId: `${bridgeId}:${++msgSeq}`,
      ...payload,
    };
    if (presenterWin && !presenterWin.closed) {
      try {
        presenterWin.postMessage(msg, postTargetOrigin);
      } catch (_) {}
    }
  }

  function pushInit() {
    const st = readState();
    recordHistory(st.idx);
    lastSentStateJson = JSON.stringify(st);
    const styles = collectStyles();
    sendToPresenter({
      type: 'init',
      deckBaseUrl,
      styleLinks: styles.links,
      inlineStyles: styles.inline,
      config: {
        durationSec: cfg.durationSec,
        targetSec: cfg.targetSec,
        checkpoints: cfg.checkpoints,
      },
      slides: slidesMeta,
      state: st,
    });
  }

  function pushState(force = false) {
    const st = readState();
    recordHistory(st.idx);
    if (!sessionId || !presenterWin || presenterWin.closed) return;
    const json = JSON.stringify(st);
    if (!force && presenterReady && json === lastSentStateJson) return;
    lastSentStateJson = json;
    sendToPresenter({ type: 'state', state: st });
  }

  // Dispatch keyboard events to player.js cleanly (or use optional window.__AMIDST_PLAYER__ hook)
  function sendKey(key) {
    window.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
  }

  function jumpToIdx(targetIdx, targetStep = 0) {
    if (!Number.isInteger(targetIdx) || targetIdx < 0 || targetIdx >= slidesMeta.length) return;
    const id = slidesMeta[targetIdx].id;
    const stepArg = targetStep === 'max'
      ? 'max'
      : (Number.isInteger(targetStep) && targetStep >= 0 ? targetStep : 0);
    if (window.amidstDeck && typeof window.amidstDeck.go === 'function') {
      window.amidstDeck.go(id, stepArg);
    } else if (window.__AMIDST_PLAYER__ && typeof window.__AMIDST_PLAYER__.go === 'function') {
      window.__AMIDST_PLAYER__.go(targetIdx, stepArg);
    } else {
      location.hash = '#' + encodeURIComponent(id);
      window.dispatchEvent(new HashChangeEvent('hashchange'));
    }
    setTimeout(() => pushState(), 30);
  }

  function jumpByQuery(raw) {
    const q = String(raw || '').trim();
    if (!q) return false;
    const up = q.toUpperCase();
    // Exact ID match (e.g. S17, A16, AIDX, AP1)
    if (up in byId) { jumpToIdx(byId[up], 0); return true; }
    // Bare number -> S01..S22 (zero-padded)
    if (/^\d+$/.test(up)) {
      const padded = 'S' + up.padStart(2, '0');
      if (padded in byId) { jumpToIdx(byId[padded], 0); return true; }
      const n = parseInt(up, 10) - 1;
      if (n >= 0 && n < slidesMeta.length) { jumpToIdx(n, 0); return true; }
    }
    // Single-digit S or A shorthand (e.g. s6 -> S06, a4 -> A04)
    const m = up.match(/^([SA])(\d)$/);
    if (m) {
      const padded = m[1] + '0' + m[2];
      if (padded in byId) { jumpToIdx(byId[padded], 0); return true; }
    }
    // Title / ID substring match
    const low = q.toLowerCase();
    const hit = slidesMeta.find(s => searchKey(s.id + ' ' + s.title).includes(searchKey(low)));
    if (hit) { jumpToIdx(hit.idx, 0); return true; }
    return false;
  }

  function handleCommand(msg) {
    if (!isPlainObject(msg) || msg.__amidst !== true) return;
    if (!sessionId || typeof msg.sessionId !== 'string' || msg.sessionId !== sessionId) return;
    if (msg.msgId !== undefined) {
      if (typeof msg.msgId !== 'string' || !msg.msgId || msg.msgId.length > 128) return;
      if (isDuplicateMsgId(msg.msgId)) return;
    }
    if (typeof msg.type !== 'string') return;

    if (msg.type === 'hello') {
      pushInit();
      return;
    }
    if (msg.type === 'ack') {
      presenterReady = true;
      stopHandshakeTimer();
      return;
    }
    if (msg.type === 'go') {
      if (typeof msg.idx !== 'number' || !Number.isInteger(msg.idx)) return;
      if (msg.idx < 0 || msg.idx >= slidesMeta.length) return;
      jumpToIdx(msg.idx, 0);
      return;
    }
    if (msg.type !== 'cmd') return;
    if (typeof msg.cmd !== 'string' || !ALLOWED_CMDS.has(msg.cmd)) return;

    const st = readState();
    const curPage = getPages()[st.idx];
    const vid = curPage ? curPage.querySelector('video') : null;
    switch (msg.cmd) {
      case 'next': sendKey('ArrowRight'); break;
      case 'prev': sendKey('ArrowLeft'); break;
      case 'anim': sendKey('a'); break;
      case 'black': sendKey('b'); break;
      case 'closing': jumpToIdx(closingIdx, 'max'); break;
      case 'aidx': if (appendixIdx >= 0) jumpToIdx(appendixIdx, 0); else sendKey('g'); break;
      case 'back':
        if (historyStack.length > 1) {
          historyStack.pop(); // remove current
          const prevIdx = historyStack.pop();
          if (typeof prevIdx === 'number') jumpToIdx(prevIdx, 0);
        }
        break;
      case 'videoToggle':
        if (vid) sendKey('v');
        else {
          const vSlide = slidesMeta.find(s => s.hasVideo);
          if (vSlide) jumpToIdx(vSlide.idx, 0);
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
    setTimeout(() => pushState(), 40);
  }

  window.addEventListener('message', e => {
    if (!presenterWin || presenterWin.closed) return;
    if (e.source !== presenterWin) return;
    if (e.origin !== expectedPresenterOrigin) return;
    handleCommand(e.data);
  });

  function openPresenter() {
    if (presenterWin && !presenterWin.closed) {
      presenterWin.focus();
      if (presenterReady) pushState(true);
      else pushInit();
      return;
    }
    stopHandshakeTimer();
    presenterReady = false;
    lastSentStateJson = '';
    sessionId = makeId();
    const targetUrl = new URL(resolvedPresenterUrl.href);
    targetUrl.hash = 'ap-session=' + encodeURIComponent(sessionId);
    presenterWin = window.open(
      targetUrl.href,
      '_blank',
      'width=1280,height=820,menubar=no,toolbar=no,location=no,status=no,resizable=yes'
    );
    if (!presenterWin) {
      sessionId = null;
      const t = document.getElementById('toast');
      if (t) { t.textContent = '請允許瀏覽器開啟彈出視窗以使用演講者控制台'; t.style.opacity = 1; setTimeout(() => t.style.opacity = 0, 2600); }
      return;
    }
    // Retry handshake until presenter acknowledges init (or window closes / retry cap reached)
    let tries = 0;
    handshakeTimer = setInterval(() => {
      tries++;
      if (presenterReady || !presenterWin || presenterWin.closed || tries > 15) {
        stopHandshakeTimer();
        return;
      }
      pushInit();
    }, 200);
  }

  // Observe deck state changes so presenter stays synced even when using clicker/keyboard on main window
  const mo = new MutationObserver(() => pushState());
  mo.observe(stage, { attributes: true, subtree: true, attributeFilter: ['class', 'data-active-step'] });
  const dotsEl = document.getElementById('dots');
  if (dotsEl) mo.observe(dotsEl, { childList: true, subtree: true, attributes: true });
  const blackEl = document.getElementById('black');
  if (blackEl) mo.observe(blackEl, { attributes: true, attributeFilter: ['style'] });
  mo.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  document.querySelectorAll('video').forEach(v => {
    v.addEventListener('play', () => pushState());
    v.addEventListener('pause', () => pushState());
  });
  window.addEventListener('hashchange', () => setTimeout(() => pushState(), 30));
  document.addEventListener('amidst:state', () => pushState());
  window.addEventListener('amidst:state', () => pushState());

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
    const normNum = /^\d+$/.test(q) ? ('s' + q.padStart(2, '0')) : '';
    const shortM = q.match(/^([sa])(\d)$/);
    const normShort = shortM ? (shortM[1] + '0' + shortM[2]) : '';
    const matched = slidesMeta.filter(s => {
      if (!q) return true;
      const idLow = s.id.toLowerCase();
      const hay = idLow + ' ' + s.title.toLowerCase();
      if (searchKey(hay).includes(searchKey(q))) return true;
      if (normNum && idLow === normNum) return true;
      if (normShort && idLow === normShort) return true;
      return false;
    });
    if (q) {
      matched.sort((a, b) => {
        const aId = a.id.toLowerCase();
        const bId = b.id.toLowerCase();
        const aExact = (aId === q || aId === normNum || aId === normShort) ? 0 : 1;
        const bExact = (bId === q || bId === normNum || bId === normShort) ? 0 : 1;
        return aExact - bExact || a.idx - b.idx;
      });
    }
    jMatches = matched.slice(0, 12);
    jSel = Math.min(jSel, Math.max(0, jMatches.length - 1));
    jList.replaceChildren();
    jMatches.forEach((s, i) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ap-jump-item' + (i === jSel ? ' sel' : '');
      const idSpan = document.createElement('span');
      idSpan.className = 'ap-jump-id';
      idSpan.textContent = s.id;
      const titleSpan = document.createElement('span');
      titleSpan.className = 'ap-jump-title';
      titleSpan.textContent = s.title || s.id;
      const tagSpan = document.createElement('span');
      tagSpan.className = 'ap-jump-tag';
      tagSpan.textContent = s.isAppendix ? '附錄' : '主線';
      btn.append(idSpan, titleSpan, tagSpan);
      btn.addEventListener('click', () => { closeJump(); jumpToIdx(s.idx, 0); });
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
        if (jMatches[jSel] && (raw || jSel > 0)) jumpToIdx(jMatches[jSel].idx, 0);
        else if (raw) jumpByQuery(raw);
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
  setTimeout(() => recordHistory(readState().idx), 50);
})();
