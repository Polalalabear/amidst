"""Causal appearance and motion association for the fixed 5 Hz replay."""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import mean

ARMS = (
    "cap3",
    "immediate",
    "cap1",
    "cap2",
    "no_direction",
    "no_history",
    "no_colour",
    "no_reid",
)


def signature(rgb, box):
    """Central lower-body strip. Sort each channel separately to limit background effects."""
    import numpy as np
    from PIL import Image

    crop = rgb.crop(tuple(round(x) for x in box)).resize((14, 32), Image.Resampling.BILINEAR)
    pixels = np.asarray(crop)[16:27, 3:11].reshape(88, 3)
    quantiles = np.sort(pixels, axis=0)[[8, 26, 44]].astype(float)
    light = float(quantiles.mean())
    return light, float(quantiles[1:].mean()), tuple(quantiles.mean(axis=0) - light)


@dataclass(frozen=True)
class Candidate:
    tick: int
    cam: str
    box: tuple
    x: float
    y: float
    confidence: float
    cosine: float
    signature: tuple
    seed: bool = False

    @property
    def height(self):
        return self.box[3] - self.box[1]

    def distance(self, other):
        return math.hypot(self.x - other.x, self.y - other.y)

    def image_cost(self, other):
        a, b = self.box, other.box
        delta = math.hypot((a[0] + a[2] - b[0] - b[2]) / 2, a[3] - b[3])
        return delta / max(10, self.height, other.height) + 0.25 * abs(
            math.log(self.height / other.height)
        )

    def colour_cost(self, ref):
        level, mid, chroma = self.signature
        base, target, tone = ref.signature
        if max(map(abs, tone)) >= 35:
            return 1.0
        scale = 1 + max(0, 30 - self.height) / 50
        diff = mean(abs(x - y) for x, y in zip(chroma, tone, strict=True))
        return min(
            3, (0.5 * abs(level - base) + 0.5 * abs(mid - target) + 1.1 * diff) / (18 * scale)
        )


class Tracker:
    """One online state per clip. The latent track may advance during a display gap."""

    def __init__(self, arm="cap2"):
        if arm not in ARMS:
            raise ValueError(arm)
        self.arm = arm
        self.tick = -1
        self.ref = self.last = self.shown = None
        self.dx = self.dy = 0
        self.history = []
        self.parents = {}
        self.pending = None
        self.wait = self.gap = self.lost = 0

    def _link(self, a):
        matches = []
        for n, old in enumerate(reversed(self.history), 1):
            for b in old:
                if a.cam == b.cam:
                    cost = a.image_cost(b) / n
                    matches.append((cost + 0.09 * n, cost, b))
        if matches:
            _, cost, parent = min(matches, key=lambda m: m[0])
            if cost < 0.30:
                self.parents[a] = parent

    def _score(self, a, group, colour):
        b = self.last
        gap = a.tick - b.tick
        distance = a.distance(b)
        follow = a.cam == b.cam and a.image_cost(b) < 0.29 * min(2, gap)
        if distance > 0.65 + 0.52 * gap and not follow:
            return -math.inf
        prev = self.parents.get(a)
        if gap > 3 and prev is None and self.arm != "no_history":
            return -math.inf
        while prev and prev.tick > b.tick:
            prev = self.parents.get(prev)
        projected = math.hypot(a.x - b.x - self.dx * min(gap, 4), a.y - b.y - self.dy * min(gap, 4))
        score = 1.65 + 0.5 * a.confidence + 0.45 * min(1, a.height / 55) - 0.5
        if self.arm != "no_reid":
            score += 0.65 * max(-1.5, min(1.5, (a.cosine - 0.65) / 0.15))
        if self.arm != "no_colour":
            score += 1 - colour
        score -= min(3, projected / (0.42 + 0.25 * gap)) + min(1.55, (gap - 1) * 0.32)
        if gap > 3 and self.arm != "no_direction":
            speed = math.hypot(self.dx, self.dy)
            dot = (a.x - b.x) * self.dx + (a.y - b.y) * self.dy
            score -= 0.6 * min(1, speed / 0.16) * (1 - dot / max(speed * distance, 0.001))
        if follow:
            score += 0.8
        if prev and prev.distance(b) > 1.5 and abs(prev.tick - b.tick) <= 2:
            score -= 0.9
        if any(c.cam != a.cam and a.distance(c) < 0.85 for c in group):
            score += 0.12
        return score

    def _select(self, group, colour):
        best, top = None, 0.15
        for a in group:
            score = self._score(a, group, colour[a])
            if score > top:
                best, top = a, score
        if not best:
            return None
        gap = best.tick - self.last.tick
        if gap <= 3:
            self.dx = 0.56 * self.dx + 0.44 * (best.x - self.last.x) / gap
            self.dy = 0.56 * self.dy + 0.44 * (best.y - self.last.y) / gap
            scale = max(1, math.hypot(self.dx, self.dy) / 0.36)
            self.dx /= scale
            self.dy /= scale
        else:
            self.dx = self.dy = 0
        self.last = best

        def quality(a):
            q = min(1, a.height / 55) + 0.8 * a.confidence + 1.55 * (a.cam == self.shown.cam)
            if self.arm != "no_reid":
                q += 0.25 * a.cosine
            if self.arm != "no_colour":
                q -= 0.1 * colour[a]
            return q

        views = [a for a in group if a is best or (a.cam != best.cam and a.distance(best) <= 1.55)]
        return max(views, key=quality)

    def _confirm(self, view):
        if view is None:
            self.pending = None
            self.gap += 1
            return None
        if self.shown and self.shown.cam != view.cam and self.arm != "immediate":
            if self.pending != view.cam:
                self.pending = view.cam
                self.wait = (
                    2 if self.gap >= 3 else (3 if view.height <= 0.65 * self.shown.height else 0)
                )
                self.wait = min(self.wait, {"cap1": 1, "cap3": 3}.get(self.arm, 2))
            if self.wait:
                self.wait -= 1
                return None
        self.pending = None
        self.gap = 0
        self.shown = view
        return view

    def step(self, tick, group):
        if tick != self.tick + 1 or any(a.tick != tick for a in group):
            raise ValueError("non-causal or incomplete input")
        self.tick = tick
        seeds = [a for a in group if a.seed]
        if len(seeds) > 1 or (self.ref and seeds):
            raise ValueError("ambiguous or repeated acquisition")
        if not self.ref and not seeds:
            return self._row(None)
        for a in group:
            self._link(a)
        self.history = self.history[-2:] + [group]
        if seeds:
            self.ref = self.last = view = seeds[0]
        else:
            colour = {a: a.colour_cost(self.ref) for a in group}
            view = self._select(group, colour)
        return self._row(self._confirm(view))

    def _row(self, view):
        self.lost = 0 if view or not self.ref else self.lost + 1
        tracking = dict(
            active_cam=view.cam if view else None,
            est_xy=[view.x, view.y] if view else None,
            box=list(view.box) if view else None,
            state="TRACKING" if view else ("LOST" if self.ref else "NO_SEED"),
            lost_ticks=self.lost,
        )
        return dict(
            tick=self.tick,
            tracking=tracking,
            events=[{"type": "ACQUIRE"}] if view and view.seed else [],
            ranking=[],
        )
