"""#887 / #845: P1 (nested duplicate boxes) + P3 (answer extension) on synthetic data (no pack, no GT, no model, no network, no media).

Every gate of ``docs/evaluation/TRACKER_P1P3_20261201.md`` §6.1 has a positive case and a counterexample that must fail / flip (D481)."""
from __future__ import annotations

import ast
import inspect
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_p1p3 as P  # noqa: E402
import tracker_p1p3_eval as EV  # noqa: E402
from amidst.evaluation import e3_scoring as E3S  # noqa: E402

CAMS = ['CAM_A', 'CAM_B', 'CAM_C']
GRAPH = {'cameras': [{'camera_id': c} for c in CAMS],
         'transitions': [{'from_camera_id': 'CAM_A', 'to_camera_id': 'CAM_B'}, {'from_camera_id': 'CAM_B', 'to_camera_id': 'CAM_C'}]}
BIG = [0.0, 0.0, 100.0, 200.0]
SMALL_IN = [20.0, 40.0, 60.0, 120.0]            # inside BIG (fraction 1.0)
REF = {'tick': 0, 'camera_id': 'CAM_A', 'box': [10.0, 10.0, 20.0, 40.0]}
DOC = (ROOT / 'docs' / 'evaluation' / 'TRACKER_P1P3_20261201.md').read_text(encoding='utf-8')


def frame(*items, tick=0):
    """items: (camera, ground xy, bbox[, colour[, score]]); detection ids D1.. per camera in order."""
    cands, dets, count = [], {c: [] for c in CAMS}, {}
    for it in items:
        cam, xy, bbox = it[0], it[1], it[2]
        colour = it[3] if len(it) > 3 else 'red'
        score = it[4] if len(it) > 4 else 0.9
        count[cam] = count.get(cam, 0) + 1
        cands.append({'camera_id': cam, 'detection_id': f'D{count[cam]}', 'ground_xy': None if xy is None else list(xy), 'score': score,
                      'colors': [colour]})
        dets[cam].append({'bbox': list(bbox), 'color': colour, 'score': score})
    return {'tick': tick, 'cands': cands, 'dets': dets}


class Fixed:
    """Answers (only) the given keys with one LR and latency; ``asked`` records every question."""
    name = 'fixed'

    def __init__(self, lr=20.0, latency=0.0, only=None):
        self.lr, self.latency, self.only, self.asked = lr, latency, only, []

    def lookup(self, case_id, tick, members):
        self.asked.append((tick, members))
        if self.only is not None and (tick, members) not in self.only:
            return None
        return {'valid': True, 'lr': self.lr, 'lr_raw': self.lr, 'class': 'SAME_HIGH', 'latencies_s': [self.latency, self.latency / 2]}


def run(frames, source, spec=None, pspec=None, acquire=(0, [0.0, 0.0])):
    tr = P.P1P3Tracker('CASE', CAMS, GRAPH, acquire, REF, source, spec, pspec=pspec)
    last = frames[-1]['tick']
    return tr, [tr.step3(f['tick'], f['cands'], f['dets'], last) for f in frames]


def run_n3(frames, source, spec=None, acquire=(0, [0.0, 0.0])):
    tr = N3.N3Tracker('CASE', CAMS, GRAPH, acquire, REF, source, spec)
    last = frames[-1]['tick']
    return tr, [tr.step3(f['tick'], f['cands'], f['dets'], last) for f in frames]


def run_n1(frames, acquire=(0, [0.0, 0.0])):
    tr = N.N1Tracker(CAMS, GRAPH, acquire, N.PARAMS)
    return [tr.step(f['tick'], f['cands'], f['dets']) for f in frames]


def dump(x):
    return N.dump_bytes(x)


def nested_frames(n=24):
    """A person seen by CAM_A as a big box plus a nested small duplicate (ground points 0.05 m apart), a second person in CAM_B
    that crosses her, and a third far away: P1 changes the observations here, P3 has cross-camera neighbours."""
    out = []
    for k in range(n):
        out.append(frame(('CAM_A', (0.06 * k, 0.0), BIG), ('CAM_A', (0.06 * k + 0.05, 0.0), SMALL_IN),
                         ('CAM_B', (2.2 - 0.04 * k, 0.0), [5.0, 5.0, 95.0, 190.0]), ('CAM_C', (9.0, 9.0), BIG), tick=k))
    return out


def obs_of(colour, xy, cams):
    return {'xy': list(xy), 'color': colour,
            'members': [{'camera_id': c, 'detection_id': 'D1', 'score': 0.9, 'ground_xy': list(xy)} for c in cams]}


# ------------------------------------------------------------------------------------------------ parameters (never edited after the fact)
def doc_json_blocks():
    return [json.loads(x) for x in re.findall(r'```json\n(.*?)\n```', DOC, re.S)]


def test_params_equal_the_preregistration_block():
    blocks = doc_json_blocks()
    assert P.P1P3_PARAMS == blocks[0]
    assert EV.CONSTS == blocks[1]
    for key in P.P1P3_PARAMS:                                    # counterexample: any changed value must break the equality
        changed = dict(P.P1P3_PARAMS)
        v = changed[key]
        changed[key] = (not v) if isinstance(v, bool) else (1.0 if v is None else v + 1 if isinstance(v, (int, float)) else v + 'x')
        assert changed != blocks[0]
    assert P.SENSITIVITY == {'P1-gate': {'p1': True, 'p1_ground_gate_m': 1.5}, 'P3-w1': {'p3': True, 'p3_weight': 1.0},
                             'P3-pos': {'p3': True, 'p3_extend_negative': False}}
    assert N.PARAMS['tau_show'] == 0.5 and N.PARAMS['merge_m'] == 1.5 and N3.N3_PARAMS['alpha'] == 1.0   # frozen parameters


def test_runner_refuses_to_run_with_unpinned_thresholds():
    EV.require_pinned(EV.CONSTS)                                 # pinned: passes
    for key in ('R_P1_pt', 'R_P3_pt', 'R_P13_pt', 'theta_P1_pt', 'theta_P3_pt', 'theta_P13_pt'):
        with pytest.raises(SystemExit):
            EV.require_pinned(dict(EV.CONSTS, **{key: None}))


def test_min_effect_threshold_rule():
    assert EV.theta_of(4.238532, 0.14, 0.5) == (0.593394, False)
    assert EV.theta_of(4.733945, 0.14, 0.5) == (0.662752, False)
    assert EV.theta_of(0.495413, 0.14, 0.5) == (0.5, True)       # R < floor: CEILING_BELOW_FLOOR
    assert EV.theta_of(3.0, 0.14, 0.5) == (0.5, False)           # floor binds, ceiling above it
    assert (EV.CONSTS['theta_P1_pt'], EV.CONSTS['theta_P13_pt']) == (0.593394, 0.662752)
    assert EV.CONSTS['ceiling_below_floor'] == ['P3'] and round(5.4 / 10.9, 6) == EV.CONSTS['R_P3_pt'] < EV.CONSTS['min_effect_floor_pt']
    assert round(46.2 / 10.9, 6) == EV.CONSTS['R_P1_pt'] and round(51.6 / 10.9, 6) == EV.CONSTS['R_P13_pt']


# ------------------------------------------------------------------------------------------------ P1 rule
def kept_ids(frame_):
    kept, dec = P.dedup_nested(frame_['cands'], frame_['dets'])
    return [c['detection_id'] for c in kept], dec


