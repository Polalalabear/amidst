"""E8 Vega visual patrol, inference side (#811): synthetic fixtures only, mock Vega, no GPU, no GT."""
import json
import re
from pathlib import Path

import pytest
from PIL import Image

from amidst.evaluation import e8_vega as V

ROOT = Path(__file__).resolve().parents[2]
ORDER = ['CAM_A', 'CAM_B', 'CAM_ENTRY']
DETS = {'CAM_A': [{'bbox': [10, 20, 30, 90], 'score': 0.8, 'colors': ['red'], 'qualified': True, 'hsv': [0, 1, 1]},
                  {'bbox': [100, 20, 120, 90], 'score': 0.1, 'colors': ['blue']}],          # below 0.15: dropped
        'CAM_B': [{'bbox': [50, 30, 70, 100], 'score': 0.4, 'colors': []}],
        'CAM_ENTRY': [{'bbox': [5, 5, 25, 60], 'score': 0.07, 'colors': ['red']}]}       # CAM_ENTRY threshold 0.05: kept
START = {'tick': 0, 'camera_id': 'CAM_A', 'box': [10.0, 20.0, 30.0, 90.0], 'ground_xy': [1.0, 0.0]}
ADJ = {'CAM_A': ['CAM_B'], 'CAM_B': ['CAM_A'], 'CAM_ENTRY': []}


def ground(cam, u, v, w, h):
    return None if cam == 'CAM_ENTRY' else [u / 10.0, v / 10.0]


def cands():
    return V.candidates_from_detections(DETS, ORDER, ground)


def request(state=None, cs=None):
    cs = cands() if cs is None else cs
    return V.build_request(case_id='X', tick=5, cands=cs, cameras=ORDER, adjacency=ADJ, state=state or V.PatrolState.from_start(START),
                           mosaic_layout={'size': [1280, 582], 'missing_frames': []}, image_sha='0' * 64)


def reply(choice, abstain=False):
    return {'answers': {V.QUESTION: {'choice': choice, 'abstain': abstain, 'probabilities': {choice: 0.9}}}}


# ------------------------------------------------------------------------------------------------ input construction
def test_candidates_drop_hsv_and_get_round_ids():
    cs = cands()
    assert [c['id'] for c in cs] == ['P01', 'P02', 'P03']
    assert [c['camera_id'] for c in cs] == ['CAM_A', 'CAM_B', 'CAM_ENTRY']
    for c in cs:
        assert set(c) == set(V.CANDIDATE_KEYS)
    assert cs[0]['ground_xy'] == [2.0, 9.0] and cs[2]['ground_xy'] is None


def test_request_has_no_hsv_rule_or_gt_fields():
    req = request()
    text = json.dumps(req)
    for word in ('colors', 'hsv', 'qualified', 'red', 'blue', 'ranking', 'recommend', 'merge', 'B1', 'gt_'):
        assert word not in text, word
    assert req['identity'] == 'UNCONFIRMED'
    for bad in ({'colors': ['red']}, {'ranking': ['CAM_A']}, {'members': []}, {'gt_boxes': {}}, {'visibility': 1},
                {'b1_state': 'TRACKING'}, {'hint': 'x'}):
        with pytest.raises(ValueError):
            V.assert_clean_input({**req, **bad})
    with pytest.raises(ValueError):
        V.assert_clean_input({'candidates': [{**cands()[0], 'colour': 'red'}]})


def test_options_are_round_ids_plus_not_visible():
    req = request()
    assert list(req['questions'][V.QUESTION]['criteria']) == ['P01', 'P02', 'P03', V.NOT_VISIBLE]
    dup = cands()
    dup[1]['id'] = 'P01'
    with pytest.raises(ValueError):
        request(cs=dup)
    with pytest.raises(ValueError):
        request(cs=[{**cands()[0], 'colors': ['red']}])


