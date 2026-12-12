"""Synthetic deadline and wait accounting with two candidates in one source frame."""

from __future__ import annotations

import ast
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts/evaluation"), str(ROOT / "src"), str(ROOT)]

import tracker_policy_deadlines as d  # noqa: E402
import tracker_policy_deadlines_score as score  # noqa: E402
from test_tracker_n3 import CAMS, GRAPH, REF, crossing  # noqa: E402


class Frozen:
    def __init__(self, seconds, lr=0.25):
        self.answer = None if seconds is None else dict(valid=True, latencies_s=[seconds], lr=lr)

    def lookup(self, cid, tick, members):
        return self.answer


def run(mode, limit, latency, lr=0.25):
    source = Frozen(latency, lr)
    tracker = d.AuditedTracker(
        "segment",
        CAMS,
        GRAPH,
        (0, [0.0, 0.0]),
        REF,
        d.TimedSource(source, mode, limit),
        {"lr_field": "lr"},
        dict(d.v.N.PARAMS, tau_show=0.20),
        reid=d.v.N3L.FixedReid(4),
        hops=d.v.camera_hops(GRAPH),
    )
    rows = []
    for tick in range(21):
        frame = crossing(tick)
        row, _ = tracker.step3(tick, frame["cands"], frame["dets"], 20)
        rows.append(row)
    tracker.log["effective"] = tracker.effective()
    case = dict(log=tracker.log, rows=rows)
    assert not d.v.N3.check_causal({"segment": case})
    assert not d.v.N3L.check_a14({"segment": case}, stack=False)
    return case, d.inspect_case("segment", case, source, mode, limit)


def test_inference_does_not_import_scoring():
    tree = ast.parse(Path(d.__file__).read_bytes())
    modules = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    modules.update(s.name for n in ast.walk(tree) if isinstance(n, ast.Import) for s in n.names)
    assert all(not x.endswith(("_score", "_eval", "_stage0", "_events")) for x in modules)
    assert d.SETTINGS.view_mode == "original" and d.SETTINGS.fusion
    assert d.LIMITS == (0.2, 1, 2, 3, 5, 10, 30)


def test_cutoff_is_inclusive_before_end_check():
    assert d.classify(0.2, "live", 0.2, 4, 5) == ("applied", "ANSWERED", 5)
    assert d.classify(0.2, "live", 0.2, 5, 5) == ("after_end", "ARRIVES_AFTER_END", 6)
    assert d.classify(0.2, "pause", 0.2, 5, 5) == ("applied", "ANSWERED", 5)
    assert d.classify(0.201, "pause", 0.2, 5, 5) == ("expired", "NO_ANSWER", None)
    assert d.classify(0.201, "live", 1, 5, 7) == ("applied", "ANSWERED", 7)
    assert d.classify(None, "live", 1, 5, 7) == ("missing", "NOT_CACHED", None)


@pytest.mark.parametrize("mode", d.MODES)
def test_late_and_missing_both_retain_local_evidence(mode):
    late, r1 = run(mode, 1, 1.0001)
    missing, r2 = run(mode, 1, None)
    assert {r["outcome"] for r in r1} == {"expired"}
    assert {r["outcome"] for r in r2} == {"missing"}
    assert late["rows"] == missing["rows"]
    assert {x["lr_effective"] for x in late["log"]["effective"]} == {4}
    assert not late["log"]["accepted"] and not missing["log"]["accepted"]


@pytest.mark.parametrize("mode", d.MODES)
def test_read_only_clock_and_first_fused_likelihood(mode):
    case, records = run(mode, 1, 0.7)
    t = 5 if mode == "pause" else 9
    first = case["log"]["first_use"][0]
    assert first[0] == 5 and first[2] == t and first[3] == pytest.approx(0.5)
    assert {r["service_s"] for r in records} == {0.7}
    stats, _ = score.schedule(records, mode, 1)
    assert stats["adoption_source_p50"] == (0 if mode == "pause" else 0.8)
    assert stats["adoption_elapsed_p50"] == (0.7 if mode == "pause" else 0.8)
    assert stats["after_end"] == (
        0 if mode == "pause" else sum(r["tick"] + 4 > 20 for r in records)
    )


def test_no_future_response_changes_current_display():
    a, _ = run("live", 1, 0.7, 0.125)
    b, _ = run("live", 1, 0.7, 12)
    assert a["rows"][:9] == b["rows"][:9]


def test_parallel_batch_stop_and_wall_clock_include_both_endpoints():
    def record(cid, tick, latency):
        outcome, _, at = d.classify(latency, "pause", 2, tick, 10)
        return dict(case=cid, tick=tick, service_s=latency, outcome=outcome, arrival=at)

    records = [
        record("a", 4, 0.2),
        record("a", 5, 0.4),
        record("a", 5, 3.0),
        record("a", 6, None),
        record("a", 7, 0.8),
        record("b", 5, 1.0),
    ]
    stats, waits = score.schedule(records, "pause", 2)
    assert stats["added_s"] == 4 and stats["missing_at_limit_s"] == 6
    assert stats["applied"] == 4 and stats["expired"] == 1 and stats["missing"] == 1
    assert stats["positive_wait_n"] == 4 and stats["query_tick_wait_n"] == 5
    assert stats["adoption_elapsed_p95"] == 2
    assert score.wall_time(waits, "a", 5, 7) == 3.2
    assert score.wall_time(waits, "a", 5, 5) == 2
    assert score.wall_time(waits, "a", 5, None) is None


@pytest.mark.parametrize("bad", [math.nan, math.inf, -1])
def test_reject_invalid_service_measurement(bad):
    with pytest.raises(ValueError):
        d.TimedSource(Frozen(bad), "pause", 2).lookup("a", 1, ())


def test_svg_requires_all_fourteen_arms():
    import tracker_policy_deadlines_chart as chart

    rows = [dict(mode=m, limit_s=d, **{k: 1 for k, _, _ in chart.PANELS}) for m, d in d.PLAN]
    assert chart.render(rows).count("<polyline ") == 2 * len(chart.PANELS) + 2
    with pytest.raises(ValueError):
        chart.render(rows[:-1])


def test_aggregates_use_person_correct_hits_only():
    events = [
        dict(
            case="s",
            event="1",
            start=5,
            switch_tick=7,
            person_correct=True,
            reacquire="HIT",
            reacquire_tick=6,
        ),
        dict(
            case="s",
            event="2",
            start=10,
            switch_tick=10,
            person_correct=False,
            reacquire="NOT_APPLICABLE",
            reacquire_tick=None,
        ),
    ]
    hits, recovery = score.event_stats(events, {("s", 5): 2.1, ("s", 7): 0.5})
    assert hits == {("s", "1"): 3.0}
    assert recovery == [2.3]