def test_nested_same_camera_same_colour_small_box_is_dropped_keeping_the_larger():
    f = frame(('CAM_A', (0, 0), BIG), ('CAM_A', (0.1, 0), SMALL_IN))
    ids, dec = kept_ids(f)
    assert ids == ['D1'] and dec == [['CAM_A', 'red', 'D1', 'D2', 1.0]]           # larger kept, decision recorded
    f = frame(('CAM_A', (0.1, 0), SMALL_IN), ('CAM_A', (0, 0), BIG))                # the order of the input does not matter
    assert kept_ids(f) == (['D2'], [['CAM_A', 'red', 'D2', 'D1', 1.0]])        # the big box is now D2: it is still the one kept
    assert len(N.merge_observations(P.dedup_nested(f['cands'], f['dets'])[0])) == 1       # one observation instead of two
    assert len(N.merge_observations(f['cands'])) == 2                                        # (counterexample: without P1 it is two)


def test_p1_boundary_is_inclusive_at_nest_min():
    small = [0.0, 0.0, 100.0, 100.0]
    on = frame(('CAM_A', (0, 0), [20.0, 0.0, 200.0, 200.0]), ('CAM_A', (0.1, 0), small))        # fraction exactly 0.8
    assert P.nest_fraction(small, [20.0, 0.0, 200.0, 200.0]) == 0.8 and kept_ids(on)[0] == ['D1']
    below = frame(('CAM_A', (0, 0), [20.01, 0.0, 200.0, 200.0]), ('CAM_A', (0.1, 0), small))    # 0.7999: both stay
    assert P.nest_fraction(small, [20.01, 0.0, 200.0, 200.0]) < 0.8 and kept_ids(below) == (['D1', 'D2'], [])


@pytest.mark.parametrize('shift,fraction', [(50.0, 0.5), (21.0, 0.79)])
def test_two_real_people_with_overlapping_boxes_below_threshold_are_kept(shift, fraction):
    f = frame(('CAM_A', (0, 0), [0.0, 0.0, 100.0, 200.0]), ('CAM_A', (0.8, 0), [shift, 0.0, shift + 100.0, 200.0]))
    assert P.nest_fraction(f['dets']['CAM_A'][1]['bbox'], f['dets']['CAM_A'][0]['bbox']) == pytest.approx(fraction)
    assert kept_ids(f) == (['D1', 'D2'], [])
    assert len(N.merge_observations(P.dedup_nested(f['cands'], f['dets'])[0])) == 2        # two observations (two people)


def test_p1_never_crosses_colour_or_camera():
    colour = frame(('CAM_A', (0, 0), BIG), ('CAM_A', (0.1, 0), SMALL_IN, 'blue'))
    assert kept_ids(colour) == (['D1', 'D2'], [])
    camera = frame(('CAM_A', (0, 0), BIG), ('CAM_B', (0.1, 0), SMALL_IN))
    assert kept_ids(camera)[1] == [] and len(P.dedup_nested(camera['cands'], camera['dets'])[0]) == 2
    same = frame(('CAM_A', (0, 0), BIG), ('CAM_A', (0.1, 0), SMALL_IN))                       # counterexample of the counterexamples
    assert kept_ids(same)[1] != []


def test_p1_chain_is_decided_against_kept_boxes_only():
    a, b, c = [0.0, 0.0, 100.0, 100.0], [15.0, 0.0, 105.0, 100.0], [85.0, 0.0, 105.0, 100.0]
    assert P.nest_fraction(b, a) > 0.8 and P.nest_fraction(c, b) == 1.0 and P.nest_fraction(c, a) < 0.8
    f = frame(('CAM_A', (0, 0), a), ('CAM_A', (0.1, 0), b), ('CAM_A', (0.2, 0), c))
    ids, dec = kept_ids(f)
    assert ids == ['D1', 'D3'] and [d[3] for d in dec] == ['D2']      # B absorbed by A; C is only checked against A (kept) and stays
    import itertools
    for perm in itertools.permutations(f['cands']):                  # the outcome does not depend on the input order
        kept, decisions = P.dedup_nested(list(perm), f['dets'])
        assert {c_['detection_id'] for c_ in kept} == {'D1', 'D3'} and decisions == dec


def test_p1_ignores_ineligible_candidates():
    f = frame(('CAM_A', (0, 0), BIG), ('CAM_A', None, SMALL_IN), ('CAM_A', (0.1, 0), SMALL_IN, 'green'))
    assert kept_ids(f) == (['D1', 'D2', 'D3'], [])                      # no ground point / colour not red or blue: untouched
    assert P.eligible(f['cands'][0]) and not P.eligible(f['cands'][1]) and not P.eligible(f['cands'][2])


def test_p1_ground_gate_description_arm_keeps_far_apart_people():
    near = frame(('CAM_A', (0, 0), BIG), ('CAM_A', (0.5, 0), SMALL_IN))
    far = frame(('CAM_A', (0, 0), BIG), ('CAM_A', (4.0, 0), SMALL_IN))                # a fully hidden other person, 4 m behind
    gate = dict(P.P1P3_PARAMS, p1_ground_gate_m=1.5)
    assert len(P.dedup_nested(near['cands'], near['dets'], gate)[0]) == 1
    assert len(P.dedup_nested(far['cands'], far['dets'], gate)[0]) == 2              # P1-gate keeps both
    assert len(P.dedup_nested(far['cands'], far['dets'])[0]) == 1                    # known weakness of the main rule: merged


def test_p1_display_box_is_the_kept_larger_box():
    frames = [frame(('CAM_A', (0, 0), BIG), ('CAM_A', (0.05, 0), SMALL_IN), tick=k) for k in range(8)]
    _, out = run(frames, N3.NullSource(), pspec={'p1': True})
    shown = [r['tracking']['box'] for r, _ in out if r['tracking']['box']]
    assert shown and all(b == BIG for b in shown)


# ------------------------------------------------------------------------------------------------ P3 rule
def test_p3_extends_to_the_unique_cross_camera_same_colour_neighbour_within_3m():
    obs = [obs_of('red', (0, 0), ['CAM_A']), obs_of('red', (2.0, 0), ['CAM_B'])]
    ext, out = P.extension_vector(obs, {0: 20.0})
    assert ext == {1: 20.0 ** 0.5} and out == {0: 'EXTENDED'}


def test_p3_never_crosses_colour_and_records_the_reason():
    obs = [obs_of('red', (0, 0), ['CAM_A']), obs_of('blue', (2.0, 0), ['CAM_B'])]
    assert P.extension_vector(obs, {0: 20.0}) == ({}, {0: 'X1'})


def test_p3_radius_boundary_is_3m_inclusive():
    on = [obs_of('red', (0, 0), ['CAM_A']), obs_of('red', (3.0, 0), ['CAM_B'])]
    off = [obs_of('red', (0, 0), ['CAM_A']), obs_of('red', (3.0001, 0), ['CAM_B'])]
    assert P.extension_vector(on, {0: 20.0})[1] == {0: 'EXTENDED'}
    assert P.extension_vector(off, {0: 20.0}) == ({}, {0: 'X3'})


