"""Offline fixtures for #941. The frozen tracker runs on synthetic observations."""

from __future__ import annotations

import ast
import builtins
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/evaluation"))

import build_full_colab_vlm_pack as PACK_BUILDER  # noqa: E402
import tracker_calibrated_open_vlm as V  # noqa: E402
from test_tracker_n3 import CAMS, GRAPH, crossing, run_n1  # noqa: E402

SCORING_MODULES = {"tracker_stage0", "tracker_n1_eval", "tracker_n6_eval"}


def test_gt_isolation_ast():
    tree = ast.parse(Path(V.__file__).read_text())
    scoring = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "score_main"
    )

    def imports(node):
        names = set()
        for n in ast.walk(node):
            if isinstance(n, ast.Import):
                names.update(a.name for a in n.names)
            elif isinstance(n, ast.ImportFrom):
                names.add(n.module)
        return names

    assert SCORING_MODULES <= imports(scoring)
    assert SCORING_MODULES.isdisjoint(
        imports(ast.Module(body=[n for n in tree.body if n is not scoring]))
    )
    gt_constants = {"gt-boxes", "e3-gt-rebuilt-20261130", "e6-formal-20261127"}
    for node in tree.body:
        if node is not scoring:
            assert gt_constants.isdisjoint(
                n.value
                for n in ast.walk(node)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)
            )


def shifted_k():
    families = [f"F{i:02}" for i in range(16)]
    pairs, answers = [], {}
    for i, family in enumerate(families):
        for kind, low in (("N1", 0.70), ("P1", 0.82)):
            for j in range(4):
                pair_id = f"{family}-{kind}-{j}"
                pairs.append({"pair_id": pair_id, "family": family, "set": "K", "type": kind})
                answers[pair_id] = V.Answer("SAME", low + i * 0.001 + j * 0.005, 0.1)
    return pairs, answers, families


def test_lofo_never_fits_held_out_k_pairs():
    pairs, answers, families = shifted_k()
    expected = V.fit_lofo(pairs, answers, families)
    for held_out, fold in expected.items():
        assert set(fold["n_by_training_family"]) == set(families) - {held_out}
        assert sum(fold["counts_P1"]) == sum(fold["counts_N1"]) == 15 * 4
    held_out = families[0]
    poisoned = {
        **answers,
        **{p["pair_id"]: V.Answer("SAME", 0.999, 0.1) for p in pairs if p["family"] == held_out},
    }
    changed = V.fit_lofo(pairs, poisoned, families)
    assert changed[held_out] == expected[held_out]
    assert changed[families[1]] != expected[families[1]]


def test_shifted_all_same_model_gets_evidence_in_both_directions():
    pairs, answers, families = shifted_k()
    held_out = families[0]
    e_pairs = [{"pair_id": pid, "family": held_out, "set": "E"} for pid in ("low", "high")]
    answers.update(low=V.Answer("SAME", 0.70, 0.1), high=V.Answer("SAME", 0.85, 0.1))
    lr = V.pair_lrs(e_pairs, answers, V.fit_lofo(pairs, answers, families))
    assert lr["low"]["lr_raw"] == lr["high"]["lr_raw"] == 5
    assert 0.05 <= lr["low"]["lr"] < 1 < lr["high"]["lr"] <= 20


def test_quantile_ties_and_deterministic_folds():
    pairs, answers, families = shifted_k()
    answers = {pid: V.Answer("SAME", 0.73, 0.1) for pid in answers}
    first = V.fit_lofo(pairs, answers, families)
    second = V.fit_lofo(list(reversed(pairs)), answers, list(reversed(families)))
    assert V.N.dump_bytes(first) == V.N.dump_bytes(second)
    for table in first.values():
        assert table["edges"] == [0.73] * 4
        assert table["counts_P1"] == table["counts_N1"] == [0, 0, 0, 0, 60]
        assert table["lr"] == [1] * 5


def jsonl(*rows):
    return ("\n".join(json.dumps(row) for row in rows) + "\n").encode()


