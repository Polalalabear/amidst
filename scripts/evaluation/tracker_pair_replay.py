"""Reconstruct 5 Hz display traces before opening the scorer or any evaluation labels."""

import argparse
import functools
import gzip
import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path

import tracker_calibrated_open_vlm as v
from tracker_pair_gpu import CONTEXT_SHA, MODELS, PAIR_SHA
from tracker_pair_inputs import items
from tracker_screening import ScreenedTracker

BANK = v.EVIDENCE / "tracker-open-vlm-full-20261205"
HISTORIC_SHA = "f513440abc4fbd8d235c81163af5eeecbaaae8a697abeac0133f05912bc73dea"


def distribution(x):
    vals = sorted(x)
    if not vals:
        return dict(n=0, p50=None, p95=None)
    return dict(
        n=len(vals),
        p50=round(statistics.median(vals), 6),
        p95=round(vals[math.ceil(0.95 * len(vals)) - 1], 6),
    )


def validated(rows, entries):
    answers = {}
    if len(entries) != len(rows):
        raise ValueError("incomplete output")
    for i, (row, entry) in enumerate(zip(rows, entries, strict=True)):
        x, t = row["value"], row["seconds"]
        if row["i"] != i or not math.isfinite(x) or not math.isfinite(t) or t <= 0:
            raise ValueError(f"invalid pair output {i}")
        # Calibration depends only on rank and ties. Keep raw log-odds to avoid saturated ties.
        answers[entry["pair_id"]] = v.Answer(None, x, t)
    if len(answers) != len(rows):
        raise ValueError("duplicate pair IDs")
    return answers


REVISIONS = {
    "siglip2": "75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2",
    "embed": "9f2f7e710d6d81056aa5c0a4f04764fec6bb7bda",
    "rank": "4bd860ac4f15ad1897a214615cccc700f8f71818",
    "vl35": "15852e8c16360a2fea060d615a32b45270f8a8fc",
    "space": "15852e8c16360a2fea060d615a32b45270f8a8fc",
    "space4": "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
}
# The initial four runs precede the optional relative-geometry prompt.
IMAGE_ONLY_SHA = "b16fe3cc43ad15d1352b89a411a0c9928943111be7c8aaa2b66249db4231c4b1"


def verify_source(key, meta):
    current = v.sha(Path(__file__).with_name("tracker_pair_gpu.py").read_bytes())
    approved = {current}
    if key != "space4":
        approved.add("c717e3e5adde3aa520f434d99a7e94443242eea4d80c2b4340742176c7e6b7ac")
    if key not in ("space", "space4"):
        approved.add(IMAGE_ONLY_SHA)
    elif key == "space":
        approved.add("5424a0a8164668d33b601458bbf76c57a7dcaf3ed6e4462a281e783af5f8de67")
    if (
        meta["code"] not in approved
        or meta["revision"] != REVISIONS[key]
        or meta["dtype"] != "fp16"
        or meta["warmup"] != 5
        or not re.fullmatch("[0-9a-f]{64}", meta["sha256"])
        or meta.get("context") != (CONTEXT_SHA if key in ("space", "space4") else None)
    ):
        raise ValueError("unexpected version or prompt")


def read(key, folder):
    if key == "historic":
        raw = v.read_pinned(BANK / "colab_outputs/qwen25vl_full_answers.jsonl", HISTORIC_SHA)
        return v.parse_answers(raw, "qwen25vl"), dict(sha256=HISTORIC_SHA)
    meta = json.loads((folder / f"{key}.json").read_bytes())
    verify_source(key, meta)
    if (meta["archive"], meta["key"], meta["repo"], meta["n"], meta["batch"]) != (
        PAIR_SHA,
        key,
        MODELS[key],
        1792,
        1,
    ):
        raise ValueError("incompatible inference provenance")
    raw = v.read_pinned(folder / f"{key}.jsonl", meta["sha256"])
    return validated([json.loads(line) for line in raw.splitlines()], items(BANK)), meta


def filtered_folds(k, answers, families, entries):
    """Exclude exact E JPEG matches from training in the affected fold only."""
    hashes = {r["pair_id"]: r["image_sha256"] for r in entries}
    folds = {}
    for family in families:
        held = {r["image_sha256"] for r in entries if r["set"] == "E" and r["family"] == family}
        train = [r for r in k if hashes[r["pair_id"]] not in held]
        folds.update(v.fit_lofo(train, answers, [family]))
    return folds


