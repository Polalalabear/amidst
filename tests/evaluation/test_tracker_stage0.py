"""#845 stage 0 (preregistration §7): synthetic data only, no LOCAL artifact and no real Ground Truth."""
import json
import sys
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))

import tracker_stage0 as T  # noqa: E402

S = T.load_scorer()

ADJ = T.camera_adjacency(
    {'transitions': [{'from_camera_id': 'CAM_A', 'to_camera_id': 'CAM_B'}, {'from_camera_id': 'CAM_B', 'to_camera_id': 'CAM_C'}]},
    {'overlaps': [{'cameras': ['CAM_A', 'CAM_ENTRY'], 'overlap_iou': 0.2}, {'cameras': ['CAM_B', 'CAM_ENTRY'], 'overlap_iou': 0.01},
                  {'cameras': ['CAM_A', 'CAM_Z'], 'overlap_iou': 0.9}]})


def row(tick, cam, xy, state='TRACKING', lost=0, box=None):
    return {'tick': tick, 'tracking': {'state': state, 'active_cam': cam, 'est_xy': list(xy), 'lost_ticks': lost, 'box': box}}


def actor(aid, xy, boxes=None, present=True):
    boxes = boxes or {}
    return {'id': aid, 'present': present, 'xy': list(xy) if present else None, 'gt_visible': sorted(boxes), 'gt_boxes': boxes}


def test_graph_only_adds_entry_overlaps():
    assert T.graph_distance(ADJ, 'CAM_A', 'CAM_C') == 2
    assert T.graph_distance(ADJ, 'CAM_ENTRY', 'CAM_C') == 3          # joined through the CAM_A overlap only
    assert 'CAM_ENTRY' not in ADJ['CAM_B']                           # below the overlap threshold
    assert T.graph_distance(ADJ, 'CAM_A', 'CAM_Z') is None           # overlaps without CAM_ENTRY are not graph edges


def test_wrong_camera_categories_in_order():
    anchor = row(10, 'CAM_A', (0, 0))
    assert T.category_of(None, row(11, 'CAM_B', (0, 0)), [], ADJ) == 'NO_ANCHOR'
    assert T.category_of(anchor, row(11, 'CAM_Z', (50, 0)), [], ADJ) == 'GRAPH_UNREACHABLE'
    # 1 tick = 0.2 s: 2.5 m/s allows 0.5 m beyond the 1.5 m tolerance
    assert T.category_of(anchor, row(11, 'CAM_B', (2.0, 0)), [], ADJ) == 'POSSIBLE'
    assert T.category_of(anchor, row(11, 'CAM_B', (2.01, 0)), [], ADJ) == 'TOO_FAST'
    assert T.category_of(anchor, row(11, 'CAM_A', (4.0, 0)), [], ADJ) == 'TOO_FAST'       # staying on one camera is judged too
    assert T.category_of(anchor, row(20, 'CAM_B', (4.0, 0)), [], ADJ) == 'POSSIBLE'
    assert T.category_of(anchor, row(11, 'CAM_B', (2.0, 0)), [], ADJ, tol_m=0.0) == 'TOO_FAST'
    assert T.category_of(anchor, row(15, 'CAM_B', (3.8, 0)), [], ADJ, v_max=2.1) == 'TOO_FAST'
    assert T.category_of(anchor, row(15, 'CAM_B', (3.8, 0)), [], ADJ) == 'POSSIBLE'


def test_chain_sensitivity_sees_an_impossible_step():
    anchor, jump, entry = row(0, 'CAM_A', (0, 0)), row(1, 'CAM_A', (3.9, 0)), row(20, 'CAM_B', (4.0, 0))
    rows = [anchor, jump, entry]
    assert T.category_of(anchor, entry, rows, ADJ) == 'POSSIBLE'
    assert T.category_of(anchor, entry, rows, ADJ, chain=True) == 'TOO_FAST'
    hidden = [anchor, row(1, 'CAM_A', (3.9, 0), lost=1), entry]                 # a tick that shows nothing is not a step
    assert T.category_of(anchor, entry, hidden, ADJ, chain=True) == 'POSSIBLE'


