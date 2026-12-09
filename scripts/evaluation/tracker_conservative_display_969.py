"""Causal, display-only recovery experiment with frozen #951 beliefs and answers."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from functools import partial
from pathlib import Path

import numpy as np
import tracker_coverage_ceiling as coverage
from tracker_n6_appearance import iou

ROOT = coverage.ROOT
PREREG = ROOT / "docs/operations/TRACKER_CONSERVATIVE_DISPLAY_969_PREREG.md"
PREREG_SHA = "f593a0b87f0e540251e10dd24523505521a93925b73b3b90fdac82e21aefd99d"
REPLAY_SHA = "39a175f2554f937bb7cd6dd3aa7afdbb36f6d85054dd49698f77e79a5ecb0f75"
COVERAGE_REPORT = ROOT / "report/tracker/data/coverage-ceiling/summary.json"
COVERAGE_SHA = "0d3467330938da422317e37cc4771eb1aee9945e902c048ff544b88b025d1801"
POST_SEED_RANGE = (0.10, 0.20)
FIXED_MARGIN = 0.06
MARGINS = (0.02, 0.04, 0.06, 0.08, 0.10, 0.12, 0.15, 0.20)
MIN_FIT_TICKS = 50
MIN_FIT_FAMILIES = 4
MAX_COVERAGE = Fraction(1, 4)
BASE = "tau0.2"
HIGH = "tau0.5"
NAMES = (BASE, HIGH, "fixed-margin", "lofo-margin")
TARGET_ARM = "951/calibrated-dt-tau0.2"
BASELINES = {BASE: TARGET_ARM, HIGH: "951/calibrated-dt-tau0.5"}
METRICS = ("follow", "visible_wrong", "lost", "blind_false_lock", "all_wrong_lock")


@dataclass(frozen=True)
class Candidate:
    tick: int
    index: int
    probability: float
    margin: float
    xy: tuple[float, float]
    color: str
    boxes: dict


def top_candidate(tick, obs, dets, probs):
    if not probs:
        return None
    top = max(range(len(probs)), key=lambda j: (probs[j], -j))
    p = probs[top]
    second = max((v for j, v in enumerate(probs) if j != top), default=0.0)
    entry = obs[top]
    boxes = {}
    for member in entry["members"]:
        camera = member["camera_id"]
        index = int(member["detection_id"][1:]) - 1
        boxes[camera] = dets[camera][index]["bbox"]
    return Candidate(tick, top, p, p - second, tuple(entry["xy"]), entry["color"], boxes)


def linked(previous, current):
    return (
        previous.tick + 1 == current.tick
        and previous.color == current.color
        and math.dist(previous.xy, current.xy) <= 0.6
        and any(
            iou(previous.boxes[cam], current.boxes[cam]) >= 0.30
            for cam in previous.boxes.keys() & current.boxes.keys()
        )
    )


def supported(past, current):
    if current is None or not POST_SEED_RANGE[0] <= current.probability < POST_SEED_RANGE[1]:
        return False
    if len(past) != 2 or any(row is None for row in past):
        return False
    earlier, previous = past
    return (
        max(earlier.probability, previous.probability) >= POST_SEED_RANGE[1]
        and linked(earlier, previous)
        and linked(previous, current)
    )


def fit_margin(margins_by_family):
    """The budget depends solely on the frequency of proposed causal rescues."""
    groups = [margins for margins in margins_by_family.values() if margins]
    counts = [m for group in groups for m in group]
    reliable = len(groups) >= MIN_FIT_FAMILIES and len(counts) >= MIN_FIT_TICKS
    margin = (
        next(
            (t for t in MARGINS if sum(m >= t for m in counts) <= MAX_COVERAGE * len(counts)),
            MARGINS[-1],
        )
        if reliable
        else MARGINS[-1]
    )
    return {
        "margin": margin,
        "fit_reliable": reliable,
        "training_families_with_support": len(groups),
        "training_ticks_with_support": len(counts),
        "training_ticks_clearing_margin": sum(m >= margin for m in counts),
    }


def local_folds(replay, cases):
    by_family = {meta["family"]: [] for meta in cases.values()}
    for cid, doc in replay.items():
        by_family[cases[cid]["family"]].extend(margin for _, margin in doc["opportunities"])
    return {
        excluded: fit_margin({f: rows for f, rows in by_family.items() if f != excluded})
        for excluded in sorted(by_family)
    }


def tracker_class(dt_tracker):
    class TracedTracker(dt_tracker):
        """Inspect assignment evidence from the final update of each emitted tick."""

        def __init__(self, *args, rescue_margin, **kwargs):
            super().__init__(*args, **kwargs)
            self.past = deque(maxlen=2)
            self.last_association = None
            self.rescue_margin = rescue_margin
            self.opportunities = []
            self.rescues = []

        def _belief_step(self, tick, obs):
            asc, had, acquired = super()._belief_step(tick, obs)
            target = next((i for i, t in enumerate(had) if t.tid == self.target), None)
            probs = [] if target is None or acquired else asc["p_assign"][target]
            self.last_association = tick, probs
            return asc, had, acquired

        def _row(self, tick, obs, shown, events, dets):
            when, probs = self.last_association
            if when != tick:
                raise ValueError("Only the emitted tick can update display evidence")
            current = top_candidate(tick, obs, dets, probs)
            if supported(self.past, current):
                self.opportunities.append((tick, current.margin))
                if shown is None and self.rescue_margin is not None:
                    if current.margin >= self.rescue_margin:
                        shown = (current.index, current.probability)
                        self.rescues.append(tick)
            self.past.append(current)
            return super()._row(tick, obs, shown, events, dets)

    return TracedTracker


def replay_inputs(evidence, pins):
    module, proposal, cal = coverage.load_openai_modules(pins)
    root = evidence / coverage.OPENAI_SOURCE
    expected = json.loads(
        coverage.ablation.pinned_bytes(root / "summary.json", coverage.OPENAI_SCORE_SHA)
    )
    answer_path = root / "answers.jsonl"
    coverage.ablation.pinned_bytes(answer_path, expected["answers_sha256"])
    marked = evidence / "tracker-n5-cloud-20261201/r1/pairs.json"
    pairs = json.loads(cal.read_pinned(marked, cal.PAIRS_SHA))["pairs"]
    if Counter(pair["set"] for pair in pairs) != cal.EXPECTED_PAIRS:
        raise ValueError("Frozen E/K sets differ")
    answers, _ = module.checked_answers(proposal, cal, pairs, answer_path)
    pack = coverage.n1.Pack(evidence / "e8-pack-20261128/pack")
    inp = coverage.n1.load(pack)
    cases = inp["cases"]
    families = sorted({m["family"] for m in cases.values()})
    if any(cases[p["case_id"]]["family"] != p["family"] for p in pairs):
        raise ValueError("Wrong family for E/K source")
    e, k = ([pair for pair in pairs if pair["set"] == key] for key in ("E", "K"))
    lrs = cal.pair_lrs(e, answers, cal.fit_lofo(k, answers, families))
    source = cal.AnswerCache(e, answers, lrs, proposal.MODEL, "measured", 1.0, "lr")
    reid = cal.N3L.ReidScores(evidence / "tracker-n6-20261130/scores.json")
    if reid.sha256 != cal.REID_SHA:
        raise ValueError("Re-ID source differs")
    graph = json.loads(cal.read_pinned(coverage.ablation.GRAPH, cal.DT_GRAPH_SHA))
    return inp, cal, source, reid, cal.camera_hops(graph), expected


def replay_arm(evidence, pins, name, margins=None):
    inp, cal, source, reid, hops, expected = replay_inputs(evidence, pins)
    tracker = tracker_class(cal.DTTracker)
    tau = 0.5 if name == HIGH else 0.2
    options = dict(cal.N.PARAMS, tau_show=tau)
    results = {}
    for cid, meta in sorted(inp["cases"].items()):
        margin = None if margins is None else margins[meta["family"]]
        source_rows, b1_rows = inp["ticks"][cid], inp["b1"][cid]
        handler = tracker(
            cid,
            meta["cameras"],
            inp["graph"],
            cal.N.first_acquire(b1_rows),
            cal.A.reference_of(b1_rows),
            source,
            {"lr_field": "lr"},
            options,
            reid=reid,
            hops=hops,
            rescue_margin=margin,
        )
        last = source_rows[-1]["tick"]
        rows, beliefs = [], []
        for item in source_rows:
            row, belief = handler.step3(item["tick"], item["cands"], item["dets"], last)
            rows.append(row)
            beliefs.append(belief)
        bad = cal.N.check_format(rows, b1_rows, source_rows, meta["cameras"], beliefs, options)
        if bad:
            raise ValueError(f"Format differs: {cid}, {name}, {bad[:5]}")
        handler.log["effective"] = handler.effective()
        results[cid] = {
            "rows": rows,
            "belief_sha256": coverage.ablation.sha(beliefs),
            "opportunities": handler.opportunities,
            "rescues": handler.rescues,
            "log": handler.log,
        }
    if name in BASELINES:
        other = BASELINES[name].removeprefix("951/")
        coverage.checked_rows(
            {cid: value["rows"] for cid, value in results.items()},
            expected["traces"][other]["rows_sha256"],
            name,
        )
    bad = cal.N3.check_causal(results) + cal.N3L.check_a14(results, stack=False)
    if bad:
        raise ValueError(f"Replay causality or LR replacement differs: {name}, {bad[:5]}")
    print(f"Verified {name} on {len(results)} segments", flush=True)
    return results


def compact_result(rows):
    return {
        cid: {
            "rows": item["rows"],
            "rows_sha256": coverage.ablation.sha(item["rows"]),
            "belief_sha256": item["belief_sha256"],
            "evidence_log_sha256": coverage.ablation.sha(item["log"]),
            "opportunities_sha256": coverage.ablation.sha(item["opportunities"]),
            "opportunities": len(item["opportunities"]),
            "rescue_ticks": item["rescues"],
        }
        for cid, item in rows.items()
    }


def assert_same_inference(arms):
    anchor = arms[BASE]
    for name, group in arms.items():
        if group.keys() != anchor.keys():
            raise ValueError(f"Case coverage differs in {name}")
        for cid, doc in group.items():
            for key in ("belief_sha256", "evidence_log_sha256", "opportunities_sha256"):
                if doc[key] != anchor[cid][key]:
                    raise ValueError(f"{key} changed in {name}, {cid}")


def infer(evidence, pins, out):
    coverage.ablation.pinned_bytes(PREREG, PREREG_SHA)
    pack = coverage.n1.Pack(evidence / "e8-pack-20261128/pack")
    cases = coverage.n1.load(pack)["cases"]
    families = sorted({m["family"] for m in cases.values()})
    runner = partial(replay_arm, evidence, pins)
    with ProcessPoolExecutor(max_workers=2) as pool:
        base, high = (pool.submit(runner, name) for name in (BASE, HIGH))
        base_rows = base.result()
        folds = local_folds(base_rows, cases)
        fixed = pool.submit(runner, "fixed-margin", {f: FIXED_MARGIN for f in families})
        lofo = pool.submit(runner, "lofo-margin", {f: fold["margin"] for f, fold in folds.items()})
        arms = dict(
            zip(
                NAMES,
                map(compact_result, (base_rows, high.result(), fixed.result(), lofo.result())),
                strict=True,
            )
        )
    assert_same_inference(arms)
    report = {
        "schema": "amidst.tracker-conservative-display-969.replay.v1",
        "prereg_sha256": coverage.n1.sha_bytes(PREREG.read_bytes()),
        "pack_manifest_sha256": coverage.n1.PACK_MANIFEST_SHA,
        "openai_original_score_sha256": coverage.OPENAI_SCORE_SHA,
        "families": families,
        "fitted_inference_only_folds": folds,
        "arms": arms,
    }
    with out.open("xb") as handle:
        handle.write(coverage.n1.dump_bytes(report) + b"\n")


def read_inference(path):
    raw = coverage.ablation.pinned_bytes(path, REPLAY_SHA)
    replay = json.loads(raw)
    assert_same_inference(replay["arms"])
    if replay["prereg_sha256"] != PREREG_SHA:
        raise ValueError("Replay has different preregistration")
    if (
        replay["pack_manifest_sha256"] != coverage.n1.PACK_MANIFEST_SHA
        or replay["openai_original_score_sha256"] != coverage.OPENAI_SCORE_SHA
    ):
        raise ValueError("Replay source differs")
    history = json.loads(coverage.ablation.pinned_bytes(COVERAGE_REPORT, COVERAGE_SHA))["arms"]
    for arm in NAMES:
        docs = replay["arms"][arm]
        for cid, doc in docs.items():
            if coverage.ablation.sha(doc["rows"]) != doc["rows_sha256"]:
                raise ValueError(f"Inference output digest differs: {arm}, {cid}")
            if (
                arm in BASELINES
                and doc["rows_sha256"] != history[BASELINES[arm]]["cases"][cid]["rows_sha256"]
            ):
                raise ValueError(f"Published control differs: {arm}, {cid}")
    return replay, REPLAY_SHA


def read_coverage_ticks(path, *arms):
    report = json.loads(coverage.ablation.pinned_bytes(COVERAGE_REPORT, COVERAGE_SHA))
    digest = report["tick_audit_sha256"]
    raw = coverage.ablation.pinned_bytes(path, digest)
    by_arm = {arm: {} for arm in arms}
    for row in csv.DictReader(raw.decode().splitlines()):
        arm = row["arm"]
        if arm not in by_arm:
            continue
        key = row["case_id"], int(row["tick"])
        records = by_arm[arm]
        if key in records:
            raise ValueError(f"Repeated #965 audit tick in {arm}: {key}")
        records[key] = row
    if any(len(records) != 7058 for records in by_arm.values()):
        raise ValueError("Unexpected #965 source coverage")
    return by_arm, digest


def read_current_error_subset(path):
    by_arm, _ = read_coverage_ticks(path, TARGET_ARM)
    records = by_arm[TARGET_ARM]
    supported_lost = {key for key, row in records.items() if row["funnel_bucket"] == "LOST"}
    if len(supported_lost) != 480:
        raise ValueError("Unexpected #965 source coverage")
    return records, supported_lost


def diff_matrix(base, alternative, subset=None):
    shifts = Counter()
    for cid, rows in base.items():
        for tick, first in rows.items():
            if subset is None or (cid, tick) in subset:
                after = alternative[cid][tick]
                shifts[f"{first}>{after}"] += 1
    return dict(sorted(shifts.items()))


def vectors(per_case, score_inputs, families):
    by_family = {f: Counter() for f in families}
    for cid, counts in per_case.items():
        by_family[score_inputs["cases"][cid]["family"]].update(counts)
    fields = ("correct", "wrong", "lost", "false_lock", "visible", "blind", "all")
    return np.array([[by_family[f][key] for key in fields] for f in families])


def rate(counts):
    correct, wrong, lost, false_lock, visible, blind, all_ticks = np.moveaxis(counts, -1, 0)
    return 100 * np.stack(
        (
            correct / visible,
            wrong / visible,
            lost / visible,
            false_lock / blind,
            (wrong + false_lock) / all_ticks,
        ),
        axis=-1,
    )


def statistics(vector, base, draw):
    effect = rate(vector.sum(axis=0)) - rate(base.sum(axis=0))
    diff = rate(vector[draw].sum(axis=1)) - rate(base[draw].sum(axis=1))
    interval = np.percentile(diff, (2.5, 97.5), axis=0)
    return {
        metric: {"pp": float(effect[i]), "ci95_pp": list(map(float, interval[:, i]))}
        for i, metric in enumerate(METRICS)
    }


def acceptance(point, effect, folds_reliable):
    gates = {
        "C1_to_C5": point["verdict_vs_b1"]["verdict"] == "EFFECTIVE",
        "follow_plus_0_5pp": effect["follow"]["pp"] >= 0.5,
        "follow_ci_lower_positive": effect["follow"]["ci95_pp"][0] > 0,
        "blind_false_lock_increase_at_most_0_5pp": effect["blind_false_lock"]["pp"] <= 0.5,
        "all_wrong_lock_increase_at_most_0_5pp": effect["all_wrong_lock"]["pp"] <= 0.5,
        "family_fit_reliable": folds_reliable,
    }
    return {**gates, "all": all(gates.values())}


def grade(scorer, score_inputs, rows, regimes):
    import tracker_n6_eval as n6eval
    import tracker_stage0 as stage

    classes = stage.score_group(scorer, score_inputs, rows, regimes)["classes"]
    count = n6eval.error_counts(scorer, score_inputs, rows, classes)
    for cid, item in count["per_case"].items():
        item["blind"] = sum(c in scorer.BLIND_CLASSES for c in classes[cid].values())
        item["all"] = len(classes[cid])
        if item["visible"] + item["blind"] != item["all"]:
            raise ValueError(f"Unknown scoring ticks in {cid}")
    count["total"]["blind"] = sum(item["blind"] for item in count["per_case"].values())
    count["total"]["all"] = sum(item["all"] for item in count["per_case"].values())
    if tuple(count["total"][key] for key in ("visible", "blind", "all")) != (5450, 1608, 7058):
        raise ValueError("Frozen scoring denominators differ")
    return classes, count


def attach_results(scorer, score_inputs, arms, families, records, subset, folds):
    import tracker_n1_eval as n1eval
    import tracker_stage0 as stage

    rng = np.random.default_rng(scorer.BOOT_SEED)
    draw = rng.integers(len(families), size=(scorer.BOOT_N, len(families)))
    regimes = stage.regimes(score_inputs)
    _, b1 = grade(scorer, score_inputs, score_inputs["b1"], regimes)
    results = {}
    for name in NAMES:
        docs = arms[name]
        classes, count = grade(
            scorer, score_inputs, {c: item["rows"] for c, item in docs.items()}, regimes
        )
        vector = vectors(count["per_case"], score_inputs, families)
        metrics = dict(zip(METRICS, map(float, rate(vector.sum(axis=0))), strict=True))
        result = {
            "tick_counts": count["total"],
            "metrics_pct": metrics,
            "per_case_tick_counts": count["per_case"],
            "verdict_vs_b1": n1eval.verdict(count["total"], b1["total"]),
            "opportunities_before_margin": sum(doc["opportunities"] for doc in docs.values()),
            "rescue_ticks_shown": sum(len(doc["rescue_ticks"]) for doc in docs.values()),
            "inference_receipts": {
                cid: {key: val for key, val in doc.items() if key != "rows"}
                for cid, doc in docs.items()
            },
        }
        if name == BASE:
            if any(
                records[(cid, t)]["scorer_class"] != label
                for cid, per_case in classes.items()
                for t, label in per_case.items()
            ):
                raise ValueError("Scorer disagrees with #965 per tick")
            base_vector, base_classes = vector, classes
        else:
            delta = statistics(vector, base_vector, draw)
            result["delta_vs_0_2"] = delta
            result["all_tick_transitions_vs_0_2"] = diff_matrix(base_classes, classes)
            base_subset = diff_matrix(base_classes, classes, subset)
            result["formerly_candidate_supported_lost_transitions"] = base_subset
            if name in NAMES[2:]:
                fits = name != "lofo-margin" or all(fold["fit_reliable"] for fold in folds.values())
                result["acceptance"] = acceptance(result, delta, fits)
            new_displays = {(cid, t) for cid, doc in docs.items() for t in doc["rescue_ticks"]}
            result["rescue_tick_transitions"] = diff_matrix(base_classes, classes, new_displays)
        results[name] = result
    return results


def score(evidence, replay_path, tick_path, out):
    replay, replay_sha = read_inference(replay_path)
    baseline_audit, subset = read_current_error_subset(tick_path)
    scorer, score_inputs, sources = coverage.load_scoring(evidence)
    if sorted({m["family"] for m in score_inputs["cases"].values()}) != replay["families"]:
        raise ValueError("Family coverage differs")
    folds = replay["fitted_inference_only_folds"]
    results = attach_results(
        scorer, score_inputs, replay["arms"], replay["families"], baseline_audit, subset, folds
    )
    report = {
        "schema": "amidst.tracker-conservative-display-969.score.v1",
        "preregistration_sha256": PREREG_SHA,
        "replay_sha256": replay_sha,
        "baseline_coverage_audit_sha256": COVERAGE_SHA,
        "new_model_calls": 0,
        "new_api_usd": 0,
        "identity": "UNCONFIRMED",
        "physical_walkability": "UNKNOWN",
        "tick_us": 200_000,
        "bootstrap": {
            "unit": "paired family",
            "replicates": scorer.BOOT_N,
            "seed": scorer.BOOT_SEED,
        },
        "scoring_sources": sources,
        "folds": folds,
        "arms": results,
    }
    with out.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    prep = sub.add_parser("infer")
    prep.add_argument("--evidence", type=Path, required=True)
    prep.add_argument("--pins", type=Path, required=True)
    prep.add_argument("--replay", type=Path, required=True)
    grade = sub.add_parser("score")
    grade.add_argument("--evidence", type=Path, required=True)
    grade.add_argument("--replay", type=Path, required=True)
    grade.add_argument("--baseline-ticks", type=Path, required=True)
    grade.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "infer":
        infer(args.evidence, args.pins, args.replay)
    else:
        score(args.evidence, args.replay, args.baseline_ticks, args.out)


if __name__ == "__main__":
    main()
