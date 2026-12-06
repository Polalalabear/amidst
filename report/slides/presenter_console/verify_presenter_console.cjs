'use strict';

/* Focused browser regression tests for the standalone presenter_console module (#1008 / #1009).
 * Uses AMIDST_PLAYWRIGHT (or 'playwright') with headless Chrome by default (D334).
 * Completely self-contained: does not modify or depend on report/slides/oral or private files.
 *
 * Run:
 *   node report/slides/presenter_console/verify_presenter_console.cjs
 *   AMIDST_PLAYWRIGHT=/path/to/playwright node report/slides/presenter_console/verify_presenter_console.cjs
 */

const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require(process.env.AMIDST_PLAYWRIGHT || 'playwright');

const MODULE_DIR = __dirname;
const XSS_RAW_TITLE = '<img src=x onerror="window.__xss=1"> & <b>安全標題</b>';
const XSS_HTML_ESCAPED = '&lt;img src=x onerror=&quot;window.__xss=1&quot;&gt; &amp; &lt;b&gt;安全標題&lt;/b&gt;';

function launchOptions() {
  const headless = process.env.HEADLESS !== '0' && process.env.AMIDST_HEADFUL !== '1';
  if (process.env.CHROME_EXECUTABLE) {
    return { executablePath: process.env.CHROME_EXECUTABLE, headless };
  }
  return { channel: 'chrome', headless };
}

