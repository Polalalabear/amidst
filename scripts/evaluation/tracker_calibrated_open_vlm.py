"""Issue #941: calibrate open VLM answers on K, replay 28 segments, then score.

Requires full E/K JSONL from the Colab run. Scoring reads the pinned E3 rebuilt
and E6 original labels only after all six inference-side arms have completed.
Run from the clone with PYTHONPATH=src. No network or model calls are made.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from bisect import bisect_right
from collections import Counter, deque
from dataclasses import dataclass
from pathlib import Path

import tracker_n1 as N
import tracker_n3 as N3
import tracker_n3_reid as N3L
import tracker_n6_appearance as A

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "local/evidence"
PACK = EVIDENCE / "e8-pack-20261128/pack"
PAIRS = EVIDENCE / "tracker-n5-cloud-20261201/r1/pairs.json"
REID = EVIDENCE / "tracker-n6-20261130/scores.json"
DT_GRAPH = ROOT / "configs/q1q5/graphs/r004/camera_graph_v3_1.json"
PAIRS_SHA = "f8efd93e5d8c3a9582696343d656f42e90aa9766e8773fbeeb23b6907d6db048"
REID_SHA = "2d3bf1a61f91364ee21c3425024b3266d3655783e40e8e2b0124535cc977920d"
DT_GRAPH_SHA = "e250413a0d0a2aeb61bd98bb1763236b1e39127f919cee1ee3ca3bd906b78409"
N3L_REPORT_SHA = "2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13"
SCHEMA = "amidst.tracker-calibrated-open-vlm.v1"
EXPECTED_PAIRS = {"E": 1403, "K": 389}
N_FAMILIES, N_SEGMENTS, N_TICKS = 16, 28, 7058
TAUS = (0.5, 0.2)
RAW_LR = {"SAME": 5.0, "DIFFERENT": 0.2, "CANNOT_TELL": 1.0}
L4_160_SECONDS = {"vega-u": 0.11, "qwen25vl": 1.22}
K_LABEL = {"P1": True, "N1": False}
N_BINS = 5
DT_PARAMS = {
    "max_speed_mps": 2.5,
    "position_tol_m": 1.5,
    "excess_decay_m": 1.0,
    "floor": 0.05,
    "disconnected_weight": 0.25,
    "extra_hop_weight": 0.5,
    "anchor_min_p": 0.5,
}
METRICS = (
    "follow_pct",
    "wrong_pct_of_vis",
    "lost_pct_of_vis",
    "blind_fl_pct_of_blind",
    "total_err_pct_of_all",
)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_pinned(path: Path, expected: str) -> bytes:
    raw = path.read_bytes()
    if sha(raw) != expected:
        raise ValueError(f"SHA-256 mismatch for {path}")
    return raw


def number(value) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    return None


def probability(value) -> float | None:
    value = number(value)
    return value if value is not None and 0 <= value <= 1 else None


@dataclass(frozen=True)
class Answer:
    choice: str | None
    p_same: float | None
    api_s: float | None


def parse_answer(row: dict, model_name: str) -> Answer:
    latency = number(row.get("api_s"))
    if latency is not None and latency < 0:
        latency = None
    if row.get("status", "VALID") != "VALID":
        return Answer(None, None, latency)

    choice = row.get("answer")
    choice = choice if isinstance(choice, str) and choice in RAW_LR else None
    if model_name == "vega-u":
        if choice is None and row.get("abstain") is True:
            choice = "CANNOT_TELL"
        probs = row.get("probs")
        p_same = None
        if isinstance(probs, dict):
            ps, pd = probability(probs.get("SAME")), probability(probs.get("DIFFERENT"))
            if ps is not None and pd is not None and ps + pd > 0:
                p_same = ps / (ps + pd)
        return Answer(choice, p_same, latency)

    if model_name == "qwen25vl":
        conf = probability(row.get("confidence"))
        c = 0.75 if conf is None else max(conf, 0.5)
        p_same = {"SAME": c, "DIFFERENT": 1.0 - c, "CANNOT_TELL": 0.5}.get(choice)
        return Answer(choice, p_same, latency)
    raise ValueError(f"Unrecognized model {model_name}")


def parse_answers(raw: bytes, model_name: str) -> dict[str, Answer]:
    """The Colab Qwen notebook can append a successful retry after an error."""
    answers = {}
    for line_no, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("pair_id"), str)
            or not row["pair_id"]
        ):
            raise ValueError(f"Invalid pair_id on answer line {line_no}")
        pair_id = row["pair_id"]
        answer = parse_answer(row, model_name)
        previous = answers.get(pair_id)
        usable = answer.choice is not None or answer.p_same is not None
        if previous is not None and (previous.choice is not None or previous.p_same is not None):
            if usable and previous != answer:
                raise ValueError(f"Conflicting answers for {pair_id} on line {line_no}")
            continue
        answers[pair_id] = answer
    return answers


def quantile(sorted_values: list[float], q: float) -> float:
    """Linear interpolation at rank (n - 1)q, as in NumPy's default quantile."""
    rank = (len(sorted_values) - 1) * q
    i = int(rank)
    return sorted_values[i] + (rank - i) * (sorted_values[math.ceil(rank)] - sorted_values[i])


