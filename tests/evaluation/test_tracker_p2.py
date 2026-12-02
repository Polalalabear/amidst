"""#886 / #845: P2 (answers carried along the observation track) on synthetic data (no pack, no GT, no model, no network, no media).

Every gate of the preregistration (section 6) has a positive test and a counterexample: a test that fails when the condition is wrong."""
from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_p2 as P2  # noqa: E402
import tracker_p2_eval as EV  # noqa: E402
from amidst.evaluation import e3_scoring as E3S  # noqa: E402

PREREG = ROOT / 'docs' / 'evaluation' / 'TRACKER_P2_CONTINUATION_20261201.md'
PREREG_SHA256 = '9e5f91029878c5a1594c7c775be4314a940a35e38838c22d9c6e0011b6c1b948'
P = dict(N.PARAMS)
CAMS = ['CAM_A', 'CAM_B', 'CAM_C']
GRAPH = {'cameras': [{'camera_id': c} for c in CAMS],
         'transitions': [{'from_camera_id': 'CAM_A', 'to_camera_id': 'CAM_B'}, {'from_camera_id': 'CAM_B', 'to_camera_id': 'CAM_C'}]}
REF = {'tick': 0, 'camera_id': 'CAM_A', 'box': [10.0, 10.0, 20.0, 40.0]}
P2K = dict(P2.P2_PARAMS)


def dump(x):
    return N.dump_bytes(x)


def frame(*people, tick=0):
    cands, dets, count = [], {c: [] for c in CAMS}, {}
    for cam, xy in people:
        count[cam] = count.get(cam, 0) + 1
        did = f'D{count[cam]}'
        cands.append({'camera_id': cam, 'detection_id': did, 'ground_xy': list(xy), 'score': 0.9, 'colors': ['red'],
                      'box': [10.0, 10.0, 20.0, 40.0]})
        dets[cam].append({'bbox': [10.0 + count[cam], 10.0, 20.0, 40.0 + 2 * count[cam]], 'color': 'red', 'score': 0.9})
    return {'tick': tick, 'cands': cands, 'dets': dets}


class Fixed:
    """Answers every question with the same LR and latency (or only the keys in ``only``)."""
    name = 'fixed'

    def __init__(self, lr=20.0, latency=1.0, only=None):
        self.lr, self.latency, self.only = lr, latency, only

    def lookup(self, case_id, tick, members):
        if self.only is not None and (tick, members) not in self.only:
            return None
        return {'valid': True, 'lr': self.lr, 'lr_raw': self.lr, 'class': 'SAME_HIGH', 'latencies_s': [self.latency, self.latency / 2]}


def obs(x, y, color='red', cam='CAM_A', did='D1'):
    return {'xy': [x, y], 'color': color, 'members': [{'camera_id': cam, 'detection_id': did, 'score': 0.9, 'ground_xy': [x, y]}]}


def key(cam='CAM_A', did='D1'):
    return (f'{cam}:{did}',)


def bare(p2=None, n_ticks=0):
    """A tracker on which only the carry geometry is exercised: observations by tick and accepted answers are set by hand."""
    return P2.P2Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, N3.NullSource(), None, p2=dict(P2K, **(p2 or {})))


def line_track(positions, tr=None, lr0=20.0, p2=None):
    """Observation ``D1`` at each tick of ``positions`` (list of (x, y) or None for no observation); one answer at tick 0."""
    tr = tr or bare(p2)
    for u, xy in enumerate(positions):
        tr.obs_at[u] = [] if xy is None else [obs(*xy)]
    tr.arrived = {0: {key(): lr0}}
    return tr


def carry_at(tr, u, fresh=None):
    vec, _ = tr._carry_vector(u, tr.obs_at[u], fresh or {})
    return vec


# ------------------------------------------------------------------------------------------------ preregistration
def prereg_blocks(text: str) -> list:
    return [json.loads(b) for b in re.findall(r'```json\n(.*?)\n```', text, re.S)]


def frozen_prefix_sha(text: str) -> str:
    return hashlib.sha256(text.split('\n<!-- RESULTS BELOW -->')[0].encode()).hexdigest()


def test_params_equal_the_preregistration_block():
    blocks = prereg_blocks(PREREG.read_text())
    assert blocks[0] == P2.P2_PARAMS and blocks[1] == EV.CRITERIA
    for k, v in P2.P2_PARAMS.items():                       # counterexample: a changed value must not compare equal
        changed = dict(P2.P2_PARAMS, **{k: (not v) if isinstance(v, bool) else v + 1})
        assert changed != blocks[0]
    assert dict(EV.CRITERIA, swap_rate_max=0.2) != blocks[1]


def test_preregistration_text_before_the_results_marker_is_frozen():
    text = PREREG.read_text()
    assert frozen_prefix_sha(text) == PREREG_SHA256
    assert frozen_prefix_sha(text.replace('k_ticks', 'k_tick', 1)) != PREREG_SHA256          # counterexample: any edit is detected
    assert frozen_prefix_sha(text + '\n<!-- RESULTS BELOW -->\nresults') == PREREG_SHA256      # results appended after the marker are allowed


def test_frozen_inference_files_have_the_preregistered_hashes():
    assert EV.frozen_hashes() == EV.FROZEN_SHA256
    assert dict(EV.FROZEN_SHA256, **{'scripts/evaluation/tracker_n3.py': '0' * 64}) != EV.frozen_hashes()


# ------------------------------------------------------------------------------------------------ the observation link (2.3)
def test_link_requires_same_colour():
    prev, cur = [obs(0, 0, 'red')], [obs(0.2, 0, 'blue')]
    assert P2.link(prev, 0, cur, P2K) == (None, 'COLOR')
    assert P2.link(prev, 0, [obs(0.2, 0, 'red')], P2K) == (0, 'OK')


def test_link_gate():
    prev = [obs(0, 0)]
    assert P2.link(prev, 0, [obs(1.5, 0)], P2K) == (0, 'OK')                      # on the gate
    assert P2.link(prev, 0, [obs(1.51, 0)], P2K) == (None, 'GATE')
    assert P2.link(prev, 0, [], P2K) == (None, 'NO_LINK')


def test_link_needs_unique_nearest_margin():
    prev = [obs(0, 0)]
    far = [obs(0.3, 0, did='D1'), obs(0.6, 0, did='D2')]                           # second nearest exactly 2 x the nearest
    assert P2.link(prev, 0, far, P2K) == (0, 'OK')
    close = [obs(0.3, 0, did='D1'), obs(0.59, 0, did='D2')]
    assert P2.link(prev, 0, close, P2K) == (None, 'AMBIGUOUS')
    tie = [obs(0.3, 0, did='D1'), obs(-0.3, 0, did='D2')]
    assert P2.link(prev, 0, tie, P2K) == (None, 'AMBIGUOUS')