function buildSyntheticDeckHtml({ bridgeCssHref, bridgeJsHref }) {
  return `<!doctype html>
<html lang="zh-Hant" class="anim">
<head>
<meta charset="utf-8">
<title>Synthetic Presenter Console Regression Deck</title>
<style>
  html, body { margin: 0; height: 100%; background: #111; overflow: hidden; font-family: sans-serif; }
  #stage { position: absolute; left: 50%; top: 50%; width: 1920px; height: 1080px; transform-origin: center center; }
  #stage > section.am-page { position: absolute; inset: 0; display: none; flex-direction: column; padding: 60px; background: #f7f6f1; color: #10213f; box-sizing: border-box; }
  #stage > section.am-page.cur { display: flex; }
  [data-step].hide { visibility: hidden; opacity: 0; pointer-events: none; }
  #dots { position: absolute; left: 50%; bottom: 16px; transform: translateX(-50%); display: flex; gap: 10px; z-index: 4; }
  #dots i { width: 14px; height: 14px; border-radius: 50%; background: #10213f; opacity: 0.2; display: block; }
  #dots i.on { opacity: 0.85; }
  #black { position: fixed; inset: 0; background: #000; display: none; z-index: 9; }
  #help { position: fixed; right: 20px; top: 20px; display: none; white-space: pre; }
  #toast { position: fixed; left: 50%; top: 20px; opacity: 0; }

  /* v13-compatible single-card focus + overview stepping rules */
  .v8-query .v13-focus { display: none; padding: 24px; background: #fff; border: 2px solid #2a78d6; border-radius: 12px; }
  .v8-query .v13-overview { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }
  @media screen {
    .anim .v8-query[data-active-step] .v13-overview { display: none; }
    .anim .v8-query[data-active-step="5"] .v13-overview { display: grid; }
    .anim .v8-query[data-active-step="1"] .v13-focus[data-step="1"],
    .anim .v8-query[data-active-step="2"] .v13-focus[data-step="2"],
    .anim .v8-query[data-active-step="3"] .v13-focus[data-step="3"],
    .anim .v8-query[data-active-step="4"] .v13-focus[data-step="4"] {
      display: block;
      opacity: 1;
    }
  }
</style>
<link rel="stylesheet" href="${bridgeCssHref}">
</head>
<body>
<div id="stage">
  <section id="S01" class="am-page v8">
    <h1 class="v8-title">封面：隔離測試簡報</h1>
    <p>合成測試起始頁（提及 S05 作為標題干擾測試）</p>
  </section>

  <section id="S02" class="am-page v8">
    <h1 class="v8-title">${XSS_HTML_ESCAPED}</h1>
    <p>驗證安全文字渲染</p>
  </section>

  <section id="S05" class="am-page v8 v8-query" data-notes="S05 測試講稿：五步單卡切換。">
    <h1 class="v8-title">Re–ID 自然語言查詢五步流程</h1>
    <div class="v8-body">
      <article class="v13-focus" data-step="1"><h2>單卡 1：查詢語句</h2></article>
      <article class="v13-focus" data-step="2"><h2>單卡 2：拆解條件</h2></article>
      <article class="v13-focus" data-step="3"><h2>單卡 3：候選清單</h2></article>
      <article class="v13-focus" data-step="4"><h2>單卡 4：範圍縮減</h2></article>
      <div class="v13-overview" data-step="5">
        <div>全貌 1</div><div>全貌 2</div><div>全貌 3</div><div>全貌 4</div>
      </div>
    </div>
  </section>

  <section id="S06" class="am-page v8">
    <h1 class="v8-title">結語頁</h1>
  </section>

  <section id="AIDX" class="am-page v8 v8-appendix">
    <h1 class="v8-title">附錄目錄</h1>
  </section>
  <div id="dots"></div>
</div>
<div id="black"></div>
<div id="help">H：說明</div>
<div id="toast"></div>

<script>
(() => {
  const root = document.documentElement;
  const stage = document.getElementById('stage');
  const pages = [...stage.querySelectorAll(':scope > section.am-page')];
  const byId = Object.fromEntries(pages.map((p, i) => [p.id, i]));
  const steps = pages.map(p => {
    const els = [...p.querySelectorAll('[data-step]')];
    const n = els.reduce((m, e) => Math.max(m, +e.dataset.step || 0), 0);
    return { els, n };
  });
  const dots = document.getElementById('dots');
  const lastMainIdx = pages.findLastIndex(p => !p.classList.contains('v8-appendix'));
  let idx = 0, step = 0, anim = true, activePage = null;

  function fit() {
    const s = Math.min(innerWidth / 1920, innerHeight / 1080);
    stage.style.transform = 'translate(-50%, -50%) scale(' + s + ')';
  }
  function getState() {
    return { idx, id: pages[idx].id, step: anim ? step : steps[idx].n, stepMax: steps[idx].n, anim };
  }
  function notifyState() {
    document.dispatchEvent(new CustomEvent('amidst:state', { detail: getState() }));
  }
  function paint() {
    const p = pages[idx];
    const st = steps[idx];
    const endedAt = anim ? step : st.n;
    p.dataset.activeStep = String(endedAt);
    for (const el of st.els) {
      el.classList.toggle('hide', anim && Number(el.dataset.step) > endedAt);
    }
    if (p !== activePage) {
      if (activePage) activePage.classList.remove('cur');
      p.classList.add('cur');
      activePage = p;
    }
    dots.replaceChildren();
    if (st.n && anim) {
      for (let k = 0; k <= st.n; k++) {
        const i = document.createElement('i');
        if (k <= step) i.className = 'on';
        dots.appendChild(i);
      }
    }
    if (location.hash !== '#' + p.id) history.replaceState(null, '', '#' + p.id);
    notifyState();
  }
  function go(i, s) {
    idx = Math.max(0, Math.min(pages.length - 1, i));
    step = s === 'max' ? steps[idx].n : Math.max(0, Math.min(steps[idx].n, s || 0));
    paint();
  }
  function next() {
    if (anim && step < steps[idx].n) { step++; paint(); return; }
    if (idx < pages.length - 1) go(idx + 1, 0);
  }
  function prev() {
    if (anim && step > 0) { step--; paint(); return; }
    if (idx > 0) go(idx - 1, 'max');
  }
  function fromHash() {
    let id = '';
    try { id = decodeURIComponent(location.hash.slice(1)).toUpperCase(); } catch (_) {}
    if (Object.hasOwn(byId, id)) go(byId[id], 0);
    else if (!activePage) go(0, 0);
  }
  addEventListener('hashchange', fromHash);
  addEventListener('resize', fit);
  addEventListener('keydown', (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const k = e.key;
    if (['ArrowRight', 'ArrowDown', 'PageDown', ' ', 'Enter'].includes(k)) { e.preventDefault(); next(); }
    else if (['ArrowLeft', 'ArrowUp', 'PageUp', 'Backspace', 'p'].includes(k)) { e.preventDefault(); prev(); }
    else if (k === 'a' || k === 'A') { anim = !anim; root.classList.toggle('anim', anim); step = anim ? 0 : steps[idx].n; paint(); }
    else if (k === 'b' || k === 'B' || k === '.') { const bl = document.getElementById('black'); bl.style.display = bl.style.display === 'block' ? 'none' : 'block'; notifyState(); }
    else if (k === 'g' || k === 'G') go(byId.AIDX, 0);
    else if (k === 'z' || k === 'Z') go(lastMainIdx, 'max');
  });
  window.__AMIDST_PLAYER__ = { go, getState };
  fit();
  fromHash();
})();
</script>
<script src="${bridgeJsHref}"></script>
</body>
</html>`;
}

