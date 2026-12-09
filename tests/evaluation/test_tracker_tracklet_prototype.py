"""Unit tests for #925 (M3-a) scripts/evaluation/tracker_tracklet_prototype.py."""
from __future__ import annotations

import ast
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts/evaluation'))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_reid as L  # noqa: E402
import tracker_tracklet_prototype as P  # noqa: E402

MINI_GRAPH = {
    'cameras': [{'camera_id': 'CAM_A'}],
    'transitions': [],
}


def _cand(cam: str, did: str, box: list[float], xy: list[float], score: float = 0.8, color: str = 'red') -> dict:
    return {
        'camera_id': cam,
        'detection_id': did,
        'box': list(box),
        'ground_xy': list(xy),
        'score': score,
        'colors': [color],
        'class_label': 'person',
    }


def _dets(cam: str, items: list[tuple[list[float], float]]) -> dict:
    return {cam: [{'bbox': list(b), 'score': sc, 'color': 'red'} for b, sc in items]}


def _b1_acquire_rows(tick: int, xy: list[float], box: list[float]) -> list[dict]:
    return [{
        'tick': tick,
        'tracking': {'state': 'TRACKING', 'active_cam': 'CAM_A', 'est_xy': list(xy), 'lost_ticks': 0, 'box': list(box)},
        'events': [{'tick': tick, 'type': 'ACQUIRE', 'cam': 'CAM_A', 'detail': {}}],
    }]


class _CountingSource:
    """Deterministic in-memory cloud source that counts lookup calls."""

    def __init__(self, lr: float = 6.0, latency_s: float = 0.6):
        self.lr = lr
        self.latency_s = latency_s
        self.calls: list[tuple[str, int, tuple]] = []

    def lookup(self, case_id: str, tick: int, members: tuple):
        self.calls.append((case_id, tick, members))
        return {
            'valid': True,
            'lr': self.lr,
            'lr_raw': self.lr,
            'class': 'SAME_HIGH',
            'latencies_s': [self.latency_s],
        }


# ------------------------------------------------------------------------------------------------ 1. Tracklet continuity
def test_tracklet_continuity_and_breaks():
    b = P.OnlineTrackletBuilder(min_iou=0.35, max_dist_m=1.2)

    # Tick 0: initial detection
    box0 = [100.0, 50.0, 140.0, 130.0]
    m0 = b.update(0, [_cand('CAM_A', 'D1', box0, [1.0, 1.0])], _dets('CAM_A', [(box0, 0.8)]))
    tid0 = m0['CAM_A:D1']

    # Tick 1: slight shift -> IoU > 0.35 and dist < 1.2m -> same tracklet ID
    box1 = [104.0, 50.0, 144.0, 130.0]
    assert P.bbox_iou(box0, box1) >= 0.35
    m1 = b.update(1, [_cand('CAM_A', 'D1', box1, [1.3, 1.0])], _dets('CAM_A', [(box1, 0.8)]))
    assert m1['CAM_A:D1'] == tid0

    # Tick 2: IoU jump (< 0.35) despite small ground distance -> breaks tracklet
    box2 = [200.0, 50.0, 240.0, 130.0]
    assert P.bbox_iou(box1, box2) < 0.35
    m2 = b.update(2, [_cand('CAM_A', 'D1', box2, [1.4, 1.0])], _dets('CAM_A', [(box2, 0.8)]))
    tid2 = m2['CAM_A:D1']
    assert tid2 != tid0

    # Tick 3: ground_xy jump (> 1.2m) despite high IoU -> breaks tracklet
    box3 = [202.0, 50.0, 242.0, 130.0]
    assert P.bbox_iou(box2, box3) >= 0.35
    m3 = b.update(3, [_cand('CAM_A', 'D1', box3, [3.0, 1.0])], _dets('CAM_A', [(box3, 0.8)]))
    tid3 = m3['CAM_A:D1']
    assert tid3 != tid2

    # Tick 5: non-consecutive tick (tick 4 missing) -> breaks tracklet
    m5 = b.update(5, [_cand('CAM_A', 'D1', box3, [3.0, 1.0])], _dets('CAM_A', [(box3, 0.8)]))
    assert m5['CAM_A:D1'] != tid3