def test_link_needs_mutual_nearest():
    prev = [obs(0, 0, did='D1'), obs(0.5, 0, did='D2')]
    cur = [obs(0.4, 0)]                                                            # nearest to D1 (0.4) but D2 of the previous tick is closer (0.1)
    assert P2.link(prev, 0, cur, P2K) == (None, 'NOT_MUTUAL')
    assert P2.link(prev, 1, cur, P2K) == (0, 'OK')
    assert P2.link([obs(0, 0, did='D1'), obs(5.0, 0, did='D2')], 0, cur, P2K) == (0, 'OK')


# ------------------------------------------------------------------------------------------------ the carry (2.2, 2.3)
def test_carry_is_tempered_capped_and_monotone():
    tr = line_track([(0.0 + 0.1 * u, 0.0) for u in range(12)])
    vals = [carry_at(tr, u)[0] for u in range(1, 11)]
    assert vals == [pytest.approx(5.0 ** (0.9 ** u)) for u in range(1, 11)]
    assert all(a > b > 1.0 for a, b in zip(vals, vals[1:])) and max(vals) <= P2K['lr_cap']
    huge = line_track([(0.0, 0.0)] * 3, lr0=1e6)
    assert carry_at(huge, 1)[0] <= P2K['lr_cap'] ** (P2K['rho_per_tick'])
    assert P2.carry_factor(20.0, 1, P2K) < N3.N3_PARAMS['alpha'] * 20.0              # never as strong as a fresh answer


def test_chain_ends_at_age_k_exact_boundary():
    tr = line_track([(0.0, 0.0)] * 14)
    assert 0 in carry_at(tr, 10) and carry_at(tr, 11) == {}                          # age k = 10 is applied, age 11 is not
    longer = line_track([(0.0, 0.0)] * 14, p2={'k_ticks': 11})
    assert 0 in carry_at(longer, 11)                                                # counterexample: a larger k moves the boundary
    off = line_track([(0.0, 0.0)] * 14, p2={'k_ticks': 0})
    assert carry_at(off, 1) == {}


def test_chain_does_not_bridge_a_missing_tick():
    cont = line_track([(0.0, 0.0)] * 6)
    assert 0 in carry_at(cont, 5)
    gap = line_track([(0.0, 0.0), (0.0, 0.0), None, (0.0, 0.0), (0.0, 0.0), (0.0, 0.0)])
    assert 0 in carry_at(gap, 1) and carry_at(gap, 3) == {} and carry_at(gap, 5) == {}   # nobody at tick 2: the track ends for good


def test_a_second_person_next_to_the_target_ends_the_track_and_only_a_clear_gap_keeps_it():
    clear = line_track([(0.0, 0.0), (0.1, 0.0)])
    clear.obs_at[1] = [obs(0.1, 0.0, did='D1'), obs(1.2, 0.0, did='D2')]
    assert carry_at(clear, 1) != {}
    crowded = line_track([(0.0, 0.0), (0.1, 0.0)])
    crowded.obs_at[1] = [obs(0.1, 0.0, did='D1'), obs(0.15, 0.0, did='D2')]
    assert carry_at(crowded, 1) == {}


def test_fresh_answer_supersedes_carry():
    tr = line_track([(0.0, 0.0)] * 6)
    tr.arrived[3] = {key(): 1 / 20}                                                  # a new answer on the same person at tick 3
    assert carry_at(tr, 2)[0] > 1.0
    assert carry_at(tr, 3, fresh={0: 1 / 20}) == {}                                  # the carry of tick 0 gives way at the fresh tick ...
    after = carry_at(tr, 4)
    assert after[0] == pytest.approx((1 / 5.0) ** (0.9 ** 1))                        # ... and the new answer's own track continues
    vec, _ = tr._carry_vector(4, tr.obs_at[4], {})
    assert vec[0] < 1.0                                                              # (counterexample: the old positive carry is gone)


def test_a_later_answer_on_the_same_person_ends_the_old_track_even_when_it_carries_nothing():
    """S3 across ticks, not hidden by S4: a new answer with LR 1 (no carry of its own) or a negative one under P2-pos must still end the
    track of tick 0; without S3 the old positive carry would reappear at tick 4."""
    for p2, lr in ((None, 1.0), (P2.SENSITIVITY['P2-pos'], 1 / 20)):
        tr = line_track([(0.0, 0.0)] * 6, p2=p2)
        assert carry_at(tr, 2)[0] > 1.0                                              # before the new answer the old track acts
        tr.arrived[3] = {key(): lr}
        assert carry_at(tr, 4) == {}
        assert carry_at(tr, 5) == {}


def test_newer_evidence_wins_on_the_same_successor():
    # S4 is guaranteed twice over: mutual nearest keeps two tracks from sharing a successor, and a newer answer on the person's observation
    # (S3) ends the older track. So the rule 'newest wins' can only be observed through its consequence, which this test pins.
    tr = line_track([(0.0, 0.0)] * 8)
    tr.arrived[2] = {key(): 1 / 20}
    tr.log['accepted'] = []
    vec = carry_at(tr, 5)
    assert vec[0] < 1.0                                                              # the answer of tick 2 (newer) wins over tick 0
    tr2 = line_track([(0.0, 0.0)] * 8)
    assert carry_at(tr2, 5)[0] > 1.0                                                 # without the newer answer the older one acts


def test_negative_carry_symmetric_and_pos_only_arm_drops_it():
    neg = line_track([(0.0, 0.0)] * 4, lr0=1 / 20)
    assert carry_at(neg, 1)[0] == pytest.approx(1 / P2.carry_factor(20.0, 1, P2K))
    pos_only = line_track([(0.0, 0.0)] * 4, lr0=1 / 20, p2=P2.SENSITIVITY['P2-pos'])
    assert carry_at(pos_only, 1) == {}
    assert carry_at(line_track([(0.0, 0.0)] * 4, p2=P2.SENSITIVITY['P2-pos']), 1)[0] > 1.0
    assert carry_at(line_track([(0.0, 0.0)] * 4, lr0=1.0), 1) == {}                  # LR 1 is no evidence


def test_wrong_answer_carry_is_bounded_and_overridden():
    """An answer that points at the wrong person is carried for at most k ticks with at most the cap, and a correct fresh answer wins."""
    tr = line_track([(0.0, 0.0)] * 30)
    assert max(carry_at(tr, u).get(0, 1.0) for u in range(1, 11)) <= P2K['lr_cap']
    assert all(carry_at(tr, u) == {} for u in range(11, 30))
    tr.arrived[5] = {key(): 1 / 20}
    assert carry_at(tr, 6)[0] < 1.0
    stronger = line_track([(0.0, 0.0)] * 30, p2={'lr_cap': 100.0, 'k_ticks': 40})            # counterexample: loosening the bounds shows
    assert carry_at(stronger, 5)[0] > P2K['lr_cap'] and carry_at(stronger, 25)[0] > 1.0     # up here, so the bounds above are real


