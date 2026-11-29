// Deterministic frame renderer for f(frame) pages: node render_frames.mjs <page.html> <out.mp4> [workdir] [firstFrame lastFrame]
// Calls window.__renderFrame(n) for n in [first,last), screenshots each as JPEG, encodes 30 fps CFR H.264, deletes the frames.
import fs from 'fs'; import path from 'path'; import { spawnSync } from 'child_process';
import { launch, FFMPEG } from './tools/rec.mjs';
const [html, out, work = process.env.VIDEO_WORK || '/tmp/amidst-video-work', f0, f1] = process.argv.slice(2);
const b = await launch(); const page = await b.newPage({ viewport: { width: 1920, height: 1080 } });
await page.goto('file://' + path.resolve(html)); await page.waitForTimeout(400);
const total = await page.evaluate(() => window.__frames); const a = Number(f0 ?? 0), z = Number(f1 ?? total);
const dir = path.join(work, 'rf-' + path.basename(out, '.mp4')); fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
for (let n = a; n < z; n++) { await page.evaluate(n => window.__renderFrame(n), n); await page.screenshot({ path: `${dir}/f${String(n - a).padStart(5, '0')}.jpg`, type: 'jpeg', quality: 92 }); }
await b.close();
const r = spawnSync(FFMPEG, ['-y', '-loglevel', 'error', '-framerate', '30', '-i', `${dir}/f%05d.jpg`, '-vf', 'format=yuv420p', '-c:v', 'libx264', '-crf', '17', '-r', '30', out], { stdio: 'inherit' });
fs.rmSync(dir, { recursive: true, force: true }); if (r.status) throw new Error('encode failed');
console.log(JSON.stringify({ out, frames: z - a }));
