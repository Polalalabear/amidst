"""E8 adoption-time gate (#780): the four pre-registered conditions and the wrong-camera attribution (synthetic inputs, no GT)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))

import e8_handoff_gate as G  # noqa: E402


def totals(gain=68.0, lost=33.5):
    return {'ref': {'wrong_camera_s': 312.4, 'lost_s': 71.4},
            'test': {'wrong_camera_s': round(312.4 - gain, 3), 'lost_s': round(71.4 + lost, 3)}}


def points(late=0, new=0, n=109):
    """late = reached 1.2 s after ref; new = ref inside the window, test never (ref at tick 15 -> only 0.2 s later)."""
    pts = [{'case_id': 'C', 'tick': i, 'ref': 0, 'test': 6} for i in range(late)]
    pts += [{'case_id': 'C', 'tick': 100 + i, 'ref': 15, 'test': G.MISS} for i in range(new)]
    return pts + [{'case_id': 'C', 'tick': 200 + i, 'ref': 0, 'test': 1} for i in range(n - late - new)]


def test_thresholds_are_the_pre_registered_values():
    assert (G.MIN_WRONG_CAMERA_GAIN_S, G.MAX_LOST_INCREASE_S, G.LATE_S, G.MAX_LATE_POINTS, G.MAX_NEW_MISSES, G.MISS) == (
        68.0, 33.5, 1.0, 9, 5, 16)


def test_every_condition_at_its_boundary_passes():
    res = G.gate(totals(), points(late=9, new=5))
    assert res['met'] and res['visible_points'] == 109
    assert res['conditions']['late_points']['value'] == 9 and res['conditions']['new_misses']['value'] == 5


def test_any_single_condition_fails_the_gate():
    for kw_t, kw_p, name in (({'gain': 67.8}, {}, 'wrong_camera_gain_s'), ({'lost': 33.6}, {}, 'lost_increase_s'),
                             ({}, {'late': 10}, 'late_points'), ({}, {'new': 6}, 'new_misses')):
        res = G.gate(totals(**kw_t), points(**kw_p))
        assert not res['met'] and [k for k, c in res['conditions'].items() if not c['pass']] == [name]


def test_one_second_is_not_late_and_regained_points_do_not_offset_new_misses():
    pts = [{'case_id': 'C', 'tick': 1, 'ref': 0, 'test': 5}, {'case_id': 'C', 'tick': 2, 'ref': 3, 'test': 16},
           {'case_id': 'C', 'tick': 3, 'ref': 16, 'test': 0}]
    t = G.gate(totals(), pts)['timing']
    assert [p['tick'] for p in t['late_points']] == [2] and len(t['new_misses']) == 1 and t['net_new_misses'] == 0
    assert (t['earlier'], t['same'], t['later']) == (1, 0, 2)


def test_attribution_uses_the_last_adopted_answer():
    ad = {'cross_camera': True, 'stable': True}
    log = [{'applied': 'SELECT', 'applied_tick': 2, 'adoption': ad},
           {'applied': 'DROPPED', 'applied_tick': None, 'adoption': ad},                  # never adopted: not a state change
           {'applied': 'NOT_VISIBLE', 'applied_tick': 4}, {'trigger': 'CONFIRM'}]
    cls = {1: 'WRONG_CAMERA', 2: 'WRONG_CAMERA', 3: 'WRONG_CAMERA', 4: 'WRONG_CAMERA', 5: 'CORRECT'}
    ref = {1: 'CORRECT', 2: 'CORRECT', 3: 'WRONG_CAMERA', 4: 'CORRECT', 5: 'WRONG_CAMERA'}
    assert G.attribute(log, cls, ref) == {'none': 1, 'cross_stable': 1, 'not_visible': 0}