function expectedS05Visibility(step) {
  return {
    activeStep: String(step),
    focus1: step === 1,
    focus2: step === 2,
    focus3: step === 3,
    focus4: step === 4,
    overview: step === 5,
  };
}

async function readDeckS05Visibility(deck) {
  return deck.evaluate(() => {
    const page = document.getElementById('S05');
    const shown = (sel) => {
      const el = page?.querySelector(sel);
      if (!el) return false;
      const cs = getComputedStyle(el);
      const r = el.getBoundingClientRect();
      return cs.display !== 'none' && cs.visibility !== 'hidden' && !el.classList.contains('hide') && r.width > 0 && r.height > 0;
    };
    return {
      activeStep: page?.dataset.activeStep ?? null,
      focus1: shown('.v13-focus[data-step="1"]'),
      focus2: shown('.v13-focus[data-step="2"]'),
      focus3: shown('.v13-focus[data-step="3"]'),
      focus4: shown('.v13-focus[data-step="4"]'),
      overview: shown('.v13-overview'),
    };
  });
}

async function waitForPreviewS05Visibility(presenter, expected) {
  await presenter.waitForFunction((exp) => {
    const cf = document.getElementById('cur-frame');
    const doc = cf && cf.contentDocument;
    const page = doc && doc.getElementById('S05');
    if (!doc || !page) return false;
    const shown = (sel) => {
      const el = page.querySelector(sel);
      if (!el) return false;
      const cs = doc.defaultView.getComputedStyle(el);
      const r = el.getBoundingClientRect();
      return cs.display !== 'none' && cs.visibility !== 'hidden' && !el.classList.contains('hide') && r.width > 0 && r.height > 0;
    };
    return page.dataset.activeStep === exp.activeStep
      && shown('.v13-focus[data-step="1"]') === exp.focus1
      && shown('.v13-focus[data-step="2"]') === exp.focus2
      && shown('.v13-focus[data-step="3"]') === exp.focus3
      && shown('.v13-focus[data-step="4"]') === exp.focus4
      && shown('.v13-overview') === exp.overview;
  }, expected, { timeout: 5000 });
}

async function assertS05StepSynced(deck, presenter, step) {
  const exp = expectedS05Visibility(step);
  await deck.waitForFunction((s) => window.__AMIDST_PLAYER__.getState().id === 'S05'
    && window.__AMIDST_PLAYER__.getState().step === s, step, { timeout: 5000 });
  assert.deepEqual(await readDeckS05Visibility(deck), exp, `Deck S05 visibility mismatch at step ${step}`);
  await presenter.waitForFunction((s) => document.getElementById('cur-label')?.textContent.includes('S05')
    && document.getElementById('cur-step')?.textContent === `步驟 ${s}/5`, step, { timeout: 5000 });
  await waitForPreviewS05Visibility(presenter, exp);
}

async function attachInstrumentation(ctx) {
  await ctx.addInitScript(() => {
    window.__frameMetrics = { srcdocSets: 0, curLoads: 0 };
    const origOpen = window.open;
    window.open = function (...args) {
      const w = origOpen.apply(this, args);
      window.__testLastPopup = w;
      return w;
    };
    const desc = Object.getOwnPropertyDescriptor(HTMLIFrameElement.prototype, 'srcdoc');
    if (desc && desc.set) {
      Object.defineProperty(HTMLIFrameElement.prototype, 'srcdoc', {
        configurable: true,
        get: desc.get,
        set(val) {
          if (this.id === 'cur-frame') {
            window.__frameMetrics.srcdocSets++;
            if (!this.__amidstLoadHooked) {
              this.__amidstLoadHooked = true;
              this.addEventListener('load', () => { window.__frameMetrics.curLoads++; });
            }
          }
          return desc.set.call(this, val);
        },
      });
    }
  });
}