def test_history_uses_own_last_decision_without_old_ids():
    st = V.PatrolState.from_start(START)
    req = request(st)
    assert 'the start box on CAM_A at t=0.0 s' in req['questions'][V.QUESTION]['instructions']
    V.apply_reply(st, V.parse_reply(reply('P02'), req), req, 5)
    nxt = V.build_request(case_id='X', tick=10, cands=cands(), cameras=ORDER, adjacency=ADJ, state=st,
                          mosaic_layout={'size': [1, 1], 'missing_frames': []}, image_sha='0' * 64)
    ins = nxt['questions'][V.QUESTION]['instructions']
    assert 'your earlier choice on CAM_B at t=1.0 s' in ins and 'Cameras next to CAM_B: CAM_A.' in ins
    assert 'P02' not in ins and '[50.0' not in ins                    # no old ID, no pixel box (r2)
    assert nxt['history']['camera_id'] == 'CAM_B' and nxt['last_status'] == 'OK'


LONG_CAMS = ['CAM_BRANCH', 'CAM_ENTRY', 'CAM_EXT_CAR', 'CAM_EXT_CLEAR', 'CAM_R101_IN', 'CAM_W1', 'CAM_W2', 'CAM_WIDE']


def test_r2_question_first_and_within_vegaml_token_limits():
    """r1 overflowed vegaml's silent 256-token instruction cut in every round (question at the end). r2: question first, the
    worst case of the frozen pack (18 candidates, longest camera names, 3-digit ticks) stays under the conservative budget."""
    cs = [{'id': f'P{i + 1:02d}', 'camera_id': LONG_CAMS[i % 8], 'box': [100.5, 60.25, 140.75, 170.5], 'score': 0.9876,
           'ground_xy': [-12.345, 6.789]} for i in range(40)]
    adj = {c: [d for d in LONG_CAMS if d != c] for c in LONG_CAMS}
    st = V.PatrolState.from_start({**START, 'camera_id': 'CAM_R101_IN'})
    st.last_status, st.last_status_tick = 'EXPIRED', 1495
    req = V.build_request(case_id='X', tick=1500, cands=cs, cameras=LONG_CAMS, adjacency=adj, state=st,
                          mosaic_layout={'size': [1, 1], 'missing_frames': []}, image_sha='0' * 64)
    q = req['questions'][V.QUESTION]
    assert q['instructions'].startswith('Question: which candidate box shows the target')
    assert V.estimate_tokens(q['instructions']) <= V.INS_TOKEN_BUDGET < V.INS_MAX_TOKENS
    assert max(V.estimate_tokens(v) for v in q['criteria'].values()) <= V.OPT_TOKEN_BUDGET < V.OPT_MAX_TOKENS
    assert q['criteria']['P05'] == 'person P05 on CAM_R101_IN, detector score 0.99'
    assert req['option_order'] == list(q['criteria']) and req['option_order'][-1] == V.NOT_VISIBLE
    assert '100.5' not in q['instructions'] and '-12.3' not in q['instructions']
    # the estimate never undercounts digits: every digit is one token
    assert V.estimate_tokens('t=1500.0') == 8 and V.estimate_tokens('initialisation') == 3


def test_request_too_long_is_refused(monkeypatch):
    monkeypatch.setattr(V, 'INS_TOKEN_BUDGET', 20)
    with pytest.raises(ValueError, match='INSTRUCTIONS_TOO_LONG'):
        request()


def test_reversed_request_and_order_probe():
    req = request()
    rev = V.reversed_request(req)
    assert rev['option_order'] == ['P03', 'P02', 'P01', V.NOT_VISIBLE] and list(rev['questions'][V.QUESTION]['criteria']) == rev['option_order']
    assert rev['questions'][V.QUESTION]['instructions'] == req['questions'][V.QUESTION]['instructions']
    assert req['option_order'][0] == 'P01'                                          # original untouched
    first = lambda i, q: reply(next(iter(q[V.QUESTION]['criteria'])))               # a position-bound reader
    p = V.order_probe(first, req, None, V.parse_reply(first(None, req['questions']), req))
    assert p['choice'] == 'P03' and p['same_choice'] is False
    assert V.order_probe(first, request(cs=cands()[:1]), None, {'choice': 'P01'}) is None