def test_p3_never_extends_to_an_observation_sharing_a_camera():
    obs = [obs_of('red', (0, 0), ['CAM_A']), obs_of('red', (2.0, 0), ['CAM_A'])]       # two people seen by one camera
    assert P.extension_vector(obs, {0: 20.0}) == ({}, {0: 'X2'})
    mixed = [obs_of('red', (0, 0), ['CAM_A', 'CAM_B']), obs_of('red', (2.0, 0), ['CAM_B', 'CAM_C'])]    # one shared camera is enough
    assert P.extension_vector(mixed, {0: 20.0}) == ({}, {0: 'X2'})


def test_p3_needs_a_unique_candidate_for_j():
    obs = [obs_of('red', (0, 0), ['CAM_A']), obs_of('red', (2.0, 0), ['CAM_B']), obs_of('red', (-2.0, 0), ['CAM_C'])]
    assert P.extension_vector(obs, {0: 20.0}) == ({}, {0: 'X4'})
    assert P.extension_vector(obs[:2], {0: 20.0})[1] == {0: 'EXTENDED'}


def test_p3_needs_mutual_uniqueness():
    obs = [obs_of('red', (0, 0), ['CAM_A']), obs_of('red', (2.0, 0), ['CAM_B']), obs_of('red', (4.5, 0), ['CAM_C'])]
    assert P.candidates_of(obs, 0, P.P1P3_PARAMS) == [1] and P.candidates_of(obs, 1, P.P1P3_PARAMS) == [0, 2]
    assert P.extension_vector(obs, {0: 20.0}) == ({}, {0: 'X5'})       # k = 1 has another neighbour: not extended
    far = obs[:2] + [obs_of('red', (6.0, 0), ['CAM_C'])]
    assert P.extension_vector(far, {0: 20.0})[1] == {0: 'EXTENDED'}


def test_known_weakness_two_different_people_2_5m_apart_are_extended_and_counted_as_errors():
    obs = [obs_of('red', (0, 0), ['CAM_A']), obs_of('red', (2.5, 0), ['CAM_B'])]      # two different people, mutually unique
    ext, _ = P.extension_vector(obs, {0: 20.0})
    assert ext == {1: 20.0 ** 0.5}                                         # the rule cannot tell: H4 has to measure it
    stats = EV.ext_error_stats([{'lr_ext': ext[1], 'on_target': False}])
    assert stats['wrong_positive'] == 1 and EV.judge(
        {**GOOD, 'follow_num': 100}, line='B', theta_pt=0.6, effective_available=True, base_pass=PASS, arm_pass=PASS,
        h4=stats, h5=None, recovered_ticks=80)['harmful']['H4_extension_error_rate_gt_max']


def test_own_answer_has_priority_over_extension():
    obs = [obs_of('red', (0, 0), ['CAM_A']), obs_of('red', (2.0, 0), ['CAM_B'])]
    ext, out = P.extension_vector(obs, {0: 20.0, 1: 8.0})
    assert ext == {} and out == {0: 'X6', 1: 'X6'}                         # k keeps its own LR (not a product)
    assert P.extension_vector(obs, {0: 20.0, 1: 1.0})[1] == {0: 'X6'}      # an own answer with LR 1 still counts as an answer
    assert P.extension_vector(obs, {0: 20.0})[1] == {0: 'EXTENDED'}


def test_p3_weight_is_a_tempering_and_negative_extends_symmetrically():
    obs = [obs_of('red', (0, 0), ['CAM_A']), obs_of('red', (2.0, 0), ['CAM_B'])]
    vals = [P.extension_vector(obs, {0: lr})[0][1] for lr in (0.05, 0.2, 0.5, 2.0, 5.0, 20.0)]
    assert vals == sorted(vals) and vals[0] == pytest.approx(0.05 ** 0.5) and vals[-1] == pytest.approx(20.0 ** 0.5)
    assert max(vals) <= 20.0 ** 0.5 + 1e-12 < 5.0 and vals[0] == pytest.approx(1 / vals[-1])      # symmetric, below the new answer's 20
    assert P.extension_vector(obs, {0: 100.0})[0][1] == pytest.approx(20.0 ** 0.5)               # clipped to 20 first
    assert P.extension_vector(obs, {0: 1.0}) == ({}, {})                                          # LR 1: nothing to extend
    pos = dict(P.P1P3_PARAMS, p3_extend_negative=False)
    assert P.extension_vector(obs, {0: 0.05}, pos) == ({}, {0: 'NEG_SKIPPED'})                   # counterexample of the main arm
    assert P.extension_vector(obs, {0: 0.05})[0] == {1: pytest.approx(0.05 ** 0.5)}
    assert P.extension_vector(obs, {0: 20.0}, dict(P.P1P3_PARAMS, p3_weight=1.0))[0] == {1: 20.0}   # P3-w1: the full clipped LR


# ------------------------------------------------------------------------------------------------ tracker: G1 / G1b / G1c / G1d
def source_cases():
    return [N3.NullSource(), N3.MockSource(), Fixed(20.0, 1.0), Fixed(20.0, 0.0)]


def test_flags_off_reproduces_n3_rows_beliefs_and_logs():
    frames = nested_frames()
    for src in source_cases():
        a_tr, a = run_n3(frames, src)
        b_tr, b = run(frames, src, pspec={})
        assert dump(a) == dump(b) and dump(a_tr.log) == dump(b_tr.log) and b_tr.log.keys() == a_tr.log.keys()


def test_impossible_nest_threshold_reproduces_n3():
    frames = nested_frames()
    for src in source_cases():
        _, a = run_n3(frames, src)
        _, b = run(frames, src, pspec={'p1': True, 'p1_nest_min': 1.01})
        assert dump(a) == dump(b)


def test_g1_comparator_detects_an_acting_p1():
    frames = nested_frames()
    for src in source_cases():
        _, a = run_n3(frames, src)
        _, b = run(frames, src, pspec={'p1': True})
        assert dump(a) != dump(b)                                       # counterexample: the same scene with the real threshold differs
    assert P.same_outputs({'C': {'rows': [1], 'beliefs': [2], 'log': {}}}, {'C': {'rows': [1], 'beliefs': [3], 'log': {}}}, logs=True) == ['C']


def test_lr_one_with_p3_reproduces_n1():
    frames = nested_frames()
    n1 = run_n1(frames)
    for src in (Fixed(20.0, 1.0), Fixed(20.0, 0.0), N3.MockSource()):
        _, out = run(frames, src, {'force_lr_one': True}, {'p3': True})
        assert dump(out) == dump(n1)                                   # 1 ** w = 1: the extension vector is empty


def test_lr_one_with_p1_p3_equals_p1_null_and_differs_from_n1():
    frames = nested_frames()
    for src in (Fixed(20.0, 1.0), N3.MockSource()):
        _, both = run(frames, src, {'force_lr_one': True}, {'p1': True, 'p3': True})
        _, p1 = run(frames, src, {'force_lr_one': True}, {'p1': True})
        assert dump(both) == dump(p1)
        assert dump(both) != dump(run_n1(frames))                        # counterexample: P1 is acting, so this is not N1


# ------------------------------------------------------------------------------------------------ tracker: P3 in the loop
def split_frames(n=16):
    """One person seen by CAM_A at (0, 0) and, 2 m away, by CAM_B (a split observation); nothing else."""
    return [frame(('CAM_A', (0.0, 0.0), BIG), ('CAM_B', (2.0, 0.0), BIG), tick=k) for k in range(n)]


J, K = ('CAM_A:D1',), ('CAM_B:D1',)


