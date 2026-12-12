"""Small synthetic inputs with no private data or external model dependencies."""

import gzip
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts/evaluation"), str(ROOT / "src"), str(ROOT)]
import tracker_motion_replay as replay  # noqa: E402
import tracker_motion_score as score  # noqa: E402
from tracker_motion import ARMS, Candidate, Tracker, signature  # noqa: E402


def person(t, cam="a", height=60, seed=False, x=0.0):
    return Candidate(t, cam, (0, 0, 16, height), x, 0, 0.95, 0.8, (50, 50, (0, 0, 0)), seed)


def test_signature_uses_lower_strip():
    rgb = Image.new("RGB", (14, 32), (200, 0, 0))
    rgb.paste((10, 20, 30), (3, 16, 11, 27))
    assert signature(rgb, (0, 0, 14, 32)) == (20, 20, (-10, 0, 10))


def start(arm="cap2"):
    tracker = Tracker(arm)
    assert tracker.step(0, [person(0, seed=True)])["tracking"]["active_cam"] == "a"
    return tracker


@pytest.mark.parametrize("cap,wait", [("immediate", 0), ("cap1", 1), ("cap2", 2), ("cap3", 3)])
def test_smaller_view_requires_consecutive_observations(cap, wait):
    tr = start(cap)
    displayed = [tr.step(t, [person(t, "b", 32)])["tracking"] for t in range(1, 5)]
    assert [d["active_cam"] for d in displayed] == [None] * wait + ["b"] * (4 - wait)
    assert [d["lost_ticks"] for d in displayed] == list(range(1, wait + 1)) + [0] * (4 - wait)
    assert all(d["box"] is None and d["est_xy"] is None for d in displayed[:wait])


def test_gap_resets_confirmation_and_pending_rows_stay_blank():
    tr = start()
    history = []
    for t, cam in enumerate(["b", None, "b", "c", "c", "c"], 1):
        history.append(tr.step(t, [person(t, cam, 30)] if cam else []))
    assert [r["tracking"]["active_cam"] for r in history] == [None] * 5 + ["c"]


def test_long_gap_requires_a_recent_match_then_confirmation():
    tr = start()
    for t in range(1, 5):
        tr.step(t, [])
    rows = [tr.step(t, [person(t, "b")])["tracking"] for t in range(5, 9)]
    assert [r["active_cam"] for r in rows] == [None, None, None, "b"]


def test_similar_height_is_immediate_and_distant_distractor_is_rejected():
    tr = start()
    assert tr.step(1, [person(1, "b")])["tracking"]["active_cam"] == "b"
    assert tr.step(2, [person(2, "c", x=5)])["tracking"]["box"] is None


def test_no_seed_or_future_and_no_second_seed():
    tr = Tracker()
    assert tr.step(0, [person(0)])["tracking"]["state"] == "NO_SEED"
    with pytest.raises(ValueError, match="non-causal"):
        tr.step(1, [person(2)])
    with pytest.raises(ValueError, match="acquisition"):
        start().step(1, [person(1, seed=True)])


def test_reference_requires_baseline_acquisition():
    assert replay.seed_of([], [], None) is None
    with pytest.raises(ValueError, match="without acquisition"):
        replay.seed_of([], [], {"tick": 0})


def test_seal_is_checked_before_loading_labels(tmp_path):
    meta = dict(
        gt_read=False,
        pack=replay.v.N.PACK_MANIFEST_SHA,
        reid=replay.v.REID_SHA,
        frames=score.FRAMES_SHA,
        sources=replay.source_hashes(),
        displays={k: "bad" for k in ARMS},
    )
    (tmp_path / "manifest.json").write_text(json.dumps(meta))
    (tmp_path / f"{ARMS[0]}.json.gz").write_bytes(gzip.compress(b"{}"))
    with pytest.raises(ValueError, match="checksum"):
        score.read_traces(tmp_path)
    meta["gt_read"] = True
    (tmp_path / "manifest.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="inputs"):
        score.read_traces(tmp_path)


def test_duration_excludes_double_counting_false_locks():
    assert score.duration(dict(total=7058, wrong_lock=63, lost=579, false_lock=10)) == dict(
        error_ticks=642, equivalent_s=54.576367
    )


def test_matched_events_exclude_misses():
    event = dict(event="e", person_correct=True, seconds=0.4)
    miss = dict(event="m", person_correct=False, seconds=None)
    stats = score.paired(
        dict(
            cap2=[event, dict(miss, person_correct=True, seconds=2)],
            cap3=[event, dict(miss, person_correct=True, seconds=3)],
            cap1=[event, miss],
            immediate=[dict(event, seconds=0), dict(miss, person_correct=True, seconds=1)],
        )
    )
    assert stats["cap2_n"] == stats["cap3_n"] == stats["cap1_n"] == stats["immediate_n"] == 1
    assert stats["cap2_p95"] == 0.4 and stats["immediate_p95"] == 0


def test_paired_events_reject_shifted_identity():
    events = {
        arm: [dict(event="a", person_correct=False)]
        for arm in ("immediate", "cap1", "cap2", "cap3")
    }
    events["cap3"][0]["event"] = "b"
    with pytest.raises(ValueError, match="event mismatch"):
        score.paired(events)
