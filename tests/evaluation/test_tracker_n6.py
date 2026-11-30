"""#845 / D456: N6 appearance, calibration, N5 answer rules and verdicts on synthetic data (no GT, no model, no media)."""
from __future__ import annotations

import ast
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))

import tracker_n6_appearance as A  # noqa: E402
import tracker_n6_eval as E  # noqa: E402
import tracker_n6_frames as FR  # noqa: E402
import tracker_n6_scores as SC  # noqa: E402

RED, ORANGE, BLUE = (200, 20, 20), (210, 90, 20), (20, 60, 200)
FLOOR, DARK, WHITE = (150, 155, 150), (35, 38, 42), (235, 235, 230)


def person(shirt=RED, *, backpack=False, badge=False, height=60, width=24) -> np.ndarray:
    """A synthetic upright figure: grey background, shirt in the torso rows, optional dark patch and white badge."""
    crop = np.full((height, width, 3), FLOOR, dtype=np.uint8)
    top, bot = int(0.18 * height), int(0.52 * height) + 1
    crop[top:bot, 5:width - 5] = shirt
    if backpack:
        crop[top + 2:bot - 4, 5:11] = DARK
    if badge:
        crop[top + 3:top + 7, 10:14] = WHITE
    return crop


# ------------------------------------------------------------------------------------------------ attributes
def test_attributes_hue_separates_red_orange_blue():
    hues = {n: A.attributes(person(c))['hue'] for n, c in (('red', RED), ('orange', ORANGE), ('blue', BLUE))}
    ref = hues['red']
    sims = {n: A.hue_similarity(h, ref) for n, h in hues.items()}
    assert sims['red'] == 0 and 0 > sims['orange'] > sims['blue']


def test_hue_similarity_wraps_around_zero():
    assert A.hue_similarity(0.99, 0.01) == pytest.approx(-0.02)
    assert A.hue_similarity(None, 0.1) is None


def test_backpack_and_badge_detected_only_when_present():
    plain, pack, badge = (A.attributes(person(**kw)) for kw in ({}, {'backpack': True}, {'badge': True}))
    assert (plain['backpack'], plain['badge']) == (False, False)
    assert pack['backpack'] is True and pack['badge'] is False
    assert badge['badge'] is True and badge['backpack'] is False


def test_bright_background_beside_the_shirt_is_not_a_badge():
    crop = person()
    crop[:, :5] = WHITE
    crop[:, -5:] = WHITE
    assert A.attributes(crop)['badge'] is False


def test_attribute_size_gates_and_missing_colour():
    assert A.attributes(person(height=25))['backpack'] is None
    assert A.attributes(person(height=35))['backpack'] is False and A.attributes(person(height=35))['badge'] is None
    assert A.attributes(person(FLOOR)) == {'hue': None, 'backpack': None, 'badge': None}
    assert A.attributes(np.zeros((0, 0, 3), dtype=np.uint8))['hue'] is None


def test_attribute_loglr_values():
    assert A.attribute_loglr('backpack', True) == pytest.approx(math.log(5))
    assert A.attribute_loglr('backpack', False) == pytest.approx(math.log(0.5 / 0.9))
    assert A.attribute_loglr('badge', True) == pytest.approx(math.log(3))
    assert A.attribute_loglr('badge', None) == 0


def test_pixel_box_rounds_and_clips():
    assert A.pixel_box((-3.2, 1.6, 400.0, 179.4)) == (0, 2, 320, 179)
    assert A.crop_of(np.zeros((180, 320, 3), dtype=np.uint8), (5, 5, 5, 9)).size == 0


# ------------------------------------------------------------------------------------------------ re-ID wrapper
class FakeSession:
    def __init__(self):
        self.batches = []

    def get_inputs(self):
        return [type('I', (), {'name': 'crops'})()]

    def run(self, _, feed):
        x = feed['crops']
        self.batches.append(x.shape)
        return [x.mean(axis=(2, 3))]


def test_reid_embed_normalises_keeps_order_and_skips_empty_crops():
    session = FakeSession()
    out = A.reid_embed(session, [person(RED), np.zeros((0, 3, 3), dtype=np.uint8), person(BLUE)], batch=1)
    assert out[1] is None and session.batches == [(1, 3, 256, 128)] * 2
    assert np.linalg.norm(out[0]) == pytest.approx(1)
    assert A.cosine(out[0], out[0]) == pytest.approx(1) and A.cosine(out[0], None) is None


# ------------------------------------------------------------------------------------------------ pairs and calibration
def det(box, score=0.9):
    return {'bbox': box, 'score': score, 'red_ratio': 0.5}


