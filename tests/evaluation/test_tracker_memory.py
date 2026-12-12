"""Synthetic checks for appearance memory, without weights, labels, or captured video."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/evaluation"))
sys.path.insert(0, str(ROOT / "src"))

import tracker_memory as mem  # noqa: E402
import tracker_memory_features as features  # noqa: E402
import tracker_memory_score as score  # noqa: E402


def frame(tick, copies=1):
    """Two linked views and a distant third camera that must stay separate."""
    dets = {}
    candidates = []
    for cam, height, x in [("one", 30, 0), ("two", 50, 0.1), ("other", 40, 20)]:
        dets[cam] = [{"bbox": [10, 0, 30, height]} for _ in range(copies if cam == "one" else 1)]
        candidates.append(
            dict(camera_id=cam, detection_id="D1", score=0.9, ground_xy=[x, 0], colors=["red"])
        )
    return {"tick": tick, "dets": dets, "cands": candidates}


def test_templates_are_causal_and_stop_at_reference():
    rows = {i: frame(i) for i in range(10)}
    assert mem.backward(rows, 5, "one", 0, 0, 5) == tuple(f"{t}|one|D1" for t in (5, 4, 3, 2, 1))
    assert mem.backward(rows, 5, "one", 0, 4, 5) == ("5|one|D1", "4|one|D1")
    a = list(mem.supports(list(rows.values()), 1, 5, True))
    assert a == list(mem.supports(list(rows.values())[:6], 1, 5, True))
    assert all(k.startswith("5|") for k, _ in a)


@pytest.mark.parametrize("ambiguous", [4, 5])
def test_competing_boxes_break_link_in_both_directions(ambiguous):
    rows = {i: frame(i, 2 if i == ambiguous else 1) for i in (4, 5)}
    assert mem.backward(rows, 5, "one", 0, 0, 5) == ("5|one|D1",)


def test_gap_cannot_be_filled_by_future_observations():
    rows = {i: frame(i) for i in (0, 2, 5, 6)}
    assert mem.backward(rows, 5, "one", 0, 0, 5) == ("5|one|D1",)


def test_only_merged_candidates_contribute_and_use_height():
    rows = [frame(5)]
    single = dict(mem.supports(rows, 5, 1, False))
    multi = dict(mem.supports(rows, 5, 1, True))
    assert single["5|two|D1"] == [(50, ("5|two|D1",))]
    assert multi["5|two|D1"] == [(30, ("5|one|D1",)), (50, ("5|two|D1",))]
    assert multi["5|other|D1"] == [(40, ("5|other|D1",))]
    rows[0]["dets"]["one"][0]["bbox"][-1] = 19
    assert dict(mem.supports(rows, 5, 1, True)) == single


def test_fixed_reference_score_equals_pooled_vector_dot_product():
    views = [(20, ("a", "b")), (40, ("c",))]
    vectors = {"a": np.array([0, 1]), "b": np.array([1, 0]), "c": np.array([0.6, 0.8])}
    reference = np.array([1.0, 0.0])
    scores = {name: v @ reference for name, v in vectors.items()}
    assert mem.pool(views, scores) == pytest.approx((0.5 + 2 * 0.6) / 3)
    assert mem.pool(views, scores) == pytest.approx(mem.pool(views, vectors) @ reference)
    assert mem.pool([(40, ("c",))], scores) == 0.6


@pytest.mark.parametrize("views", [[], [(0, ("a",))], [(5, ())]])
def test_invalid_view_is_rejected(views):
    with pytest.raises(ValueError):
        mem.pool(views, {"a": 0.6})


def test_empty_seed_never_creates_evidence_and_gt_is_rejected():
    inputs = dict(cases={"case": {}}, b1={"case": []})
    frozen = {
        "det_fields": [None, None, None, "cos"],
        "gt_read": False,
        "cases": {"case": {"reference": None}},
    }
    assert not mem.Memory(inputs, frozen, 5, True).scores
    with pytest.raises(ValueError):
        mem.Memory(inputs, dict(frozen, gt_read=True), 5, True)


def test_sample_uses_only_eligible_candidates():
    assert features.selected_views([frame(1)], 0) == []
    assert sum(len(keys) for _, keys in features.selected_views([frame(5)], 5)) == 2


def test_latency_pairing_uses_common_keys_only():
    arms = {
        a: {k: data for k in ("switch", "reacquire", "service", "adopt")}
        for a, data in [("single", {"a": 1, "b": 9}), ("time", {"a": 2, "c": 17})]
    }
    result = score.shared_times(arms)
    assert result["single"]["paired_switch_n"] == 1
    assert result["time"]["paired_adopt_p95"] == 2
    assert result["single"]["paired_service_p50"] == 1


def test_bootstrap_resamples_whole_families_and_pools_counts():
    families = {"a": "f", "b": "f"}
    base = [
        dict(case=c, visible=v, correct=0, wrong_lock=0, total=v, blind=0, false_lock=0)
        for c, v in [("a", 3), ("b", 1)]
    ]
    alt = [dict(base[0], correct=1), base[1]]
    result = score.paired_intervals({"single": base, "time": alt}, families, samples=20)
    assert result["time"]["recall"]["interval_pp"] == [25, 25]
    assert result["time"]["false_alarm"]["n"] == 0


def test_incomplete_replay_is_rejected_before_labels(tmp_path):
    meta = dict(
        gt_read=False,
        tau=mem.TAU,
        answers=mem.ANSWERS_SHA,
        reid=mem.model.REID_SHA,
        pack=mem.model.N.PACK_MANIFEST_SHA,
        graph=mem.model.DT_GRAPH_SHA,
        pairs=mem.model.PAIRS_SHA,
        arms=[],
    )
    (tmp_path / "manifest.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="missing comparison arms"):
        list(score.read_sealed(tmp_path))


def test_no_scoring_imports_during_embedding_or_replay():
    for module in [mem, features]:
        for node in ast.walk(ast.parse(Path(module.__file__).read_text())):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module]
            else:
                continue
            assert not any(n.endswith(("_score", "_eval", "stage0", "_events")) for n in names)


def test_repeated_scoring_checks_receipts_before_writing(tmp_path):
    files = {"x.csv": score.csv_bytes([{"a": 3, "b": 5}])}
    score.save_results(tmp_path, files)
    score.save_results(tmp_path, files)
    with pytest.raises(ValueError, match="Different receipt"):
        score.save_results(tmp_path, {"new.csv": b"other", "x.csv": b"changed"})
    assert (tmp_path / "x.csv").read_bytes() == b"a,b\r\n3,5\r\n"
    assert not (tmp_path / "new.csv").exists()