# ------------------------------------------------------------------------------------------------ scenes through the whole tracker
def ambiguous_frames(n=24):
    first = frame(('CAM_A', (0.0, 0.0)), ('CAM_B', (4.0, 0.0)), ('CAM_C', (8.0, 0.0)), tick=0)
    return [first] + [frame(('CAM_A', (0.0, 0.0)), tick=k) for k in range(1, n)]


def squeeze(tr):
    for t in tr.tracks:
        t.mu[:2] = (0.0, 0.0)
        t.mu[2:] = (0.0, 0.0)
        t.P = np.diag([1.0, 1.0, 1.0, 1.0])


def stepped(frames, maker):
    tr = maker()
    out = []
    for f in frames:
        out.append(tr.step3(f['tick'], f['cands'], f['dets'], frames[-1]['tick']))
        if f['tick'] == 0:
            squeeze(tr)
            tr.snaps[0] = tr._snapshot()
    return tr, out


def n3_maker(source, spec=None):
    return lambda: N3.N3Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, source, spec)


def p2_maker(source, spec=None, p2=None):
    return lambda: P2.P2Tracker('CASE', CAMS, GRAPH, (0, [0.0, 0.0]), REF, source, spec, p2=dict(P2K, **(p2 or {})))


def test_k0_reproduces_n3_rows_beliefs_and_logs():
    frames = ambiguous_frames()
    for src, spec in ((N3.NullSource(), {}), (N3.MockSource(), {}), (Fixed(latency=1.0), {}), (Fixed(latency=0.0), {'latency': 'zero'})):
        _, a = stepped(frames, p2_maker(src, spec, {'k_ticks': 0}))
        tr, b = stepped(frames, n3_maker(src, spec))
        assert dump(a) == dump(b)


def test_g1_comparator_detects_an_acting_carry():
    """Counterexample of G1: in a scene where the carry acts, the same comparison must report a difference."""
    frames = ambiguous_frames()
    _, a = stepped(frames, p2_maker(Fixed(lr=4.0, latency=0.0), {'latency': 'zero'}))      # LR 4: N3 loses the target between the questions
    _, b = stepped(frames, n3_maker(Fixed(lr=4.0, latency=0.0), {'latency': 'zero'}))
    assert dump(a) != dump(b)
    shown = lambda out: [r['tracking']['box'] is not None for r, _ in out]
    assert sum(shown(a)) > sum(shown(b))                                              # the carry shows the target between the questions


def test_lr_one_with_carry_reproduces_n1():
    frames = ambiguous_frames()
    n1 = N.N1Tracker(CAMS, GRAPH, (0, [0.0, 0.0]), P)
    ref = []
    for f in frames:
        ref.append(n1.step(f['tick'], f['cands'], f['dets']))
        if f['tick'] == 0:
            squeeze(n1)
    for spec in ({}, {'latency': 'zero'}):
        tr, out = stepped(frames, p2_maker(N3.MockSource(lr_one=True), dict(spec, force_lr_one=True)))
        assert dump(out) == dump(ref) and tr.log['carry'] == []


def test_carry_does_not_rewrite_rows_before_arrival():
    frames = ambiguous_frames()
    late, ontime = Fixed(lr=4.0, latency=2.0), Fixed(lr=4.0, latency=0.0)
    _, a = stepped(frames, p2_maker(late))
    _, off = stepped(frames, p2_maker(late, p2={'k_ticks': 0}))
    arrival = 5 + 10
    assert dump([r for r, _ in a[:arrival]]) == dump([r for r, _ in off[:arrival]])             # nothing written before the arrival changes
    _, b = stepped(frames, p2_maker(ontime, {'latency': 'zero'}))
    _, boff = stepped(frames, p2_maker(ontime, {'latency': 'zero'}, {'k_ticks': 0}))
    assert dump([r for r, _ in b[5:12]]) != dump([r for r, _ in boff[5:12]])                    # counterexample: on time, the same carry acts


def test_carry_in_replay_equals_the_zero_latency_belief_after_all_arrivals():
    frames = ambiguous_frames(40)

    class PerTick(Fixed):
        def lookup(self, case_id, tick, members):
            return {'valid': True, 'lr': 20.0, 'lr_raw': 20.0, 'class': 'SAME_HIGH', 'latencies_s': [{5: 4.0, 10: 1.0, 15: 2.0}[tick]]} \
                if tick in (5, 10, 15) else None
    tr, late = stepped(frames, p2_maker(PerTick()))
    _, zero = stepped(frames, p2_maker(PerTick(), {'latency': 'zero'}))
    assert tr.log['replays'] >= 2
    horizon = 15 + 10 + 11
    assert dump([b for _, b in late[horizon:]]) == dump([b for _, b in zero[horizon:]])
    assert N3.check_causal({'C': {'log': tr.log, 'rows': [r for r, _ in late]}}) == [] and P2.check_carry_causal({'C': {'log': tr.log}}) == []


def test_carry_causality_check_flags_a_carry_before_its_answer_arrived():
    log = {'accepted': [{'at': 10, 't_e': 5, 'members': ['CAM_A:D1'], 't_a': 10}],
           'carry': [[11, 5, ['CAM_A:D1'], 6, 3.0, ['CAM_A:D1']]]}
    assert P2.check_carry_causal({'C': {'log': log}}) == []
    early = json.loads(json.dumps(log)); early['carry'][0][0] = 9; early['carry'][0][3] = 4
    unknown = json.loads(json.dumps(log)); unknown['carry'][0][2] = ['CAM_B:D9']
    badage = json.loads(json.dumps(log)); badage['carry'][0][3] = 2
    for bad, code in ((early, 'A14_CARRY_BEFORE_ARRIVAL'), (unknown, 'A14_CARRY_BEFORE_ARRIVAL'), (badage, 'A14_CARRY_AGE')):
        assert any(x.startswith(code) for x in P2.check_carry_causal({'C': {'log': bad}}))


def test_deterministic_with_carry():
    frames = ambiguous_frames(30)
    a = stepped(frames, p2_maker(N3.MockSource()))[1]
    b = stepped(frames, p2_maker(N3.MockSource()))[1]
    assert dump(a) == dump(b)


def test_carry_records_come_from_the_rows_written_not_from_replays():
    frames = ambiguous_frames(30)
    tr, out = stepped(frames, p2_maker(Fixed(latency=1.0)))
    ticks = [r[0] for r in tr.log['carry']]
    assert ticks == sorted(ticks) and len(ticks) == len(set(zip(ticks, [r[1] for r in tr.log['carry']])))
    assert all(t <= frames[-1]['tick'] for t in ticks) and tr.log['replays'] > 0


