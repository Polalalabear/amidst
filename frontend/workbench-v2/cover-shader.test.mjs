import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createCoverShader, MAX_FPS, RENDER_SCALE, FRAG} from './cover-shader.mjs';

// Minimal fakes: a WebGL 1 context that records calls, a canvas, a host element, window and document.
function fakeGl({linkOk = true} = {}) {
  const calls = {draw: 0, lost: 0};
  const gl = {
    VERTEX_SHADER: 1, FRAGMENT_SHADER: 2, COMPILE_STATUS: 3, LINK_STATUS: 4, ARRAY_BUFFER: 5, STATIC_DRAW: 6, FLOAT: 7, TRIANGLES: 8,
    createShader: () => ({}), shaderSource() {}, compileShader() {}, getShaderParameter: () => true, deleteShader() {},
    createProgram: () => ({}), attachShader() {}, linkProgram() {}, getProgramParameter: () => linkOk, useProgram() {},
    createBuffer: () => ({}), bindBuffer() {}, bufferData() {}, getAttribLocation: () => 0, enableVertexAttribArray() {}, vertexAttribPointer() {},
    getUniformLocation: () => ({}), viewport() {}, uniform2f() {}, uniform1f() {},
    drawArrays() { calls.draw += 1; },
    getExtension: name => (name === 'WEBGL_lose_context' ? {loseContext() { calls.lost += 1; }} : null),
  };
  return {gl, calls};
}
function env({webgl = true, reduced = false, hidden = false, linkOk = true} = {}) {
  const {gl, calls} = fakeGl({linkOk});
  const host = {dataset: {}, children: [], clientWidth: 1600, clientHeight: 900, prepend(c) { this.children.unshift(c); c.parent = this; }};
  const doc = {
    visibilityState: hidden ? 'hidden' : 'visible', listeners: {},
    addEventListener(t, f) { this.listeners[t] = f; }, removeEventListener(t) { delete this.listeners[t]; },
    createElement: () => ({
      width: 0, height: 0, clientWidth: 1600, clientHeight: 900, attrs: {},
      setAttribute(k, v) { this.attrs[k] = v; }, addEventListener() {},
      getContext: () => (webgl ? gl : null),
      remove() { const i = this.parent?.children.indexOf(this); if (i >= 0) this.parent.children.splice(i, 1); },
    }),
  };
  const queue = new Map(); let id = 0;
  const win = {
    matchMedia: () => ({matches: reduced, addEventListener() {}, removeEventListener() {}}),
    requestAnimationFrame: f => { id += 1; queue.set(id, f); return id; }, cancelAnimationFrame: i => queue.delete(i),
    performance: {now: () => 0}, addEventListener() {}, removeEventListener() {},
  };
  const tick = now => { const fs = [...queue.values()]; queue.clear(); for (const f of fs) f(now); };
  return {gl, calls, host, doc, win, queue, tick};
}

test('#863 cover shader: animates at reduced resolution and capped frame rate while on the cover', () => {
  const e = env(); const s = createCoverShader({host: e.host, win: e.win, doc: e.doc});
  assert.equal(s.start(), 'on'); assert.equal(e.host.dataset.shader, 'on');
  assert.equal(e.host.children.length, 1); assert.equal(e.host.children[0].attrs['aria-hidden'], 'true');
  e.tick(0); e.tick(5); e.tick(1000 / MAX_FPS); // the 5 ms frame is skipped by the frame cap
  assert.equal(e.calls.draw, 2);
  assert.equal(e.host.children[0].width, 1600 * RENDER_SCALE); assert.equal(e.host.children[0].height, 900 * RENDER_SCALE);
});

test('#863 cover shader: stop (leaving the cover) cancels the loop, loses the context and removes the canvas', () => {
  const e = env(); const s = createCoverShader({host: e.host, win: e.win, doc: e.doc});
  s.start(); assert.equal(e.queue.size, 1);
  assert.equal(s.stop(), 'idle');
  assert.equal(e.queue.size, 0); assert.equal(e.calls.lost, 1); assert.equal(e.host.children.length, 0); assert.equal(s.canvas, null);
  assert.equal(e.doc.listeners.visibilitychange, undefined);
  assert.equal(s.start(), 'on'); assert.equal(e.host.children.length, 1); // re-entering the cover builds a fresh context
  s.destroy(); assert.equal(e.calls.lost, 2);
});

test('#863 cover shader: prefers-reduced-motion draws one static frame and never schedules frames', () => {
  const e = env({reduced: true}); const s = createCoverShader({host: e.host, win: e.win, doc: e.doc});
  assert.equal(s.start(), 'static'); assert.equal(e.calls.draw, 1); assert.equal(e.queue.size, 0);
});

test('#863 cover shader: hidden tab pauses, visible again resumes', () => {
  const e = env({hidden: true}); const s = createCoverShader({host: e.host, win: e.win, doc: e.doc});
  assert.equal(s.start(), 'paused'); assert.equal(e.queue.size, 0);
  e.doc.visibilityState = 'visible'; e.doc.listeners.visibilitychange();
  assert.equal(s.state, 'on'); assert.equal(e.queue.size, 1);
});

test('#863 cover shader: no WebGL or a failed link leaves the original CSS background', () => {
  for (const opts of [{webgl: false}, {linkOk: false}]) {
    const e = env(opts); const s = createCoverShader({host: e.host, win: e.win, doc: e.doc});
    assert.equal(s.start(), 'off'); assert.equal(e.host.dataset.shader, 'off'); assert.equal(e.host.children.length, 0); assert.equal(e.queue.size, 0);
  }
});

test('#863 cover shader: wired to the cover only, no external URL, CSS glow is the fallback', async () => {
  const shell = await readFile(new URL('./ui-shell.mjs', import.meta.url), 'utf8');
  assert.match(shell, /createCoverShader\(\{host: cover\}\)/);
  assert.match(shell, /if \(next === 'cover'\) coverShader\.start\(\); else coverShader\.stop\(\);/);
  const src = await readFile(new URL('./cover-shader.mjs', import.meta.url), 'utf8');
  assert.doesNotMatch(src, /https?:\/\/|import\s/);
  assert.match(FRAG, /gl_FragColor/);
  const css = await readFile(new URL('./ui.css', import.meta.url), 'utf8');
  assert.match(css, /\.ui-cover-shader\{[^}]*pointer-events:none/);
  assert.match(css, /data-shader="on"\][^{]*\.ui-glow\{display:none\}/);
});
