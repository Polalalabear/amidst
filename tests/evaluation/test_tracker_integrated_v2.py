"""Unit tests for #939 Integrated v2 combined tracker (DT soft prior + PropB latency + fixed-lag smoothing)."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts/evaluation'))

import tracker_integrated_v2 as V2  # noqa: E402


def test_gt_isolation_ast():
    tree = ast.parse((ROOT / 'scripts/evaluation/tracker_integrated_v2.py').read_text('utf-8'))
    top_imports = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            top_imports.update(a.name.split('.')[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            top_imports.add(node.module.split('.')[0])
    for forbidden in ('tracker_stage0', 'tracker_n1_eval', 'tracker_n6_eval', 'e3_scoring'):
        assert forbidden not in top_imports


def test_dt_soft_prior_never_hard_zeros():
    graph = {
        'cameras': [{'camera_id': 'C1'}, {'camera_id': 'C2'}, {'camera_id': 'C3'}],
        'transitions': [{'from_camera_id': 'C1', 'to_camera_id': 'C2'}],
    }
    hops = V2.camera_hops(graph)
    a1 = V2.Anchor(0, (0.0, 0.0), ('C1',))
    a_far = V2.Anchor(1, (100.0, 100.0), ('C3',))
    w = V2.transition_weight(hops, a1, a_far, dt_s=0.2)
    assert w >= V2.ESCAPE_FLOOR > 0.0


def test_backward_smooth_window_propagates_and_normalizes():
    obs0 = [{'xy': [0.0, 0.0]}, {'xy': [5.0, 5.0]}]
    obs1 = [{'xy': [0.2, 0.0]}, {'xy': [5.1, 5.0]}]
    marginals = [([0.25, 0.25], obs0), ([0.90, 0.05], obs1)]
    sm = V2._backward_smooth_window(marginals, decay=0.70)
    assert sm[0][0] > 0.25
    assert sum(sm[0]) <= 1.0 + 1e-9
    assert sm[1] == [0.90, 0.05]


def test_propb_scaled_source_scales_latencies():
    class Dummy:
        def lookup(self, c, t, m):
            return {'valid': True, 'lr': 3.0, 'latencies_s': [10.0], 'orders': [{'valid': True, 'api_s': 10.0}]}

    s = V2.PropBScaledSource(Dummy(), scale=0.25)
    got = s.lookup('C', 0, ('x',))
    assert got['latencies_s'] == [2.5]
    assert got['orders'][0]['api_s'] == 2.5
