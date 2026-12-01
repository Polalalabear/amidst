"""#876 / #845: N3 (N1 + the vision model's answers as likelihood ratios, late answers applied retroactively) on synthetic data
(no pack, no GT, no model, no network, no media)."""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402

P = dict(N.PARAMS)
CAMS = ['CAM_A', 'CAM_B', 'CAM_C']
GRAPH = {'cameras': [{'camera_id': c} for c in CAMS],
         'transitions': [{'from_camera_id': 'CAM_A', 'to_camera_id': 'CAM_B'}, {'from_camera_id': 'CAM_B', 'to_camera_id': 'CAM_C'}]}
REF = {'tick': 0, 'camera_id': 'CAM_A', 'box': [10.0, 10.0, 20.0, 40.0]}


def frame(*people, tick=0):
    cands, dets, count = [], {c: [] for c in CAMS}, {}
    for cam, xy in people:
        count[cam] = count.get(cam, 0) + 1
        did = f'D{count[cam]}'
        cands.append({'camera_id': cam, 'detection_id': did, 'ground_xy': list(xy), 'score': 0.9, 'colors': ['red'],
                      'box': [10.0, 10.0, 20.0, 40.0]})
        dets[cam].append({'bbox': [10.0 + count[cam], 10.0, 20.0, 40.0 + 2 * count[cam]], 'color': 'red', 'score': 0.9})
    return {'tick': tick, 'cands': cands, 'dets': dets}


class Fixed:
    """Answers every question with the same LR and latency (or only the keys in ``only``)."""
    name = 'fixed'

    def __init__(self, lr=20.0, latency=1.0, only=None, valid=True):
        self.lr, self.latency, self.only, self.valid, self.asked = lr, latency, only, valid, []

    def lookup(self, case_id, tick, members):
        self.asked.append((tick, members))
        if self.only is not None and (tick, members) not in self.only:
            return None
        return {'valid': self.valid, 'lr': self.lr, 'lr_raw': self.lr, 'class': 'SAME_HIGH', 'latencies_s': [self.latency, self.latency / 2]}


def crossing(k):
    a, b = (0.06 * k, 0.0), (3.0 - 0.06 * k, 0.0)
    if 22 <= k < 30:
        return frame(('CAM_A', (1.5, 0.0)), tick=k)
    return frame(('CAM_A', a), ('CAM_B', b), tick=k)


def run_n1(frames, acquire=(0, [0.0, 0.0])):
    tr = N.N1Tracker(CAMS, GRAPH, acquire, P)
    return [tr.step(f['tick'], f['cands'], f['dets']) for f in frames]


def run_n3(frames, source, spec=None, acquire=(0, [0.0, 0.0]), reference=REF):
    tr = N3.N3Tracker('CASE', CAMS, GRAPH, acquire, reference, source, spec)
    last = frames[-1]['tick']
    return tr, [tr.step3(f['tick'], f['cands'], f['dets'], last) for f in frames]


def dump(x):
    return N.dump_bytes(x)


# ------------------------------------------------------------------------------------------------ preregistration and LR algebra
def test_settings_equal_the_preregistration():
    assert N3.N3_PARAMS == {'alpha': 1.0, 'query_stride_ticks': 5, 'min_p': 0.02, 'top_k': 3, 'min_crop_rows': 20,
                            'ambiguous_max_p': 0.9, 'window_ticks': 150, 'queue_calls_per_s': 1.0}
    assert set(N3.ARMS) == {'N3', 'N3-raw', 'N3-alpha0.5', 'N3-0lat', 'N3-queue', 'N3-amb'}
    assert N.PARAMS['tau_show'] == 0.5 and N.PARAMS['lost_after_ticks'] == 15      # N1 parameters frozen


def preds_and_obs():
    def pred(xy):
        t = N.Track(0, xy, 'red', P)
        mu, Pm, q = N.predict(t, P)
        return {'mu': mu, 'P': Pm, 'q': q, 'color': 'red'}
    obs = [{'xy': [0.3, 0.0], 'color': 'red', 'members': [{'camera_id': 'CAM_A', 'detection_id': 'D1'}]},
           {'xy': [5.0, 0.0], 'color': 'red', 'members': [{'camera_id': 'CAM_B', 'detection_id': 'D1'}]}]
    return [pred((0.0, 0.0)), pred((0.6, 0.0)), pred((5.0, 0.0))], obs


