"""Read sealed appearance-memory displays and use the common frame/event scorer."""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import tracker_evidence_policy_score as scoring  # noqa: E402
from tracker_memory import ANSWERS_SHA, ARMS, CONTROLS, DEFAULT, TAU, model  # noqa: E402


def paired_intervals(cases, families, *, samples=10000):
    """Paired family bootstrap. Preserve pooled frame denominators within each resample."""
    groups = sorted(set(families.values()))
    draws = np.random.default_rng(1036).integers(len(groups), size=(samples, len(groups)))
    result = {}
    for metric, numerator, denominator in (
        ("recall", "correct", "visible"),
        ("wrong_lock", "wrong_lock", "total"),
        ("false_alarm", "false_lock", "blind"),
    ):
        totals = {}
        for arm in cases:
            values = np.zeros((len(groups), 2), dtype=int)
            for row in cases[arm]:
                values[groups.index(families[row["case"]])] += [row[numerator], row[denominator]]
            totals[arm] = values[draws].sum(axis=1)
        base = totals["single"]
        for arm, counts in totals.items():
            if not np.array_equal(counts[:, 1], base[:, 1]):
                raise ValueError("Different paired denominators")
            mask = base[:, 1] > 0
            changes = 100 * (counts[mask, 0] - base[mask, 0]) / base[mask, 1]
            result.setdefault(arm, {})[metric] = {
                "n": len(changes),
                "interval_pp": np.quantile(changes, [0.025, 0.975]).round(4).tolist()
                if len(changes)
                else None,
            }
    return result


def shared_times(timings):
    """Use the identical successful event or query keys in every arm."""
    result = {}
    for kind in ("switch", "reacquire", "service", "adopt"):
        common = set.intersection(*(set(values[kind]) for values in timings.values()))
        for arm, values in timings.items():
            data = [values[kind][k] for k in common]
            result.setdefault(arm, {}).update(scoring.distribution("paired_" + kind, data))
    return result


def read_sealed(source):
    manifest = json.loads((source / "manifest.json").read_bytes())
    expected = dict(
        gt_read=False,
        tau=TAU,
        reid=model.REID_SHA,
        answers=ANSWERS_SHA,
        pairs=model.PAIRS_SHA,
        pack=model.N.PACK_MANIFEST_SHA,
        graph=model.DT_GRAPH_SHA,
    )
    if any(manifest[k] != v for k, v in expected.items()) or [
        r["arm"] for r in manifest["arms"]
    ] != list(ARMS):
        raise ValueError("Unexpected inputs or missing comparison arms")
    for record in manifest["arms"]:
        arm = record["arm"]
        raw = gzip.decompress((source / f"{arm}.json.gz").read_bytes())
        if model.sha(raw) != record["sha256"]:
            raise ValueError(f"Replay checksum mismatch for {arm}")
        doc = json.loads(raw)
        digest = model.sha(model.N.dump_bytes(doc["rows"]))
        if digest != record["display_sha256"] or arm == "single" and digest != CONTROLS["all"]:
            raise ValueError(f"Display checksum mismatch for {arm}")
        yield record, doc


def csv_bytes(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def save_results(output, files):
    """Repeatable scoring checks existing receipts and never mixes different runs."""
    output.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        path = output / name
        if path.exists() and path.read_bytes() != data:
            raise ValueError(f"Different receipt at {path}, select a fresh output directory")
    for name, data in files.items():
        path = output / name
        if not path.exists():
            with path.open("xb") as f:
                f.write(data)


def score(source, output):
    docs = list(read_sealed(source))
    labels = scoring.load_labels()
    cases, events, summaries, timings = {}, [], {}, {}
    for record, doc in docs:
        name = record["arm"]
        summary, per_case, per_event = scoring.score_arm(name, doc["rows"], *labels)
        counts = record["counts"]
        status = counts["status"]
        if (
            len(doc["service"]) != counts["cache_hits"]
            or len(doc["adopt"]) != status["ANSWERED"]
            or not doc["adopt"].keys() <= doc["service"].keys()
            or record["support"]["queries"] != counts["questions_excluding_too_small"]
        ):
            raise ValueError(f"Invalid answer counts for {name}")
        summary.update(
            **record["support"],
            uncached=status.get("NOT_CACHED", 0),
            after_end=status.get("ARRIVES_AFTER_END", 0),
            late=status.get("LATE_DROPPED", 0),
        )
        for kind in ("service", "adopt"):
            summary.update(scoring.distribution(kind, doc[kind].values()))
        timings[name] = {
            "service": doc["service"],
            "adopt": doc["adopt"],
            "switch": {
                (e["case"], e["event"]): e["seconds"] for e in per_event if e["person_correct"]
            },
            "reacquire": {
                (e["case"], e["event"]): e["reacquire_s"]
                for e in per_event
                if e["reacquire"] == "HIT"
            },
        }
        cases[name] = per_case
        events.extend(per_event)
        summaries[name] = summary
        print(
            name,
            summary["correct"],
            summary["wrong_lock"],
            summary["false_lock"],
            summary["switch_n"],
            summary["iou50_hits"],
            flush=True,
        )
    common = shared_times(timings)
    for name, summary in summaries.items():
        summary.update(common[name])
    family = {k: v["family"] for k, v in labels[0]["cases"].items()}
    intervals = paired_intervals(cases, family)
    result = dict(summary=summaries, delta_vs_single=intervals)
    save_results(
        output,
        {
            "summary.json": (json.dumps(result, indent=2) + "\n").encode("utf-8"),
            "summary.csv": csv_bytes(list(summaries.values())),
            "cases.csv": csv_bytes([row for rows in cases.values() for row in rows]),
            "events.csv": csv_bytes(events),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, default=DEFAULT / "replay")
    parser.add_argument("--out", type=Path, default=DEFAULT / "scores")
    args = parser.parse_args()
    score(args.replay, args.out)
