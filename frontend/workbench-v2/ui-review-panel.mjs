// Read-only step-by-step decision view opened from the front desk or ?mode=review.
// Read the tracking response already held by this screen. The collapsed row explains the decision;
// the expanded row keeps the verbatim values from the allowlist. Never mounted in presentation mode.

import {cameraName} from './place-names.mjs';

const READ_FLAG = 'g' + 't_read';   // the response's own "no reference data read" flag, printed as is
const FIELDS = [
  ['from_camera_id', '來源鏡頭'], ['to_camera_id', '候選鏡頭'], ['reason', '決策／原因碼'], ['decision_source', '決策來源'], ['decided_by', '決定者'], ['link_kind', '連結種類'],
  ['evidence_state', '證據狀態'], ['confidence', '信心'], ['gap_us', '空檔 (µs)'], ['candidate_tracks', '候選'],
  ['adopted_track_ref', '採用'], ['rule_answer', 'Baseline 答案'], ['fallback_reason', 'fallback 原因'], ['rule_override', '覆寫 Baseline'],
  ['model', '模型'], ['detections', '偵測數'], ['frames_attached', '附影格數'], ['identity_verdict', '身分'],
];
const val = v => v === null || v === undefined ? 'UNKNOWN' : typeof v === 'object' ? JSON.stringify(v) : String(v);

const DECISION_COPY = Object.freeze({
  OPERATOR_SELECTION: '操作員選定候選',
  CURRENT_CAMERA_STILL_OBSERVED: '原鏡頭仍有追蹤觀測',
  DEMO_ASSOCIATION_HYPOTHESIS: 'Baseline 採用候選關聯',
  AGENT_ASSOCIATION_HYPOTHESIS: '採用 Agent 的候選關聯',
  AMBIGUOUS_FIRST_SEED: '有數個起始候選，尚未選定',
  AMBIGUOUS_HANDOFF: '候選關聯不明，這筆未採用',
  WAITING_FOR_LOCAL_TRACK: '等待原鏡頭恢復追蹤',
  SAME_CAMERA_DISPLACEMENT_EXCEEDED: '同鏡候選位移過大，這筆未採用',
});

function decisionTitle(row) {
  const label = Object.hasOwn(DECISION_COPY, row.reason)
    ? DECISION_COPY[row.reason] : row.reason == null ? '決策原因未提供' : '其他決策紀錄';
  const cameras = [];
  if (row.from_camera_id) cameras.push(`來源 ${cameraName(row.from_camera_id)}`);
  if (row.to_camera_id) cameras.push(`候選 ${cameraName(row.to_camera_id)}`);
  return cameras.length ? `${label}（${cameras.join('、')}）` : label;
}

// One row per association_audit entry, oldest first. `fields` keeps only the response's own values, in a fixed order.
export function decisionRows(response) {
  const audit = Array.isArray(response?.association_audit) ? response.association_audit : [];
  const sightings = Array.isArray(response?.sightings) ? response.sightings : [];
  return audit.map(a => {
    const fields = FIELDS.filter(([k]) => Object.hasOwn(a, k)).map(([k, label]) => ({key: k, label, value: val(a[k])}));
    if (a.answer && typeof a.answer === 'object') {
      const {answer, camera_id, reason_codes} = a.answer;
      fields.push({key: 'answer', label: 'Agent 答案', value: val(answer)}, {key: 'answer.camera_id', label: 'Agent 選鏡頭', value: val(camera_id)}, {key: 'answer.reason_codes', label: 'Agent 理由碼', value: val(reason_codes)});
    }
    const evidence = sightings.filter(s => a.to_track_ref && s.track_ref === a.to_track_ref).flatMap(s => s.observation_ids ?? []);
    return {
      timestamp_us: a.timestamp_us ?? null,
      from: a.from_camera_id ?? null, to: a.to_camera_id ?? null,
      title: decisionTitle(a),
      fields,
      evidence: {count: evidence.length, first: evidence[0] ?? null, last: evidence.at(-1) ?? null},
      hasMissing: !Object.hasOwn(a, 'decision_source') && !Object.hasOwn(a, 'decided_by'),
    };
  }).sort((x, y) => (x.timestamp_us ?? 0) - (y.timestamp_us ?? 0));
}