# ------------------------------------------------------------------------------------------------ 2. Dedup & propagation
def test_query_dedup_counts_and_propagation():
    box = [100.0, 40.0, 140.0, 120.0]  # height 80 >= 20 rows
    rows = []
    for t in range(16):
        xy = [0.0 + 0.05 * t, 0.0]
        rows.append({
            'tick': t,
            'cands': [_cand('CAM_A', 'D1', box, xy, score=0.85)],
            'dets': _dets('CAM_A', [(box, 0.85)]),
        })
    b1 = _b1_acquire_rows(0, [0.0, 0.0], box)
    reid = L.FixedReid(3.0)

    src_base = _CountingSource(lr=6.0, latency_s=0.6)
    _, _, log_base = P.replay_case_arm('SYN', rows, ['CAM_A'], MINI_GRAPH, b1, src_base, reid,
                                       {'kind': 'n3l', 'tau_show': 0.5})

    src_dedup = _CountingSource(lr=6.0, latency_s=0.6)
    _, _, log_dedup = P.replay_case_arm('SYN', rows, ['CAM_A'], MINI_GRAPH, b1, src_dedup, reid, {
        'kind': 'tracklet', 'tau_show': 0.5,
        'tspec': {'mode': 'dedup', 'decay_per_s': 0.85, 'max_age_ticks': 25},
    })

    src_persist = _CountingSource(lr=6.0, latency_s=0.6)
    _, _, log_persist = P.replay_case_arm('SYN', rows, ['CAM_A'], MINI_GRAPH, b1, src_persist, reid, {
        'kind': 'tracklet', 'tau_show': 0.5,
        'tspec': {'mode': 'persist', 'decay_per_s': 0.85, 'max_age_ticks': 15},
    })

    # Ticks 5, 10, 15 are query ticks (tick 0 is ACQUIRE so not asked):
    # Frozen N3-L queries all 3 ticks; dedup queries only tick 5 and skips ticks 10 & 15!
    assert len(src_base.calls) == 3
    assert len(src_dedup.calls) == 1
    assert len(log_dedup['dedup_skipped']) == 2
    assert log_dedup['propagated_applied'] > 0

    # Persist keeps all 3 queries and propagates between query ticks
    assert len(src_persist.calls) == 3
    assert log_persist['propagated_applied'] > 0

    # Verify decayed log-LR formula directly on TrackletN3LTracker
    tr = P.TrackletN3LTracker('SYN', ['CAM_A'], MINI_GRAPH, (0, [0.0, 0.0]), {'camera_id': 'CAM_A', 'box': box},
                              _CountingSource(), {}, p=N.PARAMS, reid=reid, lspec={'temp': 'all'},
                              tspec={'mode': 'dedup', 'decay_per_s': 0.85, 'max_age_ticks': 25})
    tr.tracklet_map[5] = {'CAM_A:D1': 'CAM_A:T1'}
    tr.tracklet_map[10] = {'CAM_A:D1': 'CAM_A:T1'}
    tr.temp[5] = {('CAM_A:D1',): 4.0}
    got_temp = tr._propagated_lr_for_obs(10, ('CAM_A:D1',))
    want_temp = math.exp(math.log(4.0) * (0.85 ** 1.0))  # 5 ticks * 0.2s = 1.0s
    assert math.isclose(got_temp, want_temp, rel_tol=1e-9)

    # Once cloud answer arrives for t_e=5, cloud replaces temp in propagated LR
    tr.arrived[5] = {('CAM_A:D1',): 8.0}
    got_cloud = tr._propagated_lr_for_obs(10, ('CAM_A:D1',))
    want_cloud = math.exp(math.log(8.0) * (0.85 ** 1.0))
    assert math.isclose(got_cloud, want_cloud, rel_tol=1e-9)


def test_dedup_requeries_after_tracklet_break():
    box_a = [100.0, 40.0, 140.0, 120.0]
    box_b = [220.0, 40.0, 260.0, 120.0]  # IoU = 0 with box_a
    rows = []
    for t in range(11):
        box = box_a if t < 8 else box_b
        rows.append({
            'tick': t,
            'cands': [_cand('CAM_A', 'D1', box, [0.0, 0.0], score=0.85)],
            'dets': _dets('CAM_A', [(box, 0.85)]),
        })
    b1 = _b1_acquire_rows(0, [0.0, 0.0], box_a)
    src = _CountingSource(lr=5.0, latency_s=0.4)
    _, _, log = P.replay_case_arm('SYN', rows, ['CAM_A'], MINI_GRAPH, b1, src, L.FixedReid(3.0), {
        'kind': 'tracklet', 'tau_show': 0.5,
        'tspec': {'mode': 'dedup', 'decay_per_s': 0.85, 'max_age_ticks': 25},
    })
    # Queried at tick 5 (tracklet 1), tracklet breaks at tick 8, re-queried at tick 10 (tracklet 2)
    assert len(src.calls) == 2
    assert len(log['dedup_skipped']) == 0


