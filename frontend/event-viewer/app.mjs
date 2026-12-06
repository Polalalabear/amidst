import { acceptViewMessage, parseEmbed, clampFrame, formatTime, mediaUrl, planTick, SPEEDS, createSpeedMeter, formatSpeedNote, stampParts, stepFrame, virtualTime, cameraStatus, MISSING_TEXT } from './sync.mjs';
import { layoutRects, pickFocusCamera, readStoredLayout, writeStoredLayout, parseLayoutParams, normalizeLayout, GAP } from './layout.mjs';

const $ = (id) => document.getElementById(id);
const cache = new Map();
const meter = createSpeedMeter();
const state = { epoch: 0, run: null, frame: 0, playing: false, nextDue: 0, skipped: 0, stalls: 0, shown: -1, target: 0, speed: 1, layout: 'grid', tracked: null, selected: null, laidOut: false };
const ANIM_MS = 200;

// 第一行（鏡頭＋虛擬時間）單純模式也顯示；第二行（經過秒數、時鐘標示）只在系統模式。
function setCap(cap, parts) {
  cap.textContent = parts.main;
  if (parts.sub) { const sub = document.createElement('span'); sub.className = 'sub'; sub.textContent = parts.sub; cap.append(sub); }
}

function load(runKey, camera, index) {
  const url = mediaUrl(runKey, camera, index);
  if (!cache.has(url)) {
    // 用 load 事件而非 decode()：隱藏分頁中 decode() 可能永不結束。
    const img = new Image();
    const entry = { img, ok: null, done: null };
    entry.done = new Promise(resolve => {
      const settle = ok => {
        entry.ok = ok;
        img.onload = img.onerror = null;
        resolve(ok);
      };
      img.onload = () => settle(true);
      img.onerror = () => settle(false);
    });
    cache.set(url, entry);
    img.src = url;
  }
  return cache.get(url);
}

function framesReady(index) {
  const run = state.run;
  // 已載入完成（成功或失敗）即可換格；沒有影片的鏡頭（ok === false）顯示「無畫面」，不拖住其他鏡頭。
  return run.cameras.every((cam) => load(run.key, cam, index).ok !== null);
}

function prefetch(from) {
  const run = state.run;
  for (let i = from; i < Math.min(from + 15, run.frames); i++) run.cameras.forEach((c) => load(run.key, c, i));
  if (cache.size > run.cameras.length * 60) {
    for (const key of [...cache.keys()].slice(0, run.cameras.length * 20)) cache.delete(key);
  }
}

function show(index) {
  const run = state.run;
  run.cameras.forEach((cam) => {
    $(`img-${cam}`).src = mediaUrl(run.key, cam, index);
    setCap($(`cap-${cam}`), stampParts(cam, index, run.fps, run.clock));
  });
  state.frame = index;
  if (state.playing) meter.record(index, run.fps, performance.now());
  showSpeedNote();
  state.shown = index;
  state.target = index;
  $('scrub').value = index;
  const vt = virtualTime(index, run.fps, run.clock);
  $('clock').textContent = vt ? `${vt.text}（${vt.tz}） · +${formatTime(index, run.fps)}` : `UNKNOWN · +${formatTime(index, run.fps)}`;
  $('frameno').textContent = `frame ${index} / ${run.frames - 1}`;
  $('stats').textContent = `跳格 ${state.skipped}｜停滯 ${state.stalls}`;
  prefetch(index + 1);
}

// 跳到任意格：等所有鏡頭的同一格都解碼完才一起換，避免畫面錯位。
async function seek(index) {
  const run = state.run;
  const target = clampFrame(index, run.frames);
  state.target = target;
  await Promise.all(run.cameras.map((c) => load(run.key, c, target).done));
  if (state.run === run && state.target === target && framesReady(target)) show(target);
}

function showSpeedNote() { $('speednote').textContent = formatSpeedNote(state.speed, state.playing ? meter.actual(performance.now()) : null); }

function setPlaying(on) {
  meter.reset();
  state.playing = on;
  $('play').textContent = on ? '暫停' : '播放';
  if (on) state.nextDue = performance.now();
  showSpeedNote();
}

