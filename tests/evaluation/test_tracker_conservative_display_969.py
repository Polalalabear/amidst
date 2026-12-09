"""Conservative display recovery keeps thresholds, continuity, and validation separate."""

import sys
from dataclasses import replace
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts/evaluation"
sys.path.insert(0, str(SCRIPTS))
import tracker_conservative_display_969 as experiment  # noqa: E402


def sample(t, probability=0.16, xy=(0.0, 0.0), color="red", box=(10, 10, 30, 50)):
    return experiment.Candidate(t, 0, probability, 0.1, xy, color, {"A": box})


def test_support_needs_three_adjacent_frames_and_a_recent_strong_anchor():
    past = (sample(8, 0.24), sample(9))
    assert experiment.supported(past, sample(10, 0.1))
    assert not experiment.supported(past, sample(10, 0.2))
    assert not experiment.supported(past, sample(10, 0.099))
    assert not experiment.supported((sample(8), sample(9)), sample(10))
    assert not experiment.supported((sample(8, 0.24), None), sample(10))
    assert not experiment.supported((sample(8, 0.24), sample(9)), sample(11))


@pytest.mark.parametrize(
    "change",
    [
        {"xy": (0.6001, 0.0)},
        {"color": "blue"},
        {"boxes": {"B": (10, 10, 30, 50)}},
        {"boxes": {"A": (40, 40, 50, 50)}},
    ],
)
def test_tracklet_does_not_continue_through_an_incompatible_observation(change):
    assert not experiment.linked(sample(1), replace(sample(2), **change))


def test_fit_applies_prespecified_budget_and_sparse_fallback():
    reliable = {name: [0.03] * 10 + [0.09] * 3 for name in ("a", "b", "c", "d")}
    row = experiment.fit_margin(reliable)
    assert row["margin"] == 0.04
    assert row["training_ticks_clearing_margin"] == 12
    assert row["fit_reliable"]
    sparse = experiment.fit_margin({"a": [0.15] * 500})
    assert sparse["margin"] == 0.20
    assert not sparse["fit_reliable"]


def test_local_folds_do_not_see_held_out_family():
    meta = {f: {"family": f} for f in "abcde"}
    replay = {f: {"opportunities": list(enumerate([0.03] * 10 + [0.09] * 3))} for f in "abcde"}
    replay["a"]["opportunities"] = list(enumerate([0.16] * 100))
    folds = experiment.local_folds(replay, meta)
    assert folds["a"]["training_ticks_with_support"] == 52
    assert folds["a"]["margin"] == 0.04
    assert folds["b"]["training_ticks_with_support"] == 139
    assert folds["b"]["margin"] == 0.20


def test_display_policy_does_not_override_a_normal_show():
    class Original:
        def __init__(self):
            pass

        def _row(self, tick, obs, shown, events, dets):
            return shown

    policy = experiment.tracker_class(Original)(rescue_margin=0.06)
    policy.past.extend((sample(1, 0.3), sample(2)))
    obs = [{"xy": [0, 0], "color": "red", "members": [{"camera_id": "A", "detection_id": "D1"}]}]
    dets = {"A": [{"bbox": [10, 10, 30, 50]}]}
    policy.last_association = (3, [0.16])
    assert policy._row(3, obs, (0, 0.8), [], dets) == (0, 0.8)
    assert not policy.rescues
    policy.past.clear()
    policy.past.extend((sample(1, 0.3), sample(2)))
    assert policy._row(3, obs, None, [], dets) == (0, 0.16)
    assert policy.rescues == [3]


def test_acceptance_requires_ci_and_both_safety_margins():
    point = {"verdict_vs_b1": {"verdict": "EFFECTIVE"}}
    effect = {
        "follow": {"pp": 0.51, "ci95_pp": [0.05, 0.81]},
        "blind_false_lock": {"pp": 0.5},
        "all_wrong_lock": {"pp": 0.5},
    }
    assert experiment.acceptance(point, effect, True)["all"]
    assert not experiment.acceptance(point, effect, False)["all"]
    effect["blind_false_lock"]["pp"] = 0.51
    assert not experiment.acceptance(point, effect, True)["all"]
    effect["blind_false_lock"]["pp"] = 0.5
    effect["follow"]["ci95_pp"][0] = 0.0
    assert not experiment.acceptance(point, effect, True)["all"]


def test_inference_guard_rejects_changed_queries():
    doc = {"belief_sha256": "x", "evidence_log_sha256": "y", "opportunities_sha256": "z"}
    with pytest.raises(ValueError, match="evidence_log_sha256 changed"):
        experiment.assert_same_inference(
            {
                experiment.BASE: {"A": doc},
                "fixed-margin": {"A": dict(doc, evidence_log_sha256="new")},
            }
        )


def test_read_inference_rejects_rehashed_rescue_and_changed_folds(tmp_path, monkeypatch):
    case = "E6-S03"
    abstention = {"tick": 55, "tracking": {"box": None}}
    rescue = {"tick": 55, "tracking": {"box": [10, 10, 30, 50]}}
    n1 = experiment.coverage.n1
    sha = experiment.coverage.ablation.sha
    arms = {}
    for name in experiment.NAMES:
        rows = [rescue if name == "fixed-margin" else abstention]
        arms[name] = {
            case: {
                "rows": rows,
                "rows_sha256": sha(rows),
                "belief_sha256": "belief",
                "evidence_log_sha256": "evidence",
                "opportunities_sha256": "opportunities",
                "rescue_ticks": [55] if name == "fixed-margin" else [],
            }
        }
    coverage_report = tmp_path / "coverage.json"
    controls = {
        control: {"cases": {case: {"rows_sha256": arms[name][case]["rows_sha256"]}}}
        for name, control in experiment.BASELINES.items()
    }
    coverage_bytes = n1.dump_bytes({"arms": controls})
    coverage_report.write_bytes(coverage_bytes)
    monkeypatch.setattr(experiment, "COVERAGE_REPORT", coverage_report)
    monkeypatch.setattr(experiment, "COVERAGE_SHA", n1.sha_bytes(coverage_bytes))

    replay = {
        "prereg_sha256": experiment.PREREG_SHA,
        "pack_manifest_sha256": n1.PACK_MANIFEST_SHA,
        "openai_original_score_sha256": experiment.coverage.OPENAI_SCORE_SHA,
        "arms": arms,
        "fitted_inference_only_folds": {name: {"fit_reliable": False} for name in ("a", "b")},
    }
    path = tmp_path / "replay.json"
    frozen = n1.dump_bytes(replay) + b"\n"
    frozen_sha = n1.sha_bytes(frozen)
    path.write_bytes(frozen)
    monkeypatch.setattr(experiment, "REPLAY_SHA", frozen_sha, raising=False)
    assert experiment.read_inference(path) == (replay, frozen_sha)

    fixed = arms["fixed-margin"][case]
    fixed["rows"][0] = abstention
    fixed["rows_sha256"] = sha(fixed["rows"])
    for fold in replay["fitted_inference_only_folds"].values():
        fold["fit_reliable"] = True
    path.write_bytes(n1.dump_bytes(replay) + b"\n")

    with pytest.raises(SystemExit, match="PIN_MISMATCH replay.json"):
        experiment.read_inference(path)
