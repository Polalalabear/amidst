from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "evaluation"))

import tracker_post_acq_slice as M


def test_first_acquire_tick_finds_acquire_event() -> None:
    rows = [
        {"tick": 0, "events": [], "tracking": {"state": "LOST", "box": None}},
        {"tick": 3, "events": [{"type": "ACQUIRE", "tick": 3}], "tracking": {"state": "TRACKING", "box": [0, 0, 10, 10]}},
    ]
    assert M.first_acquire_tick(rows) == 3


def test_first_acquire_tick_returns_none_when_unseeded() -> None:
    rows = [
        {"tick": 0, "events": [], "tracking": {"state": "LOST", "box": None}},
        {"tick": 1, "events": [], "tracking": {"state": "LOST", "box": None}},
    ]
    assert M.first_acquire_tick(rows) is None
