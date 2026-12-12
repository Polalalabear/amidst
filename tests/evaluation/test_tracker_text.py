"""Offline synthetic checks for the text retrieval bank, blind inference and ranking."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/evaluation"))

import tracker_text_gpu as gpu  # noqa: E402
import tracker_text_inputs as bank  # noqa: E402
import tracker_text_score as score  # noqa: E402


def sample_data():
    return [[f"{i:06d}.png", "case", i, "cam", "source", str(i)] for i in range(8)], [
        [],
        ["T"],
        ["C"],
        ["A", "C"],
        [],
        ["B"],
        ["C"],
        ["T", "C"],
    ]


def test_synthetic_roles_and_exclusions():
    assert bank.category(["A", "B"]) == "red"
    assert bank.category(["T", "C"]) == "both"
    assert bank.relevance("red") == [True, False, False, True, False]
    assert bank.relevance("blue") == [False, True, False, False, True]
    assert bank.relevance("both") == [True, True, True, False, False]
    assert not any(bank.relevance("none"))
    with pytest.raises(ValueError, match="actor"):
        bank.category(["other"])


def test_balanced_distinct_views_and_reproducible_shuffle():
    index, labels = sample_data()
    a, census = bank.sample(index, labels, count=2)
    assert a == bank.sample(index[::-1], labels[::-1], count=2)[0]
    assert len(a) == 8 and all(v == 2 for v in census.values())
    index[-1][-1] = index[3][-1]
    with pytest.raises(ValueError, match="Insufficient"):
        bank.sample(index, labels, count=2)
    labels[-1] = []
    with pytest.raises(ValueError, match="conflict"):
        bank.sample(index, labels, count=1)


def test_candidate_names_are_blind():
    index, labels = sample_data()
    index[0][0] = "original-id.png"
    with pytest.raises(ValueError, match="Non-numeric"):
        bank.sample(index, labels, count=1)
    code = Path(gpu.__file__).read_text()
    assert "local-labels" not in code and "private-map" not in code
    imports = [n.name for n in ast.walk(ast.parse(code)) if isinstance(n, ast.alias)]
    assert "tracker_text_inputs" not in imports
    assert "detector_benchmark" not in imports


def test_workload_and_pinned_settings():
    assert 0 < score.N * len(bank.TEXTS) <= 300
    assert set(gpu.MODELS) == {"embed", "rank"}
    assert all(len(revision) == 40 for _, revision in gpu.MODELS.values())


def test_wrong_bank_blocked_before_inference(tmp_path):
    (tmp_path / "text-input.json").write_text("{}")
    with pytest.raises(ValueError, match="mismatch"):
        gpu.load_bank(tmp_path)


class Processor:
    def apply_chat_template(self, messages, **kwargs):
        assert not kwargs["tokenize"]
        return messages[1]["content"]


def test_modality_prompts_do_not_contain_labels():
    p = Processor()
    assert gpu.prompt(p) == [{"type": "image"}]
    assert gpu.prompt(p, "文字") == [{"type": "text", "text": "文字"}]
    pair = gpu.prompt(p, "文字", rank=True)
    assert pair[-1] == {"type": "image"}
    assert pair[1]["text"] == "<Query>: 文字"


def rows():
    return [
        dict(q=q, i=i, value=0.5, seconds=0.001)
        for q in range(len(bank.TEXTS))
        for i in range(score.N)
    ]


def test_pair_alignment_and_range():
    data = rows()
    score.validate(data, "embed")
    with pytest.raises(ValueError, match="missing|Missing"):
        score.validate(data[:-1], "rank")
    data[1]["i"] = 0
    with pytest.raises(ValueError, match="duplicated"):
        score.validate(data, "rank")


@pytest.mark.parametrize(
    "key,field,value",
    [
        ("embed", "value", 1.5),
        ("embed", "value", float("nan")),
        ("rank", "seconds", float("inf")),
        ("rank", "seconds", 0),
    ],
)
def test_invalid_measurements_fail(key, field, value):
    data = rows()
    data[3][field] = value
    with pytest.raises(ValueError):
        score.validate(data, key)


def test_ranking_ties_average_precision_and_latency_boundaries():
    data = [dict(i=i, value=v, seconds=(i + 1) / 1000) for i, v in enumerate([1, 3, 3, 2])]
    m, r = score.rank_query(data, [True, False, True, False], (1, 2, 3, 4))
    assert [x["i"] for x in r] == [1, 2, 3, 0]
    assert (m["first"], m["tied"], m["hits1"], m["hits3"], m["hits4"]) == (2, 1, 0, 1, 2)
    assert m["precision3"] == pytest.approx(1 / 3)
    assert m["recall3"] == 0.5 and m["ap"] == 0.5
    assert (m["p50_ms"], m["p95_ms"]) == (2.5, 4.0)


def test_macro_metrics_keep_five_query_denominators():
    labels = [bank.relevance(group) for group in bank.EXPECTED for _ in range(bank.N_PER_GROUP)]
    summary, detail = score.summarize(rows(), labels)
    assert [m["positives"] for m in summary["queries"]] == [28, 28, 14, 14, 14]
    assert len(detail) == 280 and summary["overall"]["n"] == 280
    assert summary["overall"]["precision10"] == 0
    assert len([r for r in detail if r["relevant"]]) == 98


def test_receipt_binds_score_file_and_revision(tmp_path):
    raw = tmp_path / "text-rank.jsonl"
    raw.write_text("".join(json.dumps(r) + "\n" for r in rows()))
    repo, revision = gpu.MODELS["rank"]
    info = dict(
        key="rank",
        repo=repo,
        revision=revision,
        bank=gpu.BANK_SHA,
        code=gpu.sha(Path(gpu.__file__)),
        dtype="fp16",
        batch=1,
        warmup=gpu.WARMUP,
        n=280,
        sha256=gpu.sha(raw),
    )
    raw.with_suffix(".json").write_text(json.dumps(info))
    assert score.read_output("rank", tmp_path)[0] == info
    raw.write_text("[]\n")
    with pytest.raises(ValueError, match="Mismatch"):
        score.read_output("rank", tmp_path)


def test_tie_bounds_do_not_replace_fixed_blind_order():
    data = [dict(i=i, value=0.2, seconds=0.1) for i in range(3)]
    labels = [False, True, False]
    fixed, order = score.rank_query(data, labels, (1, 3))
    bounds = score.tie_bounds(order, labels)
    assert (bounds["low"]["ap"], fixed["ap"], bounds["high"]["ap"]) == (1 / 3, 1 / 2, 1)
    assert bounds["low"]["hits1"] == 0 and bounds["high"]["hits1"] == 1
    assert [row["i"] for row in order] == [0, 1, 2]
