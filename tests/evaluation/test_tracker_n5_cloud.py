"""#873 / #845: N5 cloud pairwise probe on synthetic data (no pack, no GT, no network, no key, no media)."""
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

import tracker_n5_cloud as M  # noqa: E402


# ------------------------------------------------------------------------------------------------ preregistered constants
def test_preregistered_constants():
    assert (M.MODEL, M.MAX_OUT, M.JPEG_QUALITY, M.DETAIL, M.GROUP_CAP_USD) == ('gpt-6.1-terra', 1500, 92, 'high', 30.0)
    assert (M.QUERY_STRIDE, M.MIN_P, M.TOP_K, M.MIN_CROP_H) == (5, 0.02, 3, 20)
    assert (M.CAL_STRIDE, M.CAL_PER_CASE_TYPE, M.CAL_TOTAL, M.SEED) == (25, 12, 600, 845)
    assert (M.PANEL, M.INNER, M.GAP) == ((160, 320), (150, 310), 20)
    assert (M.FIRST_CHECK_N, M.FIRST_CHECK_MAX_BAD, M.LR_CLIP, M.TAU_SHOW) == (20, 8, 20.0, 0.5)
    assert M.USER_TEXT == 'LEFT = crop 1, RIGHT = crop 2.'
    assert 'CANNOT_TELL' in M.SYSTEM_PROMPT and 'Identity is UNCONFIRMED' in M.SYSTEM_PROMPT


# ------------------------------------------------------------------------------------------------ parsing and p_same
@pytest.mark.parametrize('text,want', [
    ('{"answer": "SAME", "confidence": 0.8}', ('VALID', 'SAME', 0.8)),
    ('```json\n{"answer": "DIFFERENT", "confidence": 1}\n```', ('VALID', 'DIFFERENT', 1.0)),
    ('{"answer": "CANNOT_TELL", "confidence": 0.5}', ('VALID', 'CANNOT_TELL', 0.5)),
    ('{"answer": "SAME", "confidence": 1.7}', ('VALID', 'SAME', None)),
    ('{"answer": "SAME", "confidence": true}', ('VALID', 'SAME', None)),
    ('{"answer": "same"}', ('INVALID', None, None)),
    ('SAME', ('INVALID', None, None)),
    (None, ('INVALID', None, None)),
])
def test_parse_text(text, want):
    r = M.parse_text(text)
    assert (r['status'], r['answer'], r['confidence']) == want


def test_p_same_mapping():
    assert M.p_same_of('SAME', 0.9) == 0.9 and M.p_same_of('SAME', 0.2) == 0.5 and M.p_same_of('SAME', None) == 0.75
    assert M.p_same_of('DIFFERENT', 0.9) == pytest.approx(0.1) and M.p_same_of('DIFFERENT', None) == 0.25
    assert M.p_same_of('CANNOT_TELL', 0.99) == 0.5


def test_pair_p_same_averages_valid_orders_only():
    ans = {('x', 0): {'status': 'VALID', 'p_same': 0.9}, ('x', 1): {'status': 'VALID', 'p_same': 0.5},
           ('y', 0): {'status': 'ERROR', 'p_same': None}, ('y', 1): {'status': 'VALID', 'p_same': 0.2}}
    assert M.pair_p_same(ans, 'x') == pytest.approx(0.7) and M.pair_p_same(ans, 'y') == 0.2 and M.pair_p_same(ans, 'z') is None


# ------------------------------------------------------------------------------------------------ likelihood ratios
def test_lr_classes_edges():
    assert [M.lr_class(p) for p in (0.0, 0.2, 0.21, 0.45, 0.5, 0.55, 0.56, 0.8, 1.0)] == \
        ['DIFF_HIGH', 'DIFF_HIGH', 'DIFF_LOW', 'CT', 'CT', 'CT', 'SAME_LOW', 'SAME_HIGH', 'SAME_HIGH']


def test_fit_lr_smoothing_and_clip():
    pairs = [{'pair_id': f's{i}', 'same': True} for i in range(10)] + [{'pair_id': f'd{i}', 'same': False} for i in range(10)]
    ans = {(f's{i}', 0): {'status': 'VALID', 'p_same': 0.95} for i in range(10)}
    ans.update({(f'd{i}', 0): {'status': 'VALID', 'p_same': 0.05} for i in range(10)})
    fit = M.fit_lr(pairs, ans)
    assert fit['n_same'] == fit['n_diff'] == 10
    assert fit['lr']['SAME_HIGH'] == M.LR_CLIP and fit['lr']['DIFF_HIGH'] == 1 / M.LR_CLIP
    assert fit['lr']['CT'] == pytest.approx(1.0)
    assert M.raw_lr(0.5) == 1.0 and M.raw_lr(1.0) == M.LR_CLIP and M.raw_lr(0.0) == 1 / M.LR_CLIP


