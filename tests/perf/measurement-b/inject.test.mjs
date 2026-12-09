import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {runInNewContext} from 'node:vm';
import {summarizeRows} from './stats.mjs';

const injector = readFileSync(new URL('./inject.js', import.meta.url), 'utf8');
const resultImages = '#ui-case1 .ui-shot img';

function syntheticSearchFrame(decodeImages, onRemove) {
  let submitted = false;
  const images = decodeImages.map((decode, i) => ({
    decode, complete: true, hidden: false, naturalWidth: 1,
    currentSrc: '/image-' + i, setAttribute() {},
  }));
  const idleControl = {click() {}, dispatchEvent() {}};
  return {
    style: {},
    remove: onRemove,
    contentWindow: {
      performance,
      requestAnimationFrame: callback => queueMicrotask(callback),
      Event,
      MutationObserver: class {observe() {}},
    },
    contentDocument: {
      documentElement: {},
      querySelector(selector) {
        if (selector === '#ui-search-submit') return {click() { submitted = true; }};
        return idleControl;
      },
      querySelectorAll: selector => selector === resultImages && submitted ? images : [],
    },
  };
}

test('search export counts a rejected image decode as an error without latency', async () => {
  const resolved = async () => {};
  const rejected = async () => { throw new DOMException('Synthetic decode rejection', 'EncodingError'); };
  let closedFrames = 0;
  const onRemove = () => { closedFrames++; };
  const frames = [
    syntheticSearchFrame([resolved, resolved], onRemove),
    syntheticSearchFrame([resolved, rejected], onRemove),
  ];
  const window = {};
  runInNewContext(injector, {
    window,
    document: {
      visibilityState: 'visible',
      createElement: () => frames.shift(),
      body: {appendChild: frame => queueMicrotask(() => frame.onload())},
    },
    location: {href: 'http://example.test/workbench-v2/'},
    navigator: {userAgent: 'synthetic'},
    innerWidth: 1440,
    innerHeight: 900,
    devicePixelRatio: 1,
    performance,
    setTimeout(callback, delay) {
      const timer = setTimeout(callback, delay);
      if (delay === 20_000) timer.unref();
      return timer;
    },
    clearTimeout,
  });

  await window.__mb.run({metric: 'search', event: 'A4-1', n: 2});
  const {tool, rows} = JSON.parse(window.__mb.export());
  assert.equal(closedFrames, 2);
  const [success, failure] = rows;
  assert.equal(success.hits, 2);
  assert.ok(Number.isFinite(success.ms));
  assert.ok(Number.isFinite(success.raf_ms));
  assert.equal(success.error, undefined);
  assert.deepEqual(summarizeRows(rows).map(({n, attempts, errors, p50}) => [n, attempts, errors, p50]), [
    [1, 2, 1, success.ms], [1, 2, 1, success.ms],
  ]);
  assert.equal(tool, 'measurement-b/2');
  assert.match(failure.error, /^IMAGE_DECODE_FAILED: Synthetic decode rejection$/);
  for (const field of ['ms', 'raf_ms', 'paint_ms']) assert.equal(Object.hasOwn(failure, field), false);
});
