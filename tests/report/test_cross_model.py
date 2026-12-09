import copy

import pytest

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
