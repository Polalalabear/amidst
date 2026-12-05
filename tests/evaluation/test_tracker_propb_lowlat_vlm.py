"""Unit tests for scripts/evaluation/tracker_propb_lowlat_vlm.py (#928 Proposal B)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts/evaluation'))

import tracker_n5_cloud as N5  # noqa: E402
import tracker_propb_lowlat_vlm as P  # noqa: E402
from amidst.q1q5 import api_budget as ab  # noqa: E402


def _make_pairs_doc(n_fams: int = 16, per_fam: int = 15, *, gt_read: bool = False) -> dict:
    pairs = []
    for fi in range(n_fams):
        fam = f'F{fi:02d}'
        for pi in range(per_fam):
            pairs.append({
                'pair_id': f'E|{fam}-C1|{pi * 5}|0',
                'set': 'E',
                'case_id': f'{fam}-C1',
                'family': fam,
                'tick': pi * 5,
                'members': ['CAM_A:D1'],
                'p_T': 0.5,
                'a': {'role': 'reference', 'tick': 0, 'camera_id': 'CAM_A', 'detection_id': 'D1', 'box': [0, 0, 20, 40]},
                'b': {'role': 'candidate', 'tick': pi * 5, 'camera_id': 'CAM_A', 'detection_id': 'D1', 'box': [1, 1, 21, 41]},
            })
    # Also include a K pair to verify sample ignores set == 'K'
    pairs.append({
        'pair_id': 'K|F00-C1|P1|0|CAM_A:D1|CAM_B:D1',
        'set': 'K',
        'type': 'P1',
        'same': True,
        'case_id': 'F00-C1',
        'family': 'F00',
        'tick': 0,
        'a': {'tick': 0, 'camera_id': 'CAM_A', 'detection_id': 'D1', 'box': [0, 0, 20, 40]},
        'b': {'tick': 0, 'camera_id': 'CAM_B', 'detection_id': 'D1', 'box': [0, 0, 20, 40]},
    })
    return {'schema': 'amidst.tracker-n5-cloud.v1.pairs', 'gt_read': gt_read, 'identity': 'UNCONFIRMED', 'pairs': pairs}


class _FakeCrops:
    def crop(self, case_id: str, spec: dict):
        seed = abs(hash((case_id, spec['tick'], spec['camera_id']))) % 200
        arr = np.full((32, 16, 3), seed, dtype=np.uint8)
        return arr, f'frame_sha_{case_id}_{spec["tick"]}'


def test_stratified_sampling_16_families_deterministic(tmp_path: Path):
    src = tmp_path / 'n5_pairs.json'
    src.write_text(json.dumps(_make_pairs_doc(16, 15)), encoding='utf-8')
    out1 = tmp_path / 'r1'
    out2 = tmp_path / 'r2'
    d1 = P.sample(src, out1, target_n=160, seed=928)
    d2 = P.sample(src, out2, target_n=160, seed=928)
    assert d1['gt_read'] is False
    assert d1['totals']['sampled_E'] == 160
    assert d1['totals']['active_families'] == 16
    assert all(v['sampled'] == 10 for v in d1['family_counts'].values())
    assert [p['pair_id'] for p in d1['pairs']] == [p['pair_id'] for p in d2['pairs']]
    assert all(p['set'] == 'E' for p in d1['pairs'])

    d3 = P.sample(src, tmp_path / 'r3', target_n=160, seed=999)
    assert [p['pair_id'] for p in d1['pairs']] != [p['pair_id'] for p in d3['pairs']]


def test_stratified_sampling_14_active_families_waterfill(tmp_path: Path):
    src = tmp_path / 'n5_pairs_14.json'
    src.write_text(json.dumps(_make_pairs_doc(14, 20)), encoding='utf-8')
    d = P.sample(src, tmp_path / 'r14', target_n=160, seed=928)
    assert d['totals']['sampled_E'] == 160
    assert d['totals']['active_families'] == 14
    counts = sorted(v['sampled'] for v in d['family_counts'].values())
    assert counts == [11] * 8 + [12] * 6


def test_gt_isolation_sample_rejects_gt_read_and_imports_no_scoring(tmp_path: Path):
    bad_src = tmp_path / 'bad_pairs.json'
    bad_src.write_text(json.dumps(_make_pairs_doc(4, 5, gt_read=True)), encoding='utf-8')
    with pytest.raises(SystemExit, match='SOURCE_PAIRS_NOT_INFERENCE_SIDE'):
        P.sample(bad_src, tmp_path / 'out_bad', target_n=10, seed=928)

    # Verify top-level module does not eagerly import scoring modules
    for mod in ('tracker_stage0', 'tracker_n6_eval', 'tracker_n1_eval', 'tracker_n5_cloud_eval', 'e3_scoring'):
        # Check module AST / imports in tracker_propb_lowlat_vlm.py top level
        src_text = (ROOT / 'scripts/evaluation/tracker_propb_lowlat_vlm.py').read_text(encoding='utf-8')
        head = src_text.split('def eval_run(')[0]
        assert f'import {mod}' not in head, f'GT scoring module {mod} imported before eval_run!'


def test_dry_run_and_budget_cap_denial(tmp_path: Path):
    src = tmp_path / 'n5_pairs.json'
    src.write_text(json.dumps(_make_pairs_doc(16, 15)), encoding='utf-8')
    out = tmp_path / 'run'
    ev = tmp_path / 'evidence'
    ev.mkdir()
    P.sample(src, out, target_n=160, seed=928)

    pre = P.dry_run(out, ev, max_out=256, reasoning_effort='minimal', group_cap_usd=5.0)
    assert pre['calls_max'] == 160
    assert pre['within_group_cap'] is True
    assert pre['worst_case']['est_total_usd'] <= 5.0
    assert pre['cumulative']['within_cap'] is True
    assert (out / 'PRECHECK.json').is_file()

    # Over group cap -> openai_guard must abort before making any call
    with pytest.raises(SystemExit, match='DRY_RUN_OVER_CAP'):
        P.openai_guard(out, ev, max_out=256, reasoning_effort='minimal', group_cap_usd=0.01)


def test_openai_reader_enforces_apiguard_and_stops_on_denial(tmp_path: Path):
    src = tmp_path / 'n5_pairs.json'
    src.write_text(json.dumps(_make_pairs_doc(2, 5)), encoding='utf-8')
    out = tmp_path / 'run'
    P.sample(src, out, target_n=5, seed=928)

    # Tiny budget: enough for 1 call, then TOTAL_BUDGET denial
    cfg = ab.GuardConfig(
        enabled=True,
        max_usd_total=0.0020,
        max_usd_per_day=5.0,
        max_calls_per_day=100,
        max_usd_per_call=0.05,
        max_tokens_per_call=4000,
        max_calls_per_min=120,
        prices=N5.prices(),
    )
    guard = ab.ApiGuard(cfg, usage_dir=out / 'ledger')
    post_calls = []

    def fake_post(body: dict) -> dict:
        post_calls.append(body)
        return {
            'model': P.MODEL,
            'choices': [{'finish_reason': 'stop', 'message': {'content': '{"answer":"SAME","confidence":0.85}'}}],
            'usage': {'prompt_tokens': 200, 'completion_tokens': 25, 'completion_tokens_details': {'reasoning_tokens': 0}},
        }

    stop = N5.SendGate()
    reader = P.openai_reader(guard, post=fake_post, max_out=256, reasoning_effort='minimal', stop=stop)
    res = P.ask(out, _FakeCrops(), reader, reader_name='openai', cfg_fp='testcfg', workers=1, stop=stop)
    assert res['stopped'] == 'TOTAL_BUDGET'
    assert 1 <= len(post_calls) < 5
    assert post_calls[0]['messages'][1]['content'][1]['image_url']['detail'] == 'low'
    assert post_calls[0]['reasoning_effort'] == 'minimal'
    ledger_lines = [json.loads(x) for x in (out / 'ledger' / 'usage.jsonl').read_text().splitlines() if x.strip()]
    assert any(r['outcome'] == 'OK' for r in ledger_lines)
    assert any(r['outcome'] == 'DENIED' and r['reason'] == 'TOTAL_BUDGET' for r in ledger_lines)


def test_first_check_aborts_on_low_valid_rate(tmp_path: Path):
    src = tmp_path / 'n5_pairs.json'
    src.write_text(json.dumps(_make_pairs_doc(2, 10)), encoding='utf-8')
    out = tmp_path / 'run'
    P.sample(src, out, target_n=12, seed=928)

    def bad_reader(_jpeg: bytes) -> dict:
        return {
            'model': P.MODEL, 'detail': 'low', 'reasoning_effort': 'minimal', 'max_completion_tokens': 256,
            'finish_reason': 'length', 'status': 'ERROR', 'error': 'FINISH_length',
            'answer': None, 'confidence': None, 'cost_usd': 0.0, 'api_s': 0.5, 'attempts': 1,
        }

    with pytest.raises(SystemExit, match='FIRST_CHECK_LOW_VALID_RATE'):
        P.ask(out, _FakeCrops(), bad_reader, reader_name='openai', cfg_fp='badcfg', workers=1)
    assert (out / 'FIRST_CHECK_FAILED.json').is_file()


def test_offline_mock_mode_and_scaled_cache_source(tmp_path: Path):
    src = tmp_path / 'n5_pairs.json'
    pairs_doc = _make_pairs_doc(4, 5)
    src.write_text(json.dumps(pairs_doc), encoding='utf-8')
    out = tmp_path / 'run'
    P.sample(src, out, target_n=8, seed=928)
    res = P.ask(out, _FakeCrops(), P.mock_reader, reader_name='mock', cfg_fp='mock', workers=2)
    assert res['answers_total'] == 8
    assert res['status'] == {'VALID': 8}

    # Test ScaledPropBCacheSource substitution + scaling
    sampled = json.loads((out / 'pairs.json').read_bytes())['pairs']
    propb_ans = P.load_answers(out / 'answers.jsonl', reader='mock', config_fp='mock', pairs=sampled)

    class _FakeN5Cache:
        sha256 = {'pairs.json': 'a', 'answers.jsonl': 'b', 'apply.json': 'c'}
        entries = {
            (p['case_id'], p['tick'], tuple(sorted(p['members']))): {
                'valid': True, 'lr': 2.0, 'lr_raw': 3.0, 'latencies_s': [8.0, 10.0], 'class': 'SAME_LOW', 'orders': []
            }
            for p in pairs_doc['pairs'] if p['set'] == 'E'
        }

    fake_apply = {
        'lr': {
            'fits_leave_one_family_out': {
                f'F{i:02d}': {'lr': {c: 1.5 for c in N5.LR_CLASSES}} for i in range(4)
            }
        }
    }
    scaled = P.ScaledPropBCacheSource(_FakeN5Cache(), pairs_doc, fake_apply, propb_ans, scale_factor=0.2)
    assert scaled.substituted_pairs == 8
    assert scaled.scaled_pairs == 12
    # Non-sampled pair should have max(8.0, 10.0) * 0.2 = 2.0s
    sampled_ids = {p['pair_id'] for p in sampled}
    other = next(p for p in pairs_doc['pairs'] if p['set'] == 'E' and p['pair_id'] not in sampled_ids)
    ent = scaled.lookup(other['case_id'], other['tick'], tuple(sorted(other['members'])))
    assert ent['latencies_s'] == [2.0]
