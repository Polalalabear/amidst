// A4's uncoloured rule track changes lock status while the camera should stay put.
// Usage: node a4-track-layout.mjs BASE_URL OUT (with demo_gate_playwright.mjs).
import assert from 'node:assert/strict';
import {mkdir, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [base, output] = process.argv.slice(2);
assert(base && output, 'usage: node a4-track-layout.mjs BASE_URL OUT');
const origin = new URL(base).origin;
assert.equal(new URL(origin).hostname, '127.0.0.1');
assert(!['8785', '8791', '8795', '8796', '54808', '56070'].includes(new URL(origin).port));
assert(process.env.PLAYWRIGHT_CORE_MODULE, 'PLAYWRIGHT_CORE_MODULE required');
const {chromium} = await import(pathToFileURL(resolve(process.env.PLAYWRIGHT_CORE_MODULE)));
const browser = await chromium.launch({headless: true, executablePath: process.env.CHROME_BIN
  ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', args: ['--disable-background-networking']});
const run = 'r004-4actor-natural-walk-eightcam-20261114-a4-1';
const alternateRun = 'r004-4actor-natural-walk-eightcam-20261114-b4-1';
const widths = (process.env.A4_LAYOUT_WIDTHS ?? '1280,1440').split(',').map(Number);
assert(widths.every(width => Number.isSafeInteger(width) && width > 0), 'invalid viewport width');
const receipt = {run, checks: [], viewports: [], browserErrors: []};
const check = (label, ok) => receipt.checks.push({label, passed: Boolean(ok)});
await mkdir(output, {recursive: true});

async function measure(width) {
  const page = await browser.newPage({viewport: {width, height: 900}});
  page.on('pageerror', error => receipt.browserErrors.push(String(error)));
  try {
    await page.goto(`${origin}/workbench-v2/?run=${run}&screen=case2`);
    await page.evaluate(() => document.fonts.ready);
    const form = page.locator('#ui-q-track');
    await form.locator('[data-role=classes] [data-value=person]').click();
    await form.locator('#ui-track-start').fill('14:00:00');
    await form.locator('#ui-track-end').fill('14:00:50');
    assert.equal(await form.locator('#ui-track-mode').getAttribute('aria-checked'), 'false');
    const tracked = page.waitForResponse(r => new URL(r.url()).pathname === '/api/q_core_track'
      && r.request().method() === 'POST');
    await form.locator('#ui-track-submit').click();
    const response = await tracked;
    const request = response.request().postDataJSON();
    const track = await response.json();
    assert.ok(response.ok(), JSON.stringify(track));
    assert.equal(request.feature.class_label, 'person');
    assert.equal(request.feature.color_label ?? null, null);
    assert.equal(track.resolved_scope.run_id, run);
    assert.deepEqual(track.resolved_time.source_range_us, [0, 50_000_000]);
    const research = page.locator('.ui-top-right > a[href="research-replay.html"]');
    const hasResearch = await research.count() === 1;
    const expectedResearch = process.env.A4_LAYOUT_EXPECT_RESEARCH;
    if (expectedResearch !== undefined) {
      assert(['0', '1'].includes(expectedResearch), 'invalid research mode');
      assert.equal(hasResearch, expectedResearch === '1', 'unexpected research toolbar link');
    }
    const sourceSelect = page.getByRole('combobox', {name: '資料來源', exact: true});
    const stage = page.locator('.ui-stagebox');
    await stage.waitFor();
    const scrub = page.locator('#ui-scrub');
    const seek = async at => {
      await scrub.evaluate((input, value) => {
        input.value = String(value);
        input.dispatchEvent(new Event('input', {bubbles: true}));
      }, at);
      assert.equal(Number(await scrub.inputValue()), at);
    };
    const geometry = at => page.evaluate(at => {
      const title = document.querySelector('.ui-track-title');
      const head = document.querySelector('.ui-track-head').getBoundingClientRect();
      const stage = document.querySelector('.ui-stagebox').getBoundingClientRect();
      const source = document.querySelector('#ui-run-select');
      const {left, right, top, bottom, width} = source.getBoundingClientRect();
      const sourceHit = document.elementFromPoint((left + right) / 2, (top + bottom) / 2) === source;
      const toolbar = document.querySelector('.ui-top');
      const visibleControls = [...toolbar.querySelectorAll('.ui-top-right > *')].filter(el => el.getClientRects().length);
      const controlsInView = visibleControls.every(el => {
        const rect = el.getBoundingClientRect();
        return rect.left >= -0.5 && rect.right <= window.innerWidth + 0.5;
      });
      const range = document.createRange();
      range.selectNodeContents(title);
      return {at, kind: title.dataset.kind, text: title.textContent, titleLines: range.getClientRects().length,
        headHeight: head.height, stageTop: stage.top, stageHeight: stage.height,
        toolbarHeight: toolbar.getBoundingClientRect().height, controlsInView,
        source: {width, hit: sourceHit, value: source.value}};
    }, at);
    // The research toolbar must fit while search progress is shown, even if the track has already loaded.
    // Pause and sample the same source tick before and after progress goes away.
    const progressSamples = [];
    if (hasResearch) {
      const tick = 400_000;
      const progress = page.locator('#ui-prog-chip');
      await seek(tick);
      assert.ok(await progress.isVisible(), 'expected progress to be visible for the initial research layout');
      progressSamples.push(await geometry(tick));
      await progress.waitFor({state: 'hidden'});
      assert.equal(Number(await scrub.inputValue()), tick);
      progressSamples.push(await geometry(tick));
    }
    const samples = [];
    for (let at = 0; at <= 8_000_000; at += 200_000) {
      await seek(at);
      samples.push(await geometry(at));
    }
    const isAmbiguous = sample => /尚未鎖定 · \d+ 條候選軌跡|畫面中有 \d+ 人，尚未鎖定/.test(sample.text);
    const ambiguous = samples.find(isAmbiguous);
    const other = samples.find(sample => !isAmbiguous(sample));
    assert.ok(ambiguous && other, 'A4 recording must exercise ambiguous and alternate titles');
    for (const [label, sample] of [['ambiguous', ambiguous], ['alternate', other]]) {
      await seek(sample.at);
      await page.waitForFunction(() => {
        const image = document.querySelector('.ui-stagebox img');
        return image && !image.hidden && image.complete && image.naturalWidth > 0;
      });
      await page.screenshot({path: resolve(output, `a4-${width}-${label}.png`), animations: 'disabled'});
    }

    const spreads = Object.fromEntries(['headHeight', 'stageTop', 'stageHeight'].map(key => {
      const values = samples.map(sample => sample[key]);
      return [key, Math.max(...values) - Math.min(...values)];
    }));
    if (hasResearch) {
      const [active, settled] = progressSamples;
      spreads.researchToolbarHeight = Math.abs(active.toolbarHeight - settled.toolbarHeight);
      spreads.researchStageTop = Math.abs(active.stageTop - settled.stageTop);
    }
    receipt.viewports.push({width, trackSha256: track.output_sha256, samples, spreads, progressSamples});
    if (hasResearch) {
      check(width + 'px source and toolbar controls stay usable while progress changes', progressSamples.every(
        sample => sample.controlsInView && sample.source.hit && sample.source.value === run
          && sample.source.width >= 104,
      ));
    }
    check(`${width}px heading and camera remain stable across all 41 A4 ticks`, Object.values(spreads).every(value => value <= 0.5));
    check(`${width}px heading remains on a single line`, samples.every(sample => sample.titleLines === 1));

    await seek(ambiguous.at);
    const help = page.getByRole('img', {name: /自動鎖定說明/});
    const visible = await help.isVisible();
    if (visible) await help.focus();
    const tooltip = page.getByRole('tooltip').filter({hasText: '可在多畫面點人物框指定'});
    check(`${width}px keyboard can reveal pending guidance`, visible && await tooltip.isVisible());
    await seek(other.at);
    check(`${width}px guidance hides outside the ambiguous state`, !(await help.isVisible()));
    if (hasResearch && width === 1280) {
      await sourceSelect.focus();
      assert(await sourceSelect.evaluate(el => el === document.activeElement), 'source selector must accept focus');
      assert(await sourceSelect.locator('option').evaluateAll(options =>
        options.length > 1 && options.every(option => option.textContent.trim())), 'source choices must have labels');
      await Promise.all([
        page.waitForURL(url => url.searchParams.get('run') === alternateRun
          && url.searchParams.get('screen') === 'case2', {waitUntil: 'domcontentloaded'}),
        sourceSelect.selectOption(alternateRun),
      ]);
      await page.waitForFunction(runId => document.querySelector('#ui-run-select')?.value === runId, alternateRun);
      check('1280px choosing another source preserves the track screen',
        await sourceSelect.inputValue() === alternateRun);
    }
  } finally {
    await page.close();
  }
}

try {
  for (const width of widths) await measure(width);
  check('no browser page errors', receipt.browserErrors.length === 0);
} finally {
  await writeFile(resolve(output, 'layout.json'), JSON.stringify(receipt, null, 2) + '\n');
  await browser.close();
}
assert.deepEqual(receipt.checks.filter(check => !check.passed).map(check => check.label), []);
console.log(`${receipt.checks.length} headless A4 layout checks passed`);
