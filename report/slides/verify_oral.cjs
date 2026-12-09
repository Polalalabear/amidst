const assert = require('node:assert/strict');

const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require(process.env.AMIDST_PLAYWRIGHT || 'playwright');

async function verify(entry) {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const ctx = await browser.newContext({ offline: true, viewport: { width: 1600, height: 900 } });
    const errors = [], network = [];
    ctx.on('page', page => page.on('pageerror', error => errors.push(error.message)));
    ctx.on('request', request => { if (/^https?:/.test(request.url())) network.push(request.url()); });
    const deck = await ctx.newPage();
    const url = pathToFileURL(path.resolve(entry)).href;
    const waitFor = id => deck.locator(`section.cur#${id}`).waitFor();

    await deck.goto(url + '#search');
    await waitFor('S05');
    assert((await deck.title()).includes('v19'));
    const ids = await deck.locator('section.am-page').evaluateAll(nodes => nodes.map(node => node.id));
    assert.equal(ids.length, 59);
    assert.equal(ids.filter(id => /^S\d+$/.test(id)).length, 21);
    assert.equal(await deck.locator('#S05 .v8-title').textContent(), '預期操作');
    assert.equal(await deck.locator('#S05 .v19-op-list li').count(), 3);
    assert.equal(await deck.locator('#S07 .v19-agent h2').allTextContents().then(t => t.join('|')), 'OpenAI terra 6.1|Qwen2.5-VL|Laya');

    assert.equal(await deck.locator('#S01 .v8-kicker').count(), 0);
    assert.equal(await deck.locator('#S01 .v18-credit').textContent(), '姓名：鄭宇宸、陳施吟指導教授：蔡明翰');
    assert(await deck.evaluate(() => window.AMIDST_PRIVATE_NOTES === undefined && window.AMIDST_QA_LINKS === undefined));

    const openPresenter = ctx.waitForEvent('page');
    await deck.keyboard.press('Shift+P');
    const presenter = await openPresenter;
    await presenter.waitForFunction(() => document.querySelector('#conn')?.textContent.includes('已同步'));
    const waitForCue = id => presenter.waitForFunction(id => {
      const rows = window.AMIDST_CODE_GLOSS[id];
      const panel = document.getElementById('code-gloss');
      return document.getElementById('cur-label')?.textContent.startsWith('當前頁：' + id + ' —')
        && document.getElementById('notes-area').value === ''
        && panel.hidden === !rows.length
        && panel.querySelectorAll('#code-gloss-entries strong').length === rows.length
        && rows.every(([term, definition]) => panel.textContent.includes(term + '＝' + definition));
    }, id);
    await waitForCue('S05');
    assert(await presenter.evaluate(() => Object.values(window.AMIDST_PRIVATE_NOTES).every(v => v === '')
      && Object.keys(window.AMIDST_QA_LINKS).length === 0
      && window.AMIDST_CODE_GLOSS.S04.some(([term, , aliases = []]) => term === '模擬即時重播' && aliases.includes('AO-L'))));
    await deck.bringToFront();
    await deck.keyboard.press('End');
    await waitFor('S21');
    assert.deepEqual(await deck.locator('#S21 .v19-thanks figcaption').allTextContents(), ['Claude', 'Antigravity', 'Codex']);
    await deck.evaluate(() => window.__AMIDST_PLAYER__.go([...document.querySelectorAll('section.am-page')].findIndex(p => p.id === 'S20'), 0, false));
    await waitFor('S20');
    const qa = deck.locator('#S20');
    const thankYou = qa.locator('.v18-qa-thanks');
    const projectTitle = qa.locator('.v18-qa-title');
    const qaLink = qa.locator('.v18-qa-prompt');
    const checkQaStep = async (step, visible) => {
      assert.equal(await qa.getAttribute('data-active-step'), String(step));
      assert.deepEqual(await Promise.all([thankYou, projectTitle, qaLink].map(node => node.isVisible())), visible);
      await presenter.getByText(`步驟 ${step}/2`, { exact: true }).waitFor();
      if (step === 0) {
        await deck.waitForTimeout(1400); // let the thanks fade-in finish
        const center = await thankYou.evaluate(element => {
          const bounds = element.getBoundingClientRect();
          const page = element.closest('section').getBoundingClientRect();
          return {
            x: (bounds.left + bounds.width / 2 - page.left) / page.width,
            y: (bounds.top + bounds.height / 2 - page.top) / page.height
          };
        });
        assert(Math.abs(center.x - 0.5) < 0.02 && Math.abs(center.y - 0.5) < 0.02,
          `Thanks must stay centered: ${JSON.stringify(center)}`);
      }
    };
    await checkQaStep(0, [true, false, false]);
    await deck.keyboard.press('ArrowRight');
    await checkQaStep(1, [false, true, false]);
    assert.match(await projectTitle.textContent(), /^A3\s+Agent AI 驅動之智慧監控數位孿生系統$/);
    await deck.keyboard.press('ArrowRight');
    await checkQaStep(2, [false, true, true]);
    await deck.keyboard.press('ArrowLeft');
    await checkQaStep(1, [false, true, false]);
    await deck.keyboard.press('ArrowLeft');
    await checkQaStep(0, [true, false, false]);
    await deck.keyboard.press('ArrowLeft');
    await waitFor('S19');
    await deck.keyboard.press('ArrowRight');
    await waitFor('S20');
    await checkQaStep(0, [true, false, false]);
    await deck.keyboard.press('ArrowRight');
    await deck.keyboard.press('ArrowRight');
    await qaLink.click();
    await waitFor('AIDX');
    await deck.locator('#AIDX a[data-final-step]').click();
    await waitFor('S20');
    await checkQaStep(2, [false, true, true]);

    const stillDeck = await ctx.newPage();
    await stillDeck.goto(url + '?static=1#S20');
    await stillDeck.locator('#S20.cur .v18-qa-prompt').waitFor();
    assert.equal(await stillDeck.locator('#S20 .v18-qa-thanks').isVisible(), false);
    await stillDeck.close();
    await deck.bringToFront();
    await deck.keyboard.press('z');
    await waitFor('S19');
    assert.equal(await deck.locator('#S19 .v8-kicker').textContent(), '結語');
    assert.deepEqual(await deck.locator('#S19 .v18-qr-pair a').evaluateAll(nodes => nodes.map(node => node.href)),
      ['https://github.com/Polalalabear/amidst', 'https://www.youtube.com/watch?v=kJ0ukmeo0-E']);
    await deck.evaluate(() => location.hash = '#demo');
    await waitFor('S17');
    await deck.keyboard.press('v');
    await deck.waitForFunction(() => document.querySelector('#S17 video').currentTime > 0.2);
    const film = deck.locator('#S17 video');
    assert(Math.abs(await film.evaluate(video => video.duration) - 44.333) < 0.02);
    await deck.keyboard.press('s');
    await deck.locator('#S17 .v10-video.fallback').waitFor();
    assert.equal(await deck.locator('#S17 .v10-stills img').count(), 6);
    await deck.keyboard.press('s');
    assert.equal(await deck.locator('#S17 .v10-video.fallback').count(), 0);
    await presenter.getByRole('button', { name: '返回結語' }).click();
    await waitFor('S19');
    assert.equal(await presenter.locator('#clock-remain').textContent(), '00:00');
    await presenter.locator('#t-toggle').click();
    await presenter.waitForFunction(() => document.getElementById('clock-remain').textContent === '00:01');
    await presenter.locator('#t-reset').click();
    assert.equal(await presenter.locator('#clock-remain').textContent(), '00:00');
    const search = presenter.locator('#filter');
    await search.fill('re-id');
    assert(await presenter.getByRole('button', { name: /^A15\b/ }).first().isVisible());
    await search.fill('tau');
    assert.equal(await presenter.locator('.presenter-defs .def-card.exact .def-term').first().textContent(), 'τ');
    await search.fill('p_j');
    assert.equal(await presenter.locator('.presenter-defs .def-term').first().textContent(), 'pⱼ');
    await search.fill('數位孿生');
    assert.equal(await presenter.locator('.presenter-defs .def-term').first().textContent(), 'DT');
    await search.fill('要完全沒有的搜尋字串9876');
    await presenter.getByText('沒有符合的投影片。').waitFor();
    await search.fill('');

    for (const [width, height] of [[1600, 900], [1280, 1024], [2560, 1080]]) {
      await deck.setViewportSize({ width, height });
      for (const [idx, id] of ids.entries()) {
        await deck.evaluate(idx => window.__AMIDST_PLAYER__.go(idx, 'max', false), idx);
        await waitFor(id);
        const result = await deck.locator('section.cur').evaluate(section => {
          const slide = section.getBoundingClientRect();
          const footer = section.querySelector('.am-foot').getBoundingClientRect();
          const bottom = footer.height ? footer.top + 10 : slide.bottom;
          const parts = [...section.querySelectorAll('.v8-title,.v18-opening,.v18-sum,.v18-future,.v18-conclusion,.v18-qa,.v8-body img,.v12-table,.v8-body svg text')];
          return parts.filter(node => {
            const rect = node.getBoundingClientRect();
            return rect.width > 0 && rect.height > 0 && (rect.left < slide.left - 3 || rect.right > slide.right + 3 || rect.bottom > bottom + 3);
          }).map(node => (node.textContent || node.getAttribute('alt') || '').slice(0, 55));
        });
        assert.deepEqual(result, [], `${id} in ${width}×${height}`);
        await deck.waitForFunction(() => Array.from(document.querySelectorAll('section.cur img')).every(image => image.complete && image.naturalWidth > 0));
        if (width === 1600) await waitForCue(id);
      }
      console.log(`PASS 59 pages fit ${width}×${height}.`);
    }
    assert.deepEqual(errors, []);
    assert.deepEqual(network, []);
    console.log('PASS 59 empty public notes and per-page glossary, ReID search, thanks page, three Q&A states and appendix return, S17 DEMO and six stills, no external requests or JS errors.');
  } finally { await browser.close(); }
}

verify(process.argv[2] || path.join(__dirname, 'oral/index.html')).catch(error => { console.error(error); process.exitCode = 1; });