def test_segments_split_by_camera_and_gap_and_share_the_anchor():
    rows = [row(0, 'CAM_A', (0, 0)), row(1, 'CAM_B', (9, 0)), row(2, 'CAM_B', (9, 0)), row(3, 'CAM_C', (9, 0)),
            row(4, 'CAM_C', (9, 0), state='LOST'), row(40, 'CAM_C', (9, 0))]
    classes = {0: 'CORRECT', 1: 'WRONG_CAMERA', 2: 'WRONG_CAMERA', 3: 'WRONG_CAMERA', 4: 'LOST', 40: 'WRONG_CAMERA'}
    gt = {t: {'T': actor('T', (0, 0), {'CAM_A': [0, 0, 10, 40]})} for t in classes}
    segs = T.wrong_camera_segments(S, rows, classes, gt, ADJ)
    assert [(s['entry_tick'], s['ticks'], s['anchor_tick']) for s in segs] == [(1, 2, 0), (3, 1, 0), (40, 1, 0)]
    assert [s['categories']['primary'] for s in segs] == ['TOO_FAST', 'TOO_FAST', 'POSSIBLE']
    assert [s['categories']['S4_episode_first'] for s in segs] == ['TOO_FAST'] * 3
    assert segs[0]['actor_at_entry'] == 'NONE' and segs[0]['switched'] is True


def test_actor_under_box_and_position():
    actors = {'T': actor('T', (0, 0), {'CAM_A': [0, 0, 10, 40]}), 'A': actor('A', (5, 0), {'CAM_A': [100, 0, 110, 40]}),
              'B': actor('B', (5.5, 0), {'CAM_A': [104, 0, 114, 40]}), 'C': actor('C', (20, 0), present=False)}
    assert T.actor_under(S, actors, 'CAM_A', [100, 0, 110, 40], [5, 0]) == 'A'        # largest IoU wins
    assert T.actor_under(S, actors, 'CAM_A', [0, 0, 10, 40], [0, 0]) == 'NONE'        # the target is never returned
    assert T.actor_under(S, actors, 'CAM_A', None, [5.4, 0]) == 'B'                   # positional display: nearest within 1.5 m
    assert T.actor_under(S, actors, 'CAM_A', None, [9, 0]) == 'NONE'
    assert T.wrong_person_category('A') == 'SAME_COLOR_A' and T.wrong_person_category('C') == 'OTHER_C'
    with pytest.raises(ValueError):
        T.wrong_person_category('Z')


def test_false_lock_origin_and_target_near():
    assert [T.false_lock_origin(c) for c in (None, 'CORRECT', 'LOST', 'BLIND_OK', 'WRONG_PERSON')] == \
        ['AT_START', 'CARRIED', 'AFTER_GAP', 'AFTER_GAP', 'FROM_WRONG']
    rows = [row(0, 'CAM_A', (0, 0)), row(1, 'CAM_A', (0.5, 0), box=[0, 0, 10, 40]), row(2, 'CAM_A', (8, 0), box=[0, 0, 10, 40])]
    hidden = {'T': actor('T', (0, 0), {})}
    gt = {0: {'T': actor('T', (0, 0), {'CAM_A': [0, 0, 10, 40]})}, 1: hidden, 2: hidden}
    out = T.false_lock_ticks(S, rows, {0: 'CORRECT', 1: 'FALSE_LOCK', 2: 'FALSE_LOCK'}, gt)
    assert [(r['locked_on'], r['origin']) for r in out] == [('TARGET_NEAR', 'CARRIED'), ('NONE', 'CARRIED')]


def opt(key, cam, box, colors=('red',), distance=None, score=0.5):
    return {'key': key, 'camera_id': cam, 'box': box, 'colors': list(colors), 'distance_m': distance, 'score': score}


