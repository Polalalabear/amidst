(() => {
  const root = document.documentElement, stage = document.getElementById('stage');
  const pages = [...stage.querySelectorAll(':scope > section.am-page')];
  const byId = Object.fromEntries(pages.map((p, i) => [p.id, i]));
  const steps = pages.map(p => {
    const els = [...p.querySelectorAll('[data-step]')];
    let n = els.reduce((m, e) => Math.max(m, +e.dataset.step), 0);
    if (p.querySelector('video')) n = Math.max(n, 1);  // One extra step plays the clip.
    return { els, n };
  });
  const mainCount = pages.filter(p => !p.classList.contains('v8-appendix')).length;
  const lastMainIdx = pages.findLastIndex(p => !p.classList.contains('v8-appendix'));
  const closingIdx = byId.S22 ?? lastMainIdx;
  const pageAliases = { search: 'S02', demo: 'S06', conclusion: 'S22', qa: 'S24', 'q&a': 'S24', appendix: 'AIDX' };
  let idx = 0, step = 0;
  let activePage = null, lastStep = 0, lastAnim = false;
  const params = new URLSearchParams(location.search);
  let anim = params.get('static') !== '1' && localStorage.getItem('amidst-v15-anim') !== 'off';
  root.classList.toggle('anim', anim);
  const dots = document.getElementById('dots'), bar = document.getElementById('bar');
  const toast = (s) => { const t = document.getElementById('toast'); t.textContent = s; t.style.opacity = 1; clearTimeout(toast.h); toast.h = setTimeout(() => t.style.opacity = 0, 1400); };

  function fit() {
    const s = Math.min(innerWidth / 1920, innerHeight / 1080);
    stage.style.transform = `translate(-50%, -50%) scale(${s})`;
    stage.style.transformOrigin = 'center center';
  }
  function video() { return pages[idx].querySelector('video'); }
  function getState() {
    return { idx, id: pages[idx].id, step: anim ? step : steps[idx].n, stepMax: steps[idx].n, anim };
  }
  function notifyState() {
    document.dispatchEvent(new CustomEvent('amidst:state', { detail: getState() }));
  }
  function paint(entering = false) {
    const p = pages[idx];
    const st = steps[idx];
    const changedPage = p !== activePage;
    const endedAt = anim ? step : st.n;
    const advancing = !changedPage && lastAnim && anim && step > lastStep;

    // Set every reveal state before showing the page. Going backwards hides immediately.
    p.dataset.activeStep = String(endedAt);
    for (const el of st.els) {
      const hidden = anim && Number(el.dataset.step) > endedAt;
      const wasHidden = el.classList.contains('hide');
      el.classList.toggle('hide', hidden);
      if (changedPage || hidden || !anim) el.classList.remove('reveal');
      else if (advancing && wasHidden) el.classList.add('reveal');
    }

    if (changedPage) {
      if (activePage) {
        activePage.classList.remove('cur', 'enter');
        activePage.querySelector('video')?.pause();
      }
      // Stepped slides show the title on their first visible frame.
      p.classList.toggle('enter', Boolean(activePage && entering && anim && !st.n));
      p.classList.add('cur');
      activePage = p;
    }
    lastStep = step;
    lastAnim = anim;
    dots.replaceChildren();
    if (st.n && anim) for (let k = 0; k <= st.n; k++) { const i = document.createElement('i'); if (k <= step) i.className = 'on'; dots.appendChild(i); }
    bar.style.width = (p.classList.contains('v8-appendix') ? 100 : (100 * (idx + 1) / mainCount)) + '%';
    if (location.hash !== '#' + p.id) history.replaceState(null, '', '#' + p.id);
    notifyState();
  }
  function go(i, s, entering = true) {
    idx = Math.max(0, Math.min(pages.length - 1, i));
    step = s === 'max' ? steps[idx].n : Math.max(0, Math.min(steps[idx].n, s || 0));
    paint(entering);
  }
  function playVideo(v) {
    v.play().catch(error => {
      // Back, pause, or a quick page change can cancel a pending play normally.
      if (error.name !== 'AbortError') fallback(v);
    });
  }
  function next() {
    const v = video();
    if (v && step === 0) { step = 1; paint(false); playVideo(v); return; }
    if (anim && step < steps[idx].n && !v) { step++; paint(false); return; }
    if (idx < pages.length - 1) go(idx + 1, 0);
  }
  function prev() {
    const v = video();
    if (v && step > 0) { v.pause(); step = 0; paint(false); return; }
    if (anim && step > 0) { step--; paint(false); return; }
    if (idx > 0) go(idx - 1, 'max');
  }
  function fallback(v) { v.closest('.v10-video').classList.add('fallback'); toast('影片無法播放：改用靜態截圖'); notifyState(); }
  document.querySelectorAll('.v10-video video').forEach(v => {
    v.addEventListener('error', () => fallback(v), true);
    v.querySelectorAll('source').forEach(s => s.addEventListener('error', () => fallback(v)));
  });
  function fromHash() {
    let id;
    try { id = decodeURIComponent(location.hash.slice(1)); } catch (_) { id = ''; }
    const alias = id.toLowerCase();
    const destination = alias === 'qa' || alias === 'q&a' ? 'max' : 0;
    id = pageAliases[alias] || id.toUpperCase();
    if (Object.hasOwn(byId, id)) {
      if (!activePage || activePage.id !== id || destination === 'max') go(byId[id], destination);
    } else if (!activePage) {
      go(0, 0);
    }
  }
  addEventListener('hashchange', fromHash);
  addEventListener('resize', fit);
  document.addEventListener('click', (e) => {
    const a = e.target.closest('a[href^="#"]');
    if (a) { e.preventDefault(); const id = a.getAttribute('href').slice(1); if (Object.hasOwn(byId, id)) { history.pushState(null, '', '#' + id); go(byId[id], a.hasAttribute('data-final-step') ? 'max' : 0); } }
  });
  addEventListener('popstate', fromHash);
  addEventListener('keydown', (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const k = e.key, v = video();
    if (['ArrowRight', 'ArrowDown', 'PageDown', ' ', 'Enter', 'n'].includes(k)) { e.preventDefault(); next(); }
    else if (['ArrowLeft', 'ArrowUp', 'PageUp', 'Backspace', 'p'].includes(k)) { e.preventDefault(); prev(); }
    else if (k === 'Home') go(0, 0);
    else if (k === 'End') go(lastMainIdx, 0);
    else if (k === 'f' || k === 'F') { document.fullscreenElement ? document.exitFullscreen() : root.requestFullscreen(); }
    else if (k === 'a' || k === 'A') { anim = !anim; root.classList.toggle('anim', anim); localStorage.setItem('amidst-v15-anim', anim ? 'on' : 'off'); step = anim ? 0 : steps[idx].n; paint(false); toast(anim ? '動畫：開' : '動畫：關（整頁最終狀態）'); }
    else if (k === 'b' || k === 'B' || k === '.' || k === 'w' || k === 'W') { const bl = document.getElementById('black'); bl.style.display = bl.style.display === 'block' ? 'none' : 'block'; notifyState(); }
    else if (k === 'g' || k === 'G' || k === 't' || k === 'T') { history.pushState(null, '', '#AIDX'); go(byId['AIDX'], 0); }
    else if (k === 'z' || k === 'Z') go(closingIdx, 'max');
    else if (k === 'h' || k === 'H' || k === '?') { const h = document.getElementById('help'); h.style.display = h.style.display === 'block' ? 'none' : 'block'; }
    else if (v && (k === 'v' || k === 'V' || k === 'k' || k === 'K')) { if (v.paused) { step = 1; paint(false); playVideo(v); } else v.pause(); }
    else if (v && (k === 'j' || k === 'J')) v.currentTime = Math.max(0, v.currentTime - 5);
    else if (v && (k === 'l' || k === 'L')) v.currentTime = Math.min(v.duration || 0, v.currentTime + 5);
    else if (v && k === '0') { v.currentTime = 0; playVideo(v); }
    else if (v && (k === 'm' || k === 'M')) { v.muted = !v.muted; toast(v.muted ? '影片靜音' : '影片聲音：開'); }
    else if (v && (k === 's' || k === 'S')) {
      if (v.closest('.v10-video').classList.toggle('fallback')) v.pause();
      notifyState();
    }
  });
  window.__AMIDST_PLAYER__ = { go, getState };
  fit();
  fromHash();
})();
