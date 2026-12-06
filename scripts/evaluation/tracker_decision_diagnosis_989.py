"""Replay #951 without labels, then explain its #965 candidate-supported errors offline."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

import tracker_conservative_display_969 as display
import tracker_coverage_ceiling as coverage

N, N3 = coverage.n1, coverage.n3
BASE = "calibrated-dt-tau0.2"
NO_DT_ARM = "951/calibrated-tau0.2"
TAU = 0.2
FAILURES = {"LOST": 480, "WRONG_CAMERA": 308, "WRONG_PERSON": 129}
SCHEMA = "amidst.tracker-decision-diagnosis-989.v1"
EXAMPLES = (("E3-D1", 167), ("E3-C3", 97), ("E6-S03", 82))
INFERENCE_SHA = "ad01a7e8f596c4ea4b1eee67226914170597a5e42e1c3af4bb66f278be87c268"


def top(probs):
    return max(range(len(probs)), key=lambda j: (probs[j], -j), default=None)


def trace_tracker(cal):
    class TracedTracker(cal.DTTracker):
        """Capture the final association, even when the current tick is evaluated twice."""

        def _belief_step(self, tick, obs):
            anchor = self.anchor
            target = next(
                (i for i, track in enumerate(self.tracks) if track.tid == self.target), None
            )
            predictions = (
                [
                    dict(
                        zip(("mu", "P", "q"), N.predict(track, self.p), strict=True),
                        color=track.color,
                    )
                    for track in self.tracks
                ]
                if target is not None
                else []
            )
            keys = [N3.members_key(o) for o in obs]
            cloud, temp = self.arrived.get(tick, {}), self.temp.get(tick, {})
            lrs = {j: cloud.get(key, temp.get(key, 1.0)) for j, key in enumerate(keys)}
            weights = [
                cal.transition_weight(self.hops, anchor, cal.anchor_of(tick, o), self.p["dt_s"])
                if anchor is not None
                else 1.0
                for o in obs
            ]
            asc, had, acquired = super()._belief_step(tick, obs)
            probs = asc["p_assign"][target] if target is not None and not acquired else []
            shadow = probs
            if probs and any(w != 1 for w in weights):
                shadow = N3.association_lr(
                    predictions,
                    obs,
                    self.p,
                    target,
                    lrs,
                    self.spec["alpha"],
                    exclusive=self.exclusive,
                )["p_assign"][target]
            self.association = {
                "tick": tick,
                "candidates": [
                    {
                        "members": list(key),
                        "p": probs[j] if probs else None,
                        "p_without_current_dt": shadow[j] if shadow else None,
                        "dt_weight": weights[j],
                        "lr": lrs[j],
                        "lr_source": "answer"
                        if key in cloud
                        else "reid"
                        if key in temp
                        else "neutral",
                    }
                    for j, key in enumerate(keys)
                ],
                "p_miss": asc["p_miss"][target] if probs else None,
                "anchor_before": asdict(anchor) if anchor is not None else None,
                "anchor_after": asdict(self.anchor) if self.anchor is not None else None,
                "acquired": acquired,
                "seed_distance_m": (
                    min(math.dist(o["xy"], self.acquire[1]) for o in obs)
                    if acquired and obs
                    else None
                ),
            }
            return asc, had, acquired

        def _ask(self, tick, obs, asc, had, dets, last_tick):
            if tick % self.n3["query_stride_ticks"] == 0 and self.reference is not None:
                target = next((i for i, track in enumerate(had) if track.tid == self.target), None)
                if target is not None:
                    self.query_probs = asc["p_assign"][target]
            return super()._ask(tick, obs, asc, had, dets, last_tick)

        def _row(self, tick, obs, shown, events, dets):
            if self.association["tick"] != tick:
                raise ValueError("Captured an earlier tick after rollback")
            self.association.update(
                previous_camera=self.active,
                selected=None if shown is None else shown[0],
                query_probs=self.query_probs,
            )
            return super()._row(tick, obs, shown, events, dets)

    return TracedTracker


def infer(evidence, pins, out):
    baseline_path = evidence / "tracker-conservative-display-969/replay.json"
    frozen = json.loads(coverage.ablation.pinned_bytes(baseline_path, display.REPLAY_SHA))
    reference = frozen["arms"][display.BASE]
    inp, cal, source, reid, hops, expected = display.replay_inputs(evidence, pins)
    tracker = trace_tracker(cal)
    options = dict(N.PARAMS, tau_show=TAU)
    results = {}
    for case, meta in sorted(inp["cases"].items()):
        b1, source_rows = inp["b1"][case], inp["ticks"][case]
        handler = tracker(
            case,
            meta["cameras"],
            inp["graph"],
            N.first_acquire(b1),
            cal.A.reference_of(b1),
            source,
            {"lr_field": "lr"},
            options,
            reid=reid,
            hops=hops,
        )
        rows, beliefs, trace = [], [], []
        last = source_rows[-1]["tick"]
        for item in source_rows:
            tick = item["tick"]
            handler.query_probs = None
            n_query, n_accept = len(handler.log["queries"]), len(handler.log["accepted"])
            row, belief = handler.step3(tick, item["cands"], item["dets"], last)
            trace.append(
                {
                    **handler.association,
                    "queries": handler.log["queries"][n_query:],
                    "accepted_now": handler.log["accepted"][n_accept:],
                }
            )
            rows.append(row)
            beliefs.append(belief)
        bad = N.check_format(rows, b1, source_rows, meta["cameras"], beliefs, options)
        if bad:
            raise ValueError(f"{case}: invalid archived output: {bad[:5]}")
        handler.log["effective"] = handler.effective()
        if (
            coverage.ablation.sha(beliefs) != reference[case]["belief_sha256"]
            or coverage.ablation.sha(handler.log) != reference[case]["evidence_log_sha256"]
        ):
            raise ValueError(f"{case}: #969 belief or question history differs")
        results[case] = {"rows": rows, "trace": trace, "log": handler.log}
    coverage.checked_rows(
        {case: result["rows"] for case, result in results.items()},
        expected["traces"][BASE]["rows_sha256"],
        BASE,
    )
    bad = N3.check_causal(results) + cal.N3L.check_a14(results, stack=False)
    if bad:
        raise ValueError(f"Causality or LR replacement differs: {bad[:5]}")
    replay = N.dump_bytes({"schema": SCHEMA, "gt_read": False, "cases": results}) + b"\n"
    if N.sha_bytes(replay) != INFERENCE_SHA:
        raise ValueError("The full inference trace diverges from the frozen #989 receipt")
    with out.open("xb") as handle:
        handle.write(replay)
    print(f"{len(results)} segments reproduced #951 rows and #969 beliefs and evidence", flush=True)


def candidate_outcome(frame, previous, visible_cameras, group):
    """Classify each candidate's original camera-policy output, after inference is frozen."""
    key = coverage.camera_pick(previous, group, frame.boxes)
    if key in frame.hits:
        return key, "CORRECT"
    return key, "WRONG_PERSON" if key[0] in visible_cameras else "WRONG_CAMERA"


