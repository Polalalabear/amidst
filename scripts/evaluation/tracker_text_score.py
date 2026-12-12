"""Join blind model scores with synthetic clothing labels on the local machine."""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from pathlib import Path

import tracker_text_gpu as gpu
import tracker_text_inputs as bank

CUTOFFS = (1, 3, 5, 10)
N = 4 * bank.N_PER_GROUP


def timings(rows):
    ms = sorted(r["seconds"] * 1000 for r in rows)
    return {
        "n": len(ms),
        "p50_ms": statistics.median(ms),
        "p95_ms": ms[math.ceil(0.95 * len(ms)) - 1],
    }


def validate(data, key):
    """Every model must cover the entire shuffled cross product once and in order."""
    expected = [(q, i) for q in range(len(bank.TEXTS)) for i in range(N)]
    if [(d["q"], d["i"]) for d in data] != expected:
        raise ValueError("Missing, duplicated, or misordered text/image pair")
    for d in data:
        if any(
            type(d[v]) not in (int, float) or not math.isfinite(d[v]) for v in ("value", "seconds")
        ):
            raise ValueError("Expected finite score and service time")
        if d["seconds"] <= 0 or (key == "embed" and abs(d["value"]) > 1.000001):
            raise ValueError("Invalid service time or cosine")


def read_output(key, folder):
    raw = folder / f"text-{key}.jsonl"
    meta = json.loads(raw.with_suffix(".json").read_bytes())
    repo, revision = gpu.MODELS[key]
    required = dict(
        key=key,
        repo=repo,
        revision=revision,
        bank=gpu.BANK_SHA,
        code=gpu.sha(Path(gpu.__file__)),
        dtype="fp16",
        batch=1,
        warmup=gpu.WARMUP,
        n=N * len(bank.TEXTS),
        sha256=gpu.sha(raw),
    )
    if any(meta.get(k) != v for k, v in required.items()):
        raise ValueError("Mismatch in model, inputs, settings, code or scores")
    data = [json.loads(line) for line in raw.read_bytes().splitlines()]
    validate(data, key)
    return meta, data


def rank_query(rows, relevant, cutoffs=CUTOFFS):
    """Use the shuffled input index for ties, never a ground truth field."""
    if len(relevant) != len(rows) or not any(relevant):
        raise ValueError("Missing query labels or positives")
    ordered = sorted(rows, key=lambda r: (-r["value"], r["i"]))
    ranks = [i for i, row in enumerate(ordered, 1) if relevant[row["i"]]]
    m = dict(
        positives=len(ranks),
        first=ranks[0],
        ap=sum(found / position for found, position in enumerate(ranks, 1)) / len(ranks),
        top_score=ordered[0]["value"],
        tied=len(rows) - len({r["value"] for r in rows}),
        **timings(rows),
    )
    for k in cutoffs:
        hits = sum(p <= k for p in ranks)
        m.update({f"hits{k}": hits, f"precision{k}": hits / k, f"recall{k}": hits / len(ranks)})
    return m, ordered


def tie_bounds(rows, relevant):
    """Sensitivity only. Move positives first or last within equal raw scores."""
    result = {}
    for name, sign in (("low", 1), ("high", -1)):
        ordered = sorted(rows, key=lambda r: (-r["value"], sign * relevant[r["i"]]))
        ranks = [i for i, r in enumerate(ordered, 1) if relevant[r["i"]]]
        result[name] = {
            "ap": statistics.mean(count / rank for count, rank in enumerate(ranks, 1)),
            **{f"hits{k}": sum(pos <= k for pos in ranks) for k in CUTOFFS},
        }
    return result


def summarize(rows, labels):
    per_query, ranked = [], []
    for q, relevant in enumerate(zip(*labels, strict=True)):
        result, order = rank_query([r for r in rows if r["q"] == q], relevant)
        result["ties"] = tie_bounds(order, relevant)
        per_query.append(result)
        ranked.extend(
            dict(**row, rank=i, relevant=relevant[row["i"]]) for i, row in enumerate(order, 1)
        )
    total = dict(**timings(rows), map=statistics.mean(m["ap"] for m in per_query))
    for k in CUTOFFS:
        total[f"hits{k}"] = sum(r[f"hits{k}"] for r in per_query)
        for metric in ("precision", "recall"):
            name = f"{metric}{k}"
            total[name] = statistics.mean(r[name] for r in per_query)
    bounds = {}
    for name in ("low", "high"):
        variants = [m["ties"][name] for m in per_query]
        bounds[name] = {
            "map": statistics.mean(r["ap"] for r in variants),
            **{f"hits{k}": sum(r[f"hits{k}"] for r in variants) for k in CUTOFFS},
        }
    return {"overall": total, "queries": per_query, "tie_bounds": bounds}, ranked


def evaluate(folder, detector, output):
    public, private = bank.build(detector)
    if (folder / "text-input.json").read_bytes() != public or bank.digest(public) != gpu.BANK_SHA:
        raise ValueError("Candidate selection changed")
    if json.loads((folder / "local-labels.json").read_bytes()) != private:
        raise ValueError("Local label key changed")
    results, details = {}, []
    for key in gpu.MODELS:
        meta, rows = read_output(key, folder)
        summary, ranked = summarize(rows, private["relevance"])
        results[key] = dict(**summary, metadata=meta)
        details.extend(dict(model=key, **r) for r in ranked)
    for field in ("gpu", "torch", "transformers"):
        if results["embed"]["metadata"][field] != results["rank"]["metadata"][field]:
            raise ValueError(f"Unmatched {field}")
    output.mkdir(parents=True, exist_ok=True)
    (output / "text-summary.json").write_text(json.dumps(results, indent=2) + "\n")
    with (output / "text-raw.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)
    print(json.dumps({k: v["overall"] for k, v in results.items()}, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--detector", type=Path, default=bank.BASE / "detector")
    ap.add_argument("--input", type=Path, default=bank.BASE / "text")
    ap.add_argument("--out", type=Path, default=bank.BASE / "text")
    args = ap.parse_args()
    evaluate(args.input, args.detector, args.out)