# ------------------------------------------------------------------------------------------------ isolation, 0 USD
BANNED_IMPORTS = ('tracker_stage0', 'tracker_n6_eval', 'tracker_n1_eval', 'tracker_n3_eval', 'tracker_n5_cloud', 'tracker_p2_eval', 'e3_f4',
                  'e3_scoring', 'e6_verdict', 'e8_score', 'e8_handoff', 'e8b', 'scoring_bridge', 'api_budget', 'openai', 'urllib',
                  'requests', 'http')
BANNED_STRINGS = ('gt-boxes', 'a-log', 'ground_truth', 'label_of')


def isolation_violations(source: str) -> list[str]:
    tree = ast.parse(source)
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    bad = [m for m in imported if any(b in m for b in BANNED_IMPORTS)]
    docstrings = {ast.get_docstring(n, clean=False) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))}
    strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    bad += [s for s in strings if s not in docstrings and any(b in s.lower() for b in BANNED_STRINGS)]
    bad += [n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id in ('label_of', 'gt_actors')]
    bad += [n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in ('label_of', 'OracleSource')]
    return bad


def test_inference_module_imports_nothing_banned():
    assert isolation_violations((ROOT / 'scripts' / 'evaluation' / 'tracker_p2.py').read_text()) == []


def test_import_checker_flags_banned_sources():
    for src in ('import tracker_n6_eval', 'from tracker_stage0 import x', 'import urllib.request', 'from openai import OpenAI',
                'x = open("gt-boxes.json")', 'import tracker_n3_eval as E; E.OracleSource', 'def f(S):\n    return label_of(S, {}, "a", [])'):
        assert isolation_violations(src), src
    assert isolation_violations('import math\nimport tracker_n3 as N3\n') == []


def test_carry_is_a_function_of_observations_and_answers_only():
    """The same accepted answers and observations give the same rows whatever produced the answers (a source with a GT-like side field
    behaves exactly like one without it): the carry reads only ``members -> LR``."""
    frames = ambiguous_frames(26)

    class Labelled(Fixed):
        def lookup(self, case_id, tick, members):
            r = super().lookup(case_id, tick, members)
            return None if r is None else dict(r, label='T', gt='secret')
    _, plain = stepped(frames, p2_maker(Fixed(latency=0.0), {'latency': 'zero'}))
    _, labelled = stepped(frames, p2_maker(Labelled(latency=0.0), {'latency': 'zero'}))
    assert dump(plain) == dump(labelled)
    assert 'gt' not in json.dumps(P2.P2Tracker.__dict__.keys().__repr__())


def test_no_network_or_apiguard_import_and_the_program_never_reads_the_ledger():
    src = (ROOT / 'scripts' / 'evaluation' / 'tracker_p2.py').read_text()
    assert isolation_violations(src) == [] and 'api_usage' not in src and 'ApiGuard' not in src
    assert isolation_violations('from amidst.q1q5.api_budget import ApiGuard')                  # counterexample of the checker


def test_nothing_under_src_or_the_demo_imports_p2():
    hits = [p for p in (ROOT / 'src').rglob('*.py') if 'tracker_p2' in p.read_text()]
    serve = ROOT / 'scripts' / 'serve_demo_integration.py'
    assert hits == [] and (not serve.is_file() or 'tracker_p2' not in serve.read_text())


# ------------------------------------------------------------------------------------------------ the oracle uses only availability and latency
def write_cache(tmp: Path, lr_value: float, p_same: float, latency_a: float = 8.0, valid=True):
    pairs = {'gt_read': False, 'pairs': [{'pair_id': 'E|C1|5|0', 'set': 'E', 'case_id': 'C1', 'tick': 5, 'members': ['CAM_A:D1']},
                                         {'pair_id': 'E|C1|10|0', 'set': 'E', 'case_id': 'C1', 'tick': 10, 'members': ['CAM_A:D1']}]}
    answers = [{'pair_id': 'E|C1|5|0', 'order': 0, 'status': 'VALID' if valid else 'ERROR', 'api_s': latency_a},
               {'pair_id': 'E|C1|5|0', 'order': 1, 'status': 'VALID', 'api_s': 12.5},
               {'pair_id': 'E|C1|10|0', 'order': 0, 'status': 'VALID', 'api_s': 3.0},
               {'pair_id': 'E|C1|10|0', 'order': 1, 'status': 'VALID', 'api_s': 3.5}]
    apply = {'gt_read': False, 'missing_answers': 0, 'pairs': {
        'E|C1|5|0': {'p_same': p_same, 'class': 'SAME_HIGH', 'lr': lr_value, 'lr_raw': lr_value},
        'E|C1|10|0': {'p_same': p_same, 'class': 'SAME_LOW', 'lr': lr_value, 'lr_raw': lr_value}}}
    (tmp / 'pairs.json').write_text(json.dumps(pairs))
    (tmp / 'answers.jsonl').write_text('\n'.join(json.dumps(a) for a in answers) + '\n')
    apply['inputs'] = {'pairs_sha256': N3.sha_bytes((tmp / 'pairs.json').read_bytes()),
                       'answers_sha256': N3.sha_bytes((tmp / 'answers.jsonl').read_bytes())}
    (tmp / 'apply.json').write_text(json.dumps(apply))


def oracle_lookup(cache_dir):
    class S:
        @staticmethod
        def judge_box(box, body, size):
            hit = box == body
            return {'primary': hit, 'iou': 1.0 if hit else 0.0, 'center_in': hit}
    import tracker_n3_eval as N3E
    f = frame(('CAM_A', (0.0, 0.0)), tick=5)
    actors = {'C1': {5: {'T': {'present': True, 'gt_visible': ['CAM_A'], 'gt_boxes': {'CAM_A': f['dets']['CAM_A'][0]['bbox']}}}}}
    src = N3E.OracleSource(S, actors, {'C1': {5: f, 10: f}}, N3.CacheSource(cache_dir))
    return [src.lookup('C1', 5, ('CAM_A:D1',)), src.lookup('C1', 10, ('CAM_A:D1',)), src.lookup('C1', 15, ('CAM_A:D1',))]


def write_cache_v2(tmp: Path, *, lr_value=6.5, p_same=0.9, status=('VALID', 'VALID'), api_s=(8.0, 12.5), cls='SAME_HIGH'):
    """Tick 5 pair: both orders' status and latency, the answer content (p_same, lr) are separate knobs."""
    pairs = {'gt_read': False, 'pairs': [{'pair_id': 'E|C1|5|0', 'set': 'E', 'case_id': 'C1', 'tick': 5, 'members': ['CAM_A:D1']}]}
    answers = [{'pair_id': 'E|C1|5|0', 'order': o, 'status': status[o], 'api_s': api_s[o]} for o in (0, 1)]
    apply = {'gt_read': False, 'missing_answers': 0, 'pairs': {'E|C1|5|0': {'p_same': p_same, 'class': cls, 'lr': lr_value,
                                                                         'lr_raw': lr_value}}}
    (tmp / 'pairs.json').write_text(json.dumps(pairs))
    (tmp / 'answers.jsonl').write_text('\n'.join(json.dumps(a) for a in answers) + '\n')
    apply['inputs'] = {'pairs_sha256': N3.sha_bytes((tmp / 'pairs.json').read_bytes()),
                       'answers_sha256': N3.sha_bytes((tmp / 'answers.jsonl').read_bytes())}
    (tmp / 'apply.json').write_text(json.dumps(apply))


