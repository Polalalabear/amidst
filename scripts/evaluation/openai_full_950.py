"""OpenAI low-detail E/K collection and offline replay. See #950 runbook."""

import argparse
import dataclasses
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PINS = {
    "tracker_propb_lowlat_vlm": "d6247461da25383e5892757c0d5d2f8675e32995c2be2f6d6bcf1ea203b69ba7",
    "tracker_calibrated_open_vlm":
        "15ca2ea83bc57687b90e7c6d7a0068f92b8694facdbc13dcefc95bc3d13bd2d6",
}
HEALTH_CHECK_PAIRS = 3


def pinned(folder, name):
    path = folder / (name + ".py")
    if hashlib.sha256(path.read_bytes()).hexdigest() != PINS[name]:
        raise ValueError("dependency hash mismatch")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def health_check_ids(pairs, records, pilot_ids):
    reused = pilot_ids | {key for key, row in records.items() if row.get("reused_937")}
    fresh = [pair["pair_id"] for pair in pairs if pair["pair_id"] not in reused]
    if len(fresh) < HEALTH_CHECK_PAIRS:
        raise ValueError("fewer than three fresh health-check pairs")
    return fresh[:HEALTH_CHECK_PAIRS]


def valid_answer(p, v, row):
    """Shared per-row check for a VALID answer: model, detail, choice, clock, probability."""
    latency = v.number(row.get("api_s"))
    if (
        latency is None
        or latency < 0
        or row["answer"] not in v.RAW_LR
        or row["model"] != p.MODEL
        or row["detail"] != p.DETAIL
    ):
        raise ValueError("invalid model, choice or clock")
    prob = p.N5.p_same_of(row["answer"], row["confidence"])
    if v.probability(prob) is None or prob != row["p_same"]:
        raise ValueError("inconsistent probability")
    return v.Answer(row["answer"], prob, latency)


def pending_health(ids, records, check):
    """`check(row)` is the scorer's valid_answer; a failure keeps the batch closed."""
    for key in ids:
        if key not in records:
            continue
        try:
            if records[key]["status"] != "VALID":
                raise ValueError("status is not VALID")
            check(records[key])
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(
                f"fresh health check failed for {key} ({error}); preserve this run and its ledger"
            ) from error
    return [key for key in ids if key not in records]