def target_p(belief, members):
    return next((a['p'] for a in belief['target']['assign'] if tuple(sorted(a['members'])) == members), 0.0)


def test_p3_extension_moves_the_belief_to_the_split_observation_and_is_logged():
    frames = split_frames()
    src = lambda: Fixed(20.0, 0.0, only={(5, J)})                      # noqa: E731
    _, base = run_n3(frames, src())
    tr, p3 = run(frames, src(), pspec={'p3': True})
    assert target_p(p3[5][1], K) > target_p(base[5][1], K)
    assert tr.log['p3'] == {f'5|{J[0]}|{K[0]}': [20.0, pytest.approx(20.0 ** 0.5)]}
    assert tr.log['p3_outcome'] == {f'5|{J[0]}': 'EXTENDED'}
    assert P.check_a14({'C': {'log': tr.log}}) == []
    bad = {'accepted': [], 'p3': {f'5|{J[0]}|{K[0]}': [20.0, 4.0]}}
    assert P.check_a14({'C': {'log': bad}}) and 'A14' in P.check_a14({'C': {'log': bad}})[0]       # counterexample: unaccepted source


def test_p3_extension_exists_only_from_the_source_answers_arrival():
    frames = split_frames()
    only = {(5, J)}
    _, base = run_n3(frames, Fixed(20.0, 1.0, only=only))
    tr, p3 = run(frames, Fixed(20.0, 1.0, only=only), pspec={'p3': True})            # latency 1 s: arrives at tick 10
    assert dump([r for r, _ in base[:10]]) == dump([r for r, _ in p3[:10]])           # rows already written do not change
    assert dump([b for _, b in base[:10]]) == dump([b for _, b in p3[:10]])           # and the beliefs before the arrival are N3's
    assert dump([b for _, b in base[10:]]) != dump([b for _, b in p3[10:]]) and tr.log['replays'] >= 1
    _, early = run(frames, Fixed(20.0, 0.0, only=only), pspec={'p3': True})           # counterexample: arriving at tick 5 acts at tick 5
    assert dump([b for _, b in base[5:10]]) != dump([b for _, b in early[5:10]])


def test_p3_replay_equals_zero_latency_belief():
    frames = split_frames()
    only = {(5, J)}
    _, late = run(frames, Fixed(20.0, 1.0, only=only), pspec={'p3': True})
    _, zero = run(frames, Fixed(20.0, 0.0, only=only), pspec={'p3': True})
    assert dump(late[-1][1]) == dump(zero[-1][1])                                    # the retroactive replay ends in the zero-latency belief


def test_p3_acts_only_at_the_evidence_tick_and_its_log_does_not_repeat_under_replay():
    frames = split_frames()
    tr, _ = run(frames, Fixed(20.0, 1.0, only={(5, J)}), pspec={'p3': True})
    assert tr.log['replays'] >= 1 and len(tr.log['p3']) == 1                           # replayed more than once, recorded once
    assert tr._lr_vector(5, tr.obs_at[5]) and set(tr._lr_vector(5, tr.obs_at[5])) == {0, 1}
    assert tr._lr_vector(6, tr.obs_at[6]) == {}                                        # no carry into the next tick (that is P2)


def test_own_answer_in_the_loop_is_not_multiplied():
    frames = [frame(('CAM_A', (0.0, 0.0), BIG), ('CAM_B', (1.6, 0.0), BIG), tick=k) for k in range(16)]      # both are plausible: both are asked
    src = Fixed(20.0, 0.0, only={(5, J), (5, K)})
    tr, _ = run(frames, src, pspec={'p3': True}, acquire=(0, [0.8, 0.0]))
    assert {a for a in src.asked if a[0] == 5} == {(5, J), (5, K)}
    assert tr.log['p3'] == {} and tr.log['p3_outcome'] == {f'5|{J[0]}': 'X6', f'5|{K[0]}': 'X6'}
    assert tr._lr_vector(5, tr.obs_at[5]) == {0: 20.0, 1: 20.0}


def test_deterministic_with_p1_and_p3():
    frames = nested_frames()
    a = run(frames, N3.MockSource(), pspec={'p1': True, 'p3': True})
    b = run(frames, N3.MockSource(), pspec={'p1': True, 'p3': True})
    assert dump(a[1]) == dump(b[1]) and dump(a[0].log) == dump(b[0].log)


# ------------------------------------------------------------------------------------------------ A15 (P1 is a function of one tick)
def test_a15_dedup_is_deterministic_and_removes_only_dropped_boxes():
    inp = {'ticks': {'C': nested_frames(4)}}
    assert P.check_a15(inp) == []
    broken = P.dedup_nested
    try:                                                              # counterexample: a P1 that also loses an undropped box is caught
        P.dedup_nested = lambda cands, dets, pp=P.P1P3_PARAMS: (broken(cands, dets, pp)[0][:-1], broken(cands, dets, pp)[1])
        assert any('A15_DROPPED_SET_DIFFERS' in x for x in P.check_a15(inp))
    finally:
        P.dedup_nested = broken


# ------------------------------------------------------------------------------------------------ GT isolation, 0 paid, no network
BANNED = ('tracker_stage0', 'tracker_n6_eval', 'tracker_n1_eval', 'tracker_n5_cloud', 'e3_f4', 'e3_scoring', 'e6_verdict', 'e8_score',
          'e8_handoff', 'e8b', 'scoring_bridge', 'api_budget', 'openai', 'urllib', 'requests', 'http', 'tracker_p2', 'tracker_lost_decomp')


def banned_imports(source: str) -> list[str]:
    tree = ast.parse(source)
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    bad = [m for m in imported if any(b in m for b in BANNED)]
    strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    docstrings = {ast.get_docstring(n, clean=False) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))}
    bad += [s for s in strings if s not in docstrings and ('gt-boxes' in s or 'a-log' in s or 'ground_truth' in s.lower() or s == 'label_of')]
    bad += [n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr == 'label_of']
    bad += [n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == 'label_of']
    return bad


def test_inference_module_imports_nothing_banned():
    assert banned_imports((ROOT / 'scripts' / 'evaluation' / 'tracker_p1p3.py').read_text()) == []


def test_import_checker_flags_banned_sources():
    for src in ('import tracker_n6_eval', 'from tracker_stage0 import x', 'import urllib.request', 'from openai import OpenAI',
                'import requests', 'from api_budget import ApiGuard', 'x = "gt-boxes"', 'y = label_of(1)', 'z = E6.label_of(1)'):
        assert banned_imports(src), src
    assert banned_imports('import math\nimport tracker_n1\nimport tracker_n3') == []


def test_no_network_or_apiguard_import_and_ledger_unchanged():
    text = (ROOT / 'scripts' / 'evaluation' / 'tracker_p1p3.py').read_text()
    assert 'ApiGuard' not in text and 'openai' not in text.lower().replace('docstring', '') and not banned_imports(text)
    assert banned_imports('import openai')                              # counterexample
    assert EV.ledger_rows(Path('/nonexistent/usage.jsonl')) is None      # a missing ledger is not 0 rows (G7 fails on it)