def test_long_tracklet_historical_policy_vs_expiry_over_25_ticks():
    box = [100.0, 40.0, 140.0, 120.0]
    rows = []
    for t in range(36):
        xy = [0.05 * t, 0.0]
        rows.append({
            'tick': t,
            'cands': [_cand('CAM_A', 'D1', box, xy, score=0.85)],
            'dets': _dets('CAM_A', [(box, 0.85)]),
        })
    b1 = _b1_acquire_rows(0, [0.0, 0.0], box)
    reid = L.FixedReid(3.0)

    # Historical once-per-tracklet policy (`dedup_expiry_ticks=None`): queries once at tick 5 and skips 10..35
    src_hist = _CountingSource(lr=6.0, latency_s=0.6)
    _, _, log_hist = P.replay_case_arm('SYN', rows, ['CAM_A'], MINI_GRAPH, b1, src_hist, reid, {
        'kind': 'tracklet', 'tau_show': 0.5,
        'tspec': {'mode': 'dedup', 'decay_per_s': 0.85, 'max_age_ticks': 25, 'dedup_expiry_ticks': None},
    })
    assert [c[1] for c in src_hist.calls] == [5]
    assert len(log_hist['dedup_skipped']) == 6

    # Optional expiry at `t_max_age=25`: re-queries at tick 30 (30 - 5 == 25) and skips tick 35
    src_exp = _CountingSource(lr=6.0, latency_s=0.6)
    _, _, log_exp = P.replay_case_arm('SYN', rows, ['CAM_A'], MINI_GRAPH, b1, src_exp, reid, {
        'kind': 'tracklet', 'tau_show': 0.5,
        'tspec': {'mode': 'dedup', 'decay_per_s': 0.85, 'max_age_ticks': 25, 'dedup_expiry_ticks': 25},
    })
    assert [c[1] for c in src_exp.calls] == [5, 30]
    assert len(log_exp['dedup_skipped']) == 5

    # Verify propagation cutoff at tick 31 (age 26 > 25): historical policy loses evidence, expiry restores it
    ref = {'camera_id': 'CAM_A', 'box': box}
    tr_hist = P.TrackletN3LTracker(
        'SYN', ['CAM_A'], MINI_GRAPH, (0, [0.0, 0.0]), ref, _CountingSource(lr=6.0, latency_s=0.6),
        {}, p=N.PARAMS, reid=reid, lspec={'temp': 'all'},
        tspec={'mode': 'dedup', 'decay_per_s': 0.85, 'max_age_ticks': 25, 'dedup_expiry_ticks': None},
    )
    tr_exp = P.TrackletN3LTracker(
        'SYN', ['CAM_A'], MINI_GRAPH, (0, [0.0, 0.0]), ref, _CountingSource(lr=6.0, latency_s=0.6),
        {}, p=N.PARAMS, reid=reid, lspec={'temp': 'all'},
        tspec={'mode': 'dedup', 'decay_per_s': 0.85, 'max_age_ticks': 25, 'dedup_expiry_ticks': 25},
    )
    for r in rows[:31]:
        tr_hist.step3(r['tick'], r['cands'], r['dets'], 35)
        tr_exp.step3(r['tick'], r['cands'], r['dets'], 35)

    prop_30 = tr_hist._propagated_lr_for_obs(30, ('CAM_A:D1',))
    assert prop_30 is not None
    assert math.isclose(prop_30, math.exp(math.log(6.0) * (0.85 ** 5.0)), rel_tol=1e-9)

    tr_hist.step3(rows[31]['tick'], rows[31]['cands'], rows[31]['dets'], 35)
    tr_exp.step3(rows[31]['tick'], rows[31]['cands'], rows[31]['dets'], 35)
    assert tr_hist._propagated_lr_for_obs(31, ('CAM_A:D1',)) is None
    prop_31_exp = tr_exp._propagated_lr_for_obs(31, ('CAM_A:D1',))
    assert prop_31_exp is not None and prop_31_exp > 1.0