def test_quality_replay_order_probe_is_not_applied():
    case, rounds = synthetic_case()
    first = lambda i, q: reply(next(iter(q[V.QUESTION]['criteria'])))
    a = V.quality_replay(case, rounds, first, load_frame, None, order_probe=True)
    b = V.quality_replay(case, rounds, first, load_frame, None)
    assert a['rows'] == b['rows'] and a['counts'] == b['counts']
    s = V.order_probe_summary(a['records'])
    assert s['rounds_2plus'] == 4 and s['chose_first_option'] == 4 and s['probes'] == 4
    assert s['probe_same_choice'] == 0 and s['probe_chose_new_first_option'] == 4


def test_mosaic_hash_and_drive_copy_are_outside_timing():
    case, rounds = synthetic_case()
    t = iter(range(10 ** 6))
    saved = []

    def slow_save(rid, img):
        for _ in range(1000):
            next(t)                                    # 1000 clock ticks spent saving must not show in any segment
        saved.append(rid)
    res = V.quality_replay(case, rounds, lambda i, q: reply('P01'), load_frame, None, save_mosaic=slow_save,
                           clock=lambda: float(next(t)))
    for r in res['records']:
        ts = r['timestamps']
        assert ts['mosaic_s'] < 50 and ts['build_s'] < 50 and len(r['request']['mosaic']['sha256']) == 64
    assert len(saved) == 4


# ------------------------------------------------------------------------------------------------ reply, ID mapping, timeliness
def test_parse_reply_keeps_the_whole_vegaml_reply():
    req = request()
    out = {'answers': {V.QUESTION: {'choice': 'P02', 'probs': {'P01': 0.2, 'P02': 0.7}, 'confidence': 0.7, 'abstain': False,
                                    'unbound': True, 'prediction_set': ['P02'], 'settle_steps': 12, 'energy': -1.5,
                                    'new_field': 1}},
           'n_tokens': 240, 'latency_ms': 351.2, 'mode': 'image', 'views': 1, 'reader_tokens': {'instructions': 150, 'option_max': 12}}
    raw = V.parse_reply(out, req)['raw']
    assert raw['probs'] == {'P01': 0.2, 'P02': 0.7} and raw['confidence'] == 0.7 and raw['new_field'] == 1
    assert raw['reply_top'] == {'n_tokens': 240, 'latency_ms': 351.2, 'mode': 'image', 'views': 1,
                                'reader_tokens': {'instructions': 150, 'option_max': 12}}
    mock = V.parse_reply(V.mock_vega(None, req['questions']), req)['raw']
    assert 'probs' in mock and 'confidence' in mock and 'n_tokens' in mock['reply_top']


def test_vega_ask_counts_reader_tokens_and_first_check_stops_on_truncation():
    class M:
        def decide_image(self, image, questions):
            return reply('P01')
    req = request()
    out = V.vega_ask(M(), count_tokens=lambda s: len(s.split()))(None, req['questions'])
    assert out['reader_tokens']['instructions'] == len(req['questions'][V.QUESTION]['instructions'].split())
    assert 'reader_tokens' not in V.vega_ask(M())(None, req['questions'])
    case, rounds = synthetic_case()
    ok = V.quality_replay(case, rounds, V.vega_ask(M(), count_tokens=lambda s: 10), load_frame, None)
    fc = V.first_check(ok['records'], 4)
    assert fc['reader_tokens'][0] == {'instructions': 10, 'option_max': 10} and len(fc['estimated_instruction_tokens']) == 4
    assert V.first_check(V.quality_replay(case, rounds, V.vega_ask(M()), load_frame, None)['records'], 4)['reader_tokens'] == 'UNKNOWN'
    long = V.quality_replay(case, rounds, V.vega_ask(M(), count_tokens=lambda s: 300), load_frame, None)
    with pytest.raises(RuntimeError, match='TRUNCATED'):
        V.first_check(long['records'], 4)


