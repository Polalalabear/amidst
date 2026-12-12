"""Scoring-only coverage and display-bound audit for #965."""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import tracker_agent_dt_ablation as ablation
import tracker_n1 as n1
import tracker_n3 as n3
import tracker_n3_reid as n3l

ROOT = Path(__file__).resolve().parents[2]
N3L_SOURCE = "tracker-n3-reid-20261201/arms/N3-L"
OPENAI_SOURCE = "openai-full-950"
OPENAI_SCORE_SHA = "1747c909e31f258c13b587f50b3afd82dc51eca0cb509244e7bb37af2426f0a6"
PINS = {
    "openai_full_950.py": "9248e7290cf5f7d3e905c69627268f290135ed0ec50d3093b5f487e03e3eef6e",
    "dt-summary.json": "7df33b10fa43ed1792abb218005d1cc9437dff2272756c73c71247782994bc38",
    "post-acq-slice.json": "27af37e6b1e598e12ecb354f9e455ada20ded91919301f877ce84f1f3fb6bf96",
}
SEED_BUCKETS = ("NO_SEED", "BEFORE_SEED")
CORRECT_BUCKETS = ("CORRECT_BOX", "CORRECT_POSITION")
BLOCKED_BUCKETS = ("NO_CORRECT_FROZEN_DETECTION", "NO_CORRECT_OBSERVATION_MEMBER")
RECOVERABLE_CLASSES = ("WRONG_CAMERA", "WRONG_PERSON", "LOST", "MISLOCALIZED")
VISIBLE_BUCKETS = SEED_BUCKETS + BLOCKED_BUCKETS + RECOVERABLE_CLASSES + CORRECT_BUCKETS
BLIND_CLASSES = ("FALSE_LOCK", "BLIND_OK", "BLIND_HOLD")

DetKey = tuple[str, int]


@dataclass
class Frame:
    tick: int
    visible: bool
    boxes: dict[DetKey, tuple]
    hits: frozenset[DetKey]
    members: tuple[tuple[DetKey, ...], ...]
    seed_member_indices: tuple[int, ...]

    @property
    def obs_hits(self):
        return self.hits.intersection(key for group in self.members for key in group)


def camera_pick(previous, members, boxes):
    """Mirror the frozen N1 display policy, including lexicographic camera ties."""
    if any(key[0] == previous for key in members):
        return next(key for key in members if key[0] == previous)
    return min(members, key=lambda key: (-(boxes[key][3] - boxes[key][1]), key[0]))


def best_seed_observation(observations, seed_xy):
    """Use the same nearest-observation radius and index tiebreak as N3.step3."""
    nearest = min(
        ((math.dist(item["xy"], seed_xy), i) for i, item in enumerate(observations)), default=None
    )
    return (nearest[1],) if nearest and nearest[0] <= n1.ACQUIRE_RADIUS_M else ()


def frame_for(scorer, gt, row, size, seed):
    boxes = {
        (cam, i): tuple(d["bbox"])
        for cam, dets in row["dets"].items()
        for i, d in enumerate(dets, 1)
    }
    visible = set(gt["gt_visible"] or []) if gt["present"] else set()
    gt_boxes = gt.get("gt_boxes") or {}
    if visible - gt_boxes.keys() or any(
        not scorer.clip_box(gt_boxes[cam], size) for cam in visible
    ):
        raise ValueError(f"Visible target without scoreable box at tick {row['tick']}")
    hits = frozenset(
        key
        for key, box in boxes.items()
        if key[0] in visible and scorer.judge_box(box, gt_boxes[key[0]], size)["primary"]
    )
    observations = n1.merge_observations(row["cands"])
    members = tuple(
        tuple((m["camera_id"], int(m["detection_id"][1:])) for m in obs["members"])
        for obs in observations
    )
    if any(key not in boxes for group in members for key in group):
        raise ValueError(f"Observation member missing from detections at tick {row['tick']}")
    at_seed = (
        best_seed_observation(observations, seed[1]) if seed and row["tick"] == seed[0] else ()
    )
    return Frame(row["tick"], bool(visible), boxes, hits, members, at_seed)


def actions(frame, previous, seed_tick):
    if seed_tick is None or frame.tick < seed_tick:
        return ()
    indices = frame.seed_member_indices if frame.tick == seed_tick else range(len(frame.members))
    return tuple(camera_pick(previous, frame.members[i], frame.boxes) for i in indices)


