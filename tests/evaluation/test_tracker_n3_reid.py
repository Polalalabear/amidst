"""#882 / #845: N3-L (N3 + local re-ID as provisional evidence, replaced by the cloud answer) on synthetic data
(no pack, no GT, no model, no network, no media)."""
from __future__ import annotations

import ast
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_reid as L  # noqa: E402
from test_tracker_n3 import CAMS, GRAPH, REF, Fixed, crossing  # noqa: E402


def frames(n=60):
    return [crossing(k) for k in range(n)]


def run_l(fr, source, reid, lspec=None, spec=None):
    tr = L.N3LTracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, source, spec, reid=reid, lspec=lspec)
    last = fr[-1]['tick']
    out = [tr.step3(f['tick'], f['cands'], f['dets'], last) for f in fr]
    tr.log['effective'] = tr.effective()
    return tr, out


def run_n3(fr, source, spec=None):
    tr = N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, source, spec)
    last = fr[-1]['tick']
    return tr, [tr.step3(f['tick'], f['cands'], f['dets'], last) for f in fr]


def test_arms_equal_the_preregistration():
    assert L.L_ARMS == {'N3-L': {'temp': 'all'}, 'N3-L-fill': {'temp': 'fill'}, 'N3-L-wait': {'temp': 'wait'},
                        'N3-L-stack': {'temp': 'all', 'stack': True}, 'N3-L-half': {'temp': 'all', 'temp_power': 0.5}}
    assert L.LR_CLAMP == 20.0
    assert N3.N3_PARAMS['alpha'] == 1.0 and N3.N3_PARAMS['window_ticks'] == 150     # N3 frozen
    assert N.PARAMS['tau_show'] == 0.5                                               # N1 frozen


@pytest.mark.parametrize('lspec', list(L.L_ARMS.values()))
@pytest.mark.parametrize('latency', [1.0, 3.0])
def test_a12l_temp_one_is_bitwise_n3(lspec, latency):
    fr = frames()
    _, n3 = run_n3(fr, Fixed(lr=0.05, latency=latency))
    _, nl = run_l(fr, Fixed(lr=0.05, latency=latency), L.FixedReid(20.0), dict(lspec, force_temp_one=True))
    assert N.dump_bytes(nl) == N.dump_bytes(n3)


def test_a12l_with_partial_cache_and_null_source():
    fr = frames()
    for src in (N3.NullSource(), Fixed(lr=20.0, latency=2.0, only={(5, ('CAM_A:D1',))})):
        _, n3 = run_n3(fr, src)
        _, nl = run_l(fr, src, L.FixedReid(0.05), {'temp': 'all', 'force_temp_one': True})
        assert N.dump_bytes(nl) == N.dump_bytes(n3)


def test_temp_applies_at_question_tick_before_the_cloud_arrives():
    fr = frames()
    slow = Fixed(lr=1.0, latency=20.0)                 # cloud says nothing and arrives late
    _, n3 = run_n3(fr, slow)
    tr, nl = run_l(fr, Fixed(lr=1.0, latency=20.0), L.FixedReid(0.05))
    first_q = min(t['t_e'] for t in tr.log['temp'])
    assert tr.log['temp'] and all(t['lr_temp'] == 0.05 for t in tr.log['temp'])
    # identical before the first question, different from the first question tick on (belief changed at t_e)
    assert N.dump_bytes([r for r, _ in nl[:first_q]]) == N.dump_bytes([r for r, _ in n3[:first_q]])
    assert N.dump_bytes([b for _, b in nl[first_q:first_q + 1]]) != N.dump_bytes([b for _, b in n3[first_q:first_q + 1]])


def test_cloud_replaces_temp_and_stack_multiplies():
    fr = frames()
    tr, _ = run_l(fr, Fixed(lr=8.0, latency=1.0), L.FixedReid(0.05))
    replaced = [e for e in tr.log['effective'] if e['lr_cloud'] is not None]
    assert replaced and all(e['lr_effective'] == 8.0 for e in replaced)
    assert not L.check_a14({'CASE': {'log': tr.log}}, stack=False)
    tr2, _ = run_l(fr, Fixed(lr=8.0, latency=1.0), L.FixedReid(0.05), {'temp': 'all', 'stack': True})
    assert all(e['lr_effective'] == pytest.approx(0.4) for e in tr2.log['effective'] if e['lr_cloud'] is not None)
    assert not L.check_a14({'CASE': {'log': tr2.log}}, stack=True)


KEY = (5, ('CAM_A:D1',))


def _beliefs(out):
    return [N.dump_bytes(b) for _, b in out]


