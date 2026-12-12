"""Assess sealed Qwen displays, including stops at both ends of an event window."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from tracker_evidence_policy_score import distribution, export, load_labels, score_arm
from tracker_policy_deadlines import LIMITS, MODES, PLAN, REFERENCE_SHA, classify, policy, v


def schedule(records, mode, limit):
    """A batch runs in parallel on a frozen frame; no queued response for an unknown pair."""
    waits = {}
    capped_missing = {}
    services = []
    counts = Counter()
    for q in records:
        key = q["case"], q["tick"]
        latency = q["service_s"]
        counts[q["outcome"]] += 1
        if latency is not None:
            services.append(latency)
        duration = min(limit, latency) if latency is not None else 0
        waits[key] = max(waits.get(key, 0), duration if mode == "pause" else 0)
        worst = limit if latency is None else duration
        capped_missing[key] = max(capped_missing.get(key, 0), worst if mode == "pause" else 0)
    source = []
    elapsed = []
    for q in records:
        if q["outcome"] == "applied":
            delay = (q["arrival"] - q["tick"]) / 5
            source.append(delay)
            elapsed.append(delay + waits[(q["case"], q["tick"])])
    added = round(math.fsum(waits.values()), 9)
    if (
        len(services) + counts["missing"] != len(records)
        or counts["expired"] != sum(t > limit for t in services)
        or counts["after_end"] + counts["applied"] + counts["expired"] != len(services)
        or (mode == "pause" and (any(source) or counts["after_end"]))
    ):
        raise ValueError("Inconsistent deadline counts")
    return dict(
        requested=len(records),
        matched=len(services),
        missing=counts["missing"],
        expired=counts["expired"],
        on_time=counts["applied"] + counts["after_end"],
        applied=counts["applied"],
        after_end=counts["after_end"],
        added_s=added,
        playback_s=round(7058 / 5 + added, 9),
        missing_at_limit_s=round(math.fsum(capped_missing.values()), 9),
        **distribution("service", services),
        **distribution("adoption_source", source),
        **distribution("adoption_elapsed", elapsed),
        **distribution("query_tick_wait", list(waits.values())),
        **distribution("positive_wait", [x for x in waits.values() if x > 0]),
    ), waits


def wall_time(waits, cid, start, end):
    if end is None:
        return None
    if end < start:
        raise ValueError("Negative event duration")
    return round(
        (end - start) / 5 + math.fsum(waits.get((cid, tick), 0) for tick in range(start, end + 1)),
        9,
    )


def sealed(source):
    manifest = json.loads((source / "manifest.json").read_bytes())
    pins = (policy.ANSWERS_SHA, v.REID_SHA, v.PAIRS_SHA, v.N.PACK_MANIFEST_SHA, v.DT_GRAPH_SHA)
    if (
        manifest["gt_read"] is not False
        or tuple(manifest[k] for k in ("answers", "reid", "pairs", "pack", "graph")) != pins
    ):
        raise ValueError("Unexpected replay inputs")
    for name, digest in manifest["driver"].items():
        if not name.isidentifier() or not name.startswith("tracker_"):
            raise ValueError("Invalid driver")
        v.read_pinned(Path(__file__).with_name(name + ".py"), digest)
    if tuple((m["mode"], m["limit"]) for m in manifest["arms"]) != PLAN:
        raise ValueError("Expected all paired deadlines in order")
    data = {}
    for m in manifest["arms"]:
        mode, limit = m["mode"], m["limit"]
        arm = f"{mode}-{limit:g}"
        blob = gzip.decompress((source / f"{arm}.json.gz").read_bytes())
        if m["arm"] != arm or hashlib.sha256(blob).hexdigest() != m["sha256"]:
            raise ValueError("Unsealed replay")
        doc = json.loads(blob)
        if v.sha(v.N.dump_bytes(doc["rows"])) != m["display_sha256"]:
            raise ValueError("Display checksum mismatch")
        if arm == "live-30" and m["display_sha256"] != REFERENCE_SHA:
            raise ValueError("Native display mismatch")
        keys = set()
        for q in doc["queries"]:
            key = (q["case"], q["tick"], tuple(q["members"]))
            last = doc["rows"][q["case"]][-1]["tick"]
            outcome, _, at = classify(q["service_s"], mode, limit, q["tick"], last)
            if key in keys or q["outcome"] != outcome or q["arrival"] != at:
                raise ValueError("Invalid answer timing or duplicate key")
            keys.add(key)
        if Counter(r["outcome"] for r in doc["queries"]) != m["counts"]:
            raise ValueError("Evidence count mismatch")
        data[mode, limit] = doc
    return data


def event_stats(details, waits):
    success = {}
    recovery = []
    for row in details:
        cid, start = row["case"], row["start"]
        row["switch_elapsed"] = wall_time(waits, cid, start, row["switch_tick"])
        row["reacquire_elapsed"] = wall_time(waits, cid, start, row["reacquire_tick"])
        if row["person_correct"]:
            success[cid, row["event"]] = row["switch_elapsed"]
        if row["reacquire"] == "HIT":
            recovery.append(row["reacquire_elapsed"])
    return success, recovery


def compare(data, labels):
    results = {}
    hits = {}
    cases = []
    events = []
    for mode, limit in PLAN:
        doc = data[mode, limit]
        arm = f"{mode}-{limit:g}"
        summary, by_case, details = score_arm(arm, doc["rows"], *labels)
        timing, waits = schedule(doc["queries"], mode, limit)
        success, recovery = event_stats(details, waits)
        hits[mode, limit] = success
        if summary["switch_n"] != len(success) or summary["reacquire_n"] != len(recovery):
            raise ValueError("Duplicate event identifier or unpaired hit")
        cases.extend(by_case)
        events.extend(details)
        results[mode, limit] = dict(
            mode=mode,
            limit_s=limit,
            **summary,
            **timing,
            **distribution("switch_elapsed", list(success.values())),
            **distribution("reacquire_elapsed", recovery),
        )
    shared = set.intersection(*(set(h) for h in hits.values()))
    for limit in LIMITS:
        paired = hits["live", limit].keys() & hits["pause", limit].keys()
        for mode in MODES:
            values = hits[mode, limit]
            results[mode, limit].update(distribution("paired_switch", [values[k] for k in paired]))
            results[mode, limit].update(distribution("common_switch", [values[k] for k in shared]))
    return list(results.values()), cases, events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = sealed(args.source)
    stats, cases, events = compare(data, load_labels())
    args.output.mkdir(parents=True, exist_ok=False)
    for label, table in (("summary", stats), ("cases", cases), ("events", events)):
        export(args.output / f"{label}.csv", table)
    for r in stats:
        print(
            r["arm"],
            r["correct"],
            r["wrong_lock"],
            r["false_lock"],
            r["applied"],
            r["expired"],
            r["added_s"],
        )


if __name__ == "__main__":
    main()