def sticky_bound(frames, seed_tick):
    """Maximize the score over all observation choices with the N3 camera transition.

    This scoring-only dynamic program relaxes association and display-threshold
    rules. An abstention preserves the previous active camera. On acquisition the
    nearest observed candidate is forced, when present, by the frozen N3 code.
    """
    best = {None: 0}
    for frame in frames:
        forced = frame.tick == seed_tick and bool(frame.seed_member_indices)
        update = {} if forced else dict(best)
        for prev, correct in best.items():
            picks = actions(frame, prev, seed_tick)
            for key in picks:
                cam = key[0]
                update[cam] = max(update.get(cam, -1), correct + (key in frame.hits))
        best = update
    return max(best.values())


def checked_rows(rows, expected, name):
    if rows.keys() != expected.keys():
        raise ValueError(f"{name}: wrong case coverage")
    for case, case_rows in rows.items():
        if ablation.sha(case_rows) != expected[case]:
            raise ValueError(f"{name}: frozen row digest mismatch in {case}")
    return rows


def load_frozen_n3l(evidence, cases):
    path = ablation.DATA / "n3-l/arms_report.json"
    report = json.loads(ablation.pinned_bytes(path, ablation.N3L_REPORT_SHA))["arms"]["N3-L"][
        "cases"
    ]
    if cases.keys() != report.keys():
        raise ValueError("N3-L: wrong case coverage")
    return {
        case: json.loads(
            ablation.pinned_bytes(
                evidence / N3L_SOURCE / f"{case}.rows.json", report[case]["sha256"]
            )
        )["rows"]
        for case in cases
    }


def load_dynamic_dt(evidence, pins):
    pilot = ablation.load_pilot(pins / "tracker_dt_softprior_pilot.py")
    expected = json.loads(ablation.pinned_bytes(pins / "dt-summary.json", PINS["dt-summary.json"]))[
        "tracking_arms"
    ]
    inp = n1.load(n1.Pack(evidence / "e8-pack-20261128/pack"))
    cache = n3.CacheSource(evidence / "tracker-n5-cloud-20261201/r1")
    reid = n3l.ReidScores(evidence / "tracker-n6-20261130/scores.json")
    graph = json.loads(ablation.pinned_bytes(ablation.GRAPH, ablation.GRAPH_SHA))
    hops = pilot.camera_hops(graph)
    selected = {
        "N3-L-tau0.2": ("N3-L", 0.2, None),
        "N3-L+DT_softprior": ("N3-L", 0.5, hops),
        "N3-L+DT_softprior-tau0.2": ("N3-L", 0.2, hops),
    }
    results = {}
    for arm, (base, tau, prior) in selected.items():
        rows = pilot.replay_tracking(inp, base, tau, cache, reid, prior)
        results[f"929/{arm}"] = checked_rows(rows, expected[arm]["case_rows_sha256"], arm)
        print(f"Verified #929 {arm}: {len(rows)} cases", flush=True)
    return results


