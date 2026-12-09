"""Unit tests for Issue #927: LIVE target_color safe decoupling (target_spec.py)."""
from __future__ import annotations

import copy
import math

import pytest

from amidst.live_mode.candidates import COLORS
from amidst.live_mode.relock import RelockConfig
from amidst.live_mode.target_spec import (
    ColorDecoupledTrackerAdapter,
    TargetColorSpec,
    filter_detections_by_spec,
    parse_target_color_spec,
)
from amidst.live_mode.tracker import Projector, Tracker


def _make_projector() -> Projector:
    """Two overhead Blender-convention cameras looking straight down (-Z)."""
    cameras = [
        {
            "camera_id": "CAM_A",
            "camera_to_world": [
                [1.0, 0.0, 0.0, 0.0],
                [0.0, 1.0, 0.0, 0.0],
                [0.0, 0.0, 1.0, 5.0],
                [0.0, 0.0, 0.0, 1.0],
            ],
            "fx": 500.0,
            "fy": 500.0,
            "cx": 480.0,
            "cy": 270.0,
            "width": 960,
            "height": 540,
        },
        {
            "camera_id": "CAM_B",
            "camera_to_world": [
                [1.0, 0.0, 0.0, 4.0],
                [0.0, 1.0, 0.0, 0.0],
                [0.0, 0.0, 1.0, 5.0],
                [0.0, 0.0, 0.0, 1.0],
            ],
            "fx": 500.0,
            "fy": 500.0,
            "cx": 480.0,
            "cy": 270.0,
            "width": 960,
            "height": 540,
        },
    ]
    return Projector(cameras)


def _det(
    bbox: list[float],
    *,
    color: str | None = "red",
    score: float = 0.9,
    red_ratio: float | None = None,
    blue_ratio: float | None = None,
    extra: dict | None = None,
) -> dict:
    d: dict = {"bbox": list(bbox), "score": score}
    if color is not None:
        d["color"] = color
    if red_ratio is not None:
        d["red_ratio"] = red_ratio
    if blue_ratio is not None:
        d["blue_ratio"] = blue_ratio
    if extra:
        d.update(extra)
    return d


# ---------------------------------------------------------------------------
# 1. Parsing & normalization tests
# ---------------------------------------------------------------------------


def test_parse_defaults_and_normalization():
    default = TargetColorSpec.default_red()
    assert default.is_default_red
    assert default.is_single_color
    assert default.single_color == "red"
    assert parse_target_color_spec(None) == default
    assert parse_target_color_spec("red") == default
    assert parse_target_color_spec("  RED  ") == default
    assert parse_target_color_spec(["Red"]) == default
    assert parse_target_color_spec({"color": "RED"}) == default
    assert parse_target_color_spec(default) == default

    multi = parse_target_color_spec(" RED , blue ")
    assert multi == TargetColorSpec(colors=frozenset({"red", "blue"}), any_color=False)
    assert not multi.is_default_red
    assert not multi.is_single_color
    assert multi.single_color is None
    assert parse_target_color_spec({"red", "blue"}) == multi
    assert parse_target_color_spec(("Blue", "red", "red")) == multi
    assert parse_target_color_spec({"colors": ["red", "blue"]}) == multi

    any_spec = TargetColorSpec.any()
    assert any_spec.any_color is True
    assert any_spec.colors == frozenset()
    assert parse_target_color_spec("any") == any_spec
    assert parse_target_color_spec("*") == any_spec
    assert parse_target_color_spec("ALL") == any_spec
    assert parse_target_color_spec(["any"]) == any_spec
    assert parse_target_color_spec({"any_color": True}) == any_spec


