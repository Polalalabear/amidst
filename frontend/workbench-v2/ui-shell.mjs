// Legacy boundary: this module reaches the old workbench ONLY through ctx.legacy (built in one block in app.mjs).
// Deleting the old screens = delete that block and the engine DOM in index.html.
// Front desk for the redesigned workbench (docs/agents/WORKBENCH_V2_Q1Q5_DESIGN.md): cover → chooser → case1 查找 / case2 追蹤 /
// case3 查看. Presentation only. Every figure on screen comes from the store (API responses and view models built by
// the existing models); the engine DOM in index.html keeps running underneath and is hidden. No inference inputs.
import {
  CASES, NOT_MEASURED, SEARCH_STAGES, TRACK_STAGES,
  loadSettings, readJson, writeJson, SNAPSHOT_KEY, EVENTLOG_KEY, pushEvent, normalizeLog,
  validateSearchForm, validateTrackForm, trackWindow, wallClockText, classDisplay, filterClasses, colorDisplay,
  stagesModel, wallCards, cardChips, cameraTimeline, firstObservedSegmentUs, blindShare, floorPlan, trackStateChip, trackJournal,
  parseRoute, nextAfterCover, blindReacquire, reacquireMarker, stagePlan, classGroups, featuredClasses, CAMERA_COUNT_NOTE, timeRangeText, homeScreen, mergeFlicker, JOURNAL_MERGE_GAP_US, startPlaceholder, endPlaceholder, recordingWindow,
  multiTiles, manualCandidates, manualSelectionSupported, agentSummaryText,
} from './ui-model.mjs';
import {ZOOM_LEVELS, ZOOM_STORAGE_KEY, normalizeZoom, wallColumns} from './ui-zoom-model.mjs';
import {PLAIN, cameraName, plainState, gapNote, lostNote, pendingNote, gapLiveNote, lostLiveNote, planHeadText, reacquiredText, speedNoteText, techSummary} from './ui-present.mjs';
import {countsFromSearch, HISTORY_LIMIT} from './admin-overview-model.mjs';
import {createPhaseStore, progressPercent} from './search-phase-model.mjs';
import {createCoverShader} from './cover-shader.mjs';
import {sourcePresentation} from './q-tokens.mjs';
import {resolveCardImageSrc, resolveFrameImageSrc} from './core-media.mjs';
import {canPlay} from './q-playback.mjs';
import {stepUs} from './q-time.mjs';
import {
  AUTO_SEED_LABEL, trackClassSupport, reasonChips, buildCoreTrackingViewModel, SUPPORTED_SPEEDS, ERROR_TEXT, trackRefusalText, setRefusalFeedback,
} from './core-search-track-model.mjs';
import {eventDisplayName} from './event-names.mjs';
import {planFromParse, spotlightPlaybackStart} from './nl-spotlight-model.mjs';
import {placeName, nameTitle} from './place-names.mjs';
import {agentSwitchView} from './agent-switch-model.mjs';
import {mountSpotlight} from './nl-spotlight-view.mjs';
import {mountUiScene3dPanel} from './ui-scene3d-panel.mjs';
import {createTargetBoxSource, createBoxLayer} from './ui-target-box.mjs';
import {mountReviewPanel} from './ui-review-panel.mjs';
import {EVENTS, parseConfig, available, embedSrc, pageUrl, modeOf, B05B_RECORDING_ID} from './event-menu.mjs';

// Same range the player uses (app.mjs playbackBounds); kept here so this module does not import the composition root.
const playbackBounds = s => s.coreTrackResponse ? [s.coreTrackResponse.resolved_time?.source_range_us?.[0] ?? 0, s.coreTrackResponse.as_of_us] : [0, s.activeRun?.clock_mapping?.source_duration_us ?? 0];

const NS = 'http://www.w3.org/2000/svg';
const MEDIA = /^\/api\/controlled_scene_media\?token=[A-Za-z0-9_-]{43}$/;
const ARROW_STEPS = new Map([['ArrowLeft', -1], ['ArrowDown', -1], ['ArrowRight', 1], ['ArrowUp', 1]]);

// One in-flight frame request per image slot, always for the newest wanted frame. The previous picture stays on screen while the next
// one loads, so playback never blinks to empty and a slow response is never thrown away because the playhead already moved on.
// D147-3: snap a playhead time to the source frame it shows (the run's declared per-camera frame grid), so scrubbing or playing inside one
// frame never asks for a new picture. Without a usable grid the time is returned unchanged.
export function frameTUs(run, cameraId, t) {
  const per = run?.sampling?.per_camera?.find(c => c?.camera_id === cameraId) ?? run?.sampling?.per_camera?.[0], step = per?.source_frame_interval_us;
  if (!Number.isSafeInteger(t) || !Number.isSafeInteger(step) || step <= 0) return t;
  const origin = Number.isSafeInteger(per.index_grid_origin_frame) ? per.index_grid_origin_frame * step : 0;
  return t < origin ? t : origin + Math.floor((t - origin) / step) * step;
}
// Swap a frame picture without ever leaving the element mid-load: the new URL is fetched on a detached image first and only assigned once it
// is available, so the visible <img> keeps the previous picture (complete, naturalWidth>0) until the new one can be painted at once.
export function showFrameImage(img, url) {
  if (img.getAttribute('src') === url) { img.dataset.want = url; return; }
  if (img.dataset.want === url) return;   // already preloading this URL (paintStage runs on every tick)
  img.dataset.want = url;
  const pre = new Image(), apply = () => { if (img.dataset.want === url) img.src = url; };
  pre.onload = apply; pre.onerror = apply; pre.src = url;
}
export function createFrameLoader(fetchFrame, apply) {
  let inflight = false, want = null, dead = false;
  const pump = () => {
    if (dead || inflight || !want) return; const w = want; want = null; inflight = true;
    Promise.resolve().then(() => fetchFrame(w)).catch(() => null).then(url => { inflight = false; if (!dead) apply(url ?? null, w); pump(); });
  };
  return {request(w) { want = w; pump(); }, cancel() { want = null; }, dispose() { dead = true; want = null; }};
}

function bindTimelinePointer(row, scrub, seek) {
  let pointer = null;
  const seekAt = clientX => {
    const {left, width} = row.getBoundingClientRect();
    const start = Number(scrub.min), end = Number(scrub.max);
    if (width <= 0 || end <= start) return;
    const fraction = Math.max(0, Math.min(1, (clientX - left) / width));
    seek(start + Math.round(fraction * (end - start)));
  };
  row.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0 || pointer !== null) return;
    event.preventDefault();
    pointer = event.pointerId;
    row.setPointerCapture(pointer);
    scrub.focus({preventScroll: true});
    seekAt(event.clientX);
  });
  row.addEventListener('pointermove', event => {
    if (event.pointerId === pointer) seekAt(event.clientX);
  });
  row.addEventListener('pointerup', event => {
    if (event.pointerId === pointer) seekAt(event.clientX);
  });
  const clear = event => {
    if (event.pointerId === pointer) pointer = null;
  };
  row.addEventListener('pointercancel', clear);
  row.addEventListener('lostpointercapture', clear);
}

