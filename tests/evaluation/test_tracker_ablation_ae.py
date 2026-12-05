"""#910 regression tests on synthetic observations, with no LOCAL evidence required."""
from __future__ import annotations

import builtins
from copy import deepcopy
import json
from pathlib import Path
import socket
import sys

import pytest

from amidst.evaluation import e3_scoring

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts' / 'evaluation'))

import tracker_ablation_ae as AE  # noqa: E402
from test_tracker_n3 import CAMS, GRAPH, REF, Fixed, crossing  # noqa: E402


@pytest.fixture
def observations():
    return {
        'cases': {'CASE': {'cameras': CAMS, 'family': 'F1'}},
        'ticks': {'CASE': [crossing(tick) for tick in range(36)]},
        'graph': GRAPH,
        'b1': {'CASE': [{'tick': 0, 'events': [{'type': 'ACQUIRE'}],
                         'tracking': {'box': REF['box'], 'active_cam': REF['camera_id'], 'est_xy': [0.0, 0.0]}}]},
    }


def test_local_only_reuses_trigger_and_changes_beliefs(observations):
    n1 = AE.N.run_all(observations)
    neutral = AE.replay_local_only(observations, AE.L.FixedReid(1.0))
    local = AE.replay_local_only(observations, AE.L.FixedReid(0.05))
    assert neutral['CASE']['beliefs'] == n1['CASE']['beliefs']
    log = local['CASE']['log']
    assert not log['accepted']
    assert {q['status'] for q in log['queries']} == {'NOT_CACHED'}
    first = log['temp'][0]['t_e']
    assert first == AE.N3.N3_PARAMS['query_stride_ticks']
    assert local['CASE']['beliefs'][:first] == n1['CASE']['beliefs'][:first]
    assert local['CASE']['beliefs'][first] != n1['CASE']['beliefs'][first]


def test_fixed_questions_reproduce_and_remove_discordant_override_on_arrival(observations):
    source = Fixed(lr=8.0, latency=1.0, only={(5, ('CAM_A:D1',))})
    a3 = AE.L.run_all(observations, source, AE.L.FixedReid(0.05))
    reference = AE.replay_fixed(observations, a3)
    a3_case = a3['CASE']
    assert reference['CASE'] == {k: a3_case[k] for k in ('rows', 'beliefs')}
    removed = AE.replay_fixed(observations, a3, frozenset({'disagree'}))['CASE']
    arrival = a3_case['log']['accepted'][0]['t_a']
    assert removed['beliefs'][:arrival] == a3_case['beliefs'][:arrival]
    assert removed['beliefs'][arrival] != a3_case['beliefs'][arrival]
    assert removed == AE.replay_fixed(observations, a3, frozenset(AE.OVERRIDES))['CASE']
    assert removed == {k: AE.replay_local_only(observations, AE.L.FixedReid(0.05))['CASE'][k]
                       for k in ('rows', 'beliefs')}


def test_schedule_removes_retained_only_and_preserves_cloud_only():
    queries = [
        {'t_e': 5, 'members': ['A'], 'status': 'ANSWERED', 'lr': 0.5, 't_a': 8,
         'temp_status': 'APPLIED', 'lr_temp': 2.0},
        {'t_e': 5, 'members': ['B'], 'status': 'ARRIVES_AFTER_END', 'lr': 2.0, 't_a': 90,
         'temp_status': 'APPLIED', 'lr_temp': 0.5},
        {'t_e': 5, 'members': ['C'], 'status': 'ANSWERED', 'lr': 1.0, 't_a': 7, 'temp_status': 'NO_REID'},
    ]
    assert [AE.pair_group(q) for q in queries] == ['disagree', 'retained', None]
    items = AE.evidence_schedule(queries, frozenset({'retained'}))[5]
    assert [(i['members'], i['t_a'], i['lr']) for i in items] == [
        (('A',), 5, 2.0), (('A',), 8, 0.5), (('C',), 7, 1.0),
    ]
    assert AE.pair_group(dict(queries[0], lr=1.0)) == 'either_one'
    assert AE.pair_group(dict(queries[0], lr=1.5)) == 'agree'


def test_transition_keeps_all_ticks_and_distinguishes_blind_hold():
    before = {'c': {8: 'LOST', 9: 'WRONG_CAMERA', 10: 'FALSE_LOCK', 11: 'CORRECT', 12: 'FALSE_LOCK'}}
    after = {'c': {8: 'CORRECT', 9: 'LOST', 10: 'BLIND_OK', 11: 'WRONG_PERSON', 12: 'BLIND_HOLD'}}
    out = AE.transition_matrix(before, after, 0.2)
    assert out['ticks'] == 5
    assert out['matrix_ticks']['BLIND_FL']['BLIND_HOLD'] == 1
    assert out['highlight_ticks'] == dict(zip(AE.HIGHLIGHTS, (1, 0, 1, 0, 1, 1)))
    assert out['highlight_seconds']['BLIND_FL->BLIND_OK'] == 0.2
    del after['c'][11]
    with pytest.raises(ValueError, match='TRANSITION_TICKS_DIFFER'):
        AE.transition_matrix(before, after, 0.2)