def test_replay_withdraws_temp_from_the_belief():
    """Non-neutral LRs on one key (temp 0.05, cloud 8, wait mode so no other question carries evidence): the belief differs from N3's
    while the cloud answer is in flight and equals N3's from the arrival tick on (LR_temp withdrawn by the replay)."""
    fr = frames()
    _, n3 = run_n3(fr, Fixed(lr=8.0, latency=2.0, only={KEY}))
    tr, nl = run_l(fr, Fixed(lr=8.0, latency=2.0, only={KEY}), L.FixedReid(0.05), {'temp': 'wait'})
    assert len(tr.log['temp']) == 1 and tr.log['temp'][0]['t_e'] == 5
    t_a = tr.log['temp'][0]['t_a']
    assert t_a == 15 and tr.log['replays'] >= 1
    b3, bl = _beliefs(n3), _beliefs(nl)
    assert b3[:5] == bl[:5]
    assert b3[5] != bl[5]                                  # LR_temp acts at the question tick
    assert b3[t_a:] == bl[t_a:]                            # withdrawn: from the arrival tick on, the belief is N3's
    assert not L.check_a14({'CASE': {'log': tr.log}}, stack=False)


def test_withdraw_test_fails_without_the_replay(monkeypatch):
    """Power check of the test above: with the replay disabled, the belief at the arrival tick is no longer N3's."""
    fr = frames()
    _, n3 = run_n3(fr, Fixed(lr=8.0, latency=2.0, only={KEY}))
    monkeypatch.setattr(L.N3LTracker, '_replay', lambda self, start, end: None)
    tr, nl = run_l(fr, Fixed(lr=8.0, latency=2.0, only={KEY}), L.FixedReid(0.05), {'temp': 'wait'})
    t_a = tr.log['temp'][0]['t_a']
    assert _beliefs(n3)[t_a] != _beliefs(nl)[t_a]


def test_same_tick_arrival_is_legal_and_cloud_wins():
    """Zero latency (t_a == t_e): A14 accepts it and, with a cloud answer for every question, N3-L equals N3 bit for bit."""
    fr = frames()
    _, n3 = run_n3(fr, Fixed(lr=8.0, latency=2.0), {'latency': 'zero'})
    tr, nl = run_l(fr, Fixed(lr=8.0, latency=2.0), L.FixedReid(0.05), spec={'latency': 'zero'})
    assert tr.log['temp'] and all(t['t_a'] == t['t_e'] for t in tr.log['temp'])
    assert not L.check_a14({'CASE': {'log': tr.log}}, stack=False)
    assert N.dump_bytes(nl) == N.dump_bytes(n3)


def test_duplicate_evidence_is_rejected():
    tr = L.N3LTracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, N3.NullSource(), None, reid=L.FixedReid(2.0))
    k = ('CAM_A:D1',)
    assert tr._accept([{'t_e': 5, 'members': k, 'lr': 2.0, 'temp': True, 't_a': 5}], 5) == 5
    assert tr._accept([{'t_e': 5, 'members': k, 'lr': 8.0, 't_a': 9}], 9) == 5      # cloud replacing temp is the design
    with pytest.raises(RuntimeError):
        tr._accept([{'t_e': 5, 'members': k, 'lr': 3.0, 'temp': True, 't_a': 5}], 5)
    # a duplicate cloud answer follows N3: not stored, counted, and None when nothing new (no replay)
    assert tr._accept([{'t_e': 5, 'members': k, 'lr': 3.0, 't_a': 9}], 9) is None
    assert tr.log['duplicates'] == 1 and tr.arrived[5][k] == 8.0
    # temp next to a duplicate cloud answer: the temp still counts as new
    assert tr._accept([{'t_e': 5, 'members': k, 'lr': 3.0, 't_a': 9},
                       {'t_e': 10, 'members': k, 'lr': 2.0, 'temp': True, 't_a': 10}], 10) == 10


def test_provisional_evidence_stays_out_of_n3_acceptance_record():
    """With the current tracker_n3 (A10 from the acceptance record): N3-L runs with non-neutral provisional LRs pass A10 and A14, and
    only cloud answers are in ``accepted``."""
    fr = frames()
    src = Fixed(lr=8.0, latency=2.0, only={KEY, (10, ('CAM_A:D1',))})
    tr, nl = run_l(fr, src, L.FixedReid(0.05))
    doc = {'CASE': {'log': tr.log, 'rows': [r for r, _ in nl]}}
    assert tr.log['temp'] and tr.log['accepted']
    assert len(tr.log['accepted']) == sum(q['status'] == 'ANSWERED' for q in tr.log['queries'])
    assert not N3.check_causal(doc) and not L.check_a14(doc, stack=False)