def test_parse_min_color_ratio_and_to_dict():
    spec = parse_target_color_spec("red,blue", min_color_ratio=0.25)
    assert spec.min_color_ratio == 0.25
    assert not spec.is_default_red
    assert spec.to_dict() == {
        "colors": ["blue", "red"],
        "any_color": False,
        "min_color_ratio": 0.25,
    }

    spec_from_map = parse_target_color_spec({"color": "blue", "min_color_ratio": 0.3})
    assert spec_from_map.single_color == "blue"
    assert spec_from_map.min_color_ratio == 0.3

    # Explicit kwarg overrides mapping min_color_ratio
    overridden = parse_target_color_spec(spec_from_map, min_color_ratio=0.5)
    assert overridden.min_color_ratio == 0.5


@pytest.mark.parametrize(
    "bad_raw",
    [
        "",
        "   ",
        ",",
        "red,",
        ",blue",
        "red,any",
        "dark red",
        [],
        set(),
        (),
        {},
        {"unknown": "red"},
        {"color": "red", "colors": ["blue"]},
        {"any_color": True, "color": "red"},
        {"any_color": "yes"},
        {"colors": "red"},
        ["red", 123],
        ["red", None],
        123,
        True,
        3.14,
    ],
)
def test_parse_invalid_specs_fail_safely(bad_raw):
    with pytest.raises(ValueError):
        parse_target_color_spec(bad_raw)


@pytest.mark.parametrize("bad_ratio", [-0.01, 1.01, float("nan"), float("inf"), float("-inf"), True, "0.2"])
def test_invalid_min_color_ratio_rejected(bad_ratio):
    with pytest.raises(ValueError, match="INVALID_MIN_COLOR_RATIO"):
        parse_target_color_spec("red", min_color_ratio=bad_ratio)


def test_dataclass_direct_validation():
    with pytest.raises(ValueError, match="TARGET_COLOR_EMPTY"):
        TargetColorSpec(colors=frozenset(), any_color=False)
    with pytest.raises(ValueError, match="TARGET_COLOR_AMBIGUOUS"):
        TargetColorSpec(colors=frozenset({"red"}), any_color=True)
    with pytest.raises(ValueError, match="TARGET_COLOR_AMBIGUOUS"):
        TargetColorSpec(colors=frozenset({"any"}), any_color=False)
    with pytest.raises(ValueError, match="TARGET_COLOR_INVALID"):
        TargetColorSpec(colors=frozenset({"RED"}), any_color=False)
    with pytest.raises(ValueError, match="TARGET_COLOR_INVALID"):
        TargetColorSpec(colors={"red"}, any_color=False)  # type: ignore[arg-type]


def test_allowed_colors_constraint():
    assert parse_target_color_spec("red", allowed_colors=COLORS).single_color == "red"
    assert parse_target_color_spec("red,blue", allowed_colors=COLORS).colors == frozenset({"red", "blue"})
    assert parse_target_color_spec("any", allowed_colors=COLORS).any_color is True
    with pytest.raises(ValueError, match="COLOR_UNSUPPORTED"):
        parse_target_color_spec("green", allowed_colors=COLORS)


# ---------------------------------------------------------------------------
# 2. Matching & min_color_ratio tests
# ---------------------------------------------------------------------------


