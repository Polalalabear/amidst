"""Score sealed displays only. This stage has no callback into tracker inference."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean, median

import tracker_q5_events as ev

EVIDENCE = Path(__file__).resolve().parents[2] / "local/evidence"
GT_SHA = "d29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69"
SCORER_SHA = "acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08"
EXPECTED = {
    "all": (4278, 671, 265, 10, 3420),
    "reid2": (4310, 654, 250, 11, 3448),
    "adaptive": (4301, 601, 226, 10, 3443),
}


def load_labels():
    inp, scorer, anchors, _, source, n = ev.load_evaluation(EVIDENCE)
    if (source, n, inp["gt_list_sha256"], ev.stage0.F4.SCORER_SHA) != (
        "rebuilt",
        16,
        GT_SHA,
        SCORER_SHA,
    ):
        raise ValueError("Unexpected reference labels or scoring rules")
    return inp, scorer, anchors


def distribution(prefix, values):
    data = sorted(values)
    return {
        prefix + "_n": len(data),
        prefix + "_p50": round(median(data), 9) if data else None,
        prefix + "_p95": round(data[math.ceil(len(data) * 0.95) - 1], 9) if data else None,
    }


def pct(n, d):
    return round(100 * n / d, 6) if d else None


def metrics(scorer, counts, boxes):
    visible = sum(counts[k] for k in scorer.VISIBLE_CLASSES)
    blind = sum(counts[k] for k in scorer.BLIND_CLASSES)
    wrong = counts["WRONG_CAMERA"] + counts["WRONG_PERSON"] + counts["FALSE_LOCK"]
    if counts["GT_UNKNOWN"] or visible != len(boxes) + counts["no_box"] + counts["off_camera"]:
        raise ValueError("Invalid localization denominator")
    out = dict(
        total=visible + blind,
        visible=visible,
        blind=blind,
        correct=counts["CORRECT"],
        wrong_lock=wrong,
        false_lock=counts["FALSE_LOCK"],
        wrong_camera=counts["WRONG_CAMERA"],
        wrong_person=counts["WRONG_PERSON"],
        lost=counts["LOST"],
        mislocalized=counts["MISLOCALIZED"],
        recall_pct=pct(counts["CORRECT"], visible),
        wrong_lock_pct=pct(wrong, visible + blind),
        false_alarm_pct=pct(counts["FALSE_LOCK"], blind),
        wrong_lock_s=wrong / 5,
        false_alarm_s=counts["FALSE_LOCK"] / 5,
        no_box=counts["no_box"],
        off_camera=counts["off_camera"],
        iou_mean=round(mean(boxes), 9) if boxes else None,
        **distribution("iou", boxes),
    )
    for threshold in (30, 50, 75):
        hits = sum(x >= threshold / 100 for x in boxes)
        out[f"iou{threshold}_hits"] = hits
        out[f"iou{threshold}_pct"] = pct(hits, visible)
    return out


def score_arm(arm, rows, inp, scorer, anchors):
    """Checks primary labels, localization, identity on the matched move and recovery."""
    if rows.keys() != inp["cases"].keys():
        raise ValueError("Incomplete case coverage")
    classes = ev.stage0.score_group(scorer, inp, rows, ev.stage0.regimes(inp))["classes"]
    total = Counter()
    all_boxes = []
    cases = []
    for cid, frames in sorted(rows.items()):
        if [r["tick"] for r in frames] != [r["tick"] for r in inp["b1"][cid]]:
            raise ValueError("Tick alignment mismatch")
        gt = inp["gt"][cid]
        ticks = scorer.ticks_from_live(
            gt["ticks"], frames, gt["actor_id"], tick_us=200000, size=(320, 180)
        )
        counts = Counter()
        boxes = []
        for t, row in zip(ticks, frames, strict=True):
            cls = scorer.classify(t, "primary")
            if t.t_us != row["tick"] * 200000 or cls != classes[cid][row["tick"]]:
                raise ValueError("Scoring alignment mismatch")
            counts[cls] += 1
            if not t.visible:
                continue
            if t.shown_camera is None or not t.boxes:
                counts["no_box"] += 1
            elif t.shown_camera not in t.visible:
                counts["off_camera"] += 1
            else:
                if len(t.boxes) != 1 or not t.body:
                    raise ValueError("Expected one detection and a visible reference box")
                value = scorer.iou(t.boxes[0], scorer.clip_box(t.body, t.size))
                if not 0 <= value <= 1 or (value >= 0.3) != (
                    scorer.classify(t, "iou") == "CORRECT"
                ):
                    raise ValueError("Box overlap discrepancy")
                boxes.append(value)
        total.update(counts)
        all_boxes.extend(boxes)
        cases.append(dict(arm=arm, case=cid, **metrics(scorer, counts, boxes)))
    summary = dict(arm=arm, **metrics(scorer, total, all_boxes))
    if (summary["total"], summary["visible"], summary["blind"]) != (7058, 5450, 1608):
        raise ValueError("Incorrect frame denominators")
    windows, aggregate = ev.score_arms(inp, scorer, anchors, {"run": rows})
    events = []
    for w in windows:
        item = w["arms"]["run"]
        move = item.get("switch_tick")
        restored = item.get("reacquire_tick")
        correct = move is not None and classes[w["case"]][move] == "CORRECT"
        events.append(
            dict(
                arm=arm,
                event=w["id"],
                case=w["case"],
                start=w["tick"],
                end=w["end"],
                status=item["switch"],
                switch_tick=move,
                person_correct=correct,
                seconds=(move - w["tick"]) / 5 if move is not None else None,
                reacquire=item["reacquire"],
                reacquire_tick=restored,
                reacquire_s=(restored - w["tick"]) / 5 if restored is not None else None,
            )
        )
    stats = aggregate["run"]
    switches = Counter(stats["switch_status"])
    returns = Counter(stats["reacquire_status"])
    if (len(events), sum(switches.values()), sum(returns.values())) != (64, 32, 53):
        raise ValueError(f"Unexpected event denominators {switches} {returns}")
    summary.update(
        switch_required=32,
        switch_hits=switches["HIT"],
        already_there=switches["ALREADY_AT_DESTINATION"],
        switch_missed=switches["MISSED"],
        switch_censored=switches["CENSORED"],
        moves=stats["camera_changes_total"],
        extra_moves=stats["extra_moves_in_switch_windows"],
        **distribution("switch", [e["seconds"] for e in events if e["person_correct"]]),
        reappearances=53,
        **distribution("reacquire", [e["reacquire_s"] for e in events if e["reacquire"] == "HIT"]),
    )
    return summary, cases, events


def export(path, table):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)


def audit_record(doc, record):
    """Reconstruct each effective likelihood and adoption time from the query log."""
    rows = json.dumps(doc["rows"], sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    if hashlib.sha256(rows).hexdigest() != record["rows_sha256"]:
        raise ValueError("Row checksum mismatch")
    if not doc["rows"].keys() == doc["timings"].keys() == doc["logs"].keys():
        raise ValueError("Evidence coverage mismatch")
    counts = Counter()
    for cid, log in doc["logs"].items():
        effective = {(x["t_e"], tuple(x["members"])): x["lr_effective"] for x in log["effective"]}
        accepted = {(x["t_e"], tuple(x["members"])): x["at"] for x in log["accepted"]}
        if doc["timings"][cid]["adoption"] != [(x["at"] - x["t_e"]) / 5 for x in log["accepted"]]:
            raise ValueError("Adoption time mismatch")
        pooled = 0
        for q in log["queries"]:
            status = q["status"]
            if status == "TOO_SMALL":
                continue
            counts[status if q["selected"] else "WITHHELD"] += 1
            key = (q["t_e"], tuple(q["members"]))
            if accepted.get(key) != (q["t_a"] if status == "ANSWERED" else None):
                raise ValueError("Arrival time mismatch")
            if "lr_temp" not in q:
                continue
            want = q["lr_temp"]
            if status == "ANSWERED":
                if record["policy"]["fusion"]:
                    pooled += 1
                    want = want**0.25 * q["lr"] ** 0.75
                else:
                    want = q["lr"]
            if not math.isclose(effective[key], want, rel_tol=1e-12):
                raise ValueError("Effective LR mismatch")
        if pooled != len(log["blends"]):
            raise ValueError("Blend count mismatch")
    if counts != record["counts"]:
        raise ValueError("Query count mismatch")


def leave_one_family_out(cases, metadata):
    """Sensitivity to a family of scenarios, using fixed displays, without fitting."""
    families = sorted({row["family"] for row in metadata.values()})
    fields = ("total", "visible", "blind", "correct", "wrong_lock", "false_lock")
    output = []
    for excluded in families:
        totals = {}
        for r in cases:
            if metadata[r["case"]]["family"] != excluded:
                totals.setdefault(r["arm"], Counter()).update({key: r[key] for key in fields})
        control = totals["all"]
        for arm, values in totals.items():
            if any(values[k] != control[k] for k in ("total", "visible", "blind")):
                raise ValueError("Unpaired family exclusions")
            row = dict(arm=arm, excluded_family=excluded, **values)
            row["meets_both"] = (
                values["correct"] * 5 >= 4 * values["visible"]
                and values["wrong_lock"] * 10 < values["total"]
            )
            for name, numerator, denominator in (
                ("recall", "correct", "visible"),
                ("wrong_lock", "wrong_lock", "total"),
                ("false_alarm", "false_lock", "blind"),
            ):
                row[name + "_pct"] = pct(values[numerator], values[denominator])
                row[name + "_delta_pp"] = pct(
                    values[numerator] - control[numerator], values[denominator]
                )
            output.append(row)
    return output


def score(source, output):
    manifest = json.loads((source / "manifest.json").read_bytes())
    arms = [m["arm"] for m in manifest["arms"]]
    if (
        manifest["gt_read"] is not False
        or manifest["tau"] != 0.2
        or len(arms) != len(set(arms))
        or not EXPECTED.keys() <= set(arms)
    ):
        raise ValueError("Expected sealed 0.20 replay with all controls")
    inputs = load_labels()
    summaries, cases, events = [], [], []
    for m in manifest["arms"]:
        arm = m["arm"]
        raw = gzip.decompress((source / f"{arm}.json.gz").read_bytes())
        if hashlib.sha256(raw).hexdigest() != m["data_sha256"]:
            raise ValueError("Replay checksum mismatch")
        doc = json.loads(raw)
        audit_record(doc, m)
        summary, per_case, per_event = score_arm(arm, doc["rows"], *inputs)
        if (
            arm in EXPECTED
            and tuple(
                summary[k]
                for k in ("correct", "wrong_lock", "false_lock", "switch_n", "iou50_hits")
            )
            != EXPECTED[arm]
        ):
            raise ValueError(f"Control mismatch {arm}")
        for kind in ("service", "adoption"):
            summary.update(
                distribution(kind, [value for r in doc["timings"].values() for value in r[kind]])
            )
        counts = Counter(m["counts"])
        summary.update(
            selected=sum(counts.values()) - counts["WITHHELD"],
            withheld=counts["WITHHELD"],
            uncached=counts["NOT_CACHED"],
            after_end=counts["ARRIVES_AFTER_END"],
        )
        if (
            summary["adoption_n"] != counts["ANSWERED"]
            or summary["service_n"] != summary["selected"] - summary["uncached"]
            or summary["service_n"] != summary["adoption_n"] + summary["after_end"]
        ):
            raise ValueError("Inconsistent answer timing counts")
        summaries.append(summary)
        cases.extend(per_case)
        events.extend(per_event)
        print(
            arm,
            summary["correct"],
            summary["wrong_lock"],
            summary["switch_n"],
            summary["reacquire_n"],
            flush=True,
        )
    common = set.intersection(
        *({e["event"] for e in events if e["arm"] == a and e["person_correct"]} for a in arms)
    )
    for s in summaries:
        s.update(
            distribution(
                "paired_switch",
                [e["seconds"] for e in events if e["arm"] == s["arm"] and e["event"] in common],
            )
        )
    output.mkdir(parents=True, exist_ok=False)
    export(output / "family-sensitivity.csv", leave_one_family_out(cases, inputs[0]["cases"]))
    for name, table in (("summary", summaries), ("cases", cases), ("events", events)):
        export(output / f"{name}.csv", table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    score(args.source, args.output)