function tick(now) {
  if (state.playing) {
    const run = state.run;
    const next = Math.min(state.frame + 1, run.frames - 1);
    prefetch(next);
    const plan = planTick({ now, nextDue: state.nextDue, frame: state.frame, total: run.frames, fps: run.fps, ready: framesReady(next), speed: state.speed });
    if (plan.action === 'end') setPlaying(false);
    else if (plan.action === 'stall') { state.stalls++; showSpeedNote(); $('stats').textContent = `跳格 ${state.skipped}｜停滯 ${state.stalls}`; }
    else if (plan.action === 'advance') { state.nextDue = plan.nextDue; show(plan.frame); }
  }
}

// 依目前視窗與版面模式重算每格位置；切換版面或換主鏡頭時才加 200 ms 過場，縮放視窗時即時重排。播放與 show() 不受影響。
function fitNow(animate = false) {
  const run = state.run, main = document.querySelector('main'), grid = $('grid');
  if (!run || !main || run.status !== 'OK') return;
  const cs = getComputedStyle(main);
  const w = main.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
  const h = main.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
  const pick = pickFocusCamera(run.cameras, state.tracked, state.selected);
  const L = layoutRects(state.layout, run.cameras, pick.camera, w, h, GAP);
  grid.dataset.layout = state.layout;
  grid.dataset.cols = String(L.grid.cols); grid.dataset.rows = String(L.grid.rows);
  grid.style.width = `${w}px`; grid.style.height = `${h}px`;
  if (animate && state.laidOut) { grid.classList.add('animate'); clearTimeout(fitNow.t); fitNow.t = setTimeout(() => grid.classList.remove('animate'), ANIM_MS + 50); }
  for (const cam of run.cameras) {
    const fig = $(`fig-${cam}`), r = L.rects[cam];
    if (!fig || !r) continue;
    Object.assign(fig.style, { left: `${r.x}px`, top: `${r.y}px`, width: `${r.width}px`, height: `${r.height}px` });
    fig.dataset.focus = cam === L.focus ? 'main' : '';
    fig.classList.toggle('selected', cam === state.selected);
  }
  const banner = $('focus-banner');
  banner.hidden = !L.banner;
  if (L.banner) {
    Object.assign(banner.style, { left: `${L.banner.x}px`, top: `${L.banner.y}px`, width: `${L.banner.width}px`, height: `${L.banner.height}px` });
    banner.textContent = `${pick.source === 'tracking' ? '追蹤中' : pick.source === 'selected' ? '已選取' : '主畫面（預設）'}：${pick.camera}`;
  }
  document.querySelectorAll('#layout-toggle button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.layout === state.layout)));
  state.laidOut = true;
}

function setLayout(mode) {
  const m = normalizeLayout(mode);
  if (!m || m === state.layout) return;
  state.layout = m;
  writeStoredLayout(safeStorage(), m);
  fitNow(true);
}

function selectCamera(cam) {
  state.selected = cam;
  fitNow(true);
}

function safeStorage() { try { return window.localStorage; } catch { return null; } }

function setCameraStatus(fig, miss, loaded) {
  fig.dataset.status = cameraStatus(loaded);
  miss.hidden = loaded !== false;
}

function buildGrid(run) {
  const grid = $('grid');
  grid.className = '';
  const banner = document.createElement('div');
  banner.id = 'focus-banner'; banner.hidden = true;
  grid.replaceChildren(banner, ...run.cameras.map((cam) => {
    const fig = document.createElement('figure');
    fig.id = `fig-${cam}`; fig.dataset.camera = cam; fig.dataset.status = 'PENDING';
    const img = document.createElement('img');
    img.id = `img-${cam}`;
    img.alt = cam;
    const miss = document.createElement('div');
    miss.id = `miss-${cam}`; miss.className = 'missing'; miss.hidden = true; miss.textContent = MISSING_TEXT;
    img.addEventListener('load', () => setCameraStatus(fig, miss, true));
    img.addEventListener('error', () => setCameraStatus(fig, miss, false));
    const cap = document.createElement('figcaption');
    cap.id = `cap-${cam}`;
    setCap(cap, stampParts(cam, null, run.fps, run.clock));
    fig.addEventListener('click', () => selectCamera(cam));
    fig.append(img, miss, cap);
    return fig;
  }));
  fitNow();
}

async function selectRun(run) {
  setPlaying(false);
  cache.clear();
  state.epoch++;
  state.run = run;
  state.skipped = 0; state.stalls = 0; state.shown = -1;
  state.tracked = parseLayoutParams(location.search, run.cameras).track;
  state.selected = null; state.laidOut = false;
  const bad = run.status !== 'OK';
  $('unavailable').hidden = !bad;
  $('grid').hidden = bad;
  $('runinfo').textContent = `${run.label}｜run ${run.runId}｜${run.fps} fps｜${run.frames} 格｜${run.cameras.join('、')}`;
  for (const id of ['prev', 'next', 'play', 'scrub', 'speed']) $(id).disabled = bad;
  if (bad) {
    $('unavailable').textContent = `UNAVAILABLE：${run.label} 的 safe 影像驗證未通過（${run.code}）。不顯示任何畫面。`;
    return;
  }
  buildGrid(run);
  $('scrub').max = run.frames - 1;
  await seek(0);
}

async function main() {
  let runs;
  try {
    runs = await (await fetch('/api/runs')).json();
  } catch {
    $('unavailable').hidden = false;
    $('unavailable').textContent = 'UNAVAILABLE：無法連線到本機 server。';
    return;
  }
  const sel = $('run');
  runs.forEach((r, i) => sel.add(new Option(`${r.key}${r.status === 'OK' ? '' : '（UNAVAILABLE）'}`, i)));
  const embed = parseEmbed(location.search, runs.map((r) => r.key));
  const setView = (view) => {
    document.body.classList.toggle('view-simple', view === 'simple');
    $('simple-notice').hidden = view !== 'simple';
  };
  document.body.classList.toggle('embed', embed.embed);
  setView(embed.embed ? embed.view : 'system');
  if (embed.embed) {
    window.addEventListener('message', (e) => { const v = acceptViewMessage(e, window.parent); if (v) setView(v); });
  }
  const lp = parseLayoutParams(location.search, []);
  state.layout = lp.layout ?? readStoredLayout(safeStorage());
  document.querySelectorAll('#layout-toggle button').forEach((b) => { b.onclick = () => setLayout(b.dataset.layout); });
  const speedSel = $('speed');
  for (const v of SPEEDS) speedSel.add(new Option(`${v}×`, String(v)));
  speedSel.onchange = () => { state.speed = SPEEDS.includes(Number(speedSel.value)) ? Number(speedSel.value) : 1; state.nextDue = performance.now(); meter.reset(); showSpeedNote(); };
  sel.onchange = () => selectRun(runs[Number(sel.value)]);
  $('play').onclick = () => {
    if (state.playing) return setPlaying(false);
    if (state.frame >= state.run.frames - 1) {
      // 重播要等首格就緒；等待期間若已換 run（或重選），晚到的回呼不得啟動另一段錄影。
      const run = state.run, epoch = state.epoch;
      seek(0).then(() => { if (state.run === run && state.epoch === epoch && state.target === 0) setPlaying(true); });
    }
    else setPlaying(true);
  };
  $('prev').onclick = () => { setPlaying(false); seek(stepFrame(state.target, -1, state.run.frames)); };
  $('next').onclick = () => { setPlaying(false); seek(stepFrame(state.target, 1, state.run.frames)); };
  $('scrub').oninput = (e) => { setPlaying(false); seek(Number(e.target.value)); };
  window.addEventListener('keydown', (e) => {
    if (e.target.tagName === 'SELECT' || !state.run || state.run.status !== 'OK') return;
    if (e.code === 'Space') { e.preventDefault(); $('play').click(); }
    else if (e.key === 'ArrowLeft') $('prev').click();
    else if (e.key === 'ArrowRight') $('next').click();
  });
  const first = embed.embed && embed.run ? runs.findIndex((r) => r.key === embed.run) : 0;
  sel.value = String(first);
  await selectRun(runs[first]);
  setInterval(() => tick(performance.now()), 40);
}

window.addEventListener('resize', () => fitNow());
if (typeof ResizeObserver === 'function') new ResizeObserver(() => fitNow()).observe(document.querySelector('main'));
main();