def collect(p, v, evidence, out, send, limit):
    import fcntl

    with (evidence / ".openai-full-950-collect.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError("another #950 collection is active in this evidence directory") from error
        out.mkdir(parents=True, exist_ok=True)
        collect_locked(p, v, evidence, out, send, limit)


def collect_locked(p, v, evidence, out, send, limit):
    from amidst.q1q5 import api_budget as ab

    pairs = json.loads(
        v.read_pinned(evidence / "tracker-n5-cloud-20261201/r1/pairs.json", v.PAIRS_SHA)
    )["pairs"]
    fp = p.config_fingerprint(p.MODEL, p.DETAIL, 300, "low")
    dest = out / "answers.jsonl"
    crops = p.N5.Crops(evidence, ROOT / "report/tracker/data/n6/frames.json")
    cached = p.load_answers(
        evidence / "tracker-propb-20261205/answers.jsonl",
        reader="openai",
        config_fp=fp,
        pairs=pairs,
    )
    pilot_ids = {key for key, row in cached.items() if row["status"] == "VALID"}
    if not dest.exists():
        verified = []
        for pair in pairs:
            row = cached.get(pair["pair_id"])
            if row and row["status"] == "VALID":
                pic, a, b = p.picture_order0(crops, pair)
                if row["image_sha256"] != p.sha(pic) or row["frames_sha256"] != {"a": a, "b": b}:
                    raise ValueError("pilot input changed")
                verified.append(json.dumps(dict(row, reused_937=True)))
        with dest.open("x") as f:
            for line in verified:
                print(line, file=f)
    done = p.load_answers(dest, reader="openai", config_fp=fp, pairs=pairs)
    health_ids = health_check_ids(pairs, done, pilot_ids)
    check = lambda row: valid_answer(p, v, row)
    if send:
        missing_health = pending_health(health_ids, done, check)
        if missing_health and limit != HEALTH_CHECK_PAIRS:
            raise ValueError("complete the fresh health check with ask --limit 3 before batch collection")
        if not missing_health and limit == HEALTH_CHECK_PAIRS:
            print("The three fresh health checks already passed.")
            return
    remaining = len(pairs) - len(done)
    if not remaining:
        print("All pair IDs recorded. Inspect status before scoring.")
        return
    p.dump(out / "pairs.json", {"pairs": pairs})
    previous = p.N5.cumulative_since_baseline(evidence, exclude=out)["current_usd_exact"]
    cap = p.runtime_cap(previous, 5.0)
    cfg = dataclasses.replace(p.guard_config(cap), max_calls_per_day=1800)
    guard = ab.ApiGuard(cfg, usage_dir=out / "ledger")
    spent = sum(r.get("est_cost_usd") or 0 for r in guard._rows() if r.get("outcome") != "DENIED")
    estimate = ab.estimate_run(
        questions=remaining,
        model=p.MODEL,
        avg_prompt_tokens=400,
        avg_output_tokens=300,
        prices=cfg.prices,
        config=cfg,
    )
    record = dict(previous=previous, spent=spent, cap=cap, cached=len(done), estimate=estimate)
    print(json.dumps(record), flush=True)
    p.dump(out / f"dry-{len(done)}.json", record)
    if estimate["would_exceed"] or spent + estimate["est_total_usd"] > cap:
        raise ValueError("budget precheck failed")
    if send:
        schema = ROOT / "docs/contracts/schemas/q-core.agent-decision.v1.schema.json"
        if not json.loads(schema.read_bytes())["$defs"]["response"]:
            raise ValueError("missing response contract")

        stop = p.N5.SendGate()
        reader = p.openai_reader(guard, retries=0, stop=stop)
        def send_pairs(count, workers):
            result = p.ask(
                out, crops, reader, reader_name="openai", cfg_fp=fp,
                limit=count, workers=workers, stop=stop,
            )
            print(result)
            if result["stopped"]:
                raise RuntimeError(result["stopped"])

        if not missing_health:
            send_pairs(limit, workers=3)
            return
        for key in missing_health:
            send_pairs(1, workers=1)
            checked = p.load_answers(dest, reader="openai", config_fp=fp, pairs=pairs)
            if key in pending_health(health_ids, checked, check):
                raise RuntimeError(f"fresh health check did not record {key}")
        print("Three fresh health checks passed.")


def checked_answers(p, v, pairs, path):
    """Bind every response to the frozen pair, model configuration and observed clock."""
    expected = {x["pair_id"]: x for x in pairs}
    fp = p.config_fingerprint(p.MODEL, p.DETAIL, 300, "low")
    answers, records = {}, {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        key = row["pair_id"]
        if key in records or key not in expected:
            raise ValueError("duplicate or foreign pair")
        if (
            row["reader"] != "openai"
            or row["config_fp"] != fp
            or row["pair_fp"] != p.N5.pair_fp(expected[key])
            or row["order"] != 0
        ):
            raise ValueError("wrong pair or request configuration")
        records[key] = row
        if row["status"] != "VALID":
            answers[key] = v.Answer(None, None, None)
            continue
        answers[key] = valid_answer(p, v, row)
    if records.keys() != expected.keys():
        raise ValueError("incomplete E/K coverage")
    return answers, records


def replay(p, v, evidence, out, case_id=None):
    from collections import Counter

    v.ROOT, v.EVIDENCE = ROOT, evidence
    v.PACK = evidence / "e8-pack-20261128/pack"
    pairs = json.loads(
        v.read_pinned(evidence / "tracker-n5-cloud-20261201/r1/pairs.json", v.PAIRS_SHA)
    )["pairs"]
    if Counter(x["set"] for x in pairs) != v.EXPECTED_PAIRS:
        raise ValueError("unexpected E/K split")
    path = out / "answers.jsonl"
    answers, records = checked_answers(p, v, pairs, path)
    pack = v.N.Pack(v.PACK)
    inp = v.N.load(pack)
    families = sorted({m["family"] for m in inp["cases"].values()})
    if (len(families), len(inp["cases"]), sum(map(len, inp["ticks"].values()))) != (16, 28, 7058):
        raise ValueError("unexpected replay scope")
    if any(inp["cases"][x["case_id"]]["family"] != x["family"] for x in pairs):
        raise ValueError("family mismatch")
    e, k = ([x for x in pairs if x["set"] == part] for part in ("E", "K"))
    folds = v.fit_lofo(k, answers, families)
    lrs = v.pair_lrs(e, answers, folds)
    reid = v.N3L.ReidScores(evidence / "tracker-n6-20261130/scores.json")
    if reid.sha256 != v.REID_SHA:
        raise ValueError("wrong Re-ID scores")
    graph = ROOT / "configs/q1q5/graphs/r004/camera_graph_v3_1.json"
    hops = v.camera_hops(json.loads(v.read_pinned(graph, v.DT_GRAPH_SHA)))
    detail = dict(e=e, k=k, answers=answers, records=records, folds=folds, lrs=lrs)
    if case_id is not None:
        if case_id not in inp["cases"]:
            raise ValueError(f"unknown replay case: {case_id}")
        meta = inp["cases"][case_id]
        b1_raw = pack.read(meta["b1_frozen"])
        tick_us = json.loads(b1_raw)["tick_us"]
        if tick_us != 200_000 or round(v.N.PARAMS["dt_s"] * 1_000_000) != tick_us:
            raise ValueError("replay and source clocks disagree")
        detail["clock"] = dict(
            id=f"live-{case_id}-5hz-v1", tick_us=tick_us,
            case_inputs=meta["inputs"],
            b1_rows_source_sha256=v.sha(b1_raw),
            replay_observations_sha256=v.sha(pack.read(meta["ticks"])),
        )
        for key in ("cases", "ticks", "b1"):
            inp[key] = {case_id: inp[key][case_id]}

    rows, traces = {}, {}
    for kind, field, prior in (
        ("raw", "lr_raw", None),
        ("calibrated", "lr", None),
        ("calibrated-dt", "lr", hops),
    ):
        source = v.AnswerCache(e, answers, lrs, p.MODEL, "measured", 1.0, field)
        for tau in v.TAUS:
            name = f"{kind}-tau{tau:g}"
            result = v.replay_arm(inp, source, reid, field, tau, prior)
            rows[name] = {cid: item["rows"] for cid, item in result.items()}
            traces[name] = dict(
                queries=v.N3.query_counts(result),
                rows_sha256={cid: v.sha(v.N.dump_bytes(r)) for cid, r in rows[name].items()},
            )
            print("replayed", name, flush=True)
    return rows, traces, detail


def score(p, v, evidence, out, output):
    from collections import Counter

    rows, traces, detail = replay(p, v, evidence, out)
    e, k, answers, records, folds, lrs = (
        detail[key] for key in ("e", "k", "answers", "records", "folds", "lrs")
    )
    path = out / "answers.jsonl"
    # Only the scorer opens evaluation labels, after all decisions are frozen.
    summary = v.score_main(rows, e, answers, lrs)
    splits = {}
    for label, group in (("E", e), ("K", k)):
        subset = [records[x["pair_id"]] for x in group]
        times = sorted(r["api_s"] for r in subset if r["status"] == "VALID")
        splits[label] = dict(
            n=len(group),
            status=dict(Counter(r["status"] for r in subset)),
            choices=dict(Counter(r.get("answer") or "INVALID" for r in subset)),
            reused=sum(bool(r.get("reused_937")) for r in subset),
            p50_s=v.quantile(times, 0.5),
            p95_s=v.quantile(times, 0.95),
            answer_cost_usd=round(sum(r.get("cost_usd") or 0 for r in subset), 8),
        )
    summary.update(
        model=p.MODEL,
        identity="UNCONFIRMED",
        splits=splits,
        traces=traces,
        answers_sha256=v.sha(path.read_bytes()),
        pairs_sha256=v.PAIRS_SHA,
        reid_sha256=v.REID_SHA,
        graph_sha256=v.DT_GRAPH_SHA,
        dependencies=PINS,
        calibration=folds,
    )
    with output.open("x", encoding="utf-8") as dst:
        dst.write(json.dumps(summary, indent=1, sort_keys=True, allow_nan=False, ensure_ascii=False) + "\n")


def export_case(p, v, evidence, out, case_id, output):
    """Write a read-only inference-side handoff with the scorer kept outside this path."""
    rows, traces, detail = replay(p, v, evidence, out, case_id)
    clock = detail["clock"]
    payload = {
        "schema": "amidst.tracker-openai-full-950.replay.v1",
        "case_id": case_id,
        "clock_id": clock["id"],
        "tick_us": clock["tick_us"],
        "tick_s": v.N.PARAMS["dt_s"],
        "tick_origin": "source_segment_start",
        "identity": "UNCONFIRMED",
        "latency_mode": "measured",
        "timing_source": "recorded_api_response_on_offline_replay",
        "model": p.MODEL,
        "sources": {
            "answers_sha256": v.sha((out / "answers.jsonl").read_bytes()),
            "pairs_sha256": v.PAIRS_SHA,
            "reid_sha256": v.REID_SHA,
            "dt_graph_sha256": v.DT_GRAPH_SHA,
            "b1_graph_sha256": v.sha(v.N.B1_GRAPH.read_bytes()),
            "pack_manifest_sha256": v.N.PACK_MANIFEST_SHA,
            "replay_script_sha256": v.sha(Path(__file__).read_bytes()),
            "case_inputs": clock["case_inputs"],
            "b1_rows_source_sha256": clock["b1_rows_source_sha256"],
            "replay_observations_sha256": clock["replay_observations_sha256"],
            "dependencies": PINS,
        },
        "arms": {
            name: {
                "parameters": {
                    "tau_show": float(name.rsplit("tau", 1)[1]),
                    "dt_prior": name.startswith("calibrated-dt"),
                    "lr_field": "lr_raw" if name.startswith("raw") else "lr",
                },
                "rows": case_rows[case_id],
                "rows_sha256": traces[name]["rows_sha256"][case_id],
            }
            for name, case_rows in rows.items()
        },
    }
    with output.open("xb") as dst:
        dst.write(v.N.dump_bytes(payload))
    return payload


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["dry", "ask", "score", "export"])
    ap.add_argument("--deps", type=Path, required=True)
    ap.add_argument("--evidence", type=Path, required=True)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--case-id")
    ap.add_argument("--output", type=Path)
    ap.add_argument("--run-id")
    args = ap.parse_args()
    if args.action == "export" and (args.case_id is None or args.output is None):
        ap.error("export requires --case-id and --output")
    if args.action != "export" and args.case_id is not None:
        ap.error("--case-id is for export only")
    if args.action not in ("score", "export") and args.output is not None:
        ap.error("--output is for score and export only")
    if args.run_id and not all(c.isascii() and (c.isalnum() or c in "-_") for c in args.run_id):
        ap.error("--run-id uses only ASCII letters, numbers, hyphens, or underscores")
    p, v = [pinned(args.deps, name) for name in PINS]
    run_name = "openai-full-950" if not args.run_id else f"openai-full-950-{args.run_id}"
    out = args.evidence / run_name
    if args.action == "score":
        output = args.output or out / "summary.json"
        if output.exists():
            ap.error("score output already exists; select a fresh --output path")
        score(p, v, args.evidence, out, output)
    elif args.action == "export":
        export_case(p, v, args.evidence, out, args.case_id, args.output)
    else:
        collect(p, v, args.evidence, out, args.action == "ask", args.limit)


if __name__ == "__main__":
    main()