def test_dedup_and_extension_are_functions_of_boxes_observations_and_answers_only():
    assert list(inspect.signature(P.dedup_nested).parameters) == ['cands', 'dets', 'pp']
    assert list(inspect.signature(P.extension_vector).parameters) == ['obs', 'base', 'pp']
    f = frame(('CAM_A', (0, 0), BIG), ('CAM_A', (0.1, 0), SMALL_IN))
    g = frame(('CAM_A', (0, 0), BIG), ('CAM_A', (0.1, 0), SMALL_IN))
    for c, label in zip(g['cands'], ('T', 'A')):                         # GT-like labels on the inputs must change nothing
        c['gt_label'], c['label'] = label, label
    assert P.dedup_nested(f['cands'], f['dets'])[1] == P.dedup_nested(g['cands'], g['dets'])[1]
    _, a = run(nested_frames(), N3.MockSource(), pspec={'p1': True, 'p3': True})
    labelled = nested_frames()
    for fr in labelled:
        for c in fr['cands']:
            c['gt_label'] = 'T' if c['camera_id'] == 'CAM_A' else 'A'
    _, b = run(labelled, N3.MockSource(), pspec={'p1': True, 'p3': True})
    assert dump(a) == dump(b)


# ------------------------------------------------------------------------------------------------ scoring side: oracle, gates, verdicts
class FakeS:
    cluster_bootstrap = staticmethod(E3S.cluster_bootstrap)

    @staticmethod
    def judge_box(box, body, size):
        hit = box == body
        return {'primary': hit, 'iou': 1.0 if hit else 0.0, 'center_in': hit}


class CacheLike:
    """Stands in for the N5 cache: carries answer content that the oracle arm must never read."""

    def __init__(self, entries):
        self.entries = entries

    def lookup(self, case_id, tick, members):
        return self.entries.get((case_id, tick, members))


def test_oracle_arm_uses_only_cache_availability_and_latency():
    f = frame(('CAM_A', (0.0, 0.0), BIG), ('CAM_A', (3.0, 0.0), [200.0, 0.0, 300.0, 200.0]), tick=5)
    actors = {'C1': {5: {'T': {'present': True, 'gt_visible': ['CAM_A'], 'gt_boxes': {'CAM_A': f['dets']['CAM_A'][0]['bbox']}}}}}
    ticks = {'C1': {5: f}}

    def entry(**kw):
        return {'valid': True, 'lr': 3.0, 'lr_raw': 3.0, 'p_same': 0.9, 'class': 'SAME_HIGH', 'latencies_s': [7.0, 5.0], **kw}
    keys = [(('C1', 5, ('CAM_A:D1',))), (('C1', 5, ('CAM_A:D2',)))]

    def outputs(cache):
        src = EV.N3E.OracleSource(FakeS, actors, ticks, cache)
        return [src.lookup(*k) for k in keys]
    base = outputs(CacheLike({k: entry() for k in keys}))
    permuted = outputs(CacheLike({k: entry(lr=0.01, lr_raw=99.0, p_same=0.001, **{'class': 'DIFF_HIGH'}) for k in keys}))
    assert base == permuted and base[0]['lr'] == 20.0 and base[1]['lr'] == 1 / 20.0 and base[0]['latencies_s'] == [7.0, 5.0]
    assert outputs(CacheLike({keys[0]: entry(valid=False), keys[1]: entry()}))[0]['valid'] is False         # availability matters
    assert outputs(CacheLike({keys[0]: entry(latencies_s=[1.0]), keys[1]: entry()}))[0]['latencies_s'] == [1.0]   # latency matters
    assert outputs(CacheLike({keys[1]: entry()}))[0] is None                                               # not cached -> no answer


def test_baseline_gate_detects_a_changed_count():
    ref = {'C1': {'correct': 10, 'visible': 20, 'lost': 5}, 'C2': {'correct': 1, 'visible': 2, 'lost': 0}}
    assert EV.baseline_gate(json.loads(json.dumps(ref)), ref) == []
    bad = json.loads(json.dumps(ref))
    bad['C2']['lost'] += 1                                              # one tick more in one case
    assert EV.baseline_gate(bad, ref) == ['TICKS_DIFFER C2']
    assert EV.baseline_gate({'C1': ref['C1']}, ref)                      # a missing case is a failure too


def test_frozen_hash_gate_detects_a_changed_file(tmp_path):
    (tmp_path / 'a.py').write_bytes(b'abc')
    import hashlib
    table = {'a.py': hashlib.sha256(b'abc').hexdigest(), 'b.py': hashlib.sha256(b'x').hexdigest()}
    assert list(EV.frozen_hash_gate(tmp_path, table)) == ['b.py']        # b.py is missing
    (tmp_path / 'b.py').write_bytes(b'x')
    assert EV.frozen_hash_gate(tmp_path, table) == {}
    (tmp_path / 'b.py').write_bytes(b'y')                                # one byte changed
    assert list(EV.frozen_hash_gate(tmp_path, table)) == ['b.py']
    real = EV.frozen_hash_gate(ROOT, EV.FROZEN)                          # the frozen N1 / N3 files themselves
    assert real == {}


# a main-arm difference that is EFFECTIVE on line B (all of E1-E5 hold and nothing is harmful)
GOOD = {'follow_num': 100, 'follow_den': 1000, 'follow_ci': [0.05, 0.15], 'd_correct': 100, 'd_wrong': -5, 'd_false_lock': 0, 'd_errors': -5,
        'wrong_ci': [-20, 5], 'false_lock_ci': [-5, 5], 'errors_ci': [-20, 0]}
PASS = {c: True for c in EV.CKEY}


def verdict(d=None, *, line='B', theta=0.6, available=True, base_pass=PASS, arm_pass=PASS, h4=None, h5=None, rec=80):
    return EV.judge({**GOOD, **(d or {})}, line=line, theta_pt=theta, effective_available=available, base_pass=base_pass, arm_pass=arm_pass,
                    h4=h4, h5=h5, recovered_ticks=rec)


def test_verdict_harmful_when_any_h_condition():
    assert verdict()['verdict'] == 'EFFECTIVE'
    assert verdict({'errors_ci': [1, 8]})['harmful']['H1_errors_ci_lower_gt_0'] and verdict({'errors_ci': [1, 8]})['verdict'] == 'HARMFUL'
    h2 = verdict({'false_lock_ci': [1, 8]})                              # false locks up although wrong + false lock combined is fine
    assert h2['harmful']['H2_wrong_or_false_lock_ci_lower_gt_0'] and not h2['harmful']['H1_errors_ci_lower_gt_0'] and h2['verdict'] == 'HARMFUL'
    assert verdict({'wrong_ci': [1, 8]})['verdict'] == 'HARMFUL'
    lost = dict(PASS, C4_false_lock_le_b1=False)
    assert verdict(arm_pass=lost)['harmful']['H3_a_baseline_criterion_lost'] and verdict(arm_pass=lost)['verdict'] == 'HARMFUL'
    assert verdict(base_pass=lost, arm_pass=lost)['verdict'] == 'EFFECTIVE'      # not a loss when the baseline did not pass it
    h4 = verdict(h4={'positive': 20, 'wrong_positive': 3})
    assert h4['harmful']['H4_extension_error_rate_gt_max'] and h4['verdict'] == 'HARMFUL'
    h5 = verdict(h5={'decisions': 100, 'wrong': 5, 'target_decisions': 10, 'target_wrong': 2})
    assert h5['harmful']['H5_wrong_merge_rate_gt_max'] and h5['verdict'] == 'HARMFUL'                       # only the target-involved rate is over 10 %
    assert not verdict(h5={'decisions': 100, 'wrong': 10, 'target_decisions': 10, 'target_wrong': 1})['harmful']['H5_wrong_merge_rate_gt_max']


