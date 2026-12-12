import test from 'node:test';
import assert from 'node:assert/strict';
import {decisionRows, reviewSummary, mountReviewPanel} from './ui-review-panel.mjs';

const resp = {
  output_sha256: 'h', provenance: {producer: 'p', ['g' + 't_read']: false, parameter_mode: 'DEMO_DEFAULT', formal_eligible: false},
  agent: {switch_mode: 'AGENT_SEQUENTIAL', available: true, decisions: 1, adopted: 0, fallbacks: 1, agent_used: false},
  sightings: [{track_ref: 'T2', observation_ids: ['o1', 'o2']}],
  association_audit: [
    {reason: 'AGENT_SERVICE_DECISION', timestamp_us: 2_000_000, from_camera_id: 'A', to_camera_id: 'B', to_track_ref: 'T2', decision_source: 'RULE_FALLBACK',
     fallback_reason: 'ROUND_LIMIT', candidate_tracks: ['T2', 'T3'], answer: {answer: 'SELECT', camera_id: 'B', reason_codes: ['X']}, ['g' + 't_actor']: 'SECRET', identity_verdict: 'UNCONFIRMED'},
    {reason: 'DEMO_ASSOCIATION_HYPOTHESIS', timestamp_us: 1_000_000, from_camera_id: 'A', to_camera_id: 'B', evidence_state: 'INFERRED', confidence: 'LOW'},
  ],
};

test('rows are oldest first and copy only the response values; keys outside the fixed field list are never shown', () => {
  const rows = decisionRows(resp);
  assert.deepEqual(rows.map(r => r.timestamp_us), [1_000_000, 2_000_000]);
  const agent = rows[1];
  assert.equal(agent.fields.find(f => f.key === 'fallback_reason').value, 'ROUND_LIMIT');
  assert.equal(agent.fields.find(f => f.key === 'answer.reason_codes').value, '["X"]');
  assert.equal(JSON.stringify(rows).includes('SECRET'), false);
  assert.deepEqual(agent.evidence, {count: 2, first: 'o1', last: 'o2'});
});

test('a field the response does not carry is UNKNOWN, never invented', () => {
  const rule = decisionRows(resp)[0];
  assert.equal(rule.hasMissing, true);
  assert.equal(rule.evidence.count, 0);
  assert.equal(reviewSummary({}).read_flag, 'UNKNOWN'); assert.equal(reviewSummary(resp).read_flag, 'false');
  assert.equal(reviewSummary(resp).agent.fallbacks, '1');
  assert.deepEqual(decisionRows(null), []);
});

test('right-side summaries describe selected and rejected candidates while preserving audit codes', () => {
  const auditRow = {timestamp_us: 3_200_000, from_camera_id: 'CAM_W2', to_camera_id: 'CAM_W1'};
  const row = reason => decisionRows({association_audit: [{...auditRow, reason}]})[0];
  const ambiguous = row('AMBIGUOUS_HANDOFF');
  assert.equal(ambiguous.title, '候選關聯不明，這筆未採用（來源 走廊（轉角端）、候選 走廊（門廳端））');
  assert.equal(ambiguous.fields.find(field => field.key === 'reason').value, 'AMBIGUOUS_HANDOFF');
  assert.equal(ambiguous.fields.find(field => field.key === 'from_camera_id').value, 'CAM_W2');
  assert.equal(ambiguous.fields.find(field => field.key === 'to_camera_id').value, 'CAM_W1');
  assert.match(row('DEMO_ASSOCIATION_HYPOTHESIS').title, /^Baseline 採用候選關聯/);
  assert.match(row('CURRENT_CAMERA_STILL_OBSERVED').title, /^原鏡頭仍有追蹤觀測/);
  assert.match(row('OPERATOR_SELECTION').title, /^操作員選定候選/);
  assert.match(row('WAITING_FOR_LOCAL_TRACK').title, /^等待原鏡頭恢復追蹤/);
  assert.match(row('SAME_CAMERA_DISPLACEMENT_EXCEEDED').title, /^同鏡候選位移過大，這筆未採用/);
  const unknown = row('UNKNOWN_NEW_CODE');
  assert.match(unknown.title, /^其他決策紀錄/);
  assert.equal(unknown.fields.find(field => field.key === 'reason').value, 'UNKNOWN_NEW_CODE');
  assert.doesNotMatch(ambiguous.title, /→|已換鏡/);
});

test('nothing is mounted outside review mode', () => {
  let appended = 0;
  const mounted = mountReviewPanel({doc: {createElement() { throw new Error('no DOM expected'); }}, host: {append() { appended++; }}, store: {getState: () => ({reviewMode: false}), subscribe() { throw new Error('no subscribe'); }}, onSeek() {}});
  assert.equal(appended, 0); mounted.destroy();
});