async function testFileProtocolSuite(browser) {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'amidst-pc-file-'));
  const errors = [];
  const network = [];
  try {
    const deckPath = path.join(tmpDir, 'index.html');
    const deckHtml = buildSyntheticDeckHtml({
      bridgeCssHref: pathToFileURL(path.join(MODULE_DIR, 'presenter-bridge.css')).href,
      bridgeJsHref: pathToFileURL(path.join(MODULE_DIR, 'presenter-bridge.js')).href,
    });
    fs.writeFileSync(deckPath, deckHtml, 'utf8');

    const ctx = await browser.newContext({ offline: true, viewport: { width: 1280, height: 800 } });
    await attachInstrumentation(ctx);
    ctx.on('page', page => page.on('pageerror', err => errors.push(err.message)));
    ctx.on('request', req => { if (/^https?:/.test(req.url())) network.push(req.url()); });

    const deck = await ctx.newPage();
    const deckUrl = pathToFileURL(deckPath).href;

    // 1. Direct open #S05 starts at 0/5
    await deck.goto(deckUrl + '#S05');
    await deck.locator('section.cur#S05').waitFor();
    assert.deepEqual(await deck.evaluate(() => window.__AMIDST_PLAYER__.getState()), {
      idx: 2, id: 'S05', step: 0, stepMax: 5, anim: true,
    });

    // 2. Shift+P opens presenter console; verify NO repeated preview reloads after first sync
    const popupPromise = ctx.waitForEvent('page');
    await deck.keyboard.press('Shift+P');
    const presenter = await popupPromise;
    await presenter.waitForFunction(() => document.getElementById('conn')?.textContent.includes('已同步'));
    await assertS05StepSynced(deck, presenter, 0);

    const afterInitialSync = await presenter.evaluate(() => ({ ...window.__frameMetrics }));
    assert.equal(afterInitialSync.srcdocSets, 1, `Expected exactly 1 initial curFrame srcdoc set, got ${afterInitialSync.srcdocSets}`);
    assert.equal(afterInitialSync.curLoads, 1, `Expected exactly 1 initial curFrame load, got ${afterInitialSync.curLoads}`);

    // Wait 3.5 s (longer than legacy 15 x 200ms retry loop) and verify zero extra reloads
    await presenter.waitForTimeout(3500);
    const afterWait = await presenter.evaluate(() => ({ ...window.__frameMetrics }));
    assert.equal(afterWait.srcdocSets, 1, `curFrame srcdoc reloaded after sync: ${afterWait.srcdocSets}`);
    assert.equal(afterWait.curLoads, 1, `curFrame loaded again after sync: ${afterWait.curLoads}`);
    console.log('PASS [P2] file:// initial sync stops retries with 0 extra preview reloads over 3.5 s');

    await presenter.fill('#filter', 'ReID');
    assert.equal(await presenter.locator('.thumb-btn:not(.hidden)').count(), 1);
    assert.match(await presenter.locator('.thumb-btn:not(.hidden)').innerText(), /S05/);
    await presenter.fill('#filter', '');
    const clock = presenter.locator('#clock-remain');
    assert.equal(await clock.innerText(), '00:00');
    await presenter.click('#t-toggle');
    await presenter.waitForFunction(() => document.querySelector('#clock-remain').textContent !== '00:00');
    await presenter.click('#t-toggle');
    const paused = await clock.innerText();
    await presenter.waitForTimeout(1100);
    assert.equal(await clock.innerText(), paused);
    await presenter.click('#t-reset');
    assert.equal(await clock.innerText(), '00:00');

    // 3. P1: Safe text rendering (no HTML/XSS injection) in Quick Jump (/) and Presenter Console grid
    await deck.bringToFront();
    await deck.keyboard.press('/');
    await deck.locator('#ap-jump-backdrop.open').waitFor();
    const quickJumpSafe = await deck.evaluate((expectedText) => {
      const titles = [...document.querySelectorAll('#ap-jump-list .ap-jump-title')];
      const hit = titles.find(el => el.textContent === expectedText);
      const anyHtmlChild = titles.some(el => el.querySelector('img, b, script') !== null);
      return { foundExact: Boolean(hit), anyHtmlChild, xssRan: Boolean(window.__xss) };
    }, XSS_RAW_TITLE);
    assert.deepEqual(quickJumpSafe, { foundExact: true, anyHtmlChild: false, xssRan: false });
    await deck.keyboard.press('Escape');

    const consoleGridSafe = await presenter.evaluate((expectedText) => {
      const titles = [...document.querySelectorAll('.thumb-btn .thumb-title')];
      const hit = titles.find(el => el.textContent === expectedText);
      const anyHtmlChild = titles.some(el => el.querySelector('img, b, script') !== null);
      return { foundExact: Boolean(hit), anyHtmlChild, xssRan: Boolean(window.__xss) };
    }, XSS_RAW_TITLE);
    assert.deepEqual(consoleGridSafe, { foundExact: true, anyHtmlChild: false, xssRan: false });
    console.log('PASS [P1] Safe text rendering blocks HTML/XSS in Quick Jump and Console slide list');

    // 4. P1: Paired window source verification and strict field validation (Bridge + Console)
    const realSessionId = await presenter.evaluate(() => {
      const m = location.hash.match(/ap-session=([^&]+)/);
      return m ? decodeURIComponent(m[1]) : '';
    });
    assert.ok(realSessionId.length >= 8, 'Expected paired session token in presenter URL hash');

    // 4a. Forged messages to Bridge from non-paired sources (self + embedded iframe)
    await deck.evaluate((sid) => {
      window.postMessage({ __amidst: true, sessionId: sid, type: 'cmd', cmd: 'next' }, '*');
      const iframe = document.createElement('iframe');
      iframe.srcdoc = `<script>window.parent.postMessage({ __amidst: true, sessionId: ${JSON.stringify(sid)}, type: 'cmd', cmd: 'next' }, '*');</script>`;
      document.body.appendChild(iframe);
    }, realSessionId);

    // 4b. Malformed messages to Bridge even from the paired presenter window
    await presenter.evaluate((sid) => {
      const badPayloads = [
        { __amidst: true, sessionId: 'wrong-session', type: 'cmd', cmd: 'next' },
        { __amidst: true, type: 'cmd', cmd: 'next' },
        { __amidst: true, sessionId: sid, type: 'evil', cmd: 'next' },
        { __amidst: true, sessionId: sid, type: 'cmd', cmd: 'unknown-cmd' },
        { __amidst: true, sessionId: sid, type: 'go', idx: -1 },
        { __amidst: true, sessionId: sid, type: 'go', idx: 999 },
        { __amidst: true, sessionId: sid, type: 'go', idx: 1.5 },
        { __amidst: true, sessionId: sid, type: 'go', idx: '0' },
      ];
      for (const p of badPayloads) window.opener.postMessage(p, '*');
    }, realSessionId);

    // 4c. Forged & malformed messages to Console (self source + malformed fields from opener)
    await presenter.evaluate((sid) => {
      window.postMessage({
        __amidst: true,
        sessionId: sid,
        type: 'state',
        state: { idx: 0, id: 'S01', step: 0, stepMax: 0, anim: true },
      }, '*');
    }, realSessionId);
    await deck.evaluate((sid) => {
      const pop = window.__testLastPopup;
      const badToConsole = [
        { __amidst: true, sessionId: 'wrong-session', type: 'state', state: { idx: 0, id: 'S01', step: 0, stepMax: 0, anim: true } },
        { __amidst: true, sessionId: sid, type: 'bogus', state: { idx: 0, id: 'S01', step: 0, stepMax: 0, anim: true } },
        { __amidst: true, sessionId: sid, type: 'init', deckBaseUrl: 'javascript:alert(1)', slides: [], state: { idx: 0, step: 0, anim: true } },
        { __amidst: true, sessionId: sid, type: 'init', slides: 'not-array', state: { idx: 0, step: 0, anim: true } },
        { __amidst: true, sessionId: sid, type: 'state', state: { idx: 999, step: 0, stepMax: 0, anim: true } },
        { __amidst: true, sessionId: sid, type: 'state', state: { idx: '0', step: 0, stepMax: 0, anim: true } },
        { __amidst: true, sessionId: sid, type: 'state', state: { idx: 0, step: -1, stepMax: 0, anim: true } },
        { __amidst: true, sessionId: sid, type: 'state', state: { idx: 0, step: 0, stepMax: 0, anim: 'yes' } },
      ];
      for (const p of badToConsole) pop.postMessage(p, '*');
    }, realSessionId);

    await presenter.waitForTimeout(200);
    await assertS05StepSynced(deck, presenter, 0);
    console.log('PASS [P1] Bridge and Console reject untrusted sources and invalid message types/fields');

    // 5. P2 (v13): Console preview syncs single-card focus steps 0 -> 1 -> 2 -> 3 -> 4 -> 5 and reverse 5 -> 0
    for (let s = 1; s <= 5; s++) {
      await presenter.locator('#btn-next').click();
      await assertS05StepSynced(deck, presenter, s);
    }
    for (let s = 4; s >= 0; s--) {
      await presenter.locator('#btn-prev').click();
      await assertS05StepSynced(deck, presenter, s);
    }
    const afterStepping = await presenter.evaluate(() => ({ ...window.__frameMetrics }));
    assert.equal(afterStepping.srcdocSets, 1, `Same-slide stepping must reuse preview iframe without reload (got ${afterStepping.srcdocSets})`);
    assert.equal(afterStepping.curLoads, 1, `Same-slide stepping must not reload curFrame (got ${afterStepping.curLoads})`);

    // Also verify animation toggle OFF shows full overview in both deck & preview, then ON returns to 0/5
    await presenter.locator('#btn-anim').click();
    await deck.waitForFunction(() => window.__AMIDST_PLAYER__.getState().anim === false);
    const expAnimOff = expectedS05Visibility(5);
    assert.deepEqual(await readDeckS05Visibility(deck), expAnimOff);
    await waitForPreviewS05Visibility(presenter, expAnimOff);
    await presenter.locator('#btn-anim').click();
    await assertS05StepSynced(deck, presenter, 0);
    console.log('PASS [P2] v13 S05 single-card focus (1..4), overview (5), reverse (5..0) and anim toggle synced in preview without reload');

    // 6. P2 (v13): Quick Jump '/' to S05 starts at 0/5 (matching direct #S05 open), not 5/5
    await deck.bringToFront();
    await deck.evaluate(() => window.__AMIDST_PLAYER__.go(0, 0));
    await deck.locator('section.cur#S01').waitFor();
    await deck.keyboard.press('/');
    await deck.locator('#ap-jump-backdrop.open').waitFor();
    await deck.locator('#ap-jump-input').fill('S05');
    await deck.keyboard.press('Enter');
    await assertS05StepSynced(deck, presenter, 0);

    // Console slide grid jump to S05 also starts at 0/5
    await presenter.locator('#btn-next').click();
    await assertS05StepSynced(deck, presenter, 1);
    await presenter.locator('.thumb-btn[data-idlow="s01"]').click();
    await deck.locator('section.cur#S01').waitFor();
    await presenter.locator('.thumb-btn[data-idlow="s05"]').click();
    await assertS05StepSynced(deck, presenter, 0);
    console.log('PASS [P2] Quick Jump "/" and Console grid jump land on S05 at 0/5 (matching direct #S05)');

    await ctx.close();
    assert.deepEqual(errors, [], `Unexpected pageerror(s): ${JSON.stringify(errors)}`);
    assert.deepEqual(network, [], `Unexpected external network request(s): ${JSON.stringify(network)}`);
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testHttpDualChannelSuite(browser) {
  const errors = [];
  const unexpectedNetwork = [];
  const ORIGIN = 'http://presenter-test.local';
  const deckHtml = buildSyntheticDeckHtml({
    bridgeCssHref: '/presenter_console/presenter-bridge.css',
    bridgeJsHref: '/presenter_console/presenter-bridge.js',
  });
  const staticFiles = {
    '/presenter_console/presenter.html': { type: 'text/html; charset=utf-8', file: 'presenter.html' },
    '/presenter_console/presenter.css': { type: 'text/css; charset=utf-8', file: 'presenter.css' },
    '/presenter_console/presenter.js': { type: 'application/javascript; charset=utf-8', file: 'presenter.js' },
    '/presenter_console/presenter-bridge.js': { type: 'application/javascript; charset=utf-8', file: 'presenter-bridge.js' },
    '/presenter_console/presenter-bridge.css': { type: 'text/css; charset=utf-8', file: 'presenter-bridge.css' },
  };

  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  await attachInstrumentation(ctx);
  ctx.on('page', page => page.on('pageerror', err => errors.push(err.message)));

  await ctx.route('**/*', async (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== ORIGIN) {
      unexpectedNetwork.push(url.href);
      await route.abort();
      return;
    }
    if (url.pathname === '/deck/index.html') {
      await route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: deckHtml });
      return;
    }
    if (url.pathname === '/deck/bystander.html') {
      await route.fulfill({ status: 200, contentType: 'text/html; charset=utf-8', body: '<!doctype html><html><body>bystander</body></html>' });
      return;
    }
    const entry = staticFiles[url.pathname];
    if (entry) {
      const body = fs.readFileSync(path.join(MODULE_DIR, entry.file), 'utf8');
      await route.fulfill({ status: 200, contentType: entry.type, body });
      return;
    }
    await route.fulfill({ status: 404, contentType: 'text/plain', body: 'not found' });
  });

  const deck = await ctx.newPage();
  await deck.goto(ORIGIN + '/deck/index.html#S05');
  await deck.locator('section.cur#S05').waitFor();

  const popupPromise = ctx.waitForEvent('page');
  await deck.keyboard.press('Shift+P');
  const presenter = await popupPromise;
  await presenter.waitForFunction(() => document.getElementById('conn')?.textContent.includes('已同步'));
  await assertS05StepSynced(deck, presenter, 0);

  // Confirm both postMessage (opener) and BroadcastChannel are available simultaneously
  const channels = await presenter.evaluate(() => ({
    protocol: location.protocol,
    hasOpener: Boolean(window.opener && !window.opener.closed),
    hasBroadcastChannel: typeof BroadcastChannel === 'function',
  }));
  assert.deepEqual(channels, { protocol: 'http:', hasOpener: true, hasBroadcastChannel: true });

  // Unpaired same-origin tab posting over BroadcastChannel must be ignored by both Bridge and Console
  const bystander = await ctx.newPage();
  await bystander.goto(ORIGIN + '/deck/bystander.html');
  await bystander.evaluate(() => {
    const ch = new BroadcastChannel('amidst-slides-sync');
    ch.postMessage({ __amidst: true, type: 'cmd', cmd: 'next' });
    ch.postMessage({ __amidst: true, sessionId: 'forged-session', type: 'cmd', cmd: 'next' });
    ch.postMessage({ __amidst: true, type: 'state', state: { idx: 0, id: 'S01', step: 0, stepMax: 0, anim: true } });
    ch.close();
  });
  await presenter.waitForTimeout(200);
  await assertS05StepSynced(deck, presenter, 0);
  await bystander.close();

  // Single click on "下一步" must advance from 0/5 to 1/5 (NOT 2/5)
  await presenter.locator('#btn-next').click();
  await presenter.waitForTimeout(250);
  await assertS05StepSynced(deck, presenter, 1);

  // Second click advances from 1/5 to 2/5
  await presenter.locator('#btn-next').click();
  await presenter.waitForTimeout(250);
  await assertS05StepSynced(deck, presenter, 2);

  // Single click on "上一步" goes back from 2/5 to 1/5
  await presenter.locator('#btn-prev').click();
  await presenter.waitForTimeout(250);
  await assertS05StepSynced(deck, presenter, 1);

  // Explicit msgId deduplication: retry once and inject a distinct command on the obsolete broadcast channel
  await presenter.evaluate(() => {
    const m = location.hash.match(/ap-session=([^&]+)/);
    const sid = m ? decodeURIComponent(m[1]) : '';
    const msg = { __amidst: true, sessionId: sid, msgId: 'dedup-test-1', type: 'cmd', cmd: 'next' };
    window.opener.postMessage(msg, location.origin);
    window.opener.postMessage(msg, location.origin);
    const ch = new BroadcastChannel('amidst-slides-sync');
    ch.postMessage({ ...msg, msgId: 'foreign-channel' });
    ch.close();
  });
  await presenter.waitForTimeout(250);
  await assertS05StepSynced(deck, presenter, 2);

  await ctx.close();
  assert.deepEqual(errors, [], `Unexpected HTTP pageerror(s): ${JSON.stringify(errors)}`);
  assert.deepEqual(unexpectedNetwork, [], `Unexpected external HTTP request(s): ${JSON.stringify(unexpectedNetwork)}`);
  console.log('PASS [P2] HTTP dual-window + BroadcastChannel advances exactly 1 step per click and isolates unpaired tabs');
}

async function main() {
  const browser = await chromium.launch(launchOptions());
  try {
    await testFileProtocolSuite(browser);
    await testHttpDualChannelSuite(browser);
    console.log('ALL PRESENTER CONSOLE REGRESSION CHECKS PASSED');
  } finally {
    await browser.close();
  }
}

main().catch(err => {
  console.error(err);
  process.exitCode = 1;
});
