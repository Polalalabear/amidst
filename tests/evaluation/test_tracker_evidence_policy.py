"""Synthetic, model-free causality and control checks for the display policy."""

from __future__ import annotations

import ast
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/evaluation"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import tracker_evidence_policy as p  # noqa: E402
import tracker_evidence_policy_score as scoring  # noqa: E402
from test_tracker_n3 import CAMS, GRAPH, REF, Fixed, crossing, frame  # noqa: E402

v = p.replay


def tracker(policy=p.OFF, *, lr=4, remote=0.25, latency=1, acquire=True, klass=p.PolicyTracker):
    extra = {"policy": policy} if klass is p.PolicyTracker else {}
    return klass(
        "case",
        CAMS,
        GRAPH,
        (0, [0.0, 0.0]) if acquire else None,
        REF if acquire else None,
        Fixed(lr=remote, latency=latency),
        {"lr_field": "lr"},
        dict(v.N.PARAMS, tau_show=0.2),
        reid=v.N3L.FixedReid(lr),
        hops=v.camera_hops(GRAPH),
        screening="all",
        **extra,
    )


def step(tr, f):
    return tr.step3(f["tick"], f["cands"], f["dets"], 60)


def observations(*args):
    return v.N.merge_observations(frame(*args)["cands"])


def test_inference_cannot_import_scorer():
    tree = ast.parse(Path(p.__file__).read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert not any(
                a.name.endswith(("_score", "_eval", "_events", "_stage0")) for a in node.names
            )
        elif isinstance(node, ast.ImportFrom):
            assert not node.module.endswith(("_score", "_eval", "_events", "_stage0"))


def test_no_flags_matches_rows_and_beliefs_exactly():
    base, policy = tracker(klass=p.ScreenedTracker), tracker()
    assert p.Policy() == p.ARMS["all"][1]
    for t in range(61):
        assert v.N.dump_bytes(step(base, crossing(t))) == v.N.dump_bytes(step(policy, crossing(t)))
    assert policy.log["accepted"] == base.log["accepted"]
    assert policy.stats == {}


def test_blending_is_delayed_and_cannot_rewrite_emitted_history():
    a = tracker(p.FULL, remote=0.25)
    b = tracker(p.FULL, remote=16.0)
    old_rows = []
    for t in range(10):
        ra, rb = step(a, crossing(t)), step(b, crossing(t))
        assert v.N.dump_bytes(ra) == v.N.dump_bytes(rb)
        old_rows.append(ra)
    assert a.temp[5] and not a.arrived and not a.stats["pooled"]
    before = v.N.dump_bytes(old_rows)
    step(a, crossing(10))
    assert v.N.dump_bytes(old_rows) == before
    assert a.log["replays"] == 1
    assert {x["at"] for x in a.log["accepted"]} == {10}
    assert all(x == pytest.approx(0.5) for x in a.arrived[5].values())
    assert all(x["lr_effective"] == pytest.approx(0.5) for x in a.effective() if x["t_e"] == 5)
    assert all(x == 4 for x in a.temp[5].values())
    assert a.stats["pooled"] == len(a.log["accepted"])
    assert a.history and all(h.anchor.tick == 10 for h in a.history)


def test_blend_same_tick_and_missing_local_score():
    for local, expected in [(4, 0.5), (None, 0.25)]:
        tr = tracker(p.Policy(fusion=True), lr=local, latency=0)
        for tick in range(6):
            step(tr, crossing(tick))
        assert tr.arrived[5]
        assert all(x == pytest.approx(expected) for x in tr.arrived[5].values())
        assert bool(tr.log["blends"]) is (local is not None)


@pytest.mark.parametrize("bad", [0, -1, math.nan, math.inf])
def test_blend_validates_inputs(bad):
    with pytest.raises(ValueError):
        p.blend(bad, 1)
    with pytest.raises(ValueError):
        p.blend(1, bad)


def test_hysteresis_only_holds_a_recent_spatial_link():
    tr = tracker(p.Policy(hysteresis=True))
    tr.last_box = v.Anchor(5, (0, 0), ("CAM_A",))
    tr.active = "CAM_A"
    close = observations(("CAM_A", (0.5, 0)))
    far = observations(("CAM_A", (2.0, 0)))
    assert tr._select(6, close, [0.12])[0] == (0, 0.12)
    assert tr._select(6, far, [0.12])[0] is None
    assert tr._select(7, close, [0.12])[0] is None
    tr.reid = v.N3L.FixedReid(0.25)
    assert tr._select(6, close, [0.25])[0] is None


def test_ambiguous_paths_defer_one_tick_and_keep_three_paths():
    tr = tracker(p.Policy(beam=True))
    obs = observations(*[("CAM_A", (2.0 * j, 0)) for j in range(4)])
    assert tr._select(4, obs, [0.45, 0.42, 0.08, 0.05]) == (None, None)
    assert tr.stats["deferred"] == 1 and len(tr.history) == 3
    assert tr._select(5, obs, [0.45, 0.42, 0.08, 0.05])[0] == (0, 0.45)
    assert tr.stats["deferred"] == 1


def test_recovery_requires_successive_strong_detections():
    tr = tracker(p.Policy(recovery=True))
    tr.lost = 4
    obs = observations(("CAM_A", (0.0, 0)))
    assert tr._select(4, obs, [0.1])[0] is None
    assert tr._select(6, obs, [0.1])[0] is None
    assert tr._select(7, obs, [0.1])[0] == (0, 0.1)
    assert tr.stats["recovered"] == 1
    tr.reid = v.N3L.FixedReid(1.0)
    assert tr._select(8, obs, [0.1])[0] is None


def test_joint_selects_existing_detection_and_keeps_original_observation():
    tr = tracker(p.Policy(joint=True))

    class ByCamera:
        def lr(self, case, tick, member):
            return {"CAM_A": 0.1, "CAM_B": 10}[member["camera_id"]]

    tr.reid = ByCamera()
    tr.target = 0
    tr.active = "CAM_A"
    tr.shown_once = True
    tr.current = (1, (0.8,))
    f = frame(("CAM_A", (0.0, 0)), ("CAM_B", (0.1, 0)), tick=1)
    obs = v.N.merge_observations(f["cands"])
    before = v.N.dump_bytes(obs)
    row = tr._row(1, obs, (0, 0.8), [], f["dets"])
    assert row["tracking"]["active_cam"] == "CAM_B"
    assert row["tracking"]["box"] == f["dets"]["CAM_B"][0]["bbox"]
    assert row["events"][0]["type"] == "SWITCH"
    assert v.N.dump_bytes(obs) == before


def test_full_policy_cannot_invent_a_reference():
    tr = tracker(p.FULL, acquire=False)
    for k in range(20):
        row, _ = step(tr, crossing(k))
        assert row["tracking"]["state"] == "SEARCHING"
        assert row["tracking"]["box"] is None
    assert tr.log["queries"] == []


def test_quantiles_use_median_and_nearest_rank():
    assert scoring.distribution("d", []) == {"d_n": 0, "d_p50": None, "d_p95": None}
    assert scoring.distribution("d", range(1, 21)) == {"d_n": 20, "d_p50": 10.5, "d_p95": 19}


def test_between_questions_skips_request_ticks_and_counts_each_view_once():
    tr = tracker(p.Policy(interframe_power=0.25))
    tr.target = 0
    obs = observations(("CAM_A", (0.0, 0)), ("CAM_B", (0.1, 0)))
    assert tr._lr_vector(4, obs) == {0: pytest.approx(4**0.25)}
    assert tr._lr_vector(5, obs) == {}
    tr.temp[5] = {v.N3.members_key(obs[0]): 4}
    assert tr._lr_vector(5, obs) == {0: 4}
    tr.reference = None
    assert tr._lr_vector(6, obs) == {}


def test_missing_score_and_invalid_power():
    tr = tracker(p.Policy(interframe_power=0.25), lr=None)
    tr.target = 0
    assert tr._lr_vector(4, observations(("CAM_A", (0.0, 0)))) == {}
    with pytest.raises(ValueError):
        p.Policy(interframe_power=1)


def test_preserve_default_camera_or_choose_detail_without_changing_person():
    f = frame(("CAM_A", (0.0, 0)), ("CAM_B", (0.1, 0)), tick=1)
    o = v.N.merge_observations(f["cands"])[0]
    first, second = o["members"]
    camera = tracker(p.Policy(joint=True, view_mode="original"))
    assert camera._display_member(o, second, f["dets"]) is None
    height = tracker(p.Policy(joint=True, view_mode="height"))
    height.active = "CAM_A"
    assert height._display_member(o, second, f["dets"]) == first
    f["dets"]["CAM_B"][0]["bbox"][3] += 12
    assert height._display_member(o, first, f["dets"]) == second


def test_panel_contains_all_controls_and_names_are_unique():
    for arm in p.CONTROLS:
        assert p.PRIMARY[arm] == p.INTERFRAME[arm] == p.PRECISION[arm] == (arm, p.OFF)
    assert (len(p.PRIMARY), len(p.INTERFRAME), len(p.PRECISION), len(p.ARMS)) == (14, 14, 8, 30)


def test_family_sensitivity_excludes_related_cases_together():
    meta = {"a": {"family": "pair"}, "b": {"family": "pair"}, "c": {"family": "single"}}
    cases = []
    for arm in ("all", "treatment"):
        for case in meta:
            delta = int(arm == "treatment" and case == "c")
            cases.append(
                dict(
                    arm=arm,
                    case=case,
                    total=20,
                    visible=10,
                    blind=10,
                    correct=7 + delta,
                    wrong_lock=2 - delta,
                    false_lock=1 - delta,
                )
            )
    results = scoring.leave_one_family_out(cases, meta)
    by = {row["excluded_family"]: row for row in results if row["arm"] == "treatment"}
    assert by["pair"]["meets_both"] and by["pair"]["total"] == 20
    assert by["pair"]["recall_delta_pp"] == 10 and by["pair"]["wrong_lock_delta_pp"] == -5
    assert not by["single"]["meets_both"] and by["single"]["total"] == 40