def test_spec_matches_and_ratio_gating():
    red_strict = parse_target_color_spec("red", min_color_ratio=0.3)
    assert red_strict.matches(_det([0, 0, 10, 10], color="red", red_ratio=0.35))
    assert red_strict.matches(_det([0, 0, 10, 10], color="red", red_ratio=0.3))
    assert not red_strict.matches(_det([0, 0, 10, 10], color="red", red_ratio=0.29))
    assert not red_strict.matches(_det([0, 0, 10, 10], color="red"))  # missing ratio fails safely
    assert not red_strict.matches(_det([0, 0, 10, 10], color="red", red_ratio=float("nan")))
    assert not red_strict.matches(_det([0, 0, 10, 10], color="blue", red_ratio=0.9, blue_ratio=0.9))

    # Generic color_ratio fallback for non-red/blue labels
    green_spec = parse_target_color_spec("green", min_color_ratio=0.25)
    assert green_spec.matches(_det([0, 0, 10, 10], color="green", extra={"color_ratio": 0.4}))
    assert not green_spec.matches(_det([0, 0, 10, 10], color="green", extra={"color_ratio": 0.1}))

    # any_color with ratio checks max *_ratio when color has no matching <color>_ratio
    any_ratio = TargetColorSpec.any(min_color_ratio=0.2)
    assert any_ratio.matches(_det([0, 0, 10, 10], color="none", red_ratio=0.1, blue_ratio=0.25))
    assert not any_ratio.matches(_det([0, 0, 10, 10], color="none", red_ratio=0.1, blue_ratio=0.15))
    assert not any_ratio.matches(_det([0, 0, 10, 10], color="none"))

    # Exact case match parity with frozen tracker.py
    assert not TargetColorSpec.default_red().matches(_det([0, 0, 10, 10], color="RED"))
    assert not TargetColorSpec.default_red().matches("not-a-mapping")  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 3. Bit-exact parity with frozen Tracker(target_color="red")
# ---------------------------------------------------------------------------


def test_default_red_bit_exact_parity_with_frozen_tracker():
    proj = _make_projector()
    raw_tracker = Tracker(proj, hold_ticks=2, gate_m=3.0, lost_after=3, target_color="red")
    wrapped_inner = Tracker(proj, hold_ticks=2, gate_m=3.0, lost_after=3, target_color="red")
    adapter = ColorDecoupledTrackerAdapter(wrapped_inner, TargetColorSpec.default_red())

    img_size = (960, 540)
    # Multi-tick trajectory exercising ACQUIRE, TRACKING, TARGET_OUT_OF_VIEW, SWITCH, LOST, REACQUIRE
    frames = [
        # Tick 1: single red on CAM_A + blue + none distractors + bad bbox
        (
            1,
            0.5,
            {
                "CAM_A": [
                    _det([460, 200, 500, 270], color="red", score=0.92, red_ratio=0.55),
                    _det([100, 200, 140, 270], color="blue", score=0.95, blue_ratio=0.60),
                    _det([200, 200, 240, 270], color="none", score=0.80, red_ratio=0.05),
                    _det([float("nan"), 0, 10, 10], color="red", score=0.99),
                ],
                "CAM_B": [],
            },
        ),
        # Tick 2: red walks right toward CAM_B overlap
        (
            2,
            1.0,
            {
                "CAM_A": [_det([620, 200, 660, 270], color="red", score=0.88, red_ratio=0.50)],
                "CAM_B": [_det([220, 200, 260, 270], color="red", score=0.85, red_ratio=0.48)],
            },
        ),
        # Tick 3: only CAM_B sees red (gap on CAM_A = 1 < hold_ticks=2)
        (
            3,
            1.5,
            {
                "CAM_A": [_det([100, 200, 140, 270], color="blue", score=0.90)],
                "CAM_B": [_det([300, 180, 360, 270], color="red", score=0.91, red_ratio=0.52)],
            },
        ),
        # Tick 4: only CAM_B sees red (gap on CAM_A = 2 >= hold_ticks -> SWITCH to CAM_B)
        (
            4,
            2.0,
            {
                "CAM_A": [],
                "CAM_B": [_det([340, 180, 400, 270], color="red", score=0.93, red_ratio=0.54)],
            },
        ),
        # Ticks 5-7: target absent -> TARGET_OUT_OF_VIEW then LOST
        (5, 2.5, {"CAM_A": [], "CAM_B": [_det([340, 180, 400, 270], color="blue", score=0.95)]}),
        (6, 3.0, {"CAM_A": [], "CAM_B": []}),
        (7, 3.5, {"CAM_A": [], "CAM_B": []}),
        # Tick 8: red returns near last est -> REACQUIRE
        (
            8,
            4.0,
            {
                "CAM_A": [],
                "CAM_B": [_det([350, 180, 410, 270], color="red", score=0.94, red_ratio=0.58)],
            },
        ),
    ]

    for tick, t_s, dets in frames:
        raw_in = copy.deepcopy(dets)
        adapter_in = copy.deepcopy(dets)
        res_raw = raw_tracker.update(tick, raw_in, img_size, t_s)
        res_adapter = adapter.update(tick, adapter_in, img_size, t_s)
        assert res_adapter == res_raw
        # Frozen tracker mutates raw_in (adds est_xy), adapter MUST NOT mutate adapter_in
        assert adapter_in == dets
        assert adapter.state == raw_tracker.state
        assert adapter.active == raw_tracker.active
        assert adapter.est == raw_tracker.est
        assert adapter.lost == raw_tracker.lost