def test_leave_one_family_out():
    pairs = [{'pair_id': 'k1', 'set': 'K', 'same': True, 'family': 'F1'}, {'pair_id': 'k2', 'set': 'K', 'same': False, 'family': 'F2'},
             {'pair_id': 'e1', 'set': 'E', 'family': 'F1', 'case_id': 'C', 'tick': 5, 'members': ['CAM_A:D1']}]
    ans = {('k1', 0): {'status': 'VALID', 'p_same': 0.9}, ('k2', 0): {'status': 'VALID', 'p_same': 0.9},
           ('e1', 0): {'status': 'VALID', 'p_same': 0.9}}
    t = M.lr_tables(pairs, ans)
    assert t['fits']['F1']['n_same'] == 0 and t['fits']['F1']['n_diff'] == 1      # F1's own pair is left out
    assert t['pairs']['e1']['class'] == 'SAME_HIGH' and t['pairs']['e1']['lr'] < 1


# ------------------------------------------------------------------------------------------------ display override (§4)
def _tick(t, boxes):
    cands = [{'camera_id': cam, 'detection_id': did, 'ground_xy': list(xy), 'score': 0.9, 'colors': ['red'], 'box': box}
             for cam, did, xy, box in boxes]
    dets = {}
    for cam, did, _, box in boxes:
        dets.setdefault(cam, []).append({'bbox': box, 'color': 'red'})
    return {'tick': t, 'cands': cands, 'dets': dets}


def _case():
    ticks = {t: _tick(t, [('CAM_A', 'D1', (0.0, 0.0), [10, 10, 20, 50]), ('CAM_A', 'D2', (5.0, 0.0), [40, 10, 50, 60])]) for t in (4, 5)}
    rows = [{'tick': t, 'decision_source': 'N1_JOINT', 'events': [], 'ranking': [],
             'tracking': {'state': 'TRACKING', 'active_cam': 'CAM_A', 'est_xy': [0, 0], 'lost_ticks': 1, 'box': None}} for t in (4, 5)]
    target = {'q': 1.0, 'mu': [0.0, 0.0], 'var': [1, 1], 'p_miss': 0.3,
              'assign': [{'members': ['CAM_A:D1'], 'p': 0.4}, {'members': ['CAM_A:D2'], 'p': 0.3}]}
    beliefs = [{'tick': t, 'target': target} for t in (4, 5)]
    return rows, beliefs, ticks


def test_override_shows_when_lr_lifts_posterior_and_leaves_other_ticks():
    rows, beliefs, ticks = _case()
    out, log = M.override_case(rows, beliefs, ticks, {(5, ('CAM_A:D2',)): 20.0})
    assert out[0] is rows[0]                                          # tick 4 is not a 1 Hz tick
    tr = out[1]['tracking']
    assert tr['box'] == [40, 10, 50, 60] and tr['lost_ticks'] == 0 and tr['active_cam'] == 'CAM_A'
    assert log == [{'tick': 5, 'n1_shown': False, 'shown': True, 'changed': True, 'best_post': round(6 / 6.7, 6)}]


def test_override_without_answers_keeps_n1_and_can_hide():
    rows, beliefs, ticks = _case()
    out, log = M.override_case(rows, beliefs, ticks, {})
    assert out[1]['tracking'] == rows[1]['tracking'] and not log[0]['changed']
    rows[1]['tracking'] = {'state': 'TRACKING', 'active_cam': 'CAM_A', 'est_xy': [0, 0], 'lost_ticks': 0, 'box': [10, 10, 20, 50]}
    beliefs[1]['target']['assign'][0]['p'] = 0.6
    beliefs[1]['target']['assign'][1]['p'] = 0.05
    beliefs[1]['target']['p_miss'] = 0.35          # D1 0.6 x 1/20 = 0.03, D2 0.05, miss 0.35 -> best 0.05 / 0.43 < 0.5
    out, log = M.override_case(rows, beliefs, ticks, {(5, ('CAM_A:D1',)): 1 / 20})
    assert out[1]['tracking']['box'] is None and out[1]['tracking']['lost_ticks'] == 1 and log[0]['changed']


