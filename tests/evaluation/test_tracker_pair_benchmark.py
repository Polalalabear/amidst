"""Small, deterministic checks. No label packs, CUDA, downloads or model imports."""

import gzip
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts/evaluation"), str(ROOT / "src"), str(ROOT)]
import tracker_pair_gpu as gpu  # noqa: E402
import tracker_pair_replay as replay  # noqa: E402
from tracker_pair_geometry import geometry  # noqa: E402
from tracker_pair_score import ranking, sealed  # noqa: E402


def test_distribution():
    assert replay.distribution([]) == dict(n=0, p50=None, p95=None)
    assert replay.distribution(range(1, 21)) == dict(n=20, p50=10.5, p95=19)


@pytest.mark.parametrize(
    "value,seconds,index", [(float("nan"), 2, 0), (0, float("inf"), 0), (1, 0, 0), (2, 3, 1)]
)
def test_reject_bad_row(value, seconds, index):
    with pytest.raises(ValueError):
        replay.validated([dict(i=index, value=value, seconds=seconds)], [dict(pair_id="p")])


def test_negative_values_and_ties():
    a = replay.validated([dict(i=0, value=-20.0, seconds=0.025)], [dict(pair_id="p")])
    assert a["p"].p_same == -20.0
    assert a["p"].api_s == 0.025
    row = [dict(osnet=1, test=0), dict(osnet=2, test=-1), dict(osnet=0, test=0)]
    score = ranking(
        {0: list(zip("TAB", row, strict=True))}, [row[0]], {"A": [row[1]], "B": [row[2]]}, "test"
    )
    assert score == dict(wins=1, ties=1, losses=0, recovered=1, reversed=0, auc_a=1.0, auc_b=0.5)


def test_identity_order_and_completeness():
    with pytest.raises(ValueError, match="incomplete"):
        replay.validated([], [dict(pair_id="A")])
    with pytest.raises(ValueError, match="duplicate"):
        replay.validated([dict(i=i, value=i, seconds=1) for i in (0, 1)], [dict(pair_id="A")] * 2)


def test_geometry_contains_no_id_or_label():
    a, b = [dict(box=[0, 1, 2, 3], camera_id=c, tick=i) for i, c in enumerate("ab")]
    frames = [
        dict(cands=[dict(r, ground_xy=xy)]) for r, xy in zip([a, b], [[0, 0], [3, 4]], strict=True)
    ]
    assert geometry(dict(a=a, b=b, same=True), frames, {}) == [0.2, 5, None]
    assert geometry(dict(a=a, b=b), frames, {"a": {"b": 2}}) == [0.2, 5, 2]
    assert "unknown" in gpu.context_text([0.2, 5, None])
    with pytest.raises(ValueError, match="future"):
        geometry(dict(a=b, b=a), frames, {})
    frames[1]["cands"] *= 2
    with pytest.raises(ValueError, match="ambiguous"):
        geometry(dict(a=a, b=b), frames, {})


def test_canonical_fold_excludes_only_overlap(monkeypatch):
    k = [dict(pair_id="x"), dict(pair_id="y")]
    entries = [
        dict(pair_id=i, set=s, image_sha256=h, family=f)
        for i, s, h, f in [("x", "K", "1", "B"), ("y", "K", "2", "A"), ("z", "E", "1", "C")]
    ]
    monkeypatch.setattr(
        replay.v, "fit_lofo", lambda rows, a, keys: {keys[0]: [r["pair_id"] for r in rows]}
    )
    assert replay.filtered_folds(k, {}, ["A", "C"], entries) == {"A": ["x", "y"], "C": ["y"]}


def test_version_checks():
    doc = dict(
        code=replay.IMAGE_ONLY_SHA,
        revision=replay.REVISIONS["vl35"],
        warmup=5,
        dtype="fp16",
        sha256="a" * 64,
    )
    replay.verify_source("vl35", doc)
    for change in ({"warmup": 0}, {"revision": "1" * 40}, {"code": "f" * 64}, {"context": "x"}):
        with pytest.raises(ValueError):
            replay.verify_source("vl35", doc | change)
    with pytest.raises(ValueError):
        replay.verify_source("space", doc)


def test_sealed_trace(tmp_path):
    path = tmp_path / "test.json.gz"
    data = b'{"case": []}'
    path.write_bytes(gzip.compress(data))
    path.with_suffix("").write_text(
        json.dumps(dict(gt_read=False, display_sha256=replay.v.sha(data)))
    )
    assert sealed(path)[1] == {"case": []}
    path.write_bytes(gzip.compress(b"{}"))
    with pytest.raises(ValueError):
        sealed(path)


@pytest.mark.parametrize("policy", ["balanced", "fusion"])
def test_latency_scaling(policy):
    assert replay.latency_multiplier(1, policy, False) == 1
    assert replay.latency_multiplier(1.25, policy, False) == 0.8
    assert replay.latency_multiplier(4, policy, False) == 0.25


@pytest.mark.parametrize("speedup", [0, 0.5, float("nan"), float("inf")])
def test_invalid_speedup(speedup):
    with pytest.raises(ValueError):
        replay.latency_multiplier(speedup, "balanced", False)


def test_cannot_combine_time_controls():
    with pytest.raises(ValueError):
        replay.latency_multiplier(2, "balanced", True)
    for policy in ("local", "direct0", "fusion0", "top2"):
        with pytest.raises(ValueError):
            replay.latency_multiplier(2, policy, False)


def test_larger_model_requires_same_geometry_and_compatible_runner():
    m = dict(
        code=replay.v.sha(Path(gpu.__file__).read_bytes()),
        revision=replay.REVISIONS["space4"],
        dtype="fp16",
        warmup=5,
        sha256="a" * 64,
        context=gpu.CONTEXT_SHA,
    )
    replay.verify_source("space4", m)
    for change in (
        dict(context=None),
        dict(revision=replay.REVISIONS["space"]),
        dict(code=replay.IMAGE_ONLY_SHA),
    ):
        with pytest.raises(ValueError):
            replay.verify_source("space4", m | change)
