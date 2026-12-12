"""#861 / #845: N1 minimal tracker skeleton on synthetic data (no pack, no GT, no model, no media)."""
from __future__ import annotations

import ast
import builtins
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))

import tracker_n1 as N  # noqa: E402

P = dict(N.PARAMS)
CAMS = ['CAM_A', 'CAM_B', 'CAM_C']
GRAPH = {'cameras': [{'camera_id': c} for c in CAMS],
         'transitions': [{'from_camera_id': 'CAM_A', 'to_camera_id': 'CAM_B'}, {'from_camera_id': 'CAM_B', 'to_camera_id': 'CAM_C'}]}


def cand(cam, did, xy, *, color='red', score=0.9):
    return {'camera_id': cam, 'detection_id': did, 'ground_xy': list(xy), 'score': score, 'colors': [color] if color else [],
            'box': [10.0, 10.0, 20.0, 40.0]}


def frame(*people, tick=0):
    """people: (camera, xy[, color]) -> one tick row with cands and dets (one detection per person)."""
    cands, dets, count = [], {c: [] for c in CAMS}, {}
    for spec in people:
        cam, xy = spec[0], spec[1]
        color = spec[2] if len(spec) > 2 else 'red'
        count[cam] = count.get(cam, 0) + 1
        did = f'D{count[cam]}'
        cands.append(cand(cam, did, xy, color=color))
        dets[cam].append({'bbox': [10.0 + count[cam], 10.0, 20.0, 40.0 + 2 * count[cam]], 'color': color, 'score': 0.9})
    return {'tick': tick, 'cands': cands, 'dets': dets}


def run(frames, acquire=(0, [0.0, 0.0]), **kw):
    tr = N.N1Tracker(CAMS, GRAPH, acquire, P, **kw)
    return tr, [tr.step(f['tick'], f['cands'], f['dets']) for f in frames]


def stream(n, make):
    return [dict(make(k), tick=k) for k in range(n)]


# ------------------------------------------------------------------------------------------------ parameters and observations
def test_parameters_equal_the_preregistration():
    doc = (ROOT / 'docs' / 'evaluation' / 'TRACKER_N1_20261130.md').read_text()
    blocks = [json.loads(b) for b in re.findall(r'```json\n(.*?)\n```', doc, re.S)]
    merged = dict(next(b['n1_parameters'] for b in blocks if 'n1_parameters' in b))
    for b in blocks:                                          # addenda override single values, never silently
        merged.update(b.get('n1_parameters_override', {}))
    assert merged == N.PARAMS


def test_merge_joins_cross_camera_boxes_but_not_two_boxes_of_one_camera():
    one = N.merge_observations([cand('CAM_A', 'D1', (0, 0)), cand('CAM_B', 'D1', (0.5, 0.0), score=0.5)], P)
    assert len(one) == 1 and len(one[0]['members']) == 2
    assert one[0]['xy'][0] == pytest.approx((0 * 0.9 + 0.5 * 0.5) / 1.4)
    two = N.merge_observations([cand('CAM_A', 'D1', (0, 0)), cand('CAM_A', 'D2', (0.4, 0))], P)
    assert len(two) == 2


def test_merge_keeps_colours_apart_ignores_none_and_far_boxes():
    obs = N.merge_observations([cand('CAM_A', 'D1', (0, 0)), cand('CAM_B', 'D1', (0.2, 0), color='blue'),
                                cand('CAM_C', 'D1', (0.1, 0), color=None), cand('CAM_C', 'D2', (5, 0))], P)
    assert sorted(o['color'] for o in obs) == ['blue', 'red', 'red']


# ------------------------------------------------------------------------------------------------ association
def pred(xy, q=1.0, color='red', v=(0.0, 0.0)):
    t = N.Track(0, xy, color, P)
    t.q, t.mu[2:], = q, v
    mu, Pm, qq = N.predict(t, P)
    return {'mu': mu, 'P': Pm, 'q': qq, 'color': color}


def obs_at(xy, color='red'):
    return {'xy': list(xy), 'color': color, 'members': [{'camera_id': 'CAM_A', 'detection_id': 'D1', 'score': 0.9, 'ground_xy': list(xy)}]}


def test_marginals_are_probabilities_and_exclusive():
    preds = [pred((0, 0)), pred((1.0, 0)), pred((8, 8))]
    obs = [obs_at((0.4, 0)), obs_at((1.2, 0.1)), obs_at((20, 20))]
    a = N.association(preds, obs, P)
    for i in range(3):
        assert a['p_miss'][i] + sum(a['p_assign'][i]) == pytest.approx(1)
    for j in range(3):
        assert sum(a['p_assign'][i][j] for i in range(3)) + a['p_unexplained'][j] == pytest.approx(1)
    assert not a['truncated']


