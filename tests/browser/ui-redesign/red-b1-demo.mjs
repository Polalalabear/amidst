// Headless operator receipt from the pinned observed inputs, with no model calls.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [candidate, recordedUrl, output] = process.argv.slice(2);
assert(candidate && recordedUrl && output, 'usage: node red-b1-demo.mjs CANDIDATE_URL RECORDED_URL OUT');
const playwright = process.env.PLAYWRIGHT_CORE_MODULE
  ? pathToFileURL(resolve(process.env.PLAYWRIGHT_CORE_MODULE)) : new URL('../core-preview/node_modules/playwright-core/index.mjs', import.meta.url);
const {chromium} = await import(playwright);
await mkdir(output, {recursive: true});
const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.CHROME_BIN ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});
const receipt = {checks: [], requests: [], errors: []};
const check = (id, condition, evidence) => {
  receipt.checks.push({id, passed: Boolean(condition), evidence});
  assert.ok(condition, id);
};
const observe = async (base, run, screen = 'case2') => {
  const page = await browser.newPage({viewport: {width: 1440, height: 1050}});
  page.setDefaultTimeout(16000);
  page.on('pageerror', error => receipt.errors.push({message: String(error)}));
  page.on('response', response => {
    const path = new URL(response.url()).pathname;
    if ((path.startsWith('/api/') || path.startsWith('/scene3d/')) && response.status() >= 400)
      receipt.errors.push({path, status: response.status()});
    if (path === '/api/nl_query_parse') {
      const {text, mode} = response.request().postDataJSON();
      receipt.requests.push({path, text, mode, status: response.status()});
    }
  });
  const url = new URL(base);
  if (run) { url.searchParams.set('run', run); url.searchParams.set('screen', screen); }
  return {page, url};
};
const capture = (page, name) => page.screenshot({path: resolve(output, name + '.png'), animations: 'disabled'});
const responseFor = (page, endpoint) => page.waitForResponse(r =>
  new URL(r.url()).pathname === '/api/' + endpoint && r.request().method() === 'POST');
