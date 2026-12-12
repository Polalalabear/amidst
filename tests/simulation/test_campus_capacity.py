import pytest

from scripts.simulation.campus_capacity import Campus, grade, projections


def test_default_storage_and_fault_domains():
    school = Campus()
    assert school.storage() == dict(ingress_mbps=480, write_MB_s=50, recording_TB=129.6,
                                    usable_TB=162, segments_per_second=50, ten_minute_all_camera_GB=30)
    assert [school.load(r)["active"] for r in [{5: 20, 1: 80}, {5: 100}, {10: 100}, {30: 100}]] == [2, 5, 10, 29]
    assert school.load({5: 100})["one_gpu_failure"] == 6
    assert school.load({5: 100})["dual_gpu_nodes_for_one_node_failure"] == 4


@pytest.mark.parametrize("fps, cards", [(80, 9), (120, 6), (150, 5), (180, 4), (250, 3)])
def test_sizing_sensitivity(fps, cards):
    assert Campus(measured_fps=fps).load({5: 100})["active"] == cards


def test_exact_thresholds_are_asymmetric():
    def check(correct, wrong):
        return grade(total=3000, visible=2400, correct=correct, wrong=wrong, false_lock=100)
    assert check(1920, 199)["passes"]
    assert check(1920, 199)["wrong_seconds"] == pytest.approx(59.8)
    assert not check(1920, 200)["passes"]
    assert not check(1919, 199)["passes"]
    assert not check(1920, 199)["passes_including_missing"]
    assert not grade(total=3000, visible=0, correct=0, wrong=0, false_lock=0)["passes"]


def test_invalid_counts_and_pipeline():
    for fps in (0, -1, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            Campus(measured_fps=fps)
    with pytest.raises(ValueError):
        Campus().load({1: 95, 5: 15})
    with pytest.raises(ValueError):
        grade(total=30, visible=20, correct=19, wrong=2, false_lock=0)


def test_historical_projection():
    data = projections()
    q = next(r for r in data if r["model"] == "Qwen2.5-VL 7B"
             and r["policy"] == "calibrated-dt" and r["tau"] == "0.2")
    assert q["recall_pct"] == pytest.approx(100 * 4278 / 5450)
    assert q["wrong_seconds"] == pytest.approx(600 * 671 / 7058)
    assert q["wrong_or_missing_seconds"] == pytest.approx(600 * (671 + 766) / 7058)
    assert not q["passes"]