def row(tick, dets, xy):
    return {'tick': tick, 'dets': dets,
            'cands': [{'camera_id': c, 'detection_id': f'D{i + 1}', 'ground_xy': xy[c][i]} for c in dets for i in range(len(dets[c]))]}


def test_same_tick_pairs_types():
    r = row(0, {'c1': [det([0, 0, 10, 30]), det([100, 0, 110, 30])], 'c2': [det([0, 0, 10, 30]), det([50, 0, 60, 30])]},
            {'c1': [[0, 0], [10, 0]], 'c2': [[0.3, 0], [1.5, 0]]})
    got = A.same_tick_pairs(r)
    assert ('P1', '0|c1|D1', '0|c2|D1') in got
    assert [p for p in got if p[0] == 'P1'] == [('P1', '0|c1|D1', '0|c2|D1')]
    assert {p[1:] for p in got if p[0] == 'N1'} == {('0|c1|D1', '0|c1|D2'), ('0|c2|D1', '0|c2|D2')}
    assert ('N2', '0|c1|D2', '0|c2|D1') in got and ('N2', '0|c1|D1', '0|c2|D2') not in got   # 1.5 m apart: neither


def test_chain_pairs_need_one_unambiguous_step_each_tick():
    def at(t, boxes):
        return row(t, {'c1': [det(b) for b in boxes]}, {'c1': [[0, 0]] * len(boxes)})
    rows = {t: at(t, [[t, 0, t + 20, 40]]) for t in range(11)}
    assert A.chain_pairs(rows, 0) == [('P2', '0|c1|D1', '10|c1|D1')]
    rows[4] = at(4, [[4, 0, 24, 40], [5, 0, 25, 40]])            # two candidates: the chain breaks
    assert A.chain_pairs(rows, 0) == []
    del rows[4]
    assert A.chain_pairs(rows, 0) == []


def test_calibration_pairs_use_every_fifth_tick():
    rows = [row(t, {'c1': [det([0, 0, 10, 30]), det([100, 0, 110, 30])]}, {'c1': [[0, 0], [9, 0]]}) for t in range(7)]
    assert {int(k.split('|')[0]) for _, k, _ in A.calibration_pairs(rows)} == {0, 5}


def test_pair_weights_balance_classes_and_types():
    w = A.pair_weights(['P1', 'P2', 'P2', 'N1'])
    assert w.sum() == pytest.approx(1)
    assert w[0] == pytest.approx(0.25) and w[1] == pytest.approx(0.125) and w[3] == pytest.approx(0.5)


def test_fit_calibration_orders_scores_and_is_balanced_loglr():
    rng = np.random.RandomState(0)
    pos, neg = rng.normal(0.7, 0.1, 400), rng.normal(0.4, 0.1, 40)
    cal = A.fit_calibration(list(pos) + list(neg), ['P1'] * 400 + ['N1'] * 40)
    assert cal['informative'] and cal['w1'] > 0
    assert A.loglr(cal, 0.8) > 0 > A.loglr(cal, 0.3)
    assert abs(A.loglr(cal, 0.55)) < 0.8                          # midpoint stays near 0 although positives outnumber 10:1
    assert A.loglr(cal, 100.0) == pytest.approx(math.log(100))


def test_fit_calibration_uninformative_cases():
    assert A.fit_calibration([0.1, 0.2], ['P1', 'P1'])['informative'] is False
    inverted = A.fit_calibration([0.1, 0.2, 0.8, 0.9], ['P1', 'P1', 'N1', 'N1'])
    assert inverted['informative'] is False and A.loglr(inverted, 0.1) == 0
    assert A.loglr(inverted, None) == 0


def test_calibrate_leaves_the_family_out():
    def case(family, sims):
        dets = {f'k{i}': {'hue': None, 'embedding': np.array([1.0, 0.0]) if v else np.array([0.0, 1.0])} for i, v in enumerate(sims)}
        return {'family': family, 'dets': dets, 'pairs': [('P1', 'k0', 'k0'), ('N1', 'k0', 'k1')]}
    cases = {'x': case('F1', [1, 0]), 'y': case('F2', [1, 0])}
    scores, types = SC.pair_scores(cases, 'F1')
    assert types == {'hue': [], 'reid': ['P1', 'N1']} and scores['reid'] == [1.0, 0.0]
    assert set(SC.calibrate(cases)) == {'F1', 'F2'}