def test_verdict_effective_needs_every_condition():
    each = {'E1_follow_gain_point_gt_0_and_ci_lower_gt_0': {'follow_ci': [-0.01, 0.2]},
            'E2_follow_gain_ge_theta': {'follow_num': 5},
            'E3_trade_ratio': {'d_errors': 60, 'errors_ci': [-20, 0]},
            'E4_errors_ci_upper_le_half_of_gain': {'errors_ci': [-20, 51]}}
    for key, d in each.items():
        v = verdict(d)
        assert not v['effective'][key] and v['verdict'] != 'EFFECTIVE', key
    v = verdict(rec=49)                                                  # fewer than half of the new correct ticks come from the target bucket
    assert not v['effective']['E5_gain_comes_from_the_target_bucket'] and v['verdict'] == 'SAME_DIRECTION'
    assert verdict(line='A')['verdict'] == 'SAME_DIRECTION'              # line A never gets EFFECTIVE
    assert verdict(available=False)['verdict'] == 'SAME_DIRECTION'       # CEILING_BELOW_FLOOR (P3 alone)
    assert verdict({'follow_num': 0, 'd_correct': 0, 'd_errors': 0, 'errors_ci': [-1, 1]})['verdict'] == 'NO_GAIN'


def test_verdict_boundaries():
    assert verdict({'follow_num': 6})['effective']['E2_follow_gain_ge_theta']                    # 0.6 pt exactly passes
    assert not verdict({'follow_num': 5})['effective']['E2_follow_gain_ge_theta']
    assert verdict({'errors_ci': [-20, 50]})['effective']['E4_errors_ci_upper_le_half_of_gain']  # exactly 0.5 x the gain passes
    assert not verdict({'errors_ci': [-20, 51]})['effective']['E4_errors_ci_upper_le_half_of_gain']
    assert verdict({'d_errors': 50})['effective']['E3_trade_ratio'] and not verdict({'d_errors': 51})['effective']['E3_trade_ratio']
    assert verdict(rec=50)['effective']['E5_gain_comes_from_the_target_bucket'] and not verdict(rec=49)['effective']['E5_gain_comes_from_the_target_bucket']
    assert not verdict(h4={'positive': 20, 'wrong_positive': 2})['harmful']['H4_extension_error_rate_gt_max']     # exactly 10 %: not harmful
    assert verdict(h4={'positive': 20, 'wrong_positive': 3})['harmful']['H4_extension_error_rate_gt_max']
    assert not verdict(h5={'decisions': 10, 'wrong': 1, 'target_decisions': 10, 'target_wrong': 1})['harmful']['H5_wrong_merge_rate_gt_max']
    assert verdict(h4={'positive': 0, 'wrong_positive': 0})['verdict'] == 'EFFECTIVE'                           # no extensions: no rate


def test_wrong_merge_rate_counts_label_mismatch():
    dec = [{'kept': 'T', 'dropped': 'T'}, {'kept': 'A', 'dropped': 'A'}, {'kept': 'A', 'dropped': 'B'}, {'kept': 'T', 'dropped': 'NONE'},
           {'kept': 'NONE', 'dropped': 'T'}]
    s = EV.wrong_merge_stats(dec)
    assert s == {'decisions': 5, 'wrong': 3, 'target_decisions': 3, 'target_wrong': 2, 'actor_vs_actor_wrong': 1, 'with_none': 2,
                 'target_box_dropped': 1,
                 'label_pairs': {'A|B': 1, 'NONE|T': 2}}
    assert EV.wrong_merge_stats([])['decisions'] == 0 and EV.wrong_merge_stats([{'kept': 'T', 'dropped': 'T'}])['wrong'] == 0


def test_question_status_counts_the_logged_statuses():
    logs = {'C1': {'queries': [{'status': 'ANSWERED'}, {'status': 'NOT_CACHED'}, {'status': 'TOO_SMALL'}]},
            'C2': {'queries': [{'status': 'NOT_CACHED'}, {'status': 'ANSWERED'}]}}
    q = EV.question_status(logs)
    assert q['status'] == {'ANSWERED': 2, 'NOT_CACHED': 2, 'TOO_SMALL': 1} and q['questions_excluding_too_small'] == 4 and q['cache_hit_rate'] == 0.5


def test_extension_error_rate_counts_positive_extension_on_non_target():
    ev = [{'lr_ext': 4.4, 'on_target': True}, {'lr_ext': 4.4, 'on_target': False}, {'lr_ext': 0.2, 'on_target': True},
          {'lr_ext': 0.2, 'on_target': False}]
    assert EV.ext_error_stats(ev) == {'extensions': 4, 'positive': 2, 'wrong_positive': 1, 'negative': 2, 'negative_on_target': 1}


def test_flip_table_and_recovered_ticks_only_count_lost_to_correct_in_the_target_bucket():
    base = {'C': {0: 'LOST', 1: 'LOST', 2: 'LOST', 3: 'CORRECT', 4: 'LOST', 5: 'LOST'}}
    arm = {'C': {0: 'CORRECT', 1: 'CORRECT', 2: 'WRONG_PERSON', 3: 'LOST', 4: 'CORRECT', 5: 'LOST'}}
    assert EV.flip_table(base, arm) == {'CORRECT->LOST': 1, 'LOST->CORRECT': 3, 'LOST->WRONG_PERSON': 1}
    bucket = {('C', 0): 'SPLIT_SAME_CAM', ('C', 1): 'SPLIT_CROSS', ('C', 2): 'SPLIT_SAME_CAM', ('C', 3): 'SPLIT_SAME_CAM', ('C', 4): 'SPLIT_SAME_CAM'}
    assert EV.recovered_ticks(base, arm, bucket, set(), {'SPLIT_SAME_CAM'}) == 2        # ticks 0 and 4; tick 1 is another bucket, 2 went wrong, 3 was not lost
    assert EV.recovered_ticks(base, arm, bucket, {('C', 4)}, {'SPLIT_SAME_CAM'}) == 1   # a SEARCHING tick of the baseline is excluded
    assert EV.recovered_ticks(base, arm, bucket, set(), {'SPLIT_SAME_CAM', 'SPLIT_CROSS'}) == 3


def cases(n=16):
    return {'cases': {f'C{i}': {'family': f'F{i}'} for i in range(n)}}


def per_case(correct, visible=100, wrong=5, false_lock=5):
    return {'correct': correct, 'visible': visible, 'wrong': wrong, 'false_lock': false_lock}


def test_paired_differences_use_exact_ticks_and_family_bootstrap():
    inp = cases()
    base = {c: per_case(40) for c in inp['cases']}
    arm = {c: per_case(60, wrong=7, false_lock=3) for c in inp['cases']}            # +20 correct, +2 wrong, -2 false lock per case
    d = EV.paired(FakeS, inp, arm, base)
    assert (d['follow_num'], d['follow_den'], d['d_correct'], d['d_wrong'], d['d_false_lock'], d['d_errors']) == (320, 1600, 320, 32, -32, 0)
    assert d['follow_ci'][0] > 0 and d['errors_ci'] == [0, 0] and d['wrong_ci'][0] == 32
    with pytest.raises(SystemExit):
        EV.paired(FakeS, inp, {c: per_case(60, visible=99) for c in inp['cases']}, base)       # different visible tick counts