def test_default_red_parity_with_relock_enabled():
    proj = _make_projector()
    cfg = RelockConfig()
    raw_tracker = Tracker(proj, gate_m=3.0, lost_after=2, target_color="red", relock=cfg)
    adapter = ColorDecoupledTrackerAdapter(
        Tracker(proj, gate_m=3.0, lost_after=2, target_color="red", relock=cfg),
        TargetColorSpec.default_red(),
    )
    img_size = (960, 540)
    seq = [
        (
            1,
            0.5,
            {
                "CAM_A": [
                    _det([460, 200, 500, 270], color="red", score=0.9, red_ratio=0.6, blue_ratio=0.0),
                    _det([120, 200, 160, 270], color="blue", score=0.95, red_ratio=0.0, blue_ratio=0.7),
                    _det([220, 200, 260, 270], color="none", score=0.85, red_ratio=0.05, blue_ratio=0.05),
                ],
                "CAM_B": [
                    _det([460, 200, 500, 270], color="blue", score=0.92, red_ratio=0.0, blue_ratio=0.65),
                ],
            },
        ),
        (
            2,
            1.0,
            {
                "CAM_A": [
                    _det([460, 200, 500, 270], color="blue", score=0.93, red_ratio=0.0, blue_ratio=0.68),
                ],
                "CAM_B": [
                    _det([460, 200, 500, 270], color="none", score=0.88, red_ratio=0.04, blue_ratio=0.04),
                ],
            },
        ),
        # Far red candidate outside gate_m=3.0 alongside blue/none distractors -> triggers NEEDS_CONFIRM
        (
            3,
            1.5,
            {
                "CAM_A": [
                    _det([460, 200, 500, 270], color="none", score=0.91),
                ],
                "CAM_B": [
                    _det([460, 200, 500, 270], color="red", score=0.9, red_ratio=0.6, blue_ratio=0.0),
                    _det([300, 200, 340, 270], color="blue", score=0.96, red_ratio=0.0, blue_ratio=0.72),
                    _det([560, 200, 600, 270], color="none", score=0.89),
                ],
            },
        ),
    ]
    for tick, t_s, dets in seq:
        adapter_in = copy.deepcopy(dets)
        assert adapter.update(tick, adapter_in, img_size, t_s) == raw_tracker.update(
            tick, copy.deepcopy(dets), img_size, t_s
        )
        assert adapter_in == dets
    assert adapter.state == "NEEDS_CONFIRM"
    cand_id = raw_tracker.confirm_options
    first_id = next(iter(cand_id))
    assert adapter.confirm(first_id, 3, 1.5, by="user") == raw_tracker.confirm(first_id, 3, 1.5, by="user")


