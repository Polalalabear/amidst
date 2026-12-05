"""Focused offline checks. No model, video or evaluation labels required."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/evaluation/openai_full_950.py"
spec = importlib.util.spec_from_file_location("full950", SCRIPT)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def parse(tmp_path, rows):
    p = SimpleNamespace(
        MODEL="model",
        DETAIL="low",
        config_fingerprint=lambda *args: "config",
        N5=SimpleNamespace(pair_fp=lambda x: x["pair_id"], p_same_of=lambda *args: 0.5),
    )
    v = SimpleNamespace(
        number=float, probability=float, Answer=lambda *args: args, RAW_LR={"CANNOT_TELL": 1.0}
    )
    path = tmp_path / "answers"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return run.checked_answers(p, v, [{"pair_id": "one"}], path)[0]["one"]


ROW = dict(
    pair_id="one",
    reader="openai",
    config_fp="config",
    pair_fp="one",
    order=0,
    status="VALID",
    model="model",
    detail="low",
    answer="CANNOT_TELL",
    confidence=0.7,
    api_s=2.31,
    p_same=0.5,
)


def test_measured_clock_and_abstention(tmp_path):
    assert parse(tmp_path, [ROW]) == ("CANNOT_TELL", 0.5, 2.31)
    assert parse(tmp_path, [dict(ROW, status="ERROR")]) == (None, None, None)


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [ROW, ROW],
        [dict(ROW, pair_id="two")],
        [dict(ROW, api_s=-1)],
        [dict(ROW, reader="mock")],
        [dict(ROW, pair_fp="different")],
        [dict(ROW, model="another")],
        [dict(ROW, p_same=0.9)],
    ],
)
def test_reject_mixed_or_incomplete(tmp_path, rows):
    with pytest.raises(ValueError):
        parse(tmp_path, rows)


def test_unpinned_helper_is_rejected_before_import(tmp_path):
    name = next(iter(run.PINS))
    (tmp_path / (name + ".py")).write_text("raise RuntimeError")
    with pytest.raises(ValueError, match="hash mismatch"):
        run.pinned(tmp_path, name)