# ------------------------------------------------------------------------------------------------ 3. ByteTrack births
def test_bytetrack_low_score_never_spawns_births():
    box1 = [100.0, 40.0, 140.0, 120.0]
    box2 = [220.0, 40.0, 260.0, 120.0]
    tr = P.ByteTrackN3LTracker(
        'SYN', ['CAM_A'], MINI_GRAPH, None, None, N3.NullSource(), {},
        p=N.PARAMS, reid=L.FixedReid(None), lspec={'temp': 'all'},
        bspec={'mode': 'bytetrack', 'low_thresh': 0.35},
    )

    # Tick 0: only low-score detection -> MUST NOT spawn any track
    tr.step3(0, [_cand('CAM_A', 'D1', box1, [1.0, 1.0], score=0.20)], _dets('CAM_A', [(box1, 0.20)]), 5)
    assert len(tr.tracks) == 0
    assert tr.log['low_births_blocked'] >= 1

    # Tick 1: one high-score detection -> spawns 1 track
    tr.step3(1, [_cand('CAM_A', 'D1', box1, [1.0, 1.0], score=0.80)], _dets('CAM_A', [(box1, 0.80)]), 5)
    assert len(tr.tracks) == 1

    # Tick 2: existing track only has a low-score detection at [1.0, 1.0], plus a far-away low-score detection at [8.0, 8.0]
    # Existing track should be rescued by Stage 2, while far-away low-score box MUST NOT spawn a 2nd track!
    tr.step3(
        2,
        [
            _cand('CAM_A', 'D1', box1, [1.0, 1.0], score=0.20),
            _cand('CAM_A', 'D2', box2, [8.0, 8.0], score=0.20),
        ],
        _dets('CAM_A', [(box1, 0.20), (box2, 0.20)]),
        5,
    )
    assert len(tr.tracks) == 1
    assert tr.log['stage2_rescues'] >= 1


def test_replay_and_post_accept_inflate_diagnostic_call_counters():
    """Diagnostic counters record _belief_step calls (including post-_accept reruns & replays), not unique events."""
    box1 = [100.0, 40.0, 140.0, 120.0]
    box2 = [220.0, 40.0, 260.0, 120.0]
    tr = P.ByteTrackN3LTracker(
        'SYN', ['CAM_A'], MINI_GRAPH, (0, [0.0, 0.0]), {'camera_id': 'CAM_A', 'box': box1},
        _CountingSource(lr=6.0, latency_s=0.6), {}, p=N.PARAMS, reid=L.FixedReid(3.0),
        lspec={'temp': 'all'}, bspec={'mode': 'bytetrack', 'low_thresh': 0.35},
    )

    for t in range(5):
        tr.step3(t, [_cand('CAM_A', 'D1', box1, [0.0, 0.0], score=0.85)], _dets('CAM_A', [(box1, 0.85)]), 15)
    assert tr.log['low_births_blocked'] == 0

    # Tick 5 has a single unexplained low-score detection, plus a query triggering a post-_accept rerun -> 2 calls
    tr.step3(
        5,
        [
            _cand('CAM_A', 'D1', box1, [0.0, 0.0], score=0.85),
            _cand('CAM_A', 'D2', box2, [8.0, 8.0], score=0.20),
        ],
        _dets('CAM_A', [(box1, 0.85), (box2, 0.20)]),
        15,
    )
    assert tr.log['low_births_blocked'] == 2

    # Ticks 6..9 have NO low-score detections, but the delayed cloud arrival from tick 5 replays tick 5 -> 3rd call
    for t in range(6, 10):
        tr.step3(t, [_cand('CAM_A', 'D1', box1, [0.0, 0.0], score=0.85)], _dets('CAM_A', [(box1, 0.85)]), 15)
    assert tr.log['low_births_blocked'] == 3


