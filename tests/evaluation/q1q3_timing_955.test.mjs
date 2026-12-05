import assert from 'node:assert/strict';
import test from 'node:test';
import timing from '../../scripts/verification/q1q3_timing_955.js';

test('study orders balance recordings, methods, and periods', () => {
  const observed = {};
  for (const group of ['1', '2', '3', '4']) {
    let now = 0;
    const record = timing.newRecord({group}, () => now);
    while (record.current()) {
      assert(record.start());
      now += 12_000;
      const {task_id, condition, order} = record.finish('not_found');
      const key = [task_id, condition, order].join('/');
      observed[key] = (observed[key] ?? 0) + 1;
    }
    assert.equal(record.start(), false);
  }
  assert.equal(Object.keys(observed).length, 8);
  assert(Object.values(observed).every(value => value === 1));
});

test('out-of-scope or non-grid evidence is refused', () => {
  const task = timing.TASKS.A3;
  assert.equal(timing.evidencePoint('CAM_W1', 20, task), null);
  assert.equal(timing.evidencePoint('CAM_W1', 10.1, task), null);
  assert.equal(timing.evidencePoint('missing_camera', 10, task), null);
  assert.deepEqual(timing.evidencePoint('CAM_W1', 19.8, task), {
    camera_id: 'CAM_W1', source_time_us: 19_800_000,
  });
});

test('a backgrounded timer applies the cap when the operator returns', () => {
  let now = 20;
  const record = timing.newRecord({group: '4'}, () => now);
  assert(record.start());
  assert.equal(record.finish('timeout'), null);
  now += 122_000;
  const row = record.finish('evidence', {camera_id: 'CAM_W1', source_time_us: 0});
  assert.equal(row.outcome, 'timeout');
  assert.equal(row.elapsed_ms, 120_000);
  assert.equal(row.evidence, null);
  assert.equal(record.finish('not_found'), null);
});

test('candidate can use another loopback port but never the production entry', () => {
  assert.equal(timing.workbenchUrl('http://127.0.0.1:33107'),
    'http://127.0.0.1:33107/workbench-v2/');
  for (const port of [8785, 8791, 8795, 8796]) {
    assert.throws(() => timing.workbenchUrl(`http://localhost:${port}/workbench-v2/`));
  }
  assert.throws(() => timing.workbenchUrl('https://example.com:8080/workbench-v2/'));
});

test('accepts the fixed #960 entry and binds every attempt to its own run', () => {
  const base = 'http://127.0.0.1:33107';
  const b4 = '/workbench-v2/?run=r004-4actor-natural-walk-eightcam-20261114-b4-1&screen=case1';
  assert.equal(timing.workbenchUrl(base + b4), base + '/workbench-v2/');
  assert.equal(timing.workbenchUrl('http://localhost:33107' + b4), base + '/workbench-v2/');
  assert.equal(timing.taskEntryPath(timing.TASKS.B1), b4);
  assert.throws(() => timing.workbenchUrl(base + b4.replace('case1', 'case2')));
  assert.throws(() => timing.workbenchUrl(base + b4 + '&screen=case1'));
  assert.throws(() => timing.workbenchUrl(base + b4.replace('b4-1', 'unlisted')));
  assert.throws(() => timing.workbenchUrl(base + '/workbench-v2/research-replay.html'));
  const record = timing.newRecord({group: '1'}, () => 0);
  record.start();
  assert.match(record.finish('not_found').workbench_entry, /run=.*-a4-1&screen=case1$/);
  record.start();
  assert.equal(record.finish('not_found').workbench_entry, b4);
});