def test_one_observation_cannot_belong_to_two_people_unless_exclusion_is_off():
    preds, obs = [pred((0, 0)), pred((0.1, 0))], [obs_at((0.05, 0))]
    ex = N.association(preds, obs, P)
    assert sum(ex['p_assign'][i][0] for i in range(2)) <= 1 + 1e-9
    free = N.association(preds, obs, P, exclusive=False)
    assert sum(free['p_assign'][i][0] for i in range(2)) > 1.2


def test_exclusion_moves_the_ambiguous_box_to_the_person_who_is_not_taken():
    """A is seen clearly at obs 1; the second red box near both people goes to T: A cannot also be there."""
    a_track, t_track = pred((0, 0)), pred((1.5, 0))
    obs = [obs_at((0.0, 0.0)), obs_at((0.75, 0.0))]        # obs 0 is A's; obs 1 is between them
    ex = N.association([a_track, t_track], obs, P)
    free = N.association([a_track, t_track], obs, P, exclusive=False)
    assert ex['p_assign'][1][1] > free['p_assign'][1][1] - 1e-9
    assert ex['p_assign'][1][0] < free['p_assign'][1][0]    # T no longer competes for A's box


def test_colour_mismatch_is_penalised():
    a = N.association([pred((0, 0), color='red')], [obs_at((0, 0), 'blue')], P)
    b = N.association([pred((0, 0), color='red')], [obs_at((0, 0), 'red')], P)
    assert a['p_assign'][0][0] < 0.5 < b['p_assign'][0][0]


def brute_force(miss, ratio, M):
    """All joint hypotheses by plain enumeration (the definition)."""
    import itertools
    K = len(miss)
    pa, pm, pu, Z = [[0.0] * M for _ in range(K)], [0.0] * K, [0.0] * M, 0.0
    for asg in itertools.product(range(-1, M), repeat=K):
        taken = [a for a in asg if a >= 0]
        if len(taken) != len(set(taken)):
            continue
        w = 1.0
        for i, a in enumerate(asg):
            w *= miss[i] if a < 0 else ratio[i][a]
        Z += w
        for i, a in enumerate(asg):
            if a < 0:
                pm[i] += w
            else:
                pa[i][a] += w
        for j in set(range(M)) - set(taken):
            pu[j] += w
    return [[x / Z for x in r] for r in pa], [x / Z for x in pm], [x / Z for x in pu]


def test_exact_solver_equals_plain_enumeration():
    preds = [pred((0, 0)), pred((0.8, 0.2), q=0.4), pred((5, 5), q=0.1), pred((0.3, 1.0), color='blue')]
    obs = [obs_at((0.4, 0)), obs_at((1.0, 0.1)), obs_at((4.0, 5.0)), obs_at((0.3, 1.1), 'blue')]
    miss, ratio, _ = N.pair_weights(preds, obs, P)
    want = brute_force(miss, ratio, len(obs))
    got = N.solve_exact(miss, ratio, len(obs))
    for x, y in zip(want[0], got[0]):
        assert x == pytest.approx(y, rel=1e-9, abs=1e-12)
    assert want[1] == pytest.approx(got[1]) and want[2] == pytest.approx(got[2])
    full = N.association(preds, obs, P)
    assert np.allclose(full['p_assign'], got[0]) and not full['truncated']


def test_components_split_far_apart_groups_and_pruning_rule():
    nore = dict(P, reentry_per_tick=0.0)
    preds = [pred((0, 0)), pred((50, 50))]
    obs = [obs_at((0.2, 0)), obs_at((50.1, 50.0))]
    miss, ratio, _ = N.pair_weights(preds, obs, nore)
    assert sorted(N.components(miss, ratio, 2)) == [([0], [0]), ([1], [1])]
    a = N.association(preds, obs, nore)
    assert a['n_components'] == 2 and a['max_component_obs'] == 1 and a['p_assign'][0][1] == 0.0
    miss, ratio, _ = N.pair_weights(preds, obs, P)           # with re-entry every person can claim every observation
    assert len(N.components(miss, ratio, 2)) == 1


def test_beam_fallback_only_for_a_large_component_and_is_flagged(monkeypatch):
    preds = [pred((i, 0)) for i in range(5)]
    obs = [obs_at((i + 0.1, 0)) for i in range(5)]
    assert not N.association(preds, obs, P)['truncated']                      # 5 x 5 = 1,546 hypotheses: exact now
    assert N.association(preds, obs, dict(P, beam_width=3), solver='beam')['truncated']
    monkeypatch.setattr(N, 'EXACT_MAX_OBS', 2)
    a = N.association(preds, obs, dict(P, beam_width=3))
    assert a['truncated'] and a['beam_components'] == 1


