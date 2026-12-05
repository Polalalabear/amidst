"""Offline checks for #912. Synthetic replay inputs and the pinned scorer only."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/evaluation'))

import tracker_n6_s3_matrix as M  # noqa: E402


def counters(*, visible, correct, wrong=0, camera=0, same=0, blind=0, lost=0, dp=0, dp_n=0):
    return Counter(visible=visible, correct=correct, wrong=wrong, wrong_camera=camera,
                   same_color=same, false_lock=blind, wrong_plus_blind=wrong + blind,
                   lost=lost, dp_correct=dp, dp_n=dp_n)


def test_metrics_and_deltas_use_unequal_segment_denominators():
    a, b = 'short', 'long'
    base = {a: counters(visible=10, correct=2, wrong=7, camera=5, same=2, lost=1, blind=5, dp=0, dp_n=1),
            b: counters(visible=90, correct=68, wrong=20, camera=6, same=1, lost=2, blind=0, dp=2, dp_n=3)}
    arm = {a: counters(visible=10, correct=9, wrong=0, lost=1, blind=6, dp=1, dp_n=1),
           b: base[b]}
    pooled_base, pooled_arm = (M.aggregate(rows, [a, b]) for rows in (base, arm))
    assert M.metrics(pooled_base) == {
        'follow_rate': 0.70, 'correct_ticks': 70, 'visible_ticks': 100,
        'wrong_person_s': 5.4, 'wrong_camera_s': 2.2, 'same_color_s': 0.6,
        'blind_false_lock_s': 1.0, 'wrong_plus_blind_false_lock_s': 6.4, 'lost_s': 0.6,
        'dp_correct': 2, 'dp_n': 4,
    }
    assert M.deltas(pooled_arm, pooled_base) == {
        'follow_pp': 7.0, 'wrong_person_s': -1.4, 'wrong_camera_s': -1.0, 'same_color_s': -0.4,
        'blind_false_lock_s': 0.2, 'wrong_plus_blind_false_lock_s': -1.2, 'lost_s': 0.0,
        'dp_correct': 1, 'dp_pp': 25.0,
    }


def test_zero_denominators_and_denominator_gate():
    blind = counters(visible=0, correct=0, blind=2)
    assert M.metrics(blind)['follow_rate'] is None
    assert M.deltas(blind, blind)['follow_pp'] is None
    assert M.deltas(blind, blind)['dp_pp'] is None
    with pytest.raises(SystemExit, match='ARM_DENOMINATOR_MISMATCH'):
        M.deltas(blind, counters(visible=1, correct=0))


def test_paired_family_bootstrap_is_deterministic_and_keeps_segments_together():
    scorer = M.T.load_scorer()
    base = {cid: counters(visible=n, correct=c, wrong=n - c, dp=0, dp_n=2)
            for cid, n, c in [('a', 10, 1), ('b', 30, 3), ('c', 100, 90)]}
    arm = {cid: counts.copy() for cid, counts in base.items()}
    arm['a'].update(correct=2, wrong=-2, dp_correct=1)
    arm['b'].update(correct=6, wrong=-6)
    arm['c'].update(correct=-10, wrong=10)
    families = {'F2': ['c'], 'F1': ['a', 'b']}
    expected = M.bootstrap(scorer, arm, base, families)
    assert expected['follow_pp'] == [-10.0, 20.0]
    assert expected['wrong_person_s'] == [-3.2, 4.0]
    assert expected['dp_correct'] == [0, 2]
    assert expected['dp_pp'] == [0.0, 25.0]
    assert M.bootstrap(scorer, arm, base, {'F1': ['b', 'a'], 'F2': ['c']}) == expected


def test_concentration_uses_gross_share_and_preserves_losses_in_net():
    base = {cid: {'correct': 10} for cid in 'abcdef'}
    arm = {cid: {'correct': correct} for cid, correct in zip(base, [14, 14, 13, 12, 10, 7], strict=True)}
    got = M.coverage({cid: [cid] for cid in reversed(base)}, arm, base, 'correct', 1)
    assert [r['id'] for r in got['top_3']] == ['a', 'b', 'c']
    assert got['top_3_share_of_gross_improvement'] == round(11 / 13, 8)
    assert (got['improved'], got['tied'], got['worsened']) == (4, 1, 1)
    assert got['net_improvement_ticks'] == 10
    assert got['net_improvement_ticks_without_top_3'] == -1


def test_strata_preserve_e3_design_and_allow_e6_overlap():
    cases = {
        'E3-B1': {'family': 'E3-B', 'dataset_group': 'e3'},
        'E6-S01': {'family': 'E6-F01', 'dataset_group': 'e6'},
    }
    catalog = {'formal_cases': [{'case_id': 'E6-S01', 'planned_route_summary': 'screen blind 4.5 s',
                                 'planned_decision_points': [{'type': 'SIMILAR_CROSSING'}, {'type': 'BRANCH_HANDOFF'}]}]}
    assert M.strata_of(cases, catalog) == {
        'E3-B1': ['long_blind_gap'],
        'E6-S01': ['same_color_crossing', 'long_blind_gap', 'multi_exit_branch', 'occlusion_departure'],
    }


def test_gate_rejects_per_case_drift_despite_unchanged_totals():
    with pytest.raises(SystemExit, match=r'FROZEN_N6_MISMATCH AMBIGUOUS_ONLY/N6b: per_case'):
        M.require_match('AMBIGUOUS_ONLY/N6b', {'totals': {'dp_correct': 62}, 'per_case': {'a': 1, 'b': 2}},
                        {'totals': {'dp_correct': 62}, 'per_case': {'a': 2, 'b': 1}})


def test_ambiguous_policy_keeps_ambiguity_when_switch_competes_and_ignores_lost():
    def decider(only):
        opts = [{'colors': ['red'], 'ground_xy': [0, 0]}, {'colors': ['red'], 'ground_xy': [2, 0]}]
        dec = M.N6.PolicyDecider(M.N6.keep_policy, only_trigger=only, case_id='test', dataset_group='e3',
                                camera_ids=['CAM_W1'], cands_by_tick={1: opts})
        dec.acquired = True
        dec.prev = {'est_xy': [0, 0]}
        return dec

    tracking = {'state': 'TRACKING', 'events': [{'type': 'SWITCH'}], 'lost_ticks': 0}
    assert decider(None).trigger(1, tracking) == 'SWITCH'
    assert decider('AMBIGUOUS').trigger(1, tracking) == 'AMBIGUOUS'
    lost = {'state': 'LOST', 'lost_ticks': 2}
    assert decider(None).trigger(1, lost) == 'LOST'
    assert decider('AMBIGUOUS').trigger(1, lost) is None


def test_replays_are_deterministic_and_gt_isolated(monkeypatch):
    import e3_f4_run

    def forbidden(*args, **kwargs):
        pytest.fail('Replay accessed scoring, GT, or paid transport')

    monkeypatch.setattr(M.T, 'load_inputs', forbidden)
    monkeypatch.setattr(M.T, 'load_scorer', forbidden)
    monkeypatch.setattr(M.T, 'regimes', forbidden)
    monkeypatch.setattr(M.T, 'score_group', forbidden)
    monkeypatch.setattr(e3_f4_run, 'guarded_transport', forbidden)

    cid, cam = 'synthetic', 'CAM_W1'
    boxes = [[150, 50, 170, 140], [250, 50, 270, 140]]
    cases = {cid: {'dataset_group': 'e3', 'cameras': [cam], 'ticks': 'wire/ticks', 'scene': 'wire/scene',
                   'b1_frozen': 'forbidden/b1', 'gt': 'forbidden/gt'}}
    cands = [{'camera_id': cam, 'box': box, 'colors': ['red'], 'score': 0.9,
              'detection_id': f'D{i + 1}', 'ground_xy': [2 * i, -1]} for i, box in enumerate(boxes)]
    rows = [{'tick': t, 'dets': {cam: [{'bbox': box, 'color': 'red', 'score': 0.9} for box in boxes[:t + 1]]},
             'cands': cands[:t + 1], 'gt': 'forbidden'} for t in range(2)]
    camera = {'camera_id': cam, 'fx': 100, 'fy': 100, 'cx': 160, 'cy': 90, 'width': 320, 'height': 180,
              'camera_to_world': [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 2], [0, 0, 0, 1]]}
    files = {'part2/cases.json': json.dumps(cases), 'wire/ticks': '\n'.join(map(json.dumps, rows)),
             'wire/scene': '{}', 'part2/cameras.catalog.json': json.dumps({'cameras': [camera]})}

    class WirePack:
        def read(self, path):
            assert path in files
            return files[path].encode()

    wire = M.load_replay_inputs(WirePack())
    assert set(wire['cases'][cid]) == {'dataset_group', 'cameras'}
    assert set(wire['ticks'][cid][1]) == {'tick', 'dets', 'cands'}
    graph = {'cameras': [{'camera_id': cam}], 'transitions': []}
    scores = M.N6.Scores({'det_fields': ['L_hue', 'L_bp', 'L_bd', 'L_reid'],
                          'cases': {cid: {'reference': {'tick': 0}, 'dets': {
                              f'1|{cam}|D1': [0.0, 0.0, 0.0, 0.0],
                              f'1|{cam}|D2': [0.0, 0.0, 0.0, 4.0],
                          }}}})
    bare, replays = M.run_replays(wire, graph, scores)
    assert tuple(replays) == M.CELLS
    for trigger in (M.ALL, M.S3):
        rows, info = replays[trigger, 'NONE']
        assert M.N6.H.b1_reproduced(rows[cid], bare[cid])['ok']
        assert info['asks'] == {'AMBIGUOUS': 1}
        assert info['applied'] == {'KEEP': 1}
        assert replays[trigger, 'N6b'][1]['applied'] == {'SELECT': 1}
        assert replays[trigger, 'N6b'][0][cid][1]['tracking']['box'] == boxes[1]
    assert M.run_replays(wire, graph, scores) == (bare, replays)
