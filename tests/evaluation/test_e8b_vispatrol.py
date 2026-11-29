"""E8b visual patrol (#834): ask adapters, reply parsing, option-ID mapping, GT isolation, guard stop, P1 decision. Synthetic only."""
import importlib.util
import itertools
import json
import math
from pathlib import Path

import pytest
from PIL import Image

from amidst.evaluation import e8_vega as V
from amidst.evaluation import e8b_vispatrol as E
from amidst.evaluation import e8b_vispatrol_score as B
from amidst.q1q5 import api_budget as ab

ROOT = Path(__file__).resolve().parents[2]
ORDER = ['CAM_A', 'CAM_B']
CANDS = [{'id': 'P01', 'camera_id': 'CAM_A', 'box': [10.0, 20.0, 30.0, 90.0], 'score': 0.8, 'ground_xy': [1.0, 2.0]},
         {'id': 'P02', 'camera_id': 'CAM_B', 'box': [50.0, 30.0, 70.0, 100.0], 'score': 0.4, 'ground_xy': None}]
START = {'tick': 0, 'camera_id': 'CAM_A', 'box': [10.0, 20.0, 30.0, 90.0], 'ground_xy': [1.0, 0.0]}
ADJ = {'CAM_A': ['CAM_B'], 'CAM_B': ['CAM_A']}
IMG = Image.new('RGB', (1280, 582), (40, 40, 40))
GT_WORDS = ('gt_', 'actor', 'visib', 'depth', 'trajectory', 'colors', 'hsv', 'qualif', 'b1', 'ground_truth')


def request(cands=CANDS):
    return V.build_request(case_id='X', tick=5, cands=cands, cameras=ORDER, adjacency=ADJ, state=V.PatrolState.from_start(START),
                           mosaic_layout={'size': [1280, 582], 'missing_frames': []}, image_sha='0' * 64)


def oai_data(text, finish='stop', pt=1500, ct=20):
    return {'model': 'gpt-6.1-terra', 'choices': [{'finish_reason': finish, 'message': {'content': text}}],
            'usage': {'prompt_tokens': pt, 'completion_tokens': ct}}


def guard(tmp_path, max_usd=2.0):
    return ab.ApiGuard(ab.GuardConfig(enabled=True, max_usd_total=max_usd, max_usd_per_day=max_usd, max_calls_per_day=400,
                                      max_usd_per_call=0.01, max_tokens_per_call=4000, max_calls_per_min=60,
                                      prices={'gpt-6.1-terra': {'input_usd_per_mtok': 1.0, 'output_usd_per_mtok': 5.0}}),
                       usage_dir=tmp_path / 'ledger')


# ------------------------------------------------------------------------------------------------ question wrapping
def test_user_text_is_the_vega_text_with_options_one_per_line_in_order():
    req = request()
    q = req['questions'][V.QUESTION]
    txt = E.user_text(req['questions'])
    assert txt.startswith(q['instructions'])
    lines = txt.split('\nOptions:\n', 1)[1].split('\n')
    assert lines == [f'- {k}: {v}' for k, v in q['criteria'].items()]
    assert [ln.split(':')[0][2:] for ln in lines] == ['P01', 'P02', V.NOT_VISIBLE]
    rev = V.reversed_request(req)
    assert [ln.split(':')[0][2:] for ln in E.user_text(rev['questions']).split('\nOptions:\n')[1].split('\n')] == ['P02', 'P01',
                                                                                                                  V.NOT_VISIBLE]


# ------------------------------------------------------------------------------------------------ reply parsing / status
@pytest.mark.parametrize('text,status,choice', [
    ('{"choice": "P02", "confidence": 0.7}', 'OK', 'P02'),
    ('```json\n{"choice": "P01", "confidence": 0.4}\n```', 'OK', 'P01'),
    ('P02', 'OK', 'P02'),
    ('{"choice": "NOT_VISIBLE", "confidence": 0.9}', 'NOT_VISIBLE', 'NOT_VISIBLE'),
    ('{"choice": "P07", "confidence": 0.9}', 'INVALID_ID', 'P07'),
    ('{"confidence": 0.9}', 'INVALID_ID', None),
    ('I think it is the second person', 'INVALID_ID', None),
    ('', 'INVALID_ID', None),
])
def test_parse_text_through_vega_parse_reply(text, status, choice):
    req = request()
    ans = E.parse_text(text, req['questions'])
    assert ans['abstain'] is False
    parsed = V.parse_reply({'answers': {V.QUESTION: ans}}, req)
    assert parsed['status'] == status and parsed['choice'] == choice


def test_option_id_maps_to_the_same_box_after_apply():
    req = request()
    state = V.PatrolState.from_start(START)
    parsed = V.parse_reply({'answers': {V.QUESTION: E.parse_text('{"choice": "P02"}', req['questions'])}}, req)
    shown = V.apply_reply(state, parsed, req, 5)
    assert shown['camera_id'] == 'CAM_B' and shown['box'] == CANDS[1]['box']