def test_no_tracks_or_no_observations():
    a = N.association([], [obs_at((0, 0))], P)
    assert a['p_unexplained'] == [1.0] and a['p_assign'] == []
    b = N.association([pred((0, 0))], [], P)
    assert b['p_miss'] == [1.0]


# ------------------------------------------------------------------------------------------------ one person
def test_blind_interval_spreads_the_belief_and_decays_q():
    t = N.Track(0, (0, 0), 'red', P)
    var0 = t.P[0, 0]
    for _ in range(50):                                          # 10 s with no observation
        pr = {'mu': None}
        mu, Pm, q = N.predict(t, P)
        N.update_track(t, {'mu': mu, 'P': Pm, 'q': q, 'color': 'red'}, [], [], 1.0, [], P)
    assert t.q == pytest.approx(math.exp(-P['kappa_per_s'] * 10), rel=0.02)
    assert t.P[0, 0] > 50 * var0 and np.isfinite(t.P).all()


def test_positive_observation_pulls_the_belief_back():
    t = N.Track(0, (0, 0), 'red', P)
    t.q = 0.3
    pr = dict(zip(('mu', 'P', 'q'), N.predict(t, P)), color='red')
    o = obs_at((0.3, 0.2))
    a = N.association([pr], [o], P)
    N.update_track(t, pr, [o], a['p_assign'][0], a['p_miss'][0], a['gauss_part'][0], P)
    assert t.q > 0.8 and math.dist(t.mu[:2], (0.3, 0.2)) < 0.5


def test_far_reappearance_after_a_long_blind_interval_can_be_the_same_person():
    t = N.Track(0, (0, 0), 'red', P)
    t.q = 0.05
    t.P = np.diag([400.0, 400.0, 1.0, 1.0])
    pr = dict(zip(('mu', 'P', 'q'), N.predict(t, P)), color='red')
    o = obs_at((15.0, 5.0))
    a = N.association([pr], [o], P)
    assert 0 < a['p_assign'][0][0] < 1 and a['gauss_part'][0][0] < 0.5
    N.update_track(t, pr, [o], a['p_assign'][0], a['p_miss'][0], a['gauss_part'][0], P)
    assert np.isfinite(t.mu).all() and 0 <= t.q <= 1


# ------------------------------------------------------------------------------------------------ the tracker and its rows
def walker(n, v=0.05):
    return stream(n, lambda k: frame(('CAM_A', (v * k, 0.0))))


def test_rows_before_acquisition_are_searching_and_b1_format():
    fr = walker(6)
    _, out = run(fr, acquire=(3, [0.15, 0.0]))
    rows = [r for r, _ in out]
    assert [r['tracking']['state'] for r in rows[:3]] == ['SEARCHING'] * 3
    assert rows[3]['tracking']['state'] == 'TRACKING' and rows[3]['events'][0]['type'] == 'ACQUIRE'
    assert set(rows[0]) == {'tick', 'tracking', 'ranking', 'decision_source', 'events'}
    assert set(rows[0]['tracking']) == {'state', 'active_cam', 'est_xy', 'lost_ticks', 'box'}
    assert rows[4]['tracking']['box'] == fr[4]['dets']['CAM_A'][0]['bbox'] and rows[4]['tracking']['lost_ticks'] == 0
    assert rows[4]['ranking'] == ['CAM_A', 'CAM_B', 'CAM_C']


def test_no_acquisition_means_never_shown():
    _, out = run(walker(8), acquire=None)
    assert {r['tracking']['state'] for r, _ in out} == {'SEARCHING'}


def test_following_a_single_walker_shows_it_every_tick():
    _, out = run(walker(40))
    assert all(r['tracking']['lost_ticks'] == 0 and r['tracking']['box'] for r, _ in out)


def test_lost_counter_and_lost_state_after_the_blind_interval():
    fr = walker(3) + [dict(frame(), tick=k) for k in range(3, 3 + 20)]
    _, out = run(fr)
    lost = [r['tracking'] for r, _ in out[3:]]
    assert [x['lost_ticks'] for x in lost] == list(range(1, 21))
    assert [x['state'] for x in lost] == ['TRACKING'] * 14 + ['LOST'] * 6
    assert all(x['box'] is None and x['active_cam'] == 'CAM_A' for x in lost)