def test_frozen_gate_rejects_per_case_drift_with_unchanged_totals():
    frozen = {k: {} for k in ('totals', 'per_case', 'per_family', 'ticks', 'seconds', 'per_case_ticks', 'verdict')}
    actual = deepcopy(frozen)
    AE.check_frozen_metrics('A0', actual, frozen)
    actual['per_case_ticks']['c'] = {'wrong': 3}
    with pytest.raises(SystemExit, match='FROZEN_METRICS_DIFFER A0: per_case_ticks'):
        AE.check_frozen_metrics('A0', actual, frozen)


def test_bootstrap_is_paired_by_family_and_deterministic():
    def counts(visible, correct, lost):
        return {'visible': visible, 'correct': correct, 'lost': lost, 'same_color': 0, 'false_lock': 0, 'wrong': 0}

    cases = {'a': {'family': 'one'}, 'b': {'family': 'one'}, 'c': {'family': 'two'}}
    before = {'a': counts(10, 3, 7), 'b': counts(10, 7, 3), 'c': counts(5, 3, 2)}
    after = {'a': counts(10, 8, 2), 'b': counts(10, 6, 4), 'c': counts(5, 2, 3)}
    first = AE.paired_delta(e3_scoring, cases, before, after, 0.2, bootstrap=True)
    assert first == AE.paired_delta(e3_scoring, dict(reversed(list(cases.items()))), before, after, 0.2, bootstrap=True)
    assert first['follow_rate'] == {'point': 0.12, 'ci95': [-0.2, 0.2]}
    assert first['lost_s'] == {'point': -0.6, 'ci95': [-1.6, 0.4]}
    assert first['correct_ticks'] == 3


def test_report_renders_signed_counterfactual_ticks_and_five_opening_sentences():
    arm = {'ticks': {'correct': 7, 'visible': 10}, 'seconds': dict.fromkeys(AE.SECONDS, 0.0)}
    delta = {**{k: {'point': 0.0, 'ci95': [0.0, 0.0]} for k in AE.METRICS}, 'correct_ticks': -3}
    entry = {
        'arms': dict.fromkeys(('B1', 'A0', 'A1', 'A2', 'A3'), arm),
        'contrasts': {'A1-A0': delta, 'A3-A1': delta},
        'override_interventions': {k: {'removed_pairs': 3, 'A3_minus_counterfactual': delta} for k in AE.INTERVENTIONS},
        'transitions': {f'{a}-{b}': {'highlight_ticks': dict.fromkeys(AE.HIGHLIGHTS, 0)} for b, a in AE.COMPARISONS},
        'A3_temp_counts': {'kept_by_cloud_status': {'NOT_CACHED': 346, 'ARRIVES_AFTER_END': 162}},
    }
    rendered = AE.render_report(entry, {'summary.json': '0' * 64})
    conclusion = rendered.split('## ', 1)[0]
    assert conclusion.count('。') == 5
    assert '跟對 tick 淨變動 -3' in conclusion


def test_inference_is_gt_isolated_and_byte_deterministic(observations, tmp_path, monkeypatch):
    allowed = tmp_path / 'scores.json'
    gt = tmp_path / 'gt.json'
    fake_scores = {
        'schema': 'amidst.tracker-n6.scores.v1', 'gt_read': False,
        'det_fields': [None] * 7 + ['L_reid'],
        'cases': {'CASE': {'dets': {'5|CAM_A|D1': [None] * 7 + [-2.0]}}},
    }
    original_read = Path.read_bytes
    original_import = builtins.__import__

    def only_inference_file(path):
        assert path == allowed, f'Inference attempted to read {path}'
        return original_read(path)

    def no_scoring_import(name, *args, **kw):
        assert name not in {'tracker_stage0', 'tracker_n1_eval', 'tracker_n6_eval'}
        assert not name.endswith('e3_scoring')
        return original_import(name, *args, **kw)

    def unexpected_call(*args, **kw):
        pytest.fail('Inference opened a network socket or cloud cache')

    with monkeypatch.context() as patch:
        patch.setattr(Path, 'read_bytes', only_inference_file)
        patch.setattr(builtins, '__import__', no_scoring_import)
        patch.setattr(socket, 'socket', unexpected_call)
        patch.setattr(AE.N3, 'CacheSource', unexpected_call)
        trajectories = []
        for visible in (False, True):
            gt.write_text(json.dumps({'target_visible': visible}))
            fake_scores['cases']['CASE']['gt_path'] = str(gt)
            fake_scores['cases']['CASE']['gt_visible'] = visible
            allowed.write_text(json.dumps(fake_scores))
            result = AE.replay_local_only(observations, AE.L.ReidScores(allowed))
            assert result['CASE']['log']['temp']
            trajectories.append(AE.N.dump_bytes(result))
    assert trajectories[0] == trajectories[1]
