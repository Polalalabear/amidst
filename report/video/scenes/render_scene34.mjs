import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PLAYWRIGHT_BASE = '/Users/polalabear/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/';
const CHROME_PATH = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const FFMPEG_PATH = '/Users/polalabear/amidst/.venv/lib/python3.12/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1';

const require = createRequire(PLAYWRIGHT_BASE);
const { chromium } = require('playwright-core');

const TOTAL_FRAMES = 1200; // 40.0s @ 30fps
const WIDTH = 1920;
const HEIGHT = 1080;

const htmlPath = path.join(__dirname, 'scene34.html');
const framesDir = path.join(__dirname, 'frames');
const outMp4 = path.join(__dirname, 'scene34.mp4');

async function main() {
  const startArg = process.argv.find((a) => a.startsWith('--start='));
  const endArg = process.argv.find((a) => a.startsWith('--end='));
  const startFrame = startArg ? parseInt(startArg.split('=')[1], 10) : 0;
  const endFrame = endArg ? parseInt(endArg.split('=')[1], 10) : TOTAL_FRAMES;

  if (!startArg && !endArg) {
    fs.rmSync(framesDir, { recursive: true, force: true });
  }
  fs.mkdirSync(framesDir, { recursive: true });

  console.log(`Launching headless Chrome for frames ${startFrame}..${endFrame - 1} (${WIDTH}x${HEIGHT} @ 30fps)...`);
  const browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: [
      '--no-sandbox',
      '--disable-setuid-sandbox',
      '--disable-dev-shm-usage',
      '--disable-gpu-sandbox',
      `--window-size=${WIDTH},${HEIGHT}`
    ]
  });

  try {
    const context = await browser.newContext({
      viewport: { width: WIDTH, height: HEIGHT },
      deviceScaleFactor: 1
    });
    const page = await context.newPage();

    const fileUrl = pathToFileURL(htmlPath).href;
    await page.goto(fileUrl, { waitUntil: 'load' });
    await page.evaluate(() => document.fonts.ready);

    const t0 = Date.now();
    for (let i = startFrame; i < endFrame; i++) {
      await page.evaluate((frameIdx) => {
        window.__renderFrame(frameIdx);
      }, i);

      const frameFile = path.join(framesDir, `frame_${String(i).padStart(4, '0')}.jpg`);
      await page.screenshot({
        path: frameFile,
        type: 'jpeg',
        quality: 92
      });

      if ((i + 1) % 120 === 0 || i === TOTAL_FRAMES - 1) {
        const elapsed = ((Date.now() - t0) / 1000).toFixed(1);
        console.log(`Rendered ${i + 1}/${TOTAL_FRAMES} frames (${elapsed}s)`);
      }
    }
  } finally {
    await browser.close();
  }

  if (process.argv.includes('--frames-only')) {
    console.log('Frames rendered (--frames-only set). Skipping ffmpeg.');
    return;
  }

  console.log('Encoding scene34.mp4 with ffmpeg...');
  execFileSync(
    FFMPEG_PATH,
    [
      '-y',
      '-framerate', '30',
      '-i', path.join(framesDir, 'frame_%04d.jpg'),
      '-c:v', 'libx264',
      '-crf', '17',
      '-pix_fmt', 'yuv420p',
      outMp4
    ],
    { stdio: 'inherit' }
  );

  // Immediately delete frames/ directory to save disk space
  fs.rmSync(framesDir, { recursive: true, force: true });
  const stat = fs.statSync(outMp4);
  console.log(`Done! Output: ${outMp4} (${(stat.size / (1024 * 1024)).toFixed(2)} MB). Deleted frames/.`);
}

main().catch((err) => {
  console.error(err);
  // Ensure frames/ is cleaned up on error too
  try {
    fs.rmSync(framesDir, { recursive: true, force: true });
  } catch {}
  process.exit(1);
});
