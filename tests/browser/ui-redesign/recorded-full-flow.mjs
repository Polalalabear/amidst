// Headless rerun of query → search → track → camera switch → review on every recorded scene (#735, #819–#821).
// Rules parser only; no model call. Usage: node recorded-full-flow.mjs BASE_URL OUT
import assert from 'node:assert/strict';
import {mkdir, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [base, output] = process.argv.slice(2);
assert(base && output, 'usage: node recorded-full-flow.mjs BASE_URL OUT');
const playwright = process.env.PLAYWRIGHT_CORE_MODULE
  ? pathToFileURL(resolve(process.env.PLAYWRIGHT_CORE_MODULE)) : new URL('../core-preview/node_modules/playwright-core/index.mjs', import.meta.url);
const {chromium} = await import(playwright);
await mkdir(output, {recursive: true});
const browser = await chromium.launch({headless: true,
  executablePath: process.env.CHROME_BIN ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});
const receipt = {checks: [], scenes: {}, errors: []};
const check = (id, ok, evidence) => { receipt.checks.push({id, passed: Boolean(ok), evidence}); assert.ok(ok, id + ' ' + JSON.stringify(evidence ?? '')); };
const SCENES = [
  {run: 'B-05', range: '13:00:00～13:00:08', start: 0},
  {run: 'A4-1', range: '14:00:10～14:00:40', start: 10e6},
  {run: 'B4-1', range: '14:10:05～14:10:35', start: 5e6},
  {run: 'A4-1-8CAM', range: '14:00:15～14:00:35', start: 15e6},
  {run: 'B4-1-8CAM', range: '14:10:25～14:10:40', start: 25e6},
];
const responseFor = (page, endpoint) => page.waitForResponse(r => new URL(r.url()).pathname === '/api/' + endpoint && r.request().method() === 'POST');
async function open(run, screen) {
  const page = await browser.newPage({viewport: {width: 1440, height: 1050}});
  page.setDefaultTimeout(20000);
  page.on('pageerror', error => receipt.errors.push({run, message: String(error)}));
  page.on('response', r => { const p = new URL(r.url()).pathname; if (p.startsWith('/api/') && r.status() >= 400 && p !== '/api/nl_query_parse') receipt.errors.push({run, path: p, status: r.status()}); });
  await page.goto(`${base}?run=${run}&screen=${screen}`);
  await page.locator('#ui-nl-open').waitFor({state: 'visible'});
  await page.waitForFunction(()=>Boolean(document.querySelector('#ui-run-select')?.value));
  return page;
}
async function spotlight(page, sentence, endpoint) {
  await page.locator('#ui-nl-open').click();
  await page.locator('#nl-spot-input').fill(sentence);
  const wait = endpoint ? responseFor(page, endpoint) : null;
  await page.locator('#nl-spot-input').press('Enter');
  return wait;
}
async function seek(page, time) {
  await page.locator('#ui-scrub').evaluate((input, value) => { input.value = String(value); input.dispatchEvent(new Event('input', {bubbles: true})); }, time);
}
const search_count = hits => JSON.parse(hits).length;
const pause = async page => { if ((await page.locator('#ui-play').textContent()).includes('❚')) await page.locator('#ui-play').click(); };
const shot = (page, name) => page.screenshot({path: resolve(output, name + '.png'), animations: 'disabled'});

async function flow(scene, pass) {
  const page = await open(scene.run, 'case1');
  const tag = `${scene.run}-${pass}`;
  // 1 query → 2 search
  const searchResponse = await spotlight(page, `${scene.range} 找人`, 'q_core_search');
  const search = await searchResponse.json();
  check(`${tag} 查詢→查找 200 且有結果`, searchResponse.ok() && search.hits.length > 0, {hits: search.hits.length, range: search.resolved_time?.source_range_us});
  check(`${tag} 查找使用句子的時段`, search.resolved_time.source_range_us[0] === scene.start, search.resolved_time.source_range_us);
  await page.locator('#ui-v1[data-screen=case3]').waitFor();
  await page.getByRole('tab', {name: '查找', exact: true}).click();
  const card = page.locator('#ui-case1 .ui-shot').first();
  await card.locator('img').waitFor({state: 'visible'});
  await shot(page, `${tag}-1-search`);
  // 3 track from the first result
  const trackWait = responseFor(page, 'q_core_track');
  await card.locator('img').click();
  const trackResponse = await trackWait;
  const track = await trackResponse.json();
  check(`${tag} 查找→追蹤 200 且身分 UNCONFIRMED`, trackResponse.ok() && track.identity_verdict === 'UNCONFIRMED' && track.manual_seed?.applied === true,
    {status: trackResponse.status(), seed: track.manual_seed});
  await page.locator('#ui-scrub').waitFor();
  await pause(page);
  check(`${tag} 追蹤停在選取的來源幀`, Number(await page.locator('#ui-scrub').inputValue()) === track.manual_seed.at_us);
  await shot(page, `${tag}-2-track`);
  // 4 camera switch (if the rule switched in this window)
  const on = track.single_view.filter(s => s.kind === 'ON_CAMERA');
  const switched = on.find(s => s.camera_id !== on[0]?.camera_id);
  if (switched) {
    await seek(page, switched.range_us[0]);
    await page.waitForTimeout(400);
    check(`${tag} 換鏡後標題為已鎖定`, /已鎖定/.test(await page.locator('.ui-track-title').textContent()), switched);
    await shot(page, `${tag}-3-switch`);
  }
  // 5 review evidence
  await page.getByRole('button', {name: '回看證據', exact: true}).click();
  await page.locator('#ui-review-panel').waitFor({state: 'visible'});
  await seek(page, track.resolved_time.source_range_us[1] - 1);
  await page.waitForTimeout(300);
  const rows = page.locator('#ui-review-panel details');
  check(`${tag} 回看列出決策`, await rows.count() > 0, await rows.count());
  await rows.first().locator('summary').click();
  await rows.first().getByRole('button', {name: '跳至來源時間'}).click();
  await shot(page, `${tag}-4-review`);
  await page.getByRole('button', {name: '關閉證據', exact: true}).click();
  // Spotlight starts playback at the first observed lock in the requested window.
  const autoWait = await spotlight(page, `${scene.range} 追蹤人物`, 'q_core_track');
  const auto = await autoWait.json();
  check(`${tag} 自動追蹤 200`, autoWait.ok(), {status: autoWait.status(), error: auto.error_code});
  await page.waitForTimeout(500);
  await pause(page);
  const startAt = Number(await page.locator('#ui-scrub').inputValue());
  const firstLock = auto.single_view.find(s => s.kind === 'ON_CAMERA')?.range_us[0];
  check(`${tag} 播放從窗內首次觀測起播`, Number.isInteger(firstLock) && startAt >= firstLock &&
    startAt - firstLock < 1.5e6, {startAt, firstLock});
  await shot(page, `${tag}-5-auto-start`);
  await page.close();
  return {search: JSON.stringify(search.hits), track: track.output_sha256, auto: auto.output_sha256, cameras: [...new Set(on.map(s => s.camera_id))],
    switched: Boolean(switched), firstLockUs: on[0]?.range_us[0] ?? null};
}

try {
  for (const scene of SCENES) {
    const first = await flow(scene, 'run1');
    const second = await flow(scene, 'run2');
    check(`${scene.run} 整條重跑結果相同`, first.search === second.search && first.track === second.track && first.auto === second.auto, {first, second});
    receipt.scenes[scene.run] = {...first, search: `${search_count(first.search)} hits`};
  }
  // #820: complex-event tracking keeps only person on top
  for (const run of ['A4-1-8CAM', 'B4-1-8CAM']) {
    const page = await open(run, 'case2');
    const feature = page.locator('#ui-q-track [data-role=classes]');
    await feature.getByRole('button', {name: /其他類別/}).waitFor({state: 'visible'});
    check(`${run} 追蹤特徵頂層只有人物`, await feature.locator('button[data-value]:visible').count() === 1 && await feature.locator('[data-value=person]').isVisible());
    await shot(page, `${run}-features`);
    await page.close();
  }
  // #821: time formats and out-of-range notices
  for (const [run, sentence, expect] of [
    ['B-05', '13:00:00~13:00:10 找人', /13:00:08/],
    ['B-05', '下午一點 找人', null],
    ['A4-1', '下午一點 找人', /超出.*14:00:00/],
  ]) {
    const page = await open(run, 'case1');
    const parsed = page.waitForResponse(r => r.url().endsWith('/api/nl_query_parse'));
    await page.locator('#ui-nl-open').click();
    await page.locator('#nl-spot-input').fill(sentence);
    const doc = await (await parsed).json();
    await page.waitForTimeout(400);
    const status = await page.locator('#nl-spot-status').textContent();
    if (expect) check(`${run} 「${sentence}」通知超出範圍`, expect.test(status), status);
    else check(`${run} 「${sentence}」解析為 13:00 起一秒`, doc.time?.start === 0 && doc.time?.end === 1, doc.time);
    await shot(page, `nl-${run}-${sentence.replace(/[^0-9A-Za-z]/g, '') || 'pm1'}`);
    await page.close();
  }
  check('沒有頁面錯誤或 API 4xx/5xx', receipt.errors.length === 0, receipt.errors);
} finally {
  await writeFile(resolve(output, 'full-flow-receipt.json'), JSON.stringify(receipt, null, 2) + '\n');
  await browser.close();
}
console.log('FULL_FLOW', receipt.checks.filter(c => c.passed).length, 'checks passed', JSON.stringify(receipt.scenes));