def fit_lofo(k_pairs: list[dict], answers: dict[str, Answer], families: list[str]) -> dict:
    """Fit only on K's P1/N1 scores. Ties go into the same bin, to the right of an edge."""
    scored_k = []
    for pair in k_pairs:
        if pair["set"] != "K" or pair.get("type") not in K_LABEL:
            raise ValueError("Calibration accepts only K pairs with P1/N1 labels")
        answer = answers.get(pair["pair_id"])
        if answer is not None and answer.p_same is not None:
            scored_k.append((pair["family"], answer.p_same, K_LABEL[pair["type"]]))

    tables = {}
    for held_out in sorted(families):
        train = [(fam, p, same) for fam, p, same in scored_k if fam != held_out]
        n_same = sum(same for _, _, same in train)
        n_diff = len(train) - n_same
        if not n_same or not n_diff:
            raise ValueError(
                f"No usable P1/N1 split for {held_out}: P1={n_same} N1={n_diff}. "
                "Check the Colab JSONL for valid confidence/probs fields."
            )
        values = sorted(p for _, p, _ in train)
        edges = [quantile(values, i / N_BINS) for i in range(1, N_BINS)]
        counts_same, counts_diff = [0] * N_BINS, [0] * N_BINS
        for _, p, same in train:
            (counts_same if same else counts_diff)[bisect_right(edges, p)] += 1
        lr = [
            min(20.0, max(0.05, ((s + 0.5) / (n_same + 2.5)) / ((d + 0.5) / (n_diff + 2.5))))
            for s, d in zip(counts_same, counts_diff, strict=True)
        ]
        tables[held_out] = {
            "edges": edges,
            "lr": lr,
            "counts_P1": counts_same,
            "counts_N1": counts_diff,
            "n_by_training_family": dict(sorted(Counter(f for f, _, _ in train).items())),
        }
    return tables


def pair_lrs(e_pairs: list[dict], answers: dict[str, Answer], tables: dict) -> dict:
    result = {}
    for pair in e_pairs:
        pair_id = pair["pair_id"]
        answer = answers[pair_id]
        table = tables[pair["family"]]
        calibrated = None
        if answer.p_same is not None:
            calibrated = table["lr"][bisect_right(table["edges"], answer.p_same)]
        result[pair_id] = {"lr_raw": RAW_LR.get(answer.choice), "lr": calibrated}
    return result


class AnswerCache:
    """Inference-only N3 cache, keyed by the exact frozen E observation members."""

    def __init__(self, e_pairs, answers, lrs, model_name, latency_mode, latency_scale, lr_field):
        self.entries = {}
        for p in e_pairs:
            pair_id = p["pair_id"]
            answer = answers[pair_id]
            latency = answer.api_s if latency_mode == "measured" else L4_160_SECONDS[model_name]
            key = (p["case_id"], p["tick"], tuple(sorted(p["members"])))
            if key in self.entries:
                raise ValueError(f"Duplicate E observation key {key}")
            scaled = None if latency is None else number(latency * latency_scale)
            self.entries[key] = {
                "valid": lrs[pair_id][lr_field] is not None,
                "latencies_s": [] if scaled is None else [scaled],
                "class": answer.choice,
                lr_field: lrs[pair_id][lr_field],
            }

    def lookup(self, case_id, tick, members):
        return self.entries.get((case_id, tick, members))