def test_without_lr_the_association_is_n1_bit_for_bit():
    preds, obs = preds_and_obs()
    ref = N.association(preds, obs, P)
    for lr in ({}, {0: 1.0, 1: 1.0}):
        got = N3.association_lr(preds, obs, P, 0, lr, 1.0)
        assert json.dumps(got, sort_keys=True) == json.dumps(ref, sort_keys=True)


def test_lr_moves_the_box_to_the_target_and_away_from_the_look_alike():
    preds, obs = preds_and_obs()
    base = N.association(preds, obs, P)
    up = N3.association_lr(preds, obs, P, 0, {0: 20.0}, 1.0)
    down = N3.association_lr(preds, obs, P, 0, {0: 1 / 20}, 1.0)
    assert up['p_assign'][0][0] > base['p_assign'][0][0] > down['p_assign'][0][0]
    assert up['p_assign'][1][0] < base['p_assign'][1][0] < down['p_assign'][1][0]       # exclusion: the other person gives way
    for res in (up, down):
        for j in range(2):
            assert abs(sum(r[j] for r in res['p_assign']) + res['p_unexplained'][j] - 1) < 1e-9
        for i in range(3):
            assert abs(res['p_miss'][i] + sum(res['p_assign'][i]) - 1) < 1e-9


def test_alpha_tempers_the_lr():
    preds, obs = preds_and_obs()
    full = N3.association_lr(preds, obs, P, 0, {0: 16.0}, 1.0)
    half = N3.association_lr(preds, obs, P, 0, {0: 16.0}, 0.5)
    four = N3.association_lr(preds, obs, P, 0, {0: 4.0}, 1.0)
    assert half['p_assign'][0][0] == pytest.approx(four['p_assign'][0][0], abs=1e-12)
    assert half['p_assign'][0][0] < full['p_assign'][0][0]


# ------------------------------------------------------------------------------------------------ A12: LR = 1 reproduces N1
@pytest.mark.parametrize('spec', [{}, {'latency': 'zero'}, {'latency': 'queue'}, {'trigger': 'ambiguous'}])
def test_lr_one_reproduces_n1_rows_and_beliefs_with_replays(spec):
    frames = [crossing(k) for k in range(120)]
    n1 = run_n1(frames)
    src = N3.MockSource(lr_one=True)
    tr, n3 = run_n3(frames, src, spec)
    assert dump([r for r, _ in n3]) == dump([r for r, _ in n1])
    assert dump([b for _, b in n3]) == dump([b for _, b in n1])
    assert any(q['status'] == 'ANSWERED' for q in tr.log['queries'])
    if spec.get('latency') != 'zero':
        assert tr.log['replays'] > 0


def test_null_source_reproduces_n1():
    frames = [crossing(k) for k in range(60)]
    tr, n3 = run_n3(frames, N3.NullSource())
    assert dump([r for r, _ in n3]) == dump([r for r, _ in run_n1(frames)])
    assert {q['status'] for q in tr.log['queries']} <= {'NOT_CACHED', 'TOO_SMALL'} and tr.log['replays'] == 0


# ------------------------------------------------------------------------------------------------ closed loop, causality, retroactive replay
def ambiguous_frames(n=16):
    """Three red people next to one another at tick 0; afterwards one box exactly between them (the N1 test's ambiguous case)."""
    first = frame(('CAM_A', (0.0, 0.0)), ('CAM_B', (4.0, 0.0)), ('CAM_C', (8.0, 0.0)), tick=0)
    return [first] + [frame(('CAM_A', (0.0, 0.0)), tick=k) for k in range(1, n)]


def squeeze(tr):
    for t in tr.tracks:
        t.mu[:2] = (0.0, 0.0)
        t.mu[2:] = (0.0, 0.0)
        t.P = np.diag([1.0, 1.0, 1.0, 1.0])


def stepped(frames, maker):
    tr = maker()
    out = []
    for f in frames:
        if isinstance(tr, N3.N3Tracker):
            out.append(tr.step3(f['tick'], f['cands'], f['dets'], frames[-1]['tick']))
        else:
            out.append(tr.step(f['tick'], f['cands'], f['dets']))
        if f['tick'] == 0:
            squeeze(tr)
            if isinstance(tr, N3.N3Tracker):
                tr.snaps[0] = tr._snapshot()
    return tr, out


