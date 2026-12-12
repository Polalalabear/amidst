#!/usr/bin/env python3
"""Build the cross-model tracking report from verified project files or pinned inputs."""

from __future__ import annotations

import argparse
import csv
import io
import json
import subprocess
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
INDEX = HERE / "cross_model_sources.json"
# Retrieval uses the snapshot containing every verified input. The index retains
# each item's original commit, length and SHA-256 for provenance.
FETCH_REVISION = "773c39fa6fe5fa9b7386888c5d83de10f7a40d6c"
METRICS = (
    "follow_pct",
    "wrong_pct_of_vis",
    "lost_pct_of_vis",
    "blind_fl_pct_of_blind",
    "total_err_pct_of_all",
)


def read_sources(index, inputs, fetch):
    data = {}
    for source_id, pin in index["sources"].items():
        if inputs is not None:
            raw = (inputs / pin["file"]).read_bytes()
        elif fetch:
            endpoint = f"repos/{index['repository']}/contents/{pin['path']}?ref={FETCH_REVISION}"
            raw = subprocess.check_output(
                ["gh", "api", "-H", "Accept: application/vnd.github.raw+json", endpoint]
            )
        else:
            # The project snapshot includes every registered input. Check both length
            # and digest below even when history is unavailable or a file is edited.
            rel = Path(pin["path"])
            root = HERE.parents[1].resolve()
            path = (root / rel).resolve()
            if rel.is_absolute() or ".." in rel.parts or not path.is_relative_to(root):
                raise ValueError(f"{source_id}: invalid project source path")
            raw = path.read_bytes()
        if len(raw) != pin["size_bytes"] or sha256(raw).hexdigest() != pin["sha256"]:
            raise ValueError(f"{source_id}: source bytes differ from the registered pin")
        if pin["file"].endswith(".jsonl"):
            data[source_id] = [json.loads(line) for line in raw.splitlines()]
        else:
            data[source_id] = json.loads(raw)
    return data


def ratio(count, denominator):
    return round(100 * count / denominator, 6) if denominator else None


def tick_count(seconds, tick_s):
    ticks = round(seconds / tick_s)
    if abs(ticks * tick_s - seconds) > 1e-7:
        raise ValueError(f"{seconds} s is not an integer number of {tick_s} s ticks")
    return ticks


def check_match(actual, expected, name, tolerance=0):
    matches = abs(actual - expected) <= tolerance if tolerance else actual == expected
    if not matches:
        raise ValueError(f"{name}: observed {actual!r}, expected {expected!r}")


def replay_row(group, model, policy, tau, source, pointer, counts, cohort, verdict=None):
    correct, wrong, lost, false = (counts[k] for k in ("correct", "wrong", "lost", "false_lock"))
    full, visible, blind = (cohort[k] for k in ("all_ticks", "visible_ticks", "blind_ticks"))
    visible_other = visible - correct - wrong - lost
    check_match(
        visible_other, 1 if model == "Baseline" else 0, f"{group}/{model}/{policy} visible residual"
    )
    check_match(visible + blind, full, "full partition")
    if min(correct, wrong, lost, false) < 0 or false > blind:
        raise ValueError(f"{group}/{model}/{policy}: invalid replay counts")
    tick_s = cohort["tick_s"]
    row = {
        "comparison": group,
        "model": model,
        "policy": policy,
        "tau": tau,
        "source": source,
        "json_pointer": pointer,
        "visible_ticks": visible,
        "blind_ticks": blind,
        "all_ticks": full,
        "correct_ticks": correct,
        "visible_wrong_ticks": wrong,
        "visible_lost_ticks": lost,
        "visible_other_ticks": visible_other,
        "blind_false_lock_ticks": false,
        "all_wrong_lock_ticks": wrong + false,
        "follow_pct": ratio(correct, visible),
        "visible_wrong_pct": ratio(wrong, visible),
        "visible_wrong_s": round(wrong * tick_s, 6),
        "visible_lost_pct": ratio(lost, visible),
        "visible_lost_s": round(lost * tick_s, 6),
        "blind_false_lock_pct": ratio(false, blind),
        "blind_false_lock_s": round(false * tick_s, 6),
        "all_wrong_lock_pct": ratio(wrong + false, full),
        "all_wrong_lock_s": round((wrong + false) * tick_s, 6),
        "verdict": verdict,
    }
    if "visible" in counts:
        check_match(counts["visible"], visible, f"{source}{pointer} visible")
    if "blind" in counts:
        check_match(counts["blind"], blind, f"{source}{pointer} blind")
    return row


