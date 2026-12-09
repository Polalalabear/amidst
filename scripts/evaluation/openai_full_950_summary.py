"""Assemble the published #950 report from an offline score and frozen sources."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path

from openai_full_950 import ROOT, pinned
import tracker_stage0 as stage

REPORT = ROOT / "report/tracker/data/openai-full-950"
RUN = "openai-full-950"
N5 = "tracker-n5-cloud-20261201/r1"
VEGA_COMMIT = "629533e14ea02f96d82ddfad4094d6a725020808"
N5_COMMIT = "3c7c5d19bdb1851d87f58bbabb615a1c03c51224"
VEGA_SUMMARY_SHA = "30b196f05cf27186a16e664462742915f2401d1f3f309fd1e666d0131bc48aed"
N5_SUMMARY_SHA = "7df33b10fa43ed1792abb218005d1cc9437dff2272756c73c71247782994bc38"
N5_RESCORE_SHA = "8358b5811c938467c2593bf31c9a4f81a83309232f594de7e6757bb67ce9821d"
PUBLISHED_SUMMARY_SHA = "56599c39df9bf7afb55e4fc6328a2e3f42cddb074b333760d8c784ad0f71294f"
DECIMAL_ZERO = Decimal(0)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def read_rows(raw):
    return [json.loads(line, parse_float=Decimal) for line in raw.splitlines() if line.strip()]


def ledger_slice(v, evidence, source, after, through):
    rows = []
    lines = []
    for line in (evidence / source["path"]).read_bytes().splitlines(keepends=True):
        if not line.strip():
            continue
        row = json.loads(line, parse_float=Decimal)
        if after < timestamp(row["ts"]) <= through:
            lines.append(line)
            rows.append(row)
    raw = b"".join(lines)
    require(v.sha(raw) == source["sha256"], f"ledger snapshot changed: {source['path']}")
    return raw, rows


def ledger_totals(rows):
    costs = defaultdict(Decimal)
    for row in rows:
        value = row.get("est_cost_usd")
        if row["outcome"] != "DENIED" and isinstance(value, (Decimal, int)):
            costs[row["outcome"]] += value
    return costs


def read_budget(v, evidence, snapshot):
    baseline_spec = snapshot["baseline"]
    baseline = json.loads(v.read_pinned(evidence / baseline_spec["path"], baseline_spec["sha256"]),
                          parse_float=Decimal)
    start, prior_through, run_through = map(timestamp, (
        baseline["effective_at"], snapshot["prior_through_utc"], snapshot["run_through_utc"],
    ))
    require(start < prior_through < run_through, "budget dates are out of order")
    seen = {}
    prior = baseline["actual_total_usd"]
    duplicate_total = DECIMAL_ZERO
    for source in snapshot["prior_ledgers"]:
        raw, rows = ledger_slice(v, evidence, source, start, prior_through)
        require(source["path"] not in seen, f"duplicate snapshot path: {source['path']}")
        cost = sum(ledger_totals(rows).values())
        duplicate_of = source.get("duplicate_of")
        if duplicate_of:
            require(raw == seen.get(duplicate_of), "marked duplicate N5 ledgers differ")
            duplicate_total += cost
        seen[source["path"]] = raw
        prior += cost
    raw, run_rows = ledger_slice(v, evidence, snapshot["run_ledger"], prior_through, run_through)
    require(snapshot["run_ledger"]["path"] == f"{RUN}/ledger/usage.jsonl", "wrong run ledger")
    # These amounts are published with the precision of the original budget snapshot.
    return baseline["cap_usd"], prior.normalize(), (prior - duplicate_total).normalize(), raw, run_rows


def reconcile(v, evidence, snapshot, valid):
    cap, prior, prior_dedup, ledger_raw, ledger = read_budget(v, evidence, snapshot)
    outcomes = Counter(row["outcome"] for row in ledger)
    require(outcomes == {"OK": 1632, "ERROR": 3}, "unexpected ledger outcome counts")
    errors = [r for r in ledger if r["outcome"] == "ERROR"]
    require(all(r["prompt_tokens"] is None and r["completion_tokens"] is None for r in errors),
            "schema errors contain provider token usage")
    reservations = read_rows((evidence / RUN / "initial-schema-error.jsonl").read_bytes())
    failures = [r for r in reservations if r["status"] == "ERROR"]
    # The third reservation was persisted only in the guard ledger.
    require(len(failures) == 2 and all(
        row["error"].startswith("FileNotFoundError:") and "q-core" in row["error"]
        for row in failures
    ), "schema failure archive is inconsistent with the ledger")
    costs = ledger_totals(ledger)
    reused = [r for r in valid if r.get("reused_937")]
    new = [r for r in valid if not r.get("reused_937")]
    require((len(reused), len(new)) == (160, 1632), "unexpected new/reused response count")
    require(sum(r["cost_usd"] for r in new) == costs["OK"],
            "new response costs do not match the ledger")
    reused_usd = sum(r["cost_usd"] for r in reused)
    total = sum(costs.values())
    for receipt in ("dry-160.json", "dry-163.json"):
        previous = json.loads((evidence / RUN / receipt).read_bytes(), parse_float=Decimal)["previous"]
        require(previous.quantize(Decimal("0.0000001")) == prior,
                f"preflight cumulative cost differs: {receipt}")
    values = dict(
        new_ok_usd=costs["OK"], new_error_reservation_usd=costs["ERROR"],
        current_ledger_usd=total, reused_answer_usd=reused_usd,
        all_answers_usd=costs["OK"] + reused_usd,
        prior_budget_receipt_usd=prior, conservative_cumulative_usd=prior + total,
        dedup_prior_usd=prior_dedup, dedup_guard_cumulative_usd=prior_dedup + total,
        dedup_excluding_known_unsent_error_reservation_usd=prior_dedup + costs["OK"],
    )
    return int(cap), {k: format(value, "f") for k, value in values.items()}, dict(outcomes), ledger_raw


def historical_pair_delay(v, evidence, n5):
    raw = v.read_pinned(evidence / N5 / "answers.jsonl", n5["inputs"]["answers_sha256"])
    records = {(r["pair_id"], r["order"]): r for r in read_rows(raw) if r["status"] == "VALID"}
    pairs = json.loads(v.read_pinned(evidence / N5 / "pairs.json", v.PAIRS_SHA))["pairs"]
    result = {}
    for split in ("E", "K"):
        pair_rows = [
            [records[(p["pair_id"], order)] for order in (0, 1)]
            for p in pairs if p["set"] == split
        ]
        clocks = sorted(float(max(r["api_s"] for r in pair)) for pair in pair_rows)
        result[split] = {
            "pairs": len(pair_rows), "max_order_p50_s": v.quantile(clocks, .5),
            "max_order_p95_s": v.quantile(clocks, .95),
            "cost_usd": str(sum(r["cost_usd"] for pair in pair_rows for r in pair)),
        }
    return result


def historical_arm_metrics(v, pilot, denominators):
    results = {}
    for name, arm in pilot["tracking_arms"].items():
        if not name.startswith("N3-L"):
            continue
        counts = Counter()
        for family in arm["family_counts"].values():
            counts.update(family)
        require(counts["visible_ticks"] == denominators["visible"], "N5 visible denominator differs")
        results[name] = v.percentages(dict(
            correct=counts["correct_ticks"], visible=counts["visible_ticks"],
            lost=counts["lost_ticks"], blind=denominators["blind"],
            wrong=counts["wrong_person_ticks"], false_lock=counts["blind_fl_ticks"],
        ))
    return results


def compare_vega(v, score, cases, vega, pilot):
    require(score["sources"] == vega["scoring"]["sources"], "Vega scoring provenance differs")
    require(score["sources"]["gt_list_sha256"] == pilot["gt_list_sha256"], "N5 GT provenance differs")
    for baseline in ("B1", "N3-L"):
        require(score["arms"][baseline] == vega["scoring"]["arms"][baseline],
                f"baseline differs: {baseline}")
    scorer = stage.load_scorer()
    require(score["bootstrap"] == {"families": 16, "replicates": scorer.BOOT_N, "seed": scorer.BOOT_SEED},
            "bootstrap settings differ")
    names = {f"{kind}-tau{tau:g}" for kind in ("raw", "calibrated", "calibrated-dt") for tau in v.TAUS}
    require(set(score["traces"]) == names, "unexpected replay arms")
    reference = score["arms"]["B1"]["ticks"]
    result = {}
    for name in sorted(names):
        arm = score["arms"][name]
        require(all(arm["ticks"][k] == reference[k] for k in ("visible", "blind", "unknown")),
                f"scoring denominators differ: {name}")
        require(set(score["traces"][name]["rows_sha256"]) == set(cases), f"case hashes missing: {name}")
        result[name] = v.paired_ci(scorer, cases, arm["per_case_ticks"],
                                   vega["scoring"]["arms"][name]["per_case_ticks"])
    return result


def compact(arm):
    return {k: val for k, val in arm.items() if k != "per_case_ticks"}


def assemble(v, deps, evidence, scored):
    score_raw = scored.read_bytes()
    score = json.loads(score_raw)
    vega = json.loads(v.read_pinned(deps / "vega-summary.json", VEGA_SUMMARY_SHA))
    pilot = json.loads(v.read_pinned(deps / "n5-dt-summary.json", N5_SUMMARY_SHA))
    n5 = json.loads(v.read_pinned(ROOT / "report/tracker/data/n5/rescore_review878/eval.json", N5_RESCORE_SHA))
    pack = v.N.Pack(evidence / "e8-pack-20261128/pack")
    cases = json.loads(pack.read("part2/cases.json"))
    require(len(cases) == 28 and len({meta["family"] for meta in cases.values()}) == 16,
            "replay scope differs")
    require(v.N.PACK_MANIFEST_SHA == vega["inputs"]["pack_manifest_sha256"], "E8 manifest differs")
    require({key: item["status"] for key, item in score["splits"].items()}
            == {"E": {"VALID": 1403}, "K": {"VALID": 389}}, "unexpected E/K coverage")
    answers_raw = v.read_pinned(evidence / RUN / "answers.jsonl", score["answers_sha256"])
    valid = read_rows(answers_raw)
    require(len(valid) == 1792 and all(r["status"] == "VALID" for r in valid), "answer cache differs")
    budget = json.loads((REPORT / "budget-snapshot.json").read_bytes())
    cap, costs, outcomes, ledger_raw = reconcile(v, evidence, budget, valid)
    same_arm_ci = compare_vega(v, score, cases, vega, pilot)

    recorded = {"answers.jsonl": answers_raw, "ledger/usage.jsonl": ledger_raw, "summary.json": score_raw}
    for name in ("pairs.json", "dry-160.json", "dry-163.json", "initial-schema-error.jsonl"):
        recorded[name] = (evidence / RUN / name).read_bytes()
    return {
        "scope": {"families": 16, "segments": 28, "ticks": 7058, "tick_seconds": 0.2, "identity": "UNCONFIRMED"},
        "model": score["model"],
        "request": {"detail": "low", "order": 0, "reasoning_effort": "low", "max_completion_tokens": 300},
        "sources": {
            **score["sources"],
            **{k: score[k] for k in ("answers_sha256", "pairs_sha256", "reid_sha256", "graph_sha256", "dependencies")},
            "vega_commit": VEGA_COMMIT, "vega_summary_sha256": VEGA_SUMMARY_SHA,
            "n5_comparison_commit": N5_COMMIT, "n5_summary_sha256": N5_SUMMARY_SHA,
            "n5_pair_evaluation_sha256": N5_RESCORE_SHA,
        },
        "response_splits": score["splits"],
        "budget_cap_usd": cap,
        "request_outcomes_new": outcomes,
        "cost_usd": costs,
        "openai": {
            "arms": {name: compact(arm) for name, arm in score["arms"].items()},
            "E_auc": score["e_set_auc"],
            "query_coverage": {name: trace["queries"] for name, trace in score["traces"].items()},
        },
        "vega": {
            "arms": {name: compact(vega["scoring"]["arms"][name]) for name in same_arm_ci},
            "E_auc": vega["scoring"]["e_set_auc"],
            "latency": vega["latency"],
        },
        "openai_minus_vega_paired_ci": same_arm_ci,
        "historical_n5": {
            "E_auc": n5["B_discrimination"], "all_calls": n5["A_usability"],
            "pair_arrival_clock": historical_pair_delay(v, evidence, n5),
            "arms": historical_arm_metrics(v, pilot, score["arms"]["B1"]["ticks"]),
        },
        "bootstrap": score["bootstrap"],
        "local_run_artifacts": {
            name: {"path": f"local/evidence/{RUN}/{name}", "bytes": len(raw), "sha256": v.sha(raw)}
            for name, raw in recorded.items()
        },
    }


def verify_published(v, raw, published_path=None):
    path = REPORT / "summary.json" if published_path is None else Path(published_path)
    published = path.read_bytes()
    published_sha = v.sha(published)
    computed_sha = v.sha(raw)
    require(
        published_sha == PUBLISHED_SUMMARY_SHA,
        f"published summary SHA-256 mismatch (expected {PUBLISHED_SUMMARY_SHA}, got {published_sha})",
    )
    require(
        computed_sha == PUBLISHED_SUMMARY_SHA and raw == published,
        f"assembled summary does not match the published bytes (computed SHA-256 {computed_sha})",
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--deps", type=Path, required=True)
    ap.add_argument("--evidence", type=Path, required=True)
    ap.add_argument("--score", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--verify-published", action="store_true")
    args = ap.parse_args(argv)
    v = pinned(args.deps, "tracker_calibrated_open_vlm")
    doc = assemble(v, args.deps, args.evidence, args.score)
    raw = (json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if args.verify_published:
        verify_published(v, raw)
    with args.output.open("xb") as dst:
        dst.write(raw)
    print(f"SHA-256 {v.sha(raw)}")


if __name__ == "__main__":
    main()