@dataclass(frozen=True)
class Decision:
    """First failing stage and simultaneous blockers at the emitted tick."""

    primary: str
    max_probability: float | None
    top_class: str | None
    policy_correct: int
    policy_correct_at_threshold: int
    without_current_dt: str


def explain_decision(klass, candidates, selected, acquired):
    # These candidates are already scored offline; the live choice comes from the emitter.
    probs = [candidate["p"] for candidate in candidates]
    winner = top(probs) if probs and probs[0] is not None else None
    peak = probs[winner] if winner is not None else None
    if acquired:
        primary = "SEED_OBSERVATION"
    elif peak is None:
        primary = "NO_TARGET_ASSIGNMENT"
    elif selected is None:
        if peak >= TAU:
            raise ValueError("Unexplained abstention at or above the display threshold")
        primary = "DISPLAY_THRESHOLD"
    else:
        if selected != winner or peak < TAU:
            raise ValueError("Emitted observation violates argmax or display threshold")
        picked = candidates[selected]
        primary = "MEMBER_SELECTION" if picked["has_correct_member"] else "OBSERVATION_RANKING"
    if selected is not None and candidates[selected]["scorer_class"] != klass:
        raise ValueError(f"Selected member does not match the scored class {klass}")

    correct = [entry["p"] for entry in candidates if entry["scorer_class"] == "CORRECT"]
    shadow = [candidate["p_without_current_dt"] for candidate in candidates]
    alt = top(shadow) if winner is not None else None
    shadow_class = (
        klass if alt is None else candidates[alt]["scorer_class"] if shadow[alt] >= TAU else "LOST"
    )
    return Decision(
        primary,
        peak,
        candidates[winner]["scorer_class"] if winner is not None else None,
        len(correct),
        sum(prob is not None and prob >= TAU for prob in correct),
        shadow_class,
    )


def question_gate(trace, candidates):
    """Observe the existing pre-question gate and actual lookup records."""
    pre = trace["query_probs"]
    if pre is None:
        return "NO_QUERY_EVALUATION"
    correct = [j for j, entry in enumerate(candidates) if entry["has_correct_member"]]
    if not any(pre[j] >= N3.N3_PARAMS["min_p"] for j in correct):
        return "CORRECT_OBSERVATION_BELOW_QUERY_THRESHOLD"
    correct_keys = {tuple(candidates[j]["members"]) for j in correct}
    statuses = sorted(
        {query["status"] for query in trace["queries"] if tuple(query["members"]) in correct_keys}
    )
    return "+".join(statuses) if statuses else "CORRECT_OBSERVATION_OUTSIDE_QUERY_TOP_K"


