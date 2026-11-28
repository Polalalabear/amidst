"""E8 closed-loop decider (#780): synthetic tracker state only; the real-data B1 reproduction (V2) runs in SMOKE."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))

from amidst.evaluation import e8_handoff as H  # noqa: E402

CANDS = [{'camera_id': 'CAM_A', 'detection_id': 'D1', 'box': [0, 0, 10, 40], 'score': .9, 'colors': ['red'], 'ground_xy': [0.0, 0.0]},
         {'camera_id': 'CAM_B', 'detection_id': 'D1', 'box': [0, 0, 10, 40], 'score': .8, 'colors': ['red'], 'ground_xy': [3.0, 0.0]}]
OUT = {'CAM_A': [{'bbox': [0, 0, 10, 40], 'est_xy': [0.0, 0.0]}], 'CAM_B': [{'bbox': [0, 0, 10, 40], 'est_xy': [3.0, 0.0]}]}


def tracker():
    return SimpleNamespace(est=[0.0, 0.0], state='TRACKING', lost=0, active='CAM_A', last_seen={}, t_seen=0.0)


def tracking(state='TRACKING', lost=0, events=()):
    return {'state': state, 'active_cam': 'CAM_A', 'est_xy': [0.0, 0.0], 'lost_ticks': lost, 'events': list(events)}


def make(answers, latency='ZERO_LATENCY', lat=0.0):
    it = iter(answers)
    return H.E8HandoffDecider(lambda req: (next(it), None, lat), case_id='C', dataset_group='e3', camera_ids=['CAM_A', 'CAM_B'],
                              cands_by_tick={t: CANDS for t in range(100)}, level='L2', scene=None, scene_sha256=None, latency=latency)


def test_triggers_and_gaps():
    d = make([{'answer': 'KEEP'}] * 20)
    tr = tracker()
    d.step(0, 0.0, tr, tracking(), OUT, {})            # acquires; T-1 estimate now known
    d.step(1, 0.2, tr, tracking(), OUT, {})            # ambiguous: 2 red within 4 m, 3 m apart
    d.step(2, 0.4, tr, tracking(events=[{'type': 'SWITCH'}]), OUT, {})   # inside the 1 s global gap: no ask
    d.step(6, 1.2, tr, tracking(lost=2), OUT, {})
    d.step(8, 1.6, tr, tracking(lost=4), OUT, {})      # gap
    d.step(11, 2.2, tr, tracking(lost=7), OUT, {})     # lost repeat after 1 s
    assert [(e['tick'], e['trigger']) for e in d.log] == [(1, 'AMBIGUOUS'), (6, 'LOST'), (11, 'LOST')]


def test_no_ask_before_acquire_and_b1_display():
    d = make([])
    d.step(0, 0.0, tracker(), {'state': 'SEARCHING', 'lost_ticks': 3, 'events': []}, OUT, {})
    assert d.log == []
    assert H.b1_display(tracking(), OUT) == {'camera_id': 'CAM_A', 'detection_id': 'D1'}
    assert H.b1_display(tracking(lost=1), OUT) is None


def test_select_and_not_visible_apply():
    d = make([{'answer': 'SELECT', 'option': 'B'}, {'answer': 'NOT_VISIBLE', 'option': None}, {'answer': 'KEEP', 'option': None}])
    tr = tracker()
    d.step(0, 0.0, tr, tracking(), OUT, {})
    t1 = d.step(1, 0.2, tr, tracking(), OUT, {})
    assert tr.active == 'CAM_B' and t1['est_xy'] == [3.0, 0.0] and t1['decision_source'] == 'AGENT'
    assert any(e['type'] == 'SWITCH' and e['detail']['by'] == 'AGENT' for e in t1['events'])
    t6 = d.step(6, 1.2, tr, tracking(lost=2), OUT, {})
    assert tr.state == 'LOST' and t6['state'] == 'LOST'
    assert d.step(9, 1.8, tr, tracking(), OUT, {})['state'] == 'LOST'          # suppressed for 1.0 s
    assert d.step(11, 2.2, tr, tracking(), OUT, {})['state'] == 'TRACKING'


def test_measured_chain_and_expiry():
    d = make([{'answer': 'SELECT', 'option': 'B'}], latency='MEASURED', lat=0.5)
    tr = tracker()
    d.step(0, 0.0, tr, tracking(), OUT, {})
    d.step(1, 0.2, tr, tracking(), OUT, {})
    assert d.pending['due'] == 4 and tr.active == 'CAM_A'
    moved = {'CAM_A': OUT['CAM_A'], 'CAM_B': [{'bbox': [1, 0, 11, 40], 'est_xy': [3.0, 0.0]}]}
    for t in (2, 3, 4):
        d.step(t, t * 0.2, tr, tracking(), moved, {})
    assert d.log[0]['applied'] == 'SELECT' and d.log[0]['applied_tick'] == 4 and tr.active == 'CAM_B'
    d2 = make([{'answer': 'SELECT', 'option': 'B'}], latency='MEASURED', lat=0.5)
    tr2 = tracker()
    d2.step(0, 0.0, tr2, tracking(), OUT, {})
    d2.step(1, 0.2, tr2, tracking(), OUT, {})
    gone = {'CAM_A': OUT['CAM_A'], 'CAM_B': [{'bbox': [200, 0, 210, 40], 'est_xy': [9.0, 0.0]}]}
    for t in (2, 3, 4):
        d2.step(t, t * 0.2, tr2, tracking(), gone, {})
    assert d2.log[0]['applied'] == 'EXPIRED' and tr2.active == 'CAM_A'


def test_b1_reproduced_reports_first_diff():
    a = [{'tracking': {'x': 1}}, {'tracking': {'x': 2}}]
    assert H.b1_reproduced(a, a)['ok']
    assert H.b1_reproduced(a, [a[0], {'tracking': {'x': 3}}])['first_diff_index'] == 1


# ------------------------------------------------------------------------------------------------ adoption-time replay (#780, D422)
SEL_B = {'answer': 'SELECT', 'option': 'B'}          # option B = CAM_B D1: a cross-camera suggestion while CAM_A is tracked


def adopt(answers, policy='CONFIRMED', cands_by_tick=None):
    calls = []

    def ask(req):
        calls.append(req)
        return answers[len(calls) - 1], None if answers[len(calls) - 1] else 'LAYA_INVALID_CHOICE', 0.0
    d = H.E8AdoptionDecider(ask, policy=policy, case_id='C', dataset_group='e3', camera_ids=['CAM_A', 'CAM_B'],
                            cands_by_tick=cands_by_tick or {t: CANDS for t in range(100)}, level='L2', scene=None, scene_sha256=None)
    return d, calls


def run_two(d, tr, out1=OUT, lost=0, tr1=None):
    """tick 0 acquires, tick 1 asks (AMBIGUOUS), tick 2 is the confirmation tick."""
    d.step(0, 0.0, tr, tracking(), OUT, {})
    t1 = d.step(1, 0.2, tr, tracking(lost=lost), OUT, {})
    t2 = d.step(2, 0.4, tr, tr1 or tracking(), out1, {})
    return t1, t2


def test_adoption_policy_validation():
    kw = dict(case_id='C', dataset_group='e3', camera_ids=['CAM_A'], cands_by_tick={}, level='L2', scene=None, scene_sha256=None)
    with pytest.raises(ValueError, match='BAD_ADOPTION_POLICY'):
        H.E8AdoptionDecider(None, policy='DELAY', **kw)
    with pytest.raises(ValueError, match='ZERO_LATENCY_ONLY'):
        H.E8AdoptionDecider(None, policy='CONFIRMED', latency='MEASURED', **kw)


def test_immediate_rerun_is_the_base_behaviour_plus_audit_fields():
    answers = [SEL_B, {'answer': 'NOT_VISIBLE', 'option': None}, {'answer': 'KEEP', 'option': None}]
    base, (d, _) = make(answers), adopt(answers, 'IMMEDIATE-RERUN')
    a, b, ra, rb = tracker(), tracker(), [], []
    for t, lost in ((0, 0), (1, 0), (2, 0), (6, 2), (11, 5)):
        ra.append(base.step(t, t * 0.2, a, tracking(lost=lost), OUT, {}))
        rb.append(d.step(t, t * 0.2, b, tracking(lost=lost), OUT, {}))
    assert ra == rb and a == b
    assert [{k: v for k, v in e.items() if k != 'adoption'} for e in d.log] == base.log
    assert d.log[0]['adoption'] == {'from_cam': 'CAM_A', 'to_cam': 'CAM_B', 'detection_id': 'D1', 'cross_camera': True,
                                    'stable': True, 'distance_to_estimate_m': 3.0}
    assert d.log[0]['applied_tick'] == 1 and 'confirm' not in d.log[0]


def test_confirmed_holds_one_tick_reasks_and_adopts():
    d, calls = adopt([SEL_B, SEL_B])
    tr = tracker()
    d.step(0, 0.0, tr, tracking(), OUT, {})
    t1 = d.step(1, 0.2, tr, tracking(), OUT, {})
    assert tr.active == 'CAM_A' and t1['est_xy'] == [0.0, 0.0] and 'decision_source' not in t1 and not t1['events']
    assert d.log[0]['applied'] == 'HELD' and d.log[0]['applied_tick'] is None
    t2 = d.step(2, 0.4, tr, tracking(), OUT, {})
    assert tr.active == 'CAM_B' and t2['est_xy'] == [3.0, 0.0] and t2['decision_source'] == 'AGENT'
    assert [c['tick'] for c in calls] == [1, 2]                                       # the second call sees the new observation
    first, confirm = d.log
    assert first['applied'] == 'SELECT_CONFIRMED' and first['applied_tick'] == 2
    assert first['confirm'] == {'tick': 2, 'result': 'CONFIRMED', 'asked': True, 'detection_id': 'D1'}
    assert confirm['trigger'] == 'CONFIRM' and confirm['confirm_of'] == 1 and 'applied' not in confirm
    assert d.last_ask == 1 and d.amb_ask == 1 and d.held is None                      # trigger clocks as in IMMEDIATE-RERUN


@pytest.mark.parametrize('second,result', [
    ({'answer': 'KEEP', 'option': None}, 'CONFIRM_KEEP'),
    ({'answer': 'NOT_VISIBLE', 'option': None}, 'CONFIRM_NOT_VISIBLE'),
    ({'answer': 'SELECT', 'option': 'A'}, 'CONFIRM_OTHER_OPTION'),
    (None, 'CONFIRM_INVALID'),
])
def test_confirmed_rejections_have_no_other_effect(second, result):
    d, calls = adopt([SEL_B, second])
    tr = tracker()
    _, t2 = run_two(d, tr)
    assert tr == tracker() and t2 == tracking() and d.suppress_until == -1 and len(calls) == 2
    assert d.log[0]['applied'] == 'DROPPED' and d.log[0]['applied_tick'] is None and d.log[0]['confirm']['result'] == result


def test_confirmed_drops_without_asking_when_the_new_observation_has_no_candidate():
    gone = {'CAM_A': OUT['CAM_A'], 'CAM_B': [{'bbox': [200, 0, 210, 40], 'est_xy': [9.0, 0.0]}]}
    d, calls = adopt([SEL_B])
    tr = tracker()
    run_two(d, tr, out1=gone)
    assert d.log[0]['confirm'] == {'tick': 2, 'result': 'CHAIN_EXPIRED', 'asked': False, 'detection_id': None} and len(calls) == 1
    d, calls = adopt([SEL_B], cands_by_tick={0: CANDS, 1: CANDS, 2: CANDS[:1]})       # chained box is no longer a candidate
    tr = tracker()
    run_two(d, tr)
    assert d.log[0]['confirm']['result'] == 'NO_GROUND_POINT' and len(calls) == 1 and tr == tracker()


def test_confirmed_does_not_reset_a_tracker_that_already_switched():
    d, calls = adopt([SEL_B])
    tr = tracker()
    d.step(0, 0.0, tr, tracking(), OUT, {})
    d.step(1, 0.2, tr, tracking(), OUT, {})
    tr.active, tr.est = 'CAM_B', [3.1, 0.0]                                            # the rule tracker's own update at tick 2
    d.step(2, 0.4, tr, tracking(), OUT, {})
    assert d.log[0]['confirm']['result'] == 'SUPERSEDED_BY_RULE' and tr.est == [3.1, 0.0] and len(calls) == 1


def test_confirmed_accepts_the_held_camera_as_a_member_of_a_merged_option():
    taller = {'camera_id': 'CAM_C', 'detection_id': 'D1', 'box': [0, 0, 10, 80], 'score': .7, 'colors': ['red'], 'ground_xy': [3.2, 0.0]}
    d, calls = adopt([SEL_B, SEL_B], cands_by_tick={0: CANDS, 1: CANDS, 2: CANDS + [taller]})
    tr = tracker()
    run_two(d, tr)
    merged = next(o for o in calls[1]['options'] if o['key'] == 'B')
    assert merged['camera_id'] == 'CAM_C' and ['CAM_B', 'D1'] in [list(m) for m in merged['members']]
    assert d.log[0]['confirm']['result'] == 'CONFIRMED' and tr.active == 'CAM_B' and tr.est == [3.0, 0.0]


@pytest.mark.parametrize('answer,lost', [({'answer': 'SELECT', 'option': 'A'}, 0), (SEL_B, 2)])
def test_confirmed_applies_same_camera_or_unstable_select_at_once(answer, lost):
    d, calls = adopt([answer])
    tr = tracker()
    d.step(0, 0.0, tr, tracking(), OUT, {})
    d.step(1, 0.2, tr, tracking(lost=lost), OUT, {})
    assert d.log[0]['applied'] == 'SELECT' and d.log[0]['applied_tick'] == 1 and d.held is None and len(calls) == 1
    assert d.log[0]['adoption']['stable'] is (lost == 0)


def test_confirmed_unresolved_at_the_end_stays_unadopted():
    d, _ = adopt([SEL_B])
    tr = tracker()
    d.step(0, 0.0, tr, tracking(), OUT, {})
    d.step(1, 0.2, tr, tracking(), OUT, {})
    assert tr == tracker() and d.log[0]['confirm']['result'] == 'UNRESOLVED_END' and d.log[0]['applied'] == 'HELD'