@pytest.mark.parametrize('latency,arrive', [(1.0, 10), (0.0, 5)])
def test_answer_applies_from_its_arrival_tick_only(latency, arrive):
    frames = ambiguous_frames(16)
    _, n1 = stepped(frames, lambda: N.N1Tracker(CAMS, GRAPH, (0, [0.0, 0.0]), P))
    spec = {'latency': 'zero'} if latency == 0 else {}
    tr, n3 = stepped(frames, lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, Fixed(lr=20.0, latency=latency), spec))
    assert all(r['tracking']['box'] is None for r, _ in n1[1:])                         # N1: never shown (ambiguous)
    assert dump([r for r, _ in n3[:arrive]]) == dump([r for r, _ in n1[:arrive]])      # nothing changes before the answer arrives
    assert n3[arrive][0]['tracking']['box'] is not None                                 # from the arrival tick the target is shown
    q = tr.log['queries'][0]
    assert q['t_e'] == 5 and q['t_a'] == arrive and q['status'] == 'ANSWERED'


def test_retroactive_replay_changes_the_belief_but_not_written_rows():
    frames = ambiguous_frames(12)
    tr, n3 = stepped(frames, lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, Fixed(lr=20.0, latency=1.0)))
    _, n1 = stepped(frames, lambda: N.N1Tracker(CAMS, GRAPH, (0, [0.0, 0.0]), P))
    assert tr.log['replays'] >= 1 and tr.log['max_replay_depth'] == 5                    # t_e 5 .. t_a - 1 = 9
    assert n3[9][1]['target']['assign'] == n1[9][1]['target']['assign']                  # the row/belief of tick 9 stays as written
    assert n3[10][1]['target']['assign'] != n1[10][1]['target']['assign']


def test_late_answers_beyond_the_window_are_dropped_and_after_the_end_are_logged():
    frames = ambiguous_frames(16)
    tr, n3 = stepped(frames, lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, Fixed(latency=31.0)))
    assert tr.log['queries'][0]['status'] == 'LATE_DROPPED' and tr.log['replays'] == 0
    tr, _ = stepped(frames, lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, Fixed(latency=10.0)))
    assert tr.log['queries'][0]['status'] == 'ARRIVES_AFTER_END'


def test_not_cached_invalid_and_no_reference_mean_lr_one():
    frames = ambiguous_frames(16)
    _, n1 = stepped(frames, lambda: N.N1Tracker(CAMS, GRAPH, (0, [0.0, 0.0]), P))
    for maker in (lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, Fixed(only=set())),
                  lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, Fixed(valid=False)),
                  lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), None, Fixed())):
        tr, n3 = stepped(frames, maker)
        assert dump([r for r, _ in n3]) == dump([r for r, _ in n1])
    tr, _ = stepped(frames, lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, Fixed(only=set())))
    assert {q['status'] for q in tr.log['queries']} == {'NOT_CACHED'}


def test_questions_only_at_1hz_top3_and_never_on_the_acquire_tick():
    frames = [crossing(k) for k in range(40)]
    src = Fixed(lr=1.0)
    run_n3(frames, src)
    assert src.asked and all(t % 5 == 0 and t > 0 for t, _ in src.asked)
    per_tick = {}
    for t, _ in src.asked:
        per_tick[t] = per_tick.get(t, 0) + 1
    assert max(per_tick.values()) <= 3


def test_too_small_crops_are_not_asked():
    frames = [frame(('CAM_A', (0.0, 0.0)), tick=k) for k in range(12)]
    for f in frames:
        f['dets']['CAM_A'][0]['bbox'] = [10.0, 10.0, 20.0, 25.0]                    # 15 rows
    src = Fixed()
    tr, _ = run_n3(frames, src)
    assert src.asked == [] and {q['status'] for q in tr.log['queries']} == {'TOO_SMALL'}


def test_queue_latency_serialises_the_calls():
    tr = N3.N3Tracker('CASE', CAMS, GRAPH, None, REF, Fixed(), {'latency': 'queue'})
    assert tr._arrival(5, {'latencies_s': [2.0, 2.0]}) == 5 + 15  # sends at 1.0 s and 2.0 s, done at 4.0 s -> 3.0 s later = 15 ticks
    assert tr._arrival(5, {'latencies_s': [2.0, 2.0]}) == 5 + 25  # the queue is busy until 3.0 s: sends at 3.0 and 4.0, done at 6.0
    tr0 = N3.N3Tracker('CASE', CAMS, GRAPH, None, REF, Fixed(), {})
    assert tr0._arrival(5, {'latencies_s': [1.01, 0.2]}) == 5 + 6