# ------------------------------------------------------------------------------------------------ OAI adapter
def test_openai_ask_ok_records_usage_cost_and_sends_no_gt(tmp_path):
    sent = []

    def post(body):
        sent.append(body)
        return oai_data('{"choice": "P01", "confidence": 0.62}')
    req = request()
    g = guard(tmp_path)
    parsed, _ = V.ask_once(E.openai_ask(g, post=post), req, IMG)
    assert parsed['status'] == 'OK' and parsed['choice'] == 'P01'
    top = parsed['raw']['reply_top']
    assert top['prompt_tokens'] == 1500 and top['finish_reason'] == 'stop' and math.isclose(top['cost_usd'], 0.0016)
    assert parsed['raw']['confidence'] == 0.62
    body = sent[0]
    assert body['model'] == 'gpt-6.1-terra' and body['max_completion_tokens'] == 300
    assert body['response_format'] == {'type': 'json_object'}
    img = body['messages'][1]['content'][1]['image_url']
    assert img['detail'] == 'high' and img['url'].startswith('data:image/jpeg;base64,')
    text = json.dumps({**body, 'messages': [body['messages'][0], {'content': [body['messages'][1]['content'][0]]}]}).lower()
    for w in GT_WORDS:
        assert w not in text.replace('not_visible', ''), w
    from amidst.evaluation.e7_scoring_bridge import _scan_forbidden_gt_fields
    from amidst.live_mode.aopen.arms import reject_forbidden
    reject_forbidden(body, 'body')
    _scan_forbidden_gt_fields(body, 'body')
    rows = [json.loads(x) for x in (tmp_path / 'ledger' / 'usage.jsonl').read_text().splitlines()]
    assert len(rows) == 1 and rows[0]['caller'] == 'e8b_vispatrol' and rows[0]['outcome'] == 'OK'


def test_finish_reason_not_stop_is_error_with_cost_kept(tmp_path):
    parsed, _ = V.ask_once(E.openai_ask(guard(tmp_path), post=lambda b: oai_data('{"choi', finish='length', ct=300)), request(), IMG)
    assert parsed['status'] == 'ERROR'
    assert parsed['raw']['error'] == 'FINISH_length' and parsed['raw']['completion_tokens'] == 300
    assert parsed['raw']['cost_usd'] > 0


def test_http_error_retried_once_then_error(tmp_path):
    calls = []

    def post(body):
        calls.append(1)
        raise RuntimeError('HTTP_500')
    parsed, _ = V.ask_once(E.openai_ask(guard(tmp_path), post=post), request(), IMG)
    assert parsed['status'] == 'ERROR' and 'HTTP_500' in parsed['error'] and len(calls) == 2
    flaky = iter([RuntimeError('HTTP_429'), oai_data('{"choice": "P02"}')])

    def post2(body):
        v = next(flaky)
        if isinstance(v, Exception):
            raise v
        return v
    parsed, _ = V.ask_once(E.openai_ask(guard(tmp_path / 'b'), post=post2), request(), IMG)
    assert parsed['status'] == 'OK' and parsed['raw']['reply_top']['attempts'] == 2


def test_guard_denial_stops_the_run_instead_of_recording_error(tmp_path):
    g = guard(tmp_path, max_usd=0.0001)
    with pytest.raises(E.GuardDenied):
        V.ask_once(E.openai_ask(g, post=lambda b: pytest.fail('no call after denial')), request(), IMG)


def test_estimate_prompt_tokens_counts_the_picture():
    req = request()
    est = E.estimate_prompt_tokens(req['questions'], (1280, 582))
    assert est > 1105 and est < 4000


# ------------------------------------------------------------------------------------------------ QWEN adapter
def test_qwen_ask_uses_raw_with_one_image_and_same_text():
    seen = {}

    def fn():
        pass

    def raw(system, text, images, max_new, accelerated):
        seen.update(system=system, text=text, images=images, max_new=max_new)
        return '{"choice": "NOT_VISIBLE", "confidence": 0.3}'
    fn.raw = raw
    req = request()
    parsed, _ = V.ask_once(E.qwen_ask(fn), req, IMG)
    assert parsed['status'] == 'NOT_VISIBLE'
    assert seen['system'] == E.SYSTEM_PROMPT and seen['text'] == E.user_text(req['questions'])
    assert len(seen['images']) == 1 and seen['images'][0][1] is IMG and seen['max_new'] == 64


