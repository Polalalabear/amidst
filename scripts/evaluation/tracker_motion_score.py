"""Validate the frozen replay and score each arm against the same event windows."""

import argparse
import gzip
import json
from pathlib import Path

import tracker_evidence_policy_score as scoring
from tracker_motion_replay import ARMS, source_hashes, v

FRAMES_SHA = "013a095d703ffcd80accb35b510b7b0413362898745645144f69ee20134d431e"


def read_traces(folder):
    meta = json.loads((folder / "manifest.json").read_bytes())
    if (
        meta["gt_read"] is not False
        or meta["frames"] != FRAMES_SHA
        or meta["pack"] != v.N.PACK_MANIFEST_SHA
        or meta["reid"] != v.REID_SHA
        or meta["sources"] != source_hashes()
        or set(meta["displays"]) != set(ARMS)
    ):
        raise ValueError("unexpected inference inputs")
    traces = {}
    for arm in ARMS:
        raw = gzip.decompress((folder / f"{arm}.json.gz").read_bytes())
        if v.sha(raw) != meta["displays"][arm]:
            raise ValueError("display checksum mismatch")
        traces[arm] = json.loads(raw)
    return traces


def duration(counts):
    errors = counts["wrong_lock"] + counts["lost"]
    return dict(error_ticks=errors, equivalent_s=round(600 * errors / counts["total"], 6))


def paired(events):
    """Report latency on the intersection of successful handoffs at all four caps."""
    arms = ("immediate", "cap1", "cap2", "cap3")
    times = {arm: [] for arm in arms}
    for group in zip(*(events[arm] for arm in arms), strict=True):
        if len({item["event"] for item in group}) != 1:
            raise ValueError("event mismatch")
        if all(item["person_correct"] for item in group):
            for arm, item in zip(arms, group, strict=True):
                times[arm].append(item["seconds"])
    summary = {}
    for arm in arms:
        summary.update(scoring.distribution(arm, times[arm]))
    return summary


def audit_origins(events, rows, labels):
    """Stricter check of the last displayed box before each successful handoff."""
    inp, scorer, _ = labels
    stage = scoring.ev.stage0
    classes = stage.score_group(scorer, inp, rows, stage.regimes(inp))["classes"]
    for e in events:
        e["source_correct_before_anchor"] = False
        if not e["person_correct"]:
            continue
        key = e["case"]
        prior = max(i for i in range(e["switch_tick"]) if rows[key][i]["tracking"]["active_cam"])
        e["source_correct_before_anchor"] = prior < e["start"] and classes[key][prior] == "CORRECT"
    return sum(e["source_correct_before_anchor"] for e in events)


def score(folder, out):
    traces = read_traces(folder)
    labels = scoring.load_labels()
    summaries, cases, events = [], [], {}
    for arm, rows in traces.items():
        summary, clips, events[arm] = scoring.score_arm(arm, rows, *labels)
        summary["both_ends"] = audit_origins(events[arm], rows, labels)
        summaries.append({**summary, **duration(summary)})
        cases.extend({**clip, **duration(clip)} for clip in clips)
    out.mkdir(parents=True, exist_ok=False)
    scoring.export(out / "summary.csv", summaries)
    scoring.export(out / "cases.csv", cases)
    scoring.export(out / "events.csv", [event for group in events.values() for event in group])
    (out / "matched.json").write_text(json.dumps(paired(events), indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    score(args.folder, args.out)
