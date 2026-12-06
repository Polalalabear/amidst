"""Synthetic checks for the read-only #982 diagnostics and legacy scoring boundaries."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts' / 'evaluation'))

import check_e6_data_separation as E6  # noqa: E402
import check_offline_scoring_inputs as audit  # noqa: E402
import e8_score_run as E8  # noqa: E402


@pytest.mark.parametrize(('present', 'visibility', 'regime'), [
    (True, [], 'FULL_BLIND'), (False, [], 'TRUE_DEPARTURE'), (True, ['SYN_CAM'], 'VISIBLE'),
])
def test_e6_explicit_fields_match_the_existing_regime_contract(tmp_path, capsys, present, visibility, regime):
    gt = tmp_path / 'synthetic.json'
    actor = {'id': 'SYN', 'present': present, 'gt_visible': visibility}
    rows = {tick: {'tick': tick, 'actors': [actor]} for tick in range(15)}
    assert E6._derive_gt_regime(gt_by_tick=rows, start_tick=0, window_ticks=15, target_id='SYN') == (regime, None)
    data = json.dumps({'ticks': list(rows.values())}).encode()
    gt.write_bytes(data)
    assert audit.main(['e6', '--gt', str(gt), '--gt-sha256', hashlib.sha256(data).hexdigest(),
                       '--start-tick', '0', '--target', 'SYN']) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['status'] == 'OK' and report['windows'] == [{'start_tick': 0, 'findings': []}]
    assert gt.read_bytes() == data


@pytest.mark.parametrize(('actor', 'codes'), [
    ({'gt_visible': []}, ['MISSING_PRESENT']),
    ({'present': None}, ['INVALID_PRESENT', 'MISSING_GT_VISIBLE']),
    ({'present': 'false', 'gt_visible': {}}, ['INVALID_PRESENT', 'INVALID_GT_VISIBLE']),
    ({'present': 0, 'gt_visible': ''}, ['INVALID_PRESENT', 'INVALID_GT_VISIBLE']),
    ({'present': True, 'gt_visible': None}, ['INVALID_GT_VISIBLE']),
    ({'present': True, 'gt_visible': [False]}, ['INVALID_GT_VISIBLE']),
    ({'present': True, 'gt_visible': ['']}, ['INVALID_GT_VISIBLE']),
])
def test_e6_distinguishes_missing_and_malformed_fields(actor, codes):
    ticks = {tick: {'actors': [{'id': 'SYN', 'present': True, 'gt_visible': []}]} for tick in range(15)}
    ticks[2]['actors'] = [{'id': 'SYN', **actor}]
    assert audit.e6_window_findings(ticks, 0, 'SYN') == [{'tick': 2, 'code': code} for code in codes]


def test_e6_pin_and_window_coverage(tmp_path, capsys):
    path = tmp_path / 'synthetic.json'
    data = b'{"ticks":[{"tick":0,"actors":[{"id":"SYN","present":true}]}]}'
    path.write_bytes(data)
    args = ['e6', '--gt', str(path), '--start-tick', '0', '--target', 'SYN', '--gt-sha256']
    assert audit.main([*args, '0' * 64]) == 1
    assert json.loads(capsys.readouterr().out)['errors'] == ['GT_PIN_MISMATCH']
    assert audit.main([*args, hashlib.sha256(data).hexdigest()]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out['status'] == 'REVIEW_REQUIRED'
    assert out['windows'][0]['findings'] == [{'tick': 0, 'code': 'MISSING_GT_VISIBLE'},
                                               *[{'tick': tick, 'code': 'MISSING_TICK'} for tick in range(1, 15)]]


def checkpoint(root, filename, answer):
    d = root / 'checkpoints'
    d.mkdir(parents=True, exist_ok=True)
    path = d / filename
    path.write_text(json.dumps({'mode': 'L2_p0', 'result': {'records': [{'answer': answer}]}}))
    return path


def test_e8_reversed_inputs_flag_conflicts_and_scorer_refuses_them(tmp_path, capsys):
    r1, r2 = tmp_path / 'r1', tmp_path / 'r2'
    named = 'test__L2_p0.json'
    copies = 'copy__L2_p0.json'
    paths = [checkpoint(r1, named, 'K1'), checkpoint(r2 / 'export', named, 'K2'),
             checkpoint(r1, copies, 'test-hidden-answer'), checkpoint(r2 / 'export', copies, 'test-hidden-answer')]
    before = [path.read_bytes() for path in paths]
    reports = []
    for roots in ([r1, r2], [r2, r1]):
        assert audit.main(['e8', '--run', *map(str, roots)]) == 1
        raw = capsys.readouterr().out
        assert 'test-hidden-answer' not in raw and str(tmp_path) not in raw
        report = json.loads(raw)
        assert report['status'] == 'REVIEW_REQUIRED' and report['files_hashed'] == 4
        reports.append({item['name']: (item['kind'], {s['sha256'] for s in item['sources']}) for item in report['duplicates']})
        with pytest.raises(SystemExit, match='CONFLICTING_BYTES test__L2_p0.json'):
            E8.load_checkpoints(roots)
    assert reports[0] == reports[1]
    assert reports[0][named][0] == 'CONFLICTING_BYTES' and len(reports[0][named][1]) == 2
    assert reports[0][copies][0] == 'IDENTICAL_BYTES' and len(reports[0][copies][1]) == 1
    assert [path.read_bytes() for path in paths] == before


def test_e8_identical_copies_pass_and_a_nondirectory_is_flagged(tmp_path, capsys):
    r1, r2 = tmp_path / 'r1', tmp_path / 'r2'
    for root in [r1, r2]:
        checkpoint(root, 'copy__L2_p0.json', 'SYN')
    args = ['e8', '--run', str(r1), str(r2)]
    assert audit.main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['duplicates'][0]['kind'] == 'IDENTICAL_BYTES' and report['unique_names'] == 1
    archive = tmp_path / 'synthetic.zip'
    archive.write_bytes(b'NO ZIP OPEN')
    assert audit.main([*args, str(archive)]) == 1
    assert json.loads(capsys.readouterr().out)['errors'] == [{'root': 3, 'code': 'RUN_DIRECTORY_REQUIRED'}]


def test_e8_scorer_still_accepts_identical_copies(tmp_path):
    for root in [tmp_path / 'r1', tmp_path / 'r2' / 'export']:
        checkpoint(root, 'copy__L2_p0.json', 'SYN')
    recs, part2 = E8.load_checkpoints([tmp_path / 'r1', tmp_path / 'r2'])
    assert recs == [{'answer': 'SYN'}] and part2 == {}


def test_e6_contradictory_present_and_visible_is_review_required(tmp_path, capsys):
    actor = {'id': 'SYN', 'present': False, 'gt_visible': ['SYN_CAM']}
    data = json.dumps({'ticks': [{'tick': t, 'actors': [actor]} for t in range(15)]}).encode()
    gt = tmp_path / 'synthetic.json'
    gt.write_bytes(data)
    assert audit.main(['e6', '--gt', str(gt), '--gt-sha256', hashlib.sha256(data).hexdigest(),
                       '--start-tick', '0', '--target', 'SYN']) == 1
    report = json.loads(capsys.readouterr().out)
    assert report['status'] == 'REVIEW_REQUIRED'
    assert {f['code'] for f in report['windows'][0]['findings']} == {'CONTRADICTORY_PRESENT_GT_VISIBLE'}


def _formal(tmp_path, actors_by_tick):
    data = json.dumps({'actor_id': 'SYN', 'ticks': [{'tick': t, 'actors': [a]} for t, a in enumerate(actors_by_tick)]}).encode()
    (tmp_path / 'gt.json').write_bytes(data)
    return {'formal_cases': [{'case_id': 'C1', 'family_id': 'F', 'gt_path': 'gt.json', 'gt_sha256': hashlib.sha256(data).hexdigest(),
                              'actual_decision_points': [{'dp_id': 'D1', 'tick': 0, 'type': 'X', 'gt_regime': 'VISIBLE'}]}]}


def test_e6_verdict_refuses_to_score_when_a_frozen_window_tick_loses_gt_visible(tmp_path):
    import e6_verdict_run as V
    full = [{'id': 'SYN', 'present': True, 'gt_visible': ['SYN_CAM']} for _ in range(15)]
    missing = [dict(a) for a in full]
    del missing[7]['gt_visible']
    # complete input passes the gate (then stops at the missing runs, i.e. the pre-existing behaviour)
    with pytest.raises(SystemExit, match='RUNS_MISSING'):
        V.score(_formal(tmp_path, full), tmp_path, [], None, None, ['B1'])
    with pytest.raises(SystemExit, match=r'REVIEW_REQUIRED C1.*"D1": \["MISSING_GT_VISIBLE"\]'):
        V.score(_formal(tmp_path, missing), tmp_path, [], None, None, ['B1'])
    absent = [dict(a) for a in full]
    del absent[7]['present']
    with pytest.raises(SystemExit, match='MISSING_PRESENT'):
        V.score(_formal(tmp_path, absent), tmp_path, [], None, None, ['B1'])