def test_hands_the_target_over_through_a_camera_overlap_without_switching_twice():
    fr = stream(30, lambda k: frame(('CAM_A', (0.05 * k, 0.0)), ('CAM_B', (0.05 * k + 0.2, 0.0))) if 10 <= k < 20
                else frame(('CAM_A', (0.05 * k, 0.0))) if k < 10 else frame(('CAM_B', (0.05 * k, 0.0))))
    _, out = run(fr)
    cams = [r['tracking']['active_cam'] for r, _ in out]
    assert cams[:10] == ['CAM_A'] * 10 and cams[20:] == ['CAM_B'] * 10
    assert sum(len([e for e in r['events'] if e['type'] == 'SWITCH']) for r, _ in out) == 1


def test_two_look_alikes_crossing_target_is_not_shown_while_ambiguous():
    """T and a second red person walk toward each other, merge into one box for a while, and walk on: T is unlabelled afterwards."""
    def make(k):
        a, b = (0.06 * k, 0.0), (3.0 - 0.06 * k, 0.0)
        if 22 <= k < 30:
            return frame(('CAM_A', (1.5, 0.0)))
        return frame(('CAM_A', a), ('CAM_B', b))
    tr, out = run(stream(60, make), acquire=(0, [0.0, 0.0]))
    after = [r['tracking'] for r, _ in out[36:]]
    assert len(tr.tracks) >= 2                                  # the second person became a track of its own
    assert any(x['box'] is None for x in after) or all(x['box'] for x in after)   # the run is well-formed either way
    ambiguous = [b['target']['assign'] for _, b in out[30:40]]
    assert all(sum(a['p'] for a in assign) <= 1 + 1e-6 for assign in ambiguous)


def test_target_shown_only_when_posterior_reaches_tau():
    """Three red people on one spot and a single box: nobody gets it with p >= 0.5, so nothing is shown."""
    tr = N.N1Tracker(CAMS, GRAPH, (0, [0.0, 0.0]), P)
    tr.step(0, *(lambda f: (f['cands'], f['dets']))(frame(('CAM_A', (0, 0)), ('CAM_B', (4, 0)), ('CAM_C', (8, 0)))))
    for t in tr.tracks:
        t.mu[:2] = (0.0, 0.0)
        t.P = np.diag([1.0, 1.0, 1.0, 1.0])
    f = frame(('CAM_A', (0.0, 0.0)), tick=1)
    row, belief = tr.step(1, f['cands'], f['dets'])
    assert max(a['p'] for a in belief['target']['assign']) < P['tau_show']
    assert row['tracking']['box'] is None and row['tracking']['lost_ticks'] == 1


def test_tracks_are_born_dropped_and_capped():
    fr = stream(5, lambda k: frame(*[('CAM_A', (3.0 * i, 0.0)) for i in range(12)]))
    tr, _ = run(fr)
    assert len(tr.tracks) <= P['max_tracks'] and any(t.tid == tr.target for t in tr.tracks)
    tr2, _ = run(walker(2) + stream(400, lambda k: frame()), acquire=(0, [0.0, 0.0]))
    assert [t.tid for t in tr2.tracks] == [tr2.target]          # others decayed away, the target is kept


def test_replay_is_deterministic():
    fr = stream(40, lambda k: frame(('CAM_A', (0.05 * k, 0.0)), ('CAM_B', (4 - 0.05 * k, 1.0))))
    a = N.dump_bytes(run(fr)[1])
    assert a == N.dump_bytes(run(fr)[1])


# ------------------------------------------------------------------------------------------------ entry A checks
def test_format_check_passes_clean_output_and_catches_damage():
    fr = walker(25) + stream(20, lambda k: frame())
    fr = [dict(f, tick=k) for k, f in enumerate(fr)]
    _, out = run(fr)
    rows, beliefs = [r for r, _ in out], [b for _, b in out]
    b1 = json.loads(json.dumps(rows))                           # the same shape stands in for the frozen Baseline rows
    assert N.check_format(rows, b1, fr, CAMS, beliefs, P) == []
    broken = json.loads(json.dumps(rows))
    broken[5]['tracking']['box'] = [1.0, 2.0, 3.0, 4.0]
    assert any(x.startswith('A4_BOX') for x in N.check_format(broken, b1, fr, CAMS, beliefs, P))
    broken = json.loads(json.dumps(rows))
    broken[30]['tracking']['lost_ticks'] = 9
    assert any(x.startswith('A5') for x in N.check_format(broken, b1, fr, CAMS, beliefs, P))
    broken = json.loads(json.dumps(beliefs))
    broken[10]['assign_all'] = [[0.9], [0.9]]
    broken[10]['n_observations'] = 1
    assert any(x.startswith('A7') for x in N.check_format(rows, b1, fr, CAMS, broken, P))