def load_openai_modules(pins):
    path = pins / "openai_full_950.py"
    ablation.pinned_bytes(path, PINS[path.name])
    spec = importlib.util.spec_from_file_location("audit_openai_full_950", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = ROOT
    proposal, calibrated = (module.pinned(pins, name) for name in module.PINS)
    return module, proposal, calibrated


def load_low_latency_openai(evidence, pins):
    module, proposal, calibrated = load_openai_modules(pins)
    out = evidence / OPENAI_SOURCE
    expected = json.loads(ablation.pinned_bytes(out / "summary.json", OPENAI_SCORE_SHA))
    ablation.pinned_bytes(out / "answers.jsonl", expected["answers_sha256"])
    rows, _, _ = module.replay(proposal, calibrated, evidence, out)
    if rows.keys() != expected["traces"].keys():
        raise ValueError("#951 arm coverage differs")
    return {
        f"951/{arm}": checked_rows(data, expected["traces"][arm]["rows_sha256"], arm)
        for arm, data in rows.items()
    }


def load_reference_inputs(evidence):
    inp = n1.load(n1.Pack(evidence / "e8-pack-20261128/pack"))
    return inp, {"B1": inp["b1"], "N3-L": load_frozen_n3l(evidence, inp["cases"])}


def load_scoring(evidence):
    import tracker_stage0 as stage

    pack = stage.PinnedPack(evidence / "e8-pack-20261128/pack", stage.PACK_MANIFEST_SHA)
    index = json.loads(
        ablation.pinned_bytes(evidence / "e8-pack-20261128/mac_index.json", stage.MAC_INDEX_SHA)
    )
    f4 = json.loads(
        ablation.pinned_bytes(evidence / "f4-658-20261122/report.json", stage.F4_REPORT_SHA)
    )
    scored = stage.load_inputs(
        pack, index, [evidence / "e3-gt-rebuilt-20261130", evidence / "e6-formal-20261127"]
    )
    stage.check_tick_coverage(scored)
    if stage.check_gt_set(scored) != "rebuilt":
        raise ValueError("Expected rebuilt E3 scoring sidecars")
    scorer = stage.load_scorer()
    regimes = stage.regimes(scored)
    b1 = stage.score_group(scorer, scored, scored["b1"], regimes)
    compared, bad = stage.f4_case_differences(b1["per_case"], f4)
    if (
        compared != 16
        or bad
        or any(b1["totals"][key] != result for key, result in stage.E8_B1.items())
    ):
        raise ValueError("Frozen F4 or E8 Baseline scores differ")
    sources = {
        "pack_manifest_sha256": stage.PACK_MANIFEST_SHA,
        "mac_index_sha256": stage.MAC_INDEX_SHA,
        "f4_report_sha256": stage.F4_REPORT_SHA,
        "scorer_sha256": stage.F4.SCORER_SHA,
        "gt_sha256_by_case": scored["gt_sha256"],
        "gt_list_sha256": scored["gt_list_sha256"],
    }
    return scorer, scored, sources


def collect_frames(scorer, inp, score_inputs):
    import tracker_stage0 as stage

    if (
        inp["cases"] != score_inputs["cases"]
        or inp["ticks"] != score_inputs["ticks"]
        or inp["b1"] != score_inputs["b1"]
    ):
        raise ValueError("Scoring fixtures differ from the frozen inputs")
    results = {}
    for cid, rows in inp["ticks"].items():
        seed = n1.first_acquire(inp["b1"][cid])
        target = {
            row["tick"]: a
            for row in score_inputs["gt"][cid]["ticks"]
            for a in row["actors"]
            if a["id"] == stage.TARGET
        }
        frames = [frame_for(scorer, target[row["tick"]], row, stage.SIZE, seed) for row in rows]
        results[cid] = (frames, seed[0] if seed else None)
    return results


def split(phase, klass, position, raw_hit, obs_hit):
    """Every visible tick belongs to a single bucket, in this order."""
    if phase in SEED_BUCKETS:
        if klass != "LOST":
            raise ValueError(f"{phase} must have no displayed target, got {klass}")
        return phase
    if klass == "CORRECT":
        return "CORRECT_POSITION" if position else "CORRECT_BOX"
    if not raw_hit:
        return "NO_CORRECT_FROZEN_DETECTION"
    if not obs_hit:
        return "NO_CORRECT_OBSERVATION_MEMBER"
    if klass not in RECOVERABLE_CLASSES:
        raise ValueError(f"Unexpected visible class {klass}")
    return klass


def summarize(counts):
    def total(keys):
        return sum(counts[key] for key in keys)

    correct = total(CORRECT_BUCKETS)
    visible = total(VISIBLE_BUCKETS)
    post = visible - total(SEED_BUCKETS)
    possible = correct + total(RECOVERABLE_CLASSES)
    if total(f"class_{k}" for k in ("CORRECT", *RECOVERABLE_CLASSES)) != visible:
        raise ValueError("Visible funnel does not conserve scorer ticks")
    if possible != counts["post_seed_box_bound"] + counts["position_only_gain"]:
        raise ValueError("Coverage bound does not match the visible funnel")
    for key in ("sticky_correct_bound", "post_seed_box_bound"):
        if key in counts and counts[key] < counts["CORRECT_BOX"]:
            raise ValueError(f"{key} smaller than actual box successes")

    def pct(n, d):
        return round(100 * n / d, 6) if d else None

    return {
        "visible_ticks": visible,
        "blind_ticks": total(BLIND_CLASSES),
        "all_ticks_by_seed_phase": {k: counts[f"phase_{k}"] for k in (*SEED_BUCKETS, "POST_SEED")},
        "visible_funnel": {k: counts[k] for k in VISIBLE_BUCKETS},
        "blind_outcomes": {k: counts[k] for k in BLIND_CLASSES},
        "visible_scorer_classes": {
            k: counts[f"class_{k}"] for k in ("CORRECT", *RECOVERABLE_CLASSES)
        },
        "seed_buckets_with_candidate": {
            f"{k.lower()}_{t}": counts[f"{k}_{t}"]
            for k in SEED_BUCKETS
            for t in ("raw", "observation_member")
        },
        "raw_box_hit_ticks_full": counts["raw_box_hit"],
        "post_seed_box_bound_ticks": counts["post_seed_box_bound"],
        "post_seed_sticky_bound_ticks": counts.get("sticky_correct_bound"),
        "post_seed_candidate_possible_ticks": possible,
        "follow_pct": pct(correct, visible),
        "post_seed_follow_pct": pct(correct, post),
        "conditional_display_bound_pct": pct(possible, visible),
        "sticky_camera_display_bound_pct": pct(counts["sticky_correct_bound"], visible)
        if "sticky_correct_bound" in counts
        else None,
        "candidate_supported_error_pct_of_visible": pct(total(RECOVERABLE_CLASSES), visible),
        "display_correct_position_without_box_candidate_ticks": counts["position_only_gain"],
        "member_supported_errors_by_camera_constraint": {
            k: {
                "also_available_with_frozen_prev_camera": counts[f"sticky_pass_{k}"],
                "blocked_with_frozen_prev_camera_or_forced_seed": counts[f"sticky_block_{k}"],
            }
            for k in RECOVERABLE_CLASSES
        }
        if "sticky_correct_bound" in counts
        else None,
    }


def analyze_case(scorer, gt, cid, arm, rows, frames, seed_tick, writer):
    import tracker_stage0 as stage

    baseline = arm == "B1"
    scored = scorer.ticks_from_live(
        gt["ticks"], rows, stage.TARGET, tick_us=stage.TICK_US, size=stage.SIZE
    )
    row_ticks = [row["tick"] for row in rows]
    if row_ticks != [f.tick for f in frames] or row_ticks != [
        t.t_us // stage.TICK_US for t in scored
    ]:
        raise ValueError(f"Tick alignment differs {cid}, {arm}")
    if (n1.first_acquire(rows) or [None])[0] != seed_tick:
        raise ValueError(f"Acquisition differs from Baseline {cid}, {arm}")
    counts = Counter()
    prev = None
    for frame, row, scored_tick in zip(frames, rows, scored, strict=True):
        klass = scorer.classify(scored_tick)
        phase = (
            "NO_SEED"
            if seed_tick is None
            else ("BEFORE_SEED" if frame.tick < seed_tick else "POST_SEED")
        )
        position = scored_tick.pos_hit is not None
        active = scored_tick.shown_camera
        obs_hits = frame.obs_hits
        picks = () if baseline else actions(frame, prev, seed_tick)
        sticky_hit = sum(key in frame.hits for key in picks)
        if active and not position:
            display_box = scored_tick.boxes[0]
            allowed = frame.boxes if baseline else picks
            if not any(key[0] == active and frame.boxes[key] == display_box for key in allowed):
                raise ValueError(
                    f"Displayed box has no source under frozen policy {cid}, {arm}, {frame.tick}"
                )
        if not baseline:
            if position or (active is None and row["tracking"]["active_cam"] != prev):
                raise ValueError(f"Structural camera constraint differs {cid}, {arm}, {frame.tick}")
            if frame.tick == seed_tick and bool(active) != bool(picks):
                raise ValueError(f"Acquisition display differs {cid}, {arm}, {frame.tick}")
        prev = row["tracking"]["active_cam"]
        bucket = klass
        counts[f"phase_{phase}"] += 1
        if frame.visible:
            if klass not in scorer.VISIBLE_CLASSES:
                raise ValueError(f"Scored visible tick has unexpected {klass}")
            count_possible_box = len(frame.hits if baseline else obs_hits)
            counts[f"class_{klass}"] += 1
            counts["raw_box_hit"] += bool(frame.hits)
            bucket = split(phase, klass, position, bool(frame.hits), count_possible_box > 0)
            if phase == "POST_SEED":
                counts["post_seed_box_bound"] += bool(count_possible_box)
                if klass == "CORRECT" and position:
                    counts["position_only_gain"] += not count_possible_box
                if bucket in RECOVERABLE_CLASSES and not baseline:
                    label = "sticky_pass" if sticky_hit else "sticky_block"
                    counts[f"{label}_{bucket}"] += 1
            else:
                counts[f"{phase}_raw"] += bool(frame.hits)
                counts[f"{phase}_observation_member"] += bool(obs_hits)
        elif klass not in BLIND_CLASSES:
            raise ValueError(f"Scored blind tick has unexpected {klass}")
        counts[bucket] += 1
        writer.writerow(
            (
                arm,
                cid,
                frame.tick,
                phase,
                int(frame.visible),
                klass,
                bucket,
                len(frame.hits),
                len(obs_hits),
                "" if baseline else sticky_hit,
                active or "",
                int(position),
                "" if seed_tick is None else seed_tick,
            )
        )
    return counts


def audit(scorer, scored, frames, arms, writer):
    writer.writerow(
        (
            "arm",
            "case_id",
            "tick",
            "seed_phase",
            "gt_visible",
            "scorer_class",
            "funnel_bucket",
            "matching_frozen_boxes",
            "matching_observation_members",
            "matching_choices_with_recorded_previous_camera",
            "shown_camera",
            "positional_display",
            "seed_tick",
        )
    )
    output = {}
    sticky_bounds = {cid: sticky_bound(items, seed) for cid, (items, seed) in frames.items()}
    for arm, rows_by_case in arms.items():
        if rows_by_case.keys() != frames.keys():
            raise ValueError(f"Wrong case coverage: {arm}")
        cases = {}
        total = Counter()
        for cid, (case_frames, seed) in frames.items():
            rows = rows_by_case[cid]
            counts = analyze_case(
                scorer, scored["gt"][cid], cid, arm, rows, case_frames, seed, writer
            )
            if arm != "B1":
                counts["sticky_correct_bound"] = sticky_bounds[cid]
            total.update(counts)
            cases[cid] = {
                "seed_tick": seed,
                "all_ticks": len(case_frames),
                "family": scored["cases"][cid]["family"],
                "rows_sha256": ablation.sha(rows),
                **summarize(counts),
            }
        result = summarize(total)
        if (result["visible_ticks"], result["blind_ticks"], len(cases)) != (5450, 1608, 28):
            raise ValueError(f"Unexpected scoring denominator in {arm}")
        output[arm] = {**result, "cases": cases}
    return output


def verify_post_acq(arms, pins):
    check = json.loads(
        ablation.pinned_bytes(pins / "post-acq-slice.json", PINS["post-acq-slice.json"])
    )
    for arm in ("B1", "N3-L"):
        result = arms[arm]
        expected = check["arms"][arm]
        for field, name in (("follow_pct", "full_28"), ("post_seed_follow_pct", "post_acq_26")):
            if round(result[field] / 100, 6) != expected[name]["follow_rate"]:
                raise ValueError(f"{arm} {name} differs from #920")
        classes = result["visible_scorer_classes"]
        funnel = result["visible_funnel"]
        lost = classes["LOST"]
        before = sum(funnel[k] for k in SEED_BUCKETS)
        if (
            before != check["pre_acq_visible_ticks"]
            or round((lost - before) * 0.2, 1) != expected["post_acq_26"]["lost_s"]
        ):
            raise ValueError(f"{arm} #920 lost does not reconstruct")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ticks", type=Path, required=True)
    args = parser.parse_args()

    inp, rows = load_reference_inputs(args.evidence)
    with ProcessPoolExecutor(max_workers=2) as pool:
        external = [
            pool.submit(loader, args.evidence, args.pins)
            for loader in (load_dynamic_dt, load_low_latency_openai)
        ]
        for result in external:
            rows.update(result.result())

    # Labels are first opened here, after all rows have been frozen and verified.
    scorer, scoring, sources = load_scoring(args.evidence)
    frames = collect_frames(scorer, inp, scoring)
    with args.ticks.open("x", newline="", encoding="utf-8") as handle:
        arms = audit(scorer, scoring, frames, rows, csv.writer(handle, lineterminator="\n"))
    verify_post_acq(arms, args.pins)
    ticks_sha = n1.sha_bytes(args.ticks.read_bytes())
    report = {
        "schema": "amidst.tracker-coverage-ceiling.v1",
        "tick_us": 200_000,
        "segments": len(inp["cases"]),
        "families": len({m["family"] for m in inp["cases"].values()}),
        "identity": "UNCONFIRMED",
        "physical_walkability": "UNKNOWN",
        "new_model_calls": 0,
        "new_api_usd": 0,
        "funnel_order": VISIBLE_BUCKETS,
        "scoring_sources": sources,
        "tick_audit_sha256": ticks_sha,
        "upstream_pins": {
            **PINS,
            "openai_full_950_score_sha256": OPENAI_SCORE_SHA,
            "tracker_dt_softprior_pilot.py": ablation.DT_SCRIPT_SHA,
            "frozen_n3l_report_sha256": ablation.N3L_REPORT_SHA,
        },
        "arms": arms,
    }
    with args.out.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