def camera_hops(graph: dict) -> dict:
    """Directed hop counts on camera_graph_v3_1, as in #922 / #940."""
    neighbors = {cam["camera_id"]: [] for cam in graph["cameras"]}
    for edge in graph["transitions"]:
        neighbors[edge["from_camera_id"]].append(edge["to_camera_id"])
    hops = {}
    for start in sorted(neighbors):
        visited, queue = {start: 0}, deque([start])
        while queue:
            camera = queue.popleft()
            for neighbor in neighbors[camera]:
                if neighbor not in visited:
                    visited[neighbor] = visited[camera] + 1
                    queue.append(neighbor)
        hops[start] = visited
    return hops


@dataclass(frozen=True)
class Anchor:
    tick: int
    xy: tuple[float, float]
    cameras: tuple[str, ...]


def anchor_of(tick: int, observation: dict) -> Anchor:
    return Anchor(
        tick, tuple(observation["xy"]), tuple(m["camera_id"] for m in observation["members"])
    )


def transition_weight(hops: dict, prev: Anchor, cur: Anchor, dt_s: float) -> float:
    if cur.tick <= prev.tick:
        return 1.0
    p = DT_PARAMS
    topo = max(
        1.0
        if a == b or a not in hops or b not in hops
        else (
            p["extra_hop_weight"] ** max(0, hops[a][b] - 1)
            if b in hops[a]
            else p["disconnected_weight"]
        )
        for a in prev.cameras
        for b in cur.cameras
    )
    elapsed = (cur.tick - prev.tick) * dt_s
    excess = max(
        0.0, math.dist(prev.xy, cur.xy) - p["position_tol_m"] - p["max_speed_mps"] * elapsed
    )
    return max(p["floor"], topo * math.exp(-excess / p["excess_decay_m"]))


class DTTracker(N3L.N3LTracker):
    """#940's online DT weighting. The anchor travels with the belief on rollback."""

    def __init__(self, *args, hops: dict, **kwargs):
        super().__init__(*args, **kwargs)
        self.hops, self.anchor = hops, None

    def _snapshot(self):
        return super()._snapshot(), self.anchor

    def _restore(self, snap):
        belief, self.anchor = snap
        super()._restore(belief)

    def _lr_vector(self, tick, obs):
        lrs = super()._lr_vector(tick, obs)
        if self.anchor is None:
            return lrs
        return {
            j: lrs.get(j, 1.0)
            * transition_weight(self.hops, self.anchor, anchor_of(tick, o), self.p["dt_s"])
            for j, o in enumerate(obs)
        }

    def _belief_step(self, tick, obs):
        asc, had, acquired = super()._belief_step(tick, obs)
        if acquired and obs:
            best = min(obs, key=lambda o: math.dist(o["xy"], self.acquire[1]))
            self.anchor = anchor_of(tick, best)
        elif obs:
            target = next((i for i, t in enumerate(had) if t.tid == self.target), None)
            if target is not None:
                scores = asc["p_assign"][target]
                j = max(range(len(scores)), key=scores.__getitem__)
                if scores[j] >= DT_PARAMS["anchor_min_p"]:
                    self.anchor = anchor_of(tick, obs[j])
        return asc, had, acquired


def replay_arm(
    inp: dict, source: AnswerCache, reid, lr_field: str, tau: float, hops: dict | None = None,
    *, dt_factory=None,
) -> dict:
    if dt_factory is not None and hops is None:
        raise ValueError("A custom DT tracker requires camera hops")
    tracker_type = N3L.N3LTracker if hops is None else (dt_factory or DTTracker)
    options = {} if hops is None else {"hops": hops}
    parameters = dict(N.PARAMS, tau_show=tau)
    out = {}
    for cid, meta in sorted(inp["cases"].items()):
        ticks, b1 = inp["ticks"][cid], inp["b1"][cid]
        tracker = tracker_type(
            cid,
            meta["cameras"],
            inp["graph"],
            N.first_acquire(b1),
            A.reference_of(b1),
            source,
            {"lr_field": lr_field},
            parameters,
            reid=reid,
            **options,
        )
        rows, beliefs = [], []
        last_tick = ticks[-1]["tick"]
        for r in ticks:
            row, belief = tracker.step3(r["tick"], r["cands"], r["dets"], last_tick)
            rows.append(row)
            beliefs.append(belief)
        bad = N.check_format(rows, b1, ticks, meta["cameras"], beliefs, parameters)
        if bad:
            raise ValueError(f"Replay format failure {cid}: {bad[:5]}")
        tracker.log["effective"] = tracker.effective()
        out[cid] = {"rows": rows, "log": tracker.log}
    bad = N3.check_causal(out) + N3L.check_a14(out, stack=False)
    if bad:
        raise ValueError(f"Replay causality/LR replacement failure: {bad[:5]}")
    return out