def test_reader_token_counter_uses_model_tokenizer():
    class Tok:
        def encode(self, text, add_special_tokens=True):
            return text.split()
    class M:
        tokenizer = Tok()
    assert V.reader_token_counter(M())('a b c') == 3



def test_parse_reply_statuses():
    req = request()
    assert V.parse_reply(reply('P03'), req)['status'] == 'OK'
    assert V.parse_reply(reply(V.NOT_VISIBLE), req)['status'] == 'NOT_VISIBLE'
    assert V.parse_reply(reply('P02', abstain=True), req)['status'] == 'ABSTAIN'
    assert V.parse_reply(reply('P09'), req)['status'] == 'INVALID_ID'
    assert V.parse_reply({'nope': 1}, req)['status'] == 'ERROR'


def test_id_maps_to_camera_and_raw_box_and_failures_hold():
    st = V.PatrolState.from_start(START)
    req = request(st)
    shown = V.apply_reply(st, V.parse_reply(reply('P02'), req), req, 5)
    assert shown['camera_id'] == 'CAM_B' and shown['box'] == [50.0, 30.0, 70.0, 100.0] and shown['request_id'] == req['request_id']
    for bad in (reply('P09'), reply('P01', abstain=True), {'x': 1}):
        assert V.apply_reply(st, V.parse_reply(bad, req), req, 10)['camera_id'] == 'CAM_B'
    assert V.apply_reply(st, V.parse_reply(reply('P01'), req), req, 15, expired=True)['camera_id'] == 'CAM_B'
    assert st.counts['EXPIRED'] == 1 and st.last_status == 'EXPIRED' and st.last_box['camera_id'] == 'CAM_B'
    assert V.apply_reply(st, V.parse_reply(reply(V.NOT_VISIBLE), req), req, 20) is None
    row = V.blog_row(20, st.display)
    assert row['tracking']['state'] == 'LOST' and row['tracking']['active_cam'] is None


def test_ask_once_records_errors_and_timestamps():
    req = request()

    def boom(image, q):
        raise RuntimeError('cuda')
    parsed, ts = V.ask_once(boom, req, None)
    assert parsed['status'] == 'ERROR' and 'cuda' in parsed['error']
    for k in ('request_mono', 'request_epoch', 'reply_mono', 'validate_mono', 'vega_s'):
        assert k in ts
    clock = iter([0.0, 100.0, 100.0])
    parsed, _ = V.ask_once(lambda i, q: reply('P01'), req, None, clock=lambda: next(clock), timeout_s=60)
    assert parsed['status'] == 'ERROR' and 'WALL_TIMEOUT' in parsed['error']


def test_period_from_p95_rounds_up_on_02_grid():
    assert [V.period_from_p95(x) for x in (0.05, 0.2, 0.21, 0.4, 0.41, 0.999, 1.0, 1.01)] == [0.2, 0.2, 0.4, 0.4, 0.6, 1.0, 1.0, 1.2]
    with pytest.raises(ValueError):
        V.period_from_p95(float('nan'))


def test_scheduler_one_in_flight_keeps_newest_and_expires():
    ev = V.schedule(30, 5, lambda f, i: 7)
    assert [(e['kind'], e['tick']) for e in ev] == [('ISSUE', 5), ('APPLY', 12), ('ISSUE', 12), ('APPLY', 19), ('ISSUE', 19),
                                                    ('SKIP', 20), ('APPLY', 26), ('ISSUE', 26), ('UNAPPLIED', 30)]
    assert next(e for e in ev if e['kind'] == 'ISSUE' and e['tick'] == 26)['frame_tick'] == 25      # newest kept frame
    assert all(e['issue_tick'] >= e['frame_tick'] for e in ev if e['kind'] == 'ISSUE')
    # a reply landing on a trigger tick: the trigger's own frame is sent, the older kept one is SKIPped (review #812 item 3)
    co = V.schedule(16, 3, lambda f, i: 6)
    issues = [e['frame_tick'] for e in co if e['kind'] == 'ISSUE']
    assert issues == [3, 9, 15] and [e['tick'] for e in co if e['kind'] == 'SKIP'] == [6, 12]
    assert all(e['frame_tick'] == e['issue_tick'] for e in co if e['kind'] == 'ISSUE')
    late = V.schedule(20, 5, lambda f, i: 11)
    assert next(e for e in late if e['kind'] == 'APPLY')['expired'] is True                            # 11 ticks > 2 periods
    assert next(e for e in V.schedule(20, 5, lambda f, i: 10) if e['kind'] == 'APPLY')['expired'] is False


