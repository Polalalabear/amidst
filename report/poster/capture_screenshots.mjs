// Read-only headless capture of the four workbench states shown on the poster.
// Rules parser and rule tracker only; no model call, nothing is written on the server beyond its normal session state.
//
//   PLAYWRIGHT_CORE_MODULE=<...>/playwright-core/index.mjs node report/poster/capture_screenshots.mjs <out-dir> [base-url]
//
// <out-dir> receives raw PNGs and capture.json; keep them LOCAL and rebuild the JPGs with build_screenshots.py.
// ONLY=camera-wall (comma separated) adds just those shots to an existing out-dir and its capture.json.
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [output, base = 'http://127.0.0.1:8785/workbench-v2/'] = process.argv.slice(2);
if (!output || !process.env.PLAYWRIGHT_CORE_MODULE) {
  console.error('usage: PLAYWRIGHT_CORE_MODULE=... node capture_screenshots.mjs <out-dir> [base-url]');
  process.exit(2);
}
const {chromium} = await import(pathToFileURL(resolve(process.env.PLAYWRIGHT_CORE_MODULE)));
await mkdir(output, {recursive: true});
const browser = await chromium.launch({headless: true,
  executablePath: process.env.CHROME_BIN ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});
const only = process.env.ONLY?.split(',') ?? null;
const want = name => !only || only.includes(name);
const receipt = only ? JSON.parse(await readFile(resolve(output, 'capture.json'), 'utf8'))
  : {base, captured_at: new Date().toISOString(), shots: [], posts: [], page_errors: []};
if (only) receipt.shots = receipt.shots.filter(s => !only.includes(s.file.replace('.png', '')));

const responseFor = (page, endpoint) => page.waitForResponse(r => new URL(r.url()).pathname === '/api/' + endpoint && r.request().method() === 'POST');
async function open(run, width, height) {
  const page = await browser.newPage({viewport: {width, height}});
  page.setDefaultTimeout(30000);
  page.on('pageerror', error => receipt.page_errors.push(String(error)));
  page.on('request', r => {
    if (r.method() !== 'POST' || !r.url().includes('/api/')) return;
    const mode = /"mode":"([A-Z_]+)"/.exec(r.postData() ?? '')?.[1];
    receipt.posts.push(new URL(r.url()).pathname + (mode ? ` ${mode}` : ''));
  });
  await page.goto(`${base}?run=${run}&screen=case1`);
  await page.locator('#ui-nl-open').waitFor({state: 'visible'});
  return page;
}
async function shot(page, name, info) {
  await page.screenshot({path: resolve(output, name + '.png'), animations: 'disabled'});
  receipt.shots.push({file: name + '.png', viewport: page.viewportSize(), ...info});
}
async function typeSentence(page, sentence) {
  await page.locator('#ui-nl-open').click();
  const parsed = responseFor(page, 'nl_query_parse');
  await page.locator('#nl-spot-input').fill(sentence);
  await parsed;
  await page.waitForTimeout(800);
}
async function enter(page) {
  const search = responseFor(page, 'q_core_search');
  await page.locator('#nl-spot-input').press('Enter');
  const body = await (await search).json();
  await page.locator('#ui-case1 .ui-shot img').first().waitFor({state: 'visible'});
  await page.waitForTimeout(1500);
  return body;
}
async function trackFirst(page) {
  const wait = responseFor(page, 'q_core_track');
  await page.locator('#ui-case1 .ui-shot img').first().click();
  const track = await (await wait).json();
  await page.locator('#ui-scrub').waitFor();
  if ((await page.locator('#ui-play').textContent()).includes('❚')) await page.locator('#ui-play').click();
  return track;
}
async function seek(page, at) {
  await page.locator('#ui-scrub').evaluate((input, value) => { input.value = String(value); input.dispatchEvent(new Event('input', {bubbles: true})); }, at);
  await page.waitForTimeout(1500);
}
const facts = (run, sentence, track, at) => ({run, sentence, at_us: at, identity: track.identity_verdict, track_output_sha256: track.output_sha256});