def test_qwen_cuda_oom_stops_instead_of_error():
    class OutOfMemoryError(RuntimeError):
        pass

    def fn():
        pass
    fn.raw = lambda *a: (_ for _ in ()).throw(OutOfMemoryError('CUDA out of memory. Tried to allocate 2 GiB'))
    with pytest.raises(E.ReaderOOM):
        V.ask_once(E.qwen_ask(fn), request(), IMG)
    fn.raw = lambda *a: (_ for _ in ()).throw(ValueError('bad'))
    assert V.ask_once(E.qwen_ask(fn), request(), IMG)[0]['status'] == 'ERROR'


def test_run_script_dry_run_needs_no_network(monkeypatch):
    run = _load_run_script()
    assert run.guard_config(2.0).max_usd_total == 2.0 and run.guard_config(2.0).max_calls_per_min >= 60
    assert run.prices()['gpt-6.1-terra'] == {'input_usd_per_mtok': 1.0, 'output_usd_per_mtok': 5.0}


# ------------------------------------------------------------------------------------------------ first-10 check (§6)
def _load_run_script():
    spec = importlib.util.spec_from_file_location('e8b_run', ROOT / 'scripts' / 'evaluation' / 'e8b_vispatrol_run.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_first10_stops_at_eight_failures():
    run = E
    req = request()

    def rec(status):
        return {'request_id': req['request_id'], 'request': req, 'status': status, 'choice': None, 'applied_display': None,
                'n_candidates': 2, 'raw': None}
    with pytest.raises(RuntimeError, match='FIRST_CHECK_TOO_MANY_FAILURES'):
        run.first10_check([rec('INVALID_ID')] * 8 + [rec('NOT_VISIBLE')] * 2)
    assert run.first10_check([rec('INVALID_ID')] * 7 + [rec('NOT_VISIBLE')] * 3)['n'] == 10


# ------------------------------------------------------------------------------------------------ P1 decision (§3, §5)
def test_poisson_binomial_matches_brute_force():
    ps = [0.5, 0.25, 1 / 3, 0.0, 1.0]
    for k in range(7):
        brute = sum(math.prod(p if b else 1 - p for p, b in zip(ps, bits)) for bits in itertools.product((0, 1), repeat=len(ps))
                    if sum(bits) >= k)
        assert math.isclose(B.poisson_binomial_sf(ps, k), brute, abs_tol=1e-12)


def test_holm_pending_and_final():
    h = B.holm({'OAI': 0.01, 'QWEN7B': None})
    assert h['OAI']['reject'] is True and h['OAI']['status'] == 'FINAL' and h['QWEN7B']['status'] == 'PENDING'
    assert B.holm({'OAI': 0.03, 'QWEN7B': None})['OAI']['status'] == 'PROVISIONAL'
    assert B.holm({'OAI': 0.2, 'QWEN7B': None})['OAI']['reject'] is False
    both = B.holm({'OAI': 0.03, 'QWEN7B': 0.02})
    assert both['QWEN7B']['reject'] and both['OAI']['reject']
    neither = B.holm({'OAI': 0.03, 'QWEN7B': 0.04})
    assert neither['OAI']['reject'] is False and neither['QWEN7B']['reject'] is False


def test_p1_and_verdict():
    pt = lambda status, choice, qual, n=2, vis=('CAM_A',): {'status': status, 'choice': choice, 'qualifying_ids': list(qual),
                                                            'n_candidates': n, 'visible_cameras': list(vis)}
    points = [pt('OK', 'P02', ['P02'])] * 70 + [pt('OK', 'P01', ['P02'])] * 40 + [pt('NOT_VISIBLE', 'NOT_VISIBLE', [], vis=())] * 5 + \
             [pt('INVALID_ID', None, ['P01'])] * 4 + [pt('OK', 'P01', ['P01'], n=1)]
    p1 = B.p1_summary(points)
    assert p1['rounds_2plus'] == 119 and p1['hits'] == 75 and p1['always_first_option_hits'] == 4
    assert math.isclose(p1['uniform_expected'], 57.0)
    stop = {'rates': {'first_option_rate': 0.4, 'probe_new_first_rate': 0.2}}
    v = B.verdict(p1, B.holm({'OAI': p1['p_one_tailed'], 'QWEN7B': None})['OAI'], B.position_bound(stop))
    assert v['verdict'] == 'USABLE' and v['final']
    bound = B.position_bound({'rates': {'first_option_rate': 0.95, 'probe_new_first_rate': 0.1}})
    assert B.verdict(p1, {'reject': True, 'status': 'FINAL'}, bound)['verdict'] == 'NOT_USABLE_POSITION_BOUND'
    low = dict(p1, hits=50)
    assert B.verdict(low, {'reject': True, 'status': 'FINAL'}, B.position_bound(stop))['verdict'] == 'ABOVE_CHANCE_ONLY'
    assert B.verdict(low, {'reject': False, 'status': 'FINAL'}, B.position_bound(stop))['verdict'] == 'NOT_USABLE'