def test_blue_selection_omitted_spec_parity_with_frozen_tracker():
    proj = _make_projector()
    raw_tracker = Tracker(proj, hold_ticks=2, gate_m=3.0, lost_after=3, target_color="blue")
    wrapped_inner = Tracker(proj, hold_ticks=2, gate_m=3.0, lost_after=3, target_color="blue")
    # Omitting spec (spec=None) derives single-color "blue" from tracker.target_color
    adapter = ColorDecoupledTrackerAdapter(wrapped_inner)
    assert adapter.spec == parse_target_color_spec("blue")
    assert adapter.spec.single_color == "blue"

    img_size = (960, 540)
    frames = [
        # Tick 1: red/none distractors must not be bridged to blue; blue on CAM_A acquires
        (
            1,
            0.5,
            {
                "CAM_A": [
                    _det([100, 200, 140, 270], color="red", score=0.98, red_ratio=0.70),
                    _det([460, 200, 500, 270], color="blue", score=0.90, blue_ratio=0.58),
                    _det([200, 200, 240, 270], color="none", score=0.82, blue_ratio=0.05),
                    _det([float("nan"), 0, 10, 10], color="blue", score=0.99),
                ],
                "CAM_B": [],
            },
        ),
        # Tick 2: blue visible on both cameras
        (
            2,
            1.0,
            {
                "CAM_A": [_det([620, 200, 660, 270], color="blue", score=0.88, blue_ratio=0.52)],
                "CAM_B": [_det([220, 200, 260, 270], color="blue", score=0.86, blue_ratio=0.50)],
            },
        ),
        # Tick 3: only red on CAM_A, blue on CAM_B (gap=1 < hold_ticks=2)
        (
            3,
            1.5,
            {
                "CAM_A": [_det([620, 200, 660, 270], color="red", score=0.95, red_ratio=0.65)],
                "CAM_B": [_det([300, 180, 360, 270], color="blue", score=0.91, blue_ratio=0.54)],
            },
        ),
        # Tick 4: blue only on CAM_B (gap=2 >= hold_ticks -> SWITCH to CAM_B)
        (
            4,
            2.0,
            {
                "CAM_A": [],
                "CAM_B": [_det([340, 180, 400, 270], color="blue", score=0.93, blue_ratio=0.55)],
            },
        ),
        # Ticks 5-7: red/none distractors only -> TARGET_OUT_OF_VIEW then LOST
        (5, 2.5, {"CAM_A": [], "CAM_B": [_det([340, 180, 400, 270], color="red", score=0.96, red_ratio=0.70)]}),
        (6, 3.0, {"CAM_A": [], "CAM_B": [_det([340, 180, 400, 270], color="none", score=0.90)]}),
        (7, 3.5, {"CAM_A": [], "CAM_B": []}),
        # Tick 8: blue returns near last est -> REACQUIRE
        (
            8,
            4.0,
            {
                "CAM_A": [],
                "CAM_B": [_det([350, 180, 410, 270], color="blue", score=0.94, blue_ratio=0.60)],
            },
        ),
    ]

    for tick, t_s, dets in frames:
        raw_in = copy.deepcopy(dets)
        adapter_in = copy.deepcopy(dets)
        res_raw = raw_tracker.update(tick, raw_in, img_size, t_s)
        res_adapter = adapter.update(tick, adapter_in, img_size, t_s)
        assert res_adapter == res_raw
        assert adapter_in == dets
        assert adapter.state == raw_tracker.state
        assert adapter.active == raw_tracker.active
        assert adapter.est == raw_tracker.est
        assert adapter.lost == raw_tracker.lost
    assert adapter.state == "TRACKING"
    assert adapter.active == "CAM_B"


