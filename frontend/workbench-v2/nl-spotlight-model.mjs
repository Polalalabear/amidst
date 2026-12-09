// N1 Spotlight: pure model. Turns a parse (docs/contracts/NL_QUERY_PARSE_V1.md) into chips and into a plan for the existing
// tag panel. Nothing here runs a query; vocabulary labels come from the run (same source as the tag panel menus).
import {classDisplay, colorDisplay, firstObservedSegmentUs, wallClockText} from './ui-model.mjs';
import {trackClassSupport} from './core-search-track-model.mjs';
import {placeName} from './place-names.mjs';

export const PARSER_MODES = Object.freeze([['RULES', '固定句型'], ['LOCAL', '本機模型'], ['API', 'API']]);
export const UNRECOGNIZED_LABEL = '未辨識';

function eventClockTime(mapping, seconds) {
  return wallClockText(mapping, Math.round(seconds * 1e6), {fractional: true});
}

function elapsedTime(seconds) {
  const whole = Math.floor(seconds);
  const suffix = (seconds - whole).toFixed(6).slice(1).replace(/0+$/, '').replace(/^\.$/, '');
  const minutes = String(Math.floor(whole / 60) % 60).padStart(2, '0');
  return `${Math.floor(whole / 3600)}:${minutes}:${String(whole % 60).padStart(2, '0')}${suffix}`;
}

export function spotlightPlaybackStart(kind, response) {
  const [startUs, endUs] = response.resolved_time?.source_range_us ?? [];
  if (!Number.isSafeInteger(startUs) || !Number.isSafeInteger(endUs) || startUs >= endUs) return null;
  if (kind === 'track') {
    return firstObservedSegmentUs(response.single_view, {startUs, asOfUs: Math.min(endUs, response.as_of_us ?? endUs)});
  }
  const starts = (response.hits ?? []).filter(hit => hit.target_observed)
    .map(hit => hit.source_range_us?.[0]).filter(t => Number.isSafeInteger(t) && t >= startUs && t < endUs);
  return starts.length ? Math.min(...starts) : null;
}

export function chipsFromParse(parse, run) {
  if (!parse) return [];
  const chips = [];
  if (parse.action) chips.push({kind: 'action', text: parse.action});
  const regions = new Map((run?.region_catalog?.regions ?? []).map(r => [r.region_id, r.label]));
  const aliases = run?.supported_classes?.aliases ?? {}, classes = new Set(run?.supported_classes?.class_labels ?? []);
  for (const id of parse.location ?? []) chips.push({kind: 'location', text: placeName(id, regions.get(id)), value: id});
  for (const t of parse.target ?? []) chips.push({kind: 'target', text: classes.has(t) ? classDisplay(t, aliases) : colorDisplay(t), value: t});
  if (parse.time) {
    const start = eventClockTime(run?.clock_mapping, parse.time.start), end = eventClockTime(run?.clock_mapping, parse.time.end);
    const text = start && end ? `${start} – ${end}` : `錄影經過 ${elapsedTime(parse.time.start)} – ${elapsedTime(parse.time.end)}`;
    chips.push({kind: 'time', text});
  }
  for (const u of parse.unrecognized ?? []) chips.push({kind: 'unrecognized', text: `${UNRECOGNIZED_LABEL}：${u}`, value: u});
  return chips;
}

// Result rows for the bar (arrow keys pick, Enter enters). The sentence's action cue goes first; without a cue the search
// window is first, whatever tab is open: the top search box is a search entry, tracking needs an explicit 「追蹤」 or a pick.
export function optionsFromParse(parse, chips = []) {
  if (!parse) return [];
  const detail = chips.filter(c => c.kind === 'location' || c.kind === 'target' || c.kind === 'time').map(c => c.text);
  const search = {kind: 'search', title: '查找', detail: detail.length ? detail.join(' · ') : '開啟查找窗'};
  const trackDetail = chips.filter(c => c.kind === 'target' || c.kind === 'time').map(c => c.text);
  const track = {kind: 'track', title: '追蹤', detail: trackDetail.length ? trackDetail.join(' · ') : '開啟追蹤窗'};
  return parse.action === '追蹤' ? [track, search] : [search, track];
}

function targetLabels(parse, run) {
  const labels = parse.target ?? [];
  const catalog = run?.supported_classes;
  const classes = labels.filter(label => catalog?.class_labels?.includes(label));
  const colors = labels.filter(label => catalog?.color_vocabulary?.labels?.includes(label));
  return {classes, colors};
}

// Check what the selected query window can actually send, before it changes the form or runs a query.
export function checkSpotlightQuery(parse, run, kind) {
  const {classes, colors} = targetLabels(parse, run);
  if (classes.length > 1 || colors.length > 1) throw new Error('AMBIGUOUS_TARGET');
  if (parse.unrecognized?.length || classes.length + colors.length !== (parse.target ?? []).length ||
      (parse.location ?? []).some(id => !run?.region_catalog?.regions?.some(region => region.region_id === id))) {
    throw new Error('UNRECOGNIZED_CONDITION');
  }
  if (colors.length && classes.length && classes[0] !== 'person') throw new Error('COLOR_REQUIRES_PERSON');
  if (kind === 'track') {
    if (parse.location?.length) throw new Error('TRACK_LOCATION_UNSUPPORTED');
    if (classes.length && trackClassSupport(classes[0]) !== 'SUPPORTED') throw new Error('TRACK_CLASS_UNSUPPORTED');
    if (colors.length && run?.core_tracking?.color_filter === false) throw new Error('COLOR_TRACKING_UNSUPPORTED');
  }
}

