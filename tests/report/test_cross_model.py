import copy
import json

import pytest

from report.data import build_cross_model as model
from report.data.build_cross_model import decision_breakdown, integrated_verdict


def test_integrated_verdict_never_claims_c2():
    assert integrated_verdict(True) == "C1_C3_C4_C5_PASS_C2_UNASSESSED"
    assert integrated_verdict(False) == "C1_C3_C4_C5_FAIL_C2_UNASSESSED"
    with pytest.raises(ValueError):
        integrated_verdict(None)


def test_partition_and_paired_denominators_are_checked_separately():
    source = {
        "counts": {"A": 900, "B": 17},
        "groups": {"A": {"primary:X": 900, "other:X": 900}, "B": {"primary:X": 1, "primary:Y": 16}},
        "without_dt_arm_pairing": {
            "by_baseline_funnel_bucket": {
                "A": {"correct": 0, "total": 900},
                "B": {"correct": 5, "total": 17},
            }
        },
        "all_tick_classes": {},
    }
    assert decision_breakdown(source)["primary_decision_counts"] == {"X": 901, "Y": 16}
    bad = copy.deepcopy(source)
    bad["groups"]["B"]["primary:Y"] = 15
    with pytest.raises(ValueError):
        decision_breakdown(bad)
    for field, value in [("total", 18), ("correct", 18)]:
        bad = copy.deepcopy(source)
        bad["without_dt_arm_pairing"]["by_baseline_funnel_bucket"]["B"][field] = value
        with pytest.raises(ValueError):
            decision_breakdown(bad)


def test_offline_sources_are_complete_and_match_registered_bytes():
    index = json.loads(model.INDEX.read_text(encoding="utf-8"))
    data = model.read_sources(index, None, False)
    assert len(data) == len(index["sources"]) == 20
    assert {"colab160", "integrated", "pilot_qwen_raw", "pilot_vega_raw"} <= data.keys()


def test_offline_read_rejects_wrong_digest():
    index = json.loads(model.INDEX.read_text(encoding="utf-8"))
    index["sources"]["colab160"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="source bytes differ"):
        model.read_sources(index, None, False)


def test_offline_read_rejects_paths_outside_the_project():
    index = json.loads(model.INDEX.read_text(encoding="utf-8"))
    index["sources"]["colab160"]["path"] = "../other-project.json"
    with pytest.raises(ValueError, match="invalid project source path"):
        model.read_sources(index, None, False)


def test_fetch_uses_the_same_revision_for_all_pinned_inputs(monkeypatch):
    index = json.loads(model.INDEX.read_text(encoding="utf-8"))
    calls = []

    def offline_response(command):
        endpoint = command[-1]
        assert command[:-1] == ["gh", "api", "-H", "Accept: application/vnd.github.raw+json"]
        source = endpoint.removeprefix(f"repos/{index['repository']}/contents/")
        assert source != endpoint
        path, revision = source.split("?ref=")
        assert revision == model.FETCH_REVISION
        calls.append(path)
        return (model.HERE.parents[1] / path).read_bytes()

    monkeypatch.setattr(model.subprocess, "check_output", offline_response)
    assert model.read_sources(index, None, True) == model.read_sources(index, None, False)
    assert sorted(calls) == sorted(p["path"] for p in index["sources"].values())


def test_published_baseline_names_keep_frozen_pointers_and_counts():
    index = model.INDEX.read_bytes()
    frozen = model.read_sources(json.loads(index), None, False)
    outputs = model.payloads(frozen, model.sha256(index).hexdigest())
    evidence = json.loads(outputs["cross_model_evidence.json"])
    row, = [r for r in evidence["tracking_rows"] if r["policy"] == "rule"]
    assert row["model"] == "Baseline"
    assert row["json_pointer"] == "/b1/ticks"
    assert row["correct_ticks"] == frozen["n3l"]["b1"]["ticks"]["correct"]
    assert row["visible_other_ticks"] == 1
    assert "Baseline" in evidence["paired_95pct_ci_pp_tau_0_2"]["qwen/calibrated-dt-tau0.2"]
    events = evidence["q5_events"]
    assert "Baseline" in events["arms"]
    assert "Baseline/confirm-2" in events["display_confirmation"]["policies"]
    assert b"B1" not in outputs["cross_model_tracking.csv"]