def test_omitted_spec_derivation_safety_and_explicit_override():
    proj = _make_projector()

    class _StubTracker:
        def __init__(self, target_color):
            self.target_color = target_color

    # Missing or unsafe/wildcard target_color falls back safely to default_red()
    assert ColorDecoupledTrackerAdapter(object()).spec == TargetColorSpec.default_red()
    for bad_color in [None, "", "   ", "any", "*", "ALL", "red,blue", "blue,", "dark blue", 123, True, ["blue"]]:
        stub_adapter = ColorDecoupledTrackerAdapter(_StubTracker(bad_color))
        assert stub_adapter.spec == TargetColorSpec.default_red()
        assert stub_adapter.set_spec(None) == TargetColorSpec.default_red()

    # Valid single color token on custom tracker is normalized and derived
    assert ColorDecoupledTrackerAdapter(_StubTracker("green")).spec == parse_target_color_spec("green")
    assert ColorDecoupledTrackerAdapter(_StubTracker("  Blue  ")).spec == parse_target_color_spec("blue")

    # set_spec(None) restores tracker's derived color on a blue Tracker
    blue_adapter = ColorDecoupledTrackerAdapter(Tracker(proj, target_color="blue"))
    assert blue_adapter.spec == parse_target_color_spec("blue")
    assert blue_adapter.set_spec("any") == TargetColorSpec.any()
    assert blue_adapter.set_spec(None) == parse_target_color_spec("blue")

    # Explicit spec=default_red() around a blue Tracker preserves explicit behavior
    explicit = ColorDecoupledTrackerAdapter(
        Tracker(proj, target_color="blue"),
        spec=TargetColorSpec.default_red(),
    )
    assert explicit.spec == TargetColorSpec.default_red()
    prepared = explicit.prepare_detections(
        {
            "CAM_A": [
                _det([460, 200, 500, 270], color="red", score=0.9),
                _det([100, 200, 140, 270], color="blue", score=0.95),
            ]
        },
        (960, 540),
    )
    assert len(prepared["CAM_A"]) == 1
    assert prepared["CAM_A"][0]["color"] == "blue"
    assert prepared["CAM_A"][0]["source_color"] == "red"


def test_bridge_color_rewrite_and_source_color_with_relock():
    proj = _make_projector()
    cfg = RelockConfig()
    inner = Tracker(proj, gate_m=3.0, lost_after=2, target_color="red", relock=cfg)
    adapter = ColorDecoupledTrackerAdapter(inner, spec=TargetColorSpec.any())
    img_size = (960, 540)

    # prepare_detections records source_color only when rewriting mismatched/missing color
    raw_dets = {
        "CAM_A": [
            _det([460, 200, 500, 270], color="red", score=0.9),
            _det([520, 200, 560, 270], color="blue", score=0.88),
            _det([580, 200, 620, 270], color=None, score=0.85),
        ]
    }
    snap = copy.deepcopy(raw_dets)
    prepared = adapter.prepare_detections(raw_dets, img_size)
    assert raw_dets == snap
    assert prepared["CAM_A"][0]["color"] == "red"
    assert "source_color" not in prepared["CAM_A"][0]
    assert prepared["CAM_A"][1]["color"] == "red"
    assert prepared["CAM_A"][1]["source_color"] == "blue"
    assert prepared["CAM_A"][2]["color"] == "red"
    assert prepared["CAM_A"][2]["source_color"] is None

    # Under any_color + relock, bridged candidates appear as inner tracker.target_color ("red")
    r1 = adapter.update(
        1,
        {"CAM_A": [_det([460, 200, 500, 270], color="red", score=0.9, red_ratio=0.6, blue_ratio=0.0)]},
        img_size,
        0.5,
    )
    assert r1["state"] == "TRACKING"
    adapter.update(2, {"CAM_A": [], "CAM_B": []}, img_size, 1.0)
    far_blue = {
        "CAM_A": [],
        "CAM_B": [_det([460, 200, 500, 270], color="blue", score=0.9, red_ratio=0.6, blue_ratio=0.0)],
    }
    far_snap = copy.deepcopy(far_blue)
    r3 = adapter.update(3, far_blue, img_size, 1.5)
    assert far_blue == far_snap
    assert r3["state"] == "NEEDS_CONFIRM"
    assert len(r3["confirm_candidates"]) == 1
    cand_id = r3["confirm_candidates"][0]["cand_id"]
    candidate, public = inner.confirm_options[cand_id]
    assert candidate.members[0][1]["color"] == "red"
    assert candidate.members[0][1]["source_color"] == "blue"
    if "color" in public:
        assert public["color"] == "red"