def prepare(key, folder, purged=False):
    pairs = json.loads(v.read_pinned(v.PAIRS, v.PAIRS_SHA))
    if (
        pairs["gt_read"] is not False
        or Counter(p["set"] for p in pairs["pairs"]) != v.EXPECTED_PAIRS
    ):
        raise ValueError("invalid inference bank")
    answers, meta = read(key, folder)
    if set(answers) != {p["pair_id"] for p in pairs["pairs"]}:
        raise ValueError("pair IDs drifted")
    e, k = ([p for p in pairs["pairs"] if p["set"] == s] for s in ("E", "K"))
    inp = v.N.load(v.N.Pack(v.PACK))
    families = sorted({r["family"] for r in inp["cases"].values()})
    if len(families) != 16 or any(
        inp["cases"][p["case_id"]]["family"] != p["family"] for p in e + k
    ):
        raise ValueError("unexpected families")
    folds = (
        filtered_folds(k, answers, families, items(BANK))
        if purged
        else v.fit_lofo(k, answers, families)
    )
    reid = v.N3L.ReidScores(v.REID)
    if reid.sha256 != v.REID_SHA:
        raise ValueError("ReID scores drifted")
    hops = v.camera_hops(json.loads(v.read_pinned(v.DT_GRAPH, v.DT_GRAPH_SHA)))
    meta.update(
        calibration=v.sha(v.N.dump_bytes(folds)),
        pairs=v.PAIRS_SHA,
        graph=v.DT_GRAPH_SHA,
        pack=v.N.PACK_MANIFEST_SHA,
        reid=v.REID_SHA,
        bank_seconds=distribution(answers[p["pair_id"]].api_s for p in e),
    )
    return inp, reid, hops, e, answers, v.pair_lrs(e, answers, folds), meta


def latency_multiplier(speedup, policy, one_tick):
    """Vary service time only. The raw model receipt always retains measured time."""
    if not math.isfinite(speedup) or speedup < 1:
        raise ValueError("speedup must be finite and at least 1")
    if speedup != 1 and (one_tick or policy not in ("fusion", "balanced")):
        raise ValueError("scale measured service only for the original and balanced policies")
    return 1 / speedup


def run(folder, key, policy, tau, purged=False, one_tick=False, speedup=1.0):
    scale = latency_multiplier(speedup, policy, one_tick)
    inp, reid, hops, e, answers, lrs, meta = prepare(key, folder, purged)
    cache = v.AnswerCache(e, answers, lrs, key, "measured", scale, "lr")
    if one_tick:
        if policy != "balanced":
            raise ValueError("one-tick comparison uses balanced policy")
        for x in cache.entries.values():
            x["latencies_s"] = [0.2]
    if policy in ("local", "local-full"):
        cache.entries.clear()
    if policy in ("direct", "direct0"):
        reid = v.N3L.FixedReid(None)
    if policy in ("direct0", "fusion0"):
        for x in cache.entries.values():
            x["latencies_s"] = [0.0]
    factory = functools.partial(ScreenedTracker, screening="reid2") if policy == "top2" else None
    if policy in ("pool", "full", "local-full", "balanced"):
        from dataclasses import replace

        from tracker_evidence_policy import FULL, Policy, PolicyTracker

        settings = FULL if policy in ("full", "local-full") else Policy(fusion=True)
        if policy == "balanced":
            settings = replace(FULL, view_mode="original")
        factory = functools.partial(PolicyTracker, policy=settings)
    result = v.replay_arm(inp, cache, reid, "lr", tau, hops, dt_factory=factory)
    rows = {cid: r["rows"] for cid, r in result.items()}
    raw = v.N.dump_bytes(rows)
    times = []
    adoption = []
    status = Counter()
    for cid, r in result.items():
        for q in r["log"]["queries"]:
            state = q["status"] if q.get("selected", True) else "WITHHELD"
            if policy in ("local", "local-full") and state == "NOT_CACHED":
                state = "DISABLED"
            status[state] += 1
            if state in ("TOO_SMALL", "WITHHELD", "NOT_CACHED", "NO_ANSWER", "DISABLED"):
                continue
            times.extend(cache.lookup(cid, q["t_e"], tuple(q["members"]))["latencies_s"])
            if state == "ANSWERED":
                adoption.append((q["t_a"] - q["t_e"]) / 5)
    name = f"{key}-{policy}-{tau:.2f}" + ("-purged" if purged else "")
    if one_tick:
        name += "-one-tick"
    if speedup != 1:
        name += f"-speedup-{float(speedup)}"
    receipt = dict(
        model=key,
        policy=policy,
        tau=tau,
        inputs=meta,
        gt_read=False,
        purged=purged,
        one_tick=one_tick,
        speedup=speedup,
        display_sha256=v.sha(raw),
        service_s=distribution(times),
        acceptance_s=distribution(adoption),
        status=dict(status),
    )
    with (folder / (name + ".json.gz")).open("xb") as f:
        f.write(gzip.compress(raw, compresslevel=3, mtime=0))
    with (folder / (name + ".json")).open("x") as f:
        json.dump(receipt, f, sort_keys=True, indent=2)
    print(name, status, receipt["display_sha256"], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("key", choices=[*MODELS, "historic"])
    ap.add_argument(
        "policy",
        choices=[
            "local",
            "local-full",
            "balanced",
            "direct",
            "direct0",
            "fusion",
            "fusion0",
            "top2",
            "pool",
            "full",
        ],
    )
    ap.add_argument("--one-tick", action="store_true")
    ap.add_argument(
        "--speedup",
        type=float,
        default=1.0,
        help="Divide each measured service time by this factor for controlled replay.",
    )
    ap.add_argument("--purged", action="store_true")
    ap.add_argument("--tau", type=float, default=0.20)
    run(**vars(ap.parse_args()))