def percentages(c: dict) -> dict:
    def pct(n, d):
        return 100.0 * n / d if d else None

    return dict(
        zip(
            METRICS,
            (
                pct(c["correct"], c["visible"]),
                pct(c["wrong"], c["visible"]),
                pct(c["lost"], c["visible"]),
                pct(c["false_lock"], c["blind"]),
                pct(c["wrong"] + c["false_lock"], c["visible"] + c["blind"]),
            ),
            strict=True,
        )
    )


def paired_ci(scorer, cases: dict, arm: dict, base: dict) -> dict:
    clusters = {}
    for cid, meta in sorted(cases.items()):
        a, b = arm[cid], base[cid]
        if (a["visible"], a["blind"]) != (b["visible"], b["blind"]):
            raise ValueError(f"Scoring denominator mismatch for {cid}")
        counts = Counter({k: a[k] - b[k] for k in a})
        counts.update({"visible": a["visible"], "blind": a["blind"]})
        clusters.setdefault(meta["family"], Counter()).update(counts)

    def metric(sample, field):
        total = Counter()
        for c in sample:
            total.update(c)
        return percentages(total)[field]

    return {
        field: {
            "diff_pp": metric(clusters.values(), field),
            "ci95_pp": scorer.cluster_bootstrap(
                clusters, lambda sample, field=field: metric(sample, field)
            ),
        }
        for field in METRICS
    }