# ---------------------------------------------------------------------------
# 4. Non-red, multi-color, and any_color modes (without touching tracker.py)
# ---------------------------------------------------------------------------


def test_non_red_blue_and_custom_color_tracking():
    proj = _make_projector()
    # Underlying frozen Tracker stays at default target_color="red"
    adapter = ColorDecoupledTrackerAdapter(Tracker(proj, target_color="red"), spec="blue")
    img_size = (960, 540)
    dets = {
        "CAM_A": [
            _det([460, 200, 500, 270], color="red", score=0.99, red_ratio=0.7),
            _det([560, 200, 600, 270], color="blue", score=0.85, blue_ratio=0.6),
        ]
    }
    res = adapter.update(1, dets, img_size, 0.5)
    assert res["state"] == "TRACKING"
    assert res["active_cam"] == "CAM_A"
    # Foot u = 580 -> x = (580 - 480) / 500 * 5.0 = 1.0
    assert math.isclose(res["est_xy"][0], 1.0, abs_tol=1e-6)
    assert math.isclose(res["est_xy"][1], 0.0, abs_tol=1e-6)

    # Custom color ("green") not in frozen candidates.COLORS still projects and tracks!
    green_adapter = ColorDecoupledTrackerAdapter(Tracker(proj, target_color="red"), spec="green")
    green_dets = {"CAM_A": [_det([380, 200, 420, 270], color="green", score=0.9)]}
    green_res = green_adapter.update(1, green_dets, img_size, 0.5)
    assert green_res["state"] == "TRACKING"
    assert math.isclose(green_res["est_xy"][0], -0.8, abs_tol=1e-6)


def test_multi_color_allowlist_mode():
    proj = _make_projector()
    adapter = ColorDecoupledTrackerAdapter(Tracker(proj, target_color="red"), spec={"red", "blue"})
    img_size = (960, 540)

    # Tick 1: acquire on red
    r1 = adapter.update(1, {"CAM_A": [_det([460, 200, 500, 270], color="red", score=0.9)]}, img_size, 0.5)
    assert r1["state"] == "TRACKING"

    # Tick 2: clothing label flips to blue at nearby position -> still tracked!
    r2 = adapter.update(2, {"CAM_A": [_det([480, 200, 520, 270], color="blue", score=0.88)]}, img_size, 1.0)
    assert r2["state"] == "TRACKING"
    assert r2["lost_ticks"] == 0

    # Tick 3: only "none" detection -> filtered out -> TARGET_OUT_OF_VIEW
    r3 = adapter.update(3, {"CAM_A": [_det([480, 200, 520, 270], color="none", score=0.95)]}, img_size, 1.5)
    assert r3["lost_ticks"] == 1
    assert any(ev["type"] == "TARGET_OUT_OF_VIEW" for ev in r3["events"])


def test_any_color_mode_tracks_uncolored_and_missing_color_detections():
    proj = _make_projector()
    adapter = ColorDecoupledTrackerAdapter(Tracker(proj, target_color="red"), spec=TargetColorSpec.any())
    img_size = (960, 540)

    # Tick 1: color="none" (frozen tracker.project_detections would skip this!)
    r1 = adapter.update(1, {"CAM_A": [_det([460, 200, 500, 270], color="none", score=0.9)]}, img_size, 0.5)
    assert r1["state"] == "TRACKING"
    assert r1["est_xy"] is not None

    # Tick 2: missing "color" key entirely -> still tracked
    r2 = adapter.update(2, {"CAM_A": [_det([470, 200, 510, 270], color=None, score=0.92)]}, img_size, 1.0)
    assert r2["state"] == "TRACKING"
    assert r2["lost_ticks"] == 0


# ---------------------------------------------------------------------------
# 5. Non-mutation guarantees & compatible step interface
# ---------------------------------------------------------------------------


