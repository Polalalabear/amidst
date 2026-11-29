// Segment S2: the recorded workbench (8785, B4-1-8CAM), 75 s. Real UI, scripted like a person using a mouse.
// Usage: node record_workbench.mjs <out.mp4> [workdir]    Env: WORKBENCH_URL (default http://localhost:8785/workbench-v2/)
// Query is the fixed-phrase parser ("固定句型"), rule mode, zero model calls.
import path from 'path';
import { launch, Recorder, addCursor, moveTo, clickAt, typeHuman, centerOf, sleep } from './tools/rec.mjs';

const [out, work = process.env.VIDEO_WORK || '/tmp/amidst-video-work'] = process.argv.slice(2);
const URL = process.env.WORKBENCH_URL || 'http://localhost:8785/workbench-v2/';
const DUR = 75;
const QUERY = '找紅衣的人 14:10:00 到 14:10:10';

const b = await launch();
const page = await b.newPage({ viewport: { width: 1920, height: 1080 } });
if (!process.env.NOCURSOR) await addCursor(page);
const bad = [];
page.on('pageerror', e => bad.push('pageerror ' + e.message));
page.on('response', r => { if (r.status() >= 400 && !/favicon/.test(r.url())) bad.push(r.status() + ' ' + r.url()); });
try {
  // set-up (not recorded): cover -> enter -> 查找 -> data source B4-1-8CAM
  await page.goto(URL, { waitUntil: 'load' }); await page.waitForTimeout(1500);
  await page.getByText('進入系統').click(); await page.waitForTimeout(1200);
  await page.getByText('開始 →').first().click(); await page.waitForTimeout(2000);
  await page.locator('#ui-run-select').selectOption({ index: 4 }); await page.waitForTimeout(4500);
  await page.mouse.move(900, 560);

  const rec = new Recorder(page, path.join(work, 'frames-wb'));
  await rec.start();
  // 0-15 s: one sentence query
  await rec.until(0.6);
  await moveTo(page, 1471, 34, 1100);                         // hover the "搜尋 ⌘K" button, then use the shortcut
  await sleep(300); await page.keyboard.press('Meta+k'); await sleep(900);
  if (!await page.evaluate(() => document.activeElement && document.activeElement.tagName === 'INPUT')) throw new Error('spotlight did not open');
  await rec.until(3.0);
  await typeHuman(page, QUERY, 105);
  await rec.until(8.5); if (process.env.DEBUG_SHOTS) await page.screenshot({ path: path.join(work, 'dbg-typed.png') });
  await rec.until(9.0);
  await page.keyboard.press('Enter');                       // the pinned build lands on the 8-camera wall first
  await rec.until(12.2);
  await clickAt(page, 153, 31, 900);                        // 查找 tab: the three matching frames
  await rec.until(17.0);
  await moveTo(page, 880, 457, 1300);                       // 追蹤這筆結果 on the first card
  await rec.until(19.0);
  await page.mouse.down(); await sleep(70); await page.mouse.up();
  await rec.until(26.0);
  const play = await centerOf(page.locator('button:visible', { hasText: '▶' }).first());
  await clickAt(page, play.x, play.y, 1500);
  await rec.until(35.0);
  const multi = await centerOf(page.getByText('多畫面', { exact: true }).first());
  await clickAt(page, multi.x, multi.y, 1300);
  await rec.until(42.0);
  await moveTo(page, 700, 994, 1400);                       // point at the timeline gaps
  await rec.until(51.0);
  await moveTo(page, 1680, 500, 1400);                      // floor plan with the guessed route
  await rec.until(58.0);
  const d3 = await centerOf(page.getByText('3D 場景', { exact: true }).first());
  await clickAt(page, d3.x, d3.y, 900);
  await rec.until(64.0);
  const ev = await centerOf(page.getByText('回看證據', { exact: true }).first());
  await clickAt(page, ev.x, ev.y, 1500);
  await rec.until(67.0);
  await moveTo(page, 1720, 520, 900);
  for (let i = 0; i < 10; i++) { await page.mouse.wheel(0, 140); await sleep(600); }
  await rec.until(DUR);
  await rec.stop();
  const info = rec.encode(out, DUR);
  rec.cleanup();
  console.log(JSON.stringify({ seg: 'S2', ...info, out, bad }));
} catch (e) { await page.screenshot({ path: path.join(work, 'wb-fail.png') }).catch(() => {}); console.error(e.message.slice(0,300), bad); throw e; } finally { await b.close(); }