def seconds_counts(record, cohort, fields):
    ts = cohort["tick_s"]
    wrong, lost, false = (tick_count(record[key], ts) for key in fields)
    return {
        "correct": cohort["visible_ticks"] - wrong - lost,
        "wrong": wrong,
        "lost": lost,
        "false_lock": false,
    }


def select_ci(block):
    return {
        key: block[key] for key in ("follow_pct", "total_err_pct_of_all", "blind_fl_pct_of_blind")
    }


def integrated_verdict(passed):
    # The frozen field name predates the audit. This runner never evaluated C2.
    if type(passed) is not bool:
        raise ValueError("Expected a boolean for the four measured criteria")
    result = "PASS" if passed else "FAIL"
    return f"C1_C3_C4_C5_{result}_C2_UNASSESSED"


def build_tracking(data):
    dt, n3l, openai = (data[key] for key in ("dt", "n3l", "openai"))
    cohort = dt["cohort"]
    check_match(
        cohort,
        {
            "segments": 28,
            "families": 16,
            "tick_s": 0.2,
            "all_ticks": 7058,
            "visible_ticks": 5450,
            "blind_ticks": 1608,
        },
        "DT cohort",
    )
    for key, obj in (
        ("openai", openai["scope"]),
        ("qwen", data["qwen"]),
        ("vega", data["vega"]),
        ("reid", data["reid"]),
    ):
        check_match(obj["segments"], cohort["segments"], f"{key} segment count")
        families = obj["families"]
        check_match(
            len(families) if isinstance(families, list) else families,
            cohort["families"],
            f"{key} family count",
        )
        if "ticks" in obj:
            check_match(obj["ticks"], cohort["all_ticks"], f"{key} full tick count")
    check_match(len(n3l["b1"]["per_case"]), cohort["segments"], "N3-L frozen segment count")
    check_match(len(n3l["b1"]["per_family"]), cohort["families"], "N3-L frozen family count")
    for key in ("gt_list_sha256", "mac_index_sha256", "scorer_sha256", "n3l_arms_report_sha256"):
        for model in ("qwen", "vega"):
            check_match(
                data[model]["scoring"]["sources"][key], openai["sources"][key], f"{model} {key}"
            )
    for name in ("B1", "N3-L"):
        expected = openai["openai"]["arms"][name]["ticks"]
        for source in ("qwen", "vega"):
            check_match(
                data[source]["scoring"]["arms"][name]["ticks"], expected, f"{source} {name}"
            )

    rows = [
        replay_row(
            "frozen_reference", "Baseline", "rule", None, "n3l", "/b1/ticks", n3l["b1"]["ticks"], cohort
        ),
        replay_row(
            "frozen_reference",
            "N3-L",
            "historical_n5",
            0.5,
            "n3l",
            "/main/N3-L/ticks",
            n3l["main"]["N3-L"]["ticks"],
            cohort,
            n3l["main"]["N3-L"]["summary"]["status"],
        ),
    ]
    paired_ci = {}
    for source, model, path, arms in (
        ("openai", "OpenAI gpt-6.1-terra", "/openai/arms", openai["openai"]["arms"]),
        ("qwen", "Qwen2.5-VL 7B", "/scoring/arms", data["qwen"]["scoring"]["arms"]),
        ("vega", "Vega-U 0.8B", "/scoring/arms", data["vega"]["scoring"]["arms"]),
    ):
        for tau in (0.2, 0.5):
            for policy in ("raw", "calibrated", "calibrated-dt"):
                arm = f"{policy}-tau{tau}"
                frozen = arms[arm]
                row = replay_row(
                    "full_ek_measured",
                    model,
                    policy,
                    tau,
                    source,
                    f"{path}/{arm}",
                    frozen["ticks"],
                    cohort,
                    frozen["verdict_vs_b1"]["verdict"],
                )
                for export, original in zip(
                    (
                        "follow_pct",
                        "visible_wrong_pct",
                        "visible_lost_pct",
                        "blind_false_lock_pct",
                        "all_wrong_lock_pct",
                    ),
                    METRICS,
                    strict=True,
                ):
                    check_match(
                        row[export], frozen["metrics"][original], f"{source} {arm} {export}", 1e-6
                    )
                rows.append(row)
                if tau == 0.2:
                    paired_ci[f"{source}/{arm}"] = {
                        ("Baseline" if other == "B1" else other): select_ci(value)
                        for other, value in sorted(frozen["comparisons"].items())
                        if other in ("B1", "raw-tau0.2", "calibrated-tau0.2")
                    }
    for tau in ("0.2", "0.5"):
        for policy, result in dt["cells"][tau].items():
            counts = result["counts"]
            check_match(counts["all"], cohort["all_ticks"], f"DT {tau} {policy} full")
            rows.append(
                replay_row(
                    "fixed_question_factorial",
                    "Historical N5 / OSNet-AIN",
                    policy,
                    float(tau),
                    "dt",
                    f"/cells/{tau}/{policy}/counts",
                    {**counts, "wrong": counts["wrong_or_wrong_camera"]},
                    cohort,
                )
            )
    n1 = dt["historical_references"]["N1"]["counts"]
    rows.append(
        replay_row(
            "frozen_reference",
            "N1",
            "rule_seeded_research_tracker",
            None,
            "dt",
            "/historical_references/N1/counts",
            {**n1, "wrong": n1["wrong_or_wrong_camera"]},
            cohort,
        )
    )

    pilot_path = "/n3l_closed_loop_replay_28_segments/arms"
    pilot_arms = data["pilot"]["n3l_closed_loop_replay_28_segments"]["arms"]
    for key, record in pilot_arms.items():
        if "-PropB-" not in key:
            continue
        counts = seconds_counts(record, cohort, ("wrong_s", "lost_s", "false_lock_s"))
        row = replay_row(
            "pilot_hybrid_scaled",
            "OpenAI Proposal B",
            "observed_swap_and_scaled_cache",
            float(key.rsplit("tau", 1)[1]),
            "pilot",
            f"{pilot_path}/{key}",
            counts,
            cohort,
            record["c1_c5"],
        )
        check_match(row["all_wrong_lock_s"], record["wrong_plus_false_lock_s"], key, 1e-6)
        check_match(row["follow_pct"] / 100, record["follow_rate"], key, 0.000051)
        rows.append(row)
    integrated = data["integrated"]
    check_match(
        {
            key: tick_count(sec, cohort["tick_s"])
            for key, sec in integrated["denominators_s"].items()
        },
        {"blind_s": 1608, "total_s": 7058, "visible_s": 5450},
        "Integrated cohort",
    )
    for key, record in integrated["arms"].items():
        if not key.startswith("V2_"):
            continue
        counts = seconds_counts(record, cohort, ("wrong_person_s", "lost_s", "blind_fl_s"))
        row = replay_row(
            "integrated_v2_scaled",
            "Historical OpenAI N5",
            key.split("_")[1],
            float(key.rsplit("tau", 1)[1]),
            "integrated",
            f"/arms/{key}",
            counts,
            cohort,
            integrated_verdict(record["passes_c1_c5"]),
        )
        check_match(row["all_wrong_lock_s"], record["wrong_plus_blind_fl_s"], key, 1e-6)
        check_match(row["follow_pct"], record["follow_pct"], key, 0.0051)
        rows.append(row)
    for key, arm in data["reid"]["arms"].items():
        if key == "B1":
            check_match(arm["ticks"], n3l["b1"]["ticks"], "Re-ID frozen Baseline")
        else:
            rows.append(
                replay_row(
                    "reid_ablation",
                    "Historical N5 / OSNet-AIN",
                    key,
                    None,
                    "reid",
                    f"/arms/{key}/ticks",
                    arm["ticks"],
                    cohort,
                    arm["verdict"]["verdict"],
                )
            )

    # Compare the duplicate references before emitting their canonical rows.
    for name, expected in (("B1", n3l["b1"]["ticks"]), ("N3-L", n3l["main"]["N3-L"]["ticks"])):
        observed = openai["openai"]["arms"][name]["ticks"]
        for key in ("correct", "wrong", "lost", "false_lock", "visible"):
            check_match(observed[key], expected[key], f"{name} duplicate reference {key}")
    paired_ci["openai_minus_vega/calibrated-dt-tau0.2"] = select_ci(
        openai["openai_minus_vega_paired_ci"]["calibrated-dt-tau0.2"]
    )
    return cohort, rows, paired_ci