def oracle_at_5(cache_dir):
    return oracle_lookup(cache_dir)[0]


def test_oracle_arm_uses_only_cache_availability_and_latency(tmp_path):
    """Four separate cases: the answer content never matters; both orders failing, p_same missing and a changed latency each do."""
    dirs = {n: tmp_path / n for n in ('base', 'content', 'both_bad', 'no_p', 'one_bad', 'latency')}
    for d in dirs.values():
        d.mkdir()
    write_cache_v2(dirs['base'])
    write_cache_v2(dirs['content'], lr_value=0.1, p_same=0.01, cls='DIFF_HIGH')                      # content permuted, class too
    write_cache_v2(dirs['both_bad'], status=('ERROR', 'INVALID'))                               # no valid order at all
    write_cache_v2(dirs['no_p'], p_same=None)                                                   # the answer could not be turned into p_same
    write_cache_v2(dirs['one_bad'], status=('ERROR', 'VALID'))                                  # one order lost: availability stays, latency changes
    write_cache_v2(dirs['latency'], api_s=(8.0, 20.0))                                          # only a latency
    base = oracle_at_5(dirs['base'])
    assert base['valid'] is True and base['lr'] == 20.0 and base['latencies_s'] == [8.0, 12.5]
    assert oracle_at_5(dirs['content']) == base                                                 # (1) content: no change at all
    assert oracle_at_5(dirs['both_bad'])['valid'] is False                                      # (2) no valid order: no answer
    assert oracle_at_5(dirs['no_p'])['valid'] is False                                          # (3) p_same None: no answer
    lat = oracle_at_5(dirs['latency'])
    assert lat['valid'] is True and lat['lr'] == base['lr'] and lat['latencies_s'] == [8.0, 20.0] != base['latencies_s']   # (4) only the delay moves
    one = oracle_at_5(dirs['one_bad'])
    assert one['valid'] is True and one['latencies_s'] == [12.5] and one['lr'] == base['lr']


# ------------------------------------------------------------------------------------------------ scoring side, synthetic counts
class FakeS:
    cluster_bootstrap = staticmethod(E3S.cluster_bootstrap)

    @staticmethod
    def judge_box(box, body, size):
        hit = box == body
        return {'primary': hit, 'iou': 1.0 if hit else 0.0, 'center_in': hit}


def cases(n=16):
    return {'cases': {f'C{i}': {'family': f'F{i}'} for i in range(n)}}


def counts(correct, visible=100, wrong=5, false_lock=5):
    return {'correct': correct, 'visible': visible, 'wrong': wrong, 'false_lock': false_lock}


def diff_for(arm, base):
    inp = cases()
    return EV.difference(FakeS, inp, {c: arm for c in inp['cases']}, {c: base for c in inp['cases']})


GOOD = dict(base=counts(60, wrong=10, false_lock=10), arm=counts(75, wrong=10, false_lock=10))


def verdict_of(arm, base, regressed=(), swap=0.0, line='full', bq=None):
    d = diff_for(arm, base)
    if bq is not None:
        d['between_questions_s'] = {'point': bq, 'lo': bq, 'hi': bq}
        d['between_questions_available'] = True
    counts_ = None if swap is None else (round(swap * 10000), 10000)                  # a rate as exact counts (10% = 1000 / 10000)
    return EV.verdict_p2(d, list(regressed), counts_, line)


def test_verdict_effective_needs_every_condition():
    ok = verdict_of(GOOD['arm'], GOOD['base'], bq=-30.0)
    assert ok['verdict'] == 'EFFECTIVE' and all(ok['effective_conditions'].values()) and not any(ok['harm'].values())
    # each condition on its own, flipped: the verdict leaves EFFECTIVE
    assert verdict_of(counts(61, wrong=10, false_lock=10), GOOD['base'], bq=-1.0)['effective_conditions']['E2_follow_point_ge_min_gain'] is False   # +1 pt < 2
    assert verdict_of(counts(75, wrong=14, false_lock=14), GOOD['base'], bq=-30.0)['effective_conditions']['E3_trade_ratio'] is False     # +15 correct < 2 x +8
    # E4 on its own: two of sixteen families carry all the extra errors, so the point passes E3 but the upper bound does not pass E4
    inp = cases()
    base = {c: counts(60, wrong=10, false_lock=10) for c in inp['cases']}
    arm = {c: counts(80, wrong=70 if i < 2 else 10, false_lock=10) for i, c in enumerate(inp['cases'])}
    d = EV.difference(FakeS, inp, arm, base)
    v = EV.verdict_p2(dict(d, between_questions_s={'point': -60.0, 'lo': -60.0, 'hi': -60.0}, between_questions_available=True), [], (0, 100), 'full')
    assert v['effective_conditions']['E3_trade_ratio'] is True and v['effective_conditions']['E4_error_upper_le_half_of_gain'] is False
    assert v['verdict'] == 'SAME_DIRECTION'
    assert verdict_of(GOOD['arm'], GOOD['base'], bq=-1.0)['effective_conditions']['E5_between_questions_explains_the_gain'] is False
    assert verdict_of(GOOD['arm'], GOOD['base'], bq=-1.0)['verdict'] == 'SAME_DIRECTION'


def test_verdict_boundaries():
    base = counts(60, wrong=10, false_lock=10)
    at_min = verdict_of(counts(62, wrong=10, false_lock=10), base, bq=-10.0)                  # exactly +2.0 pt
    assert at_min['effective_conditions']['E2_follow_point_ge_min_gain'] is True
    below = verdict_of(counts(61, wrong=10, false_lock=10), base, bq=-10.0)
    assert below['effective_conditions']['E2_follow_point_ge_min_gain'] is False
    half = verdict_of(counts(70, wrong=15, false_lock=10), base, bq=-100.0)                    # +10 correct, +5 errors per case: upper = 0.5 x gain
    assert half['effective_conditions']['E4_error_upper_le_half_of_gain'] is True
    over = verdict_of(counts(70, wrong=16, false_lock=10), base, bq=-100.0)
    assert over['effective_conditions']['E4_error_upper_le_half_of_gain'] is False
    assert verdict_of(GOOD['arm'], GOOD['base'], swap=0.1, bq=-30.0)['harm']['H4_positive_carry_on_non_target_gt_10pct'] is False
    assert verdict_of(GOOD['arm'], GOOD['base'], swap=0.1001, bq=-30.0)['verdict'] == 'HARMFUL'