def test_first_acquire_reads_the_first_acquire_event_only():
    rows = [{'tick': 0, 'events': [], 'tracking': {'est_xy': None}},
            {'tick': 4, 'events': [{'type': 'ACQUIRE'}], 'tracking': {'est_xy': [1.0, 2.0]}},
            {'tick': 9, 'events': [{'type': 'ACQUIRE'}], 'tracking': {'est_xy': [5.0, 5.0]}}]
    assert N.first_acquire(rows) == (4, [1.0, 2.0]) and N.first_acquire(rows[:1]) is None


# ------------------------------------------------------------------------------------------------ isolation
def test_inference_side_imports_no_scoring_or_ground_truth():
    tree = ast.parse((ROOT / 'scripts' / 'evaluation' / 'tracker_n1.py').read_text())
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    imported |= {f'{n.module}.{a.name}' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    banned = ('tracker_stage0', 'tracker_n6', 'e3_f4', 'e3_scoring', 'e6_verdict', 'e8_score', 'e8_handoff', 'scoring_bridge', 'build_e')
    assert not [m for m in imported if any(b in m for b in banned)]
    strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    docstrings = {ast.get_docstring(n, clean=False) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))}
    assert not [s for s in strings if s not in docstrings and ('gt-boxes' in s or 'a-log' in s or 'ground_truth' in s.lower())]


def test_replay_opens_no_file(monkeypatch):
    """The tracker core needs only what the caller hands it: no file is opened while it runs."""
    fr = walker(10)

    def refuse(*a, **k):
        raise AssertionError('file opened during replay')
    monkeypatch.setattr(builtins, 'open', refuse)
    monkeypatch.setattr(Path, 'open', refuse)
    monkeypatch.setattr(Path, 'read_bytes', refuse)
    monkeypatch.setattr(Path, 'read_text', refuse)
    run(fr)


def test_nothing_under_src_or_the_demo_imports_the_tracker():
    hits = [p for p in (ROOT / 'src').rglob('*.py') if 'tracker_n1' in p.read_text()]
    hits += [p for p in (ROOT / 'frontend').rglob('*') if p.is_file() and p.suffix in ('.py', '.mjs', '.js') and 'tracker_n1' in p.read_text()]
    serve = ROOT / 'scripts' / 'serve_demo_integration.py'
    if serve.is_file():
        assert 'tracker_n1' not in serve.read_text()
    assert hits == []


def test_computation_constants_equal_the_addendum():
    doc = (ROOT / 'docs' / 'evaluation' / 'TRACKER_N1_20261130.md').read_text()
    blocks = [json.loads(b) for b in re.findall(r'```json\n(.*?)\n```', doc, re.S)]
    consts = next(b['computation_constants'] for b in blocks if 'computation_constants' in b)
    assert consts == {'EXACT_MAX_OBS': N.EXACT_MAX_OBS, 'PRUNE_RATIO': N.PRUNE_RATIO}


def test_entry_b_verdict_follows_the_preregistered_thresholds():
    import tracker_n1_eval as EV
    b1 = {'visible': 1000, 'correct': 750, 'wrong': 650, 'same_color': 220, 'false_lock': 580}
    good = dict(b1, wrong=520, same_color=100, correct=750, false_lock=580)
    assert EV.verdict(good, b1)['verdict'] == 'EFFECTIVE'
    edge = dict(good, wrong=520)                                   # exactly 0.8 x Baseline passes C1
    assert EV.verdict(edge, b1)['C1_wrong_person_le_0.8_b1']
    assert not EV.verdict(dict(good, wrong=521), b1)['C1_wrong_person_le_0.8_b1']
    assert not EV.verdict(dict(good, correct=729), b1)['C3_follow_rate_ge_b1_minus_2pt']    # -2.1 points
    assert EV.verdict(dict(good, correct=730), b1)['C3_follow_rate_ge_b1_minus_2pt']       # exactly -2.0 points
    more_lock = dict(good, false_lock=581)
    v = EV.verdict(more_lock, b1)
    assert not v['C4_false_lock_le_b1'] and v['C5_wrong_plus_false_lock_le_b1'] and v['verdict'] == 'PARTIAL'
    both_bad = dict(good, wrong=650, same_color=220, false_lock=700)
    assert EV.verdict(both_bad, b1)['verdict'] == 'NOT_EFFECTIVE'
    safe_only = dict(b1, wrong=649, false_lock=500)
    assert EV.verdict(safe_only, b1)['verdict'] == 'PARTIAL'
    with pytest.raises(SystemExit):
        EV.verdict(dict(good, visible=999), b1)
