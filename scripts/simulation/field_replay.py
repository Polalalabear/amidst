"""Deterministic two-camera field scenarios. Run directly for a JSON timeline in ms."""

import json
import math
import statistics
from collections import Counter
from dataclasses import asdict, dataclass, replace

STEP_MS = 200
TIMEOUT_MS = 600
TARGET = (80, 40, 120, 140)
NEAR = (84, 40, 124, 140)
OTHER = (160, 40, 200, 140)
BAD_LOCK = {"WRONG_CAMERA", "WRONG_PERSON", "FALSE_LOCK"}


@dataclass(frozen=True)
class Observation:
    """Tracker output and telemetry available at display time, without target identity."""

    camera: str | None = "B"
    box: tuple | None = NEAR
    confidence: float = 0.93
    stream_ok: bool = True
    clock_offset_ms: int = 0
    pending_ms: int | None = None


@dataclass(frozen=True)
class Truth:
    camera: str | None = "B"
    box: tuple | None = TARGET


def scenarios():
    """Eight episodes, each followed by a frame with nominal tracking and telemetry."""
    ok = Observation()
    hidden = Observation(None, None, 0.0)
    return [
        ("handoff", "正常換鏡", [replace(ok, box=(96, 40, 136, 140))], Truth()),
        ("wrong_camera", "可見時錯鏡", [replace(ok, camera="A", confidence=0.49)] * 3, Truth()),
        ("wrong_person", "同鏡頭錯人", [replace(ok, box=OTHER, confidence=0.48)] * 4, Truth()),
        ("silent", "高信心錯人", [replace(ok, box=OTHER, confidence=0.99)] * 5, Truth()),
        ("occluded", "遮擋與誤報", [ok, ok, hidden, hidden, hidden], Truth(None, None)),
        ("outage", "短斷流", [replace(hidden, stream_ok=False)] * 3, Truth()),
        (
            "clock",
            "時鐘偏差",
            [replace(ok, clock_offset_ms=240, box=(92, 40, 132, 140))] * 3,
            Truth(),
        ),
        (
            "timeout",
            "模型逾時",
            [replace(ok, pending_ms=t) for t in range(0, 1200, STEP_MS)],
            Truth(),
        ),
    ]


def signal(obs):
    """Proposed rules. Each pair gives a message and the required consecutive samples."""
    if not obs.stream_ok:
        return "影像中斷", 2
    if abs(obs.clock_offset_ms) > 100:
        return "請校時", 1
    if obs.pending_ms is not None and obs.pending_ms >= TIMEOUT_MS:
        return "模型逾時，Baseline 接手", 1
    if obs.camera is None:
        return "目標待重尋", 2
    if obs.confidence < 0.60:
        return "請確認追蹤對象", 2
    return None, 0


def monitor(observations):
    """Online path. Confirm only consecutive signals. Drop a queued notice if it clears."""
    previous, streak = None, 0
    for obs in observations:
        message, threshold = signal(obs)
        streak = streak + 1 if previous == message else 1
        previous = message
        yield {
            "signal": message,
            "fallback": obs.pending_ms is not None and obs.pending_ms >= TIMEOUT_MS,
            "badge": "目前追蹤" if obs.camera else "無可用目標偵測",
            "detected": message if streak >= threshold else None,
            "notice": message if streak > threshold else None,
        }


def score(obs, truth):
    """Offline, single-box subset of the primary tracking criterion."""
    if obs.camera is None:
        return ("LOST" if truth.camera else "BLIND_OK"), None, None
    if truth.camera is None:
        return "FALSE_LOCK", None, None
    if obs.camera != truth.camera:
        return "WRONG_CAMERA", None, None
    x, y, r, b = obs.box
    X, Y, R, B = truth.box
    intersection = max(0, min(r, R) - max(x, X)) * max(0, min(b, B) - max(y, Y))
    overlap = intersection / ((r - x) * (b - y) + (R - X) * (B - Y) - intersection)
    cx, cy = (x + r) / 2, (y + b) / 2
    distance = math.hypot(cx - (X + R) / 2, cy - (Y + B) / 2)
    hit = (X <= cx <= R and Y <= cy <= B) or overlap >= 0.30
    return "CORRECT" if hit else "WRONG_PERSON", overlap, distance