# ------------------------------------------------------------------------------------------------ mosaic
def test_mosaic_size_and_layout():
    assert V.mosaic_size(8, 0) == (1280, 582) and V.mosaic_size(8, 16) == (1280, 582) and V.mosaic_size(8, 17) == (1280, 670)
    assert V.mosaic_size(8, 40) == (1280, 360 + 3 * 150 + 10)
    frames = {'CAM_A': Image.new('RGB', (320, 180)), 'CAM_B': None, 'CAM_ENTRY': Image.new('RGB', (320, 180))}
    img, lay = V.build_mosaic(Image.new('RGB', (12, 30), (200, 0, 0)), frames, cands(), ORDER)
    assert img.size == tuple(lay['size']) == V.mosaic_size(3, 3) == (1280, 402)
    assert lay['missing_frames'] == ['CAM_B'] and set(lay['crops']) == {'P01', 'P02', 'P03'} and lay['ref'] is not None
    assert img.width * img.height < 1_100_000         # Vega rescales to ~1 MP: the mosaic stays below that


# ------------------------------------------------------------------------------------------------ replays
def synthetic_case(n_ticks=21):
    rounds = []
    for t in range(n_ticks):
        d = {'CAM_A': [{'bbox': [10 + t, 20, 30 + t, 90], 'score': 0.8}], 'CAM_B': [{'bbox': [50, 30, 70, 100], 'score': 0.5}]}
        rounds.append({'tick': t, 'cands': V.candidates_from_detections(d, ORDER, ground),
                       'frames': {'CAM_A': 'a.png', 'CAM_B': 'b.png', 'CAM_ENTRY': None}})
    case = {'case_id': 'SYN', 'cameras': ORDER, 'adjacency': ADJ, 'start': START}
    return case, rounds


def load_frame(rel):
    return Image.new('RGB', (320, 180), (90, 90, 90))


def test_quality_replay_1hz_and_diag_not_written_back():
    case, rounds = synthetic_case()
    a = V.quality_replay(case, rounds, V.mock_vega, load_frame, None, diag_tick=13)
    b = V.quality_replay(case, rounds, V.mock_vega, load_frame, None)
    assert [r['tick'] for r in a['rows']] == [0, 5, 10, 15, 20]
    assert [r['tick'] for r in a['records']] == [5, 10, 15, 20]
    assert a['rows'] == b['rows']                                   # the diagnostic changes nothing
    assert a['diag']['purpose'] == 'diag' and a['diag']['history_from_tick'] == 10 and a['diag']['applied_display'] is None
    for r in a['records']:
        assert r['identity'] == 'UNCONFIRMED' and r['latency_mode'] == 'ZERO_LATENCY_1HZ'
        assert set(r['timestamps']) >= {'request_mono', 'reply_mono', 'apply_mono', 'request_epoch'}
    assert sum(a['counts'][s] for s in V.STATUSES) == 4