def test_correct_options_and_top2():
    actors = {'T': actor('T', (0, 0), {'CAM_A': [0, 0, 10, 40]})}
    options = [opt('A', 'CAM_B', [0, 0, 10, 40], distance=0.1), opt('B', 'CAM_A', [2, 0, 12, 40], distance=3.0),
               opt('C', 'CAM_A', [0, 0, 10, 40], distance=2.0), opt('D', 'CAM_A', [0, 0, 10, 40], colors=('blue',), distance=0.0)]
    assert T.correct_options(S, options, actors) == ['C', 'D', 'B']        # IoU order, ties by option order; CAM_B cannot see T
    assert T.top2_keys(options) == ['A', 'C']
    assert T.top2_keys([opt('A', 'CAM_A', [0] * 4, score=0.2), opt('B', 'CAM_A', [0] * 4, score=0.9),
                        opt('C', 'CAM_A', [0] * 4, distance=7.0)]) == ['C', 'B']
    assert T.correct_options(S, options, {'T': actor('T', (0, 0), present=False)}) == []


@pytest.mark.parametrize('visible,display,correct,allowed,want', [
    (False, 'WRONG', ['A'], {'A'}, ('NOT_VISIBLE', None)),
    (True, 'CORRECT', ['A'], {'A'}, ('KEEP', None)),
    (True, 'WRONG', ['A', 'B'], {'B'}, ('SELECT', 'B')),
    (True, 'WRONG', ['A'], {'B'}, ('NOT_VISIBLE', None)),
    (True, 'NONE', [], {'B'}, ('KEEP', None)),
    (True, 'NONE', ['A'], {'A'}, ('SELECT', 'A')),
])
def test_oracle_rules(visible, display, correct, allowed, want):
    a = T.oracle_answer(visible, display, correct, allowed)
    assert (a['answer'], a['option']) == want


def test_verdict_thresholds():
    v = lambda r, w=0.0, c=0.0: T.verdicts(r, w, c)
    assert v(0.2999)['agent_line']['verdict'] == 'STOP_AGENT_LINE'
    assert v(0.30)['agent_line']['verdict'] == v(0.60)['agent_line']['verdict'] == 'AGENT_AFTER_N1'
    assert v(0.6001)['agent_line']['verdict'] == 'ADVANCE_N3_N5'
    assert v(0, 0.40)['n1_n2']['verdict'] == 'PRIORITISE_N1_N2' and v(0, 0.39)['n1_n2']['verdict'].startswith('NO_PRIORITY')
    assert v(0, 0, 0.40)['n6']['verdict'] == 'RECOMMEND_N6' and v(0, 0, 0.39)['n6']['verdict'].startswith('NOT_')
    # exact ratios decide: both of these print as the threshold after rounding
    near = v(Fraction(2402, 4003), Fraction(1601, 4003), Fraction(1601, 4003))
    assert near['n1_n2'] == {'share': 0.4, 'verdict': 'NO_PRIORITY_FROM_THIS_CRITERION'} and near['n6']['verdict'].startswith('NOT_')
    assert near['agent_line'] == {'r': 0.6, 'verdict': 'ADVANCE_N3_N5'}
    assert v(Fraction(3, 5))['agent_line']['verdict'] == v(Fraction(3, 10))['agent_line']['verdict'] == 'AGENT_AFTER_N1'
    assert T.ratio(1, 0) is None and v(None, None, None)['agent_line']['verdict'] == 'UNDEFINED'


# ------------------------------------------------------------------------------------------------ closed loop on a synthetic scene
FX = 100.0


def camera(cid, x):
    """Straight-down camera 10 m up: 1 px = 0.1 m on the ground."""
    return {'camera_id': cid, 'camera_to_world': [[1, 0, 0, x], [0, 1, 0, 0], [0, 0, 1, 10], [0, 0, 0, 1]],
            'fx': FX, 'fy': FX, 'cx': 160.0, 'cy': 90.0, 'width': 320, 'height': 180}


