// Browser verification of the owner's #919 files over this candidate, without merging either branch.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [base, overlay, out] = process.argv.slice(2);
assert(base && overlay && out, 'usage: node demo-timeline-composition.mjs BASE_URL SOURCE_919_DIR OUT');
const origin = new URL(base).origin;
assert.equal(new URL(origin).hostname, '127.0.0.1');
assert(!['8785', '8791', '8795', '8796'].includes(new URL(origin).port));
assert(process.env.PLAYWRIGHT_CORE_MODULE, 'PLAYWRIGHT_CORE_MODULE required');
const {chromium} = await import(pathToFileURL(resolve(process.env.PLAYWRIGHT_CORE_MODULE)));
const patch = new Map();
for (const name of ['ui-shell.mjs', 'ui-model.mjs', 'ui.css']) {
  patch.set(name, await readFile(resolve(overlay, name)));
}
const browser = await chromium.launch({headless: true, executablePath: process.env.CHROME_BIN
  ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});
await mkdir(out, {recursive: true});
try {
  const page = await browser.newPage({viewport: {width: 1440, height: 1050}});
  const used = new Set();
  const captures = [];
  page.on('response', response => {
    const path = new URL(response.url()).pathname;
    if (response.ok() && ['/api/q_frames', '/api/q_track_boxes'].includes(path)) {
      captures.push(response.json().then(data => ({path, data})).catch(() => null));
    }
  });
  await page.route(`${origin}/workbench-v2/*`, route => {
    const name = new URL(route.request().url()).pathname.split('/').at(-1);
    if (!patch.has(name)) return route.continue();
    used.add(name);
    return route.fulfill({body: patch.get(name), contentType: name.endsWith('.css') ? 'text/css' : 'text/javascript'});
  });
  const run = 'r004-4actor-natural-walk-eightcam-20261114-b4-1';
  const at = 28800000;
  const bootstrap = await (await page.request.get(`${origin}/api/q_bootstrap`)).json();
  const clock = bootstrap.runs.find(item => item.run_id === run).clock_mapping;
  const tracked = page.waitForResponse(r => r.url() === `${origin}/api/q_core_track` && r.request().method() === 'POST');
  await page.goto(`${origin}/workbench-v2/?run=${run}&screen=track-single&as_of_us=42000000&t_us=${at}`);
  const response = await tracked;
  assert.equal(response.status(), 200);
  const track = await response.json();
  assert.deepEqual([...used].sort(), [...patch.keys()].sort());
  await page.locator('#ui-scrub').waitFor({state: 'visible'});
  async function seek(time) {
    await page.locator('#ui-scrub').evaluate((input, target) => {
      input.value = String(target);
      input.dispatchEvent(new Event('input', {bubbles: true}));
    }, time);
    await page.waitForFunction(target => Number(document.querySelector('#ui-scrub').value) === target, time);
  }
  const geometry = () => page.evaluate(() => {
    const marker = document.querySelector('.ui-tl-marker').getBoundingClientRect();
    const segment = document.querySelector('.ui-tl-seg.current');
    const {left, right} = segment.getBoundingClientRect();
    return {marker_left: marker.left, marker_center: marker.left + marker.width / 2,
      left, right, kind: segment.dataset.kind, label: segment.textContent};
  });
  const assertMarker = (receipt, kind) => {
    assert.equal(receipt.kind, kind);
    assert(receipt.marker_center >= receipt.left && receipt.marker_center < receipt.right, JSON.stringify(receipt));
  };
  await seek(at);
  const expected = track.single_view.find(seg => seg.range_us[0] <= at && at < seg.range_us[1]);
  assert.equal(expected.kind, 'ON_CAMERA');
  assert.equal(expected.camera_id, 'CAM_R101_IN');
  assert.equal(track.resolved_time.clock_mapping_sha256, clock.content_sha256);
  const observed = await geometry();
  assertMarker(observed, 'ON_CAMERA');
  const stage = page.locator('.ui-stagebox[data-kind="ON_CAMERA"]');
  const box = stage.locator('.ui-target-box');
  await box.waitFor({state: 'visible'});
  const obs = await box.getAttribute('data-obs');
  const image = await stage.locator('img').getAttribute('src');
  assert(image);
  const fetched = (await Promise.all(captures)).filter(Boolean);
  const frameReply = fetched.find(x => x.path === '/api/q_frames' && x.data.tiles.some(tile => tile.media_url === image));
  const rgb = frameReply?.data.tiles.find(tile => tile.media_url === image);
  const boxReply = fetched.find(x => x.path === '/api/q_track_boxes' && x.data.observations[obs]);
  const detection = boxReply?.data.observations[obs];
  assert(rgb && detection, 'visible media and observation must have source receipts');
  assert.equal(frameReply.data.clock_id, clock.clock_id);
  assert.equal(frameReply.data.resolved_scope.run_id, run);
  assert.equal(boxReply.data.resolved_scope.run_id, run);
  assert.equal(rgb.camera_id, expected.camera_id);
  assert.equal(detection.camera_id, expected.camera_id);
  assert.equal(frameReply.data.t_us, at);
  assert.equal(detection.timestamp_us, at);
  assert.equal(rgb.frame_index, 144);
  assert.equal(detection.frame_ref, rgb.frame_ref);
  assert(track.sightings.some(sight => sight.camera_id === expected.camera_id
    && sight.observation_ids.includes(obs) && sight.selected_for_single_view !== false));
  await page.screenshot({path: resolve(out, 'B4-timeline-28.8.png'), animations: 'disabled'});
  const gap = track.single_view.find((seg, i, all) => seg.kind === 'GAP'
    && (all[i - 1]?.kind === 'ON_CAMERA' || all[i + 1]?.kind === 'ON_CAMERA'));
  assert(gap, 'B4 source track must include a GAP adjacent to an ON_CAMERA segment');
  const gapTime = Math.floor((gap.range_us[0] + gap.range_us[1]) / 2);
  await seek(gapTime);
  await page.locator('.ui-stagebox[data-kind="GAP"]').waitFor({state: 'visible'});
  assert.equal(await page.locator('.ui-stagebox .ui-target-box').isVisible(), false);
  const gapGeometry = await geometry();
  assertMarker(gapGeometry, 'GAP');
  const pins = Object.fromEntries([...patch].map(([name, bytes]) => [name, createHash('sha256').update(bytes).digest('hex')]));
  const result = {run, at_us: at, camera: expected.camera_id, kind: expected.kind,
    clock_id: clock.clock_id, clock_sha256: clock.content_sha256, observed,
    frame: {index: rgb.frame_index, ref: rgb.frame_ref, sha256: rgb.file_sha256},
    detection: {observation_id: obs, frame_ref: detection.frame_ref, index_sha256: boxReply.data.detection_index_sha256},
    gap: {at_us: gapTime, range_us: gap.range_us, observed: gapGeometry},
    track_sha256: track.output_sha256, assets: pins};
  await writeFile(resolve(out, 'timeline.json'), JSON.stringify(result, null, 2) + '\n');
  console.log(JSON.stringify(result));
} finally {
  await browser.close();
}