def test_override_keeps_the_proxys_own_last_shown_camera():
    """Review #878 high 3: keep the camera the proxy itself last showed, not the previous raw N1 row's ``active_cam``."""
    two = [('CAM_A', 'D1', (0.0, 0.0), [10, 10, 30, 90]), ('CAM_B', 'D1', (0.1, 0.0), [10, 10, 20, 40])]
    ticks = {t: _tick(t, two) for t in (3, 4, 5)}
    shown_b = {'state': 'TRACKING', 'active_cam': 'CAM_B', 'est_xy': [0, 0], 'lost_ticks': 0, 'box': [10, 10, 20, 40]}
    hidden_a = {'state': 'TRACKING', 'active_cam': 'CAM_A', 'est_xy': [0, 0], 'lost_ticks': 1, 'box': None}
    rows = [{'tick': t, 'decision_source': 'N1_JOINT', 'events': [], 'ranking': [], 'tracking': tr}
            for t, tr in ((3, shown_b), (4, hidden_a), (5, hidden_a))]
    target = {'q': 1.0, 'mu': [0.0, 0.0], 'var': [1, 1], 'p_miss': 0.3, 'assign': [{'members': ['CAM_A:D1', 'CAM_B:D1'], 'p': 0.6}]}
    beliefs = [{'tick': t, 'target': target} for t in (3, 4, 5)]
    out, log = M.override_case(rows, beliefs, ticks, {(5, ('CAM_A:D1', 'CAM_B:D1')): 20.0})
    assert log[0]['shown'] and out[2]['tracking']['active_cam'] == 'CAM_B' and out[2]['tracking']['box'] == [10, 10, 20, 40]


def test_lr_class_float_noise_stays_in_ct():
    """Review #878 6: two DIFFERENT 0.55 answers average to 1 - 0.55 = 0.44999999999999996, which is CT (>= 0.45)."""
    ans = {('e', o): {'status': 'VALID', 'p_same': M.p_same_of('DIFFERENT', 0.55)} for o in (0, 1)}
    assert M.pair_p_same(ans, 'e') < 0.45 and M.lr_class(M.pair_p_same(ans, 'e')) == 'CT'


# ------------------------------------------------------------------------------------------------ picture and reader
def test_compose_size_and_estimate():
    img = M.compose(np.zeros((40, 12, 3), np.uint8), np.full((90, 30, 3), 255, np.uint8))
    assert img.size == (340, 320)
    assert M.estimate_prompt_tokens() == (len(M.SYSTEM_PROMPT) + len(M.USER_TEXT)) // 3 + 255 + 20


def test_openai_reader_charges_through_guard_and_parses(tmp_path):
    from amidst.q1q5 import api_budget as ab
    guard = ab.ApiGuard(M.guard_config(), usage_dir=tmp_path)
    reply = {'model': 'gpt-6.1-terra', 'usage': {'prompt_tokens': 480, 'completion_tokens': 40},
             'choices': [{'finish_reason': 'stop', 'message': {'content': '{"answer": "SAME", "confidence": 0.7}'}}]}
    sent = []
    r = M.openai_reader(guard, post=lambda body: sent.append(body) or reply)(b'\xff\xd8jpeg')
    assert r['status'] == 'VALID' and r['answer'] == 'SAME' and r['cost_usd'] == pytest.approx(480e-6 + 40 * 5e-6)
    assert sent[0]['messages'][0]['content'] == M.SYSTEM_PROMPT and sent[0]['model'] == M.MODEL
    rows = [json.loads(x) for x in (tmp_path / ab.LEDGER_NAME).read_text().splitlines()]
    assert len(rows) == 1 and rows[0]['caller'] == M.CALLER and rows[0]['outcome'] == 'OK'


def test_openai_reader_stops_on_guard_denial(tmp_path):
    from amidst.q1q5 import api_budget as ab
    guard = ab.ApiGuard(M.guard_config(max_usd=0.0001), usage_dir=tmp_path)
    with pytest.raises(M.GuardDenied):
        M.openai_reader(guard, post=lambda body: {})(b'x')


def test_finish_reason_length_is_error(tmp_path):
    from amidst.q1q5 import api_budget as ab
    guard = ab.ApiGuard(M.guard_config(), usage_dir=tmp_path)
    reply = {'usage': {'prompt_tokens': 480, 'completion_tokens': 1500}, 'choices': [{'finish_reason': 'length', 'message': {'content': ''}}]}
    assert M.openai_reader(guard, post=lambda body: reply)(b'x')['status'] == 'ERROR'


# ------------------------------------------------------------------------------------------------ isolation
def test_inference_side_imports_no_scoring_or_ground_truth():
    tree = ast.parse((ROOT / 'scripts' / 'evaluation' / 'tracker_n5_cloud.py').read_text())
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    imported |= {f'{n.module}.{a.name}' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    banned = ('tracker_stage0', 'tracker_n6_eval', 'tracker_n1_eval', 'tracker_n5_cloud_eval', 'e3_f4', 'e3_scoring', 'e6_verdict',
              'e8_score', 'e8_handoff', 'scoring_bridge')
    assert not [m for m in imported if any(b in m for b in banned)]
    strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    docstrings = {ast.get_docstring(n, clean=False) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))}
    assert not [s for s in strings if s not in docstrings and ('gt-boxes' in s or 'a-log' in s or 'gt-rebuilt' in s
                                                                or 'ground_truth' in s.lower())]