async function formQuery(page, sentence, endpoint) {
  await page.locator('#ui-nl-open').click();
  const input = page.locator('#nl-spot-input');
  await input.fill(sentence);
  const response = responseFor(page, endpoint);
  await input.press('Enter');
  return response;
}
async function seek(page, time) {
  await page.locator('#ui-scrub').evaluate((input, value) => {
    input.value = String(value);
    input.dispatchEvent(new Event('input', {bubbles: true}));
  }, time);
}
async function readTrack(wait) {
  const response = await wait;
  assert.equal(response.status(), 200);
  const track = await response.json();
  assert.equal(track.identity_verdict, 'UNCONFIRMED');
  assert.equal(track.provenance['g' + 't_read'], false);
  return {track, request: response.request().postDataJSON()};
}
async function startPeople(page) {
  await page.locator('#ui-q-track [data-role=classes] [data-value=person]').click();
  const wait = responseFor(page, 'q_core_track');
  await page.locator('#ui-track-submit').click();
  return readTrack(wait);
}
async function exactBox(page, observationId) {
  const selector = observationId ? `.ui-stagebox .ui-target-box[data-obs="${observationId}"]` : '.ui-stagebox .ui-target-box';
  const box = page.locator(selector);
  await box.waitFor({state: 'visible'});
  return box;
}
try {
  if (process.env.G1_PIN_URL) {
    const pin = await observe(process.env.G1_PIN_URL, 'A4-1', 'case1');
    const landing = await pin.page.goto(pin.url.toString());
    await pin.page.locator('#ui-nl-open').waitFor({state: 'visible'});
    check('G1 · 使用中的 pin 以無頭瀏覽器回應 HTTP 200', landing?.status() === 200);
    await capture(pin.page, 'g1-pinned-8785');
    await pin.page.close();
  }
  const {page, url} = await observe(candidate, 'B4-1-8CAM', 'case1');
  await page.goto(url.toString());
  await page.waitForFunction(() => Boolean(document.querySelector('#ui-run-select')?.value));
  const redQuery = '找紅衣的人 14:10:00 到 14:10:10';
  const searchResponse = await formQuery(page, redQuery, 'q_core_search');
  const search = await searchResponse.json();
  check('G3 · RULES 中文查找與來源時鐘', searchResponse.ok() &&
    search.normalized_request.feature.color_label === 'red' &&
    search.resolved_time.source_range_us.join() === '0,10000000' && search.hits.length > 0,
  {hits: search.hits.length, scope: search.resolved_scope, output_sha256: search.output_sha256});
  await page.locator('#ui-v1[data-screen=case3]').waitFor();
  await page.getByRole('tab', {name: '查找', exact: true}).click();
  const first = page.locator('#ui-case1 .ui-shot').first();
  await first.locator('img').waitFor({state: 'visible'});
  await capture(page, 'g3-red-search');
  const observation = search.hits[0].segments[0].representative.observation_ids[0];
  const trackWait = responseFor(page, 'q_core_track');
  await first.locator('img').click();
  const chosen = await readTrack(trackWait);
  const seed = chosen.track.manual_seed;
  check('G4 · 點結果起追原始觀測', chosen.request.feature.color_label === 'red' &&
    chosen.request.manual_seed.observation_id === observation && seed.observation_id === observation && seed.applied,
  {seed, output_sha256: chosen.track.output_sha256});
  const box = await exactBox(page, observation);
  await capture(page, 'g4-seeded-track');
  const reseedWait = responseFor(page, 'q_core_track');
  await box.click();
  const reseeded = await readTrack(reseedWait);
  check('G4 · 點框以相同幀追蹤', reseeded.track.manual_seed.observation_id === observation &&
    reseeded.track.manual_seed.at_us === seed.at_us && reseeded.track.manual_seed.applied);
  const chosenCamera = chosen.track.single_view.find(s => s.kind === 'ON_CAMERA')?.camera_id;
  const laterCamera = chosen.track.single_view.find(s => s.kind === 'ON_CAMERA' && s.camera_id !== chosenCamera);
  check('G3 · 紅衣選取後由 Baseline 切鏡', laterCamera && !chosen.track.agent, {
    first: chosenCamera, later: laterCamera?.camera_id, at_us: laterCamera?.range_us[0],
  });
  await seek(page, laterCamera.range_us[0]);
  await exactBox(page);
  await capture(page, 'g3-b1-camera-switch');
  const estimate = await page.locator('.ui-estimate-summary').innerText();
  check('G9 · 展示原因為白話並保留 UNKNOWN', /UNKNOWN/.test(estimate) && !/ESTIMATE_IN_FUTURE|[A-Z][A-Z_]{3,}_/.test(estimate), estimate);
  await page.getByRole('button', {name: '回看證據', exact: true}).click();
  await page.locator('#ui-review-panel').waitFor({state: 'visible'});
  const intersects = await page.evaluate(() => {
    const panel = document.querySelector('#ui-review-panel').getBoundingClientRect();
    return ['#ui-floorplan', '#ui-camera-timeline', '.ui-stagebox'].filter(selector => {
      const region = document.querySelector(selector)?.getBoundingClientRect();
      return region && Math.min(panel.right, region.right) > Math.max(panel.left, region.left) &&
        Math.min(panel.bottom, region.bottom) > Math.max(panel.top, region.top);
    });
  });
  check('G6 · 審核側欄沒有遮住俯視圖、時間軸或主畫面', !intersects.length, intersects);
  const rows = page.locator('#ui-review-panel details');
  await rows.first().locator('summary').click();
  const rowText = await rows.first().innerText();
  check('G6 · 回應審核顯示這次請求的 Baseline 設定', /使用 Baseline/.test(await page.locator('#ui-review-panel .ui-review-head').innerText()));
  check('G6 · 決策引用來源觀測且可跳時間', /OPERATOR_SELECTION/.test(rowText) && /USER/.test(rowText) && /obs:/.test(rowText), rowText);
  const technical = await page.locator('.ui-estimate-summary').innerText();
  check('G9 · 理由碼可在審核讀取', /ESTIMATE_IN_FUTURE|FOOT_TRUNCATED_AT_FRAME_BOTTOM|NO_PROJECTABLE_SELECTED_OBSERVATION/.test(technical), technical);
  await capture(page, 'g6-review-evidence');
  await rows.first().getByRole('button', {name: '跳至來源時間'}).click();
  check('G6 · 跳回選取的來源幀', Number(await page.locator('#ui-scrub').inputValue()) === seed.at_us);
  await page.getByRole('button', {name: '關閉證據', exact: true}).click();
  check('G6 · 離開審核保持原播放頭', !await page.locator('#ui-review-panel').count() &&
    Number(await page.locator('#ui-scrub').inputValue()) === seed.at_us);

  const searchAgain = await formQuery(page, '追蹤紅衣的人', 'q_core_track');
  const automatic = await readTrack(searchAgain);
  check('G3 · 開放來源接受 Spotlight 的紅色追蹤條件', automatic.request.feature.color_label === 'red' &&
    new Set(automatic.track.single_view.filter(x => x.kind === 'ON_CAMERA').map(x => x.camera_id)).size >= 2);
  for (let i = 0; i < 4; i++) await formQuery(page, redQuery, 'q_core_search');
  await page.locator('#ui-nl-open').click();
  await page.locator('#nl-spot-input').fill(' ');
  await page.locator('#nl-spot-input').press('Enter');
  await page.waitForTimeout(350);
  check('G8 · 重開 Spotlight 與空白 Enter 不發空請求', receipt.requests.length >= 6 &&
    receipt.requests.every(r => r.text.trim() && r.status === 200), {count: receipt.requests.length});
  await capture(page, 'g8-blank-spotlight');
  await page.close();

  const legacy = await observe(candidate, 'A4-1');
  await legacy.page.goto(legacy.url.toString());
  const old = await startPeople(legacy.page);
  check('G3 · 舊來源追蹤表單可選顏色（#823 重新選種）', await legacy.page.locator('#ui-q-track [data-role=colors] [data-value=red]').count() > 0);
  await legacy.page.locator('#ui-nl-open').click();
  await legacy.page.locator('#nl-spot-input').fill('追蹤紅衣的人');
  const colored = legacy.page.waitForResponse(r => r.url().endsWith('/api/q_core_track') && r.request().method() === 'POST');
  await legacy.page.locator('#nl-spot-input').press('Enter');
  const coloredResponse = await colored;
  check('G3 · 舊來源的紅衣追蹤送出紅色條件並成功', coloredResponse.ok() &&
    coloredResponse.request().postDataJSON().feature.color_label === 'red');
  await capture(legacy.page, 'g3-legacy-color-track');
  await legacy.page.locator('.ui-burger').click();
  await legacy.page.locator('#ui-layout [data-layout=multi]').click();
  await seek(legacy.page, 2_000_000);
  const entry = legacy.page.locator('.ui-multi-tile[data-camera="CAM_ENTRY"]');
  await entry.locator('img').waitFor({state: 'visible'});
  check('G5 · 門廳沒有可用的目標偵測，不補框', /無可用目標偵測/.test(await entry.innerText()) &&
    !await entry.locator('.ui-target-box').isVisible());
  await capture(legacy.page, 'g5-no-usable-detection');
  await legacy.page.locator('#ui-layout [data-layout=single]').click();
  const sceneHits = [];
  legacy.page.on('response', r => {
    const pathname = new URL(r.url()).pathname;
    if (pathname.startsWith('/scene3d/')) sceneHits.push({pathname, status: r.status()});
  });
  await legacy.page.getByRole('button', {name: '3D 場景'}).click();
  await legacy.page.locator('#ui-floorplan[data-mode="3d"] canvas').waitFor({state: 'visible'});
  await legacy.page.waitForFunction(() => document.querySelector('#ui-floorplan .ui-scene3d-note')?.hidden === true);
  check('G11 · 正式 Baseline 候選的 3D Canvas 和資產', sceneHits.some(x => x.pathname === '/scene3d/scene.glb' && x.status === 200) &&
    sceneHits.some(x => x.pathname === '/scene3d/cameras.three.json' && x.status === 200) &&
    sceneHits.every(x => x.status === 200), sceneHits);
  await capture(legacy.page, 'g11-candidate-3d');
  const people = await formQuery(legacy.page, '找人物 14:00:00 到 14:00:20', 'q_core_search');
  const personSearch = await people.json();
  await legacy.page.locator('#ui-v1[data-screen=case3]').waitFor();
  await legacy.page.getByRole('tab', {name: '查找', exact: true}).click();
  await legacy.page.locator('#ui-case1 .ui-shot').first().waitFor();
  check('G10 · 舊 A4-1 同一時鐘下查找與追蹤呈現的鏡頭不同',
    personSearch.resolved_time.source_range_us.join() === '0,20000000' &&
    old.track.single_view.some(s => s.kind === 'ON_CAMERA' && s.camera_id === 'CAM_EXT_CAR' && s.range_us[0] < 10_000_000) &&
    !personSearch.hits.some(s => s.camera_id === 'CAM_EXT_CAR'),
  {query_min_score: personSearch.resolved_scope.query_min_score, search: personSearch.hits.map(h => [h.camera_id, h.source_range_us]),
    tracks: old.track.single_view.filter(s => s.range_us[0] < 20_000_000)});
  await capture(legacy.page, 'g10-search-people');
  await legacy.page.close();

  const replay = await observe(recordedUrl);
  const recordedWait = responseFor(replay.page, 'q_recorded_response');
  await replay.page.goto(replay.url.toString());
  const replayResponse = await recordedWait;
  const replayRequest = replayResponse.request().postDataJSON();
  const frozen = await replayResponse.json();
  const hashes = await replay.page.evaluate(async request => {
    const again = async () => {
      const response = await fetch('/api/q_recorded_response', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(request)});
      if (!response.ok) throw new Error(String(response.status));
      return response.text();
    };
    return [await again(), await again()];
  }, replayRequest);
  check('G7 · 唯讀播放器同 session 重播兩次保留 output_sha256', replayResponse.ok() &&
    /^[a-f0-9]{64}$/.test(frozen.output_sha256) &&
    hashes.every(body => JSON.parse(body).output_sha256 === frozen.output_sha256) &&
    hashes[0] === hashes[1],
  {recording_id: replayRequest.recording_id, output_sha256: frozen.output_sha256,
    response_bytes_sha256: createHash('sha256').update(hashes[0]).digest('hex')});
  await capture(replay.page, 'g7-recorded-replay');
  await replay.page.close();

  check('瀏覽器錯誤與 API 失敗皆為零', receipt.errors.length === 0, receipt.errors);
} finally {
  await browser.close();
  await writeFile(resolve(output, 'receipt.json'), JSON.stringify(receipt, null, 2) + '\n');
}