def raw_pair_summary(rows):
    ids = {(row.get("set"), row["pair_id"]) for row in rows}
    if len(ids) != len(rows):
        raise ValueError("Duplicate answer for a fixed pair")
    return ids, {
        "model_tags": sorted({row["model"] for row in rows}),
        "statuses": dict(sorted(Counter(row["status"] for row in rows).items())),
    }


def pair_results(data):
    openai = data["openai"]
    colab = data["colab160"]
    openai_splits = openai["response_splits"]
    reid_rows = {
        "source": "openai",
        "json_pointer": "/response_splits",
        "model": openai["model"],
        "request": openai["request"],
        "splits": openai_splits,
        "cost_usd": {
            k: openai["cost_usd"][k]
            for k in ("all_answers_usd", "new_ok_usd", "current_ledger_usd")
        },
    }
    full = {"OpenAI": reid_rows}
    pilot = {
        "pairs": colab["n_pairs"],
        "hardware": colab["colab_hardware"],
        "paper_summary_source": "colab160",
        "openai_same_pair_source": "pilot",
        "raw_colab": {},
        "source_reported_metrics": colab["models"],
    }
    pair_sets = {}
    for model in ("qwen", "vega"):
        full_key = f"full_{model}_raw"
        pilot_key = f"pilot_{model}_raw"
        hardware = f"{model}_hardware"
        full_ids, info = raw_pair_summary(data[full_key])
        pilot_ids, pilot_info = raw_pair_summary(data[pilot_key])
        counts = dict(sorted(Counter(split for split, _ in full_ids).items()))
        check_match(counts, data[model]["calibration"]["counts"], f"{model} full split counts")
        check_match(
            counts,
            {split: row["n"] for split, row in openai_splits.items()},
            f"{model} vs OpenAI split counts",
        )
        check_match(len(pilot_ids), colab["n_pairs"], f"{model} pilot pair count")
        check_match(info["statuses"], {"VALID": len(full_ids)}, f"{model} full raw status")
        check_match(
            data[model]["inputs"]["n5_pairs_sha256"],
            openai["sources"]["pairs_sha256"],
            f"{model} / OpenAI frozen pair manifest",
        )
        pair_sets[model] = (full_ids, pilot_ids)
        latency = data[model]["latency"]
        full[model] = {
            **info,
            "raw_source": full_key,
            "source": model,
            "hardware_source": hardware,
            "hardware": data[hardware],
            "splits": counts,
            "api_usd": data[model]["usd"],
            "measured_E_latency_s": {
                "n": latency["measured_e_n"],
                "p50": latency["measured_e_p50_s"],
                "p95": latency["measured_e_p95_s"],
            },
        }
        pilot["raw_colab"][model] = {**pilot_info, "source": pilot_key}
    check_match(pair_sets["vega"], pair_sets["qwen"], "Qwen/Vega matching pair IDs")
    check_match(
        data["vega"]["inputs"]["pack_manifest_sha256"],
        data["qwen"]["inputs"]["pack_manifest_sha256"],
        "Qwen/Vega frozen image pack",
    )
    pilot["notes"] = (
        "Source-reported n_valid is a report-stage score field. Vega has 160 raw INVALID rows."
    )
    return {"full_ek_pairs": full, "pilot_160_pairs": pilot}