def test_verdict_harmful_when_any_h_condition():
    base = counts(60, wrong=10, false_lock=10)
    more_errors = verdict_of(counts(75, wrong=14, false_lock=10), base)
    assert more_errors['harm']['H1_wrong_plus_false_lock_lower_gt_0'] and more_errors['verdict'] == 'HARMFUL'
    fl_only = verdict_of(counts(75, wrong=8, false_lock=12), base)                            # wrong down, false lock up: not offset (D459)
    assert fl_only['harm']['H2_wrong_or_false_lock_lower_gt_0'] and fl_only['verdict'] == 'HARMFUL'
    assert verdict_of(GOOD['arm'], GOOD['base'], regressed=['C4_false_lock_le_b1'])['verdict'] == 'HARMFUL'
    assert verdict_of(GOOD['arm'], GOOD['base'], swap=0.5)['verdict'] == 'HARMFUL'
    clean = verdict_of(GOOD['arm'], GOOD['base'], bq=-30.0)
    assert clean['verdict'] == 'EFFECTIVE'                                                    # counterexample: none of the above, none of H1-H4
    assert verdict_of(base, base)['verdict'] == 'NO_GAIN'
    assert verdict_of(counts(55, wrong=10, false_lock=10), base)['verdict'] == 'NO_GAIN'


def test_p2_oracle_line_is_never_decided_effective_and_pending_e5_is_explicit():
    assert verdict_of(GOOD['arm'], GOOD['base'], bq=-30.0, line='delay')['verdict'] == 'E_ALL_MET_NOT_DECIDED'
    assert verdict_of(GOOD['arm'], GOOD['base'], line='full')['verdict'] == 'PENDING_E5'
    assert verdict_of(GOOD['arm'], GOOD['base'], line='full')['effective_conditions']['E5_between_questions_explains_the_gain'] is None


def test_regressed_criteria_names_what_the_base_passes_and_the_arm_fails():
    base = {'C1': True, 'C2': True, 'C3': False, 'C4': True, 'C5': True, 'verdict': 'PARTIAL'}
    arm = {'C1': True, 'C2': False, 'C3': True, 'C4': True, 'C5': False, 'verdict': 'PARTIAL'}
    assert EV.regressed_criteria(base, arm) == ['C2', 'C5']
    assert EV.regressed_criteria(base, base) == []


def test_baseline_gate_detects_a_changed_count():
    published = {'N3-oracle': {'C1': counts(50)}, 'N3-oracle-full': {'C1': counts(80)}}
    same = {'N3-oracle': {'C1': counts(50)}, 'N3-oracle-full': {'C1': counts(80)}}
    assert EV.baseline_gate(published, same) == []
    changed = {'N3-oracle': {'C1': counts(50)}, 'N3-oracle-full': {'C1': counts(81)}}
    assert EV.baseline_gate(published, changed)
    missing_case = {'N3-oracle': {'C1': counts(50), 'C2': counts(1)}, 'N3-oracle-full': {'C1': counts(80)}}
    assert EV.baseline_gate(published, missing_case)


def test_swap_rate_counts_positive_carry_on_non_target():
    f = frame(('CAM_A', (0.0, 0.0)), ('CAM_A', (3.0, 0.0)), tick=7)
    t_box = f['dets']['CAM_A'][0]['bbox']
    actors = {'C1': {7: {'T': {'present': True, 'gt_visible': ['CAM_A'], 'gt_boxes': {'CAM_A': t_box}}}}}
    log = {'carry': [[7, 5, ['CAM_A:D1'], 2, 3.0, ['CAM_A:D1']],          # positive on the target
                     [7, 5, ['CAM_A:D2'], 2, 3.0, ['CAM_A:D2']],          # positive on someone else: a swap
                     [7, 5, ['CAM_A:D1'], 2, 0.3, ['CAM_A:D1']],          # negative on the target: the target suppressed
                     [7, 5, ['CAM_A:D2'], 2, 0.3, ['CAM_A:D2']]]}
    r = EV.swap_stats(FakeS, {'C1': {'log': log}}, actors, {'C1': {7: f}})
    assert (r['positive_on_target'], r['positive_on_non_target'], r['negative_on_target'], r['negative_on_non_target']) == (1, 1, 1, 1)
    assert r['swap_rate'] == 0.5 and r['false_suppress_rate'] == 0.5
    none = EV.swap_stats(FakeS, {'C1': {'log': {'carry': []}}}, actors, {'C1': {7: f}})
    assert none['swap_rate'] is None and none['false_suppress_rate'] is None          # no application: not estimable, not 0%


def test_flip_table_lists_only_ticks_whose_class_changed():
    base = {'C1': {0: 'LOST', 1: 'LOST', 2: 'CORRECT'}}
    arm = {'C1': {0: 'CORRECT', 1: 'LOST', 2: 'WRONG_PERSON'}}
    assert EV.flip_table(arm, base) == {'CORRECT>WRONG_PERSON': 1, 'LOST>CORRECT': 1}
    assert EV.flip_table(base, base) == {}


def test_arm_table_has_the_preregistered_groups():
    t = EV.arm_table(None)
    assert set(t) == {'N3-oracle', 'N3-oracle-full', 'P2-oracle', 'P2-oracle-full', 'CEIL-every-tick', 'P2-pos', 'P2-k5', 'P2-k25', 'P2-k50',
                      'P2-nodecay'}
    assert t['N3-oracle']['mask'] and not t['N3-oracle-full']['mask'] and t['P2-oracle']['mask'] and not t['P2-oracle-full']['mask']
    assert t['CEIL-every-tick']['n3'] == {'query_stride_ticks': 1} and t['CEIL-every-tick']['p2'] == P2.OFF
    assert t['N3-oracle']['p2'] == P2.OFF and t['N3-oracle-full']['p2'] == P2.OFF and t['P2-oracle']['p2'] == {}
    assert EV.merged_p2(t['P2-k25']['p2'])['k_ticks'] == 25 and EV.merged_p2(t['P2-k25']['p2'])['rho_per_tick'] == 0.95
    assert EV.merged_p2(t['P2-pos']['p2'])['carry_negative'] is False


def test_between_questions_counts_only_lost_non_question_ticks_with_a_target_observation():
    f = lambda tick: frame(('CAM_A', (0.0, 0.0)), tick=tick)
    n_inp = {'ticks': {'C1': [f(6), f(7), f(10), f(8)]}}
    tbox = f(6)['dets']['CAM_A'][0]['bbox']
    seen = {'T': {'present': True, 'gt_visible': ['CAM_A'], 'gt_boxes': {'CAM_A': tbox}}}
    gt = {'C1': {6: seen, 7: seen, 10: seen, 8: {}}}                      # tick 8: no detection lies on the target
    rows = [{'tick': t, 'tracking': {'state': 'TRACKING'}} for t in (6, 7, 10, 8)]
    lost = {'C1': {6: 'LOST', 7: 'CORRECT', 10: 'LOST', 8: 'LOST'}}
    got = EV.between_questions_ticks(FakeS, n_inp, gt, {'C1': rows}, lost, {'C1': True})
    assert got == {'C1': 1}                                               # tick 6 only: 7 is shown, 10 is a question tick, 8 is NOT_DETECTED
    assert EV.between_questions_ticks(FakeS, n_inp, gt, {'C1': rows}, lost, {'C1': False}) == {'C1': 0}      # no reference: a different reason
    searching = [dict(r, tracking={'state': 'SEARCHING'}) for r in rows]
    assert EV.between_questions_ticks(FakeS, n_inp, gt, {'C1': searching}, lost, {'C1': True}) == {'C1': 0}  # before acquisition


