// Segment S3: LIVE mode (8791), real split screen. Left = operator (A), right = the system's view (B). Default 37 s, both pages recorded together.
// Rule mode only: the script REFUSES to run unless the LLM switch shows "關閉", and never touches that switch (D416: zero paid calls;
// the switch is server-side global state — an earlier test flipped it by accident, see #836).
// The operator is driven by synthetic keyboard events and in-page eased mouse drags (minimum-jerk, small overshoot), never instant jumps.
// Usage: node record_live.mjs <outA.mp4> <outB.mp4> [workdir]   Env: LIVE_URL (default http://localhost:8791/), LIVE_DUR (s), LIVE_REPORT (json path)
import path from 'path';
import fs from 'fs';
import { launch, Recorder, addCursor, moveTo, sleep } from './tools/rec.mjs';

const [outA, outB, work = process.env.VIDEO_WORK || '/tmp/amidst-video-work'] = process.argv.slice(2);
const URL = process.env.LIVE_URL || 'http://localhost:8791/';
const DUR = Number(process.env.LIVE_DUR || 37);
const W = 960, H = 1080;

const b = await launch(['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist']);
const ctx = await b.newContext({ viewport: { width: W, height: H } });
const A = await ctx.newPage(), B = await ctx.newPage();
await addCursor(B);
const label = (page, text, sub, pos = 'top:14px') => page.evaluate(([t, s, pos]) => {
  const d = document.createElement('div');
  d.style.cssText = 'position:fixed;left:50%;' + pos + ';transform:translateX(-50%);z-index:2147483000;pointer-events:none;background:rgba(20,20,19,.86);border:1.5px solid #d97757;color:#faf9f5;border-radius:12px;padding:8px 22px;font:600 26px "PingFang TC",sans-serif;text-align:center;white-space:nowrap';
  d.innerHTML = t + (s ? '<div style="font:400 18px \'PingFang TC\',sans-serif;color:#b0aea5;margin-top:2px">' + s + '</div>' : '');
  document.body.append(d);
}, [text, sub, pos]);
const llmState = async () => (await B.innerText('body')).match(/LLM 決策：[^\n]*/)?.[0] || '';

try {
  await A.goto(URL, { waitUntil: 'load' }); await A.waitForTimeout(900);
  await B.goto(URL + '?role=system', { waitUntil: 'load' }); await B.waitForTimeout(1800);
  if (!(await llmState()).includes('關閉')) throw new Error('LLM switch is not off (' + await llmState() + '); refusing to record');
  await A.bringToFront();
  await A.getByText('角色 T').click();
  await label(A, 'A · 操作者', '鍵盤＋滑鼠控制角色');
  await label(B, 'B · 系統追蹤', '只看八台鏡頭的畫面 · 規則模式', 'bottom:60px');

  const recA = new Recorder(A, path.join(work, 'frames-liveA'), { width: W, height: H });
  const recB = new Recorder(B, path.join(work, 'frames-liveB'), { width: W, height: H });
  await recA.start(); await recB.start();
  const T0 = Date.now(), now = () => (Date.now() - T0) / 1000;
  const until = async t => { const w = t - now(); if (w > 0) await sleep(w * 1000); };
  recA.t0 = recB.t0 = T0;

  const key = (k, down) => down ? A.keyboard.down(k) : A.keyboard.up(k);
  const hold = async (ks, sec) => { for (const k of ks) await key(k, true); await sleep(sec * 1000); for (const k of ks.slice().reverse()) await key(k, false); };
  // Drag-to-look runs inside the page against wall-clock time (pointer lock is unavailable headless), so a busy renderer cannot stretch it.
  const turn = (px, ms = 900) => A.evaluate(async ([px, ms]) => {
    const cv = document.querySelector('canvas'), x0 = 480, y0 = 560;
    const fire = (type, x, y, el) => el.dispatchEvent(new MouseEvent(type, { clientX: x, clientY: y, button: 0, buttons: type === 'mouseup' ? 0 : 1, bubbles: true, cancelable: true }));
    const e = k => k * k * k * (k * (6 * k - 15) + 10);
    fire('mousedown', x0, y0, cv);
    const t0 = performance.now(); let k = 0;
    while (k < 1) {
      await new Promise(r => requestAnimationFrame(r));
      k = Math.min(1, (performance.now() - t0) / ms);
      const over = k < .88 ? 1.05 * e(Math.min(1, k / .88)) : 1.05 - .05 * ((k - .88) / .12);
      fire('mousemove', x0 + px * over, y0 + Math.sin(k * 3.1) * 5, document);
    }
    fire('mouseup', x0 + px, y0, document);
  }, [px, ms]);

  const operator = async () => {
    await A.getByText('開始', { exact: true }).click();
    await sleep(300); await A.mouse.click(480, 540);
    await until(1.0);  await turn(560, 1300);                     // look toward the building gate
    await until(3.0);  await hold(['w'], 4.6);                    // walk
    await until(8.0);  await turn(-120, 900);                     // "亂動一下": look around, hesitant, jerky
    await until(9.3);  await hold(['a'], 0.5); await sleep(300); await hold(['d'], 0.6);
    await until(11.2); await turn(160, 900); await sleep(250); await hold(['w'], 0.7); await sleep(400); await hold(['s'], 0.7); await sleep(300); await hold(['w', 'Shift'], 0.8);
    await until(15.0); await turn(-40, 600);
    await until(16.0); await hold(['w'], 5.5);                    // through the gate, along the corridor
    await until(22.0); await turn(1200, 1600);                    // turn around
    await until(24.0); await hold(['w', 'Shift'], 7.0);           // run back
    await until(31.5); await turn(-300, 800);
    await until(33.0); await hold(['w'], 2.0);
  };
  const system = async () => {
    await until(0.2);
    const click = async el => { const bb = await el.boundingBox(); await moveTo(B, bb.x + bb.width / 2, bb.y + bb.height / 2, 450); await sleep(80); await B.mouse.down(); await sleep(60); await B.mouse.up(); };
    await click(B.getByText('紅衣', { exact: true }).first());
    await click(B.locator('#target-start'));
  };
  const samples = [];
  const sampler = async () => { for (let t = 1; t < DUR; t++) { await until(t); samples.push({ t, hud: (await B.innerText('#hud').catch(() => '')).replace(/\s+/g, ' ').slice(0, 90), bar: (await B.innerText('#bar').catch(() => '')).slice(0, 60), a: (await A.innerText('body').catch(() => '')).match(/tick.*?ms/)?.[0] }); } };
  await Promise.all([operator(), system(), sampler()]);
  await until(DUR);
  const finalLlm = await llmState();
  await recA.stop(); await recB.stop();
  const ia = recA.encode(outA, DUR), ib = recB.encode(outB, DUR);
  recA.cleanup(); recB.cleanup();
  const rep = { seg: 'S3', DUR, A: ia, B: ib, finalLlm, samples };
  if (process.env.LIVE_REPORT) fs.writeFileSync(process.env.LIVE_REPORT, JSON.stringify(rep, null, 1));
  console.log(JSON.stringify({ seg: 'S3', A: ia, B: ib, finalLlm }));
} catch (e) { console.error(String(e.message).slice(0, 400)); await A.screenshot({ path: path.join(work, 'live-fail-A.png') }).catch(() => {}); await B.screenshot({ path: path.join(work, 'live-fail-B.png') }).catch(() => {}); throw e; }
finally { await b.close(); }