export function mountUi(ctx) {
  const {store, root = document, url = root.baseURI ?? 'http://localhost/', storage = null, synthetic = false, mediaResolver = null} = ctx;
  const host = root.querySelector('#ui-v1');
  if (!host) return {destroy() {}};
  const doc = host.ownerDocument;
  const el = (tag, text, cls, attrs) => { const n = doc.createElement(tag); if (text !== undefined && text !== null) n.textContent = text; if (cls) n.className = cls; if (attrs) for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); return n; };
  const svg = (tag, attrs = {}) => { const n = doc.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v)); return n; };
  const boxSource = createTargetBoxSource({api: ctx.api, onUpdate: () => repaintBoxes()});   // #771: selected-detection boxes (source observations)
  const cfg = parseConfig(new URL(url).search);
  let settings = loadSettings(storage);
  // D139: presentation mode is on by default for the front desk; ?present=0 or the admin setting turns it off.
  const presentOn = () => settings.presentationMode !== false && new URL(url).searchParams.get('present') !== '0';
  const runIndex = run => Math.max(0, (store.getState().bootstrap?.runs ?? []).findIndex(r => r.run_id === run?.run_id));
  const stateWord = code => presentOn() ? plainState(code) : code;
  const route = parseRoute(new URL(url).search, settings);
  const coreDeepLink = ['search', 'track-single', 'track-multi', 'blind'].includes(new URL(url).searchParams.get('screen'));
  let trackStopped = false;
  const phase = createPhaseStore();
  const disposers = [];
  let screen = 'cover', queryOpen = false, destroyed = false, lightbox = null;
  let reviewPanel = null;
  let firstLockUs = null;
  let search = {startedAt: 0, lastForm: null, logged: null}, track = {startedAt: 0, lastForm: null, logged: null, segKey: null};
  let snapshot = readJson(storage, SNAPSHOT_KEY, {}) ?? {};
  let eventLog = normalizeLog(readJson(storage, EVENTLOG_KEY, []));

  // ---- persistence shared with the admin page ---------------------------------------------------------------------
  const saveSnapshot = patch => { snapshot = {...snapshot, ...patch, at: Date.now()}; writeJson(storage, SNAPSHOT_KEY, snapshot); };
  const logEvent = (text, state) => { eventLog = pushEvent(eventLog, {at: Date.now(), text, state}); writeJson(storage, EVENTLOG_KEY, eventLog); };
  const pushHistory = (key, ms) => { const h = {lock: [], find: [], ...(snapshot.history ?? {})}; h[key] = [...h[key], Math.round(ms)].slice(-HISTORY_LIMIT); saveSnapshot({history: h}); };
  const runIds = () => { const r = store.getState().activeRun; return r ? {sceneId: r.scene_id, runId: r.run_id} : {}; };

  // ---- skeleton ---------------------------------------------------------------------------------------------------
  host.replaceChildren();
  host.dataset.screen = 'cover';
  const cover = el('section', undefined, 'ui-layer ui-cover'), choose = el('section', undefined, 'ui-layer ui-choose');
  const top = el('header', undefined, 'ui-top'), screens = el('main', undefined, 'ui-screens');
  const sCase1 = el('section', undefined, 'ui-screen'), sCase2 = el('section', undefined, 'ui-screen'), sCase3 = el('section', undefined, 'ui-screen');
  sCase1.id = 'ui-case1'; sCase2.id = 'ui-case2'; sCase3.id = 'ui-case3'; cover.id = 'ui-cover'; choose.id = 'ui-choose';
  const qWin1 = el('aside', undefined, 'ui-float'), qWin2 = el('aside', undefined, 'ui-float');
  qWin1.id = 'ui-q-search'; qWin2.id = 'ui-q-track';
  screens.append(sCase1, sCase2, sCase3);
  const workspace = el('div', undefined, 'ui-workspace');
  workspace.append(screens);
  host.append(cover, choose, top, workspace, qWin1, qWin2);

  // ---- cover + chooser --------------------------------------------------------------------------------------------
  const backstage = el('a', '後台', 'ui-pill-link ui-admin-link', {href: 'admin.html'});
  const coverBar = el('div', undefined, 'ui-cover-bar'); coverBar.append(el('span'), backstage);
  const coverBody = el('div', undefined, 'ui-cover-body');
  const enter = el('button', '進入系統 →', 'ui-btn ui-btn-light ui-rise ui-d4', {type: 'button'}); enter.id = 'ui-enter';
  coverBody.append(el('span', '多鏡頭查找與追蹤', 'ui-kicker ui-rise ui-d1'), el('h1', 'Amidst', 'ui-hero ui-rise ui-d2'),
    el('p', 'Agentic 驅動之智慧監控數位孿生系統', 'ui-tagline ui-rise ui-d3'),
    el('p', '輸入時間、地點或特徵，系統幫你找出畫面；鎖定之後，鏡頭會自動切換。', 'ui-lede ui-rise ui-d3'), enter);
  cover.append(el('span', undefined, 'ui-glow'), coverBar, coverBody);
  // #863: WebGL background only while the cover is shown; falls back to .ui-glow when WebGL is unavailable.
  const coverShader = createCoverShader({host: cover}); disposers.push(() => coverShader.destroy());
  const chooseBody = el('div', undefined, 'ui-choose-body'), cards = el('div', undefined, 'ui-choose-cards');
  for (const c of CASES) {
    const a = el('button', undefined, 'ui-choice', {type: 'button', 'data-case': c.id});
    a.append(el('span', c.no, 'ui-mono ui-muted'), el('span', c.title, 'ui-choice-title'), el('span', c.blurb, 'ui-choice-blurb'), el('span', '開始 →', 'ui-accent ui-choice-go'));
    a.addEventListener('click', () => go(c.id));
    cards.append(a);
  }
  const back = el('button', '← 回封面', 'ui-linkbtn', {type: 'button'}); back.id = 'ui-back-cover'; back.addEventListener('click', () => go('cover'));
  chooseBody.append(el('h2', '要做什麼？', 'ui-h2'), cards, back);
  choose.append(chooseBody);
  enter.addEventListener('click', () => { const next = nextAfterCover(settings); go(next); });

  // ---- header -----------------------------------------------------------------------------------------------------
  const burger = el('button', undefined, 'ui-burger', {type: 'button', 'aria-label': '開關查詢窗'});
  burger.append(el('span'), el('span'), el('span'));
  const brand = el('button', 'Amidst', 'ui-brand', {type: 'button'}); brand.addEventListener('click', () => go(homeScreen(settings)));
  const ctxChip = el('span', undefined, 'ui-chip-ctx'); ctxChip.id = 'ui-context';
  const progChip = el('span', undefined, 'ui-chip-prog'); progChip.id = 'ui-prog-chip'; progChip.hidden = true;
  // Mode switch (replaces the old 「追蹤新目標…」 chip): the three cover modes, always one click away.
  const fetchFrame = async w => {
    if (mediaResolver) {
      try { const r = await mediaResolver({cameraId: w.cam, currentTUs: w.t, segmentKind: w.seg ?? 'ON_CAMERA', lastObservedCameraId: null, kind: 'tracking_frame'}); if (MEDIA.test(r ?? '')) return r; } catch {}
      if (!synthetic) return null;
    }
    return resolveFrameImageSrc({cameraId: w.cam, currentTUs: w.t, segmentKind: w.seg ?? 'ON_CAMERA', includeCandidate: true, mediaResolver: null, synthetic}) ?? null;
  };
  const modeSeg = el('span', undefined, 'ui-seg ui-modes'); modeSeg.id = 'ui-modes'; modeSeg.setAttribute('role', 'tablist'); modeSeg.setAttribute('aria-label', '模式');
  const modeBtns = new Map();
  for (const c of CASES) { const b = el('button', c.title, undefined, {type: 'button', 'data-mode': c.id, role: 'tab', title: `${c.no} ${c.title}`}); b.addEventListener('click', () => go(c.id)); modeBtns.set(c.id, b); modeSeg.append(b); }
  const topLeft = el('div', undefined, 'ui-top-left'); topLeft.append(burger, brand, modeSeg, ctxChip);
  const layoutSeg = el('span', undefined, 'ui-seg'); layoutSeg.id = 'ui-layout';
  const segSingle = el('button', '單畫面', undefined, {type: 'button', 'data-layout': 'single'}), segMulti = el('button', '多畫面', undefined, {type: 'button', 'data-layout': 'multi'});
  layoutSeg.append(segSingle, segMulti);
  const badge = el('span', undefined, 'ui-badge'); badge.id = 'ui-source-badge';
  const sourceSelect = el('select', undefined, 'ui-input ui-small', {'aria-label': '資料來源'}); sourceSelect.id = 'ui-run-select';
  sourceSelect.addEventListener('change', () => selectSource(sourceSelect.value));
  let sourceKey = '';
  const integration = () => store.getState().bootstrap?.demo_integration === true;
  function selectSource(runId) {
    const run = store.getState().bootstrap?.runs?.find(r => r.run_id === runId); if (!run) return;
    const u = new URL(url); u.search = ''; u.searchParams.set('run', run.run_id); u.searchParams.set('screen', screen);
    globalThis.location?.assign?.(u.toString());
  }
  const searchBtn = el('button', '⌕ 搜尋 ⌘K', 'ui-pill-link ui-nl-open', {type: 'button', 'aria-label': '用一句話查詢（⌘K）', title: '用一句話查詢（⌘K）'}); searchBtn.id = 'ui-nl-open';
  const reviewButton = el('button', '回看證據', 'ui-pill-link', {type: 'button', 'aria-pressed': 'false'});
  reviewButton.id = 'ui-review-toggle';
  reviewButton.addEventListener('click', () => {
    const enabled = !store.getState().reviewMode;
    if (enabled) store.dispatch({type: 'PAUSE'});
    store.dispatch({type: 'SET_REVIEW_MODE', enabled});
  });
  const topRight = el('div', undefined, 'ui-top-right'); topRight.append(searchBtn, sourceSelect, progChip, layoutSeg, reviewButton, badge);
  const topAdmin = el('a', '後台', 'ui-pill-link', {href: 'admin.html'});
  topRight.append(topAdmin);
  top.append(topLeft, topRight);
  burger.addEventListener('click', () => setQuery(!queryOpen));
  for (const b of [segSingle, segMulti]) b.addEventListener('click', () => { store.dispatch({type: 'SET_PLAYBACK_MODE', value: b.dataset.layout}); });

  // ---- query windows ----------------------------------------------------------------------------------------------
  const chipBtn = (label, on, cls = '') => { const b = el('button', label, `ui-chip-btn ${cls}`.trim(), {type: 'button'}); b.setAttribute('aria-pressed', String(on)); return b; };
  // D147: camera-picture scale (display only); remembered in localStorage when it works. Text and layout are not scaled.
  let zoom = normalizeZoom((() => { try { return storage?.getItem(ZOOM_STORAGE_KEY); } catch { return null; } })());
  const zoomSelect = el('select', undefined, 'ui-input ui-small ui-zoom-select', {'aria-label': '畫面大小', title: '攝像頭畫面的大小'}); zoomSelect.id = 'ui-zoom';
  for (const z of ZOOM_LEVELS) zoomSelect.append(el('option', `${z}%`, undefined, {value: String(z)}));
  const applyZoom = () => { host.style.setProperty('--cam-zoom', String(zoom / 100)); host.style.setProperty('--wall-cols', String(wallColumns(zoom))); host.dataset.zoom = String(zoom); zoomSelect.value = String(zoom); };
  zoomSelect.addEventListener('change', () => { zoom = normalizeZoom(zoomSelect.value); try { storage?.setItem(ZOOM_STORAGE_KEY, String(zoom)); } catch {} applyZoom(); });
  topRight.prepend(zoomSelect); applyZoom();
  disposers.push(() => { host.style.removeProperty('--cam-zoom'); host.style.removeProperty('--wall-cols'); delete host.dataset.zoom; });
  // ⓘ: technical detail shown on hover / keyboard focus (CSS). Empty text → no icon.
  const info = (text, label = '技術資訊') => { if (!text) return null; const n = el('span', 'ⓘ', 'ui-info', {tabindex: '0', role: 'img', 'aria-label': `${label}：${text}`, 'data-info': text}); n.append(el('span', text, 'ui-info-pop', {role: 'tooltip'})); return n; };
  const field = (label, ...kids) => { const l = el('label', undefined, 'ui-field'); l.append(el('span', label, 'ui-label'), ...kids); return l; };
  const timeInput = (id, value, label, ph) => { const i = el('input', undefined, 'ui-input ui-mono', {type: 'text', 'aria-label': label}); i.id = id; i.value = value ?? ''; if (ph) i.placeholder = ph; return i; };

  const TRACK_REGION_ENABLED = false;   // D185: track-window location field disabled until fixed (search window unaffected)
  const searchForm = {regions: new Set(), classLabel: '', colorLabel: ''};
  const trackForm = {regions: new Set(), classLabel: '', colorLabel: ''};
  const q1 = buildQueryWindow({win: qWin1, title: '查找', form: searchForm, id: 'search', kind: 'search'});
  const q2 = buildQueryWindow({win: qWin2, title: '追蹤新目標', form: trackForm, id: 'track', kind: 'track'});

  function buildQueryWindow({win, title, form, id, kind}) {
    const card = el('div', undefined, 'ui-card ui-qcard');
    const head = el('span', undefined, 'ui-qhead'); const close = el('button', '×', 'ui-x', {type: 'button', 'aria-label': '收起查詢窗'});
    close.addEventListener('click', () => setQuery(false));
    head.append(el('span', title, 'ui-qtitle'), close);
    const regionsBox = el('div', undefined, 'ui-chips'); regionsBox.dataset.role = 'regions';
    const classBox = el('div', undefined, 'ui-chips'); classBox.dataset.role = 'classes';
    const colorBox = el('div', undefined, 'ui-chips'); colorBox.dataset.role = 'colors';
    const start = timeInput(`ui-${id}-start`, '', '開始時間', 'HH:MM:SS');
    const end = timeInput(`ui-${id}-end`, '', '結束時間', 'HH:MM:SS');
    const timeRow = el('span', undefined, 'ui-timerow');
    timeRow.append(start, el('span', '～', 'ui-faint'), end);
    const submit = el('button', kind === 'search' ? '開始查找' : '開始追蹤', 'ui-btn ui-btn-light ui-btn-block', {type: 'button'}); submit.id = `ui-${id}-submit`;
    const feedback = el('p', '', 'ui-feedback'); feedback.id = `ui-${id}-feedback`; feedback.setAttribute('role', 'status');
    const timeField = field(kind === 'search' ? '時間範圍（必填）' : '時間範圍（預設為整段錄影，可修改）', timeRow);
    const regionEnabled = kind === 'search' || TRACK_REGION_ENABLED;
    const regionField = el('div', undefined, 'ui-field'); regionField.hidden = !regionEnabled; regionField.append(el('span', kind === 'search' ? '地點' : '地點（選填）', 'ui-label'), regionsBox);
    const featField = el('div', undefined, 'ui-field'); featField.append(el('span', kind === 'track' ? '特徵（必填）' : '特徵', 'ui-label'), classBox, colorBox);
    const filterInput = el('input', undefined, 'ui-input ui-feat-search', {type: 'search', placeholder: '搜尋特徵，例如「人」「person」「bag」', 'aria-label': '搜尋特徵', autocomplete: 'off'}); filterInput.id = `ui-${id}-feat-search`;
    // 追蹤方式: native v2 control (規則 / Agent) over the store's switchMode; wording comes from agentSwitchView.
    let modeField = null, modeSync = null;
    if (kind === 'track') {
      // Single switch: off = 規則, on = Agent (disabled while the Agent is unavailable / not applicable).
      const modeToggle = el('button', undefined, 'ui-toggle', {type: 'button', role: 'switch', 'aria-checked': 'false', 'aria-label': '使用 Agent 決定換鏡'}); modeToggle.id = 'ui-track-mode';
      const modeLabel = el('span', '規則', 'ui-small'); modeLabel.id = 'ui-track-mode-label';
      const segBox = el('span', undefined, 'ui-modeswitch'); segBox.append(modeToggle, modeLabel);
      const modeNote = el('p', '', 'ui-note'); modeNote.id = 'ui-track-mode-note';
      modeToggle.addEventListener('click', () => { if (!modeToggle.disabled) store.dispatch({type: 'SET_SWITCH_MODE', value: modeToggle.getAttribute('aria-checked') === 'true' ? 'RULE_ONLY' : 'AGENT_SEQUENTIAL'}); });
      modeSync = s => {
        const v = agentSwitchView(s.activeRun, s.switchMode), on = v.effective === 'AGENT_SEQUENTIAL';
        modeToggle.setAttribute('aria-checked', String(on)); modeToggle.disabled = !v.agentEnabled; modeToggle.title = v.agentEnabled ? '' : v.note;
        modeLabel.textContent = on ? 'Agent' : '規則';
        modeNote.textContent = v.note; modeNote.dataset.tone = v.tone;
      };
      modeField = field('追蹤方式', segBox); modeField.append(modeNote);
    }
    const note = kind === 'track' ? el('p', '第一次鎖定需要掃過全部鏡頭，會顯示進度；鎖定之後換鏡頭會立即切換。', 'ui-note') : null;
    // Layout: only the feature list scrolls; head, time, place, submit and notes stay put (the button never scrolls away).
    featField.classList.add('ui-qfeat'); card.classList.add('ui-qcard-split');
    card.append(head, timeField, ...(regionEnabled ? [regionField] : []), filterInput, featField, ...(modeField ? [modeField] : []), submit, feedback);   // search stays pinned with the time fields; only the list scrolls
    if (note) card.append(note);
    const progress = el('div', undefined, 'ui-card ui-progress'); progress.id = `ui-${id}-progress`; progress.hidden = true;
    win.append(card, progress);
    const api = {modeSync, filterInput, filter: '', start, end, regionsBox, classBox, colorBox, feedback, submit, progress, form, kind, card, regionField};
    submit.addEventListener('click', () => submitQuery(api));
    filterInput.addEventListener('input', () => { api.filter = filterInput.value; renderCatalog(); });
    for (const input of [start, end]) input.addEventListener('keydown', e => { if (e.key === 'Enter') submitQuery(api); });
    return api;
  }
  function renderCatalog() {
    for (const w of [q1, q2]) w.modeSync?.(store.getState());
    const cat = ctx.coreCatalog?.() ?? {regions: [], classes: [], colors: [], aliases: {}};
    for (const w of [q1, q2]) {
      const {regionsBox, classBox, colorBox, form} = w;
      regionsBox.replaceChildren();
      const regionList = w.kind === 'track' && !TRACK_REGION_ENABLED ? [] : cat.regions;   // D185: track gets no region chips
      if (regionList !== cat.regions) form.regions.clear();
      else if (!cat.regions.length) regionsBox.append(el('span', cat.run ? (presentOn() ? PLAIN.regionsPending : 'UNKNOWN · 地點目錄未就緒') : NOT_MEASURED, 'ui-faint ui-small'));
      for (const r of regionList) {
        const b = chipBtn(placeName(r.value, r.label), form.regions.has(r.value)); b.dataset.value = r.value; b.title = nameTitle(r.value, 'place');
        b.addEventListener('click', () => { form.regions.has(r.value) ? form.regions.delete(r.value) : form.regions.add(r.value); b.setAttribute('aria-pressed', String(form.regions.has(r.value))); b.classList.toggle('on', form.regions.has(r.value)); });
        b.classList.toggle('on', form.regions.has(r.value)); regionsBox.append(b);
      }
      classBox.replaceChildren();
      const visible = filterClasses(cat.classes, w.filter, cat.aliases), filtering = Boolean(String(w.filter ?? '').trim());
      const classes = w.kind === 'search' && !filtering ? ['', ...visible] : visible;
      const pickClass = c => { form.classLabel = form.classLabel === c && c !== '' ? '' : c; if (form.classLabel !== 'person') form.colorLabel = ''; renderCatalog(); };
      const classChip = (c, extra = {}) => {
        const b = chipBtn(c ? classDisplay(c, cat.aliases) : '不限', form.classLabel === c); b.dataset.value = c;
        if (extra.count !== null && extra.count !== undefined) { b.append(el('span', ` ${extra.count}`, 'ui-class-count ui-mono')); b.dataset.cameras = String(extra.count); }   // search window only: number of cameras that saw it
        if (extra.annotated) { b.dataset.annotated = 'true'; b.title = '鏡頭數含場景標註（非偵測）'; }
        if (extra.disabled) { b.disabled = true; b.title = '追蹤目前只支援人物'; b.dataset.unsupported = 'true'; }
        else b.addEventListener('click', () => pickClass(c));
        b.classList.toggle('on', form.classLabel === c); return b;
      };
      const full = classGroups(cat.classes, cat.run?.detected_class_counts, w.kind === 'track' ? c => trackClassSupport(c) === 'SUPPORTED' : undefined, featuredClasses(cat.run?.run_id, w.kind), cat.run?.scene_annotations), keep = new Set(visible);
      const groups = {grouped: full.grouped, featured: !!full.featured, detected: full.detected.filter(d => keep.has(d.label)), others: full.others.filter(o => keep.has(o.label))};   // groups survive filtering
      if (filtering && !visible.length) classBox.append(el('p', '沒有符合的特徵', 'ui-note ui-small ui-feat-empty', {role: 'status'}));
      else if (!groups.grouped) { for (const c of classes) classBox.append(classChip(c)); }
      else {
        // D139-1: detected classes (with counts, most first) · divider · other classes (faded, collapsed)
        const top = el('div', undefined, 'ui-chips ui-class-group'); top.dataset.group = 'detected';
        if (w.kind === 'search' && !filtering) top.append(classChip(''));
        const headRow = el('div', undefined, 'ui-class-head ui-small ui-faint'); headRow.append(el('span', groups.featured ? '本場景物件' : '本場景偵測到'));
        if (!groups.detected.length) top.append(el('span', '（沒有符合的偵測類別）', 'ui-faint ui-small'));
        const showCams = w.kind === 'search' && groups.detected.some(d => d.cameraCount !== null && d.cameraCount !== undefined), countInfo = showCams ? info(CAMERA_COUNT_NOTE, '鏡頭數') : null; if (countInfo) headRow.append(countInfo);
        for (const d of groups.detected) top.append(classChip(d.label, {count: showCams && d.cameraCount !== null ? d.cameraCount : null, disabled: !d.supported, annotated: !!d.annotated}));   // never the detection count posing as a camera count
        classBox.append(headRow, top);
        if (groups.others.length) {
          const sep = el('hr', undefined, 'ui-class-sep'); const open = w.othersOpen || filtering || groups.others.some(o => o.label === form.classLabel);
          const toggle = el('button', `${open ? '▾' : '▸'} 其他類別（${groups.others.length}）`, 'ui-class-toggle ui-small', {type: 'button', 'aria-expanded': String(open)}); toggle.dataset.role = 'other-toggle';
          const rest = el('div', undefined, 'ui-chips ui-class-group ui-class-others'); rest.dataset.group = 'others'; rest.hidden = !open;
          for (const o of groups.others) rest.append(classChip(o.label, {disabled: !o.supported}));
          toggle.addEventListener('click', () => { w.othersOpen = !open; renderCatalog(); });
          classBox.append(sep, toggle, rest);
        }
        if (w.kind === 'track' && [...groups.detected, ...groups.others].some(x => !x.supported)) classBox.append(el('p', '追蹤目前只支援人物，其他類別請用「查找」', 'ui-note ui-small ui-class-note'));
      }
      const colors = w.kind === 'track' && cat.run?.core_tracking?.color_filter === false ? [] : cat.colors;
      if (!colors.includes(form.colorLabel)) form.colorLabel = '';
      colorBox.replaceChildren(); colorBox.hidden = form.classLabel !== 'person' || !colors.length;
      for (const c of colors) {
        const b = chipBtn(colorDisplay(c), form.colorLabel === c); b.dataset.value = c;
        b.addEventListener('click', () => { form.colorLabel = form.colorLabel === c ? '' : c; renderCatalog(); });
        b.classList.toggle('on', form.colorLabel === c); colorBox.append(b);
      }
    }
    const run = cat.run;
    q2.start.placeholder = startPlaceholder(run?.clock_mapping); q2.end.placeholder = endPlaceholder(run?.clock_mapping);
    if (run && !q1.start.value && !q1.end.value) { q1.start.value = wallClockText(run.clock_mapping, 0) ?? ''; q1.end.value = wallClockText(run.clock_mapping, run.clock_mapping?.source_duration_us) ?? ''; }
  }

  async function submitQuery(w, manualSeed = null, playAtMatch = false) {
    const form = {start: w.start.value, end: w.end.value, regionIds: w.kind === 'track' && !TRACK_REGION_ENABLED ? [] : [...w.form.regions], classLabel: w.form.classLabel, colorLabel: w.form.colorLabel};
    const run = store.getState().activeRun;
    const check = w.kind === 'search' ? validateSearchForm(form) : validateTrackForm(form);
    if (!check.ok) { w.feedback.textContent = check.text; w.feedback.dataset.state = 'error'; return {ok: false, code: check.code}; }
    if (w.kind === 'track') {
      const win = trackWindow(form.start, form.end, run?.clock_mapping);
      if (!win.ok) { w.feedback.textContent = win.text; w.feedback.dataset.state = 'error'; return {ok: false, code: win.code}; }
      trackStopped = false; form.start = win.start; form.end = win.end;   // always concrete times, never empty
    }
    w.feedback.textContent = ''; w.feedback.dataset.state = '';
    const now = performance.now();
    phase.dispatch({type: 'SEARCH_START', mode: w.kind === 'search' ? 'find' : 'track'});
    if (w.kind === 'search') { search = {startedAt: now, lastForm: {...form, classLabel: form.classLabel, regionIds: form.regionIds}, logged: null}; logEvent('送出查找', 'UNKNOWN'); }
    else { track = {startedAt: now, lastForm: {...form}, logged: null, segKey: null, playAtMatch}; logEvent('送出追蹤', 'UNKNOWN'); }
    setQuery(settings.searchPanelOpen || w.kind === 'track' ? queryOpen : false);
    render();
    const result = await ctx.submitCore(w.kind, manualSeed ? {...form, manualSeed} : form);
    if (destroyed) return;
    if (!result?.ok) {
      const text = (w.kind === 'track' ? trackRefusalText(result?.code, form, wallClockText(run?.clock_mapping, 0), colorDisplay) : null) ?? ERROR_TEXT[result?.code] ?? result?.text ?? 'UNKNOWN';
      setRefusalFeedback(w.feedback, text, presentOn() ? null : result?.code); w.feedback.dataset.state = 'error';
      phase.dispatch({type: 'SEARCH_END'}); setQuery(true); render();
    }
    return result;
  }

  const missText = m => presentOn() ? m.message : `${m.code} · ${m.message}`;
  // ---- progress (示意) --------------------------------------------------------------------------------------------
  // Core responses are not part of the legacy outcome model, so the phase store is driven here: armed when the request
  // starts loading, resolved when the matching response lands, stalled on an error.
  function syncPhase() {
    const p = phase.getState(), s = store.getState();
    if (p.phase !== 'searching') return;
    if (!p.armed) { if (s.loading) phase.dispatch({type: 'SEARCH_ARMED'}); return; }
    if (s.error) { phase.dispatch({type: 'SEARCH_MISS', code: s.error.code ?? 'UNKNOWN', message: ERROR_TEXT[s.error.code] ?? s.error.message ?? 'UNKNOWN'}); return; }
    if (s.loading) return;
    if ((p.mode === 'find' && s.coreSearchResponse) || (p.mode === 'track' && s.coreTrackResponse)) phase.dispatch({type: 'SEARCH_FOUND', mode: p.mode});
  }
  disposers.push(store.subscribe(syncPhase), phase.subscribe(() => { syncPhase(); renderProgress(); }));
  let last = Date.now();
  const timer = setInterval(() => { const now = Date.now(); phase.dispatch({type: 'TICK', dtMs: now - last}); last = now; }, 100);
  disposers.push(() => clearInterval(timer));

  function renderProgress() {
    const p = phase.getState(), searching = p.phase === 'searching';
    const mode = p.mode;
    for (const w of [q1, q2]) {
      const mine = (w.kind === 'search') === (mode === 'find');
      w.progress.hidden = !(searching && mine);
      if (w.progress.hidden) continue;
      w.progress.replaceChildren();
      const cams = store.getState().activeRun?.camera_ids?.length;
      const head = p.miss ? '尚未找到' : mode === 'track' ? (cams ? `在 ${cams} 台鏡頭中尋找目標…` : '尋找目標…') : '進行中';
      w.progress.append(el('span', head, 'ui-eyebrow'));
      for (const st of stagesModel(p.progress, {stages: mode === 'track' ? TRACK_STAGES : SEARCH_STAGES, resolved: p.resolved, miss: Boolean(p.miss)})) {
        const row = el('div', undefined, `ui-stage is-${st.state}`);
        row.append(el('span', `${st.state === 'done' ? '✓' : st.state === 'pending' ? '○' : '●'} ${st.label}`, 'ui-stage-label'), segBar(st.filled, st.total));
        w.progress.append(row);
      }
      if (p.miss) { const m = el('p', presentOn() ? p.miss.message : `${p.miss.code} · ${p.miss.message}`, 'ui-feedback', {'data-state': 'error'}); if (presentOn()) m.append(' ', info(p.miss.code) ?? ''); w.progress.append(m); }
      else w.progress.append(el('p', '進度為示意，不代表實際完成比例', 'ui-faint ui-small'));
    }
    const mineActive = searching && !p.miss;
    progChip.hidden = !mineActive;
    if (mineActive) {
      const stages = stagesModel(p.progress, {stages: mode === 'track' ? TRACK_STAGES : SEARCH_STAGES}); const active = stages.find(s => s.state === 'active') ?? stages.at(-1);
      progChip.replaceChildren(el('span', `● ${active.label}`), el('span', undefined, 'ui-minibar'));
      progChip.lastChild.append(el('span')); progChip.lastChild.firstChild.style.width = progressPercent(p.progress) + '%';
    }
  }
  function segBar(filled, total) {
    const bar = el('span', undefined, 'ui-segbar'); bar.setAttribute('aria-hidden', 'true');
    for (let i = 0; i < total; i++) bar.append(el('i', undefined, i < filled ? 'on' : ''));
    return bar;
  }

  // ---- navigation -------------------------------------------------------------------------------------------------
  function setQuery(open) {
    queryOpen = open && (screen === 'case1' || screen === 'case2');
    const open1 = queryOpen && screen === 'case1', open2 = queryOpen && screen === 'case2';
    qWin1.dataset.open = String(open1); qWin2.dataset.open = String(open2);
    qWin1.inert = !open1; qWin2.inert = !open2;   // closed windows cannot be focused or clicked
    burger.setAttribute('aria-expanded', String(queryOpen));
  }
  let entered = {case2: false};
  function go(next) {
    if (destroyed) return;
    if (next === 'choose' && settings.defaultCase) next = settings.defaultCase;
    if (next === 'case2' && !entered.case2) { entered.case2 = true; store.dispatch({type: 'SET_PLAYBACK_MODE', value: settings.trackLayout}); store.dispatch({type: 'SET_SPEED', speed: settings.trackSpeed}); }
    if (next === 'case3' && !integration() && route.initial !== 'case3' && cfg.ev === null) {
      const wanted = EVENTS.find(e => e.id === settings.defaultEvent);
      if (wanted && available(wanted, cfg) && wanted.kind === 'page') { globalThis.location?.assign?.(case3Url(wanted)); return; }
    }
    if (screen === 'case2' && next !== 'case2') releasePlan();
    screen = next; host.dataset.screen = next; host.dataset.chooser = String(next === 'choose');
    for (const [id, n] of [['case1', sCase1], ['case2', sCase2], ['case3', sCase3]]) n.hidden = id !== next;
    cover.dataset.on = String(next === 'cover'); choose.dataset.on = String(next === 'choose');
    if (next === 'cover') coverShader.start(); else coverShader.stop();
    const wasCase = next === 'case1' || next === 'case2' || next === 'case3';
    top.hidden = !wasCase;
    if (next === 'case1') setQuery(!store.getState().coreSearchResponse || settings.searchPanelOpen);
    else if (next === 'case2') setQuery(!store.getState().coreTrackResponse);
    else setQuery(false);
    if (next === 'case3') mountCase3(); else ctx.refreshWall?.();
    render();
    host.dispatchEvent(new CustomEvent('ui:screen', {detail: next}));
  }
  const case3Url = entry => { const u = new URL(pageUrl(entry, cfg, url, {mode: entry.recording ? 'track' : cfg.mode ?? 'view'})); u.searchParams.set('screen', 'case3'); return u.toString(); };

  // ---- case 1: results wall ---------------------------------------------------------------------------------------
  let case1Key = null;
  function renderCase1() {
    const s = store.getState(), resp = s.coreSearchResponse, model = s.coreSearchWall;
    const p = phase.getState();
    const key = resp && model ? JSON.stringify(['result', resp.output_sha256, settings.resultLimit, settings.staggerResults]) : JSON.stringify(['empty', p.phase, p.mode, p.miss, s.error?.code]);
    if (case1Key === key) return; case1Key = key;
    sCase1.replaceChildren();
    if (p.phase === 'searching' && p.mode === 'find' && !resp) {
      const wait = el('div', undefined, 'ui-empty'); wait.append(el('p', p.miss ? '尚未找到' : '正在查找…', 'ui-h3'), el('p', p.miss ? missText(p.miss) : '結果出來後會顯示在這裡', 'ui-muted'));
      sCase1.append(wait); return;
    }
    if (!resp || !model) {
      const empty = el('div', undefined, 'ui-empty'); empty.append(el('p', '查找', 'ui-h3'), el('p', '開啟查詢窗，填入時間，再加上地點或特徵。', 'ui-muted'));
      const open = el('button', '開啟查詢窗', 'ui-btn ui-btn-light', {type: 'button'}); open.addEventListener('click', () => setQuery(true)); empty.append(open);
      sCase1.append(empty); return;
    }
    const aliases = s.activeRun?.supported_classes?.aliases ?? {};
    const {cards, total, truncated} = wallCards(model, settings.resultLimit);
    const wall = el('div', undefined, 'ui-wall'); wall.id = 'ui-wall';
    const meta = el('div', undefined, 'ui-wall-meta');
    if (presentOn()) { meta.append(el('span', model.statusText, 'ui-muted'), el('span', `${total} 個畫面`, 'ui-mono ui-muted'), el('span', PLAIN.identity, 'ui-chip ui-chip-neutral')); const i = info(techSummary([model.identityBadge, ...reasonChips(model.reasons)])); if (i) meta.append(i); }
    else {
      meta.append(el('span', model.statusText, 'ui-muted'), el('span', `${total} 個畫面`, 'ui-mono ui-muted'), el('span', model.identityBadge, 'ui-chip ui-chip-neutral'));
      for (const c of reasonChips(model.reasons)) meta.append(el('span', c.text, 'ui-chip ui-chip-neutral ui-mono'));
    }
    sCase1.append(meta);
    if (!cards.length) { const e = el('div', undefined, 'ui-empty'); e.append(el('p', '這段時間沒有找到', 'ui-h3'), el('p', model.statusText, 'ui-muted')); sCase1.append(e); return; }
    cards.forEach((card, i) => {
      const art = el('article', undefined, 'ui-shot'); art.dataset.cameraId = card.cameraId; art.dataset.rank = String(card.rank);
      if (settings.staggerResults) art.style.animationDelay = Math.min(i, 12) * 45 + 'ms'; else art.classList.add('no-anim');
      const media = el('div', undefined, 'ui-media'); const img = el('img', undefined, 'ui-img'); img.alt = `${card.cameraId} 代表畫面`;
      const ph = el('span', presentOn() ? (synthetic ? PLAIN.syntheticFrame : PLAIN.noFrame) : (synthetic ? 'SYNTHETIC · 影像示意' : 'MISSING · 來源 RGB 未取得'), 'ui-media-note');
      const src = resolveCardImageSrc({card, mediaResolver, synthetic, onResolved: u => { if (MEDIA.test(u ?? '')) { img.src = u; img.hidden = false; ph.textContent = presentOn() ? '' : '來源綁定 RGB'; ph.hidden = presentOn(); } }});
      if (src) img.src = src; else img.hidden = true;
      media.append(img, ph);
      const foot = el('div', undefined, 'ui-shot-foot'), id = el('span', undefined, 'ui-shot-id');
      id.append(el('span', cameraName(card.cameraId), 'ui-cam-name', {title: nameTitle(card.cameraId)}), el('span', card.wallRangeText, 'ui-mono ui-muted'));
      const chips = el('span', undefined, 'ui-shot-chips');
      for (const c of cardChips(card, aliases)) chips.append(el('span', c.text, `ui-chip ui-chip-${c.tone}`));
      if (!card.targetObserved) chips.append(el('span', presentOn() ? '依場景設定' : '場景設定', 'ui-chip ui-chip-neutral'));
      foot.append(id, chips); art.append(media, foot);
      const observationId = card.representative?.observation_ids?.[0];
      const trackable = s.activeRun?.core_tracking?.select_observation && card.targetObserved && observationId
        && s.coreSearchResponse?.normalized_request?.feature?.class_label === 'person';
      const preview = () => {
        store.dispatch({type: 'SET_CORE_SELECTION', selection: {rank: card.rank, cameraId: card.cameraId}});
        openLightbox(cards, i, img.src);
      };
      if (trackable) {
        const open = el('button', '看大圖', 'ui-linkbtn ui-small', {type: 'button'});
        open.addEventListener('click', event => { event.stopPropagation(); preview(); }); foot.append(open);
        const start = el('button', '追蹤這筆結果', 'ui-linkbtn ui-small', {type: 'button'});
        if (card.representative.observation_ids.length > 1) start.title = '此代表畫面有多筆符合的偵測，會從索引第一筆起追';
        start.addEventListener('click', event => { event.stopPropagation(); trackFromObservation(observationId, s.coreSearchResponse.normalized_request.feature.color_label); }); foot.append(start);
      }
      art.addEventListener('click', () => {
        if (trackable) trackFromObservation(observationId, s.coreSearchResponse.normalized_request.feature.color_label);
        else preview();
      });
      wall.append(art);
    });
    sCase1.append(wall);
    if (truncated) sCase1.append(el('p', `只顯示前 ${cards.length} 個，共 ${total} 個（可到後台設定調整上限）`, 'ui-faint ui-small ui-wall-note'));
    if (model.notEvaluatedCameras.length) sCase1.append(el('p', `未評估：${model.notEvaluatedCameras.map(c => `${cameraName(c.cameraId)}（${c.reasonText}）`).join('、')}`, 'ui-faint ui-small ui-wall-note'));
  }
  function openLightbox(cards, index, currentSrc) {
    closeLightbox();
    const box = el('div', undefined, 'ui-lightbox', {role: 'dialog', 'aria-label': '大圖'}); lightbox = {box, index, cards};
    const stage = el('div', undefined, 'ui-lb-stage'), img = el('img', undefined, 'ui-lb-img'), cap = el('p', undefined, 'ui-mono ui-lb-cap');
    const prev = el('button', '◀', 'ui-btn ui-btn-ghost', {type: 'button', 'aria-label': '上一張'}), next = el('button', '▶', 'ui-btn ui-btn-ghost', {type: 'button', 'aria-label': '下一張'}), close = el('button', '回到結果牆', 'ui-btn ui-btn-light', {type: 'button'});
    const show = i => {
      lightbox.index = (i + cards.length) % cards.length; const selected = lightbox.index, c = cards[selected];
      cap.textContent = `${cameraName(c.cameraId)}（${c.cameraId}） · ${c.wallRangeText} · ${lightbox.index + 1} / ${cards.length}`;
      img.hidden = true; img.removeAttribute('src'); const src = i === index && currentSrc ? currentSrc : (resolveCardImageSrc({card: c, mediaResolver, synthetic, onResolved: u => { if (lightbox?.box === box && lightbox.index === selected && MEDIA.test(u ?? '')) { img.src = u; img.hidden = false; } }}) ?? ''); if (src) { img.src = src; img.hidden = false; }
    };
    prev.addEventListener('click', () => show(lightbox.index - 1)); next.addEventListener('click', () => show(lightbox.index + 1)); close.addEventListener('click', closeLightbox);
    box.addEventListener('click', e => { if (e.target === box) closeLightbox(); });
    stage.append(img, cap); const bar = el('div', undefined, 'ui-lb-bar'); bar.append(prev, close, next); box.append(stage, bar); host.append(box); show(index); close.focus();
  }
  function closeLightbox() { lightbox?.box.remove(); lightbox = null; }
  const onKey = e => { if (e.key === 'Escape') { if (lightbox) closeLightbox(); else if (queryOpen) setQuery(false); } else if (lightbox && e.key === 'ArrowRight') lightbox.box.querySelector('[aria-label="下一張"]')?.click(); else if (lightbox && e.key === 'ArrowLeft') lightbox.box.querySelector('[aria-label="上一張"]')?.click(); };
  doc.addEventListener('keydown', onKey); disposers.push(() => doc.removeEventListener('keydown', onKey));

  // ---- case 2: tracking -------------------------------------------------------------------------------------------
  const trackParts = {};
  const seekTrack = tUs => {
    const state = store.getState();
    if (state.playing) store.dispatch({type: 'PAUSE'});
    if (state.tUs !== tUs) store.dispatch({type: 'SET_T_US', tUs});
  };
  function releasePlan() { trackParts.scenePanel?.destroy(); trackParts.scenePanel = null; delete trackParts.key; }
  const onPageHide = () => releasePlan();
  globalThis.addEventListener?.('pagehide', onPageHide);
  disposers.push(() => { globalThis.removeEventListener?.('pagehide', onPageHide); releasePlan(); });
  function trackView() {
    const s = store.getState();
    return s.coreTrackResponse ? (s.coreTrackingView ?? buildCoreTrackingViewModel(s.coreTrackResponse, {tUs: s.tUs, playbackMode: s.playbackMode, speed: s.speed, cameraGraph: s.cameraGraph, displayPositions: s.displayPositions, runClockId: s.activeRun?.clock_mapping?.clock_id ?? s.activeRun?.clock_id ?? null})) : null;
  }
  function renderCase2() {
    const s = store.getState(), resp = trackStopped ? null : s.coreTrackResponse, view = trackStopped ? null : trackView(), p = phase.getState();
    const searching = !trackStopped && p.phase === 'searching' && p.mode === 'track' && !resp;
    // Structure is rebuilt when the response, playback layout or loading state changes; the clock-driven parts update in place.
    const key = `${s.activeRun?.run_id ?? 'none'}|${resp?.output_sha256 ?? 'none'}|${s.playbackMode}|${searching}|${p.miss ? 'miss' : ''}|${s.error?.code ?? ''}`;
    if (trackParts.key !== key) { trackParts.key = key; buildCase2(s, resp, view, searching, p); }
    if (resp && view) updateCase2(s, resp, view);
  }
  function stopTracking() {
    trackStopped = true; firstLockUs = null; track.startedAt = 0; track.logged = null; track.segKey = null;
    store.dispatch({type: 'STOP_CORE_TRACKING'}); phase.dispatch({type: 'SEARCH_END'});
    saveSnapshot({lastTrack: null}); logEvent('已停止前端追蹤顯示', 'UNKNOWN'); setQuery(false); render();
  }
  function stopButton(disabled) {
    const button = el('button', '停止追蹤', 'ui-btn ui-btn-ghost', {type: 'button'}); button.id = 'ui-stop-track'; button.disabled = disabled;
    button.title = '停止前端播放與追蹤顯示；不呼叫後端停止或變更來源'; button.addEventListener('click', stopTracking); return button;
  }
  // F3 (#657): the operator re-selects the target among the local tracks seen at the playhead; the backend continues from that track.
  function manualChoice(live = false) {
    const card = el('div', undefined, 'ui-card'); card.id = 'ui-manual-choice';
    card.append(el('span', '改選目標', 'ui-eyebrow'));
    const list = el('div', undefined, 'ui-manual-list'); list.id = 'ui-manual-list';
    const note = el('p', live ? '' : (presentOn() ? PLAIN.manualUnsupported : '目前追蹤起點由系統自動選取（自動種子），手動改選尚未支援'), 'ui-note'); note.id = 'ui-manual-note';
    const reopen = el('button', '回查詢窗重新輸入特徵', 'ui-linkbtn', {type: 'button'}); reopen.addEventListener('click', () => setQuery(true));
    if (!live) { const button = el('button', '改選目標', 'ui-btn ui-btn-ghost', {type: 'button'}); button.id = 'ui-manual-target'; button.disabled = true; card.append(button); }   // D137: nothing to choose before a result
    card.append(list, note, reopen); if (live) Object.assign(trackParts, {manualList: list, manualNote: note}); return card;
  }
  function trackFromObservation(observationId, colorLabel, keepWindow = false) {
    const run = store.getState().activeRun;
    if (!run?.core_tracking?.select_observation || store.getState().loading) return;
    store.dispatch({type: 'PAUSE'});
    q2.form.classLabel = 'person';
    q2.form.colorLabel = run.core_tracking.color_filter ? (colorLabel ?? '') : '';
    q2.form.regions.clear();
    q2.start.value = keepWindow ? (track.lastForm?.start ?? '') : '';
    q2.end.value = keepWindow ? (track.lastForm?.end ?? '') : '';
    go('case2'); renderCatalog();
    submitQuery(q2, {observationId});
  }

  async function chooseTarget(c) {
    store.dispatch({type: 'PAUSE'}); logEvent(`手動改選目標：${cameraName(c.cameraId)}（${c.trackRef}）`, 'UNKNOWN');
    trackParts.manualNote.textContent = '改選中…';
    const result = await ctx.submitCore('track', {...track.lastForm, manualSeed: {trackRef: c.trackRef, atUs: c.atUs}});
    if (destroyed) return;
    if (!result?.ok && trackParts.manualNote) trackParts.manualNote.textContent = ERROR_TEXT[result?.code] ?? result?.text ?? 'UNKNOWN';
  }
  function renderManual(resp, t) {
    const P = trackParts; if (!P.manualList) return;
    const supported = manualSelectionSupported(resp);
    const cands = supported ? manualCandidates(resp.single_view, resp.sightings, t) : [];
    const key = JSON.stringify([supported, cands.map(c => c.trackRef), resp?.manual_seed ?? null]); if (P.manualKey === key) return; P.manualKey = key;
    P.manualList.replaceChildren();
    for (const c of cands) {
      const b = el('button', `改追 ${cameraName(c.cameraId)} 的這個人`, 'ui-btn ui-btn-ghost ui-small', {type: 'button', title: c.trackRef});
      b.dataset.trackRef = c.trackRef; b.addEventListener('click', () => chooseTarget({...c, atUs: Math.max(c.atUs, Math.trunc(store.getState().tUs))}));
      P.manualList.append(b);
    }
    P.manualNote.textContent = !supported ? '這個場景的追蹤畫面還不能手動改選目標'
      : resp.manual_seed ? `已手動改選 ${cameraName((resp.sightings ?? []).find(x => x.track_ref === resp.manual_seed.track_ref)?.camera_id ?? '') || '所選'} 的人（身分未確認）${cands.length ? '；可再改選' : ''}`
      : cands.length ? '播放頭這一刻畫面裡的其他人；選一個，系統從這裡改追他（身分未確認）' : '播放頭這一刻沒有其他可改選的人；移動播放頭再試';
  }
  function buildCase2(s, resp, view, searching, p) {
    trackParts.scenePanel?.destroy(); trackParts.loader?.dispose(); for (const part of trackParts.multi?.values() ?? []) part.loader?.dispose(); sCase2.replaceChildren(); for (const k of Object.keys(trackParts)) if (k !== 'key') delete trackParts[k];
    if (!resp || !view) {
      const wait = el('div', undefined, 'ui-empty');
      if (searching) { const cams = s.activeRun?.camera_ids?.length; wait.append(el('p', p.miss ? '尚未找到' : cams ? `在 ${cams} 台鏡頭中尋找目標…` : '尋找目標…', 'ui-h3'), el('p', p.miss ? missText(p.miss) : '第一次鎖定需要一點時間；鎖定後換鏡頭會立即切換。', 'ui-muted')); }
      else { wait.append(el('p', trackStopped ? '追蹤顯示已停止' : '追蹤', 'ui-h3'), el('p', '開啟查詢窗，選好特徵就能開始追蹤；時間不填就追蹤整段錄影。', 'ui-muted')); const open = el('button', '開啟查詢窗', 'ui-btn ui-btn-light', {type: 'button'}); open.addEventListener('click', () => setQuery(true)); wait.append(open); }
      wait.append(stopButton(true)); sCase2.append(wait, manualChoice()); return;
    }
    const layout = el('div', undefined, 'ui-track'), main = el('section', undefined, 'ui-track-main'), aside = el('aside', undefined, 'ui-track-aside');
    const aliases = s.activeRun?.supported_classes?.aliases ?? {};
    const klass = track.lastForm?.classLabel ?? resp.normalized_request?.feature?.class_label ?? '';
    const color = s.lastRequest?.feature?.color_label ?? track.lastForm?.colorLabel;
    const seedLabel = resp.manual_seed?.applied ? '手動選取目標' : AUTO_SEED_LABEL;
    const head = el('div', undefined, 'ui-track-head'), title = el('h2', undefined, 'ui-h2 ui-track-title'); trackParts.title = title;
    const heading = el('div', undefined, 'ui-track-heading');
    const pendingHelp = info('只有一條符合條件的候選軌跡時會自動開始追蹤。可在多畫面點人物框指定目標。', '自動鎖定說明');
    pendingHelp.hidden = true;
    trackParts.pendingHelp = pendingHelp;
    heading.append(title, pendingHelp);
    head.append(heading, el('span', presentOn() ? PLAIN.identity : view.identityBadge, 'ui-mono ui-muted'));
    const range = el('p', undefined, 'ui-mono ui-muted ui-track-range'); range.id = 'ui-track-range'; trackParts.range = range;
    const tags = el('div', undefined, 'ui-tags');
    if (presentOn()) { const i = info(techSummary([seedLabel, view.identityBadge, ...reasonChips(view.reasons)])); if (i) tags.append(i); }
    else {
      tags.append(el('span', seedLabel, 'ui-chip ui-chip-neutral', {'data-code': resp.manual_seed?.applied ? 'MANUAL_SEED' : 'AUTO_SEED'}));
      for (const c of reasonChips(view.reasons)) tags.append(el('span', c.text, 'ui-chip ui-chip-neutral ui-mono', {'data-code': c.code}));
    }
    trackParts.stateChip = el('span', undefined, 'ui-chip'); tags.prepend(trackParts.stateChip);
    const target = classDisplay(klass, aliases) || '目標';
    trackParts.klass = color ? colorDisplay(color) + target : target;
    main.append(head, range, tags);
    if (s.playbackMode === 'single') {
      const stage = el('div', undefined, 'ui-stagebox'), img = el('img', undefined, 'ui-img ui-stage-img'); img.alt = '追蹤畫面';
      const note = el('div', undefined, 'ui-stage-empty'); const stamp = el('span', undefined, 'ui-stamp ui-mono'), sw = el('span', undefined, 'ui-stamp ui-stamp-right'), tag = el('span', undefined, 'ui-tag-obs ui-mono');
      const liveNote = el('span', undefined, 'ui-live-note'); liveNote.hidden = true;
      img.addEventListener('load', repaintBoxes);
      stage.append(img, note, stamp, sw, tag, liveNote); Object.assign(trackParts, {img, note, stamp, sw, tag, stage, liveNote, shown: null, failed: false, boxLayer: createBoxLayer({doc, container: stage, img})});
      trackParts.loader = createFrameLoader(fetchFrame, (url, w) => { trackParts.shown = url ? {cam: w.cam, t: w.t, url} : (trackParts.shown?.cam === w.cam ? trackParts.shown : null); trackParts.failed = !url; paintStage(); });
      main.append(stage);
    } else {
      const grid = el('div', undefined, 'ui-multi'); trackParts.multi = new Map();
      for (const cam of multiTiles(s.activeRun?.camera_ids, resp.single_view, resp.sightings, view.currentTUs)) {   // F3: every camera of the run
        const tile = el('article', undefined, 'ui-multi-tile'), img = el('img', undefined, 'ui-img'); img.alt = `${cam.cameraId} 畫面`; tile.dataset.camera = cam.cameraId;
        const cap = el('div', undefined, 'ui-multi-cap'); cap.append(el('span', cameraName(cam.cameraId), 'ui-cam-name', {title: nameTitle(cam.cameraId)}), el('span', '', 'ui-chip ui-chip-neutral'));
        const empty = el('span', presentOn() ? (synthetic ? PLAIN.syntheticFrame : PLAIN.noFrame) : (synthetic ? 'SYNTHETIC · 影像示意' : 'MISSING · 來源 RGB 未取得'), 'ui-media-note');
        tile.append(img, empty, cap); grid.append(tile); const part = {tile, img, cap, empty, boxLayer: createBoxLayer({doc, container: tile, img})};
        img.addEventListener('load', repaintBoxes);
        part.loader = createFrameLoader(fetchFrame, (url, frame) => {
          part.shown = url ? {...frame, url} : null;
          if (url) { showFrameImage(img, url); img.hidden = false; empty.hidden = true; }
          else { img.hidden = true; img.removeAttribute('src'); delete img.dataset.want; empty.hidden = false; }
          paintTileBox(store.getState(), cam.cameraId, part);
        });
        trackParts.multi.set(cam.cameraId, part);
      }
      main.append(grid);
    }
    const tl = el('div', undefined, 'ui-timeline'); tl.id = 'ui-camera-timeline'; trackParts.timeline = tl;
    const ctl = el('div', undefined, 'ui-controls');
    const play = el('button', undefined, 'ui-play', {type: 'button', 'aria-label': '播放或暫停'}); play.id = 'ui-play'; play.addEventListener('click', () => store.dispatch({type: 'TOGGLE_PLAY'}));
    const speedSel = el('select', undefined, 'ui-input ui-small ui-speed-select', {'aria-label': '播放速度'}); speedSel.id = 'ui-speed';
    for (const sp of SUPPORTED_SPEEDS) speedSel.append(el('option', `${sp}×`, undefined, {value: String(sp)}));
    speedSel.addEventListener('change', () => store.dispatch({type: 'SET_SPEED', speed: Number(speedSel.value)}));
    trackParts.speedSel = speedSel;
    const actual = el('span', undefined, 'ui-mono ui-faint ui-small'); actual.id = 'ui-speed-note';
    const jumpFirst = el('button', '跳到首次鎖定', 'ui-btn ui-small', {type: 'button'});
    jumpFirst.id = 'ui-jump-first'; jumpFirst.hidden = true;
    jumpFirst.addEventListener('click', () => {
      if (firstLockUs != null) store.dispatch({type: 'SET_T_US', tUs: firstLockUs});
    });
    const scrub = el('input', undefined, 'ui-scrub', {type: 'range', 'aria-label': '來源時間', step: '1'}); scrub.id = 'ui-scrub';
    scrub.addEventListener('input', () => seekTrack(Number(scrub.value)));
    scrub.addEventListener('keydown', event => {
      const direction = ARROW_STEPS.get(event.key);
      const interval = store.getState().activeRun?.sampling?.per_camera?.[0]?.source_frame_interval_us;
      const end = Number(scrub.max);
      if (!direction || event.altKey || event.ctrlKey || event.metaKey || !Number.isSafeInteger(interval) || interval <= 0 || end <= Number(scrub.min)) return;
      event.preventDefault();
      seekTrack(Math.max(Number(scrub.min), stepUs(Number(scrub.value), interval, direction, end)));
    });
    const nowClock = el('span', '', 'ui-mono ui-track-clock', {'aria-live': 'off', title: '目前播放時間'}); nowClock.id = 'ui-track-clock';   // D147-4: the playhead's wall-clock time
    ctl.append(play, nowClock, speedSel, actual, jumpFirst);   // one timeline only: the scrubber is laid over the camera timeline row
    ctl.append(stopButton(false));
    Object.assign(trackParts, {play, actual, jumpFirst, scrub, nowClock});
    scrub.className = 'ui-scrub ui-scrub-overlay';
    const bar = el('div', undefined, 'ui-bottombar'); bar.id = 'ui-track-bar'; bar.append(tl, ctl);   // stays at the bottom while the content scrolls
    // aside: floor plan + journal
    const plan = el('div', undefined, 'ui-card ui-plan'); plan.id = 'ui-floorplan'; const journal = el('div', undefined, 'ui-card ui-journal'); journal.id = 'ui-journal';
    trackParts.scenePanel = mountUiScene3dPanel({host: plan, scene3dFactory: ctx.scene3dFactory});
    Object.assign(trackParts, {plan, journal}); aside.append(plan, manualChoice(true), journal);
    layout.append(main, aside); sCase2.append(layout, bar);
    trackParts.built = true;
  }
  // D146: continuous playback. The stage always plays a live picture (every camera runs on the one shared clock). While the target is out of
  // view (GAP / LOST / not yet seen) it keeps playing the camera it was last on, with a plain-language note; only ON_CAMERA is labelled 已觀測.
  function paintStage() {
    const P = trackParts; if (!P.stage || !P.cur) return;
    const {kind, cam, last, t, cm, clock, chip, observed, prev} = P.cur, sh = P.shown, wallOf = us => wallClockText(cm, us) ?? `${(us / 1e6).toFixed(2)} s`;
    const url = sh?.url ?? null;
    if (url) { showFrameImage(P.img, url); P.img.hidden = false; } else { P.img.hidden = true; P.img.removeAttribute('src'); delete P.img.dataset.want; }
    P.stage.dataset.live = String(!!cam);
    const loading = !!cam && !sh && !P.failed;
    if (url || loading) P.note.hidden = true;
    else { P.note.hidden = false; P.note.textContent = presentOn() ? (kind === 'GAP' ? gapNote(last) : kind === 'LOST' ? lostNote(last) : kind === 'PENDING' ? pendingNote : PLAIN.noFrame) : (kind === 'GAP' ? `盲區 · 沒有畫面（前一鏡頭 ${last ?? '無'}）` : kind === 'LOST' ? `目標遺失（LOST）· 最後出現 ${last ?? '無'}` : 'MISSING · 來源 RGB 未取得'); }
    const showCam = cam && (kind === 'PENDING' || kind === 'GAP' || kind === 'LOST');
    const liveText = !showCam ? '' : presentOn()
      ? (kind === 'GAP' ? gapLiveNote(cam) : kind === 'LOST' ? lostLiveNote(cam) : '尚未鎖定')
      : (kind === 'GAP' ? `GAP · 持續播放 ${cameraName(cam)} 鏡頭` : kind === 'LOST' ? `LOST · 持續播放 ${cameraName(cam)} 鏡頭` : 'PENDING · 尚未鎖定');
    P.liveNote.textContent = liveText; P.liveNote.hidden = !liveText;
    P.stamp.textContent = sh ? `${cameraName(sh.cam)} · ${wallOf(sh.t)}` : `${cam ? cameraName(cam) : '—'} · ${clock}`; P.stamp.title = nameTitle(sh?.cam ?? cam);
    const fromTxt = kind === 'ON_CAMERA' && prev ? `↳ 從 ${prev.from_camera} 切換` : '';
    P.sw.textContent = fromTxt; P.sw.hidden = !fromTxt;
    P.tag.textContent = stateWord(chip.text); P.tag.dataset.tone = chip.tone; P.tag.hidden = !(observed && !!sh && sh.cam === cam);
    const state = store.getState();
    const box = kind === 'ON_CAMERA' && sh?.cam === cam && P.img.getAttribute('src') === sh?.url
      ? boxSource.box(state, cam, sh.t) : null;
    P.boxLayer?.paint(box, targetBoxOptions(state));
  }
  function targetBoxOptions(s) {
    const color = s.lastRequest?.feature?.color_label ?? track.lastForm?.colorLabel;
    return {showDetail: s.reviewMode || !presentOn(), onSelect: s.activeRun?.core_tracking?.select_observation
      ? box => trackFromObservation(box.observation_id, color, true) : null};
  }

  function paintTileBox(s, cam, part) {
    const shown = part.shown;
    const box = part.role !== 'none' && shown && part.img.getAttribute('src') === shown.url
      ? boxSource.box(s, cam, shown.t, {candidate: part.role === 'candidate'}) : null;
    part.boxLayer.paint(box, {...targetBoxOptions(s), candidate: part.role === 'candidate'});
  }

  // #771: redraw when the box or the exact source frame has loaded.
  function repaintBoxes() {
    paintStage();
    const s = store.getState();
    for (const [cam, part] of trackParts.multi ?? []) paintTileBox(s, cam, part);
  }
  function updateCase2(s, resp, view) {
    if (!trackParts.built) return;
    const cm = s.activeRun?.clock_mapping, [start] = playbackBounds(s), asOf = view.asOfUs, t = view.currentTUs;
    const sp = stagePlan(resp.single_view, t), kindNow = sp.kind;   // F3 (#657): one source for the title, chip, stage, tiles and plan
    const chip = trackStateChip({singleView: {segmentKind: kindNow}}); trackParts.stateChip.textContent = stateWord(chip.text); trackParts.stateChip.dataset.state = chip.text; trackParts.stateChip.className = `ui-chip ui-chip-${chip.tone}`;
    const locked = kindNow === 'ON_CAMERA';
    // Before the first lock the rule waits for a moment with exactly one person (AMBIGUOUS_FIRST_SEED); say so.
    const seen = new Set((resp.sightings ?? []).filter(sight => sight.range_us[0] <= t && t < sight.range_us[1]).map(sight => sight.track_ref));
    const pendingText = seen.size > 1 ? `尚未鎖定 · ${seen.size} 條候選軌跡`
      : seen.size ? '已偵測到人物，尚未鎖定' : '尚未鎖定';
    const titleText = `${trackParts.klass} · ${locked ? '已鎖定' : kindNow === 'GAP' ? (sp.cam ? '追蹤中斷 · 播放 ' + cameraName(sp.cam) : '追蹤中斷') : kindNow === 'LOST' ? `已跟丟${sp.last ? ` · 最後出現在 ${cameraName(sp.last)} 鏡頭` : ''}` : kindNow === 'PENDING' ? pendingText : (presentOn() ? '狀態未明' : view.statusText)}`;
    if (trackParts.title.textContent !== titleText) {
      trackParts.title.textContent = titleText;
      trackParts.title.title = titleText;
    }
    trackParts.title.dataset.kind = kindNow;
    trackParts.pendingHelp.hidden = kindNow !== 'PENDING' || seen.size < 2;
    if (trackParts.range) { const win = queriedWindow(s, resp); trackParts.range.textContent = win ? `查詢時段 ${win}` : ''; trackParts.range.hidden = !win; }
    const clock = wallClockText(cm, t) ?? `${(t / 1e6).toFixed(2)} s`;
    if (trackParts.stage) {
      const P = trackParts, sv = view.singleView, plan = sp, kind = kindNow, cam = plan.cam;
      P.stage.dataset.kind = kind;
      const prev = [...sv.transitions].reverse().find(x => x.switch_at_us <= t && x.to_camera === sv.activeCameraId && x.from_camera);
      P.cur = {kind, cam, last: plan.last, t, cm, clock, chip, locked, observed: plan.observed, prev};
      const ft = cam ? frameTUs(s.activeRun, cam, t) : t, fk = `${cam}|${ft}|${plan.observed}`;
      if (P.frameKey !== fk) {   // one media request per source frame (D147-3), never one per store tick or scrub step; the previous picture stays until the new one arrives
        P.frameKey = fk;
        if (cam) P.loader.request({cam, t: ft, seg: plan.observed ? 'ON_CAMERA' : 'CANDIDATE'});
        else { P.shown = null; P.failed = false; P.loader.cancel(); }
      }
      paintStage();
    }
    if (trackParts.multi) for (const cam of multiTiles(s.activeRun?.camera_ids, resp.single_view, resp.sightings, t)) {
      const part = trackParts.multi.get(cam.cameraId); if (!part) continue;
      const isActive = cam.role === 'current';
      part.tile.dataset.active = String(isActive); part.tile.dataset.role = cam.role; part.tile.dataset.current = String(cam.cameraId === sp.cam);
      part.cap.lastChild.textContent = cam.badge; part.cap.lastChild.className = `ui-chip ${isActive ? 'ui-chip-observed' : cam.role === 'candidate' ? 'ui-chip-inferred' : 'ui-chip-neutral'}`;
      const ft = frameTUs(s.activeRun, cam.cameraId, t), fk = `${ft}|${isActive}`;
      part.role = cam.role; paintTileBox(s, cam.cameraId, part);
      if (part.key === fk) continue; part.key = fk;
      part.loader.request({cam: cam.cameraId, t: ft, seg: isActive ? 'ON_CAMERA' : 'CANDIDATE'});
    }
    // camera timeline
    const tl = cameraTimeline(resp.single_view, {startUs: start, asOfUs: asOf, currentUs: t});
    // D147-3: the row, the marker and the scrubber are built once and never moved; a drag in progress must not see its <input> detached
    // (that dropped the drag and snapped back to the press point). Only the segment spans are rebuilt, and only when the segments change.
    const P2 = trackParts;
    if (!P2.tlRow) {
      P2.tlLabels = el('div', undefined, 'ui-tl-labels ui-mono'); P2.tlRow = el('div', undefined, 'ui-tl-row');
      P2.tlMarker = el('span', undefined, 'ui-tl-marker'); P2.tlRow.append(P2.tlMarker, P2.scrub); P2.timeline.replaceChildren(P2.tlLabels, P2.tlRow);
      bindTimelinePointer(P2.tlRow, P2.scrub, seekTrack);
    }
    const labelKey = JSON.stringify([start, asOf]);
    if (P2.tlLabelKey !== labelKey) { P2.tlLabelKey = labelKey; P2.tlLabels.replaceChildren(el('span', wallClockText(cm, start) ?? `${(start / 1e6).toFixed(1)} s`), el('span', '鏡頭時間軸'), el('span', wallClockText(cm, asOf) ?? `${(asOf / 1e6).toFixed(1)} s`)); }
    const tlKey = JSON.stringify([tl.segments.map(x => [x.kind, x.cameraId, x.left, x.width]), tl.uncovered > 0.001 ? tl.uncovered : 0, presentOn()]);
    if (P2.tlKey !== tlKey) {
      P2.tlKey = tlKey; for (const old of [...P2.tlRow.querySelectorAll('.ui-tl-seg')]) old.remove();
      const frag = doc.createDocumentFragment();
      for (const seg of tl.segments) {
        const k = seg.kind === 'ON_CAMERA' ? 'observed' : seg.kind === 'GAP' ? 'gap' : seg.kind === 'PENDING' ? 'pending' : 'lost';
        const label = seg.kind === 'ON_CAMERA' ? cameraName(seg.cameraId) : seg.kind === 'GAP' ? '盲區' : seg.kind === 'PENDING' ? '尚未鎖定' : (presentOn() ? '已跟丟' : 'LOST');
        const segment = el('span', undefined, `ui-tl-seg is-${k}`, {'data-kind': seg.kind});
        segment.style.left = `${seg.left * 100}%`;
        segment.style.right = `${(1 - seg.left - seg.width) * 100}%`;
        segment.append(el('span', label, 'ui-tl-seg-label'));
        frag.append(segment);
      }
      if (tl.uncovered > 0.001) { const rest = el('span', undefined, 'ui-tl-seg is-empty'); rest.style.left = `${(1 - tl.uncovered) * 100}%`; rest.style.right = '0'; frag.append(rest); }
      P2.tlRow.insertBefore(frag, P2.tlMarker);
    }
    const segEls = P2.tlRow.querySelectorAll('.ui-tl-seg:not(.is-empty)');
    tl.segments.forEach((seg, i) => segEls[i]?.classList.toggle('current', !!seg.current));
    P2.tlMarker.style.left = `${tl.marker * 100}%`;
    // controls
    trackParts.play.textContent = s.playing ? '❚❚' : '▶'; trackParts.play.disabled = !canPlayNow(s);
    trackParts.play.title = canPlayNow(s) ? '' : '請先載入可播放的來源片段';
    trackParts.speedSel.value = String(s.speed);
    { const endTxt = wallClockText(cm, asOf) ?? `${(asOf / 1e6).toFixed(1)} s`, txt = `${clock} / ${endTxt}`; if (trackParts.nowClock.textContent !== txt) trackParts.nowClock.textContent = txt; }
    trackParts.actual.textContent = shownSpeedNote();
    trackParts.jumpFirst.hidden = firstLockUs === null || firstLockUs <= start;
    trackParts.scrub.min = String(start); trackParts.scrub.max = String(asOf); trackParts.scrub.value = String(s.tUs);
    // floor plan
    renderPlan(s, view, resp);
    renderManual(resp, t);
    renderJournal(resp, cm);
  }
  const shownSpeedNote = () => { const note = ctx.legacy?.speedNote?.() ?? ''; return presentOn() ? speedNoteText(note) : note; };
  // D139: the window the response actually covers, as concrete times (never blank, never relative).
  function queriedWindow(s, resp) {
    const cm = s.activeRun?.clock_mapping, r = resp?.resolved_time?.source_range_us;
    if (Array.isArray(r) && r.length === 2) { const a = wallClockText(cm, r[0]), b = wallClockText(cm, r[1]); if (a && b) return timeRangeText(a, b); }
    const f = track.lastForm; return f?.start && f?.end ? timeRangeText(f.start, f.end) : null;
  }
  const canPlayNow = s => !trackStopped && (s.playing || canPlay(s));
  function renderPlan(s, view, resp) {
    trackParts.plan.hidden = !floorPlan(view.topdown).available;
    trackParts.scenePanel?.update({view, runKey: s.activeRun?.run_id, cameraIds: s.activeRun?.camera_ids,
      showReasonCodes: s.reviewMode,
      render2d: (box, model) => renderPlan2d(box, s, view, resp, model)});
  }
  function renderPlan2d(box, s, view, resp, model) {
    const plan = floorPlan(view.topdown, {settings, singleView: resp.single_view, currentTUs: view.currentTUs});
    const reacq = blindReacquire(resp.single_view, view.currentTUs, s.activeRun?.clock_mapping);
    const key = JSON.stringify([plan.nodes, plan.observed, plan.blind, plan.blindVisible, plan.estimate, model.estimate.status, model.estimate.reason, view.topdown?.display_note, view.topdown?.blind_status, view.topdown?.blind_curve?.confidence, reacq, presentOn()]);
    if (trackParts.planKey === key) return; trackParts.planKey = key;
    box.replaceChildren();
    if (!plan.available) { box.append(el('p', PLAIN.noPlan, 'ui-note')); return; }
    if (view.topdown?.display_note) box.append(el('p', view.topdown.display_note, 'ui-note ui-plan-display-note'));
    const head = el('div', undefined, 'ui-card-head'); const conf = view.topdown?.blind_curve?.confidence ?? 'UNKNOWN', unavailable = view.topdown?.blind_status === 'UNAVAILABLE' || !view.topdown;
    const headText = reacq && presentOn() ? PLAIN.bothEndsObserved : plan.blindVisible ? (presentOn() ? planHeadText(conf) : `INFERRED · 信心 ${conf}`) : (unavailable ? (presentOn() ? PLAIN.noPrediction : 'UNKNOWN · 預測不可用') : '');
    const headChip = el('span', headText, plan.blindVisible ? 'ui-chip ui-chip-inferred' : 'ui-mono ui-faint ui-small'); headChip.id = 'ui-plan-chip';
    head.append(headChip); box.append(head);
    const g = svg('svg', {viewBox: '0 0 100 100', class: 'ui-plan-svg', role: 'img', 'aria-label': '樓層俯視圖：實線為已觀察路線，虛線為推測路線'});
    const grid = svg('pattern', {id: 'ui-grid', width: 10, height: 10, patternUnits: 'userSpaceOnUse'}); grid.append(svg('path', {d: 'M10 0H0V10', fill: 'none', stroke: 'var(--grid)', 'stroke-width': 0.4}));
    const defs = svg('defs'); defs.append(grid); g.append(defs, svg('rect', {x: 1, y: 1, width: 98, height: 98, rx: 2, fill: 'url(#ui-grid)', stroke: 'var(--line-strong)', 'stroke-width': 0.8}));
    if (plan.observed.length > 1) g.append(svg('polyline', {points: plan.observed.map(p => p.join(',')).join(' '), class: 'is-observed', fill: 'none', 'stroke-width': 1.4, 'stroke-linecap': 'round', 'stroke-linejoin': 'round'}));
    if (plan.blindVisible) g.append(svg('polyline', {points: plan.blind.map(p => p.join(',')).join(' '), class: 'is-inferred', fill: 'none', 'stroke-width': 1.4, 'stroke-dasharray': plan.dash, 'stroke-linecap': 'round', 'stroke-linejoin': 'round'}));
    for (const n of plan.nodes) {
      g.append(svg('rect', {x: n.x - 2, y: n.y - 1.5, width: 4, height: 3, rx: 0.8, class: n.isActive ? 'cam is-active' : 'cam'}));
      const t = svg('text', {x: n.x, y: n.y - 3, 'text-anchor': 'middle', class: 'cam-label'}); t.textContent = n.cameraId.replace(/^CAM_/, ''); g.append(t);
    }
    if (model.estimate.status === 'INFERRED' && plan.estimate) {
      const {xy, radius} = plan.estimate;
      if (Number.isFinite(radius)) g.append(svg('circle', {cx: xy[0], cy: xy[1], r: radius, class: 'ui-estimate-range'}));
      g.append(svg('circle', {cx: xy[0], cy: xy[1], r: 1.5, class: 'ui-estimate-point'}));
      const label = svg('text', {x: xy[0], y: xy[1] - 3, 'text-anchor': 'middle', class: 'ui-estimate-label'}); label.textContent = '系統估計（推論）'; g.append(label);
      box.append(el('p', '不確定範圍為圓形，未考慮牆；身分未確認', 'ui-note'));
    }
    const end = reacquireMarker(plan, reacq);
    if (end) {   // D139: the route's end is a real observation (from the tracked segment), the middle is inferred
      g.append(svg('circle', {cx: end[0], cy: end[1], r: 2.2, class: 'reacq-end', fill: 'none', 'stroke-width': 0.9}));
    }
    box.append(g);
    if (reacq) { const note = el('p', reacquiredText(reacq), 'ui-note ui-reacq'); note.id = 'ui-blind-end'; note.dataset.camera = reacq.cameraId; note.dataset.atUs = String(reacq.atUs); box.append(note); }
  }
  function renderJournal(resp, cm) {
    const merged = mergeFlicker(resp.single_view, JOURNAL_MERGE_GAP_US), rows = trackJournal(merged.segments, cm), key = JSON.stringify([rows, merged.merged, resp.output_sha256 ?? null]); if (trackParts.journalKey === key) return; trackParts.journalKey = key;
    const box = trackParts.journal; box.replaceChildren(el('span', '追蹤紀錄', 'ui-eyebrow'));
    if (merged.merged > 0 && presentOn()) { const n = el('p', `已合併 ${merged.merged} 次短暫離開（同一鏡頭 ${JOURNAL_MERGE_GAP_US / 1e6} 秒內離開又出現視為連續）`, 'ui-note ui-journal-merge'); n.id = 'ui-journal-merge'; box.append(n); }
    const agentLine = agentSummaryText(resp.agent); if (agentLine) { const n = el('p', agentLine, 'ui-note ui-journal-agent'); n.id = 'ui-journal-agent'; box.append(n); }
    for (const e of (resp.association_audit ?? []).filter(r => r.reason === 'AGENT_ASSOCIATION_HYPOTHESIS' || r.reason === 'OPERATOR_SELECTION')) {
      const n = el('p', `${wallClockText(cm, e.timestamp_us) ?? `${(e.timestamp_us / 1e6).toFixed(2)} s`} ${e.reason === 'OPERATOR_SELECTION' ? '手動選取' : 'Agent 決定'}改追 ${cameraName(e.to_camera_id)}${e.rule_override ? '（規則原本不接受）' : ''}`, 'ui-mono ui-small ui-journal-decision');
      n.dataset.reason = e.reason; box.append(n);
    }
    if (!rows.length) box.append(el('p', presentOn() ? '這段時間內沒有觀測紀錄' : '時間窗內無觀測紀錄', 'ui-muted ui-small'));
    for (const r of rows) { const row = el('div', undefined, 'ui-journal-row'); row.append(el('span', `${r.t} ${r.text}`, 'ui-mono'), el('span', r.tone === 'missing' ? stateWord('LOST') : stateWord(r.state), `ui-chip ui-chip-${r.tone}`)); box.append(row); }
  }

  // ---- case 3: replay of existing events --------------------------------------------------------------------------
  let case3Built = false, case3Scope = null, frame = null, wallParts = null;
  const eventLabel = e => e.label;
  function currentEventId() {
    if (integration()) return 'wall';
    if (cfg.ev) return cfg.ev;
    return new URL(url).searchParams.get('recording') === B05B_RECORDING_ID ? 'b05b' : 'wall';
  }
  function mountCase3() {
    const s = store.getState(), scope = JSON.stringify([integration(), presentOn(), s.activeRun?.run_id, s.bootstrap?.runs?.map(r => r.run_id)]);
    if (case3Scope !== scope) { case3Built = false; case3Scope = scope; }
    if (!case3Built) {
      case3Built = true; sCase3.replaceChildren();
      const bar = el('div', undefined, 'ui-events'); bar.id = 'ui-events'; bar.setAttribute('role', 'tablist');
      const cur = currentEventId();
      const entries = integration() ? (s.bootstrap?.runs ?? []).map((run, i) => ({id: run.run_id, label: eventDisplayName(run, {present: presentOn(), index: i}), kind: 'page', run})) : EVENTS;
      for (const e of entries) {
        const ok = available(e, cfg), b = el('button', ok ? eventLabel(e) : `${eventLabel(e)}（未啟動）`, 'ui-pillbtn', {type: 'button', 'data-event': e.id, role: 'tab'});
        b.disabled = !ok; b.setAttribute('aria-pressed', String(e.id === cur)); b.classList.toggle('on', e.id === cur);
        b.addEventListener('click', () => e.run ? selectSource(e.run.run_id) : chooseEvent(e)); bar.append(b);
      }
      const note = el('p', undefined, 'ui-muted ui-small ui-event-note'); note.id = 'ui-event-note'; note.textContent = EVENTS.find(e => e.id === cur)?.note ?? '';
      const stage = el('div', undefined, 'ui-case3-stage'); stage.id = 'ui-case3-stage';
      sCase3.append(bar, note, stage);
      // The existing playback widgets are reused as they are (their ids and listeners stay): wall, Q1/Q2 slots and the transport.
      for (const n of [ctx.legacy?.wallSlot, ctx.legacy?.q1Slot, ctx.legacy?.q2Slot]) if (n) stage.append(n);
      if (integration()) {
        if (ctx.legacy?.transport) ctx.legacy.transportHome?.append(ctx.legacy.transport);
        sCase3.append(buildWallTransport());
      }
      else if (ctx.legacy?.transport) {
        if (ctx.legacy.stopControl) ctx.legacy.stopControl.hidden = true;
        if (ctx.legacy.manualControls) ctx.legacy.manualControls.hidden = true;
        if (ctx.legacy.stopControl) ctx.legacy.transport.firstElementChild?.append(ctx.legacy.stopControl);
        if (ctx.legacy.manualControls) ctx.legacy.transport.append(ctx.legacy.manualControls);
        sCase3.append(ctx.legacy.transport);
      }
      frame = el('iframe', undefined, 'ui-embed', {title: '事件', referrerpolicy: 'no-referrer', sandbox: 'allow-scripts allow-same-origin allow-forms'}); frame.id = 'ui-event-frame'; frame.hidden = true;
      const notice = el('p', undefined, 'ui-feedback ui-embed-notice'); notice.id = 'ui-embed-notice'; notice.hidden = true; stage.append(frame, notice);
    }
    showEvent(currentEventId());
  }
  function buildWallTransport() {
    const bar = el('div', undefined, 'transport ui-wall-transport');
    const play = el('button', '▶', 'ui-play', {type: 'button', 'aria-label': '播放或暫停'}); play.id = 'ui-wall-play';   // D147-5: same icon button as tracking
    const clock = el('span', '', 'ui-mono'), speeds = new Map();
    play.addEventListener('click', () => { const value = ctx.wallPlayback?.get(); if (value) ctx.wallPlayback.set({playing: !value.playing}); updateWallTransport(); });
    bar.append(play, clock);
    const speedSel = el('select', undefined, 'ui-input ui-small ui-speed-select', {'aria-label': '播放速度'}); speedSel.id = 'ui-wall-speed';
    for (const speed of SUPPORTED_SPEEDS) speedSel.append(el('option', `${speed}×`, undefined, {value: String(speed)}));
    speedSel.addEventListener('change', () => { ctx.wallPlayback?.set({speed: Number(speedSel.value)}); updateWallTransport(); });
    bar.append(speedSel); speeds.set('select', speedSel);
    const scrub = el('input', undefined, 'ui-scrub', {type: 'range', min: 0, max: 0, step: 1, 'aria-label': '查看來源時間'}); scrub.id = 'ui-wall-scrub';
    scrub.addEventListener('input', () => { const value = Number(scrub.value), current = ctx.wallPlayback?.get(); if (current) ctx.wallPlayback.set({startUs: value, playing: false, restart: current.restart+1}); updateWallTransport(); }); bar.append(scrub);
    wallParts = {bar,play,clock,speeds,scrub}; updateWallTransport(); return bar;
  }
  function updateWallTransport() {
    if (!wallParts) return; const value = ctx.wallPlayback?.get(); if (!value) return;
    wallParts.play.textContent = value.playing ? '❚❚' : '▶'; wallParts.play.title = value.playing ? '暫停' : '播放'; wallParts.play.disabled = !(value.durationUs > 0);
    const cm = store.getState().activeRun?.clock_mapping, t0 = cm?.t0_us ?? 0, at = wallClockText(cm, t0 + value.tUs), endAt = wallClockText(cm, t0 + value.durationUs);
    wallParts.clock.textContent = at && endAt ? `${at} / ${endAt}` : `${(value.tUs/1e6).toFixed(2)} s / ${(value.durationUs/1e6).toFixed(2)} s`;
    wallParts.scrub.max = String(Math.max(0,value.durationUs-1)); wallParts.scrub.value = String(value.tUs);
    wallParts.speeds.get('select').value = String(value.speed);
  }
  function showEvent(id) {
    const e = EVENTS.find(x => x.id === id) ?? EVENTS[0], stage = sCase3.querySelector('#ui-case3-stage'), embedded = e.kind === 'embed';
    for (const b of sCase3.querySelectorAll('[data-event]')) { const current = integration() ? b.dataset.event === store.getState().activeRun?.run_id : b.dataset.event === e.id; b.classList.toggle('on', current); b.setAttribute('aria-pressed', String(current)); }
    const noteBox = sCase3.querySelector('#ui-event-note'), run = store.getState().activeRun;
    if (integration() && presentOn()) { noteBox.replaceChildren(`${eventDisplayName(run, {present: true, index: runIndex(run)})} · ${PLAIN.identity} `, info(techSummary([run?.source_kind ?? 'UNKNOWN', '物理通行與碰撞 UNKNOWN'])) ?? ''); }
    else noteBox.textContent = integration() ? `${eventDisplayName(run, {present: false})} · ${run?.source_kind ?? 'UNKNOWN'} · 身分未確認 · 物理通行與碰撞 UNKNOWN` : e.note;
    const src = embedded ? embedSrc(e, cfg, 'system', modeOf(e, cfg)) : null;
    frame.hidden = !embedded || !src;
    if (src && frame.getAttribute('src') !== src) frame.setAttribute('src', src); if (!src) frame.removeAttribute('src');
    const notice = sCase3.querySelector('#ui-embed-notice'); notice.hidden = !(embedded && !src); notice.textContent = embedded && !src ? 'UNKNOWN · 此事件尚未產生追蹤結果，或目標服務未啟動' : '';
    for (const n of [ctx.legacy?.wallSlot, ctx.legacy?.q1Slot, ctx.legacy?.q2Slot, ctx.legacy?.transport]) if (n) n.dataset.uiHiddenByEvent = String(embedded);
    stage.dataset.embedded = String(embedded);
    ctx.refreshWall?.();
  }
  function chooseEvent(e) {
    if (e.kind === 'page') { if (cfg.ev === e.id || (e.id === 'wall' && !cfg.ev && currentEventId() === 'wall')) return showEvent(e.id); globalThis.location?.assign?.(case3Url(e)); return; }
    showEvent(e.id);
  }
  ctx.setWallGate?.(() => screen === 'case3' && currentEventId() === 'wall' && !(sCase3.querySelector('#ui-case3-stage')?.dataset.embedded === 'true'));

  // ---- header context + badge -------------------------------------------------------------------------------------
  function renderHeader() {
    const s = store.getState();
    const runs = s.bootstrap?.runs ?? [], key = JSON.stringify([presentOn(), runs.map(r => [r.run_id, r.title])]);
    if (sourceKey !== key) { sourceKey = key; sourceSelect.replaceChildren(...runs.map((r, i) => el('option', eventDisplayName(r, {present: presentOn(), index: i}), undefined, {value: r.run_id}))); }
    sourceSelect.hidden = runs.length < 2; sourceSelect.value = s.activeRun?.run_id ?? '';
    const origin = s.responseOrigin ?? s.bootstrap?.data_origin ?? 'UNAVAILABLE', pres = sourcePresentation(origin, s.recordedKind ?? s.activeRun?.source_kind);
    const text = /SYNTHETIC/.test(pres.label) ? 'SYNTHETIC' : /PILOT/.test(pres.label) ? 'PILOT' : origin === 'RECORDED' ? 'REPLAY' : origin;
    if (presentOn()) { badge.replaceChildren(info(`${text} · ${pres.note}`, '資料來源') ?? ''); badge.title = ''; badge.dataset.tech = text; }
    else { badge.textContent = text; badge.title = pres.note; delete badge.dataset.tech; }
    const parts = [];
    if (screen === 'case1') {
      const f = search.lastForm, cat = ctx.coreCatalog?.() ?? {regions: [], aliases: {}};
      if (f) { const names = (f.regionIds ?? []).map(id => cat.regions.find(r => r.value === id)?.label ?? id); parts.push(...names); if (f.classLabel) parts.push(classDisplay(f.classLabel, cat.aliases)); parts.push(timeRangeText(f.start, f.end)); }
      ctxChip.textContent = parts.join(' · '); ctxChip.className = 'ui-chip-ctx';
    } else if (screen === 'case2') {
      ctxChip.textContent = '';
    } else { ctxChip.textContent = ''; }
    ctxChip.hidden = !ctxChip.textContent;
    for (const [id, b] of modeBtns) { b.classList.toggle('on', id === screen); b.setAttribute('aria-pressed', String(id === screen)); b.setAttribute('aria-selected', String(id === screen)); }
    layoutSeg.hidden = screen !== 'case2' || !s.coreTrackResponse || trackStopped;
    segSingle.classList.toggle('on', s.playbackMode === 'single'); segMulti.classList.toggle('on', s.playbackMode === 'multi');
    segSingle.setAttribute('aria-pressed', String(s.playbackMode === 'single')); segMulti.setAttribute('aria-pressed', String(s.playbackMode === 'multi'));
    burger.hidden = screen === 'case3';
    reviewButton.hidden = screen !== 'case2' || !s.coreTrackResponse || trackStopped;
    reviewButton.textContent = s.reviewMode ? '關閉證據' : '回看證據';
    reviewButton.setAttribute('aria-pressed', String(s.reviewMode));
  }

  // ---- reactions to store changes ---------------------------------------------------------------------------------
  function afterStore(s, prev) {
    if (coreDeepLink && screen === 'case1' && s.coreSearchResponse && s.coreSearchResponse !== prev?.coreSearchResponse && !search.startedAt) setQuery(settings.searchPanelOpen);
    if (coreDeepLink && screen === 'case2' && s.coreTrackResponse && s.coreTrackResponse !== prev?.coreTrackResponse && !track.startedAt) setQuery(false);
    // search result landed
    if (s.coreSearchResponse && s.coreSearchResponse !== prev?.coreSearchResponse && search.startedAt && search.logged !== s.coreSearchResponse) {
      search.logged = s.coreSearchResponse; const ms = performance.now() - search.startedAt; const n = s.coreSearchResponse.hits?.length ?? 0;
      logEvent(`查找完成，${n} 個畫面`, n ? 'OBSERVED' : 'MISSING'); pushHistory('find', ms);
      saveSnapshot({...runIds(), lastSearch: {ms, total: n, perCamera: countsFromSearch(s.coreSearchResponse)}});
      if (screen === 'case1') setQuery(settings.searchPanelOpen);
    }
    // Start at the requested window. Manual re-selection starts at its observation.
    if (s.coreTrackResponse && s.coreTrackResponse !== prev?.coreTrackResponse) {
      const [startUs, asOfUs] = playbackBounds(s);
      const manualAt = s.coreTrackResponse.manual_seed?.at_us;
      firstLockUs = manualAt == null ? firstObservedSegmentUs(s.coreTrackResponse.single_view, {startUs, asOfUs}) : null;
      const to = manualAt ?? startUs;
      if (manualAt != null && s.playing) store.dispatch({type: 'PAUSE'});
      if (s.tUs !== to) store.dispatch({type: 'SET_T_US', tUs: to});
    }
    if (s.coreTrackResponse && s.coreTrackResponse !== prev?.coreTrackResponse && track.startedAt && track.logged !== s.coreTrackResponse) {
      track.logged = s.coreTrackResponse; const ms = performance.now() - track.startedAt;
      pushHistory('lock', ms);
      const view = trackView();
      saveSnapshot({...runIds(), lastTrack: {lockMs: ms, classLabel: track.lastForm?.classLabel ?? null, cameraId: view?.singleView?.activeCameraId ?? null, state: trackStateChip(view).text, blindShare: blindShare(s.coreTrackResponse.single_view), autoSeed: !s.coreTrackResponse.manual_seed?.applied, reasons: view?.reasons ?? []}});
      logEvent(`追蹤${trackStateChip(view).text === 'UNKNOWN' ? '：' + s.coreTrackResponse.status : '已鎖定'}`, trackStateChip(view).text === 'OBSERVED' ? 'OBSERVED' : 'UNKNOWN');
      if (screen === 'case2') setQuery(false);
      // first lock: start playing when the source allows it
      if (!track.playAtMatch && !s.coreTrackResponse.manual_seed && canPlayNow(s) && !s.playing) store.dispatch({type: 'PLAY'});
    }
    // segment changes while playing → event log + snapshot
    if (s.coreTrackResponse && track.logged === s.coreTrackResponse) {
      const v = trackView(), seg = v?.singleView?.activeSegment; const key = seg ? `${seg.kind}|${seg.camera_id}|${seg.range_us?.[0]}` : null;
      if (key && key !== track.segKey) {
        const first = track.segKey === null; track.segKey = key;
        if (!first) { const chip = trackStateChip(v); logEvent(seg.kind === 'ON_CAMERA' ? `切到 ${seg.camera_id}` : seg.kind === 'GAP' ? '盲區，預測路線' : '目標遺失', seg.kind === 'ON_CAMERA' ? 'OBSERVED' : seg.kind === 'GAP' ? 'INFERRED' : 'MISSING');
          saveSnapshot({lastTrack: {...(snapshot.lastTrack ?? {}), cameraId: v.singleView.activeCameraId, state: chip.text}}); }
      }
    }
  }
  function render() {
    if (destroyed) return;
    renderHeader(); renderProgress();
    const inReview = store.getState().reviewMode && screen === 'case2' && !trackStopped;
    if (inReview && !reviewPanel) {
      reviewPanel = mountReviewPanel({doc, host: workspace, store, onSeek: tUs => {
        store.dispatch({type: 'PAUSE'});
        store.dispatch({type: 'SET_T_US', tUs});
      }});
    } else if (!inReview && reviewPanel) { reviewPanel.destroy(); reviewPanel = null; }
    if (screen === 'case1') renderCase1();
    else if (screen === 'case2') renderCase2();
    else if (screen === 'case3') mountCase3();
  }
  let prevState = store.getState();
  disposers.push(store.subscribe(s => { q2.modeSync?.(s); afterStore(s, prevState); const prev = prevState; prevState = s; if (s.bootstrap !== prev.bootstrap || s.activeRun !== prev.activeRun) renderCatalog(); render(); }));
  const unsubCatalog = ctx.subscribeCatalog?.(renderCatalog); if (unsubCatalog) disposers.push(unsubCatalog);
  const noteTimer = setInterval(() => { if (screen === 'case2' && trackParts.actual) trackParts.actual.textContent = shownSpeedNote(); if (screen === 'case3') updateWallTransport(); }, 500);
  disposers.push(() => clearInterval(noteTimer));
  const onStorage = e => { if (e.key === null || e.key === 'amidst.ui.settings.v1') settings = loadSettings(storage); };
  globalThis.addEventListener?.('storage', onStorage); disposers.push(() => globalThis.removeEventListener?.('storage', onStorage));

  // ---- start ------------------------------------------------------------------------------------------------------
  if (!settings.coverAnimation) host.classList.add('no-cover-anim');
  store.dispatch({type: 'SET_SWITCH_MODE', value: settings.switchMode});
  renderCatalog();
  const initial = route.initial ?? (settings.coverAnimation ? 'cover' : nextAfterCover(settings));
  go(initial);
  // N1 Spotlight: the parse fills the chosen query window; Enter in the bar (`run: true`) also starts that query
  // (2026-11-17). Called without options it only fills the window, as before.
  function applyParsedQuery(parse, result = null, {kind = null, run = false} = {}, isCurrent = () => true) {
    const activeRun = store.getState().activeRun;
    const plan = planFromParse(parse, activeRun, screen, kind);
    go(plan.screen);
    const w = plan.kind === 'track' ? q2 : q1;
    w.form.regions.clear(); for (const id of plan.regionIds) w.form.regions.add(id);
    const unsupportedColor = plan.kind === 'track' && plan.colorLabel && activeRun?.core_tracking?.color_filter === false;
    w.form.classLabel = plan.classLabel || (parse.time && !plan.regionIds.length ? w.form.classLabel || 'person' : '');
    w.form.colorLabel = unsupportedColor ? '' : plan.colorLabel;
    const fallback = result?.fallbackTrail?.filter(step => step.outcome !== 'OK') ?? [];
    if (result?.parser) logEvent('自然語言解析 · ' + result.parser, 'OBSERVED');
    if (fallback.length) {
      plan.notes.push('使用 ' + result.parser + ' 解析（' + fallback.map(step => step.parser + ' ' + step.outcome).join('、') + '）');
    }
    const window = plan.start && plan.end ? plan : run && !parse.time ? recordingWindow(activeRun?.clock_mapping) : null;
    if (window) { w.start.value = window.start; w.end.value = window.end; }
    renderCatalog(); setQuery(true);
    const notes = unsupportedColor ? [...plan.notes, '此來源不支援按顏色追蹤，請在「資料來源」選擇有顏色追蹤的錄影'] : plan.notes;
    w.feedback.textContent = notes.join('；'); w.feedback.dataset.state = notes.length ? 'error' : '';
    if (!run) return plan;
    return runSpotlightQuery();

    async function runSpotlightQuery() {
      if (unsupportedColor) throw new Error('COLOR_TRACKING_UNSUPPORTED');
      if (!window) throw new Error('CLOCK_MAPPING_MISSING');
      const playAtMatch = integration() && Boolean(plan.classLabel);
      const response = await submitQuery(w, null, playAtMatch);
      if (destroyed || !isCurrent() || store.getState().activeRun !== activeRun) return plan;
      if (!response?.ok) throw new Error(response?.code ?? 'REQUEST_FAILED');
      if (notes.length && !w.feedback.textContent) { w.feedback.textContent = notes.join('；'); w.feedback.dataset.state = 'error'; }
      if (!playAtMatch) {
        if (plan.kind === 'search' && response.data.hits?.length === 0) throw new Error('NO_MATCH');
        return plan;
      }

      const data = plan.kind === 'track' ? store.getState().coreTrackResponse : store.getState().coreSearchResponse;
      if (data !== response.data) return plan;
      const startUs = spotlightPlaybackStart(plan.kind, data);
      if (startUs === null) throw new Error('NO_MATCH');
      if (plan.kind === 'track') {
        store.dispatch({type: 'SET_T_US', tUs: startUs});
        store.dispatch({type: 'PLAY'});
      } else {
        const wall = ctx.wallPlayback?.get();
        if (wall) {
          ctx.wallPlayback.set({selection: {kind: 'run', scene_id: activeRun.scene_id, run_id: activeRun.run_id},
            cameras: null, startUs, playing: true, restart: wall.restart + 1});
          go('case3');
        }
      }
      return plan;
    }
  }
  const spotlight = ctx.api?.nlParse ? mountSpotlight({host, store, api: ctx.api, getMode: () => settings.nlParser, apply: applyParsedQuery}) : null;
  if (spotlight) { searchBtn.addEventListener('click', () => spotlight.toggle()); disposers.push(() => spotlight.destroy()); } else searchBtn.hidden = true;
  disposers.push(() => boxSource.destroy());
  disposers.push(() => reviewPanel?.destroy());
  return {
    get screen() { return screen; }, go, setQuery, applyParsedQuery, spotlight,
    get settings() { return settings; },
    destroy() { destroyed = true; for (const d of disposers.splice(0)) d(); closeLightbox(); host.replaceChildren(); },
  };
}