def test_naive_override_fails_the_gates(monkeypatch):
    """Counter-example: routing provisional LRs through N3's ``_accept`` (the old interface's behaviour) puts them in the acceptance
    record, and A10 must fail."""
    def naive(self, items, now):
        for it in items:
            if it.get('temp'):
                it = dict(it, t_a=now)
            N3.N3Tracker._accept(self, [it], now)
        return min(it['t_e'] for it in items)
    monkeypatch.setattr(L.N3LTracker, '_accept', naive)
    fr = frames()
    tr, nl = run_l(fr, Fixed(lr=8.0, latency=2.0, only={KEY}), L.FixedReid(0.05))
    assert N3.check_causal({'CASE': {'log': tr.log, 'rows': [r for r, _ in nl]}})


def test_modes_select_questions():
    fr = frames()
    only = {(5, ('CAM_A:D1',))}
    tr_fill, _ = run_l(fr, Fixed(lr=1.0, latency=1.0, only=only), L.FixedReid(2.0), {'temp': 'fill'})
    assert tr_fill.log['temp'] and all(t['cloud_status'] == 'NOT_CACHED' for t in tr_fill.log['temp'])
    tr_wait, _ = run_l(fr, Fixed(lr=1.0, latency=1.0, only=only), L.FixedReid(2.0), {'temp': 'wait'})
    assert tr_wait.log['temp'] and all(t['cloud_status'] in L.CACHE_HIT for t in tr_wait.log['temp'])
    tr_none, _ = run_l(fr, Fixed(lr=1.0, latency=1.0), L.FixedReid(None))
    assert not tr_none.log['temp'] and any(q.get('temp_status') == 'NO_REID' for q in tr_none.log['queries'])


def test_half_power():
    tr, _ = run_l(frames(), N3.NullSource(), L.FixedReid(16.0), {'temp': 'all', 'temp_power': 0.5})
    assert tr.log['temp'] and all(t['lr_temp'] == 4.0 for t in tr.log['temp'])


def test_reid_scores_whitelist_clamp_and_inference_side(tmp_path):
    fields = ['hue_sim', 'backpack', 'badge', 'cos', 'L_hue', 'L_bp', 'L_bd', 'L_reid', 'red_ratio']
    doc = {'schema': 'amidst.tracker-n6.scores.v1', 'gt_read': False, 'det_fields': fields,
           'cases': {'C': {'dets': {'5|CAM_A|D1': [0] * 7 + [10.0, 0], '5|CAM_A|D2': [0] * 7 + [-10.0, 0], '5|CAM_A|D3': [0] * 7 + [None, 0],
                                    '5|CAM_A|D4': [0] * 7 + [1.0, 0]}, 'reference': {'secret': 'ignored'}, 'family': 'F'}}}
    p = tmp_path / 's.json'
    p.write_text(json.dumps(doc))
    r = L.ReidScores(p)
    rep = lambda d: {'camera_id': 'CAM_A', 'detection_id': d, 'box': [0, 0, 1, 1]}  # noqa: E731
    assert r.lr('C', 5, rep('D1')) == 20.0 and r.lr('C', 5, rep('D2')) == 1 / 20
    assert r.lr('C', 5, rep('D3')) is None and r.lr('C', 5, rep('D9')) is None
    assert r.lr('C', 5, rep('D4')) == pytest.approx(math.e)
    assert set(vars(r)) == {'sha256', 'L'}
    p.write_text(json.dumps(doc)[:-3].replace('"5|CAM_A|D4"', '"5|CAM_A|D1"') + json.dumps(doc)[-3:])
    with pytest.raises(SystemExit):
        L.ReidScores(p)                                          # one detection with two scores: rejected at the input boundary
    doc['gt_read'] = True
    p.write_text(json.dumps(doc))
    with pytest.raises(SystemExit):
        L.ReidScores(p)


def test_inference_side_imports_no_gt_scoring_or_network():
    tree = ast.parse((ROOT / 'scripts/evaluation/tracker_n3_reid.py').read_text())
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add(node.module or '')
    banned = {'tracker_stage0', 'e3_scoring', 'tracker_n6_eval', 'tracker_n5_cloud_eval', 'tracker_n3_eval', 'tracker_n1_eval',
              'e8_score', 'openai_post', 'requests', 'urllib', 'http', 'socket'}
    assert not {m for m in mods if any(m == b or m.startswith(b + '.') or m.endswith('.' + b) for b in banned)}
    assert not any('api_budget' in m or 'e3_f4' in m for m in mods)
    assert '--gt-dir' not in (ROOT / 'scripts/evaluation/tracker_n3_reid.py').read_text()