export function reviewSummary(response) {
  const p = response?.provenance ?? {}, ag = response?.agent ?? null;
  return {
    producer: val(p.producer), read_flag: val(p[READ_FLAG]), parameter_mode: val(p.parameter_mode), formal_eligible: val(p.formal_eligible),
    agent: ag ? {switch_mode: val(ag.switch_mode), available: val(ag.available), decisions: val(ag.decisions), adopted: val(ag.adopted), fallbacks: val(ag.fallbacks), agent_used: val(ag.agent_used), unavailable_reason: val(ag.unavailable_reason)} : null,
    output_sha256: val(response?.output_sha256),
  };
}

export function mountReviewPanel({doc, host, store, onSeek}) {
  const state0 = store.getState();
  if (!state0.reviewMode) return {destroy() {}};   // presentation / normal mode: no DOM at all
  const el = (tag, text, cls) => { const n = doc.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
  const panel = el('aside', undefined, 'ui-review-panel'); panel.id = 'ui-review-panel'; panel.setAttribute('aria-label', '審核模式 · 逐步決策');
  host.append(panel);
  let lastResponse, allRows = [], countLabel = null, shownCount = -1;
  const render = s => {
    const resp = s.coreTrackResponse, t = s.tUs;
    const changed = resp !== lastResponse;
    if (changed) { lastResponse = resp; allRows = decisionRows(resp); }
    const rows = allRows.filter(r => r.timestamp_us === null || r.timestamp_us <= t);
    const countText = `播放時間 ${(t / 1e6).toFixed(2)} s 之前的決策：${rows.length} 筆`;
    if (!changed && rows.length === shownCount) {
      if (countLabel) countLabel.textContent = countText;
      return;
    }
    shownCount = rows.length; countLabel = null;
    panel.replaceChildren(el('h3', '審核模式 · 逐步決策（只讀）'));
    if (!resp) { panel.append(el('p', '尚未載入追蹤結果。', 'ui-muted')); return; }
    const sum = reviewSummary(resp), head = el('div', undefined, 'ui-review-head');
    head.append(el('p', `來源 ${sum.producer} · 參考資料讀取旗標 ${sum.read_flag} · 參數 ${sum.parameter_mode} · 正式資格 ${sum.formal_eligible}`, 'ui-mono ui-small'));
    if (s.lastRequest?.schema_version === 'q-core.track-request.v1') {
      const rule = (s.lastRequest.switch_mode ?? 'RULE_ONLY') === 'RULE_ONLY';
      head.append(el('p', rule ? '這次追蹤請求使用 Baseline' : '這次追蹤請求使用 Agent', 'ui-small'));
    }
    if (sum.agent) head.append(el('p', `Agent ${sum.agent.switch_mode} · 可用 ${sum.agent.available} · 決策 ${sum.agent.decisions} · 採用 ${sum.agent.adopted} · fallback ${sum.agent.fallbacks} · 實際使用 ${sum.agent.agent_used}${sum.agent.unavailable_reason !== 'UNKNOWN' ? ' · ' + sum.agent.unavailable_reason : ''}`, 'ui-mono ui-small'));
    head.append(el('p', '身分未確認 · 物理通行與碰撞 UNKNOWN', 'ui-mono ui-small'));
    panel.append(head);
    countLabel = el('p', countText, 'ui-small ui-muted');
    panel.append(countLabel);
    for (const r of rows) {
      const d = el('details', undefined, 'ui-review-row'), sm = el('summary', `${r.timestamp_us === null ? '—' : (r.timestamp_us / 1e6).toFixed(2) + ' s'} · ${r.title}`);
      d.append(sm);
      const dl = el('dl', undefined, 'ui-review-fields');
      for (const f of r.fields) { dl.append(el('dt', f.label), el('dd', f.value, 'ui-mono')); }
      if (r.hasMissing) { dl.append(el('dt', '決策來源'), el('dd', 'UNKNOWN（回應未帶 decision_source／decided_by）', 'ui-mono')); }
      dl.append(el('dt', '證據'), el('dd', r.evidence.count ? `${r.evidence.count} 筆觀測 · ${r.evidence.first} … ${r.evidence.last}` : 'UNKNOWN（沒有對應 sighting）', 'ui-mono'));
      d.append(dl);
      if (r.timestamp_us !== null) { const b = el('button', '跳至來源時間', 'ui-link'); b.type = 'button'; b.addEventListener('click', () => onSeek(r.timestamp_us)); d.append(b); }
      panel.append(d);
    }
  };
  const un = store.subscribe(render); render(store.getState());
  return {destroy() { un(); panel.remove(); }};
}