def score_main(rows_by_arm: dict, e_pairs: list[dict], answers: dict, lrs: dict) -> dict:
    """The sole scoring entry point. No scoring output is used by replay or calibration."""
    import tracker_n1_eval as N1E
    import tracker_n6_eval as N6E
    import tracker_stage0 as T

    pack = T.PinnedPack(PACK, T.PACK_MANIFEST_SHA)
    index = json.loads(
        T.read_pinned(PACK.parent / "mac_index.json", T.MAC_INDEX_SHA, "MAC_INDEX_PIN")
    )
    inp = T.load_inputs(
        pack,
        index,
        [
            EVIDENCE / "e3-gt-rebuilt-20261130",
            EVIDENCE / "e6-formal-20261127",
        ],
    )
    gt_source = T.check_gt_set(inp)
    T.check_tick_coverage(inp)
    scorer = T.load_scorer()
    regimes = T.regimes(inp)

    # Compare to the actual frozen N3-L 0.5 rows (#882), with original N5 latency.
    baseline_report = ROOT / "report/tracker/data/n3-l/arms_report.json"
    frozen = json.loads(read_pinned(baseline_report, N3L_REPORT_SHA))
    baseline_dir = EVIDENCE / "tracker-n3-reid-20261201/arms"
    n3l = N1E.load_rows(
        baseline_dir, {"arms": {"N3-L": frozen["arms"]["N3-L"]["cases"]}}, "N3-L", inp["cases"]
    )
    arms = {"B1": inp["b1"], "N3-L": n3l, **rows_by_arm}
    results = {}
    for name, rows in arms.items():
        if set(rows) != set(inp["cases"]) or any(
            [r["tick"] for r in rows[cid]] != [r["tick"] for r in inp["b1"][cid]]
            for cid in inp["cases"]
        ):
            raise ValueError(f"Invalid scoring tick coverage for {name}")
        scored = T.score_group(scorer, inp, rows, regimes)
        counts = N6E.error_counts(scorer, inp, rows, scored["classes"])
        for cid, c in counts["per_case"].items():
            c["blind"] = sum(cls in scorer.BLIND_CLASSES for cls in scored["classes"][cid].values())
            c["unknown"] = sum(
                cls in scorer.UNKNOWN_CLASSES for cls in scored["classes"][cid].values()
            )
        counts["total"]["blind"] = sum(c["blind"] for c in counts["per_case"].values())
        counts["total"]["unknown"] = sum(c["unknown"] for c in counts["per_case"].values())
        results[name] = {
            "metrics": percentages(counts["total"]),
            "ticks": counts["total"],
            "per_case_ticks": counts["per_case"],
        }
        if name == "B1":
            got = {k: scored["totals"][k] for k in T.E8_B1}
            if got != T.E8_B1:
                raise ValueError(f"B1 scoring totals differ: {got}")
            if gt_source == "rebuilt":
                f4 = EVIDENCE / "f4-658-20261122/report.json"
                f4_report = json.loads(T.read_pinned(f4, T.F4_REPORT_SHA, "F4_REPORT_PIN"))
                compared, bad = T.f4_case_differences(scored["per_case"], f4_report)
                if bad or compared != sum(
                    s == "rebuilt" for s in inp["gt_source_by_case"].values()
                ):
                    raise ValueError(f"Rebuilt GT scoring differs from F4: {bad}")

    for name, result in results.items():
        if name == "B1":
            continue
        result["verdict_vs_b1"] = N1E.verdict(result["ticks"], results["B1"]["ticks"])
        comparisons = ["B1"]
        if name != "N3-L":
            comparisons.append("N3-L")
            tau = name.split("tau")[-1]
            if name.startswith("calibrated"):
                comparisons.append(f"raw-tau{tau}")
            if name.startswith("calibrated-dt"):
                comparisons.append(f"calibrated-tau{tau}")
        result["comparisons"] = {
            ref: paired_ci(
                scorer, inp["cases"], result["per_case_ticks"], results[ref]["per_case_ticks"]
            )
            for ref in comparisons
        }

    # N5 convention: label the candidate crop (b) by its visible actor.
    actors = {cid: N6E.actors_by_tick(gt) for cid, gt in inp["gt"].items()}
    distributions = {
        key: {label: [] for label in ("T", "A", "B")} for key in ("p_same", "lr", "lr_raw")
    }
    for pair in e_pairs:
        b, pid = pair["b"], pair["pair_id"]
        label = N6E.label_of(scorer, actors[pair["case_id"]][b["tick"]], b["camera_id"], b["box"])
        if label not in distributions["p_same"]:
            continue
        for key, value in {"p_same": answers[pid].p_same, **lrs[pid]}.items():
            if value is not None:
                distributions[key][label].append(value)
    auc = {
        key: {
            "auc_T_vs_A": N6E.auc(values["T"], values["A"]),
            "auc_T_vs_B": N6E.auc(values["T"], values["B"]),
            "n_by_label": {label: len(scores) for label, scores in values.items()},
        }
        for key, values in distributions.items()
    }
    return {
        "arms": results,
        "e_set_auc": auc,
        "bootstrap": {
            "families": N_FAMILIES,
            "replicates": scorer.BOOT_N,
            "seed": scorer.BOOT_SEED,
        },
        "sources": {
            "gt_source": gt_source,
            "gt_list_sha256": inp["gt_list_sha256"],
            "mac_index_sha256": T.MAC_INDEX_SHA,
            "scorer_sha256": T.F4.SCORER_SHA,
            "n3l_arms_report_sha256": N3L_REPORT_SHA,
            "f4_report_sha256": T.F4_REPORT_SHA if gt_source == "rebuilt" else None,
        },
    }


def source_path(path: Path) -> str:
    path = path.absolute()
    if path.is_relative_to(ROOT):
        return path.relative_to(ROOT).as_posix()
    return path.name


def describe_latency(answers: dict, e_pairs: list[dict], lrs: dict, options) -> dict:
    e_ids = [p["pair_id"] for p in e_pairs]
    measured = sorted(answers[pid].api_s for pid in e_ids if answers[pid].api_s is not None)
    record = {
        "mode": options.latency_mode,
        "scale": options.latency_scale,
        "clock_s": N.PARAMS["dt_s"],
        "l4_160_p50_s": L4_160_SECONDS[options.model_name],
        "measured_e_n": len(measured),
        "measured_e_p50_s": quantile(measured, 0.5) if measured else None,
        "measured_e_p95_s": quantile(measured, 0.95) if measured else None,
    }
    for field in ("lr_raw", "lr"):
        usable = [pid for pid in e_ids if lrs[pid][field] is not None]
        effective = [
            (answers[pid].api_s if options.latency_mode == "measured" else record["l4_160_p50_s"])
            * options.latency_scale
            for pid in usable
            if options.latency_mode != "measured" or answers[pid].api_s is not None
        ]
        effective.sort()
        record[field] = {
            "n_with_score": len(usable),
            "n_with_score_and_latency": len(effective),
            "effective_p50_s": quantile(effective, 0.5) if effective else None,
            "effective_p95_s": quantile(effective, 0.95) if effective else None,
        }
    return record


