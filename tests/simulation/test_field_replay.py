"""Synthetic observations only. Compare the offline labels to the research scorer."""

import json
from dataclasses import replace

import pytest

from amidst.evaluation import e3_scoring
from scripts.simulation import field_replay as sim


def test_replay_is_repeatable_and_matches_research_scorer():
    result = sim.replay()
    assert result == sim.replay()
    assert json.loads(json.dumps(result, allow_nan=False))["simulation"] is True
    assert [r["t_ms"] for r in result["frames"]] == list(range(0, 7800, 200))
    for row in result["frames"]:
        obs, gt = row["observed"], row["truth"]
        tick = e3_scoring.Tick(
            row["t_ms"] * 1000,
            obs["camera"],
            (obs["box"],) if obs["box"] else (),
            frozenset([gt["camera"]]) if gt["camera"] else frozenset(),
            gt["box"] if obs["camera"] == gt["camera"] else None,
        )
        assert row["outcome"] == e3_scoring.classify(tick)
        if row["iou"] is not None:
            assert row["iou"] == e3_scoring.iou(obs["box"], gt["box"])


def test_visible_and_invisible_denominators_include_outage_and_recovery_frames():
    m = sim.replay()["metrics"]
    assert m["recall"] == {"count": 19, "total": 34, "rate": 19 / 34}
    assert m["lock_error"] == {"count": 14, "total": 39, "rate": 14 / 39}
    assert m["false_alarm"] == {"count": 2, "total": 5, "rate": 2 / 5}
    assert m["outcomes"]["LOST"] == 3
    assert [v["count"] for v in m["localization"].values()] == [19, 18, 15]
    assert sim.metrics([])["false_alarm"]["rate"] is None


def test_monitor_cannot_see_identity_or_trigger_on_ground_truth():
    obs = sim.Observation(box=sim.OTHER, confidence=0.99)
    displays = list(sim.monitor([obs] * 5))
    assert all(row["notice"] is None and row["badge"] == "目前追蹤" for row in displays)
    assert sim.score(obs, sim.Truth())[0] == "WRONG_PERSON"
    assert sim.score(obs, sim.Truth(box=sim.OTHER))[0] == "CORRECT"
    assert sim.score(obs, sim.Truth(None, None)) == ("FALSE_LOCK", None, None)
    assert sim.score(obs, sim.Truth("A")) == ("WRONG_CAMERA", None, None)


def test_monitor_cancels_pending_notice_and_preserves_deadline_boundaries():
    ok = sim.Observation()
    weak = replace(ok, confidence=0.59)
    shown = list(sim.monitor([weak, weak, ok, weak]))
    assert [bool(d["detected"]) for d in shown] == [False, True, False, False]
    assert not any(d["notice"] for d in shown)
    assert sim.signal(replace(ok, clock_offset_ms=-100))[0] is None
    assert sim.signal(replace(ok, clock_offset_ms=-101))[0] == "請校時"
    timeout = list(sim.monitor([replace(ok, pending_ms=t) for t in (400, 600, 800, None)]))
    assert [d["fallback"] for d in timeout] == [False, True, True, False]
    assert [bool(d["notice"]) for d in timeout] == [False, False, True, False]


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("handoff", (200, None, None, None, 0)),
        ("wrong_camera", (600, 800, 1000, 1200, 600)),
        ("wrong_person", (1400, 1600, 1800, 2200, 800)),
        ("silent", (2400, None, None, 3400, 1000)),
        ("occluded", (3600, 4200, 4400, 4600, 400)),
        ("outage", (4800, 5000, 5200, 5400, 600)),
        ("clock", (5600, 5600, 5800, 6200, 0)),
        ("timeout", (6400, 7000, 7200, 7600, 0)),
    ],
)
def test_half_open_event_windows_and_posture(key, expected):
    result = sim.replay()
    event = next(e for e in result["events"] if e["id"] == key)
    fields = ("start_ms", "detected_ms", "reported_ms", "restored_ms", "tracking_error_ms")
    assert tuple(event[k] for k in fields) == expected
    if key == "handoff":
        assert [r["observed"]["camera"] for r in result["frames"][:2]] == ["A", "B"]
    else:
        end = result["frames"][event["restored_ms"] // 200]
        assert end["outcome"] == "CORRECT"
        assert end["display"]["notice"] is None
    if key == "outage":
        assert (event["lost_ms"], event["wrong_lock_ms"]) == (600, 0)
    if key in {"silent", "wrong_person"}:
        assert (event["min_iou"], event["max_center_error_px"]) == (0.0, 80.0)


def test_missing_alerts_do_not_count_as_zero_delay():
    result = sim.replay()
    assert result["faults"] == 7
    assert result["from_onset"] == {
        "detected_ms": {"n": 6, "p50_ms": 200, "p95_ms": 600},
        "reported_ms": {"n": 6, "p50_ms": 400, "p95_ms": 800},
        "restored_ms": {"n": 7, "p50_ms": 800, "p95_ms": 1200},
    }
    assert sim.distribution([None]) == {"n": 0, "p50_ms": None, "p95_ms": None}
    assert sim.distribution([0, None, 200])["p50_ms"] == 100
    assert sim.distribution(range(1, 21))["p95_ms"] == 19
