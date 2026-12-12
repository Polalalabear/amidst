"""T3 (#947): score frozen Vega outputs and audit which DT decisions moved."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from dataclasses import asdict, replace
from itertools import groupby
from pathlib import Path
from types import ModuleType

import tracker_n1 as n1
import tracker_n3 as n3
import tracker_n3_reid as n3l
import tracker_n6_appearance as appearance

ROOT = Path(__file__).resolve().parents[2]
VEGA = "629533e14ea02f96d82ddfad4094d6a725020808"
OPENAI = "3c7c5d19bdb1851d87f58bbabb615a1c03c51224"
VEGA_REPORT = "report/tracker/data/calibrated-open-vlm-vega-u"
OPENAI_REPORT = "report/tracker/data/dt-softprior-pilot"
VEGA_SCRIPT = "scripts/evaluation/tracker_calibrated_open_vlm.py"
OPENAI_SCRIPT = "scripts/evaluation/tracker_dt_softprior_pilot.py"
VEGA_SUMMARY = f"{VEGA_REPORT}/summary.json"
OPENAI_SUMMARY = f"{OPENAI_REPORT}/summary.json"
VEGA_ANSWERS = f"{VEGA_REPORT}/vega_full_answers.jsonl"
VEGA_SUMMARY_SHA = "30b196f05cf27186a16e664462742915f2401d1f3f309fd1e666d0131bc48aed"
OPENAI_SUMMARY_SHA = "7df33b10fa43ed1792abb218005d1cc9437dff2272756c73c71247782994bc38"
ARMS = {
    "raw": "raw-tau0.2",
    "calibrated": "calibrated-tau0.2",
    "dt": "calibrated-dt-tau0.2",
}
OPENAI_ARMS = {"openai": "N3-L-tau0.2", "openai_dt": "N3-L+DT_softprior-tau0.2"}
N_DETAILED_CASES = 5


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify(actual, expected, name):
    if actual != expected:
        raise ValueError(f"{name} differs from the frozen receipt")


def pinned_bytes(pins, commit, path, digest):
    source = f"{commit}:{path}"
    try:
        raw = (pins / path).read_bytes()
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Missing frozen input {source} under --pins {pins}") from exc
    verify(sha(raw), digest, source)
    return raw


def load_frozen_sources(pins):
    vega = json.loads(pinned_bytes(pins, VEGA, VEGA_SUMMARY, VEGA_SUMMARY_SHA))
    openai = json.loads(pinned_bytes(pins, OPENAI, OPENAI_SUMMARY, OPENAI_SUMMARY_SHA))
    vega_script = pinned_bytes(pins, VEGA, VEGA_SCRIPT, vega["code_sha256"][VEGA_SCRIPT])
    openai_script = pinned_bytes(pins, OPENAI, OPENAI_SCRIPT, openai["inputs_sha256"][OPENAI_SCRIPT])
    answers = pinned_bytes(pins, VEGA, VEGA_ANSWERS, vega["inputs"]["answers"]["sha256"])
    return vega, openai, vega_script, openai_script, answers


def frozen_module(path, raw):
    name = Path(path).stem
    module = ModuleType(name)
    module.__file__ = str(ROOT / path)
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


class TraceMixin:
    """Observe each belief evaluation, retaining the last evaluation used for display."""

    def __init__(self, *args, transition=None, make_anchor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.transition, self.make_anchor = transition, make_anchor
        self.last_trace = None
        verify(self.lspec["stack"], False, "LR replacement")

    def _belief_step(self, tick, obs):
        anchor = getattr(self, "anchor", None)
        target_i = next((i for i, tr in enumerate(self.tracks) if tr.tid == self.target), None)
        predictions = []
        for track in self.tracks:
            mu, cov, q = n1.predict(track, self.p)
            predictions.append(dict(mu=mu, P=cov, q=q, color=track.color))
        cloud, temp = self.arrived.get(tick, {}), self.temp.get(tick, {})
        keys = [n3.members_key(o) for o in obs]
        evidence = {j: cloud.get(key, temp.get(key, 1.0)) for j, key in enumerate(keys)}
        weights, topology = [], []
        for o in obs:
            if anchor is None:
                weights.append(1.0)
                topology.append(1.0)
            else:
                candidate = self.make_anchor(tick, o)
                dt_s = self.p["dt_s"]
                weights.append(self.transition(self.hops, anchor, candidate, dt_s))
                in_place = replace(candidate, xy=anchor.xy)
                topology.append(self.transition(self.hops, anchor, in_place, dt_s))
        asc, had, acquired = super()._belief_step(tick, obs)
        candidates = []
        if target_i is not None:
            # Same belief before this evaluation, including all arrivals and provisional LRs.
            # DT is removed only from the current association calculation.
            shadow = asc
            if any(w != 1.0 for w in weights):
                shadow = n3.association_lr(
                    predictions, obs, self.p, target_i, evidence, self.spec["alpha"],
                    exclusive=self.exclusive,
                )
            for j, (o, key) in enumerate(zip(obs, keys, strict=True)):
                anchor_age = (tick - anchor.tick) * self.p["dt_s"] if anchor else None
                candidates.append({
                    "members": list(key),
                    "lr": round(evidence[j], 6),
                    "lr_source": "answer" if key in cloud else "reid" if key in temp else "neutral",
                    "weight": round(weights[j], 6),
                    "topology_weight": round(topology[j], 6),
                    "lr_times_weight": round(evidence[j] * weights[j], 6),
                    "p_assign": float(asc["p_assign"][target_i][j]),
                    "p_without_current_dt": float(shadow["p_assign"][target_i][j]),
                    "distance_m": round(math.dist(anchor.xy, o["xy"]), 6) if anchor else None,
                    "elapsed_s": round(anchor_age, 6) if anchor_age is not None else None,
                })
        self.last_trace = {
            "anchor_in": asdict(anchor) if anchor else None,
            "anchor_out": asdict(self.anchor) if getattr(self, "anchor", None) else None,
            "candidate_scores": candidates,
            "acquire": acquired,
        }
        return asc, had, acquired


def replay(inp, source, reid, base_cls, *, lr_field="lr", trace=False, dt_options=None):
    p = dict(n1.PARAMS, tau_show=0.2)
    # The subclass preserves the original route through step3, including rollback.
    trace_cls = type("TracedTracker", (TraceMixin, base_cls), {}) if trace else base_cls
    out = {}
    for cid, meta in sorted(inp["cases"].items()):
        frames, b1 = inp["ticks"][cid], inp["b1"][cid]
        options = dict(dt_options or {})
        if not trace:
            options = {k: v for k, v in options.items() if k not in ("transition", "make_anchor")}
        tr = trace_cls(
            cid, meta["cameras"], inp["graph"], n1.first_acquire(b1),
            appearance.reference_of(b1), source, {"lr_field": lr_field}, p,
            reid=reid, **options,
        )
        rows, beliefs, timeline = [], [], {}
        for frame in frames:
            tick = frame["tick"]
            row, belief = tr.step3(tick, frame["cands"], frame["dets"], frames[-1]["tick"])
            rows.append(row)
            beliefs.append(belief)
            if trace:
                timeline[tick] = tr.last_trace
        errors = n1.check_format(rows, b1, frames, meta["cameras"], beliefs, p)
        if errors:
            raise ValueError(f"Replay format {cid}: {errors[:5]}")
        tr.log["effective"] = tr.effective()
        out[cid] = {"rows": rows, "log": tr.log, "trace": timeline}
    errors = n3.check_causal(out) + n3l.check_a14(out, stack=False)
    if errors:
        raise ValueError(f"Replay causality/LR replacement: {errors[:5]}")
    return out


def row_hashes(result):
    return {case: sha(n1.dump_bytes(entry["rows"])) for case, entry in result.items()}


def rows_of(result):
    return {case: entry["rows"] for case, entry in result.items()}


def replay_reid(vega, evidence):
    reid = n3l.ReidScores(evidence / "tracker-n6-20261130/scores.json")
    verify(reid.sha256, vega.REID_SHA, "re-ID")
    return reid


def vega_replay(vega, frozen, answer_bytes, evidence, inp, reid):
    dt_graph = vega.read_pinned(vega.DT_GRAPH, vega.DT_GRAPH_SHA)
    options = dict(
        hops=vega.camera_hops(json.loads(dt_graph)),
        transition=vega.transition_weight,
        make_anchor=vega.anchor_of,
    )
    pairs_path = evidence / "tracker-n5-cloud-20261201/r1/pairs.json"
    pair_doc = json.loads(vega.read_pinned(pairs_path, vega.PAIRS_SHA))
    verify(pair_doc["gt_read"], False, "pairs GT isolation")
    verify(Counter(pair["set"] for pair in pair_doc["pairs"]), vega.EXPECTED_PAIRS, "pair counts")
    pairs_e = [pair for pair in pair_doc["pairs"] if pair["set"] == "E"]
    pairs_k = [pair for pair in pair_doc["pairs"] if pair["set"] == "K"]
    answers = vega.parse_answers(answer_bytes, "vega-u")
    verify(set(answers), {p["pair_id"] for p in pair_doc["pairs"]}, "Vega answer IDs")
    for pair in pair_doc["pairs"]:
        verify(pair["family"], inp["cases"][pair["case_id"]]["family"], "pair family")
    folds = vega.fit_lofo(pairs_k, answers, frozen["families"])
    verify(folds, frozen["calibration"]["folds"], "Vega K-set calibration")
    lrs = vega.pair_lrs(pairs_e, answers, folds)
    runs = {}
    for arm, frozen_name in ARMS.items():
        print(f"Replaying Vega {frozen_name}", flush=True)
        field = "lr_raw" if arm == "raw" else "lr"
        use_dt = arm == "dt"
        cache = vega.AnswerCache(pairs_e, answers, lrs, "vega-u", "measured", 1.0, field)
        runs[arm] = replay(
            inp, cache, reid, vega.DTTracker if use_dt else n3l.N3LTracker,
            lr_field=field, trace=arm != "raw", dt_options=options if use_dt else None,
        )
        receipt = frozen["replay"][frozen_name]
        verify(row_hashes(runs[arm]), receipt["rows_sha256_by_case"], frozen_name)
        verify(n3.query_counts(runs[arm]), receipt["queries"], f"{frozen_name} queries")
    return runs, Counter(answer.choice for answer in answers.values())


def openai_replay(pilot, frozen, evidence, inp, reid, dt_graph):
    cache_dir = evidence / "tracker-n5-cloud-20261201/r1"
    cache = n3.CacheSource(cache_dir)
    for name, digest in cache.sha256.items():
        verify(digest, frozen["inputs_sha256"][f"local/evidence/tracker-n5-cloud-20261201/r1/{name}"], name)
    options = dict(hops=pilot.camera_hops(dt_graph))
    runs = {}
    for arm, frozen_name in OPENAI_ARMS.items():
        print(f"Replaying OpenAI {frozen_name}", flush=True)
        use_dt = arm == "openai_dt"
        runs[arm] = replay(
            inp, cache, reid, pilot.N3LSoftPrior if use_dt else n3l.N3LTracker,
            dt_options=options if use_dt else None,
        )
        verify(row_hashes(runs[arm]), frozen["tracking_arms"][frozen_name]["case_rows_sha256"], arm)
    return runs


def load_scoring(evidence, vega, wanted):
    import tracker_stage0 as stage

    index_path = evidence / "e8-pack-20261128/mac_index.json"
    pack = stage.PinnedPack(index_path.parent / "pack", stage.PACK_MANIFEST_SHA)
    index = json.loads(vega.read_pinned(index_path, stage.MAC_INDEX_SHA))
    inputs = stage.load_inputs(pack, index, [
        evidence / "e3-gt-rebuilt-20261130",
        evidence / "e6-formal-20261127",
    ])
    verify(stage.check_gt_set(inputs), "rebuilt", "GT provenance")
    verify(inputs["gt_list_sha256"], wanted["gt_list_sha256"], "scoring GT list")
    stage.check_tick_coverage(inputs)
    scorer = stage.load_scorer()
    regime = stage.regimes(inputs)
    b1 = stage.score_group(scorer, inputs, inputs["b1"], regime)
    verify({k: b1["totals"][k] for k in stage.E8_B1}, stage.E8_B1, "Baseline score")
    f4_path = evidence / "f4-658-20261122/report.json"
    f4 = json.loads(vega.read_pinned(f4_path, stage.F4_REPORT_SHA))
    verify(stage.f4_case_differences(b1["per_case"], f4), (16, []), "F4 E3 scores")
    return stage, scorer, inputs, regime, b1["classes"]


def score_runs(evidence, vega, frozen, openai_frozen, runs):
    import tracker_n6_eval as n6e

    stage, scorer, inputs, regime, b1 = load_scoring(evidence, vega, frozen["scoring"]["sources"])
    classes, metrics = {"b1": b1}, {}
    for arm, result in runs.items():
        rows = rows_of(result)
        scored = stage.score_group(scorer, inputs, rows, regime)
        cls = scored["classes"]
        classes[arm] = cls
        counts = n6e.error_counts(scorer, inputs, rows, cls)
        for cid, c in counts["per_case"].items():
            verify(sorted(cls[cid]), [r["tick"] for r in rows[cid]], f"{arm} {cid} scored ticks")
            c["blind"] = sum(tag in scorer.BLIND_CLASSES for tag in cls[cid].values())
            c["unknown"] = sum(tag in scorer.UNKNOWN_CLASSES for tag in cls[cid].values())
        for key in ("blind", "unknown"):
            counts["total"][key] = sum(c[key] for c in counts["per_case"].values())
        metrics[arm] = vega.percentages(counts["total"])
        if arm in ARMS:
            receipt = frozen["scoring"]["arms"][ARMS[arm]]
            verify(counts["per_case"], receipt["per_case_ticks"], f"{arm} case metrics")
            verify(metrics[arm], receipt["metrics"], f"{arm} aggregate metrics")
        else:
            expected = openai_frozen["tracking_arms"][OPENAI_ARMS[arm]]
            verify(counts["total"]["correct"], expected["correct_ticks"], f"{arm} correct ticks")
            verify(counts["total"]["visible"], expected["visible_ticks"], f"{arm} visible ticks")
            tick_s = n1.PARAMS["dt_s"]
            total = counts["total"]
            seconds = {
                "follow_rate": round(total["correct"] / total["visible"], 4),
                "wrong_person_s": round(total["wrong"] * tick_s, 1),
                "wrong_camera_s": scored["totals"]["wrong_camera_s"],
                "blind_fl_s": round(total["false_lock"] * tick_s, 1),
                "wrong_plus_blind_fl_s": round((total["wrong"] + total["false_lock"]) * tick_s, 1),
                "lost_s": round(total["lost"] * tick_s, 1),
            }
            verify(seconds, expected["metrics"], f"{arm} aggregate metrics")
    return classes, metrics, scorer, inputs


def scored_windows(base, dt, tick_s):
    """Consecutive baseline-correct failures, split on the DT outcome."""
    ticks = [tick for tick in sorted(base) if base[tick] == "CORRECT" and dt[tick] != "CORRECT"]
    windows = []
    for _, group in groupby(enumerate(ticks), key=lambda pair: (pair[1] - pair[0], dt[pair[1]])):
        run = [tick for _, tick in group]
        windows.append({
            "first_tick": run[0], "last_tick": run[-1], "dt_class": dt[run[0]],
            "seconds": round(len(run) * tick_s, 3),
        })
    return windows


def top_candidate(candidates, field):
    return max(candidates, key=lambda c: c[field], default=None)


def shows_without_current_dt(trace, tau):
    best = top_candidate(trace["candidate_scores"], "p_without_current_dt")
    return best is not None and best["p_without_current_dt"] >= tau


def candidate_stats(case, ticks, classes, runs, scorer, inputs):
    """Add GT labels to the completed diagnostic traces only at reporting time."""
    import tracker_n6_eval as n6e

    actors = n6e.actors_by_tick(inputs["gt"][case])
    frames = {entry["tick"]: entry for entry in inputs["ticks"][case]}
    result = {}
    tau = 0.2
    for arm in ("calibrated", "dt"):
        doc = runs[arm][case]
        rows = {row["tick"]: row for row in doc["rows"]}
        entries = {}
        for tick in ticks:
            trace = doc["trace"][tick]
            candidates = []
            for c in trace["candidate_scores"]:
                representative = n3.representative(tuple(c["members"]), frames[tick]["dets"])
                labels = {}
                for member in c["members"]:
                    camera, detection = member.split(":")
                    box = frames[tick]["dets"][camera][int(detection[1:]) - 1]["bbox"]
                    labels[member] = n6e.label_of(scorer, actors[tick], camera, box)
                candidates.append(dict(c, labels=labels, representative=representative["camera_id"]))
            best = top_candidate(candidates, "p_assign")
            shadow = top_candidate(candidates, "p_without_current_dt")
            entries[tick] = {
                "score": classes[arm][case][tick],
                "camera": rows[tick]["tracking"]["active_cam"],
                "display_box": rows[tick]["tracking"]["box"] is not None,
                "anchor_in": trace["anchor_in"],
                "anchor_out": trace["anchor_out"],
                "top_members": best["members"] if best and best["p_assign"] >= tau else None,
                "top_members_without_current_dt": (
                    shadow["members"] if shadow and shadow["p_without_current_dt"] >= tau else None
                ),
                "candidate_scores": candidates,
                "queries": [q for q in doc["log"]["queries"] if q["t_e"] == tick],
                "answers_received": [a for a in doc["log"]["accepted"] if a["at"] == tick],
            }
        result[arm] = entries
    return result


def group_counts(base, dt):
    return Counter(f"{base[tick]} → {dt[tick]}" for tick in base if base[tick] != dt[tick])


def summarize(classes, metrics, scorer, inputs, runs):
    cases, transitions, immediate_hides = {}, Counter(), 0
    for cid, meta in sorted(inputs["cases"].items()):
        base, dt = (classes[arm][cid] for arm in ("calibrated", "dt"))
        switches = group_counts(base, dt)
        transitions.update(switches)
        immediate_hides += sum(
            base[tick] == "CORRECT" and dt[tick] == "LOST"
            and shows_without_current_dt(trace, 0.2)
            for tick, trace in runs["dt"][cid]["trace"].items()
        )
        cases[cid] = {
            "family": meta["family"],
            "visible": sum(c in scorer.VISIBLE_CLASSES for c in base.values()),
            "vega_correct": sum(c == "CORRECT" for c in base.values()),
            "vega_dt_correct": sum(c == "CORRECT" for c in dt.values()),
            "openai_correct": sum(c == "CORRECT" for c in classes["openai"][cid].values()),
            "openai_dt_correct": sum(c == "CORRECT" for c in classes["openai_dt"][cid].values()),
            "changes": dict(sorted(switches.items())),
        }
        cases[cid]["vega_dt_correct_delta"] = cases[cid]["vega_dt_correct"] - cases[cid]["vega_correct"]

    worst = sorted(cases, key=lambda cid: (cases[cid]["vega_dt_correct_delta"], cid))[:N_DETAILED_CASES]
    details = {}
    for case in worst:
        base, dt = (classes[arm][case] for arm in ("calibrated", "dt"))
        windows = scored_windows(base, dt, n1.PARAMS["dt_s"])
        longest = sorted(windows, key=lambda w: (-w["seconds"], w["first_tick"]))[:3]
        points = [windows[0]["first_tick"], *(w["first_tick"] for w in longest)]
        ticks = sorted({t for p in points for t in (p - 1, p, p + 1) if t in base})
        details[case] = {
            "loss_windows": windows,
            "samples": candidate_stats(case, ticks, classes, runs, scorer, inputs),
        }
    return cases, transitions, immediate_hides, details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pins", type=Path, required=True, help="Directory of the five frozen source files")
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    frozen, openai_frozen, vega_script, openai_script, answer_bytes = load_frozen_sources(args.pins)
    evidence = args.evidence_root.resolve()
    for path, digest in frozen["code_sha256"].items():
        if path != VEGA_SCRIPT:
            verify(sha((ROOT / path).read_bytes()), digest, path)
    vega = frozen_module(VEGA_SCRIPT, vega_script)
    pilot = frozen_module(OPENAI_SCRIPT, openai_script)
    inp = n1.load(n1.Pack(evidence / "e8-pack-20261128/pack"))
    verify(len(inp["cases"]), frozen["segments"], "segments")
    verify(sum(len(rows) for rows in inp["ticks"].values()), frozen["ticks"], "ticks")
    verify(sorted({m["family"] for m in inp["cases"].values()}), frozen["families"], "families")
    reid = replay_reid(vega, evidence)
    vega_runs, choices = vega_replay(vega, frozen, answer_bytes, evidence, inp, reid)
    dt_graph = json.loads(vega.read_pinned(vega.DT_GRAPH, vega.DT_GRAPH_SHA))
    runs = {**vega_runs, **openai_replay(pilot, openai_frozen, evidence, inp, reid, dt_graph)}
    print("Scoring fixed replay rows", flush=True)
    classes, metrics, scorer, scoring_inputs = score_runs(evidence, vega, frozen, openai_frozen, runs)
    cases, transitions, immediate_hides, details = summarize(classes, metrics, scorer, scoring_inputs, runs)
    receipt = {
        "scope": {"segments": frozen["segments"], "families": frozen["families"], "ticks": frozen["ticks"]},
        "tau_show": 0.2,
        "usd": 0,
        "inference_calls": 0,
        "identity": "UNCONFIRMED",
        "sources": {
            "vega_commit_and_summary_sha256": [VEGA, VEGA_SUMMARY_SHA],
            "openai_commit_and_summary_sha256": [OPENAI, OPENAI_SUMMARY_SHA],
            "vega_inputs": frozen["inputs"],
            "scoring": frozen["scoring"]["sources"],
        },
        "row_hashes_verified_per_arm": {arm: len(result) for arm, result in runs.items()},
        "vega_choices_all_pairs": dict(choices),
        "vega_dt_paired_ci95": frozen["scoring"]["arms"][ARMS["dt"]]["comparisons"][ARMS["calibrated"]],
        "metrics_percent": metrics,
        "vega_outcome_changes": dict(sorted(transitions.items())),
        "vega_correct_to_lost_showable_without_current_dt_ticks": immediate_hides,
        "queries": {arm: n3.query_counts(run) for arm, run in runs.items()},
        "cases": cases,
        "details": details,
    }
    args.out.write_bytes(n1.dump_bytes(receipt))
    print(f"PASS: {sum(receipt['row_hashes_verified_per_arm'].values())} frozen case-row SHA-256s, "
          f"{len(cases)} scored cases, {len(details)} diagnostic cases, USD 0")


if __name__ == "__main__":
    main()