def test_filter_and_adapter_do_not_mutate_inputs():
    proj = _make_projector()
    adapter = ColorDecoupledTrackerAdapter(Tracker(proj, target_color="red"), spec="any")
    dets = {
        "CAM_A": [
            {"bbox": [460.0, 200.0, 500.0, 270.0], "score": 0.9, "color": "blue", "blue_ratio": 0.6},
            {"bbox": [100.0, 200.0, 140.0, 270.0], "score": 0.8, "color": "none"},
        ],
        "CAM_B": [],
    }
    snapshot = copy.deepcopy(dets)

    filtered = filter_detections_by_spec(dets, parse_target_color_spec("blue"))
    assert dets == snapshot
    assert list(filtered.keys()) == ["CAM_A", "CAM_B"]
    assert len(filtered["CAM_A"]) == 1
    # Mutating filtered output must not leak back to input
    filtered["CAM_A"][0]["bbox"][0] = -999.0
    filtered["CAM_A"][0]["color"] = "mutated"
    assert dets == snapshot

    projected = adapter.project_detections(dets, (960, 540))
    assert dets == snapshot
    assert "est_xy" not in dets["CAM_A"][0]
    assert projected["CAM_A"][0]["est_xy"] is not None

    adapter.update(1, dets, (960, 540), 0.5)
    assert dets == snapshot

    cand = {"tick": 2, "cam": "CAM_A", "est_xy": [0.0, 0.0], "bbox": [460.0, 200.0, 500.0, 270.0], "color": "blue"}
    cand_snap = copy.deepcopy(cand)
    adapter.seed(cand, 1.0, "USER_PICK")
    assert cand == cand_snap


def test_compatible_step_interface_tracker():
    class FakeStepTracker:
        def __init__(self):
            self.calls = []

        def step(self, tick, dets, img_size, *, t_s=None, projected=False):
            self.calls.append((tick, dets, img_size, t_s, projected))
            return {"state": "TRACKING", "count": sum(len(v) for v in dets.values())}

    fake = FakeStepTracker()
    adapter = ColorDecoupledTrackerAdapter(fake, spec="blue")
    dets = {
        "CAM_A": [
            _det([0, 0, 10, 10], color="red"),
            _det([0, 0, 10, 10], color="blue"),
        ]
    }
    res = adapter.step(1, dets, (960, 540), t_s=0.5)
    assert res == {"state": "TRACKING", "count": 1}
    assert len(fake.calls) == 1
    assert fake.calls[0][1]["CAM_A"][0]["color"] == "blue"


def test_adapter_projected_true_set_spec_and_errors():
    proj = _make_projector()
    adapter = ColorDecoupledTrackerAdapter(Tracker(proj, target_color="red"), spec="red")
    assert adapter.set_spec(TargetColorSpec.from_colors(["blue"])) == parse_target_color_spec("blue")
    assert adapter.set_spec(TargetColorSpec.from_colors("red, blue")) == parse_target_color_spec({"red", "blue"})

    # Pre-projected detections (projected=True) bypass projection and preserve est_xy
    pre_projected = {
        "CAM_A": [
            {"bbox": [460.0, 200.0, 500.0, 270.0], "score": 0.9, "color": "blue", "est_xy": [1.25, -0.5]},
        ]
    }
    snap = copy.deepcopy(pre_projected)
    res = adapter.update(1, pre_projected, (960, 540), 0.5, projected=True)
    assert res["state"] == "TRACKING"
    assert res["est_xy"] == [1.25, -0.5]
    assert pre_projected == snap

    with pytest.raises(TypeError):
        filter_detections_by_spec({}, "red")  # type: ignore[arg-type]

    bad_adapter = ColorDecoupledTrackerAdapter(object(), spec="red")
    with pytest.raises(TypeError, match="TRACKER_INTERFACE_UNSUPPORTED"):
        bad_adapter.update(1, {}, (960, 540), 0.5)