def event_metrics(result):
    return {
        "camera_hits": result["camera_hits"],
        "matched_switches": result["switch_status"]["HIT"],
        "reacquisitions": result["reacquire_status"]["HIT"],
        "extra_switches_in_switch_windows": result["extra_moves_in_switch_windows"],
    }


def decision_breakdown(decisions):
    counts = decisions["counts"]
    check_match(sum(counts.values()), 917, "failure subset")
    paired = decisions["without_dt_arm_pairing"]
    buckets = paired["by_baseline_funnel_bucket"]
    check_match(set(buckets), set(counts), "paired outcomes")
    check_match(set(decisions["groups"]), set(counts), "diagnosis outcomes")
    causes = Counter()
    for outcome, total in counts.items():
        bucket = buckets[outcome]
        check_match(bucket["total"], total, f"{outcome} paired denominator")
        if not 0 <= bucket["correct"] <= total:
            raise ValueError(f"{outcome} paired correct outside denominator")
        primary = {
            key.removeprefix("primary:"): value
            for key, value in decisions["groups"][outcome].items()
            if key.startswith("primary:")
        }
        check_match(sum(primary.values()), total, f"{outcome} primary partition")
        causes.update(primary)
    return {
        "source": "decisions",
        "json_pointer": "/counts",
        "selected_failure_ticks": sum(counts.values()),
        "classes": counts,
        "primary_decision_counts": dict(sorted(causes.items())),
        "without_dt_arm_pairing": paired,
        "all_tick_classes": decisions["all_tick_classes"],
    }


