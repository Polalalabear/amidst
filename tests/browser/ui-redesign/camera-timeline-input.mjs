// Isolated B4-1-8CAM. Usage: node camera-timeline-input.mjs BASE OUT [FRONTEND_OVERLAY].
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [base, output, overlay] = process.argv.slice(2);
assert(base && output && process.env.PLAYWRIGHT_CORE_MODULE, 'BASE, OUT and the Playwright network guard are required');
const url = new URL(base);
assert.equal(url.hostname, '127.0.0.1');
assert(url.port && !['8785', '8791', '8795', '8796', '54808', '56070'].includes(url.port));
const {chromium} = await import(pathToFileURL(resolve(process.env.PLAYWRIGHT_CORE_MODULE)));
const files = ['ui-model.mjs', 'ui-shell.mjs', 'ui.css'];
const patch = new Map();
if (overlay) for (const name of files) patch.set(name, await readFile(resolve(overlay, name)));
const hash = content => createHash('sha256').update(content).digest('hex');
const run = 'r004-4actor-natural-walk-eightcam-20261114-b4-1';
const at = 28_800_000;
const result = {run, viewports: [], errors: []};
const browser = await chromium.launch({headless: true, executablePath: process.env.CHROME_BIN
  ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', args: ['--disable-background-networking']});

async function measure(width) {
  const page = await browser.newPage({viewport: {width, height: 1050}});
  const assets = new Map();
  const media = [];
  page.on('pageerror', error => result.errors.push(String(error)));
  page.on('response', response => {
    if (!response.ok()) return;
    const path = new URL(response.url()).pathname;
    const name = path.split('/').at(-1);
    if (files.includes(name)) assets.set(name, response.body().then(hash));
    if (['/api/q_frames', '/api/q_track_boxes'].includes(path)) {
      media.push(response.json().then(body => ({path, body})).catch(() => null));
    }
  });
  try {
    if (overlay) await page.route(`${url.origin}/workbench-v2/*`, route => {
      const name = new URL(route.request().url()).pathname.split('/').at(-1);
      if (!patch.has(name)) return route.continue();
      return route.fulfill({body: patch.get(name), contentType: name.endsWith('.css') ? 'text/css' : 'text/javascript'});
    });
    const bootstrap = await (await page.request.get(`${url.origin}/api/q_bootstrap`)).json();
    assert.equal(bootstrap.default_switch_mode, 'RULE_ONLY');
    assert.equal(bootstrap.eightcam.status, 'READY');
    const source = bootstrap.runs.find(item => item.run_id === run);
    const frameStep = source.sampling.per_camera[0].source_frame_interval_us;
    const trackResponse = page.waitForResponse(response => new URL(response.url()).pathname === '/api/q_core_track'
      && response.request().method() === 'POST');
    await page.goto(`${url.origin}/workbench-v2/?run=${run}&screen=track-single&as_of_us=42000000&t_us=${at}`);
    const response = await trackResponse;
    assert.equal(response.status(), 200);
    const track = await response.json();
    assert.equal(track.resolved_time.clock_mapping_sha256, source.clock_mapping.content_sha256);
    const [start, end] = track.resolved_time.source_range_us;
    assert.equal(start, 0);
    assert.equal(end, 42_000_000);
    const kinds = t => track.single_view.find(s => s.range_us[0] <= t && t < s.range_us[1]);

    const row = page.locator('.ui-tl-row');
    const input = page.getByRole('slider', {name: '來源時間', exact: true});
    const box = page.locator('.ui-stagebox .ui-target-box');
    const value = async () => Number(await input.inputValue());
    await row.waitFor();
    await row.scrollIntoViewIfNeeded();
    const rect = await row.boundingBox();
    assert(rect && rect.width > 0);
    const y = rect.y + rect.height / 2;
    const x = t => rect.x + rect.width * (t - start) / (end - start);
    const visibleTimeTolerance = Math.ceil((end - start) / rect.width);
    const markerCenter = () => row.locator('.ui-tl-marker').evaluate(marker => {
      const r = marker.getBoundingClientRect();
      return r.left + r.width / 2;
    });

    assert.equal(await value(), at);
    assert.equal(kinds(at).camera_id, 'CAM_R101_IN');
    const initialMarker = await markerCenter();
    await box.waitFor({state: 'visible'});
    const observation = await box.getAttribute('data-obs');
    const image = await page.locator('.ui-stagebox img').getAttribute('src');
    const replies = (await Promise.all(media)).filter(Boolean);
    const frame = replies.find(item => item.path === '/api/q_frames' && item.body.t_us === at)
      ?.body.tiles.find(tile => tile.media_url === image);
    const boxReply = replies.find(item => item.path === '/api/q_track_boxes' && item.body.observations[observation])?.body;
    const detection = boxReply?.observations[observation];
    assert(frame && detection && frame.frame_index === 144 && detection.timestamp_us === at);
    assert.equal(boxReply.resolved_scope.run_id, run);
    assert.equal(frame.camera_id, 'CAM_R101_IN');
    assert.equal(frame.frame_ref, detection.frame_ref);

    const actual = await row.locator('.ui-tl-seg').evaluateAll(elements => elements.map(segment => {
      const {left, right} = segment.getBoundingClientRect();
      return {left, right, kind: segment.dataset.kind};
    }));
    const short = actual.find((segment, i) => segment.kind === 'GAP' && actual[i - 1]?.kind === 'ON_CAMERA');

    const clicks = [];
    for (const expected of [1_100_000, 900_000, 1_300_000, 28_650_000, 28_950_000]) {
      await page.mouse.click(x(expected), y);
      const time = await value();
      assert(Math.abs(time - expected) <= visibleTimeTolerance, `clicked ${expected}, got ${time} at width ${width}`);
      assert.deepEqual(kinds(time), kinds(expected), `clicked the wrong source segment at width ${width}`);
      assert.equal(await row.locator('.current').getAttribute('data-kind'), kinds(expected).kind);
      if (kinds(expected).kind === 'GAP') assert(!(await box.isVisible()));
      assert(Math.abs(await markerCenter() - x(time)) < 0.05);
      clicks.push({expected_us: expected, actual_us: time, kind: kinds(time).kind});
    }
    assert(Math.abs(initialMarker - x(at)) < 0.05);
    assert(short && Math.abs(short.left - x(1_000_000)) < 0.05 && Math.abs(short.right - x(1_200_000)) < 0.05);
    assert(actual.every((segment, i) => !i || actual[i - 1].right - segment.left < 0.05), 'short timeline boxes must not overlap');

    await page.mouse.move(x(900_000), y);
    await page.mouse.down();
    // Keep dragging after leaving the row vertically, and observe the final release outside its right edge.
    await page.mouse.move(x(1_100_000), y - 35, {steps: 3});
    const dragGap = await value();
    assert.equal(kinds(dragGap).kind, 'GAP');
    await page.mouse.move(rect.x + rect.width + 10, y - 35);
    await page.mouse.up();
    assert.equal(await value(), end);
    await page.mouse.move(x(1_100_000), y);
    assert.equal(await value(), end, 'released drag must stop updating playback');

    assert(await input.evaluate(element => element === document.activeElement), 'pointer scrubbing must focus the keyboard slider');
    await page.keyboard.press('Tab');
    await page.keyboard.press('Shift+Tab');
    assert(await input.evaluate(element => element === document.activeElement && element.matches(':focus-visible')),
      'the slider must remain reachable through keyboard tab order');
    await input.press('Home');
    assert.equal(await value(), start);
    await input.press('ArrowRight');
    assert.equal(await value(), frameStep);
    await input.press('ArrowLeft');
    assert.equal(await value(), start);
    await input.press('End');
    assert.equal(await value(), end);

    const sources = Object.fromEntries(await Promise.all([...assets].map(async ([name, digest]) => [name, await digest])));
    assert.deepEqual(Object.keys(sources).sort(), files);
    for (const [name, content] of patch) assert.equal(sources[name], hash(content));
    return {width, timelineWidth: rect.width, trackSha256: track.output_sha256,
      clockSha256: source.clock_mapping.content_sha256, frameRef: frame.frame_ref, observation,
      frameStepUs: frameStep, clicks, duringDragGapUs: dragGap, dragEndUs: end, assets: sources};
  } finally {
    await page.close();
  }
}

await mkdir(output, {recursive: true});
try {
  for (const width of [1440, 900]) result.viewports.push(await measure(width));
  assert.deepEqual(result.errors, []);
} finally {
  await writeFile(resolve(output, 'camera-timeline-input.json'), JSON.stringify(result, null, 2) + '\n');
  await browser.close();
}
console.log('B4 timeline geometry, pointer clicks, drag capture and keyboard passed at 1440/900 px');
