import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {ownedRuntime} from '../core-preview/owned-runtime.mjs';

const base = new URL(process.env.UI_QA_BASE_URL);
assert.equal(base.hostname, '127.0.0.1');
assert.ok(Number(base.port) > 0 && !['8785', '8791', '8795', '8796'].includes(base.port),
  'Use an isolated QA service');
const {chromium} = await import(pathToFileURL(process.env.PLAYWRIGHT_CORE_MODULE ?? ownedRuntime().playwrightModule).href);
const readConfig = async name => JSON.parse(await readFile(new URL(`../../../configs/evaluation/${name}.json`, import.meta.url)));
const [frozen, spotlight] = await Promise.all([
  readConfig('q1q3_search_efficiency_955'),
  readConfig('q1q3_spotlight_regression_962'),
]);
const fixed = new Map(frozen.cases.map(c => [c.id, c]));
const cases = spotlight.cases.filter(c => c.id !== 'B3').map(c => ({...fixed.get(c.frozen_case), ...c}));
cases.push(
  {id: 'RED', run: 'B4-1', text: '找紅衣的人 14:10:00 到 14:10:10'},
  {id: 'BLUE', run: 'B4-1', text: '找藍衣的人 14:10:00 到 14:10:42'},
  {id: 'PARTIAL_CONDITION', run: 'A4-1', text: '不要紅衣人 14:00:45 到 14:01:00'},
);
const blocked = {
  N1: '未辨識', N2: '一次只能查', N4: '未辨識', N5: '此段錄影沒有涵蓋查詢時間',
  N7: '區間結束須晚於開始', A4: '未辨識', X1: '追蹤暫不支援地點限制',
  X2: '追蹤暫不支援地點限制', X3: '顏色條件只支援人物衣色', X4: '目前只能追蹤人物',
  X5: '未辨識', X6: '起訖時間', X7: '起訖時間', X10: '追蹤暫不支援地點限制',
};
const search = {
  N3: ['giraffe', null, [], [0, 5]],
  N6: ['person', null, [], [45, 50]],
  A3: ['person', 'red', [], [10, 20]],
  X8: ['person', 'red', [], [5, 6]],
  X9: [null, null, ['OUT_W'], [0, 50]],
  RED: ['person', 'red', [], [0, 10]],
  BLUE: ['person', 'blue', [], [0, 42]],
};
const core = new Set(['/api/q_core_search', '/api/q_core_track']);
const allowedPosts = new Set(['/api/session', '/api/nl_query_parse', '/api/q_media_grant', '/api/q_frames', ...core]);
const browser = await chromium.launch({headless: true,
  executablePath: process.env.CHROME_EXECUTABLE ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});
const receipt = [];

async function check(test, useClick) {
  const page = await browser.newPage({viewport: {width: 1440, height: 900}});
  page.setDefaultTimeout(12000);
  const requests = [], errors = [];
  page.on('pageerror', err => errors.push(err.message));
  await page.route('**/*', route => {
    const req = route.request(), url = new URL(req.url());
    if (url.origin !== base.origin) return route.abort();
    if (req.method() === 'POST' && (!allowedPosts.has(url.pathname) ||
        (url.pathname === '/api/nl_query_parse' && req.postDataJSON().mode !== 'RULES'))) return route.abort();
    if (core.has(url.pathname)) requests.push(req.postDataJSON());
    return route.continue();
  });
  try {
    const url = new URL('/workbench-v2/', base);
    url.search = new URLSearchParams({run: test.run + '-8CAM', screen: 'case1'});
    assert.equal((await page.goto(url.href)).status(), 200);
    await page.waitForFunction(() => Boolean(document.querySelector('#ui-run-select')?.value));
    await page.locator('#ui-nl-open').click();
    const input = page.locator('#nl-spot-input');
    const status = page.locator('#nl-spot-status');
    await input.fill(test.text);
    await page.waitForFunction(() => ['previewed', 'error'].includes(document.querySelector('#nl-spot-status')?.dataset.state));

    const message = async expected => page.waitForFunction(text => document.querySelector('#nl-spot-status')?.textContent.includes(text), expected);
    const parsed = (retry = false) => page.waitForResponse(res => res.url().endsWith('/api/nl_query_parse') &&
      res.request().postDataJSON()?.text === test.text && Boolean(res.request().postDataJSON().accept_partial) === retry);
    if (test.id === 'N6' || test.id === 'PARTIAL_CONDITION') {
      await message('部分查詢時間超出錄影範圍');
      assert.equal(requests.length, 0);
      const retry = parsed(true);
      const result = test.id === 'N6' ? page.waitForResponse(res => res.url().endsWith('/api/q_core_search')) : null;
      await page.getByRole('button', {name: '搜尋可用時段'}).click();
      assert.equal((await retry).status(), 200);
      if (result) await verifySearch(await result);
      else await verifyBlocked('未辨識');
    } else {
      const final = parsed();
      const result = search[test.id] ? page.waitForResponse(res => res.url().endsWith('/api/q_core_search')) : null;
      if (useClick) await page.locator('#nl-spot-results [role=option]').first().click();
      else await input.press('Enter');
      await final;
      if (result) await verifySearch(await result);
      else await verifyBlocked(blocked[test.id]);
    }
    assert.deepEqual(errors, [], test.id);

    async function verifyBlocked(expected) {
      await message(expected);
      assert.deepEqual(requests, [], test.id);
      assert.equal(await input.inputValue(), test.text);
      assert.ok(await input.evaluate(el => el === document.activeElement));
      receipt.push({id: test.id, entry: useClick ? 'click' : 'keyboard', requests: 0, message: await status.textContent()});
    }

    async function verifySearch(response) {
      assert.equal(response.status(), 200);
      const body = await response.json(), request = response.request().postDataJSON();
      const [classLabel, color, regions, range] = search[test.id];
      assert.equal(request.feature?.class_label ?? null, classLabel);
      assert.equal(request.feature?.color_label ?? null, color);
      assert.deepEqual(request.region_ids, regions);
      assert.deepEqual(body.resolved_time.source_range_us, range.map(seconds => seconds * 1e6));
      assert.equal(requests.length, 1);
      if (test.id === 'N3' || (test.id === 'BLUE' && body.hits.length === 0)) await message('沒有符合條件的結果');
      if (test.id === 'RED') {
        assert.ok(body.hits.some(hit => hit.target_observed));
        await page.locator('#ui-v1[data-screen=case3]').waitFor();
        await page.getByRole('tab', {name: '查找', exact: true}).click();
        await page.locator('#ui-case1 .ui-shot img').first().waitFor();
      }
      receipt.push({id: test.id, requests: 1, color, hits: body.hits.length, observedHits: body.hits.filter(hit => hit.target_observed).length, range});
    }
  } finally {
    await page.close();
  }
}

try {
  for (const test of cases) {
    await check(test, false);
    if (blocked[test.id] && !['N5', 'N7'].includes(test.id)) await check(test, true);
  }
  console.log(JSON.stringify({checks: receipt.length, cases: receipt}, null, 2));
} finally {
  await browser.close();
}