# ------------------------------------------------------------------------------------------------ 4. Neutral guards
def test_neutral_baseline_guards_bit_identical_to_frozen_n3l():
    box1 = [100.0, 40.0, 140.0, 120.0]
    box2 = [220.0, 40.0, 260.0, 120.0]
    rows = []
    for t in range(16):
        sc1 = 0.15 if t in (3, 4) else (0.22 if t == 7 else 0.85)
        rows.append({
            'tick': t,
            'cands': [
                _cand('CAM_A', 'D1', box1, [0.05 * t, 0.0], score=sc1),
                _cand('CAM_A', 'D2', box2, [1.5, 0.5], score=0.75),
            ],
            'dets': _dets('CAM_A', [(box1, sc1), (box2, 0.75)]),
        })
    b1 = _b1_acquire_rows(0, [0.0, 0.0], box1)
    reid = L.FixedReid(3.0)

    base_rows, base_beliefs, base_log = P.replay_case_arm(
        'SYN', rows, ['CAM_A'], MINI_GRAPH, b1, _CountingSource(lr=6.0, latency_s=0.6), reid,
        {'kind': 'n3l', 'tau_show': 0.5},
    )
    inp_inf = {
        'cases': {'SYN': {'cameras': ['CAM_A']}},
        'ticks': {'SYN': rows},
        'graph': MINI_GRAPH,
        'b1': {'SYN': b1},
    }
    base_res = {'SYN': {'rows': base_rows, 'beliefs': base_beliefs, 'log': base_log}}

    guard_ok = P.check_neutral_baseline_guards(
        inp_inf, _CountingSource(lr=6.0, latency_s=0.6), reid, base_res, tau_show=0.5,
    )
    assert guard_ok == {
        'tracklet_mode_none': True,
        'tracklet_dedup_neutral': True,
        'bytetrack_low_thresh_0': True,
        'drop_low_thresh_0': True,
    }

    for cfg in P.neutral_guard_configs(tau_show=0.5).values():
        _, _, g_log = P.replay_case_arm(
            'SYN', rows, ['CAM_A'], MINI_GRAPH, b1, _CountingSource(lr=6.0, latency_s=0.6), reid, cfg,
        )
        assert g_log.get('dedup_skipped', []) == []
        assert g_log.get('propagated_applied', 0) == 0
        assert g_log.get('low_births_blocked', 0) == 0
        assert g_log.get('stage2_rescues', 0) == 0


# ------------------------------------------------------------------------------------------------ 5. GT isolation
def test_gt_isolation_in_inference_side():
    src_path = ROOT / 'scripts/evaluation/tracker_tracklet_prototype.py'
    tree = ast.parse(src_path.read_text())

    # Top-level imports must never include scoring / GT modules
    forbidden_top = {'tracker_stage0', 'tracker_n6_eval', 'e3_scoring', 'e3_f4_score', 'tracker_n1_eval', 'tracker_n3_eval'}
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split('.')[0] not in forbidden_top
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split('.')[0] not in forbidden_top

    # Inference classes and functions must never reference GT or scoring symbols
    inf_names = {
        'bbox_iou', 'OnlineTrackletBuilder', 'TrackletN3LTracker', 'ByteTrackN3LTracker',
        'replay_case_arm', 'run_inference_arm', 'neutral_guard_configs', '_canonical_n3l_output',
        'check_neutral_baseline_guards', 'query_summary', 'tracklet_stats_on_pack',
    }
    forbidden_tokens = {'gt', 'actors_by_tick', 'label_of', 'score_group', 'e3_scoring', 'error_counts'}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in inf_names:
            for sub in ast.walk(node):
                if isinstance(sub, ast.Name):
                    assert sub.id not in forbidden_tokens, f'Forbidden token {sub.id} in {node.name}'
                elif isinstance(sub, ast.Attribute):
                    assert sub.attr not in forbidden_tokens, f'Forbidden attr {sub.attr} in {node.name}'


# ------------------------------------------------------------------------------------------------ 6. Determinism
def test_determinism_all_arm_kinds():
    box = [100.0, 40.0, 140.0, 120.0]
    rows = []
    for t in range(12):
        xy = [0.1 * t, 0.0]
        sc = 0.22 if t in (3, 4) else 0.82
        rows.append({
            'tick': t,
            'cands': [_cand('CAM_A', 'D1', box, xy, score=sc)],
            'dets': _dets('CAM_A', [(box, sc)]),
        })
    b1 = _b1_acquire_rows(0, [0.0, 0.0], box)
    reid = L.FixedReid(3.0)
    configs = [
        {'kind': 'n3l', 'tau_show': 0.5},
        {'kind': 'tracklet', 'tau_show': 0.5, 'tspec': {'mode': 'dedup', 'decay_per_s': 0.85, 'max_age_ticks': 25}},
        {'kind': 'tracklet', 'tau_show': 0.5, 'tspec': {'mode': 'persist', 'decay_per_s': 0.85, 'max_age_ticks': 15}},
        {'kind': 'bytetrack', 'tau_show': 0.5, 'bspec': {'mode': 'drop', 'low_thresh': 0.35}},
        {'kind': 'bytetrack', 'tau_show': 0.5, 'bspec': {'mode': 'bytetrack', 'low_thresh': 0.35}},
    ]
    for cfg in configs:
        r1 = P.replay_case_arm('SYN', rows, ['CAM_A'], MINI_GRAPH, b1, _CountingSource(), reid, cfg)
        r2 = P.replay_case_arm('SYN', rows, ['CAM_A'], MINI_GRAPH, b1, _CountingSource(), reid, cfg)
        assert N.dump_bytes(r1) == N.dump_bytes(r2)