def test_vega_jsonl_uses_binary_normalization_and_keeps_abstention():
    rows = jsonl(
        {
            "pair_id": "a",
            "status": "VALID",
            "answer": "SAME",
            "api_s": 0.114,
            "probs": {"SAME": 0.72, "DIFFERENT": 0.18, "CANNOT_TELL": 0.10},
        },
        {
            "pair_id": "b",
            "status": "VALID",
            "abstain": True,
            "api_s": 0.2,
            "probs": {"SAME": 0.15, "DIFFERENT": 0.10},
        },
        {
            "pair_id": "c",
            "status": "VALID",
            "answer": "CANNOT_TELL",
            "probs": {"SAME": 0.0, "DIFFERENT": 0.0},
        },
        {"pair_id": "d", "status": "INVALID", "api_s": 0.12, "probs": None},
    )
    a = V.parse_answers(rows, "vega-u")
    assert a["a"] == V.Answer("SAME", pytest.approx(0.8), 0.114)
    assert a["b"] == V.Answer("CANNOT_TELL", pytest.approx(0.6), 0.2)
    assert a["c"] == V.Answer("CANNOT_TELL", None, None)
    assert a["d"] == V.Answer(None, None, 0.12)


def test_qwen_jsonl_confidence_and_resumed_answer():
    rows = jsonl(
        {"pair_id": "a", "status": "ERROR", "api_s": 60},
        {
            "pair_id": "a",
            "status": "VALID",
            "answer": "DIFFERENT",
            "confidence": 0.82,
            "api_s": 1.22,
        },
        {"pair_id": "b", "answer": "SAME", "confidence": 0.9},
        {"pair_id": "c", "answer": "CANNOT_TELL", "confidence": 1.0},
        {"pair_id": "d", "answer": "SAME"},
        {"pair_id": "e", "answer": "DIFFERENT", "confidence": 0.3},
        {"pair_id": "f", "answer": "DIFFERENT", "confidence": True},
    )
    a = V.parse_answers(rows, "qwen25vl")
    assert a["a"] == V.Answer("DIFFERENT", pytest.approx(0.18), 1.22)
    assert [a[pid].p_same for pid in ("b", "c", "d", "e", "f")] == [0.9, 0.5, 0.75, 0.5, 0.25]


@pytest.mark.parametrize("mode,latencies", [("measured", [0.34]), ("l4_160", [0.22])])
def test_cache_matches_exact_members_and_scales_latency(mode, latencies):
    pairs = [{"pair_id": "a", "case_id": "case", "tick": 5, "members": ["B:D1", "A:D1"]}]
    ans = {"a": V.Answer("SAME", 0.80, 0.17)}
    lrs = {"a": {"lr": 0.6, "lr_raw": 5.0}}
    source = V.AnswerCache(pairs, ans, lrs, "vega-u", mode, 2.0, "lr")
    assert source.lookup("case", 5, ("A:D1",)) is None
    assert source.lookup("case", 5, ("A:D1", "B:D1")) == {
        "valid": True,
        "latencies_s": latencies,
        "lr": 0.6,
        "class": "SAME",
    }


def test_dt_prior_directed_and_strictly_positive():
    hops = V.camera_hops(GRAPH)
    a = V.Anchor(0, (0.0, 0.0), ("CAM_A",))
    c = V.Anchor(2, (0.0, 0.0), ("CAM_C",))
    far = V.Anchor(1, (50.0, 0.0), ("CAM_B",))
    assert V.transition_weight(hops, a, c, 0.2) == 0.5
    assert V.transition_weight(hops, c, V.Anchor(3, a.xy, a.cameras), 0.2) == 0.25
    assert V.transition_weight(hops, a, far, 0.2) == 0.05


def test_family_bootstrap_uses_paired_differences_and_metric_denominators():
    from amidst.evaluation import e3_scoring

    # Unequal segment sizes within one family must share a resampling unit.
    cases = {
        f"{i}-{j}": {"family": f"F{i:02}"}
        for i in range(16)
        for j in range(2 if i < 12 else 1)
    }
    base = {
        cid: dict(correct=4, visible=10, wrong=4, lost=2, blind=5, false_lock=2)
        for cid in cases
    }
    arm = {
        cid: dict(c, correct=5, wrong=2, lost=3, false_lock=1)
        for cid, c in base.items()
    }
    result = V.paired_ci(e3_scoring, cases, arm, base)
    expected_pp = [10.0, -20.0, 10.0, -20.0, -20.0]
    for field, expected in zip(V.METRICS, expected_pp, strict=True):
        assert result[field] == {"diff_pp": expected, "ci95_pp": [expected, expected]}