def stat(point, lo=None, hi=None):
    return {'point': point, 'lo': point if lo is None else lo, 'hi': point if hi is None else hi}


def synthetic_diff(follow=(5.0, 1.0, 9.0), correct_s=50.0, wrong=(0.0, -1.0, 1.0), fl=(0.0, -1.0, 1.0), err=(0.0, -2.0, 1.0), bq=-40.0,
                   d_correct=250, d_error=0):
    return {'follow_pt': stat(*follow), 'correct_s': stat(correct_s), 'wrong_s': stat(*wrong), 'false_lock_s': stat(*fl),
            'wrong_plus_false_lock_s': stat(*err), 'between_questions_s': stat(bq),
            'ticks': {'correct': d_correct, 'error': d_error, 'visible': 5450, 'wrong': 0, 'false_lock': 0}, 'between_questions_available': True}


def test_e1_lower_bound_exactly_zero_is_not_effective():
    ok = EV.verdict_p2(synthetic_diff(), [], (0, 100), 'full')
    assert ok['verdict'] == 'EFFECTIVE'
    zero = EV.verdict_p2(synthetic_diff(follow=(5.0, 0.0, 9.0)), [], (0, 100), 'full')                # every other condition still passes
    assert zero['effective_conditions']['E1_follow_point_gt_0_and_lower_gt_0'] is False
    assert all(v for k, v in zero['effective_conditions'].items() if not k.startswith('E1'))
    assert zero['verdict'] == 'SAME_DIRECTION'


def test_h1_alone_triggers_harmful():
    d = synthetic_diff(err=(6.0, 1.0, 11.0), wrong=(3.0, -1.0, 7.0), fl=(3.0, -2.0, 8.0), d_error=30)   # total lower > 0, no part lower > 0
    v = EV.verdict_p2(d, [], (0, 100), 'full')
    assert v['harm'] == {'H1_wrong_plus_false_lock_lower_gt_0': True, 'H2_wrong_or_false_lock_lower_gt_0': False,
                         'H3_a_criterion_the_base_passes_now_fails': False, 'H4_positive_carry_on_non_target_gt_10pct': False}
    assert v['verdict'] == 'HARMFUL'
    calm = synthetic_diff(err=(6.0, 0.0, 11.0), wrong=(3.0, -1.0, 7.0), fl=(3.0, -2.0, 8.0), d_error=30)
    assert EV.verdict_p2(calm, [], (0, 100), 'full')['verdict'] != 'HARMFUL'                              # counterexample: lower bound 0 is not harm


def test_verdict_uses_unrounded_values_and_the_report_rounds_them():
    just_below = synthetic_diff(follow=(1.9999996, 1.0, 9.0))
    v = EV.verdict_p2(just_below, [], (0, 100), 'full')
    assert v['effective_conditions']['E2_follow_point_ge_min_gain'] is False and v['verdict'] != 'EFFECTIVE'
    assert EV.round_diff(just_below)['follow_pt']['point'] == 2.0                                    # the report shows 2.0, the verdict did not use it
    assert EV.verdict_p2(synthetic_diff(follow=(2.0, 1.0, 9.0)), [], (0, 100), 'full')['effective_conditions']['E2_follow_point_ge_min_gain'] is True


def test_e2_through_difference_is_not_decided_on_a_rounded_value():
    """+1.9999996 pt is shown as 2.0 in the report but must not satisfy E2: the whole path difference() -> verdict_p2() is exercised, so
    rounding inside difference() would fail this test."""
    inp = {'cases': {'C0': {'family': 'F0'}}}
    base = {'C0': {'correct': 10, 'visible': 10 ** 9, 'wrong': 0, 'false_lock': 0}}
    arm = {'C0': {'correct': 10 + 19999996, 'visible': 10 ** 9, 'wrong': 0, 'false_lock': 0}}
    d = EV.difference(FakeS, inp, arm, base)
    assert d['follow_pt']['point'] < 2.0 and EV.round_diff(d)['follow_pt']['point'] == 2.0
    assert EV.verdict_p2(d, [], (0, 100), 'full')['effective_conditions']['E2_follow_point_ge_min_gain'] is False
    arm2 = {'C0': {'correct': 10 + 20000000, 'visible': 10 ** 9, 'wrong': 0, 'false_lock': 0}}
    assert EV.verdict_p2(EV.difference(FakeS, inp, arm2, base), [], (0, 100), 'full')['effective_conditions']['E2_follow_point_ge_min_gain'] is True


def test_h4_uses_exact_counts_at_the_ten_percent_boundary():
    assert round(100000 / 999999, 6) == 0.1                                                      # the rounded rate would sit on the line ...
    over = EV.verdict_p2(synthetic_diff(), [], (100000, 999999), 'full')
    assert over['harm']['H4_positive_carry_on_non_target_gt_10pct'] is True and over['verdict'] == 'HARMFUL'      # ... but 10.00001% is above it
    at = EV.verdict_p2(synthetic_diff(), [], (100000, 1000000), 'full')
    assert at['harm']['H4_positive_carry_on_non_target_gt_10pct'] is False and at['verdict'] == 'EFFECTIVE'      # exactly 10% is not above 10%
    assert EV.verdict_p2(synthetic_diff(), [], (0, 0), 'full')['h4_estimable'] is False


def test_h4_is_not_estimable_without_a_positive_application():
    v = EV.verdict_p2(synthetic_diff(), [], None, 'delay')
    assert v['h4_estimable'] is False and v['harm']['H4_positive_carry_on_non_target_gt_10pct'] is False
    assert EV.verdict_p2(synthetic_diff(), [], (0, 100), 'delay')['h4_estimable'] is True                # a real 0% is a different statement


def arms_report_for(arm_logs: dict) -> dict:
    return {'arms': {a: {'carry': {'positive': sum(1 for r in c if r[4] > 1), 'negative': sum(1 for r in c if r[4] < 1)}}
                     for a, c in arm_logs.items()}}


def write_logs(out: Path, arm_logs: dict):
    for arm, carry in arm_logs.items():
        (out / arm).mkdir(parents=True, exist_ok=True)
        (out / arm / 'C1.log.json').write_bytes(N.dump_bytes({'queries': [], 'carry': carry}))


