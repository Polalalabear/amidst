// N1 Spotlight bar (macOS-Spotlight style): ⌘K / Ctrl+K or the magnifier opens it; ↑↓ pick a result row, Enter enters it and
// runs the query in that window (2026-11-17), Esc closes.
// DOM only; behaviour lives in nl-spotlight-model.mjs. The key never reaches the browser: parsing is a server call (api.nlParse).
import {checkSpotlightQuery, chipsFromParse, createSpotlight, sameSpotlightConditions} from './nl-spotlight-model.mjs';

const OUTSIDE_RECORDING = new Set(['OUT_OF_RANGE', 'TIME_SCOPE_OUT_OF_RANGE', 'TIME_SCOPE']);
const EDIT_QUERY = new Set(['UNRECOGNIZED_CONDITION', 'AMBIGUOUS_TARGET', 'COLOR_REQUIRES_PERSON',
  'TRACK_LOCATION_UNSUPPORTED', 'TRACK_CLASS_UNSUPPORTED', 'PARSER_CONFLICT']);
const ERRORS = Object.freeze({
  TIME_EXPRESSION_INVALID: '請輸入有效的當地時間，區間結束須晚於開始',
  UNRECOGNIZED_CONDITION: '請修改「未辨識」的條件。若有輸入相對時間，請填入由早到晚的起訖時間',
  AMBIGUOUS_TARGET: '一次只能查一種類別和一種衣色，請分開查詢',
  COLOR_REQUIRES_PERSON: '顏色條件只支援人物衣色',
  TRACK_LOCATION_UNSUPPORTED: '追蹤暫不支援地點限制。可先查找地點，再從結果選擇要追蹤的人',
  TRACK_CLASS_UNSUPPORTED: '目前只能追蹤人物',
  PARSER_CONFLICT: '解析結果改變了原句的條件，請改寫後重試',
  SOURCE_CHANGED: '錄影來源已切換，請重新送出',
  FEATURE_REQUIRED: '請輸入要追蹤的特徵',
  LOCATION_OR_FEATURE_REQUIRED: '請輸入要查找的地點或特徵',
  CLOCK_MAPPING_MISSING: '請選擇一個有展示時鐘對應的來源',
  DataIntegrityError: '此來源的時鐘對應資料無法使用，請改選其他來源',
  COLOR_TRACKING_UNSUPPORTED: '此來源不支援按顏色追蹤',
  NO_RUN: '尚無來源，無法解析', NL_PARSE_REQUEST: '句子或來源不正確', NL_PARSE_SCHEMA: '伺服器回應格式不符', TIMEOUT: '伺服器沒有回應，請再試一次', FORBIDDEN_INFERENCE_INPUT: '句子不合規則（1–200 字）'});
export const PLACEHOLDER = '例如：14:10:20～14:10:35 追蹤紅衣的人';

