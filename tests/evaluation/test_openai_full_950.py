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


def test_replay_export_uses_inference_path_only(tmp_path, monkeypatch):
    arm = "calibrated-dt-tau0.2"
    rows = [{"tick": 0, "decision_source": "N1_JOINT"}]

    def replay(p, v, evidence, out, case_id):
        assert case_id == "E6-S03"
        return (
            {arm: {case_id: rows}},
            {arm: {"rows_sha256": {case_id: "rows-hash"}}},
            {"clock": {
                "id": "live-E6-S03-5hz-v1",
                "tick_us": 200_000,
                "case_inputs": {"rgb_index_sha256": "rgb-hash"},
                "b1_rows_source_sha256": "b1-rows-hash",
                "replay_observations_sha256": "observations-hash",
            }},
        )

    monkeypatch.setattr(run, "replay", replay)
    (tmp_path / "answers.jsonl").write_text("[]")
    graph = tmp_path / "graph"
    graph.write_bytes(b"{}")
    n = SimpleNamespace(
        PARAMS={"dt_s": 0.2}, B1_GRAPH=graph, PACK_MANIFEST_SHA="pack-hash",
        dump_bytes=lambda value: json.dumps(value, sort_keys=True).encode(),
    )
    v = SimpleNamespace(
        N=n, PAIRS_SHA="pairs-hash", REID_SHA="reid-hash", DT_GRAPH_SHA="dt-hash",
        sha=lambda raw: "file-hash",
    )
    model = SimpleNamespace(MODEL="gpt-6.1-terra")
    output = tmp_path / "replay.json"
    payload = run.export_case(model, v, tmp_path, tmp_path, "E6-S03", output)
    assert json.loads(output.read_bytes()) == payload
    assert payload["tick_us"] == 200_000
    assert payload["identity"] == "UNCONFIRMED"
    assert payload["arms"][arm]["rows"] == rows
    assert payload["arms"][arm]["rows_sha256"] == "rows-hash"
    assert payload["arms"][arm]["parameters"] == dict(tau_show=0.2, dt_prior=True, lr_field="lr")
    with pytest.raises(FileExistsError):
        run.export_case(model, v, tmp_path, tmp_path, "E6-S03", output)
