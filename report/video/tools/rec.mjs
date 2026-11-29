// Headless recording helpers for the demo video (#836). No new tools: playwright-core + system Chrome + CDP screencast.
// Frames are written as JPEGs with CDP timestamps; encode() turns them into a constant-30-fps H.264 clip with the
// bundled ffmpeg (imageio_ffmpeg). Nothing here touches a service except through the page being recorded.
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { spawnSync } from 'child_process';

export const PW = process.env.PLAYWRIGHT_CORE_DIR
  || '/Users/polalabear/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/';
export const CHROME = process.env.CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
export const FFMPEG = process.env.FFMPEG_BIN
  || '/Users/polalabear/amidst/.venv/lib/python3.12/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1';
const { chromium } = createRequire(PW)('playwright-core');

export const sleep = ms => new Promise(r => setTimeout(r, ms));
export async function launch(args = []) {
  return chromium.launch({ executablePath: CHROME, headless: true, args });
}

// Cursor drawn into the page, so the recording shows where the "operator" points (headless has no real cursor).
const CURSOR_JS = `(() => {
  const mk = () => {
    if (document.getElementById('__cur')) return;
    const d = document.createElement('div'); d.id = '__cur';
    d.style.cssText = 'position:fixed;left:0;top:0;width:28px;height:28px;z-index:2147483647;pointer-events:none;transition:none;transform:translate(-100px,-100px)';
    d.innerHTML = '<svg width="28" height="28" viewBox="0 0 28 28"><path d="M4 2 L4 22 L9.5 17 L13.5 25.5 L17 24 L13 15.5 L21 15.5 Z" fill="#fff" stroke="#111" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    const r = document.createElement('div'); r.id = '__rip';
    r.style.cssText = 'position:fixed;left:0;top:0;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:3px solid #e07a5f;z-index:2147483646;pointer-events:none;opacity:0';
    document.documentElement.append(r, d);
    addEventListener('mousemove', e => { d.style.transform = 'translate(' + e.clientX + 'px,' + e.clientY + 'px)'; r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px'; }, true);
    addEventListener('mousedown', () => { r.style.transition = 'none'; r.style.opacity = '.9'; r.style.transform = 'scale(.4)';
      requestAnimationFrame(() => requestAnimationFrame(() => { r.style.transition = 'all .45s ease-out'; r.style.opacity = '0'; r.style.transform = 'scale(1.3)'; })); }, true);
  };
  if (document.documentElement) mk(); else addEventListener('DOMContentLoaded', mk);
})();`;
export async function addCursor(page) { await page.addInitScript(CURSOR_JS); }

export class Recorder {
  constructor(page, dir, { width = 1920, height = 1080, quality = 86 } = {}) {
    Object.assign(this, { page, dir, width, height, quality, frames: [], n: 0 });
    fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
  }
  async start() {
    this.cdp = await this.page.context().newCDPSession(this.page);
    this.pending = [];
    this.cdp.on('Page.screencastFrame', ev => {
      if (this.stopped) return;
      const file = path.join(this.dir, `f${String(this.n++).padStart(6, '0')}.jpg`);
      this.pending.push(fs.promises.writeFile(file, Buffer.from(ev.data, 'base64')));
      this.frames.push({ file, ts: ev.metadata.timestamp });
      this.cdp.send('Page.screencastFrameAck', { sessionId: ev.sessionId }).catch(() => {});
    });
    await this.cdp.send('Page.enable');
    await this.cdp.send('Page.startScreencast', { format: 'jpeg', quality: this.quality, maxWidth: this.width, maxHeight: this.height, everyNthFrame: 1 });
    this.t0 = Date.now();
    return this;
  }
  elapsed() { return (Date.now() - this.t0) / 1000; }
  async until(t) { const w = t - this.elapsed(); if (w > 0) await sleep(w * 1000); }
  async stop() {
    this.stopped = true; this.endMs = Date.now();
    await this.cdp.send('Page.stopScreencast').catch(() => {});
    await Promise.all(this.pending);
    return this;
  }
  // Write concat list (frame k held until frame k+1, last frame until stop) and encode to a CFR clip of exactly `duration` s.
  encode(out, duration, extraVf = '') {
    const fr = this.frames; if (!fr.length) throw new Error('no frames');
    const startTs = fr[0].ts;
    const wall = (this.endMs - this.t0) / 1000;
    const total = Math.min(duration, wall);
    const lines = [];
    fr.forEach((f, i) => {
      const next = i + 1 < fr.length ? fr[i + 1].ts : startTs + wall;
      lines.push(`file '${f.file}'`, `duration ${Math.max(0.001, next - f.ts).toFixed(4)}`);
    });
    lines.push(`file '${fr.at(-1).file}'`);
    const list = path.join(this.dir, 'frames.txt'); fs.writeFileSync(list, lines.join('\n'));
    const vf = `fps=30,scale=${this.width}:${this.height}:flags=lanczos,format=yuv420p${extraVf}`;
    const r = spawnSync(FFMPEG, ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-t', String(total), '-vf', vf,
      '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-r', '30', out], { stdio: 'inherit' });
    if (r.status !== 0) throw new Error('ffmpeg encode failed');
    return { frames: fr.length, wall, total };
  }
  cleanup() { fs.rmSync(this.dir, { recursive: true, force: true }); }
}

// ---- human-like input ----
const ease = t => t * t * t * (t * (6 * t - 15) + 10);      // minimum-jerk profile: slow start, fast middle, slow end
let cur = { x: 960, y: 540 };
export async function moveTo(page, x, y, ms = 900) {
  const from = { ...cur }, steps = Math.max(12, Math.round(ms / 16));
  const dx = x - from.x, dy = y - from.y, len = Math.hypot(dx, dy) || 1;
  const bow = Math.min(60, len * 0.08) * (Math.random() < .5 ? -1 : 1);   // slight arc, like a wrist
  for (let i = 1; i <= steps; i++) {
    const k = ease(i / steps), arc = Math.sin(Math.PI * k) * bow;
    await page.mouse.move(from.x + dx * k - dy / len * arc, from.y + dy * k + dx / len * arc);
    await sleep(ms / steps);
  }
  cur = { x, y };
}
export async function clickAt(page, x, y, ms = 800) { await moveTo(page, x, y, ms); await sleep(120 + Math.random() * 120); await page.mouse.down(); await sleep(70); await page.mouse.up(); }
export async function typeHuman(page, text, base = 95) {
  for (const ch of text) { await page.keyboard.type(ch); await sleep(base + Math.random() * 90 + (/[ ：:]/.test(ch) ? 90 : 0)); }
}
export async function centerOf(locator) { const b = await locator.boundingBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; }
