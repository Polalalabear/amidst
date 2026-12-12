"""Analytical sizing for a building. No capture, inference or network connections."""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass
from math import ceil, isfinite
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "report/data/cross_model_tracking.csv"


@dataclass(frozen=True)
class Campus:
    cameras: int = 100
    primary_mbps: float = 4.0
    secondary_mbps: float = 0.8
    days: int = 30
    retention_fill: float = 0.8
    measured_fps: float = 150.0
    utilization: float = 0.7

    def __post_init__(self):
        if any(type(n) is not int or n < 1 for n in (self.cameras, self.days)):
            raise ValueError("Camera and day counts must be positive integers")
        if any(not isfinite(x) or x <= 0 for x in
               (self.primary_mbps, self.measured_fps, self.retention_fill, self.utilization)):
            raise ValueError("Rates and fractions must be positive and finite")
        if not isfinite(self.secondary_mbps) or self.secondary_mbps < 0:
            raise ValueError("Secondary bitrate must be non-negative")
        if self.utilization > 1 or self.retention_fill > 1:
            raise ValueError("Fractions cannot exceed 1")

    def load(self, rates: dict[int, int]) -> dict:
        if (not all(type(rate) is int and type(count) is int and rate > 0 and count >= 0
                    for rate, count in rates.items()) or sum(rates.values()) != self.cameras):
            raise ValueError("Specify a positive analysis rate for every camera")
        demand = sum(rate * count for rate, count in rates.items())
        active = ceil(demand / (self.measured_fps * self.utilization))
        return dict(frames_s=demand, active=active, one_gpu_failure=active + 1,
                    dual_gpu_nodes_for_one_node_failure=ceil(active / 2) + 1,
                    minimum_fps_per_active_gpu=demand / (active * self.utilization))

    def storage(self) -> dict:
        write = self.primary_mbps * self.cameras / 8
        tb = write * 86400 * self.days / 1e6
        return dict(ingress_mbps=self.cameras * (self.primary_mbps + self.secondary_mbps),
                    write_MB_s=write, recording_TB=tb, usable_TB=round(tb / self.retention_fill, 9),
                    segments_per_second=self.cameras / 2,
                    ten_minute_all_camera_GB=write * 600 / 1000)


def grade(*, total: int, visible: int, correct: int, wrong: int, false_lock: int) -> dict:
    """One 10-minute target timeline. Use integer counts for both acceptance boundaries."""
    if (any(type(n) is not int or n < 0 for n in (total, visible, correct, wrong, false_lock))
            or not total or visible > total or wrong + correct > visible or false_lock > total - visible):
        raise ValueError("Inconsistent counts")
    error = wrong + false_lock
    missing = visible - correct - wrong
    return dict(recall_pct=100 * correct / visible if visible else None,
                wrong_lock_pct=100 * error / total,
                false_alarm_pct=100 * false_lock / (total - visible) if visible < total else None,
                wrong_seconds=600 * error / total,
                wrong_or_missing_seconds=600 * (error + missing) / total,
                passes=bool(visible and 5 * correct >= 4 * visible and 10 * error < total),
                passes_including_missing=bool(visible and 5 * correct >= 4 * visible
                                              and 10 * (error + missing) < total))


def projections(source: Path = SOURCE) -> list[dict]:
    """Scale existing aggregates to 600 s, preserving the source visibility mix."""
    result = []
    with source.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["comparison"] not in ("frozen_reference", "full_ek_measured"):
                continue
            n, v, c, w, b = (int(row[k]) for k in ("all_ticks", "visible_ticks", "correct_ticks",
                                                     "visible_wrong_ticks", "blind_false_lock_ticks"))
            if (n, v) != (7058, 5450) or w + b != int(row["all_wrong_lock_ticks"]):
                raise ValueError("Expected the same scored 28-clip protocol for all methods")
            result.append(dict(model=row["model"], policy=row["policy"], tau=row["tau"],
                               **grade(total=n, visible=v, correct=c, wrong=w, false_lock=b)))
    if not result:
        raise ValueError("No comparable evidence")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fps-per-gpu", type=float, default=150, help="Assumed sustained pipeline FPS")
    p.add_argument("--cameras", type=int, default=100)
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--active-cameras", type=int, help="Cameras analyzed at 5 Hz under tiered coverage")
    p.add_argument("--utilization", type=float, default=0.7)
    args = p.parse_args()
    try:
        c = Campus(cameras=args.cameras, days=args.days, measured_fps=args.fps_per_gpu,
                   utilization=args.utilization)
        hot = ceil(c.cameras / 5) if args.active_cameras is None else args.active_cameras
        options = {"tiered": {1: c.cameras - hot, 5: hot}, "uniform_5hz": {5: c.cameras},
                   "uniform_10hz": {10: c.cameras}, "uniform_30hz": {30: c.cameras}}
        print(json.dumps(dict(assumptions=asdict(c), storage=c.storage(),
                              analysis={k: c.load(v) for k, v in options.items()},
                              historical_projections=projections()), ensure_ascii=False, indent=2))
    except ValueError as error:
        p.error(str(error))


if __name__ == "__main__":
    main()
