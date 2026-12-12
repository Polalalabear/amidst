"""Replay the fixed full-original-view policy at seven paired time limits.

Only inference-side observations and cached Qwen answers are read here. The
independent scorer adds reference labels after all traces have been sealed.
"""

from __future__ import annotations

import argparse
import gzip
import math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path

import tracker_evidence_policy as policy

v = policy.replay
LIMITS = (0.2, 1, 2, 3, 5, 10, 30)
MODES = ("live", "pause")
PLAN = tuple((mode, limit) for limit in LIMITS for mode in MODES)
SETTINGS = replace(policy.FULL, view_mode="original")
REFERENCE_SHA = "0dd8ecddba3776a7222dc1f06b297f302786bb34f3927a23334df2f5a1e76e25"


class TimedSource:
    """Enforce a service deadline while retaining the frozen duration for audit."""

    def __init__(self, source, mode, limit):
        if (mode, limit) not in PLAN:
            raise ValueError("Unknown deadline policy")
        self.source = source
        self.mode = mode
        self.limit = limit

    def lookup(self, cid, tick, members):
        answer = self.source.lookup(cid, tick, members)
        if answer is None:
            return None
        (latency,) = answer["latencies_s"]
        if not answer["valid"] or not math.isfinite(latency) or latency < 0:
            raise ValueError("Expected a valid measured response")
        if latency > self.limit:
            return {"valid": False, "latencies_s": []}
        if self.mode == "pause":
            # The display waits; the source clock stays on this frame.
            return dict(answer, latencies_s=[0.0])
        return answer


class AuditedTracker(policy.PolicyTracker):
    """Check the exact observation, likelihood and first association using each answer."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, policy=SETTINGS, screening="all", **kwargs)
        self.first_use = {}
        self.log["first_use"] = []

    def step3(self, tick, cands, dets, last_tick):
        self.emission_tick = tick
        return super().step3(tick, cands, dets, last_tick)

    def _lr_vector(self, tick, obs):
        vector = super()._lr_vector(tick, obs)
        arrived = self.arrived.get(tick)
        if arrived:
            indices = {v.N3.members_key(o): j for j, o in enumerate(obs)}
            for members, lr in arrived.items():
                j = indices[members]
                spatial = (
                    v.transition_weight(
                        self.hops, self.anchor, v.anchor_of(tick, obs[j]), self.p["dt_s"]
                    )
                    if self.anchor
                    else 1.0
                )
                if vector[j] != lr * spatial or not any(t.tid == self.target for t in self.tracks):
                    raise ValueError("Expected fused response in target association")
                key = (tick, members)
                if key not in self.first_use:
                    self.first_use[key] = self.emission_tick
                    self.log["first_use"].append((tick, members, self.emission_tick, lr))
        return vector


def classify(latency, mode, limit, tick, last_tick):
    """The service cutoff is inclusive and precedes the end-of-clip check."""
    if latency is None:
        return "missing", "NOT_CACHED", None
    if latency > limit:
        return "expired", "NO_ANSWER", None
    at = tick if mode == "pause" else tick + math.ceil(round(latency / 0.2, 9))
    if at > last_tick:
        return "after_end", "ARRIVES_AFTER_END", at
    return "applied", "ANSWERED", at


def inspect_case(cid, case, frozen, mode, limit):
    log = case["log"]
    accepted = {(x["t_e"], tuple(x["members"])): x["at"] for x in log["accepted"]}
    used = {(t, m): (when, lr) for t, m, when, lr in log["first_use"]}
    effective = {(x["t_e"], tuple(x["members"])): x["lr_effective"] for x in log["effective"]}
    records = []
    last = case["rows"][-1]["tick"]
    for q in log["queries"]:
        if q["status"] == "TOO_SMALL":
            continue
        if not q["selected"] or q.get("temp_status") != "APPLIED":
            raise ValueError("Full routing requires provisional ReID")
        tick, members = q["t_e"], tuple(q["members"])
        key = (tick, members)
        original = frozen.lookup(cid, tick, members)
        seconds = original["latencies_s"][0] if original else None
        outcome, status, at = classify(seconds, mode, limit, tick, last)
        if q["status"] != status or q.get("t_a") != at:
            raise ValueError("Deadline status mismatch")
        expected = q["lr_temp"]
        if outcome == "applied":
            expected = policy.blend(expected, original["lr"])
            if accepted.pop(key) != at or used.pop(key) != (at, expected):
                raise ValueError("Answer did not enter association at the expected tick")
        if effective[key] != expected:
            raise ValueError("Incorrect local or fused evidence")
        records.append(
            dict(
                case=cid, tick=tick, members=members, service_s=seconds, outcome=outcome, arrival=at
            )
        )
    if accepted or used or len(records) != len(effective):
        raise ValueError("Unpaired local or remote observation")
    return records


def run(spec, *, answers, out):
    mode, limit = spec
    inp, source, reid, hops = policy.load_frozen(answers)
    if v.N3.N3_PARAMS["window_ticks"] != 150 or v.N.PARAMS["dt_s"] != 0.2:
        raise ValueError("Unexpected source clock or replay window")
    result = v.replay_arm(
        inp, TimedSource(source, mode, limit), reid, "lr", 0.20, hops, dt_factory=AuditedTracker
    )
    records = []
    for cid, case in result.items():
        records.extend(inspect_case(cid, case, source, mode, limit))
    rows = {cid: case["rows"] for cid, case in result.items()}
    digest = v.sha(v.N.dump_bytes(rows))
    if mode == "live" and limit == 30 and digest != REFERENCE_SHA:
        raise ValueError("Native 30-second control drifted")
    raw = v.N.dump_bytes(dict(rows=rows, queries=records))
    arm = f"{mode}-{limit:g}"
    with (out / f"{arm}.json.gz").open("xb") as stream:
        stream.write(gzip.compress(raw, compresslevel=3, mtime=0))
    counts = Counter(q["outcome"] for q in records)
    print(arm, counts, digest, flush=True)
    return dict(
        arm=arm,
        mode=mode,
        limit=limit,
        sha256=v.sha(raw),
        display_sha256=digest,
        counts=dict(counts),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", choices=(1, 2), type=int, default=1)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    run_one = partial(run, answers=args.answers, out=args.output)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        arms = list(pool.map(run_one, PLAN))
    deps = [
        "tracker_policy_deadlines",
        "tracker_evidence_policy",
        "tracker_screening",
        "tracker_calibrated_open_vlm",
        "tracker_n3_reid",
        "tracker_n3",
        "tracker_n1",
    ]
    hashes = {name: v.sha(Path(__file__).with_name(name + ".py").read_bytes()) for name in deps}
    manifest = dict(
        gt_read=False,
        answers=policy.ANSWERS_SHA,
        reid=v.REID_SHA,
        pairs=v.PAIRS_SHA,
        pack=v.N.PACK_MANIFEST_SHA,
        graph=v.DT_GRAPH_SHA,
        driver=hashes,
        arms=arms,
    )
    with (args.output / "manifest.json").open("xb") as f:
        f.write(v.N.dump_bytes(manifest))


if __name__ == "__main__":
    main()