CARRY = [[7, 5, ['CAM_A:D1'], 2, 3.0, ['CAM_A:D1']], [8, 5, ['CAM_A:D1'], 3, 0.3, ['CAM_A:D2']]]


def test_log_receipts_catch_a_tampered_or_emptied_carry_log(tmp_path):
    logs = {'P2-oracle-full': CARRY}
    write_logs(tmp_path, logs)
    rec = EV.make_log_receipts(tmp_path, arms_report_for(logs), ['C1'])
    assert EV.read_log(tmp_path, rec, 'P2-oracle-full', 'C1')['carry'] == CARRY
    write_logs(tmp_path, {'P2-oracle-full': []})                                         # counterexample: carry emptied, rows untouched
    with pytest.raises(SystemExit, match='LOG_FILE_DIFFERS_FROM_RECEIPT'):
        EV.read_log(tmp_path, rec, 'P2-oracle-full', 'C1')
    write_logs(tmp_path, {'P2-oracle-full': CARRY[:1]})
    with pytest.raises(SystemExit, match='LOG_FILE_DIFFERS_FROM_RECEIPT'):
        EV.read_log(tmp_path, rec, 'P2-oracle-full', 'C1')


def test_log_receipts_must_add_up_to_the_arms_report(tmp_path):
    logs = {'P2-oracle-full': CARRY}
    write_logs(tmp_path, logs)
    wrong = arms_report_for(logs)
    wrong['arms']['P2-oracle-full']['carry']['positive'] += 1
    with pytest.raises(SystemExit, match='LOG_CARRY_COUNTS_DIFFER'):
        EV.make_log_receipts(tmp_path, wrong, ['C1'])


SRC4 = ('null', 'mock', 'mock_zero_latency', 'n5_cache')
GOOD_GATES = {'passed': True, 'gt_read': False, 'pack_manifest_sha256': N.PACK_MANIFEST_SHA,
              'gates': {'passed': True, **{sec: {n: {'passed': True} for n in SRC4}
                                           for sec in ('G1_k0_equals_n3', 'G6_lr_one_equals_n1', 'G5_deterministic')},
                        'format_causal': {n: {'A2_A7_format_failures': {}, 'A10_causal_failures': [], 'A14_carry_failures': []} for n in SRC4}},
              'code_sha256': {f: 'aa' for f in P2.CODE_FILES}}


def test_gates_receipt_must_exist_pass_every_section_and_match_the_code():
    code = {f: 'aa' for f in P2.CODE_FILES}
    assert EV.check_gates_receipt(GOOD_GATES, code) == []
    assert EV.check_gates_receipt(None, code) == ['GATES_RECEIPT_MISSING']                    # counterexample: no receipt
    for mutate in (lambda d: d.update(passed=False), lambda d: d['gates']['G1_k0_equals_n3']['null'].update(passed=False),
                   lambda d: d['gates']['G6_lr_one_equals_n1'].clear(), lambda d: d['gates']['G5_deterministic']['null'].update(passed=False),
                   lambda d: d['gates']['format_causal']['null'].update(A14_carry_failures=['x']), lambda d: d.update(gt_read=True),
                   lambda d: d['code_sha256'].update({'scripts/evaluation/tracker_p2.py': 'bb'}),
                   lambda d: d['code_sha256'].update({'scripts/evaluation/tracker_n3.py': 'bb'}),
                   lambda d: d['code_sha256'].pop('scripts/evaluation/tracker_p2.py'),          # a missing field is a failure, not a pass
                   lambda d: d['gates']['G1_k0_equals_n3'].pop('n5_cache'),
                   lambda d: d['gates']['format_causal']['mock'].pop('A14_carry_failures'),
                   lambda d: d['gates']['format_causal'].pop('mock_zero_latency'),
                   lambda d: d.pop('pack_manifest_sha256')):
        bad = json.loads(json.dumps(GOOD_GATES))
        mutate(bad)
        assert EV.check_gates_receipt(bad, code), mutate


def test_every_log_of_every_group_is_verified_at_the_entrance_baselines_included(tmp_path):
    logs = {'N3-oracle': [], 'P2-oracle-full': CARRY}
    write_logs(tmp_path, logs)
    arms = arms_report_for(logs)
    rec = EV.make_log_receipts(tmp_path, arms, ['C1'])
    assert set(EV.verify_all_logs(tmp_path, rec, arms, ['C1'])) == {'N3-oracle', 'P2-oracle-full'}
    write_logs(tmp_path, {'N3-oracle': CARRY[:1]})                                                 # a baseline log (no carry expected) was changed
    with pytest.raises(SystemExit, match='LOG_FILE_DIFFERS_FROM_RECEIPT'):
        EV.verify_all_logs(tmp_path, rec, arms, ['C1'])
    write_logs(tmp_path, {'N3-oracle': []})
    with pytest.raises(SystemExit, match='DO_NOT_COVER'):                                          # a group or a case the receipts do not cover
        EV.verify_all_logs(tmp_path, rec, arms, ['C1', 'C2'])
    thin = json.loads(json.dumps(rec)); thin['arms'].pop('N3-oracle')
    with pytest.raises(SystemExit, match='DO_NOT_COVER'):
        EV.verify_all_logs(tmp_path, thin, arms, ['C1'])


def test_receipts_replaced_together_with_the_log_still_fail_against_the_arms_report_totals(tmp_path):
    logs = {'P2-oracle-full': CARRY}
    write_logs(tmp_path, logs)
    arms = arms_report_for(logs)                                                                   # totals written before any score existed
    write_logs(tmp_path, {'P2-oracle-full': []})                                                   # log emptied ...
    forged = {'arms': {'P2-oracle-full': {'C1': {'sha256': EV.sha_file_bytes((tmp_path / 'P2-oracle-full' / 'C1.log.json').read_bytes()),
                                                 'carry_applications': 0}}}}                      # ... and a receipt made to match it
    with pytest.raises(SystemExit, match='LOG_CARRY_TOTALS_DIFFER_FROM_ARMS_REPORT'):
        EV.verify_all_logs(tmp_path, forged, arms, ['C1'])


def test_ledger_count_is_null_without_a_file_and_the_report_has_no_home_path(tmp_path):
    assert EV.ledger_rows(None) is None and EV.ledger_rows(tmp_path / 'missing.jsonl') is None
    f = tmp_path / 'usage.jsonl'
    f.write_text('{"a":1}\n\n{"b":2}\n')
    assert EV.ledger_rows(f) == 2
    assert EV.rel_path(Path('/Users/someone/amidst/local/evidence/api-usage/usage.jsonl')) == 'local/evidence/api-usage/usage.jsonl'
    assert EV.rel_path(Path('/elsewhere/usage.jsonl')) == 'usage.jsonl' and EV.rel_path(None) is None