# ------------------------------------------------------------------------------------------------ answers (§7, §8)
def request(keys_scores, keep=None, tick=3):
    options = [{'key': k, 'camera_id': 'c', 'detection_id': f'D{i + 1}', 'members': [['c', f'D{i + 1}']], 'colors': ['red']}
               for i, (k, _) in enumerate(keys_scores)]
    table = {f'{tick}|c|D{i + 1}': s for i, (_, s) in enumerate(keys_scores)}
    kd = None if keep is None else {'camera_id': 'c', 'detection_id': f'D{keep + 1}'}
    return {'tick': tick, 'options': options, 'keep_display': kd}, table.__getitem__


@pytest.mark.parametrize('scores, keep, want', [
    ([], None, ('NOT_VISIBLE', None)),
    ([('a', -0.1), ('b', -2)], 0, ('NOT_VISIBLE', None)),
    ([('a', 0.5), ('b', 1.0)], 0, ('KEEP', None)),                 # margin below ln 3
    ([('a', 0.5), ('b', 2.0)], 0, ('SELECT', 'b')),
    ([('a', 2.0), ('b', 0.5)], 0, ('KEEP', None)),                 # best is the kept box
    ([('a', 1.0), ('b', 1.0)], None, ('SELECT', 'a')),             # tie: list order
])
def test_answer_list_rules(scores, keep, want):
    req, score_of = request(scores, keep)
    got = A.answer_list(req, score_of, True)
    assert (got['answer'], got['option']) == want


def test_answer_list_without_reference_or_without_not_visible():
    req, score_of = request([('a', -3)], None)
    assert A.answer_list(req, score_of, False)['answer'] == 'KEEP'
    assert A.answer_list(req, score_of, True, allow_not_visible=False)['answer'] == 'KEEP'


def test_option_score_is_best_member():
    table = {'3|c|D1': -1.0, '3|d|D2': 2.0}
    assert A.option_scores([{'members': [['c', 'D1'], ['d', 'D2']]}], 3, table.__getitem__) == [2.0]


@pytest.mark.parametrize('p, level', [(0.5, 'CANNOT_TELL'), (0.5999, 'CANNOT_TELL'), (0.6, 'LOW'), (0.75, 'MEDIUM'), (0.9, 'HIGH')])
def test_confidence_levels(p, level):
    assert A.confidence_level(p) == level


def test_pairwise_is_symmetric():
    a, b = A.pairwise(2.0, 0.0), A.pairwise(0.0, 2.0)
    assert (a['winner'], b['winner']) == (0, 1) and a['p_winner'] == pytest.approx(b['p_winner']) and a['level'] == 'MEDIUM'
    assert A.pairwise(1.0, 1.0)['winner'] is None


@pytest.mark.parametrize('scores, keep, want', [
    ([], None, ('NOT_VISIBLE', None)),
    ([('a', -2), ('b', -3)], 0, ('NOT_VISIBLE', None)),
    ([('a', 0.0), ('b', 2.0)], 0, ('SELECT', 'b')),                # p = 0.88, MEDIUM
    ([('a', 0.0), ('b', 0.8)], 0, ('KEEP', None)),                 # LOW only
    ([('a', -1.5), ('b', -0.9)], 0, ('NOT_VISIBLE', None)),        # kept box against, challenger not positive
    ([('a', 3.0)], 0, ('KEEP', None)),                             # no challenger
    ([('a', 1.2)], None, ('SELECT', 'a')),
    ([('a', 1.0)], None, ('KEEP', None)),
    ([('a', 3.0), ('b', 0.0)], None, ('SELECT', 'a')),
    ([('a', 1.0), ('b', 0.9)], None, ('KEEP', None)),
])
def test_answer_n5_rules(scores, keep, want):
    req, score_of = request(scores, keep)
    got = A.answer_n5(req, score_of, True)
    assert (got['answer'], got['option']) == want


# ------------------------------------------------------------------------------------------------ evaluation helpers
def test_auc_with_ties():
    assert E.auc([2, 3], [0, 1]) == 1
    assert E.auc([1], [1]) == 0.5
    assert E.auc([0, 2], [1]) == 0.5
    assert E.auc([], [1]) is None
    p, n = [0, 1, 1, 5, 2], [1, 2, 0, 0]
    brute = sum((a > b) + 0.5 * (a == b) for a in p for b in n) / (len(p) * len(n))
    assert E.auc(p, n) == pytest.approx(brute)


