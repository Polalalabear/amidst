import assert from 'node:assert/strict';
import test from 'node:test';
import {boxPlacement, matchesTick} from './research-replay.mjs';

test('display update is bound to the selected run, clock and exact tick', () => {
  const scope = {case_id: 'E6-S03', clock_id: 'live-E6-S03-5hz-v1', tick_us: 200000};
  const payload = {...scope, tick: 13, time_us: 2600000};
  assert.equal(matchesTick(payload, scope, 13), true);
  assert.equal(matchesTick(payload, scope, 14), false);
  assert.equal(matchesTick({...payload, time_us: 2800000}, scope, 13), false);
  assert.equal(matchesTick({...payload, clock_id: 'other'}, scope, 13), false);
});

test('overlay clips to the exact source frame dimensions', () => {
  assert.deepEqual(boxPlacement([-10, 18, 80, 90], [320, 180]),
    {left: '0%', top: '10%', width: '25%', height: '40%'});
  assert.equal(boxPlacement([322, 3, 350, 15], [320, 180]), null);
  assert.equal(boxPlacement(null, [320, 180]), null);
});