try {
  const querySentence = '14:00:15～14:00:35 找人';
  let page;
  let track;
  // 0. the eight cameras of the synthetic scene, no query yet
  if (want('camera-wall')) {
    page = await browser.newPage({viewport: {width: 1440, height: 760}});
    page.setDefaultTimeout(30000);
    page.on('pageerror', error => receipt.page_errors.push(String(error)));
    page.on('request', r => {
      if (r.method() === 'POST' && r.url().includes('/api/')) receipt.posts.push(new URL(r.url()).pathname);
    });
    await page.goto(`${base}?run=A4-1-8CAM&screen=case3`);
    // Presentation only: switch off the per-frame clock/camera-code label so the scene itself is visible.
    const hidden = '[data-stamp]::before';
    await page.addStyleTag({content: `${hidden}{display:none!important}`});
    const wall = page.locator('#ui-wall-scrub');
    await wall.waitFor();
    await page.waitForFunction(() => Number(document.querySelector('#ui-wall-scrub')?.max ?? 0) > 18000000);
    await wall.evaluate(input => { input.value = '18000000'; input.dispatchEvent(new Event('input', {bubbles: true})); });
    await page.waitForTimeout(3000);
    await shot(page, 'camera-wall', {run: 'A4-1-8CAM', at_us: 18000000, hidden_by_style: hidden});
    await page.close();
  }
  if (want('query-parse')) {
  // 1. one-sentence query and its results
  page = await open('A4-1-8CAM', 1440, 900);
  await typeSentence(page, querySentence);
  await shot(page, 'query-parse', {run: 'A4-1-8CAM', sentence: querySentence});
  const found = await enter(page);
  await shot(page, 'query-results', {run: 'A4-1-8CAM', sentence: querySentence, hits: found.hits.length});
  await page.close();

  // 2. eight synchronised cameras with candidate and target boxes
  page = await open('A4-1-8CAM', 2100, 1430);
  await typeSentence(page, querySentence);
  await enter(page);
  track = await trackFirst(page);
  await page.getByRole('button', {name: '多畫面', exact: true}).click();
  await seek(page, 21200000);
  await shot(page, 'eight-cameras', facts('A4-1-8CAM', querySentence, track, 21200000));
  await page.close();

  // 3. camera switch on the gap-aware timeline
  const switchSentence = '14:10:25～14:10:40 找人';
  page = await open('B4-1-8CAM', 1440, 1050);
  await typeSentence(page, switchSentence);
  await enter(page);
  track = await trackFirst(page);
  const onCamera = track.single_view.filter(s => s.kind === 'ON_CAMERA');
  const switched = onCamera.find(s => s.camera_id !== onCamera[0]?.camera_id);
  if (!switched) throw new Error('NO_CAMERA_SWITCH_IN_WINDOW');
  await seek(page, switched.range_us[0]);
  await shot(page, 'camera-switch', {...facts('B4-1-8CAM', switchSentence, track, switched.range_us[0]), camera: switched.camera_id});
  await page.close();

  // 4. review panel: each decision leads back to its source frame
  page = await open('A4-1-8CAM', 1440, 1050);
  await typeSentence(page, querySentence);
  await enter(page);
  track = await trackFirst(page);
  await page.getByRole('button', {name: '回看證據', exact: true}).click();
  await page.locator('#ui-review-panel').waitFor({state: 'visible'});
  await seek(page, track.resolved_time.source_range_us[1] - 1);
  const row = page.locator('#ui-review-panel details').first();
  await row.locator('summary').click();
  await row.getByRole('button', {name: '跳至來源時間'}).click();
  await page.waitForTimeout(1500);
  await shot(page, 'evidence-review', facts('A4-1-8CAM', querySentence, track, null));
  await page.close();

  }
  receipt.posts = [...new Set(receipt.posts)];
  if (receipt.posts.some(p => p.includes(' API') || p.includes(' LOCAL') || p.includes('AGENT'))) throw new Error('MODEL_MODE_REQUESTED');
  await writeFile(resolve(output, 'capture.json'), JSON.stringify(receipt, null, 2) + '\n');
  console.log(JSON.stringify({shots: receipt.shots.map(s => s.file), posts: receipt.posts, errors: receipt.page_errors}));
} finally {
  await browser.close();
}