def test_arm_plans_cover_exactly_the_preregistered_groups():
    plans = EV.arm_plans()
    assert set(plans) == {'N3-oracle', 'N3-oracle-full', 'P1-oracle', 'P1-oracle-full', 'P3-oracle', 'P3-oracle-full', 'P13-oracle',
                          'P13-oracle-full', 'P1-gate-oracle-full', 'P3-w1-oracle-full', 'P3-pos-oracle-full', 'N1+P1'}
    assert plans['N3-oracle']['mask'] and plans['N3-oracle']['spec'] == {} and not plans['N3-oracle-full']['mask']
    assert plans['N3-oracle-full']['spec'] == {'latency': 'zero'} and plans['N3-oracle']['pspec'] == plans['N3-oracle-full']['pspec'] == {}
    assert plans['P13-oracle']['pspec'] == {'p1': True, 'p3': True} and plans['P13-oracle']['base'] == 'N3-oracle'
    assert plans['P3-oracle-full']['base'] == 'N3-oracle-full' and all(plans[a]['line'] == 'B' for a in plans if a.endswith('-full'))
    assert plans['N1+P1']['null'] and not EV.judged(plans['N1+P1']) and not EV.judged(plans['P3-pos-oracle-full'])
    assert [a for a in plans if EV.judged(plans[a])] == ['P1-oracle', 'P1-oracle-full', 'P3-oracle', 'P3-oracle-full', 'P13-oracle', 'P13-oracle-full']
    assert EV.BUCKETS['P13'] == EV.BUCKETS['P1'] | EV.BUCKETS['P3']


# ================================================================================================ review fixes of PR #903 (D481 counterexamples)
import copy  # noqa: E402
import random  # noqa: E402


def good_a12_report():
    src = {'passed': True, 'cases': 28, 'p1_acting': True, 'G1_flags_off_equals_n3_differing': [], 'G1b_p3_lr1_equals_n1_differing': [],
           'G1c_impossible_threshold_equals_n3_differing': [], 'G1d_p13_lr1_equals_p1_lr1_differing': []}
    return {'schema': P.SCHEMA, 'entry': 'A12', 'gt_read': False, 'passed': True, 'code_sha256': {'a.py': 'h1'}, 'pack_manifest_sha256': 'pk',
            'n5_cache_sha256': 'n5', 'a12': {n: dict(src) for n in EV.A12_SOURCES}}


A12_KW = dict(code={'a.py': 'h1'}, pack_sha='pk', n5_sha='n5', n_cases=28)


def test_a12_binding_accepts_a_complete_report_and_refuses_every_gap():
    assert EV.a12_binding_gate(good_a12_report(), **A12_KW) == []
    assert EV.a12_binding_gate({'passed': True, 'gt_read': False}, **A12_KW)                      # the bare flag the review used
    muts = {'schema': lambda r: r.update(schema='x'), 'entry': lambda r: r.update(entry='mock'), 'gt_read': lambda r: r.update(gt_read=True),
            'code': lambda r: r.update(code_sha256={'a.py': 'h2'}), 'pack': lambda r: r.update(pack_manifest_sha256='zz'),
            'n5': lambda r: r.update(n5_cache_sha256=None), 'passed': lambda r: r.update(passed=False),
            'source_missing': lambda r: r['a12'].pop('n5_cache'), 'source_extra': lambda r: r['a12'].update(extra=dict(r['a12']['null'])),
            'cases27': lambda r: r['a12']['mock'].update(cases=27), 'not_acting': lambda r: r['a12']['null'].update(p1_acting=False),
            'differing': lambda r: r['a12']['mock'].update(G1_flags_off_equals_n3_differing=['C1']),
            'source_failed': lambda r: r['a12']['n5_cache'].update(passed=False)}
    for name, mut in muts.items():
        r = good_a12_report()
        mut(r)
        assert EV.a12_binding_gate(r, **A12_KW), name
    assert EV.a12_binding_gate(good_a12_report(), **{**A12_KW, 'n_cases': 16})                    # a different case count


def test_score_binding_refuses_any_changed_dependency():
    now = EV.scoring_binding(ROOT, gt_list_sha='g', scorer_sha='s', n5_sha='n')
    assert 'scripts/evaluation/tracker_n6_eval.py' in now['frozen_sha256'] and all(now['frozen_sha256'].values())
    doc = {'scoring_binding': copy.deepcopy(now)}
    assert EV.score_binding_gate(doc, now) == []
    assert EV.score_binding_gate({}, now) == ['SCORING_BINDING_MISSING']
    for key, val in (('gt_list_sha256', 'other'), ('scorer_sha256', 'other'), ('n5_cache_sha256', 'other')):
        assert EV.score_binding_gate(doc, {**now, key: val}) == [f'BINDING_DIFFERS {key}']
    changed = copy.deepcopy(now)
    changed['frozen_sha256']['scripts/evaluation/tracker_n6_eval.py'] = '0' * 64                  # label_of lives in this file
    assert EV.score_binding_gate(doc, changed) == ['BINDING_FROZEN_DIFFERS scripts/evaluation/tracker_n6_eval.py']


def test_g0c_b1_totals_gate_detects_a_different_total():
    want = {'follow_rate': 0.7534, 'lost_s': 138.4}
    assert EV.b1_totals_gate(dict(want), want) == []
    assert EV.b1_totals_gate({**want, 'lost_s': 138.6}, want)


def test_g1_comparator_reports_an_extra_or_missing_case():
    one = {'C': {'rows': [1], 'beliefs': [2], 'log': {}}}
    assert P.same_outputs(one, one, logs=True) == []
    assert P.same_outputs({}, one, logs=True) == ['CASE_SET_DIFFERS C']
    assert P.same_outputs(one, {}, logs=True) == ['CASE_SET_DIFFERS C']
    assert P.same_outputs(one, {**one, 'D': one['C']}, logs=False) == ['CASE_SET_DIFFERS D']


def arm_gate_entry(**over):
    return {'deterministic': True, 'A2_A7_format_failures': {}, 'A10_causal_failures': [], 'A14_failures': [], **over}


def test_gates_passed_refuses_g5_g7_a15_and_per_arm_failures():
    arms = {'X': arm_gate_entry()}
    assert EV.gates_passed(arms, [], 5, 5)
    assert not EV.gates_passed({'X': arm_gate_entry(deterministic=False)}, [], 5, 5)               # G5: second replay differs
    assert not EV.gates_passed(arms, [], 5, 6)                                                    # G7: ledger changed
    assert not EV.gates_passed(arms, [], None, None)                                              # G7: ledger missing
    assert not EV.gates_passed(arms, [], 5, None)
    assert not EV.gates_passed(arms, ['A15_X'], 5, 5)
    for bad in ({'A2_A7_format_failures': {'C': ['A3_KEYS']}}, {'A10_causal_failures': ['x']}, {'A14_failures': ['x']},
                {'G1_differs_from_n3': ['C']}, {'G2_differs_from_published': ['TICKS_DIFFER C']}):
        assert not EV.gates_passed({'X': arm_gate_entry(**bad)}, [], 5, 5), bad