def test_queue_counts_invalid_calls_and_no_answer_pairs():
    tr = N3.N3Tracker('CASE', CAMS, GRAPH, None, REF, Fixed(), {'latency': 'queue'})
    ans = {'latencies_s': [2.0], 'orders': [{'valid': False, 'api_s': 30.0}, {'valid': True, 'api_s': 2.0}]}
    assert tr._arrival(5, ans) == 5 + 15                         # the invalid first call still takes the 1.0 s slot; the valid one ends at 4.0 s
    tr = N3.N3Tracker('CASE', CAMS, GRAPH, None, REF, Fixed(), {'latency': 'queue'})
    tr._queue(5, [{'valid': False, 'api_s': None}, {'valid': False, 'api_s': 3.0}])   # a NO_ANSWER pair: two slots, no arrival
    assert tr._arrival(5, {'latencies_s': [2.0, 2.0]}) == 5 + 25


def test_queue_arm_consumes_slots_for_no_answer_pairs_in_the_loop():
    frames = ambiguous_frames(40)
    tr, _ = stepped(frames, lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, Fixed(valid=False), {'latency': 'queue'}))
    asked = [q['t_e'] for q in tr.log['queries']]
    assert {q['status'] for q in tr.log['queries']} == {'NO_ANSWER'} and asked
    free = 0.0
    for t in asked:                                               # Fixed gives two calls per pair, 1 s per slot
        for _ in range(2):
            free = max(t * P['dt_s'], free) + 1.0
    assert tr.queue_free_s == pytest.approx(free)


def test_duplicate_answers_are_counted_and_do_not_trigger_a_replay():
    frames = ambiguous_frames(12)
    tr, _ = stepped(frames, lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, Fixed(lr=20.0, latency=1.0)))
    first = tr.log['accepted'][0]
    item = {'t_e': first['t_e'], 'members': tuple(first['members']), 'lr': 5.0, 't_a': 11}
    n_acc, replays = len(tr.log['accepted']), tr.log['replays']
    assert tr._accept([item], 11) is None
    assert tr.log['duplicates'] == 1 and len(tr.log['accepted']) == n_acc
    assert tr.arrived[first['t_e']][tuple(first['members'])] == 20.0          # the first answer is kept
    tr.pending[12] = [item]
    tr.step3(12, frames[-1]['cands'], frames[-1]['dets'], 12)
    assert tr.log['replays'] == replays and tr.log['duplicates'] == 2
    assert any(b.startswith('A10_DUPLICATES') for b in N3.check_causal({'C': {'log': tr.log, 'rows': []}}))


def test_unmatched_answers_are_recorded_and_not_applied():
    frames = ambiguous_frames(8)
    tr, _ = stepped(frames, lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, N3.NullSource()))
    obs = tr.obs_at[7]
    tr.arrived[7] = {('CAM_Z:D9',): 20.0, N3.members_key(obs[0]): 3.0}
    assert tr._lr_vector(7, obs) == {0: 3.0}
    assert tr.log['lr_unmatched'] == [[7, ['CAM_Z:D9']]]
    assert any(b.startswith('A10_UNMATCHED') for b in N3.check_causal({'C': {'log': tr.log, 'rows': []}}))


@pytest.mark.parametrize('latency,status', [(30.0, 'ANSWERED'), (30.2, 'LATE_DROPPED')])
def test_window_boundary_is_150_ticks(latency, status):
    frames = ambiguous_frames(170)
    tr, _ = stepped(frames, lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, Fixed(latency=latency)))
    q = tr.log['queries'][0]
    assert q['t_e'] == 5 and q['status'] == status
    if status == 'ANSWERED':
        assert q['t_a'] == 155 and N3.check_causal({'C': {'log': tr.log, 'rows': []}}) == []


class PerTick:
    """Answers only the questions of the given evidence ticks, each with its own latency (s)."""
    name = 'per-tick'

    def __init__(self, lat_by_tick, lr=20.0):
        self.lat, self.lr = lat_by_tick, lr

    def lookup(self, case_id, tick, members):
        if tick not in self.lat:
            return None
        return {'valid': True, 'lr': self.lr, 'lr_raw': self.lr, 'class': 'SAME_HIGH', 'latencies_s': [self.lat[tick]]}