def test_period_replay_holds_display_and_counts_calls():
    case, rounds = synthetic_case(31)
    res = V.period_replay(case, rounds, lambda i, q: reply('P01'), load_frame, None, period_s=0.6, detector_side_s=0.1)
    assert res['period_ticks'] == 3 and len(res['rows']) == 31
    applied = [r['apply_tick'] for r in res['records']]
    assert applied and all(r['age_s'] >= 0.2 for r in res['records'])
    first = applied[0]
    assert res['rows'][first - 1]['tracking']['box'] == START['box']          # before the first apply: the start box holds
    assert res['rows'][first]['tracking']['box'] == res['records'][0]['applied_display']['box']


def test_measured_round_segments_cover_end_to_end():
    case, rounds = synthetic_case()
    rnd = rounds[5]
    st = V.PatrolState.from_start(START)
    rec = V.measured_round(case=case, tick=5, frame_paths={'CAM_A': 'a', 'CAM_B': 'b', 'CAM_ENTRY': None},
                           read_bytes=lambda p: b'x', decode=lambda b: Image.new('RGB', (320, 180)),
                           detect=V.frozen_detect(rnd, ORDER), ground=ground, ref_img=None, state=st, ask=lambda i, q: reply('P02'))
    seg = rec['segments']
    assert set(V.SEGMENTS) <= set(seg)
    assert sum(seg[k] for k in V.SEGMENTS) <= seg['end_to_end_s'] + 1e-6
    assert rec['cameras_missing'] == ['CAM_ENTRY'] and rec['status'] == 'OK' and st.display['camera_id'] == 'CAM_B'


def test_latency_summary_and_series_schedule():
    recs = [{'segments': {**{k: 0.01 for k in V.SEGMENTS}, 'end_to_end_s': e, 'frames_to_boxes_s': 0.01, 'detector_side_s': 0.05}}
            for e in [2.0, 0.3, 0.35, 0.4, 0.45, 0.5, 1.5]]
    s = V.latency_summary(recs, warmup=1)
    assert s['n_warm'] == 6 and s['cold_start_round']['end_to_end_s'] == 2.0
    assert s['overrun_rate_1hz'] == pytest.approx(1 / 6)
    assert s['candidate_period_s'] == V.period_from_p95(s['segments']['end_to_end_s']['p95'])
    assert s['at_1hz']['issued'] > 0 and 'answer_age_p95_s' in s['at_candidate_period']


def test_first_check_catches_mapping_and_all_invalid():
    case, rounds = synthetic_case()
    res = V.quality_replay(case, rounds, lambda i, q: reply('P01'), load_frame, None)
    assert V.first_check(res['records'], 4)['statuses']['OK'] == 4
    bad = json.loads(json.dumps(res['records']))
    bad[0]['applied_display']['camera_id'] = 'CAM_B'
    with pytest.raises(RuntimeError, match='MAPPING'):
        V.first_check(bad, 4)
    inv = V.quality_replay(case, rounds, lambda i, q: reply('P77'), load_frame, None)
    with pytest.raises(RuntimeError, match='NO_VALID_ANSWER'):
        V.first_check(inv['records'], 4)


# ------------------------------------------------------------------------------------------------ GT isolation (fixed by test)
GT_WORDS = re.compile(r'gt-boxes|a-log|gt_visible|gt_boxes|mac_index|b1_frozen|answer_table|e3_scoring|e8_vega_score|renderer|depth')


def test_inference_side_never_reads_gt():
    src = (ROOT / 'src' / 'amidst' / 'evaluation' / 'e8_vega.py').read_text()
    code = '\n'.join(ln for ln in src.splitlines() if not ln.lstrip().startswith('#'))
    code = re.sub(r'"""[\s\S]*?"""', '', code)
    assert not GT_WORDS.search(code), GT_WORDS.search(code)
    nb = json.loads((ROOT / 'notebooks' / 'e8_vega_patrol.ipynb').read_text())
    cells = '\n'.join(''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code')
    cells = '\n'.join(ln for ln in cells.splitlines() if not ln.lstrip().startswith('#'))
    assert not GT_WORDS.search(cells), GT_WORDS.search(cells)
    assert 'import e3_f4_score' not in cells and 'e8_vega_score' not in cells
