"""Offline, label-free policy comparison on the frozen 28-segment Qwen replay.

The default is the unchanged periodic DT tracker. Display history is updated only
when a frame is emitted. Belief replay can change current and future decisions,
but never emits or edits old frames. Run the separate scorer after sealing outputs.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from functools import partial
from pathlib import Path

import tracker_calibrated_open_vlm as replay
from tracker_screening import ANSWERS_SHA, ScreenedTracker

TAU = 0.20
CONTROLS = {
    "all": "2dabdbc0d146253e1224ba64ecc5aabbe3b635f37dfbd84f2b89bed745a08184",
    "reid2": "4cab781c49814c15e3793ccfce4c8d4b674c2aeacd0dd62acda4052a8345cb6f",
    "adaptive": "cee89b38b14403bbccb393d15f83bf85feba9e2fe1613ca8af58d7bc135e7079",
}


@dataclass(frozen=True)
class Policy:
    hysteresis: bool = False
    beam: bool = False
    fusion: bool = False
    recovery: bool = False
    joint: bool = False
    interframe_power: float = 0.0
    view_mode: str = "joint"

    def __post_init__(self):
        if self.view_mode not in ("joint", "original", "height") or (
            not self.joint and self.view_mode != "joint"
        ):
            raise ValueError("Screening the final view requires joint selection")
        if self.interframe_power not in (0, 0.125, 0.25, 0.5):
            raise ValueError("Unsupported interframe evidence power")


OFF = Policy()
DISPLAY = Policy(hysteresis=True, beam=True, recovery=True, joint=True)
FULL = Policy(hysteresis=True, beam=True, fusion=True, recovery=True, joint=True)
PRIMARY = {
    **{name: (name, OFF) for name in CONTROLS},
    **{
        name: ("all", Policy(**{name: True}))
        for name, enabled in asdict(FULL).items()
        if enabled is True
    },
    "display": ("all", DISPLAY),
    "full": ("all", FULL),
    "adaptive-display": ("adaptive", DISPLAY),
    "adaptive-full": ("adaptive", FULL),
    "reid2-display": ("reid2", DISPLAY),
    "reid2-full": ("reid2", FULL),
}


# Preserve the original three controls in each independently sealed panel.
INTERFRAME = {
    **{name: PRIMARY[name] for name in CONTROLS},
    **{
        f"{route}-{kind}": (route, replace(policy, interframe_power=0.25))
        for route in CONTROLS
        for kind, policy in (("between", OFF), ("between-display", DISPLAY), ("between-full", FULL))
    },
    "all-eighth": ("all", Policy(interframe_power=0.125)),
    "all-half": ("all", Policy(interframe_power=0.5)),
}
PRECISION = {
    **{name: PRIMARY[name] for name in CONTROLS},
    "full-no-joint": ("all", replace(FULL, joint=False)),
    "full-original-view": ("all", replace(FULL, view_mode="original")),
    "full-height": ("all", replace(FULL, view_mode="height")),
    "between-original-view": ("all", replace(FULL, view_mode="original", interframe_power=0.25)),
    "between-height": ("all", replace(FULL, view_mode="height", interframe_power=0.25)),
}
ARMS = PRIMARY | INTERFRAME | PRECISION
PANELS = {"primary": PRIMARY, "interframe": INTERFRAME, "precision": PRECISION, "all": ARMS}


def blend(local: float, remote: float) -> float:
    """Pool correlated observations once, in log LR space."""
    if not all(x > 0 and math.isfinite(x) for x in (local, remote)):
        raise ValueError("Likelihood ratios must be finite and positive")
    return math.exp(0.25 * math.log(local) + 0.75 * math.log(remote))


@dataclass(frozen=True)
class PathState:
    anchor: replay.Anchor
    color: str
    support: float
    strong: int


def advance(history, anchor, color, probability, appearance):
    """Each new observation has one best predecessor in a three-path beam."""
    candidates = [
        (previous.support * math.exp(-math.dist(previous.anchor.xy, anchor.xy)), previous)
        for previous in history
        if previous.anchor.tick == anchor.tick - 1
        and previous.color == color
        and math.dist(previous.anchor.xy, anchor.xy) <= 1.5
    ]
    support, path = max(candidates, key=lambda x: x[0], default=(0.0, None))
    streak = (path.strong if path else 0) + 1 if appearance >= 4 else 0
    return PathState(anchor, color, probability + 0.5 * support, streak)


class PolicyTracker(ScreenedTracker):
    def __init__(self, *args, policy=OFF, screening="all", **kwargs):
        super().__init__(*args, screening=screening, **kwargs)
        self.policy = policy
        self.history = []
        self.last_box = None
        self.deferred = False
        self.stats = self.log["policy"] = Counter()
        self.log["blends"] = []

    def _lr_vector(self, tick, obs):
        """Weighted per-frame evidence between periodic requests, including rollback.

        Read scores for this frame only. A merge of multiple views contributes
        one geometric mean. The frame with a request keeps the original temporary
        evidence, including for withheld pairs. Missing scores contribute no update.
        """
        lrs = super()._lr_vector(tick, obs)
        power = self.policy.interframe_power
        if (
            power
            and tick % self.n3["query_stride_ticks"]
            and self.target is not None
            and self.reference is not None
        ):
            for j, o in enumerate(obs):
                logs = [
                    math.log(value)
                    for member in o["members"]
                    if (value := self.reid.lr(self.case_id, tick, member)) is not None
                ]
                if logs:
                    lrs[j] = lrs.get(j, 1.0) * math.exp(power * sum(logs) / len(logs))
        return lrs

    def _accept(self, items, now):
        if not self.policy.fusion:
            return super()._accept(items, now)
        # A zero-latency answer may share the batch with its provisional score.
        instant = {(x["t_e"], x["members"]): x["lr"] for x in items if x.get("temp")}
        accepted = []
        for x in items:
            if not x.get("temp"):
                if x["t_a"] != now:
                    raise ValueError("Unexpected answer time")
                t, members = x["t_e"], x["members"]
                local = self.temp.get(t, {}).get(members, instant.get((t, members)))
                if local is not None:
                    combined = blend(local, x["lr"])
                    self.log["blends"].append([t, members, now, local, x["lr"], combined])
                    x = dict(x, lr=combined)
                    self.stats["pooled"] += 1
            accepted.append(x)
        return super()._accept(accepted, now)

    def _belief_step(self, tick, obs):
        asc, had, acquired = super()._belief_step(tick, obs)
        target = next((i for i, t in enumerate(had) if t.tid == self.target), None)
        self.current = (
            tick,
            tuple(asc["p_assign"][target]) if target is not None and not acquired else (),
        )
        return asc, had, acquired

    def _view(self, tick, obs, member):
        cam = member["camera_id"]
        lr = self.reid.lr(self.case_id, tick, member) or 1.0
        if not self.policy.joint:
            return 1.0, lr
        cur = replay.Anchor(tick, tuple(obs["xy"]), (cam,))
        topology = (
            replay.transition_weight(self.hops, self.last_box, cur, self.p["dt_s"])
            if self.last_box
            else 1
        )
        return lr**0.35 * topology**0.25 * (1.3 if self.active == cam else 1), lr

    def _select(self, tick, obs, probabilities):
        policy = self.policy
        options = []
        for j, (o, p) in enumerate(zip(obs, probabilities, strict=True)):
            anchor = replay.anchor_of(tick, o)
            views = [(self._view(tick, o, m), m) for m in o["members"]]
            (quality, appearance), member = max(views, key=lambda v: (v[0], v[1]["score"]))
            path = advance(self.history, anchor, o["color"], p, appearance)
            continuous = (
                self.last_box is not None
                and self.last_box.tick == tick - 1
                and math.dist(anchor.xy, self.last_box.xy) <= 1.0
                and self.active in anchor.cameras
            )
            threshold = self.p["tau_show"]
            if policy.hysteresis:
                if continuous and appearance >= 1:
                    threshold *= 0.6
                elif appearance < 0.5:
                    threshold *= 1.5
            recover = (
                policy.recovery
                and (self.lost >= 3 or continuous)
                and path.strong >= 2
                and p >= 0.04
            )
            weight = path.support if policy.beam else p
            options.append((weight * quality, -j, p >= threshold or recover, path, member))
        self.history = [x[3] for x in sorted(options, reverse=True)[:3]]
        ranked = sorted((x for x in options if x[2]), reverse=True)
        if not ranked:
            self.deferred = False
            return None, None
        best, index, _, path, member = ranked[0]
        if policy.beam and not self.deferred and len(ranked) > 1 and ranked[1][0] >= 0.85 * best:
            other = ranked[1][3]
            if math.dist(other.anchor.xy, path.anchor.xy) > 1.0:
                self.stats["deferred"] += 1
                self.deferred = True
                return None, None
        self.deferred = False
        j = -index
        if probabilities[j] < self.p["tau_show"]:
            self.stats["below_threshold"] += 1
            if self.lost >= 3:
                self.stats["recovered"] += 1
        return (j, probabilities[j]), member if policy.joint else None

    def _display_member(self, obs, preferred, dets):
        """Change only the view used to display the chosen person."""
        if self.policy.view_mode == "original":
            return None
        if self.policy.view_mode == "height":

            def detail(member):
                cam = member["camera_id"]
                box = dets[cam][int(member["detection_id"][1:]) - 1]["bbox"]
                return (box[3] - box[1]) * (1.25 if cam == self.active else 1)

            return max(obs["members"], key=detail)
        return preferred

    def _row(self, tick, obs, shown, events, dets):
        if not (
            self.policy.beam or self.policy.recovery or self.policy.joint or self.policy.hysteresis
        ):
            return super()._row(tick, obs, shown, events, dets)
        when, probabilities = self.current
        if when != tick:
            raise ValueError("Stale posterior")
        if probabilities and self.target is not None:
            before = shown
            shown, member = self._select(tick, obs, probabilities)
            if before != shown:
                self.stats["changed_person_or_display"] += 1
            if member is not None:
                member = self._display_member(obs[shown[0]], member, dets)
            if member is not None:
                obs = list(obs)
                obs[shown[0]] = dict(obs[shown[0]], members=[member])
        else:
            self.history = []
            self.deferred = False
        row = super()._row(tick, obs, shown, events, dets)
        if shown is not None and self.active is not None:
            self.last_box = replay.Anchor(tick, tuple(obs[shown[0]]["xy"]), (self.active,))
        return row

    def step3(self, tick, cands, dets, last_tick):
        row, belief = super().step3(tick, cands, dets, last_tick)
        self.prev_shown = row["tracking"]["box"] is not None
        return row, belief


def load_frozen(answers_path):
    bank = json.loads(replay.read_pinned(replay.PAIRS, replay.PAIRS_SHA))
    if (
        bank["gt_read"] is not False
        or Counter(p["set"] for p in bank["pairs"]) != replay.EXPECTED_PAIRS
    ):
        raise ValueError("Unexpected pair bank")
    queries, calibration = ([p for p in bank["pairs"] if p["set"] == k] for k in ("E", "K"))
    answers = replay.parse_answers(replay.read_pinned(answers_path, ANSWERS_SHA), "qwen25vl")
    inputs = replay.N.load(replay.N.Pack(replay.PACK))
    families = sorted({m["family"] for m in inputs["cases"].values()})
    if (len(inputs["cases"]), len(families), sum(map(len, inputs["ticks"].values()))) != (
        28,
        16,
        7058,
    ):
        raise ValueError("Unexpected replay pack")
    if answers.keys() != {q["pair_id"] for q in bank["pairs"]} or any(
        inputs["cases"][q["case_id"]]["family"] != q["family"] for q in bank["pairs"]
    ):
        raise ValueError("Answer coverage or family mismatch")
    tables = replay.fit_lofo(calibration, answers, families)
    lrs = replay.pair_lrs(queries, answers, tables)
    source = replay.AnswerCache(queries, answers, lrs, "qwen25vl", "measured", 1.0, "lr")
    if len(source.entries) != 1403 or any(
        not entry["valid"] or len(entry["latencies_s"]) != 1 for entry in source.entries.values()
    ):
        raise ValueError("Expected a single measured answer for every frozen E pair")
    reid = replay.N3L.ReidScores(replay.REID)
    if reid.sha256 != replay.REID_SHA:
        raise ValueError("Frozen appearance scores differ")
    hops = replay.camera_hops(json.loads(replay.read_pinned(replay.DT_GRAPH, replay.DT_GRAPH_SHA)))
    return inputs, source, reid, hops


def run(arm, *, answers, output):
    route, policy = ARMS[arm]
    inputs, source, reid, hops = load_frozen(answers)
    factory = partial(PolicyTracker, screening=route, policy=policy)
    result = replay.replay_arm(inputs, source, reid, "lr", TAU, hops, dt_factory=factory)
    rows = {cid: x["rows"] for cid, x in result.items()}
    digest = replay.sha(replay.N.dump_bytes(rows))
    if arm in CONTROLS and digest != CONTROLS[arm]:
        raise ValueError(f"Display mismatch {arm}: {digest}")
    counts = Counter()
    stats = Counter()
    timings = {}
    for cid, x in result.items():
        log = x["log"]
        stats.update(log["policy"])
        service = []
        for q in log["queries"]:
            if q["status"] == "TOO_SMALL":
                continue
            counts[q["status"] if q["selected"] else "WITHHELD"] += 1
            if q["selected"] and q["status"] != "NOT_CACHED":
                answer = source.lookup(cid, q["t_e"], tuple(q["members"]))
                service.append(max(answer["latencies_s"]))
        timings[cid] = dict(
            service=service, adoption=[(a["at"] - a["t_e"]) / 5 for a in log["accepted"]]
        )
    raw = replay.N.dump_bytes(
        dict(rows=rows, timings=timings, logs={k: x["log"] for k, x in result.items()})
    )
    with (output / f"{arm}.json.gz").open("xb") as fh:
        fh.write(gzip.compress(raw, compresslevel=3, mtime=0))
    print(arm, digest, counts, stats, flush=True)
    return dict(
        arm=arm,
        route=route,
        policy=asdict(policy),
        counts=dict(counts),
        stats=dict(stats),
        rows_sha256=digest,
        data_sha256=replay.sha(raw),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--panel", choices=tuple(PANELS), default="primary")
    parser.add_argument("--workers", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    worker = partial(run, answers=args.answers, output=args.output)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        records = list(pool.map(worker, PANELS[args.panel]))
    manifest = dict(
        gt_read=False,
        panel=args.panel,
        driver_sha256=replay.sha(Path(__file__).read_bytes()),
        tau=TAU,
        answers=ANSWERS_SHA,
        pairs=replay.PAIRS_SHA,
        reid=replay.REID_SHA,
        graph=replay.DT_GRAPH_SHA,
        pack=replay.N.PACK_MANIFEST_SHA,
        arms=records,
    )
    (args.output / "manifest.json").write_bytes(replay.N.dump_bytes(manifest))


if __name__ == "__main__":
    main()