export function mountSpotlight({host, store, api, getMode = () => 'RULES', apply, win = globalThis, debounceMs = 220, clientTimeoutMs = 10000}) {
  const doc = host.ownerDocument;
  const el = (tag, text, cls, attrs) => { const n = doc.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; for (const [k, v] of Object.entries(attrs ?? {})) n.setAttribute(k, v); return n; };
  const overlay = el('div', undefined, 'nl-spot', {'data-open': 'false', 'aria-hidden': 'true'}); overlay.id = 'nl-spot'; overlay.inert = true;
  const backdrop = el('div', undefined, 'nl-spot-backdrop');
  const panel = el('div', undefined, 'nl-spot-panel', {role: 'dialog', 'aria-modal': 'true', 'aria-label': '自然語言查詢'});
  const row = el('div', undefined, 'nl-spot-row');
  const input = el('input', undefined, 'nl-spot-input', {type: 'text', placeholder: PLACEHOLDER, autocomplete: 'off', spellcheck: 'false', maxlength: '200', 'aria-label': '用一句話描述要查找或追蹤的目標'}); input.id = 'nl-spot-input';
  row.append(el('span', '⌕', 'nl-spot-icon', {'aria-hidden': 'true'}), input);
  const chipsBox = el('div', undefined, 'nl-spot-chips', {'aria-live': 'polite'}); chipsBox.id = 'nl-spot-chips';
  const list = el('div', undefined, 'nl-spot-results', {role: 'listbox', 'aria-label': '查詢方式'}); list.id = 'nl-spot-results';
  const status = el('p', undefined, 'nl-spot-status', {role: 'status'}); status.id = 'nl-spot-status';
  const foot = el('div', undefined, 'nl-spot-foot'); const hint = el('span'), meta = el('span', undefined, 'nl-spot-meta'); meta.id = 'nl-spot-meta'; foot.append(hint, meta);
  // #863: the parser is chosen only in the admin page (settings.nlParser via getMode); the box neither shows nor switches it.
  const chosenMode = () => getMode();
  const overlap = el('button', '搜尋可用時段', 'ui-btn ui-small', {type: 'button'});
  overlap.hidden = true;
  overlap.addEventListener('click', () => controller.submit({acceptPartial: true}));
  panel.append(row, chipsBox, list, status, overlap, foot); overlay.append(backdrop, panel); host.append(overlay);

  let timer = null;
  const run = () => store.getState().activeRun;
  const call = async (r, text, parserMode, options) => {
    if (!r) throw new Error('NO_RUN');
    let guard; const res = await Promise.race([api.nlParse(r, text, parserMode, options), new Promise((_, rej) => { guard = win.setTimeout(() => rej(new Error('TIMEOUT')), clientTimeoutMs); })]).finally(() => win.clearTimeout(guard)); if (!res.ok) {
      const error = new Error(res.error?.code ?? 'PARSE_FAILED');
      error.timeScope = res.error?.timeScope;
      throw error;
    }
    return {run: r, parse: res.data, chips: chipsFromParse(res.data, r), parser: res.data.parser, latency_ms: res.data.latency_ms, cost_usd: res.data.cost_usd, fallbackTrail: res.data.fallback_trail};
  };
  const controller = createSpotlight({
    parsePreview: text => call(run(), text, 'RULES'),    // live chips never spend an API call
    async parseFinal(text, options) {
      const source = run(), mode = chosenMode();
      const rules = await call(source, text, 'RULES', options);
      if (mode === 'RULES' || rules.parse.unrecognized.length) return rules;
      const result = await call(source, text, mode, options);
      return {...result, rulesParse: rules.parse};
    },
    apply(parse, result, options, isCurrent) {
      if (result.run !== run()) throw new Error('SOURCE_CHANGED');
      const rules = result.rulesParse ?? parse;
      checkSpotlightQuery(rules, result.run, options.kind);
      if (!sameSpotlightConditions(rules, parse)) throw new Error('PARSER_CONFLICT');
      if (parse !== rules) checkSpotlightQuery(parse, result.run, options.kind);
      return apply(parse, result, options, isCurrent);
    },
    schedule: fn => { win.clearTimeout(timer); timer = win.setTimeout(fn, debounceMs); },
    onChange: render,
  });

  let lastStatus = 'idle';
  function render(s) {
    const returnToInput = s.status === 'error' && ['parsing', 'querying'].includes(lastStatus);
    lastStatus = s.status;
    overlay.dataset.open = String(s.open); overlay.setAttribute('aria-hidden', String(!s.open)); overlay.inert = !s.open;
    if (!s.open) return;
    if (input.value !== s.text) input.value = s.text;
    chipsBox.replaceChildren(...s.chips.map(c => el('span', c.text, `nl-chip nl-chip-${c.kind}`, {'data-kind': c.kind})));
    list.replaceChildren(...s.options.map((o, i) => {
      const on = i === s.selected;
      const r = el('div', undefined, 'nl-spot-result', {role: 'option', 'aria-selected': String(on), 'data-kind': o.kind, id: `nl-spot-opt-${i}`});
      r.append(el('span', o.title, 'nl-spot-result-title'), el('span', o.detail, 'nl-spot-result-detail'), el('span', on ? 'Enter ↵' : '', 'nl-spot-result-key'));
      r.addEventListener('mousemove', () => { if (controller.state.selected !== i) controller.select(i); });
      r.addEventListener('click', () => { controller.select(i); controller.submit(); });
      return r;
    }));
    if (s.options.length) input.setAttribute('aria-activedescendant', `nl-spot-opt-${s.selected}`); else input.removeAttribute('aria-activedescendant');
    const empty = s.text.trim() && !s.chips.length && s.status === 'previewed';
    let notice = `查詢失敗。${ERRORS[s.error] ?? s.error}`;
    if (s.error === 'NO_MATCH') notice = '沒有符合條件的結果';
    else if (OUTSIDE_RECORDING.has(s.error)) notice = '此段錄影沒有涵蓋查詢時間';
    else if (s.error === 'TIME_SCOPE_PARTIAL') notice = '部分查詢時間超出錄影範圍';
    else if (EDIT_QUERY.has(s.error)) notice = `未送出查詢。${ERRORS[s.error]}`;
    status.textContent = s.status === 'previewing' ? '解析中…' : s.status === 'parsing' ? '解析中…' :
      s.status === 'querying' ? '查詢中…' : s.status === 'error' ? notice : empty ? '沒有辨識出任何條件' : '';
    const wall = values => values.map(value => value.slice(11, 19)).join('～');
    if (s.status === 'error' && Array.isArray(s.timeScope?.requested) && Array.isArray(s.timeScope?.available)) {
      status.textContent += '。查詢 ' + wall(s.timeScope.requested) + '，錄影可用 ' + wall(s.timeScope.available);
    }
    overlap.hidden = s.status !== 'error' || s.error !== 'TIME_SCOPE_PARTIAL' || !s.timeScope;
    if (returnToInput) input.focus();
    status.dataset.state = s.status;
    hint.textContent = '↑↓ 選擇　Enter 進入並開始查詢　Esc 關閉';
    meta.textContent = s.parser ? `${s.latency_ms == null ? '—' : s.latency_ms.toFixed(1) + ' ms'} · ${s.cost_usd == null ? '費用 UNKNOWN' : '$' + s.cost_usd}` : '';
  }
  input.addEventListener('input', () => controller.setText(input.value));
  input.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); controller.submit(); }
    else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && !e.isComposing) { e.preventDefault(); controller.move(e.key === 'ArrowDown' ? 1 : -1); }
    else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); controller.close(); }
  });
  backdrop.addEventListener('click', () => controller.close());
  const toggle = () => { controller.toggle(); if (controller.state.open) win.requestAnimationFrame?.(() => input.focus()); };
  const onKey = e => {
    if (e.key === 'Escape' && controller.state.open) { e.preventDefault(); controller.close(); return; }   // Esc works even when focus left the input
    if ((e.metaKey || e.ctrlKey) && !e.altKey && String(e.key).toLowerCase() === 'k') { e.preventDefault(); toggle(); } };
  doc.addEventListener('keydown', onKey);
  return {controller, toggle, open: () => { if (!controller.state.open) toggle(); }, close: () => controller.close(),
    destroy() { win.clearTimeout(timer); doc.removeEventListener('keydown', onKey); overlay.remove(); }};
}