def brief_example(tick):
    chosen = tick["selected"]
    winner = tick["candidates"][chosen] if chosen is not None else None
    alternative = max(
        (c for c in tick["candidates"] if c["has_correct_member"]),
        key=lambda c: c["p"],
    )
    fields = ("members", "p", "picked_member", "correct_members", "dt_weight", "scorer_class")
    return {
        "case": tick["case"],
        "tick": tick["tick"],
        "previous_camera": tick["previous_camera"],
        "scorer_class": tick["scorer_class"],
        "decision": tick["decision"],
        "selected": {key: winner[key] for key in fields} if winner else None,
        "highest_correct_member_candidate": {key: alternative[key] for key in fields},
    }


def summarize(replay, scorer, score_inputs, frames, baseline):
    import tracker_stage0 as stage

    details = []
    by_class = defaultdict(Counter)
    representative = {}
    counts = Counter()
    tracker_counts = Counter()
    seed_outside_radius = []
    for case, result in sorted(replay["cases"].items()):
        shots = result["rows"]
        scored = scorer.ticks_from_live(
            score_inputs["gt"][case]["ticks"],
            shots,
            stage.TARGET,
            tick_us=stage.TICK_US,
            size=stage.SIZE,
        )
        for frame, row, tick, trace in zip(
            frames[case][0], shots, scored, result["trace"], strict=True
        ):
            when = frame.tick
            if row["tick"] != when or trace["tick"] != when or tick.t_us // stage.TICK_US != when:
                raise ValueError(f"{case}/{when}: tick mismatch")
            klass = scorer.classify(tick)
            historical = baseline[case, when]
            if historical["scorer_class"] != klass:
                raise ValueError(f"{case}/{when}: original class differs")
            tracker_counts[klass] += 1
            if trace["acquired"] and trace["seed_distance_m"] is not None:
                if trace["seed_distance_m"] > N.ACQUIRE_RADIUS_M:
                    seed_outside_radius.append({"case": case, "tick": when, **trace})
            if historical["funnel_bucket"] not in FAILURES:
                continue
            candidates, previous = trace["candidates"], trace["previous_camera"]
            if len(candidates) != len(frame.members):
                raise ValueError(f"{case}/{when}: incompatible observations")
            joined = []
            for candidate, group in zip(candidates, frame.members, strict=True):
                if candidate["members"] != sorted(f"{camera}:D{det}" for camera, det in group):
                    raise ValueError(f"{case}/{when}: members differ")
                pick, score = candidate_outcome(frame, previous, tick.visible, group)
                joined.append(
                    {
                        **candidate,
                        "scorer_class": score,
                        "picked_member": [*pick],
                        "has_correct_member": any(k in frame.hits for k in group),
                        "correct_members": [list(k) for k in group if k in frame.hits],
                    }
                )
            expected_choices = int(historical["matching_choices_with_recorded_previous_camera"])
            if sum(item["scorer_class"] == "CORRECT" for item in joined) != expected_choices:
                raise ValueError(f"{case}/{when}: #965 candidate options differ")
            selected = trace["selected"]
            decision = explain_decision(klass, joined, selected, trace["acquired"])
            if selected is not None:
                member = tuple(joined[selected]["picked_member"])
                if member[0] != tick.shown_camera or frame.boxes[member] != tuple(
                    row["tracking"]["box"]
                ):
                    raise ValueError(f"{case}/{when}: selected member differs from emitted box")
            gate = decision.primary
            question = question_gate(trace, joined)
            status = by_class[klass]
            status[f"primary:{gate}"] += 1
            status[f"{gate}:policy_correct_available:{bool(decision.policy_correct)}"] += 1
            status[
                f"{gate}:policy_correct_at_threshold:{bool(decision.policy_correct_at_threshold)}"
            ] += 1
            status[f"without_current_dt:{decision.without_current_dt}"] += 1
            status[f"question:{question}"] += 1
            status[f"accepted_now:{bool(trace['accepted_now'])}"] += 1
            status[f"state:{row['tracking']['state']}"] += 1
            if gate == "DISPLAY_THRESHOLD":
                status["peak:<.10" if decision.max_probability < 0.10 else "peak:[.10,.20)"] += 1
                status[f"top_scores:{decision.top_class}"] += 1
            if selected is not None:
                picked = joined[selected]["picked_member"][0]
                camera_rule = "previous_member" if picked == previous else "tallest_member"
                status[f"{gate}:camera_rule:{camera_rule}"] += 1
            item = {
                **trace,
                "candidates": joined,
                "case": case,
                "scorer_class": klass,
                "decision": asdict(decision),
                "question_gate": question,
                "active_camera": row["tracking"]["active_cam"],
                "events": row["events"],
                "tracker_state": row["tracking"]["state"],
            }
            details.append(item)
            counts[klass] += 1
            if (case, when) in EXAMPLES:
                representative[f"{case}:{when}"] = brief_example(item)
    if counts != FAILURES:
        raise ValueError(f"Unexpected #965 candidate-supported denominator: {counts}")
    return {
        "counts": dict(counts),
        "all_tick_classes": dict(tracker_counts),
        "groups": dict(by_class),
        "seed_anchors_beyond_acquire_radius": seed_outside_radius,
        "family_count": len({meta["family"] for meta in score_inputs["cases"].values()}),
        "examples": representative,
    }, details