def test_out_of_order_overlapping_replays_end_in_the_zero_latency_belief():
    frames = ambiguous_frames(40)
    late = {5: 4.0, 10: 1.0, 15: 2.0}                             # arrive at 25, 15, 25: the later evidence comes first
    tr, n3 = stepped(frames, lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, PerTick(late)))
    _, zero = stepped(frames, lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, PerTick(late), {'latency': 'zero'}))
    assert [q['t_a'] for q in tr.log['queries'] if q['status'] == 'ANSWERED'] == [25, 15, 25] and tr.log['replays'] >= 2
    assert dump([b for _, b in n3[25:]]) == dump([b for _, b in zero[25:]])
    assert dump([b for _, b in n3[15:25]]) != dump([b for _, b in zero[15:25]])     # before all have arrived they differ
    assert N3.check_causal({'C': {'log': tr.log, 'rows': [r for r, _ in n3]}}) == []


def test_causality_check_flags_bad_acceptance_records():
    good = {'queries': [{'status': 'ANSWERED', 't_e': 5, 'members': ['CAM_A:D1'], 't_a': 10}],
            'accepted': [{'at': 10, 't_e': 5, 'members': ['CAM_A:D1'], 't_a': 10}], 'duplicates': 0, 'lr_unmatched': []}
    rows = [{'tick': 20}]
    assert N3.check_causal({'C': {'log': good, 'rows': rows}}) == []
    early = json.loads(json.dumps(good)); early['accepted'][0]['at'] = 9
    missing = json.loads(json.dumps(good)); missing['accepted'] = []
    dup = json.loads(json.dumps(good)); dup['duplicates'] = 1
    unmatched = json.loads(json.dumps(good)); unmatched['lr_unmatched'] = [[5, ['CAM_B:D9']]]
    for log, code in ((early, 'A10_ACCEPT_TIME'), (missing, 'A10_ACCEPTED_NE_ANSWERED'), (dup, 'A10_DUPLICATES'),
                      (unmatched, 'A10_UNMATCHED')):
        assert any(b.startswith(code) for b in N3.check_causal({'C': {'log': log, 'rows': rows}}))


def handoff(k):
    if k < 40:
        people = [('CAM_A', (0.06 * k, 0.0))]
    elif k < 50:
        people = []
    else:
        people = [('CAM_B', (0.06 * k, 0.0))]
    return frame(*people, ('CAM_C', (9.0, 0.0)), tick=k)


@pytest.mark.parametrize('spec', [{}, {'latency': 'queue'}])
def test_lr_one_reproduces_n1_across_a_camera_handoff(spec):
    frames = [handoff(k) for k in range(100)]
    n1 = run_n1(frames)
    tr, n3 = run_n3(frames, N3.MockSource(lr_one=True), spec)
    assert len({r['tracking']['active_cam'] for r, _ in n1 if r['tracking']['box'] is not None}) >= 2
    assert dump([r for r, _ in n3]) == dump([r for r, _ in n1]) and dump([b for _, b in n3]) == dump([b for _, b in n1])
    assert tr.log['replays'] > 0


def test_deterministic():
    frames = [crossing(k) for k in range(60)]
    a = run_n3(frames, N3.MockSource())[1]
    b = run_n3(frames, N3.MockSource())[1]
    assert dump(a) == dump(b)