def test_closed_loop_verdict_boundaries():
    b1 = {'visible': 100, 'correct': 70, 'wrong': 10, 'same_color': 5}
    arm = {'visible': 100, 'correct': 68, 'wrong': 8, 'same_color': 4}
    assert E.closed_loop_verdict(arm, b1)['pass'] is True
    for change in ({'correct': 67}, {'wrong': 9}, {'same_color': 5}):
        assert E.closed_loop_verdict({**arm, **change}, b1)['pass'] is False
    with pytest.raises(SystemExit):
        E.closed_loop_verdict({**arm, 'visible': 99}, b1)


def test_method_verdict_and_single_point_pass():
    assert [E.method_verdict(a, b) for a, b in ((True, True), (True, False), (False, False))] == \
        ['EFFECTIVE', 'PARTIAL', 'NOT_EFFECTIVE']
    assert E.single_point_pass({'auc_T_vs_A': 0.8, 'auc_T_vs_B': 0.9})
    assert not E.single_point_pass({'auc_T_vs_A': 0.79, 'auc_T_vs_B': 0.9})
    assert not E.single_point_pass({'auc_T_vs_A': None, 'auc_T_vs_B': 0.9})


def trial(level, correct, p, winner=0, consistent=True):
    return {'level': level, 'correct': correct, 'p_winner': p, 'winner': None if level == 'CANNOT_TELL' else winner,
            'consistent': consistent, 'family': 'F'}


def test_n5_report_usable_unusable_undetermined():
    good = [trial('LOW', i < 13, 0.65, i % 2) for i in range(20)] + [trial('MEDIUM', i < 17, 0.82, i % 2) for i in range(20)] \
        + [trial('HIGH', i < 19, 0.95, i % 2) for i in range(20)] + [trial('CANNOT_TELL', None, 0.55)]
    r = E.n5_report(good, [trial('HIGH', False, 0.95)])
    assert r['verdicts']['confidence'] == 'USABLE' and r['verdicts']['position_pipeline_check'] is True
    assert r['ece'] <= 0.1 and r['neither_target']['high_share'] == 1
    assert E.n5_report(good[:20], [])['verdicts']['confidence'] in ('UNDETERMINED', 'UNUSABLE')
    bad = [trial('HIGH', i < 5, 0.97) for i in range(20)]
    out = E.n5_report(bad, [])
    assert out['verdicts']['confidence'] == 'UNUSABLE' and out['verdicts']['position_pipeline_check'] is False


def test_n5_trials_pairs_with_one_target_and_order_is_seeded():
    doc = {'det_fields': ['L_hue', 'L_bp', 'L_bd', 'L_reid'],
           'cases': {'x': {'reference': {'tick': 0}, 'dets': {f'3|c|D{i}': [0, 0, 0, s] for i, s in ((1, 3.0), (2, 0.0), (3, 0.0))}}}}
    options = [{'key': k, 'camera_id': 'c', 'detection_id': f'D{i}', 'members': [['c', f'D{i}']]} for i, k in ((1, 'a'), (2, 'b'), (3, 'c'))]
    asks = [{'case_id': 'x', 'family': 'F', 'tick': 3, 'request': {'options': options},
             'labels': {'3|c|D1': 'T', '3|c|D2': 'A', '3|c|D3': 'B'}}]
    one, none = E.n5_trials(asks, E.Scores(doc))
    assert len(one) == 2 and len(none) == 1 and all(t['correct'] for t in one) and all(t['consistent'] for t in one + none)
    assert none[0]['level'] == 'CANNOT_TELL'
    assert E.n5_trials(asks, E.Scores(doc)) == (one, none)


def test_scores_absent_zero_only_drops_negative_attributes():
    doc = {'det_fields': ['L_hue', 'L_bp', 'L_bd', 'L_reid'], 'cases': {'x': {'reference': None, 'dets': {'k': [-1.0, -0.5, 1.0, 2.0]}}}}
    s = E.Scores(doc)
    assert s.value('x', 'k', E.METHODS['N6a']) == pytest.approx(-0.5)
    assert s.value('x', 'k', E.METHODS['N6a'], absent_zero=True) == pytest.approx(0.0)
    assert s.value('x', 'k', E.METHODS['N6a+N6b']) == pytest.approx(1.5) and not s.has_reference('x')


class StubScorer:
    def judge_box(self, box, body, size):
        hit = box == body
        return {'primary': hit, 'iou': float(hit), 'center_in': hit}


def test_label_needs_visibility_in_that_camera():
    actors = {'T': {'present': True, 'gt_visible': ['c'], 'gt_boxes': {'c': [1, 1, 2, 2], 'd': [1, 1, 2, 2]}}}
    assert E.label_of(StubScorer(), actors, 'c', [1, 1, 2, 2]) == 'T'
    assert E.label_of(StubScorer(), actors, 'd', [1, 1, 2, 2]) == 'NONE'