def fmt(value, digits=2) -> str:
    return "無資料" if value is None else f"{value:.{digits}f}"


def render_report(summary: dict) -> str:
    latency = summary["latency"]
    evaluation = summary["scoring"]
    arms = evaluation["arms"]
    lines = [
        f"# #941｜{summary['model_name']} 自監督校準與閉迴路重播",
        "",
        "本次使用已產生的 Colab 回答在 Mac 離線重播，API 支出 USD 0。"
        "重播涵蓋同一套 28 段、16 個家族，追蹤身分維持 `UNCONFIRMED`。",
        "",
        "## 校準與延遲",
        "",
        "凍結 N5 E 集有 1,403 對，K 集有 389 對。每折用其餘 15 個家族的 "
        "P1／N1 自監督標籤與有效分數估計五個分位箱的似然比，"
        "對箱內計數加 0.5、對各類總數加 2.5，將 LR 限制在 [0.05, 20]。GT 僅用於後續評分。",
        "",
        "原始組將 SAME、DIFFERENT、CANNOT_TELL 分別映射至 5、0.2、1。"
        "各組沿用 N3-L 的暫時 re-ID 證據和晚到答案回溯。"
        "DT 組在相同架構上乘入鏡頭圖與速度的軟先驗，最低權重 0.05。公式與 160 對 L4 先導資料見 [#940](https://github.com/Polalalabear/amidst/pull/940)。",
        "",
        f"延遲模式 `{latency['mode']}`，倍率 {latency['scale']:g}。"
        f"E 集實測延遲中位數／P95 為 {fmt(latency['measured_e_p50_s'], 3)}／"
        f"{fmt(latency['measured_e_p95_s'], 3)} 秒（{latency['measured_e_n']} 對）。"
        " `l4_160` 使用 160 對 L4 先導實測的模型中位數作為固定延遲。",
        "",
        "| 組別 | E 集有分數 | E 集有分數及重播延遲 | 重播延遲中位數／P95（秒） |",
        "| --- | ---: | ---: | ---: |",
    ]
    for label, field in (("原始", "lr_raw"), ("校準", "lr")):
        d = latency[field]
        lines.append(
            f"| {label} | {d['n_with_score']} | {d['n_with_score_and_latency']} | "
            f"{fmt(d['effective_p50_s'], 3)}／{fmt(d['effective_p95_s'], 3)} |"
        )
    lines += [
        "",
        "## 28 段結果",
        "",
        "跟對、錯人（含錯鏡）與失聯以目標可見 tick 為分母。"
        "盲區誤鎖以目標全鏡頭不可見的 tick 為分母。"
        "全片總錯鎖以有 GT 判定的 tick 為分母，分子為錯人、錯鏡及盲區誤鎖。"
        "N3-L 基準為 #882 凍結的 `tau=0.5` 組，沿用其原始 N5 延遲。",
        "",
        "| 組別 | 跟對 % | 錯人 % | 失聯 % | 盲區誤鎖 % | 全片總錯鎖 % | C1–C5 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for name, arm in arms.items():
        verdict = arm.get("verdict_vs_b1", {}).get("verdict", "基準")
        cells = [name, *(fmt(arm["metrics"][k]) for k in METRICS), verdict]
        lines.append("| " + " | ".join(cells) + " |")

    metrics_zh = ("跟對", "錯人", "失聯", "盲區誤鎖", "全片總錯鎖")
    lines += [
        "",
        "## 配對比較",
        "",
        f"以 {evaluation['bootstrap']['families']} 個家族為單位配對重抽樣。"
        "每格為百分點差及其 95% 信賴區間。",
        "",
        "| 組別 | 對照 | " + " | ".join(metrics_zh) + " |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, arm in arms.items():
        for ref, metrics in arm.get("comparisons", {}).items():
            cells = [name, ref]
            for field in METRICS:
                point, ci = metrics[field]["diff_pp"], metrics[field]["ci95_pp"]
                interval = "無資料" if ci is None else f"[{fmt(ci[0])}, {fmt(ci[1])}]"
                cells.append(f"{fmt(point)} {interval}")
            lines.append("| " + " | ".join(cells) + " |")

    lines += [
        "",
        "## E 集排序鑑別力",
        "",
        "評分端依 N5 規則為候選裁切圖配對 T、A、B。各列只計入對應分數可用的 E 對，平手計半。",
        "",
        "| 分數 | AUC T 對 A | AUC T 對 B | T／A／B 對數 |",
        "| --- | ---: | ---: | ---: |",
    ]
    for key, label in (("p_same", "連續 P(SAME)"), ("lr", "校準 LR"), ("lr_raw", "離散原始 LR")):
        a = evaluation["e_set_auc"][key]
        counts = "／".join(str(a["n_by_label"][actor]) for actor in ("T", "A", "B"))
        lines.append(
            f"| {label} | {fmt(a['auc_T_vs_A'], 4)} | {fmt(a['auc_T_vs_B'], 4)} | {counts} |"
        )
    lines += ["", "各門檻的逐項判定、查詢覆蓋、校準折與 SHA-256 收據記於 `summary.json`。", ""]
    return "\n".join(lines)


def write_outputs(summary: dict, out_dir: Path, doc_path: Path) -> None:
    summary_path, manifest_path = out_dir / "summary.json", out_dir / "MANIFEST.md"
    outputs = (summary_path, manifest_path, doc_path)
    if len({p.resolve() for p in outputs}) != len(outputs):
        raise ValueError("Output paths must be distinct")
    for path in outputs:
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"Choose a fresh output path: {path}")
    result_bytes = (
        json.dumps(summary, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode()
    doc_bytes = render_report(summary).encode()
    lines = [
        "# #941 產物清單",
        "",
        "| 產物 | 大小（bytes） | SHA-256 |",
        "| --- | ---: | --- |",
        f"| `summary.json` | {len(result_bytes)} | `{sha(result_bytes)}` |",
        f"| `{source_path(doc_path)}` | {len(doc_bytes)} | `{sha(doc_bytes)}` |",
        "",
        "輸入的 SHA-256 與評分來源記於 `summary.json`。",
        "",
    ]
    for path, payload in (
        (summary_path, result_bytes),
        (doc_path, doc_bytes),
        (manifest_path, "\n".join(lines).encode()),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as out:
            out.write(payload)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--model-name", choices=tuple(L4_160_SECONDS), required=True)
    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Fresh destination for summary.json and MANIFEST.md",
    )
    parser.add_argument(
        "--doc",
        type=Path,
        required=True,
        help="Fresh destination for the Traditional Chinese report",
    )
    parser.add_argument("--latency-mode", choices=("measured", "l4_160"), default="measured")
    parser.add_argument(
        "--latency-scale",
        type=float,
        default=1.0,
        help="Positive multiplier on the selected latency",
    )
    args = parser.parse_args(argv)
    if not math.isfinite(args.latency_scale) or args.latency_scale <= 0:
        parser.error("--latency-scale must be finite and positive")

    try:
        run(args)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")
    return 0


def run(args) -> None:
    pairs = json.loads(read_pinned(PAIRS, PAIRS_SHA))
    if (
        pairs.get("gt_read") is not False
        or pairs.get("schema") != "amidst.tracker-n5-cloud.v1.pairs"
    ):
        raise ValueError("Expected frozen inference-side N5 pairs")
    if Counter(p["set"] for p in pairs["pairs"]) != EXPECTED_PAIRS:
        raise ValueError("Frozen N5 E/K counts differ")
    e_pairs = [p for p in pairs["pairs"] if p["set"] == "E"]
    k_pairs = [p for p in pairs["pairs"] if p["set"] == "K"]
    raw_answers = args.answers.read_bytes()
    answers = parse_answers(raw_answers, args.model_name)
    pair_ids = {p["pair_id"] for p in pairs["pairs"]}
    missing, extra = pair_ids - answers.keys(), answers.keys() - pair_ids
    if missing or extra:
        raise ValueError(
            f"Expected all {len(pair_ids)} frozen E/K IDs. "
            f"Missing {len(missing)} ({sorted(missing)[:3]}), "
            f"extra {len(extra)} ({sorted(extra)[:3]})."
        )
    inp = N.load(N.Pack(PACK))
    families = sorted({meta["family"] for meta in inp["cases"].values()})
    n_ticks = sum(len(rows) for rows in inp["ticks"].values())
    if (len(inp["cases"]), len(families), n_ticks) != (N_SEGMENTS, N_FAMILIES, N_TICKS):
        raise ValueError("Frozen 28-segment replay scope differs")
    for p in pairs["pairs"]:
        if inp["cases"][p["case_id"]]["family"] != p["family"]:
            raise ValueError(f"Pair family differs from frozen replay case: {p['pair_id']}")

    folds = fit_lofo(k_pairs, answers, families)
    lrs = pair_lrs(e_pairs, answers, folds)
    latency = describe_latency(answers, e_pairs, lrs, args)
    for field in ("lr_raw", "lr"):
        if not latency[field]["n_with_score_and_latency"]:
            raise ValueError(f"No usable E answers with a replay latency for {field}")

    reid = N3L.ReidScores(REID)
    if reid.sha256 != REID_SHA:
        raise ValueError("Frozen re-ID scores SHA-256 differs")
    hops = camera_hops(json.loads(read_pinned(DT_GRAPH, DT_GRAPH_SHA)))
    rows_by_arm, replay_meta = {}, {}
    for kind, lr_field, prior in (
        ("raw", "lr_raw", None),
        ("calibrated", "lr", None),
        ("calibrated-dt", "lr", hops),
    ):
        cache = AnswerCache(
            e_pairs, answers, lrs, args.model_name, args.latency_mode, args.latency_scale, lr_field
        )
        for tau in TAUS:
            name = f"{kind}-tau{tau:g}"
            result = replay_arm(inp, cache, reid, lr_field, tau, prior)
            rows_by_arm[name] = {cid: item["rows"] for cid, item in result.items()}
            replay_meta[name] = {
                "tau_show": tau,
                "lr_field": lr_field,
                "dt_prior": prior is not None,
                "rows_sha256_by_case": {
                    cid: sha(N.dump_bytes(rows)) for cid, rows in rows_by_arm[name].items()
                },
                "queries": N3.query_counts(result),
                "provisional_reid": N3L.temp_counts(result),
            }

    summary = {
        "schema": SCHEMA,
        "model_name": args.model_name,
        "identity": "UNCONFIRMED",
        "usd": 0,
        "replay_gt_read": False,
        "segments": N_SEGMENTS,
        "families": families,
        "ticks": n_ticks,
        "inputs": {
            "answers": {
                "path": source_path(args.answers),
                "sha256": sha(raw_answers),
                "bytes": len(raw_answers),
            },
            "n5_pairs_sha256": PAIRS_SHA,
            "reid_sha256": reid.sha256,
            "dt_graph_sha256": DT_GRAPH_SHA,
            "pack_manifest_sha256": N.PACK_MANIFEST_SHA,
            "b1_graph_sha256": sha(N.B1_GRAPH.read_bytes()),
        },
        "calibration": {
            "counts": EXPECTED_PAIRS,
            "bins": N_BINS,
            "pseudocount": 0.5,
            "folds": folds,
        },
        "latency": latency,
        "dt_parameters": DT_PARAMS,
        "n1_parameters": N.PARAMS,
        "n3_parameters": N3.N3_PARAMS,
        "raw_lr": RAW_LR,
        "replay": replay_meta,
        "scoring": score_main(rows_by_arm, e_pairs, answers, lrs),
        "code_sha256": {
            path: sha((ROOT / path).read_bytes())
            for path in dict.fromkeys(
                (
                    "scripts/evaluation/tracker_calibrated_open_vlm.py",
                    *N3L.CODE_FILES,
                    "scripts/evaluation/tracker_stage0.py",
                    "scripts/evaluation/tracker_n1_eval.py",
                    "scripts/evaluation/tracker_n6_eval.py",
                )
            )
        },
    }
    write_outputs(summary, args.out_dir, args.doc)


if __name__ == "__main__":
    sys.exit(main())