def box_at(cam_x, x):
    u = 160 + (x - cam_x) * FX / 10
    return [u - 8, 50.0, u + 8, 90.0]


def synthetic(n=60):
    """T walks +x on CAM_A and leaves; A (same colour) stands nearby on both cameras; T is hidden for a while, then on CAM_B."""
    cams = {'CAM_A': 0.0, 'CAM_B': 8.0}
    ticks, gt_ticks = [], []
    for k in range(n):
        people = {'T': 0.1 * k, 'A': -3.0 if k < 3 else min(0.1 * k + 2.0, 5.0)}
        seen = {'T': [] if 20 <= k < 30 else ['CAM_A'] if k < 20 else ['CAM_B'], 'A': ['CAM_A'] if k >= 3 else []}
        dets, cands = {c: [] for c in cams}, []
        actors = []
        for who, x in people.items():
            boxes = {c: box_at(cams[c], x) for c in seen[who]}
            actors.append(actor(who, (x, 0.0), boxes))
            for c, b in boxes.items():
                dets[c].append({'bbox': b, 'score': 0.9 if who == 'T' else 0.8, 'color': 'red', 'red_ratio': 0.9, 'blue_ratio': 0.0})
                cands.append({'camera_id': c, 'detection_id': f'D{len(dets[c])}', 'box': b, 'score': dets[c][-1]['score'],
                              'colors': ['red'], 'ground_xy': [x, 0.0]})
        ticks.append({'tick': k, 'dets': dets, 'cands': cands})
        gt_ticks.append({'tick': k, 'actors': actors})
    graph = {'cameras': [{'camera_id': c} for c in cams], 'transitions': [{'from_camera_id': 'CAM_A', 'to_camera_id': 'CAM_B'}]}
    calib = [camera(c, x) for c, x in cams.items()]
    inp = {'cases': {'S1': {'family': 'S', 'dataset_group': 'e3', 'cameras': list(cams)}},
           'dps': [{'case_id': 'S1', 'base_id': 'S1|t30', 'tick': 30, 'type': 'REAPPEAR', 'gt_regime_frozen': None}],
           'gt': {'S1': {'actor_id': 'T', 'ticks': gt_ticks}}, 'ticks': {'S1': ticks}, 'scene': {'S1': {'overlaps': []}},
           'cameras': calib}
    rows, _ = T.replay_arm(S, inp, graph, None, None)
    inp['b1'] = rows
    return inp, graph


def test_closed_loop_oracle_and_breakdown_are_exhaustive_and_deterministic():
    original = T.live_tracker.load_cameras
    inp, graph = synthetic()
    first = T.analyze(S, inp, graph, graph)
    b1, arms = first['b1']['totals'], first['arms']
    assert b1['wrong_person_s'] + b1['false_lock_s'] > 0                      # Baseline follows the same-colour person
    parts = first['breakdown']
    assert parts['wrong_camera']['seconds'] == b1['wrong_camera_s']
    assert parts['wrong_person']['seconds'] == b1['wrong_person_only_s']
    assert parts['false_lock']['seconds'] == b1['false_lock_s']
    perfect = arms['ORACLE_PERFECT']
    assert perfect['totals']['wrong_person_s'] < b1['wrong_person_s']
    assert perfect['wrong_person_reduction'] > 0 and perfect['answers']['SELECT'] >= 1
    d = perfect['diagnostics']
    assert perfect['answers'].get('NOT_VISIBLE', 0) == d.get('not_visible_target_unseen', 0) + d.get('not_visible_wrong_display', 0)
    assert set(arms) == set(T.ARMS)
    assert set(arms['ORACLE_PERFECT@AMBIGUOUS_ONLY'].get('asks') or {}) <= {'AMBIGUOUS'}
    assert json.dumps(first, sort_keys=True) == json.dumps(T.analyze(S, inp, graph, graph), sort_keys=True)
    assert T.live_tracker.load_cameras is original                             # the replay patch is undone
    assert not T.NO_CATALOG_FILE.exists()