def test_reference_rule_matches_the_pack_builder_rule():
    rows = [{'tick': 0, 'tracking': {'box': [1, 2, 3, 4], 'active_cam': 'c'}, 'events': []},
            {'tick': 1, 'tracking': {'box': None, 'active_cam': 'c'}, 'events': [{'type': 'ACQUIRE'}]},
            {'tick': 2, 'tracking': {'box': [5, 6, 7, 8], 'active_cam': 'd'}, 'events': []}]
    assert A.reference_of(rows) == {'tick': 2, 'camera_id': 'd', 'box': [5, 6, 7, 8]}
    assert A.reference_of(rows[:1]) is None
    import build_e8_colab_pack
    assert build_e8_colab_pack.reference_of(rows) == A.reference_of(rows)


# ------------------------------------------------------------------------------------------------ frames and isolation
def test_frame_sources_and_acceptance():
    assert len(FR.REBUILT) == 14 and len(set(FR.REBUILT + FR.VEGA + FR.E6)) == 28
    assert FR.frames_source('E3-A1') == ('rebuilt', 'rebuilt') and FR.frames_source('E3-C1') == ('vega', 'original')
    assert FR.accept(True, {'detections': 3, 'equal': 0}) == 'ACCEPT_EXACT'
    assert FR.accept(False, {'detections': 3, 'equal': 3}) == 'ACCEPT_HSV'
    assert FR.accept(False, {'detections': 3, 'equal': 2}) == 'EXCLUDED'
    assert FR.accept(None, {'detections': 0, 'equal': 0}) == 'EXCLUDED'


def test_rgb_index_sha_depends_on_the_pixels(tmp_path):
    from PIL import Image
    wire = []
    for tick in range(2):
        buf = io.BytesIO()
        Image.new('RGB', (4, 4), (tick, 0, 0)).save(buf, format='JPEG')
        rel = f'pixels/X/{tick:05d}-c.jpg'
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes(buf.getvalue())
        wire.append({'frames': [{'cam': 'c', 'path': rel, 'sha256': FR.sha(buf.getvalue())}]})
    (tmp_path / 'X.replay1.wire.json').write_text(json.dumps(wire))
    first = FR.rgb_index_sha(tmp_path, 'X')
    assert first == FR.rgb_index_sha(tmp_path, 'X')
    (tmp_path / 'pixels/X/00000-c.jpg').write_bytes(b'changed')
    with pytest.raises(SystemExit):
        FR.rgb_index_sha(tmp_path, 'X')


def test_assemble_copies_pixels_and_wire_only(tmp_path):
    src = tmp_path / 'rec'
    for cid in FR.REBUILT:
        (src / 'pixels' / cid).mkdir(parents=True)
        (src / 'pixels' / cid / '00000-c.jpg').write_bytes(cid.encode())
        (src / f'{cid}.replay1.wire.json').write_text('[]')
        (src / f'{cid}.replay1.a-log.json').write_text('actor states')
        (src / f'{cid}.case.json').write_text('actor states')
    m = FR.assemble([src], tmp_path / 'out', {'chrome': 'x'})
    names = [p.name for p in (tmp_path / 'out').rglob('*') if p.is_file()]
    assert m['files'] == 28 and not any('a-log' in n or 'case.json' in n for n in names)
    with pytest.raises(SystemExit):
        FR.assemble([src], tmp_path / 'out', {})


@pytest.mark.parametrize('name', ['tracker_n6_appearance.py', 'tracker_n6_scores.py', 'tracker_n6_frames.py'])
def test_inference_side_imports_no_scoring_or_ground_truth(name):
    tree = ast.parse((ROOT / 'scripts' / 'evaluation' / name).read_text())
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    imported |= {f'{n.module}.{a.name}' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    banned = ('tracker_stage0', 'tracker_n6_eval', 'e3_f4', 'e3_scoring', 'e6_verdict', 'e8_score', 'scoring_bridge', 'build_e')
    assert not [m for m in imported if any(b in m for b in banned)]
    strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    docstrings = {ast.get_docstring(n, clean=False) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))}
    assert not [s for s in strings if s not in docstrings and 'gt-boxes' in s]


def test_nothing_under_src_imports_the_reid_arm():
    hits = [p for p in (ROOT / 'src').rglob('*.py') if 'tracker_n6' in p.read_text() or 'onnxruntime' in p.read_text()]
    assert hits == []
