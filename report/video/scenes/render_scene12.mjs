import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const require = createRequire(import.meta.url);
const { chromium } = require('/Users/polalabear/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright-core');

const CHROME_PATH = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const FFMPEG_PATH = '/Users/polalabear/amidst/.venv/lib/python3.12/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1';

const CWD = process.cwd();
const HTML_PATH = path.join(CWD, 'scene12.html');
const FRAMES_DIR = path.join(CWD, 'frames');
const OUTPUT_MP4 = path.join(CWD, 'scene12.mp4');

const TOTAL_FRAMES = 750; // 25.0s @ 30fps
const FRAMES_ONLY = process.argv.includes('--frames-only');

async function renderFrames() {
  fs.rmSync(FRAMES_DIR, { recursive: true, force: true });
  fs.mkdirSync(FRAMES_DIR, { recursive: true });

  const browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: [
      '--no-sandbox',
      '--disable-setuid-sandbox',
      '--disable-dev-shm-usage',
      '--font-render-hinting=none',
    ],
  });

  try {
    const context = await browser.newContext({
      viewport: { width: 1920, height: 1080 },
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();
    await page.goto(pathToFileURL(HTML_PATH).href, { waitUntil: 'load' });
    await page.evaluate(() => document.fonts.ready);

    const t0 = Date.now();
    for (let f = 0; f < TOTAL_FRAMES; f++) {
      await page.evaluate((idx) => window.__renderFrame(idx), f);
      const outPath = path.join(FRAMES_DIR, `frame_${String(f).padStart(4, '0')}.jpg`);
      await page.screenshot({
        path: outPath,
        type: 'jpeg',
        quality: 94,
      });
      if ((f + 1) % 150 === 0 || f === TOTAL_FRAMES - 1) {
        const elapsed = ((Date.now() - t0) / 1000).toFixed(1);
        console.log(`Rendered ${f + 1}/${TOTAL_FRAMES} frames (${elapsed}s)`);
      }
    }
  } finally {
    await browser.close();
  }
}

function encodeVideo() {
  console.log('Encoding scene12.mp4 with ffmpeg...');
  execFileSync(
    FFMPEG_PATH,
    [
      '-y',
      '-framerate', '30',
      '-i', path.join(FRAMES_DIR, 'frame_%04d.jpg'),
      '-c:v', 'libx264',
      '-crf', '17',
      '-pix_fmt', 'yuv420p',
      '-an',
      OUTPUT_MP4,
    ],
    { stdio: 'inherit' }
  );

  // Immediately delete frames/ to keep disk usage minimal
  fs.rmSync(FRAMES_DIR, { recursive: true, force: true });
  console.log(`Done! Saved ${OUTPUT_MP4} and deleted frames/.`);
}

async function main() {
  await renderFrames();
  if (!FRAMES_ONLY) {
    encodeVideo();
  } else {
    console.log('Frames rendered (--frames-only mode).');
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