def test_ambiguous_only_ignores_other_triggers():
    kw = dict(case_id='C', dataset_group='e3', camera_ids=['CAM_A'], cands_by_tick={})
    full = T.OracleDecider(S, {}, mode='perfect', **kw)
    only = T.OracleDecider(S, {}, mode='perfect', only_trigger='AMBIGUOUS', **kw)
    cands = [{'camera_id': 'CAM_A', 'detection_id': f'D{i}', 'colors': ['red'], 'ground_xy': [x, 0.0]} for i, x in ((1, 0.0), (2, 3.0))]
    for d in (full, only):
        d.acquired, d.prev, d.cands_by_tick = True, {'est_xy': [0.0, 0.0]}, {5: cands}
    tracking = {'state': 'TRACKING', 'lost_ticks': 0, 'events': [{'type': 'SWITCH'}]}
    assert full.trigger(5, tracking) == 'SWITCH' and only.trigger(5, tracking) == 'AMBIGUOUS'
    assert full.trigger(5, {'state': 'LOST', 'lost_ticks': 5, 'events': []}) == 'LOST'
    assert only.trigger(5, {'state': 'LOST', 'lost_ticks': 5, 'events': []}) is None


def test_main_refuses_unpinned_inputs(tmp_path):
    (tmp_path / 'MANIFEST.sha256').write_text('')
    idx = tmp_path / 'mac_index.json'
    idx.write_text('{}')
    with pytest.raises(SystemExit, match='G0A_PIN_MISMATCH'):
        T.main(['--pack', str(tmp_path), '--mac-index', str(idx), '--out', str(tmp_path / 'out')])
    assert not (tmp_path / 'out').exists()


def test_gt_source_accepts_only_pinned_originals_or_listed_rebuilds(tmp_path):
    folder = tmp_path / 'gt-boxes'
    folder.mkdir()
    path = folder / 'E3-A1.a-log.json'
    doc = {'provenance': {'kind': T.REBUILT_KIND}}
    raw = json.dumps(doc).encode()
    digest = T.hashlib.sha256(raw).hexdigest()
    assert T.gt_source_of('E3-A1', path, raw, {'provenance': {}}, {'E3-A1': digest}) == 'original'
    with pytest.raises(SystemExit, match='GT_ORIGINAL_PIN_MISMATCH'):
        T.gt_source_of('E3-A1', path, raw, {'provenance': {}}, {'E3-A1': '0' * 64})
    with pytest.raises(SystemExit, match='GT_REBUILT_NOT_IN_SHA256SUMS'):
        T.gt_source_of('E3-A1', path, raw, doc, {})
    (tmp_path / 'SHA256SUMS').write_text(f'{digest}  gt-boxes/E3-A1.a-log.json\n')
    assert T.gt_source_of('E3-A1', path, raw, doc, {}) == 'rebuilt'
    assert len(T.original_pins()) >= 28


def test_scorer_runs_the_hashed_bytes(tmp_path):
    assert T.load_scorer().classify(T.load_scorer().Tick(0, None, visible=frozenset({'CAM_A'}))) == 'LOST'
    changed = tmp_path / 'e3_scoring.py'
    changed.write_bytes(T.SCORER.read_bytes() + b'\n')
    with pytest.raises(SystemExit, match='SCORER_SHA_MISMATCH'):
        T.load_scorer(changed)


def test_graph_must_be_the_preregistered_bytes(tmp_path):
    assert T.load_graph(T.CLASS_GRAPH, T.CLASS_GRAPH_SHA)['transitions'] and T.load_graph(T.B1_GRAPH, T.B1_GRAPH_SHA)['transitions']
    changed = tmp_path / 'camera_graph_v3_1.json'
    changed.write_text(json.dumps({**json.loads(T.CLASS_GRAPH.read_text()), 'transitions': []}))
    with pytest.raises(SystemExit, match='G0A_GRAPH_PIN_MISMATCH'):
        T.load_graph(changed, T.CLASS_GRAPH_SHA)