# ------------------------------------------------------------------------------------------------ cache source and isolation
def write_cache(tmp: Path, *, gt_read=False, extra_label=True):
    pairs = {'gt_read': gt_read, 'pairs': [
        {'pair_id': 'E|C1|5|0', 'set': 'E', 'case_id': 'C1', 'tick': 5, 'members': ['CAM_B:D2', 'CAM_A:D1'],
         **({'role_label': 'T'} if extra_label else {})},
        {'pair_id': 'E|C1|10|0', 'set': 'E', 'case_id': 'C1', 'tick': 10, 'members': ['CAM_A:D1']},
        {'pair_id': 'K|C1|P1|0', 'set': 'K', 'case_id': 'C1', 'tick': 0, 'members': None}]}
    answers = [{'pair_id': 'E|C1|5|0', 'order': 0, 'status': 'VALID', 'api_s': 8.0, 'raw_text': 'x'},
               {'pair_id': 'E|C1|5|0', 'order': 1, 'status': 'VALID', 'api_s': 12.5},
               {'pair_id': 'E|C1|10|0', 'order': 0, 'status': 'ERROR', 'api_s': 30.0},
               {'pair_id': 'E|C1|10|0', 'order': 1, 'status': 'INVALID', 'api_s': 3.0}]
    apply = {'gt_read': False, 'missing_answers': 0, 'pairs': {
        'E|C1|5|0': {'p_same': 0.9, 'class': 'SAME_HIGH', 'lr': 6.5, 'lr_raw': 9.0, 'label': 'T'},
        'E|C1|10|0': {'p_same': None, 'class': None, 'lr': 1.0, 'lr_raw': 1.0}}}
    (tmp / 'pairs.json').write_text(json.dumps(pairs))
    (tmp / 'answers.jsonl').write_text('\n'.join(json.dumps(a) for a in answers) + '\n')
    apply['inputs'] = {'pairs_sha256': N3.sha_bytes((tmp / 'pairs.json').read_bytes()), 'answers_sha256': N3.sha_bytes((tmp / 'answers.jsonl').read_bytes())}
    (tmp / 'apply.json').write_text(json.dumps(apply))


def test_cache_source_reads_whitelisted_fields_by_sorted_members(tmp_path):
    write_cache(tmp_path)
    src = N3.CacheSource(tmp_path)
    hit = src.lookup('C1', 5, ('CAM_A:D1', 'CAM_B:D2'))
    assert hit == {'valid': True, 'lr': 6.5, 'lr_raw': 9.0, 'class': 'SAME_HIGH', 'latencies_s': [8.0, 12.5],
                   'orders': [{'valid': True, 'api_s': 8.0}, {'valid': True, 'api_s': 12.5}]}
    miss = src.lookup('C1', 10, ('CAM_A:D1',))
    assert miss['valid'] is False and miss['orders'] == [{'valid': False, 'api_s': 30.0}, {'valid': False, 'api_s': 3.0}]
    assert src.lookup('C1', 15, ('CAM_A:D1',)) is None and src.lookup('C2', 5, ('CAM_A:D1', 'CAM_B:D2')) is None
    assert len(src.entries) == 2                                                   # K pairs are not questions


def test_cache_source_refuses_files_that_do_not_belong_together(tmp_path):
    write_cache(tmp_path)
    doc = json.loads((tmp_path / 'apply.json').read_text())
    for key in ('answers_sha256', 'pairs_sha256'):
        bad = json.loads(json.dumps(doc))
        bad['inputs'][key] = '0' * 64
        (tmp_path / 'apply.json').write_text(json.dumps(bad))
        with pytest.raises(SystemExit, match='DO_NOT_BELONG'):
            N3.CacheSource(tmp_path)
    del doc['inputs']
    (tmp_path / 'apply.json').write_text(json.dumps(doc))
    with pytest.raises(SystemExit, match='DO_NOT_BELONG'):
        N3.CacheSource(tmp_path)


def test_cache_source_refuses_scoring_side_files(tmp_path):
    write_cache(tmp_path, gt_read=True)
    with pytest.raises(SystemExit):
        N3.CacheSource(tmp_path)


def test_inference_side_imports_no_scoring_network_or_ground_truth():
    tree = ast.parse((ROOT / 'scripts' / 'evaluation' / 'tracker_n3.py').read_text())
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    banned = ('tracker_stage0', 'tracker_n6_eval', 'tracker_n1_eval', 'tracker_n5_cloud', 'e3_f4', 'e3_scoring', 'e6_verdict', 'e8_score',
              'e8_handoff', 'e8b', 'scoring_bridge', 'api_budget', 'openai', 'urllib', 'requests', 'http')
    assert not [m for m in imported if any(b in m for b in banned)]
    strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    docstrings = {ast.get_docstring(n, clean=False) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))}
    assert not [s for s in strings if s not in docstrings and ('gt-boxes' in s or 'a-log' in s or 'ground_truth' in s.lower())]


def test_nothing_under_src_or_the_demo_imports_n3():
    hits = [p for p in (ROOT / 'src').rglob('*.py') if 'tracker_n3' in p.read_text()]
    serve = ROOT / 'scripts' / 'serve_demo_integration.py'
    assert hits == [] and (not serve.is_file() or 'tracker_n3' not in serve.read_text())


# ------------------------------------------------------------------------------------------------ scoring side (#876 §4), synthetic counts
import tracker_n3_eval as EV  # noqa: E402
from amidst.evaluation import e3_scoring as E3S  # noqa: E402