def distribution(values):
    ordered = sorted(v for v in values if v is not None)
    n = len(ordered)
    return {
        "n": n,
        "p50_ms": statistics.median(ordered) if n else None,
        "p95_ms": ordered[math.ceil(0.95 * n) - 1] if n else None,
    }


def rate(num, den):
    return {"count": num, "total": den, "rate": num / den if den else None}


def metrics(rows):
    counts = Counter(row["outcome"] for row in rows)
    blind = counts["FALSE_LOCK"] + counts["BLIND_OK"]
    visible = len(rows) - blind
    return {
        "outcomes": dict(counts),
        "recall": rate(counts["CORRECT"], visible),
        "lock_error": rate(sum(counts[k] for k in BAD_LOCK), len(rows)),
        "false_alarm": rate(counts["FALSE_LOCK"], blind),
        "localization": {
            str(t): rate(sum(r["iou"] is not None and r["iou"] >= t for r in rows), visible)
            for t in (0.30, 0.50, 0.75)
        },
    }


def event_summary(key, title, active, recovery):
    """The recovery frame belongs to the overall sample but not to the incident interval."""

    def first(field):
        return next((r["t_ms"] for r in active if r["display"][field]), None)

    wrong = STEP_MS * sum(r["outcome"] in BAD_LOCK for r in active)
    lost = STEP_MS * sum(r["outcome"] == "LOST" for r in active)
    restored = recovery["outcome"] == "CORRECT" and recovery["display"]["signal"] is None
    return {
        "id": key,
        "name": title,
        "start_ms": active[0]["t_ms"],
        "detected_ms": first("detected"),
        "reported_ms": first("notice"),
        "restored_ms": recovery["t_ms"] if key != "handoff" and restored else None,
        "tracking_error_ms": wrong + lost,
        "wrong_lock_ms": wrong,
        "lost_ms": lost,
        "min_iou": min((r["iou"] for r in active if r["iou"] is not None), default=None),
        "max_center_error_px": max(
            (r["center_error_px"] for r in active if r["center_error_px"] is not None),
            default=None,
        ),
        "notice": next((r["display"]["notice"] for r in active if r["display"]["notice"]), None),
    }


def replay():
    inputs = [Observation(camera="A")]
    annotations = [Truth(camera="A")]
    spans = []
    for key, title, samples, truth in scenarios():
        start = len(inputs)
        inputs.extend(samples)
        annotations.extend([truth] * len(samples))
        spans.append((key, title, start, len(inputs)))
        inputs.append(Observation())
        annotations.append(Truth())

    rows = []
    outputs = list(monitor(inputs))
    for i, (obs, display, truth) in enumerate(zip(inputs, outputs, annotations, strict=True)):
        outcome, overlap, error = score(obs, truth)
        rows.append(
            {
                "t_ms": i * STEP_MS,
                "observed": asdict(obs),
                "display": display,
                "truth": asdict(truth),
                "outcome": outcome,
                "iou": overlap,
                "center_error_px": error,
            }
        )
    events = [event_summary(key, name, rows[a:b], rows[b]) for key, name, a, b in spans]
    faults = [e for e in events if e["id"] != "handoff"]
    latency = {
        field: distribution(e[field] - e["start_ms"] for e in faults if e[field] is not None)
        for field in ("detected_ms", "reported_ms", "restored_ms")
    }
    return {
        "simulation": True,
        "step_ms": STEP_MS,
        "duration_ms": STEP_MS * len(rows),
        "metrics": metrics(rows),
        "faults": len(faults),
        "from_onset": latency,
        "events": events,
        "frames": rows,
    }


if __name__ == "__main__":
    print(json.dumps(replay(), ensure_ascii=False, indent=2, allow_nan=False))