def test_pinned_reads_return_only_the_checked_bytes(tmp_path):
    (tmp_path / 'a.json').write_text('{"v": 1}')
    digest = T.hashlib.sha256(b'{"v": 1}').hexdigest()
    listing = f'{digest}  a.json\n'.encode()
    (tmp_path / 'MANIFEST.sha256').write_bytes(listing)
    with pytest.raises(SystemExit, match='G0A_PIN_MISMATCH'):
        T.PinnedPack(tmp_path, '0' * 64)
    pack = T.PinnedPack(tmp_path, T.hashlib.sha256(listing).hexdigest())
    assert pack.verify_all() == 1 and pack.read('a.json') == b'{"v": 1}'
    with pytest.raises(SystemExit, match='PACK_FILE_NOT_IN_MANIFEST'):
        pack.read('b.json')
    (tmp_path / 'a.json').write_text('{"v": 2}')                    # changed after the gate: the next read refuses it
    with pytest.raises(SystemExit, match='PACK_FILE_SHA_MISMATCH'):
        pack.read('a.json')


def test_only_the_e8_list_or_the_approved_rebuilt_set_is_scored():
    cases = {'E3-A1': {'dataset_group': 'e3'}, 'E6-S01': {'dataset_group': 'e6'}}
    inp = {'cases': cases, 'gt_list_sha256': T.GT_LIST_SHA, 'gt_source_by_case': {'E3-A1': 'original', 'E6-S01': 'original'}}
    assert T.check_gt_set(inp) == 'original'
    approved = {**inp, 'gt_list_sha256': T.REBUILT_GT_LIST_SHA, 'gt_source_by_case': {'E3-A1': 'rebuilt', 'E6-S01': 'original'}}
    assert T.check_gt_set(approved) == 'rebuilt'
    for bad in ({**approved, 'gt_list_sha256': '0' * 64},                       # other contents, whatever its own folder claims
                {**approved, 'gt_source_by_case': inp['gt_source_by_case']},
                {**approved, 'gt_source_by_case': {'E3-A1': 'rebuilt', 'E6-S01': 'rebuilt'}}):
        with pytest.raises(SystemExit, match='GT_SET_NOT_APPROVED'):
            T.check_gt_set(bad)


def test_every_scored_tick_needs_one_gt_row_with_the_target():
    row = lambda k, who='T': {'tick': k, 'actors': [{'id': who}]}
    base = {'cases': {'C': {}}, 'b1': {'C': [{'tick': 0}, {'tick': 1}]}, 'ticks': {'C': [{'tick': 1}]}}
    T.check_tick_coverage({**base, 'gt': {'C': {'ticks': [row(0), row(1), row(2)]}}})
    for ticks in ([row(0)], [row(0), row(1), row(1)], [row(0), row(1, 'A')]):
        with pytest.raises(SystemExit, match='GT_TICKS_DO_NOT_COVER'):
            T.check_tick_coverage({**base, 'gt': {'C': {'ticks': ticks}}})


def test_f4_per_case_gate():
    row = {'wrong_person_s': 1.2, 'follow_rate': 0.5, 'visible_ticks': 10, 'lost_s': 0.4, 'false_lock_s': 0.0}
    frozen = {'wp_s': 1.2000000001, 'correct': 5.0, 'visible': 10.0, 'lost_s': 0.4, 'false_lock_s': 0.0}
    report = {'per_case': {'E3-A1|B1': {'primary': frozen}}}
    assert T.f4_case_differences({'E3-A1': row, 'E6-S01': row}, report) == (1, [])
    compared, bad = T.f4_case_differences({'E3-A1': {**row, 'lost_s': 0.6}}, report)
    assert compared == 1 and bad[0]['case_id'] == 'E3-A1'


def test_nothing_under_src_imports_this_script():
    assert not [p for p in (ROOT / 'src').rglob('*.py') if 'tracker_stage0' in p.read_text(errors='ignore')]