def test_request_carries_only_the_picture_and_fixed_text():
    body = M.oai_body('data:image/jpeg;base64,AAAA')
    user = body['messages'][1]['content']
    assert [c['type'] for c in user] == ['text', 'image_url'] and user[0]['text'] == M.USER_TEXT
    assert set(body) == {'model', 'max_completion_tokens', 'response_format', 'messages'}


def test_nothing_under_src_or_the_demo_imports_the_probe():
    hits = [p for p in (ROOT / 'src').rglob('*.py') if 'tracker_n5' in p.read_text()]
    hits += [p for p in (ROOT / 'frontend').rglob('*') if p.is_file() and p.suffix in ('.py', '.mjs', '.js') and 'tracker_n5' in p.read_text()]
    assert hits == []


# ------------------------------------------------------------------------------------------------ review #878 fixes
def test_reader_sends_nothing_once_stopped_not_even_a_retry(tmp_path):
    """High 1: a stop set while a request is failing means the retry is not sent."""
    import threading
    from amidst.q1q5 import api_budget as ab
    guard = ab.ApiGuard(M.guard_config(), usage_dir=tmp_path)
    stop, sent = threading.Event(), []

    def post(body):
        sent.append(1)
        stop.set()
        raise OSError('boom')
    with pytest.raises(M.Stopped):
        M.openai_reader(guard, post=post, stop=stop)(b'x')
    assert len(sent) == 1
    with pytest.raises(M.Stopped):
        M.openai_reader(guard, post=post, stop=stop)(b'x')
    assert len(sent) == 1


class _Crops:
    def crop(self, case_id, box):
        return np.zeros((30, 10, 3), np.uint8), 'f' * 64


def _pairs_file(tmp_path, n=3):
    pairs = [{'pair_id': f'K{i}', 'set': 'K', 'case_id': 'C', 'family': 'F', 'a': {'i': i}, 'b': {'j': i}, 'same': True}
             for i in range(n)]
    (tmp_path / 'pairs.json').write_text(json.dumps({'pairs': pairs}))
    return pairs


def test_ask_sends_nothing_after_stop(tmp_path):
    import threading
    _pairs_file(tmp_path)
    calls, stop = [], threading.Event()
    stop.set()
    res = M.ask(tmp_path, _Crops(), lambda pic: calls.append(1), reader_name='mock', stop=stop)
    assert calls == [] and res['asked_now'] == 0


def test_cache_counts_only_same_reader_and_same_pair(tmp_path):
    """Medium 7: mock answers do not count for an OpenAI run; a changed pair is asked again."""
    pairs = _pairs_file(tmp_path, n=2)
    M.ask(tmp_path, _Crops(), M.mock_reader, reader_name='mock')
    assert len(M.load_answers(tmp_path / 'answers.jsonl', reader='mock', pairs=pairs)) == 4
    assert M.load_answers(tmp_path / 'answers.jsonl', reader='openai', pairs=pairs) == {}
    pairs[0]['b'] = {'j': 99}
    assert len(M.load_answers(tmp_path / 'answers.jsonl', reader='mock', pairs=pairs)) == 2


def test_runtime_cap_is_min_of_group_and_remaining_cumulative():
    """High 2: the guard's total for the run = min(30, 90 - cumulative before the run)."""
    assert M.runtime_cap(48.71) == M.GROUP_CAP_USD
    assert M.runtime_cap(61.30) == pytest.approx(28.70)
    assert M.runtime_cap(95.0) == 0.0


def test_usability_counts_every_charged_attempt():
    import tracker_n5_cloud_eval as EV
    pairs = [{'pair_id': 'K0', 'set': 'K'}]
    ans = {('K0', o): {'pair_id': 'K0', 'status': 'VALID', 'answer': 'SAME', 'api_s': 1.0, 'attempts': 1} for o in (0, 1)}
    ledger = [{'outcome': 'OK', 'est_cost_usd': 0.001}] * 3 + [{'outcome': 'DENIED', 'est_cost_usd': None}]
    a = EV.usability(pairs, ans, ledger)
    assert a['attempts_charged'] == 3 and a['denied'] == 1 and a['usable_rate'] == round(2 / 3, 4)
    assert a['ledger_cost_usd'] == pytest.approx(0.003)
