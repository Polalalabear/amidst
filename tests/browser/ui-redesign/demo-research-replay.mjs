import assert from 'node:assert/strict';
import {mkdir, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [base, out] = process.argv.slice(2);
assert(base && out, 'usage: node demo-research-replay.mjs BASE_URL OUT');
const origin = new URL(base).origin;
assert.equal(new URL(origin).hostname, '127.0.0.1');
assert(!['8785', '8791', '8795', '8796'].includes(new URL(origin).port));
const playwright = process.env.PLAYWRIGHT_CORE_MODULE;
assert(playwright, 'PLAYWRIGHT_CORE_MODULE required');
const {chromium} = await import(pathToFileURL(resolve(playwright)));
const browser = await chromium.launch({headless: true, executablePath: process.env.CHROME_BIN
  ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', args: ['--disable-background-networking']});
const checks = [];
const record = (name, result) => { assert.ok(result, name); checks.push(name); };
const errors = [];
await mkdir(out, {recursive: true});
try {
  const page = await browser.newPage({viewport: {width: 1440, height: 1050}});
  await page.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
  page.on('pageerror', error => errors.push(String(error)));
  const boot = await (await page.request.get(`${origin}/api/q_bootstrap`)).json();
  record('existing Baseline remains the product default', boot.default_switch_mode === 'RULE_ONLY');
  record('A4-1-8CAM and B4-1-8CAM remain accessible', ['A4-1-8CAM', 'B4-1-8CAM'].every(
    label => boot.runs.some(run => run.title.startsWith(`${label} ·`))));
  record('measured OpenAI artifacts are present', boot.research_replay.openai === 'READY');
  const run = 'r004-4actor-natural-walk-eightcam-20261114-b4-1';
  await page.goto(`${origin}/workbench-v2/?run=${run}&screen=case1`);
  await page.locator('a[href="research-replay.html"]:visible').click();
  await page.locator('#time[data-tick="0"]').waitFor();
  record('research mode displays the same frozen source clock',
    (await page.locator('#scope').textContent()).includes('live-E6-S03-5hz-v1'));
  record('low-latency measured replay is explicitly labeled',
    (await page.locator('#comparison .timing').textContent()).includes('量測到達時序／離線閉迴路重播'));
  await page.locator('#variant').selectOption('n3-l');
  await page.getByRole('heading', {name: 'N3-L', exact: true}).waitFor();
  const events = page.locator('#events button');
  const event = events.filter({hasText: 'N3-L'}).last();
  const tick = await event.getAttribute('data-event-tick');
  await event.click();
  await page.locator(`#time[data-tick="${tick}"]`).waitFor();
  record('evidence jump joins both lanes to the same tick',
    await page.locator(`#baseline[data-tick="${tick}"],#comparison[data-tick="${tick}"]`).count() === 2);
  record('evidence exposes pinned source and frame digests',
    (await page.locator('#receipt').textContent()).includes(boot.research_replay.rgb_index_sha256));
  for (const [tick, camera] of [[72, 'CAM_R101_IN'], [115, 'CAM_W2']]) {
    const button = page.locator(`#events button[data-arm="b1"][data-event-tick="${tick}"]`);
    record(`Baseline frame ${tick} journals same-camera box loss`, (await button.textContent()).includes(`${camera} · 無追蹤框`));
    await button.click();
    await page.locator(`#baseline[data-tick="${tick}"] img`).waitFor({state: 'visible'});
    record(`Baseline frame ${tick} plays source RGB without drawing a box`,
      !(await page.locator('#baseline .box').isVisible()) && (await page.locator('#baseline .camera').textContent()) === camera);
  }
  await page.locator('#tick').evaluate(input => {
    input.value = '5';
    input.dispatchEvent(new Event('input', {bubbles: true}));
  });
  await page.locator('#time[data-tick="5"]').waitFor();
  await page.locator('#baseline img').waitFor({state: 'visible'});
  await page.waitForFunction(() => document.querySelector('#baseline img').naturalWidth === 320);
  record('frozen capture paints at the declared resolution', await page.locator('#baseline img').evaluate(img => img.naturalHeight === 180));
  record('visible source frame digest accompanies its overlay', (await page.locator('#receipt').textContent()).includes('來源畫面 SHA-256'));
  await page.screenshot({path: resolve(out, 'comparison.png'), animations: 'disabled'});
  await page.getByRole('link', {name: '返回工作台 Baseline'}).click();
  await page.locator('#ui-nl-open').waitFor({state: 'visible'});
  record('return keeps B4-1-8CAM in the established workbench', new URL(page.url()).searchParams.get('run') === run);
  record('no browser page errors', errors.length === 0);
} finally {
  await writeFile(resolve(out, 'checks.json'), JSON.stringify({checks, errors}, null, 2) + '\n');
  await browser.close();
}
console.log(`${checks.length} headless research replay checks passed`);
