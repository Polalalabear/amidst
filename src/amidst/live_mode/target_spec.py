"""Safe decoupling layer for LIVE target color filtering (Issue #927).

Provides a typed ``TargetColorSpec`` value object, deterministic parser,
non-mutating detection filter, and ``ColorDecoupledTrackerAdapter`` that wraps
frozen ``live_mode.tracker.Tracker`` (or a compatible step interface) without
modifying SHA-locked LIVE Baseline files (``tracker.py``, ``color.py``, ``server.py``).

Backward compatibility scope:
    When ``ColorDecoupledTrackerAdapter(tracker)`` is constructed with
    ``spec=None``, it derives a single-color spec from ``tracker.target_color``
    when valid (e.g. ``"red"`` or ``"blue"``) and falls back to
    ``TargetColorSpec.default_red()`` otherwise. For a single-color spec
    matching ``tracker.target_color``, ground-plane projection and candidate
    filtering match frozen ``Tracker`` on its ``cands`` path without mutating
    caller detection dicts.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from numbers import Real
from typing import Any

from .candidates import COLORS, finite_point

DEFAULT_TARGET_COLOR: str = "red"
ANY_COLOR_TOKENS: frozenset[str] = frozenset({"any", "*", "all"})
_ALLOWED_MAPPING_KEYS: frozenset[str] = frozenset({"color", "colors", "any_color", "min_color_ratio"})


def _is_finite_real(value: Any) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(float(value))


def _normalize_color_token(token: Any) -> str:
    if not isinstance(token, str):
        raise ValueError("TARGET_COLOR_INVALID")
    cleaned = token.strip().lower()
    if not cleaned:
        raise ValueError("TARGET_COLOR_EMPTY")
    if any(ch.isspace() for ch in cleaned):
        raise ValueError("TARGET_COLOR_INVALID")
    return cleaned


def _clone_det(det: Mapping[str, Any]) -> dict[str, Any]:
    """Return a non-aliasing shallow copy of a detection dict (copying bbox/est_xy lists)."""
    cloned = dict(det)
    for key in ("bbox", "est_xy"):
        val = cloned.get(key)
        if isinstance(val, list):
            cloned[key] = list(val)
    return cloned


@dataclass(frozen=True)
class TargetColorSpec:
    """Typed specification for LIVE target clothing-color filtering.

    Modes:
      - Single color (default ``"red"``): ``colors=frozenset({"red"}), any_color=False``.
      - Multi-color allowlist: ``colors=frozenset({"red", "blue"}), any_color=False``.
      - Color-agnostic / Re-ID-first: ``colors=frozenset(), any_color=True``.
      - Optional ``min_color_ratio`` in ``[0.0, 1.0]`` gates detections by their
        clothing-color ratio (``<color>_ratio`` or generic ``color_ratio``).
    """

    colors: frozenset[str] = frozenset({DEFAULT_TARGET_COLOR})
    any_color: bool = False
    min_color_ratio: float | None = None

    def __post_init__(self) -> None:
        if type(self.any_color) is not bool:
            raise ValueError("TARGET_COLOR_INVALID")
        if not isinstance(self.colors, frozenset):
            raise ValueError("TARGET_COLOR_INVALID")
        for token in self.colors:
            normalized = _normalize_color_token(token)
            if normalized != token:
                raise ValueError("TARGET_COLOR_INVALID")
            if token in ANY_COLOR_TOKENS:
                raise ValueError("TARGET_COLOR_AMBIGUOUS")
        if self.any_color:
            if self.colors:
                raise ValueError("TARGET_COLOR_AMBIGUOUS")
        else:
            if not self.colors:
                raise ValueError("TARGET_COLOR_EMPTY")
        if self.min_color_ratio is not None:
            if not _is_finite_real(self.min_color_ratio):
                raise ValueError("INVALID_MIN_COLOR_RATIO")
            ratio = float(self.min_color_ratio)
            if not 0.0 <= ratio <= 1.0:
                raise ValueError("INVALID_MIN_COLOR_RATIO")

    @classmethod
    def default_red(cls) -> TargetColorSpec:
        """Exact LIVE Baseline default: single color ``"red"``, no ratio gate."""
        return cls(colors=frozenset({DEFAULT_TARGET_COLOR}), any_color=False, min_color_ratio=None)

    @classmethod
    def any(cls, *, min_color_ratio: float | None = None) -> TargetColorSpec:
        """Color-agnostic mode (disables color label filtering)."""
        return cls(colors=frozenset(), any_color=True, min_color_ratio=min_color_ratio)

    @classmethod
    def from_colors(
        cls,
        colors: Iterable[str],
        *,
        min_color_ratio: float | None = None,
        allowed_colors: Iterable[str] | None = None,
    ) -> TargetColorSpec:
        """Build a spec from an iterable of color names."""
        if isinstance(colors, str):
            return parse_target_color_spec(
                colors,
                min_color_ratio=min_color_ratio,
                allowed_colors=allowed_colors,
            )
        return parse_target_color_spec(
            list(colors),
            min_color_ratio=min_color_ratio,
            allowed_colors=allowed_colors,
        )

    @property
    def is_default_red(self) -> bool:
        return (
            not self.any_color
            and self.colors == frozenset({DEFAULT_TARGET_COLOR})
            and self.min_color_ratio is None
        )

    @property
    def is_single_color(self) -> bool:
        return not self.any_color and len(self.colors) == 1

    @property
    def single_color(self) -> str | None:
        return next(iter(self.colors)) if self.is_single_color else None

    def color_ratio_for(self, det: Mapping[str, Any]) -> float | None:
        """Extract the relevant clothing-color ratio from a detection dict, if finite."""
        raw_color = det.get("color")
        if isinstance(raw_color, str):
            key = f"{raw_color}_ratio"
            if key in det:
                val = det[key]
                return float(val) if _is_finite_real(val) else None
        if "color_ratio" in det:
            val = det["color_ratio"]
            return float(val) if _is_finite_real(val) else None
        if self.any_color:
            ratios = [
                float(val)
                for key, val in det.items()
                if isinstance(key, str) and key.endswith("_ratio") and _is_finite_real(val)
            ]
            if ratios:
                return max(ratios)
        return None

    def matches(self, det: Mapping[str, Any]) -> bool:
        """Return True iff ``det`` satisfies this color and ratio specification."""
        if not isinstance(det, Mapping):
            return False
        if not self.any_color:
            raw_color = det.get("color")
            if not isinstance(raw_color, str) or raw_color not in self.colors:
                return False
        if self.min_color_ratio is not None:
            ratio = self.color_ratio_for(det)
            if ratio is None or ratio < float(self.min_color_ratio):
                return False
        return True

    def to_dict(self) -> dict[str, Any]:
        """JSON-serializable summary for telemetry, diagnostics, or /config."""
        return {
            "colors": sorted(self.colors),
            "any_color": self.any_color,
            "min_color_ratio": self.min_color_ratio,
        }


def _validate_allowed_colors(spec: TargetColorSpec, allowed_colors: Iterable[str] | None) -> TargetColorSpec:
    if allowed_colors is None or spec.any_color:
        return spec
    allowed = frozenset(_normalize_color_token(c) for c in allowed_colors)
    if not spec.colors <= allowed:
        raise ValueError("COLOR_UNSUPPORTED")
    return spec


def _tokens_to_spec(tokens: list[str], min_color_ratio: float | None) -> TargetColorSpec:
    if not tokens:
        raise ValueError("TARGET_COLOR_EMPTY")
    normalized = [_normalize_color_token(tok) for tok in tokens]
    has_any = any(tok in ANY_COLOR_TOKENS for tok in normalized)
    if has_any:
        if len(set(normalized)) > 1:
            raise ValueError("TARGET_COLOR_AMBIGUOUS")
        return TargetColorSpec.any(min_color_ratio=min_color_ratio)
    return TargetColorSpec(colors=frozenset(normalized), any_color=False, min_color_ratio=min_color_ratio)


def parse_target_color_spec(
    raw: Any = None,
    *,
    min_color_ratio: float | None = None,
    allowed_colors: Iterable[str] | None = None,
) -> TargetColorSpec:
    """Parse user/config/CLI input into a normalized ``TargetColorSpec``.

    Accepted forms:
      - ``None`` -> ``TargetColorSpec.default_red()`` (or with ``min_color_ratio``).
      - ``TargetColorSpec`` -> returned as-is (or updated with ``min_color_ratio``).
      - ``str`` -> single color (``"red"``), comma-separated allowlist (``"red, blue"``),
        or color-agnostic sentinel (``"any"``, ``"*"``, ``"all"``).
      - ``set | frozenset | list | tuple`` of color strings -> allowlist (or ``["any"]``).
      - ``Mapping`` -> ``{"color": ...}`` / ``{"colors": ...}`` / ``{"any_color": True}``
        with optional ``"min_color_ratio"``.
    """
    if raw is None:
        spec = TargetColorSpec(
            colors=frozenset({DEFAULT_TARGET_COLOR}),
            any_color=False,
            min_color_ratio=min_color_ratio,
        )
        return _validate_allowed_colors(spec, allowed_colors)

    if isinstance(raw, TargetColorSpec):
        spec = (
            raw
            if min_color_ratio is None
            else TargetColorSpec(
                colors=raw.colors,
                any_color=raw.any_color,
                min_color_ratio=min_color_ratio,
            )
        )
        return _validate_allowed_colors(spec, allowed_colors)

    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            raise ValueError("TARGET_COLOR_EMPTY")
        parts = stripped.split(",")
        spec = _tokens_to_spec(parts, min_color_ratio)
        return _validate_allowed_colors(spec, allowed_colors)

    if isinstance(raw, Mapping):
        unknown = set(raw.keys()) - _ALLOWED_MAPPING_KEYS
        if unknown:
            raise ValueError("TARGET_COLOR_INVALID")
        ratio = raw.get("min_color_ratio") if min_color_ratio is None else min_color_ratio
        any_flag = raw.get("any_color", False)
        if type(any_flag) is not bool:
            raise ValueError("TARGET_COLOR_INVALID")
        has_color = "color" in raw and raw["color"] is not None
        has_colors = "colors" in raw and raw["colors"] is not None
        if has_color and has_colors:
            raise ValueError("TARGET_COLOR_AMBIGUOUS")
        if any_flag:
            if has_color or has_colors:
                raise ValueError("TARGET_COLOR_AMBIGUOUS")
            return TargetColorSpec.any(min_color_ratio=ratio)
        if has_color:
            return parse_target_color_spec(
                raw["color"],
                min_color_ratio=ratio,
                allowed_colors=allowed_colors,
            )
        if has_colors:
            if isinstance(raw["colors"], (str, Mapping)):
                raise ValueError("TARGET_COLOR_INVALID")
            return parse_target_color_spec(
                raw["colors"],
                min_color_ratio=ratio,
                allowed_colors=allowed_colors,
            )
        raise ValueError("TARGET_COLOR_EMPTY")

    if isinstance(raw, (set, frozenset, list, tuple)):
        if not raw:
            raise ValueError("TARGET_COLOR_EMPTY")
        tokens = list(raw)
        if any(not isinstance(item, str) for item in tokens):
            raise ValueError("TARGET_COLOR_INVALID")
        spec = _tokens_to_spec(tokens, min_color_ratio)
        return _validate_allowed_colors(spec, allowed_colors)

    raise ValueError("TARGET_COLOR_INVALID")


def filter_detections_by_spec(
    dets_by_cam: Mapping[str, Sequence[Mapping[str, Any]]],
    spec: TargetColorSpec,
) -> dict[str, list[dict[str, Any]]]:
    """Filter per-camera detections by ``spec`` without mutating inputs.

    Preserves every camera key in ``dets_by_cam`` (with an empty list when no
    detection in that camera matches) and returns cloned detection dicts.
    """
    if not isinstance(spec, TargetColorSpec):
        raise TypeError("spec must be a TargetColorSpec")
    return {
        cam: [_clone_det(det) for det in detections if spec.matches(det)]
        for cam, detections in dets_by_cam.items()
    }


def _default_spec_for_tracker(tracker: Any) -> TargetColorSpec:
    """Derive a safe default single-color spec from ``tracker.target_color``.

    Falls back to ``TargetColorSpec.default_red()`` when ``tracker`` has no
    ``target_color`` attribute or its value is not a valid single literal color
    token (e.g. non-string, empty, contains whitespace or commas, or is an
    ``ANY_COLOR_TOKENS`` wildcard).
    """
    raw_color = getattr(tracker, "target_color", None)
    if not isinstance(raw_color, str) or "," in raw_color:
        return TargetColorSpec.default_red()
    try:
        token = _normalize_color_token(raw_color)
    except ValueError:
        return TargetColorSpec.default_red()
    if token in ANY_COLOR_TOKENS:
        return TargetColorSpec.default_red()
    return TargetColorSpec(colors=frozenset({token}), any_color=False, min_color_ratio=None)


class ColorDecoupledTrackerAdapter:
    """Non-invasive wrapper applying ``TargetColorSpec`` around ``Tracker``.

    Frozen ``live_mode.tracker.Tracker`` hard-filters candidates by
    ``det.get("color") == self.target_color`` and only projects detections whose
    color is in ``candidates.COLORS``. This adapter decouples target-color
    selection from ``Tracker`` by:

      1. Filtering detections with ``filter_detections_by_spec`` (never mutating
         the caller's ``dets_by_cam`` or detection dicts).
      2. Projecting all spec-matched detections onto the ground plane via
         ``tracker.proj.ground`` using the exact formula from ``Tracker``, so
         non-``COLORS`` labels (e.g. ``"none"`` or ``"green"`` under
         ``any_color=True``) are projected identically.
      3. Bridging the internal copied detection's ``"color"`` field to
         ``tracker.target_color`` (recording the original value in
         ``"source_color"`` on the internal copy) before forwarding to
         ``tracker.update(..., projected=True)``.

    Default spec & parity limits:
      - When ``spec`` is omitted (``None``), the adapter derives a single-color
        spec from ``tracker.target_color`` if it is a valid single color token
        (falling back to ``TargetColorSpec.default_red()`` otherwise).
      - For single-color specs matching ``tracker.target_color`` (such as
        omitting ``spec`` on ``Tracker(..., target_color="red")`` or
        ``Tracker(..., target_color="blue")``), no color rewriting occurs and
        ``update``/``confirm`` outputs match frozen ``Tracker`` on the tested
        tracking and relock sequences, while intentionally not mutating caller
        ``dets_by_cam`` inputs. Pre-filtering relies on frozen ``Tracker.update``
        only consuming detections with ``det.get("color") == self.target_color``.
      - Under multi-color, ``any_color``, or mismatched single-color specs, the
        bridge rewrites every matched detection's ``"color"`` to
        ``tracker.target_color`` on the internal copy (keeping the original in
        ``"source_color"``). Because frozen ``Tracker`` and ``RelockPolicy`` read
        only ``"color"`` and ignore ``"source_color"``, relock candidates and
        tracker internals surface all bridged detections under
        ``tracker.target_color``.
    """

    def __init__(
        self,
        tracker: Any,
        spec: TargetColorSpec | str | Iterable[str] | Mapping[str, Any] | None = None,
    ) -> None:
        self.tracker = tracker
        self._spec = (
            _default_spec_for_tracker(tracker)
            if spec is None
            else parse_target_color_spec(spec)
        )

    @property
    def spec(self) -> TargetColorSpec:
        return self._spec

    def set_spec(
        self,
        spec: TargetColorSpec | str | Iterable[str] | Mapping[str, Any] | None,
    ) -> TargetColorSpec:
        self._spec = (
            _default_spec_for_tracker(self.tracker)
            if spec is None
            else parse_target_color_spec(spec)
        )
        return self._spec

    @property
    def state(self) -> Any:
        return getattr(self.tracker, "state", None)

    @property
    def active(self) -> Any:
        return getattr(self.tracker, "active", None)

    @property
    def est(self) -> Any:
        return getattr(self.tracker, "est", None)

    @property
    def lost(self) -> Any:
        return getattr(self.tracker, "lost", None)

    @property
    def events(self) -> list[dict[str, Any]]:
        return list(getattr(self.tracker, "events", ()))

    def project_detections(
        self,
        dets_by_cam: Mapping[str, Sequence[Mapping[str, Any]]],
        img_size: tuple[int, int],
    ) -> dict[str, list[dict[str, Any]]]:
        """Return a spec-filtered, ground-projected copy without mutating inputs."""
        filtered = filter_detections_by_spec(dets_by_cam, self._spec)
        proj = getattr(self.tracker, "proj", None)
        if proj is None:
            return filtered
        img_w, img_h = img_size
        for cam, detections in filtered.items():
            for det in detections:
                bbox = det.get("bbox")
                xy = None
                if finite_point(bbox, 4):
                    x0, _, x1, y1 = bbox
                    xy = proj.ground(cam, x0 / 2 + x1 / 2, y1, img_w, img_h)
                det["est_xy"] = xy if finite_point(xy, 2) else None
        return filtered

    def prepare_detections(
        self,
        dets_by_cam: Mapping[str, Sequence[Mapping[str, Any]]],
        img_size: tuple[int, int],
        *,
        projected: bool = False,
    ) -> dict[str, list[dict[str, Any]]]:
        """Filter, optionally project, and bridge detection colors for the inner tracker.

        When a matched detection's ``"color"`` differs from ``tracker.target_color``,
        the internal copy records the original value in ``"source_color"`` and sets
        ``"color"`` to ``tracker.target_color``. Frozen ``Tracker``/``RelockPolicy``
        only read ``"color"``, so bridged relock candidates appear as
        ``tracker.target_color``.
        """
        if projected:
            prepared = filter_detections_by_spec(dets_by_cam, self._spec)
        else:
            prepared = self.project_detections(dets_by_cam, img_size)

        bridge_color = getattr(self.tracker, "target_color", None)
        if isinstance(bridge_color, str):
            for detections in prepared.values():
                for det in detections:
                    if det.get("color") != bridge_color:
                        det.setdefault("source_color", det.get("color"))
                        det["color"] = bridge_color
        return prepared

    def update(
        self,
        tick: int,
        dets_by_cam: Mapping[str, Sequence[Mapping[str, Any]]],
        img_size: tuple[int, int],
        t_s: float | None = None,
        *,
        projected: bool = False,
    ) -> dict[str, Any]:
        """Run one tracking step with ``self.spec`` applied without mutating inputs."""
        prepared = self.prepare_detections(dets_by_cam, img_size, projected=projected)
        has_proj = getattr(self.tracker, "proj", None) is not None
        effective_projected = bool(projected or has_proj)
        if hasattr(self.tracker, "update"):
            return self.tracker.update(tick, prepared, img_size, t_s, projected=effective_projected)
        if hasattr(self.tracker, "step"):
            return self.tracker.step(tick, prepared, img_size, t_s=t_s, projected=effective_projected)
        raise TypeError("TRACKER_INTERFACE_UNSUPPORTED")

    def step(
        self,
        tick: int,
        dets_by_cam: Mapping[str, Sequence[Mapping[str, Any]]],
        img_size: tuple[int, int],
        t_s: float | None = None,
        *,
        projected: bool = False,
    ) -> dict[str, Any]:
        """Alias for ``update`` for step-oriented callers."""
        return self.update(tick, dets_by_cam, img_size, t_s=t_s, projected=projected)

    def seed(self, candidate: Mapping[str, Any], capture_s: float, by: str) -> dict[str, Any]:
        """Forward manual/auto seeding without mutating the caller's candidate dict."""
        return self.tracker.seed(_clone_det(candidate), capture_s, by)

    def confirm(self, cand_id: str, tick: int, t_s: float, *, by: str) -> dict[str, Any]:
        """Forward relock confirmation to the wrapped tracker."""
        return self.tracker.confirm(cand_id, tick, t_s, by=by)


__all__ = [
    "ANY_COLOR_TOKENS",
    "COLORS",
    "ColorDecoupledTrackerAdapter",
    "DEFAULT_TARGET_COLOR",
    "TargetColorSpec",
    "filter_detections_by_spec",
    "parse_target_color_spec",
]