class FakeS:
    cluster_bootstrap = staticmethod(E3S.cluster_bootstrap)

    @staticmethod
    def judge_box(box, body, size):
        hit = box == body
        return {'primary': hit, 'iou': 1.0 if hit else 0.0, 'center_in': hit}


def cases(n=16):
    return {'cases': {f'C{i}': {'family': f'F{i}'} for i in range(n)}}


def counts(correct, visible=100, wrong=5, false_lock=5):
    return {'correct': correct, 'visible': visible, 'wrong': wrong, 'false_lock': false_lock}


def test_versus_n1_improvement_needs_ci_above_zero_and_trade_ratio():
    inp = cases()
    n1 = {c: counts(40) for c in inp['cases']}
    good = {c: counts(60, wrong=8) for c in inp['cases']}                       # +20 correct, +3 errors per case
    r = EV.versus_n1(FakeS, inp, good, n1)
    assert r['D1_follow_rate_gain_ci_excludes_0'] and r['D2_trade_ratio_ge_2'] and r['versus_n1'] == 'IMPROVEMENT_EVIDENCE'
    costly = {c: counts(60, wrong=20, false_lock=10) for c in inp['cases']}     # +20 correct, +20 errors: ratio 1 < 2
    r = EV.versus_n1(FakeS, inp, costly, n1)
    assert r['D1_follow_rate_gain_ci_excludes_0'] and not r['D2_trade_ratio_ge_2'] and r['versus_n1'] == 'SAME_DIRECTION_NOT_EVIDENCE'
    mixed = {c: counts(70 if i < 2 else 38) for i, c in enumerate(inp['cases'])}  # mean gain > 0, interval contains 0
    r = EV.versus_n1(FakeS, inp, mixed, n1)
    assert r['follow_rate_diff'] > 0 and not r['D1_follow_rate_gain_ci_excludes_0'] and r['versus_n1'] == 'SAME_DIRECTION_NOT_EVIDENCE'
    worse = {c: counts(35) for c in inp['cases']}
    assert EV.versus_n1(FakeS, inp, worse, n1)['versus_n1'] == 'NO_IMPROVEMENT'


def test_coverage_gate_and_summary_wording():
    q = {'questions_excluding_too_small': 100, 'status': {'ANSWERED': 40, 'NOT_CACHED': 45, 'NO_ANSWER': 5, 'ARRIVES_AFTER_END': 10}}
    g = EV.coverage_gate(q)
    assert g['valid_answers'] == 50 and g['passed'] and g['arrives_after_end'] == 10
    q['status']['NOT_CACHED'] = 46
    low = EV.coverage_gate(q)
    assert not low['passed']
    v = {'verdict': 'PARTIAL'}
    n = {'versus_n1': 'SAME_DIRECTION_NOT_EVIDENCE'}
    assert EV.summary(v, n, g)['text'] == '依預登門檻部分；對 N1方向一致，未構成改善證據'
    low_sum = EV.summary(v, n, low)
    assert low_sum['status'] == 'UNDETERMINED_LOW_COVERAGE' and '依預登門檻' not in low_sum['text'] and '改善證據' not in low_sum['text']


def test_oracle_answers_from_gt_labels_masked_by_the_cache():
    f = frame(('CAM_A', (0.0, 0.0)), ('CAM_A', (3.0, 0.0)), tick=5)
    t_box = f['dets']['CAM_A'][0]['bbox']
    actors = {'C1': {5: {'T': {'present': True, 'gt_visible': ['CAM_A'], 'gt_boxes': {'CAM_A': t_box}}}}}
    ticks = {'C1': {5: f}}
    full = EV.OracleSource(FakeS, actors, ticks)
    assert full.lookup('C1', 5, ('CAM_A:D1',))['lr'] == 20.0 and full.lookup('C1', 5, ('CAM_A:D2',))['lr'] == 1 / 20
    assert full.lookup('C1', 5, ('CAM_A:D1',))['latencies_s'] == [0.0]
    masked = EV.OracleSource(FakeS, actors, ticks, Fixed(only={(5, ('CAM_A:D1',))}, latency=3.0))
    assert masked.lookup('C1', 5, ('CAM_A:D2',)) is None
    assert masked.lookup('C1', 5, ('CAM_A:D1',))['latencies_s'] == [3.0, 1.5]
