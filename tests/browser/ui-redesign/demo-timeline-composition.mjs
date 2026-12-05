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
  await page.route(`${origin}/workbench-v2/*`, route => {
    const name = new URL(route.request().url()).pathname.split('/').at(-1);
    if (!patch.has(name)) return route.continue();
    used.add(name);
    return route.fulfill({body: patch.get(name), contentType: name.endsWith('.css') ? 'text/css' : 'text/javascript'});
  });
  const run = 'r004-4actor-natural-walk-eightcam-20261114-b4-1';
  const at = 28800000;
  const tracked = page.waitForResponse(r => r.url() === `${origin}/api/q_core_track` && r.request().method() === 'POST');
  await page.goto(`${origin}/workbench-v2/?run=${run}&screen=track-single&as_of_us=42000000&t_us=${at}`);
  const response = await tracked;
  assert.equal(response.status(), 200);
  const track = await response.json();
  assert.deepEqual([...used].sort(), [...patch.keys()].sort());
  await page.locator('#ui-scrub').waitFor({state: 'visible'});
  await page.locator('#ui-scrub').evaluate((input, target) => {
    input.value = String(target);
    input.dispatchEvent(new Event('input', {bubbles: true}));
  }, at);
  await page.waitForFunction(target => Number(document.querySelector('#ui-scrub').value) === target, at);
  const observed = await page.evaluate(() => {
    const marker = document.querySelector('.ui-tl-marker').getBoundingClientRect();
    const segment = document.querySelector('.ui-tl-seg.current');
    const {left, right} = segment.getBoundingClientRect();
    return {marker_left: marker.left, marker_center: marker.left + marker.width / 2,
      left, right, kind: segment.dataset.kind, label: segment.textContent};
  });
  const expected = track.single_view.find(seg => seg.range_us[0] <= at && at < seg.range_us[1]);
  assert.equal(observed.kind, expected.kind);
  assert(observed.marker_center >= observed.left && observed.marker_center < observed.right, JSON.stringify(observed));
  if (expected.kind === 'ON_CAMERA') await page.locator('.ui-stagebox .ui-target-box').first().waitFor({state: 'visible'});
  await page.screenshot({path: resolve(out, 'B4-timeline-28.8.png'), animations: 'disabled'});
  const pins = Object.fromEntries([...patch].map(([name, bytes]) => [name, createHash('sha256').update(bytes).digest('hex')]));
  const result = {run, at_us: at, camera: expected.camera_id ?? null, kind: expected.kind,
    observed, track_sha256: track.output_sha256, assets: pins};
  await writeFile(resolve(out, 'timeline.json'), JSON.stringify(result, null, 2) + '\n');
  console.log(JSON.stringify(result));
} finally {
  await browser.close();
}
