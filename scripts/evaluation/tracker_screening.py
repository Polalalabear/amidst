"""Replay the frozen Qwen evidence with one of the local candidate budgets.

The callback sees only tracker observations and cached appearance scores. No labels,
future responses or camera streams are needed to decide which pairs to request.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from functools import partial
from pathlib import Path

from amidst.evaluation.candidate_screening import Candidate, shortlist
import tracker_calibrated_open_vlm as replay

POLICIES = ("all", "reid", "reid2", "adaptive")
ANSWERS_SHA = "f513440abc4fbd8d235c81163af5eeecbaaae8a697abeac0133f05912bc73dea"


class SelectedAnswers:
    """Expose only selected pairs to the original delayed-answer logic."""

    def __init__(self, source, keep):
        self.source, self.keep = source, keep

    def lookup(self, case_id, tick, members):
        if members in self.keep:
            return self.source.lookup(case_id, tick, members)
        return None


class ScreenedTracker(replay.DTTracker):
    def __init__(self, *args, screening, **kwargs):
        super().__init__(*args, **kwargs)
        if screening not in POLICIES or self.spec["trigger"] != "always":
            raise ValueError("Expected a local policy and the standard periodic trigger")
        self.screening = screening

    def _ask(self, tick, obs, asc, had, dets, last_tick):
        n = self.n3
        target = next((i for i, track in enumerate(had) if track.tid == self.target), None)
        if tick % n["query_stride_ticks"] or self.reference is None or target is None:
            return super()._ask(tick, obs, asc, had, dets, last_tick)
        n3 = replay.N3
        probs = asc["p_assign"][target]
        ranks = sorted(
            ((n3.members_key(o), probs[i]) for i, o in enumerate(obs) if probs[i] >= n["min_p"]),
            key=lambda pair: (-pair[1], pair[0]),
        )
        eligible = {}
        for members, probability in ranks[:n["top_k"]]:
            det = n3.representative(members, dets)
            if n3.crop_rows(det["box"]) >= n["min_crop_rows"]:
                eligible[members] = (probability, self.reid.lr(self.case_id, tick, det))

        keys = list(eligible)
        keep = set(keys)
        if all(x is not None and math.isfinite(x) and x > 0 for _, x in eligible.values()):
            candidates = [Candidate(min(p, 1.0), lr, len(m)) for m, (p, lr) in eligible.items()]
            keep = {keys[i] for i in shortlist(candidates, self.screening)}
        start = len(self.log["queries"])
        source = self.source
        self.source = SelectedAnswers(source, keep)
        try:
            result = super()._ask(tick, obs, asc, had, dets, last_tick)
        finally:
            self.source = source
        rows = [q for q in self.log["queries"][start:] if q["status"] != "TOO_SMALL"]
        if [tuple(q["members"]) for q in rows] != keys:
            raise ValueError("The original tracker and the shortlist disagree on eligible observations")
        for q in rows:
            q["selected"] = tuple(q["members"]) in keep
            if not q["selected"] and (q["status"] != "NOT_CACHED" or q.get("temp_status") != "APPLIED"):
                raise ValueError("Withheld observation must retain provisional appearance evidence")
        return result


def run(path: Path, policy: str, tau: float, power: float):
    if not 0 <= tau <= 1 or power not in (1, 1.5, 2):
        raise ValueError("Unsupported threshold or exponent")
    bank = json.loads(replay.read_pinned(replay.PAIRS, replay.PAIRS_SHA))
    if bank["gt_read"] or Counter(p["set"] for p in bank["pairs"]) != replay.EXPECTED_PAIRS:
        raise ValueError("Unexpected pair bank")
    queries, calibration = ([p for p in bank["pairs"] if p["set"] == k] for k in ("E", "K"))
    answers = replay.parse_answers(replay.read_pinned(path, ANSWERS_SHA), "qwen25vl")
    inputs = replay.N.load(replay.N.Pack(replay.PACK))
    families = sorted({m["family"] for m in inputs["cases"].values()})
    tables = replay.fit_lofo(calibration, answers, families)
    lrs = replay.pair_lrs(queries, answers, tables)
    for entry in lrs.values():
        entry["lr"] = entry["lr"] ** power
    source = replay.AnswerCache(queries, answers, lrs, "qwen25vl", "measured", 1.0, "lr")
    reid = replay.N3L.ReidScores(replay.REID)
    if reid.sha256 != replay.REID_SHA:
        raise ValueError("Frozen appearance scores differ")
    hops = replay.camera_hops(json.loads(replay.read_pinned(replay.DT_GRAPH, replay.DT_GRAPH_SHA)))
    factory = partial(ScreenedTracker, screening=policy)
    result = replay.replay_arm(inputs, source, reid, "lr", tau, hops, dt_factory=factory)
    counts = Counter(
        q["status"] if q["selected"] else "WITHHELD"
        for item in result.values() for q in item["log"]["queries"] if q["status"] != "TOO_SMALL"
    )
    rows = {key: item["rows"] for key, item in result.items()}
    return dict(policy=policy, tau=tau, power=power, counts=dict(counts),
                rows_sha256={k: replay.sha(replay.N.dump_bytes(v)) for k, v in rows.items()}, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--policy", choices=POLICIES, required=True)
    parser.add_argument("--tau", type=float, default=0.20)
    parser.add_argument("--power", type=float, choices=(1, 1.5, 2), default=1)
    args = parser.parse_args()
    record = run(args.answers, args.policy, args.tau, args.power)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, ensure_ascii=False, sort_keys=True)
    print(json.dumps(record["counts"], sort_keys=True))