def other_evidence(data):
    q5, q5openai, confirm, b4 = (data[k] for k in ("q5", "q5openai", "q5confirm", "b4"))
    events = {
        "anchors": q5["anchors"],
        "switch_required": q5["switch_opportunities"],
        "reappearances": q5["reappearances"],
    }
    for obj in (q5openai, confirm):
        check_match(obj["scope"], events, "Q5 event population")
    q5_rows = {
        "Baseline": {"source": "q5", **event_metrics(q5["arms"]["B1"])},
        "N3-L": {"source": "q5", **event_metrics(q5["arms"]["N3-L"])},
        "OpenAI-calibrated-dt-tau0.2": {
            "source": "q5openai",
            **event_metrics(q5openai["event_summaries"]["OpenAI-calibrated-dt-tau0.2"]),
        },
    }
    confirmation = {}
    for key, outcome in confirm["outcomes"].items():
        tracking = confirm["tracking"][key]
        confirmation[key.replace("B1/", "Baseline/")] = {
            **event_metrics(confirm["event_summaries"][key]),
            "meets_all": outcome["meets_all"],
            "follow_pct": ratio(tracking["correct_ticks"], tracking["visible_ticks"]),
            "full_wrong_lock_pct": ratio(
                tracking["whole_wrong_lock_ticks"], tracking["known_ticks"]
            ),
        }
    demo = []
    for arm in b4["arms"]:
        src = arm["all8"]
        rec = {
            k: src[k]
            for k in (
                "tick_count",
                "visible_ticks",
                "blind_ticks",
                "duration_s",
                "follow_ticks",
                "follow_rate_pct_of_visible",
                "wrong_ticks",
                "wrong_s",
                "wrong_pct_full",
                "wrong_blind_s",
                "visible_no_box_s",
                "settled_lost_s",
            )
        }
        first = src["first_wrong"]
        demo.append(
            {
                **rec,
                "source_commit": arm["source_commit"],
                "trace_sha256": arm["trace_sha256"],
                "first_wrong_us": first["timestamp_us"] if first else None,
            }
        )
    decisions = data["decisions"]
    return {
        "fixed_question_diagnostics": {
            "source": "dt",
            "json_pointer": "/api",
            "answered_in_segment": data["dt"]["api"]["openai_lr_applied"],
            "eligible_queries": data["dt"]["api"]["questions_eligible"],
            "factorial_interaction": {
                tau: block["interaction"] for tau, block in data["dt"]["contrasts"].items()
            },
        },
        "reid_counterfactual": {
            "source": "reid",
            "json_pointer": "/override_interventions/without_discordant_overrides",
            "cloud_overrides": data["reid"]["A3_temp_counts"]["replaced_by_cloud"],
            **{
                k: data["reid"]["override_interventions"]["without_discordant_overrides"][k]
                for k in ("removed_pairs", "A3_minus_counterfactual")
            },
        },
        "decision_diagnosis_917_ticks": decision_breakdown(decisions),
        "q5_events": {
            "denominators": events,
            "arms": q5_rows,
            "display_confirmation": {"source": "q5confirm", "policies": confirmation},
        },
        "demo_b4_source_clock": {
            "source": "b4",
            "json_pointer": "/arms",
            "run_id": b4["source"]["run_id"],
            "visibility_proxy": b4["primary_visibility_rule"],
            "arms": demo,
        },
    }


def payloads(data, index_sha):
    cohort, rows, ci = build_tracking(data)
    normalized = io.StringIO(newline="")
    writer = csv.DictWriter(normalized, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    payload = {
        "schema": "amidst.report.cross-model-evidence.v1",
        "source_index_sha256": index_sha,
        "cohort_28_segments": cohort,
        "tracking_rows": rows,
        "paired_95pct_ci_pp_tau_0_2": ci,
        **pair_results(data),
        **other_evidence(data),
    }
    return {
        "cross_model_tracking.csv": normalized.getvalue().encode("utf-8"),
        "cross_model_evidence.json": (
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        ).encode("utf-8"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--inputs", type=Path, help="offline directory of filenames from the source index"
    )
    source.add_argument(
        "--fetch", action="store_true", help="read pinned GitHub files through gh API"
    )
    parser.add_argument(
        "--check", action="store_true", help="compare generated bytes against existing outputs"
    )
    parser.add_argument(
        "--out", type=Path, default=HERE, help="output directory or the directory to verify"
    )
    args = parser.parse_args()
    index_raw = INDEX.read_bytes()
    data = read_sources(json.loads(index_raw), args.inputs, args.fetch)
    files = payloads(data, sha256(index_raw).hexdigest())
    if not args.check:
        args.out.mkdir(parents=True, exist_ok=True)
    for name, raw in files.items():
        path = args.out / name
        if args.check:
            if path.read_bytes() != raw:
                raise ValueError(f"{name}: generated bytes differ")
        else:
            path.write_bytes(raw)
    print(f"{len(data)} pinned source files and {len(files)} output files")


if __name__ == "__main__":
    main()