// The optional model must preserve the conditions recognized from the original sentence.
export function sameSpotlightConditions(a, b) {
  const kind = p => p.action === '追蹤' ? 'track' : 'search';
  const sameLabels = (left = [], right = []) => left.length === right.length && left.every(label => right.includes(label));
  return kind(a) === kind(b) && sameLabels(a.location, b.location) && sameLabels(a.target, b.target) &&
    a.time?.start === b.time?.start && a.time?.end === b.time?.end;
}

// Plan for the existing query windows. `kind` (the row the user entered) wins; otherwise the action cue; otherwise search.
// `currentScreen` is kept for callers but no longer picks the window (2026-11-17: typing in the 追蹤 tab must reach 查找).
export function planFromParse(parse, run, currentScreen = null, kindOverride = null) {
  const {classes, colors} = targetLabels(parse, run);
  void currentScreen;
  const kind = kindOverride === 'track' || kindOverride === 'search' ? kindOverride : parse.action === '追蹤' ? 'track' : 'search';
  const notes = [];
  let classLabel = classes[0] ?? '';
  const colorLabel = colors[0] ?? '';
  if (colorLabel && !classLabel) classLabel = 'person';   // colour is a property of person in the tag panel
  let regionIds = [...(parse.location ?? [])];
  if (kind === 'track' && regionIds.length) { notes.push('追蹤不使用地點，已略過'); regionIds = []; }
  if (kind === 'track' && classLabel && trackClassSupport(classLabel) !== 'SUPPORTED') { notes.push('追蹤目前只支援人物，特徵未填入'); classLabel = ''; }
  const mapping = run?.clock_mapping;
  let start = null, end = null;
  if (parse.time) {
    start = eventClockTime(mapping, parse.time.start); end = eventClockTime(mapping, parse.time.end);
    if (!start || !end) { notes.push('此來源沒有時鐘對照，時間未填入'); start = end = null; }
  }
  if (parse.unrecognized?.length) notes.push(`${UNRECOGNIZED_LABEL}：${parse.unrecognized.join('、')}`);
  return {kind, screen: kind === 'track' ? 'case2' : 'case1', regionIds, classLabel, colorLabel: classLabel === 'person' ? colorLabel : '', start, end, notes};
}

// Controller: open/close state, debounced live preview (always RULES: no paid call per keystroke) and Enter. DOM-free.
export function createSpotlight({parsePreview, parseFinal, apply, schedule = fn => { fn(); }, onChange = () => {}}) {
  const state = {open: false, text: '', chips: [], options: [], selected: 0, manual: false, status: 'idle', parser: null, latency_ms: null, cost_usd: null, error: null, timeScope: null};
  let seq = 0;
  const emit = () => onChange({...state, chips: [...state.chips], options: [...state.options]});
  const reset = () => { state.text = ''; state.chips = []; state.options = []; state.selected = 0; state.manual = false; state.status = 'idle'; state.parser = state.latency_ms = state.cost_usd = state.error = state.timeScope = null; };
  const showError = (error, clearPreview = false) => {
    if (clearPreview) { state.chips = []; state.options = []; state.selected = 0; }
    state.status = 'error'; state.error = error.message ?? String(error); state.timeScope = error.timeScope ?? null;
  };
  const show = r => {
    const before = state.options[state.selected]?.kind;
    state.chips = r.chips ?? []; state.parser = r.parser ?? null; state.latency_ms = r.latency_ms ?? null; state.cost_usd = r.cost_usd ?? null;
    state.options = r.parse ? optionsFromParse(r.parse, state.chips) : [];
    const keep = state.options.findIndex(o => o.kind === before); state.selected = keep >= 0 && state.manual ? keep : 0;
  };
  return {
    get state() { return state; },
    open() { if (!state.open) { state.open = true; reset(); emit(); } },
    close() { seq++; state.open = false; reset(); emit(); },
    toggle() { state.open ? this.close() : this.open(); },
    // Arrow keys: move the highlighted row (wraps). A manual pick survives later previews of the same sentence.
    move(delta) { const n = state.options.length; if (!n) return; state.selected = ((state.selected + delta) % n + n) % n; state.manual = true; emit(); },
    select(index) { if (index >= 0 && index < state.options.length) { state.selected = index; state.manual = true; emit(); } },
    setText(text) {
      state.text = String(text); const mine = ++seq; state.manual = false;
      const sentence = state.text.trim();
      if (!sentence) { state.chips = []; state.options = []; state.selected = 0; state.status = 'idle'; state.error = null; state.timeScope = null; emit(); return; }
      state.status = 'previewing'; state.error = state.timeScope = null; emit();
      schedule(async () => {
        if (!state.open || mine !== seq) return;
        try { const r = await parsePreview(sentence); if (mine !== seq) return; show(r); state.status = 'previewed'; state.error = null; }
        catch (e) { if (mine !== seq) return; showError(e, true); }
        emit();
      });
    },
    // Enter: enter the highlighted row (first row when none was picked) and run it. The chosen window is fixed before the
    // final parse so a slower parser cannot change what the user picked.
    async submit({acceptPartial = false} = {}) {
      const text = state.text.trim(); if (!text || state.status === 'parsing' || state.status === 'querying') return false;
      const picked = state.options[state.selected]?.kind ?? null, manual = Boolean(state.manual);
      const mine = ++seq; state.status = 'parsing'; emit();
      try {
        const r = await parseFinal(text, {acceptPartial}); if (mine !== seq) return false;
        show(r); state.status = 'querying'; state.error = state.timeScope = null; emit();
        const kind = manual ? picked : optionsFromParse(r.parse, state.chips)[0]?.kind ?? picked;
        await apply(r.parse, r, {kind, run: true}, () => mine === seq);
        if (mine !== seq) return false;
        this.close(); return true;
      } catch (e) { if (mine !== seq) return false; showError(e, state.status === 'parsing'); emit(); return false; }
    },
  };
}