@pytest.mark.parametrize(
    ("kind", "lr_field"), [("raw", "lr_raw"), ("calibrated", "lr"), ("dt", "lr")]
)
def test_n3l_replay_is_deterministic_and_isolated(monkeypatch, kind, lr_field):
    orig_import = builtins.__import__

    def no_scoring(name, *args, **kwargs):
        assert name not in SCORING_MODULES
        return orig_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_scoring)
    ticks = [crossing(k) for k in range(18)]
    b1 = [row for row, _ in run_n1(ticks)]
    inp = {
        "cases": {"case": {"cameras": CAMS}},
        "ticks": {"case": ticks},
        "b1": {"case": b1},
        "graph": GRAPH,
    }
    pairs = [{"pair_id": "a", "case_id": "case", "tick": 5, "members": ["CAM_A:D1"]}]
    answers = {"a": V.Answer("SAME", 0.70, 0.21)}
    lrs = {"a": {"lr": 0.2, "lr_raw": 5.0}}
    source = V.AnswerCache(pairs, answers, lrs, "vega-u", "measured", 1.0, lr_field)
    hops = V.camera_hops(GRAPH) if kind == "dt" else None

    def replay(tau):
        return V.replay_arm(inp, source, V.N3L.FixedReid(2.0), lr_field, tau, hops)

    run = replay(0.5)
    assert V.N.dump_bytes(run) == V.N.dump_bytes(replay(0.5))
    log = run["case"]["log"]
    assert log == replay(0.2)["case"]["log"]
    assert log["accepted"] == [{"at": 7, "t_e": 5, "members": ["CAM_A:D1"], "t_a": 7}]
    accepted = next(r for r in log["effective"] if r["t_e"] == 5 and r["members"] == ["CAM_A:D1"])
    assert accepted["lr_temp"] == 2.0
    assert accepted["lr_effective"] == lrs["a"][lr_field]


def test_build_full_colab_pack_accepts_exact_ek_counts():
    pairs = [{"set": "E"}] * 1403 + [{"set": "K"}] * 389
    assert PACK_BUILDER.validate_pair_counts(pairs) == (1403, 389, 1792)


@pytest.mark.parametrize(
    ("n_e", "n_k", "extra"),
    [
        (1402, 389, 0),
        (1403, 390, 0),
        (1404, 388, 0),
        (1403, 389, 1),
        (1395, 600, 0),
    ],
)
def test_build_full_colab_pack_rejects_mismatched_pair_counts(n_e, n_k, extra):
    pairs = [{"set": "E"}] * n_e + [{"set": "K"}] * n_k + [{"set": "OTHER"}] * extra
    with pytest.raises(ValueError, match="Unexpected N5 pair counts"):
        PACK_BUILDER.validate_pair_counts(pairs)


def test_build_full_colab_pack_main_fails_on_wrong_pair_counts(tmp_path, monkeypatch):
    bad_pairs = tmp_path / "pairs.json"
    bad_pairs.write_text(
        json.dumps({"gt_read": False, "pairs": [{"set": "E"}] * 10 + [{"set": "K"}] * 5}),
        encoding="utf-8",
    )
    monkeypatch.setattr(PACK_BUILDER, "N5_PAIRS", bad_pairs)
    monkeypatch.setattr(PACK_BUILDER, "OUT_DIR", tmp_path / "out")
    with pytest.raises(ValueError, match="Unexpected N5 pair counts"):
        PACK_BUILDER.main()
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("policy", ["all", "reid", "reid2", "adaptive"])
def test_routed_cache_keeps_original_timing_and_provisional_scores(policy):
    from functools import partial

    from tracker_screening import ScreenedTracker

    ticks = [crossing(k) for k in range(45)]
    baseline = [row for row, _ in run_n1(ticks)]
    inp = dict(cases={"case": {"cameras": CAMS}}, ticks={"case": ticks},
               b1={"case": baseline}, graph=GRAPH)
    answers = [{"pair_id": "a", "case_id": "case", "tick": 5, "members": ["CAM_A:D1"]}]
    source = V.AnswerCache(answers, {"a": V.Answer("SAME", .70, .21)},
                           {"a": {"lr": .2}}, "qwen25vl", "measured", 1.0, "lr")
    args = (inp, source, V.N3L.FixedReid(2), "lr", .2, V.camera_hops(GRAPH))
    factory = partial(ScreenedTracker, screening=policy)
    result = V.replay_arm(*args, dt_factory=factory)["case"]
    if policy == "all":
        assert result["rows"] == V.replay_arm(*args)["case"]["rows"]
    assert result["log"]["accepted"] == [{"at": 7, "t_e": 5, "members": ["CAM_A:D1"], "t_a": 7}]
    qs = [q for q in result["log"]["queries"] if q["status"] != "TOO_SMALL"]
    withheld = [q for q in qs if not q["selected"]]
    if policy == "reid":
        assert withheld
        assert all(q["temp_status"] == "APPLIED" for q in withheld)
    else:
        assert not withheld
    assert any(q["selected"] and q["status"] == "NOT_CACHED" for q in qs)