def test_ledger_gate_states(tmp_path):
    assert EV.ledger_rows(tmp_path / 'missing.jsonl') is None and EV.ledger_rows(None) is None
    f = tmp_path / 'usage.jsonl'
    f.write_text('{"a":1}\n{"a":2}\n\n')
    assert EV.ledger_rows(f) == 2
    assert EV.ledger_gate(2, 2) == [] and EV.ledger_gate(2, 3) and EV.ledger_gate(None, None) == ['LEDGER_MISSING']


def tiny_inp(frames):
    _, res = run(frames, N3.NullSource(), pspec={})
    rows = [r for r, _ in res]
    return {'cases': {'CASE': {'cameras': CAMS, 'family': 'F'}}, 'ticks': {'CASE': frames}, 'b1': {'CASE': rows}, 'graph': GRAPH}, rows


def test_g6_a12_reports_a_p1_that_does_nothing():
    plain = [frame(('CAM_A', (0.06 * k, 0.0), BIG), ('CAM_B', (2.2 - 0.04 * k, 0.0), [5.0, 5.0, 95.0, 190.0]), tick=k) for k in range(12)]
    out = P.a12(tiny_inp(plain)[0], {'null': (N3.NullSource(), {})})['null']
    assert out['p1_acting'] is False and out['passed'] is False                                  # no nested box: P1 cannot be told from N1
    out = P.a12(tiny_inp(nested_frames(12))[0], {'null': (N3.NullSource(), {})})['null']
    assert out['p1_acting'] is True and out['passed'] is True                                    # counterexample's twin: it acts here


def test_format_gates_fail_for_a2_a3_a6_samples():
    inp, rows = tiny_inp(nested_frames(6))
    tr, out = run(nested_frames(6), N3.NullSource(), pspec={})
    res = {'CASE': {'rows': copy.deepcopy(rows), 'beliefs': [b for _, b in out], 'log': copy.deepcopy(tr.log)}}
    assert P.format_gates(inp, res)['A2_A7_format_failures'] == {}
    r2 = copy.deepcopy(res)
    r2['CASE']['rows'][3]['tick'] = 99                                                            # A2: ticks differ from the input
    assert any('A2' in x for x in P.format_gates(inp, r2)['A2_A7_format_failures']['CASE'])
    r3 = copy.deepcopy(res)
    r3['CASE']['rows'][2]['tracking']['state'] = 'BOGUS'                                          # A3: not a known state
    assert any('A3' in x for x in P.format_gates(inp, r3)['A2_A7_format_failures']['CASE'])
    r6 = copy.deepcopy(res)
    r6['CASE']['rows'][0]['events'] = []                                                          # A6: no ACQUIRE where Baseline has one
    assert any('A6' in x for x in P.format_gates(inp, r6)['A2_A7_format_failures']['CASE'])


def test_a15_catches_an_added_candidate():
    inp = {'ticks': {'C': nested_frames(3)}}
    real = P.dedup_nested

    def adding(cands, dets, pp=P.P1P3_PARAMS):
        kept, dec = real(cands, dets, pp)
        return kept + [{'camera_id': 'CAM_C', 'detection_id': 'D99', 'ground_xy': [1.0, 1.0], 'score': 0.9, 'colors': ['red']}], dec
    try:
        P.dedup_nested = adding
        assert any('A15_CANDIDATE_ADDED' in x for x in P.check_a15(inp))
    finally:
        P.dedup_nested = real
    assert P.check_a15(inp) == []


def test_h5_overall_rate_alone_is_harmful():
    v = verdict(h5={'decisions': 100, 'wrong': 11, 'target_decisions': 100, 'target_wrong': 5})   # overall 11 % > 10 %, target-involved 5 %
    assert v['harmful']['H5_wrong_merge_rate_gt_max'] and v['verdict'] == 'HARMFUL'
    assert not verdict(h5={'decisions': 100, 'wrong': 10, 'target_decisions': 100, 'target_wrong': 10})['harmful']['H5_wrong_merge_rate_gt_max']


def test_closure_rule_4_3_changes_when_a_single_group_is_effective():
    base = {'P1-oracle': 'HARMFUL', 'P1-oracle-full': 'HARMFUL', 'P3-oracle': 'SAME_DIRECTION', 'P3-oracle-full': 'SAME_DIRECTION',
            'P13-oracle': 'HARMFUL', 'P13-oracle-full': 'HARMFUL'}
    assert EV.closure(base) == 'CLOSE_INVALID_OR_HARMFUL'
    p1_ok = {**base, 'P1-oracle': 'SAME_DIRECTION', 'P1-oracle-full': 'EFFECTIVE'}
    assert EV.closure(p1_ok) == 'ADOPT_ALONE:P1'                                                  # a single effective, non-harmful group
    assert EV.closure({**p1_ok, 'P1-oracle': 'HARMFUL'}) == 'CLOSE_INVALID_OR_HARMFUL'            # but not when its masked line is harmful
    good = {k: 'SAME_DIRECTION' for k in base}
    assert EV.closure({**good, 'P13-oracle-full': 'EFFECTIVE'}) == 'WORTH_A_NEW_PREREGISTRATION_WITH_REAL_ANSWERS'
    assert EV.closure({**good, 'P13-oracle-full': 'EFFECTIVE', 'P13-oracle': 'HARMFUL'}) == 'CLOSE_INVALID_OR_HARMFUL'
    assert EV.closure(good) == 'REPORT_GAP_COORDINATOR_DECIDES'
    assert EV.closure({**good, 'P13-oracle-full': 'NO_GAIN'}) == 'CLOSE_INVALID_OR_HARMFUL'


def test_bootstrap_unit_seed_and_count_are_the_frozen_ones():
    # 16 families with 1-3 cases each; different differences and denominators per case (fixed pseudo-random fixture)
    rng = random.Random(5)
    spec = {f'F{i}': [(rng.randint(-15, 40), rng.randint(40, 130)) for _ in range(1 + i % 3)] for i in range(16)}
    inp = {'cases': {f'{f}-{i}': {'family': f} for f, v in spec.items() for i in range(len(v))}}
    base = {f'{f}-{i}': per_case(50, visible=den) for f, v in spec.items() for i, (_, den) in enumerate(v)}
    arm = {f'{f}-{i}': per_case(50 + d, visible=den) for f, v in spec.items() for i, (d, den) in enumerate(v)}
    d = EV.paired(FakeS, inp, arm, base)
    assert (d['follow_num'], d['follow_den']) == (sum(x[0] for v in spec.values() for x in v), sum(x[1] for v in spec.values() for x in v))
    clusters = {f: sorted((dc, den, 0, 0) for dc, den in v) for f, v in spec.items()}
    rate = lambda vs: sum(x[0] for v in vs for x in v) / sum(x[1] for v in vs for x in v)       # noqa: E731
    assert d['follow_ci'] == E3S.cluster_bootstrap(clusters, rate, 2000, 660)
    assert d['follow_ci'] != E3S.cluster_bootstrap(clusters, rate, 2000, 661)                      # a different seed gives other end points
    assert d['follow_ci'] != E3S.cluster_bootstrap(clusters, rate, 1999, 660)                      # so does a different count
    per_case_clusters = {f'{f}-{i}': [x] for f, v in clusters.items() for i, x in enumerate(v)}
    assert d['follow_ci'] != E3S.cluster_bootstrap(per_case_clusters, rate, 2000, 660)             # sampling whole cases would differ
    assert d['follow_ci'] == FIXED_FOLLOW_CI

FIXED_FOLLOW_CI = [0.05928543384373773, 0.22828507795100222]