def read_receipted_replay(path):
    # Rows alone cannot attest to probabilities, queries and any offline shadow values.
    raw = coverage.ablation.pinned_bytes(path, INFERENCE_SHA)
    replay = json.loads(raw)
    if replay["schema"] != SCHEMA or replay["gt_read"] is not False:
        raise ValueError("Expected an inference-only replay")
    return replay


def pair_without_dt(baseline, without_dt):
    if baseline.keys() != without_dt.keys():
        raise ValueError("#965 DT arms have different case/tick coverage")
    counts = {}
    for bucket, expected in FAILURES.items():
        keys = [key for key, row in baseline.items() if row["funnel_bucket"] == bucket]
        if len(keys) != expected:
            raise ValueError(f"Unexpected #965 {bucket} denominator: {len(keys)} != {expected}")
        counts[bucket] = {
            "correct": sum(without_dt[key]["scorer_class"] == "CORRECT" for key in keys),
            "total": len(keys),
        }
    return counts


def score(evidence, replay_path, ticks, output, details):
    replay = read_receipted_replay(replay_path)
    historical = coverage.ablation.pinned_bytes(
        evidence / coverage.OPENAI_SOURCE / "summary.json",
        coverage.OPENAI_SCORE_SHA,
    )
    expected = json.loads(historical)["traces"][BASE]["rows_sha256"]
    coverage.checked_rows(
        {case: result["rows"] for case, result in replay["cases"].items()},
        expected,
        BASE,
    )
    audited, ticks_sha = display.read_coverage_ticks(ticks, display.TARGET_ARM, NO_DT_ARM)
    baseline = audited[display.TARGET_ARM]
    paired = pair_without_dt(baseline, audited[NO_DT_ARM])
    inp = N.load(N.Pack(evidence / "e8-pack-20261128/pack"))
    scorer, score_inputs, sources = coverage.load_scoring(evidence)
    result, per_tick = summarize(
        replay,
        scorer,
        score_inputs,
        coverage.collect_frames(scorer, inp, score_inputs),
        baseline,
    )
    with details.open("xb") as handle:
        for row in per_tick:
            handle.write(N.dump_bytes(row) + b"\n")
    summary = {
        "schema": SCHEMA,
        "inference_sha256": INFERENCE_SHA,
        "frozen_display_replay_sha256": display.REPLAY_SHA,
        "original_openai_score_sha256": coverage.OPENAI_SCORE_SHA,
        "coverage_summary_sha256": display.COVERAGE_SHA,
        "coverage_ticks_sha256": ticks_sha,
        "scoring_sources": sources,
        "ticks_sha256": N.sha_bytes(details.read_bytes()),
        "without_dt_arm_pairing": {
            "baseline_arm": display.TARGET_ARM,
            "comparison_arm": NO_DT_ARM,
            "by_baseline_funnel_bucket": paired,
            "source_ticks_sha256": ticks_sha,
        },
        **result,
    }
    with output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(f"{len(per_tick)} candidate-supported errors classified", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    infer_parser = subparsers.add_parser("infer")
    score_parser = subparsers.add_parser("score")
    for subparser in (infer_parser, score_parser):
        subparser.add_argument("--evidence", type=Path, required=True)
        subparser.add_argument("--replay", type=Path, required=True)
    infer_parser.add_argument("--pins", type=Path, required=True)
    score_parser.add_argument("--baseline-ticks", type=Path, required=True)
    score_parser.add_argument("--out", type=Path, required=True)
    score_parser.add_argument("--details", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "infer":
        infer(args.evidence, args.pins, args.replay)
    else:
        score(args.evidence, args.replay, args.baseline_ticks, args.out, args.details)


if __name__ == "__main__":
    main()
