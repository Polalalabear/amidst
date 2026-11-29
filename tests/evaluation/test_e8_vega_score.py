"""E8 Vega Mac scoring (#811): group names, categories, pooling and the expansion gate on synthetic inputs."""
import sys
from pathlib import Path

import pytest

from amidst.evaluation import e8_vega_score as VS

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))
import e3_f4_score as F4  # noqa: E402

S = F4.load_scorer(ROOT / 'src' / 'amidst' / 'evaluation' / 'e3_scoring.py')


def _probe(n, first, probes, new_first, abstain, same=0):
    return {'rounds_2plus': n, 'chose_first_option': first, 'probes': probes, 'probe_chose_new_first_option': new_first,
            'probe_same_choice': same, 'statuses': {'ABSTAIN': abstain, 'OK': n - abstain}}


def test_stop_rule_thresholds_and_verdicts():
    assert VS.STOP_RULE_THRESHOLDS == {'first_option_rate': 0.90, 'probe_new_first_rate': 0.80, 'abstain_rate': 0.90}
    ok = VS.stop_rule([_probe(60, 20, 60, 10, 5, same=40), _probe(40, 10, 40, 8, 4, same=25)])
    assert ok['verdict'] == 'CONTINUE' and ok['triggered'] == []
    assert ok['rates'] == {'first_option_rate': 0.3, 'probe_new_first_rate': 0.18, 'abstain_rate': 0.09}
    # each rule fires on its own at exactly the threshold
    assert VS.stop_rule([_probe(10, 9, 10, 0, 0)])['triggered'] == ['first_option_rate']
    assert VS.stop_rule([_probe(10, 0, 10, 8, 0)])['triggered'] == ['probe_new_first_rate']
    assert VS.stop_rule([_probe(10, 0, 10, 0, 9)])['triggered'] == ['abstain_rate']
    assert VS.stop_rule([_probe(10, 8, 10, 7, 8)])['verdict'] == 'CONTINUE'          # just under every threshold
    # r1 shape: no probe, 119/119 first option and abstain -> STOP; no probe and nothing fired -> NOT_DETERMINED
    r1 = VS.stop_rule([_probe(60, 60, 0, 0, 60), _probe(40, 40, 0, 0, 40), _probe(19, 19, 0, 0, 19)])
    assert r1['verdict'] == 'STOP' and r1['triggered'] == ['first_option_rate', 'abstain_rate'] and r1['rates']['probe_new_first_rate'] is None
    assert VS.stop_rule([_probe(10, 1, 0, 0, 1)])['verdict'] == 'NOT_DETERMINED'
    assert VS.stop_rule([])['verdict'] == 'NOT_DETERMINED'


def test_group_names_are_fixed():
    assert VS.GROUPS == ('VEGA_1HZ', 'B1_1HZ', 'VEGA_PERIOD', 'B1_5HZ')
    assert set(VS.CATEGORY_ZH) == set(VS.CATEGORIES)


def test_at_1hz_selects_decision_ticks_and_renumbers():
    rows = [{'tick': t, 'tracking': {}} for t in range(12)]
    assert [r['tick'] for r in VS.at_1hz(rows)] == [1, 2]


@pytest.mark.parametrize('status,choice,qual,vis,cat', [
    ('OK', 'P01', ['P01', 'P03'], True, 'CORRECT'),
    ('OK', 'P02', ['P01'], True, 'WRONG_BOX'),
    ('NOT_VISIBLE', 'NOT_VISIBLE', ['P01'], True, 'MISSED_BOX'),
    ('OK', 'P02', [], True, 'VISIBLE_NO_QUALIFYING_BOX_SELECTED'),
    ('NOT_VISIBLE', 'NOT_VISIBLE', [], True, 'VISIBLE_NO_QUALIFYING_BOX_NOT_VISIBLE'),
    ('NOT_VISIBLE', 'NOT_VISIBLE', [], False, 'CORRECT_NONE'),
    ('OK', 'P01', [], False, 'BLIND_FALSE_LOCK'),
    ('ABSTAIN', 'P01', ['P01'], True, 'MODEL_FAILURE'),
    ('EXPIRED', 'P01', ['P01'], True, 'MODEL_FAILURE'),
])
def test_categorize(status, choice, qual, vis, cat):
    assert VS.categorize(status, choice, qual, vis) == cat


def test_qualifying_any_visible_camera_counts():
    gt = {'present': True, 'gt_visible': ['CAM_A', 'CAM_B'], 'gt_boxes': {'CAM_A': [10, 10, 30, 80], 'CAM_B': [100, 20, 120, 90],
                                                                          'CAM_C': [0, 0, 50, 50]}}
    cands = [{'id': 'P01', 'camera_id': 'CAM_A', 'box': [11, 12, 29, 79]}, {'id': 'P02', 'camera_id': 'CAM_B', 'box': [101, 21, 119, 88]},
             {'id': 'P03', 'camera_id': 'CAM_C', 'box': [0, 0, 50, 50]}, {'id': 'P04', 'camera_id': 'CAM_A', 'box': [200, 10, 220, 80]}]
    assert VS.qualifying(S, cands, gt, (320, 180)) == ['P01', 'P02']          # CAM_C box is not visible: never qualifies
    assert VS.qualifying(S, cands, {'present': False, 'gt_visible': ['CAM_A'], 'gt_boxes': gt['gt_boxes']}, (320, 180)) == []


def metric(follow_c, visible, wc, lost):
    return {'available': True, 'visible_ticks': visible, 'counts': {'CORRECT': follow_c, 'WRONG_CAMERA': wc, 'LOST': lost},
            'wrong_camera_s': wc, 'wrong_person_only_s': 0, 'wrong_person_s': wc, 'lost_s': lost, 'false_lock_s': 0,
            'mislocalized_s': 0, 'visible_s': visible}


def test_pool_and_expansion_gate():
    v = VS.pool([metric(30, 40, 5, 2), metric(50, 60, 3, 4)])
    b = VS.pool([metric(28, 40, 9, 2), metric(50, 60, 6, 4)])
    assert v['follow_rate'] == 0.8 and v['wrong_camera_s'] == 8 and b['wrong_camera_s'] == 15
    ok = VS.expansion_decision(v, b, {'segments': {'end_to_end_s': {'p95': 0.8}}})
    assert ok['expand_to_28'] is True and all(x is True for x in ok['checks'].values())
    slow = VS.expansion_decision(v, b, {'segments': {'end_to_end_s': {'p95': 1.2}}})
    assert slow['expand_to_28'] is False and slow['checks']['latency_p95_le_1s'] is False
    missing = VS.expansion_decision(v, b, None)
    assert missing['checks']['latency_p95_le_1s'] == 'MISSING' and missing['expand_to_28'] is False
    worse = VS.expansion_decision(b, v, {'segments': {'end_to_end_s': {'p95': 0.5}}})
    assert worse['checks']['wrong_camera_fewer'] is False and worse['expand_to_28'] is False
