"""Evaluate saved pair rankings and sealed tracker displays on the same cohort."""

import argparse
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

import tracker_coverage_ceiling as coverage
import tracker_evidence_policy_score as scoring
import tracker_n6_eval as n6
from tracker_pair_replay import BANK, distribution, items, read, v


def ranking(grouped, positive, negative, name):
    paired = [
        (a[name], b[name], a["osnet"], b["osnet"])
        for group in grouped.values()
        for la, a in group
        if la == "T"
        for lb, b in group
        if lb in ("A", "B")
    ]
    wins = sum(x > y for x, y, _, _ in paired)
    ties = sum(x == y for x, y, _, _ in paired)
    return dict(
        wins=wins,
        ties=ties,
        losses=len(paired) - wins - ties,
        recovered=sum(x > y and s < t for x, y, s, t in paired),
        reversed=sum(x < y and s > t for x, y, s, t in paired),
        auc_a=n6.auc([p[name] for p in positive], [p[name] for p in negative["A"]]),
        auc_b=n6.auc([p[name] for p in positive], [p[name] for p in negative["B"]]),
    )


def pair_metrics(folder, labels, models):
    inp, scorer, _ = labels
    actor = {cid: n6.actors_by_tick(x) for cid, x in inp["gt"].items()}
    pairs = json.loads(v.read_pinned(v.PAIRS, v.PAIRS_SHA))["pairs"]
    e = [p for p in pairs if p["set"] == "E"]
    source = json.loads(v.read_pinned(v.REID, v.REID_SHA))["cases"]
    answers = {k: read(k, folder)[0] for k in models}
    by_label = defaultdict(list)
    grouped = defaultdict(list)
    for pair in e:
        a, b, c = pair["a"], pair["b"], pair["case_id"]
        if any(source[c]["reference"][k] != a[k] for k in ("camera_id", "box", "tick")):
            raise ValueError("reference mismatch")
        key = f"{b['tick']}|{b['camera_id']}|{b['detection_id']}"
        scores = {"osnet": source[c]["dets"][key][3]}
        scores.update({k: bank[pair["pair_id"]].p_same for k, bank in answers.items()})
        la, lb = [
            n6.label_of(scorer, actor[c][k["tick"]], k["camera_id"], k["box"]) for k in (a, b)
        ]
        if la == "T" and None not in scores.values():
            by_label[lb].append(scores)
            grouped[c, b["tick"]].append((lb, scores))
    manifest = items(BANK)
    hashes = {(p["set"], p["family"], p["image_sha256"]) for p in manifest}
    overlaps = sum(
        any(
            side == "K" and fam != row["family"] and val == row["image_sha256"]
            for side, fam, val in hashes
        )
        for row in manifest
        if row["set"] == "E"
    )
    return dict(
        counts={k: len(x) for k, x in by_label.items()},
        unique_e_jpeg=len({p["image_sha256"] for p in manifest if p["set"] == "E"}),
        train_overlap_e=overlaps,
        paired_times=sum(
            any(k == "T" for k, _ in g) and any(k in ("A", "B") for k, _ in g)
            for g in grouped.values()
        ),
        ranking={k: ranking(grouped, by_label["T"], by_label, k) for k in ["osnet", *models]},
    )


def sealed(path):
    meta = json.loads(path.with_suffix("").read_bytes())
    raw = gzip.decompress(path.read_bytes())
    if meta["gt_read"] is not False or v.sha(raw) != meta["display_sha256"]:
        raise ValueError("invalid display trace")
    return meta, json.loads(raw)


def missed(frames, rows, labels):
    """Earliest unavailable input or final decision, only for the sticky-camera policy."""
    inp, scorer, _ = labels
    counts = Counter()
    for cid, (data, seed) in frames.items():
        gt = inp["gt"][cid]
        ticks = scorer.ticks_from_live(
            gt["ticks"], rows[cid], gt["actor_id"], tick_us=200000, size=(320, 180)
        )
        prev = None
        for f, r, t in zip(data, rows[cid], ticks, strict=True):
            cls = scorer.classify(t, "primary")
            if f.visible and cls != "CORRECT":
                if seed is None or f.tick < seed:
                    counts["before_initialization"] += 1
                elif not f.hits:
                    counts["no_matching_box"] += 1
                elif not f.obs_hits:
                    counts["lost_in_observation"] += 1
                elif not f.hits.intersection(coverage.actions(f, prev, seed)):
                    counts["camera_or_seed_constraint"] += 1
                elif cls == "LOST":
                    counts["available_not_shown"] += 1
                else:
                    counts["available_wrong_choice"] += 1
            prev = r["tracking"]["active_cam"]
    return dict(counts)


def run(folder, output):
    paths = sorted(folder.glob("*.json.gz"))
    if not paths:
        raise ValueError("no sealed traces")
    traces = {path.name.removesuffix(".json.gz"): sealed(path) for path in paths}
    models = sorted({m["model"] for m, r in traces.values()})
    sources = {key: read(key, folder)[1] for key in models}
    hardware = {
        (m["gpu"], m["torch"], m["transformers"]) for key, m in sources.items() if key != "historic"
    }
    if len(hardware) > 1:
        raise ValueError("separate runs with different GPU or software")
    for name, (meta, _) in traces.items():
        source = sources[meta["model"]]
        if any(meta["inputs"].get(k) != value for k, value in source.items()):
            raise ValueError(f"inconsistent inference receipts: {name}")
    labels = scoring.load_labels()
    result = dict(pairs=pair_metrics(folder, labels, models), runs={}, cases={})
    inputs = v.N.load(v.N.Pack(v.PACK))
    frames = coverage.collect_frames(labels[1], inputs, labels[0])
    hits = {}
    for name, (meta, rows) in traces.items():
        summary, cases, events = scoring.score_arm(name, rows, *labels)
        hits[name] = {(e["case"], e["event"]): e["seconds"] for e in events if e["person_correct"]}
        if meta["policy"] in ("balanced", "top2"):
            summary["missed"] = missed(frames, rows, labels)
            if sum(summary["missed"].values()) != summary["visible"] - summary["correct"]:
                raise ValueError("incomplete error breakdown")
        result["runs"][name] = dict(**meta, **summary)
        result["cases"][name] = {r["case"]: [r["correct"], r["wrong_lock"]] for r in cases}
        print(
            name,
            *(
                summary[k]
                for k in ("correct", "wrong_lock", "false_lock", "switch_n", "reacquire_n")
            ),
            flush=True,
        )
    common = set.intersection(*(set(h) for h in hits.values()))
    for name, hit in hits.items():
        result["runs"][name]["common_switch"] = distribution(hit[k] for k in common)
    controlled = {k: h for k, h in hits.items() if k == f"{traces[k][0]['model']}-balanced-0.20"}
    if controlled:
        matched = set.intersection(*(set(h) for h in controlled.values()))
        for name, hit in controlled.items():
            result["runs"][name]["matched_model_switch"] = distribution(hit[k] for k in matched)
    print(result["pairs"], flush=True)
    with output.open("x") as f:
        json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("output", type=Path)
    run(**vars(ap.parse_args()))
