"""#928 Proposal B: Low-Latency Cloud VLM Pilot via ApiGuard + Existing Colab VLM Cross-Model Synthesis.

Subcommands:
  sample   Deterministically sample 160 set-E pairs stratified across active families from frozen N5 pairs.json (ZERO GT).
  dry-run  Offline cost estimate via ApiGuard price table (wp5_price_table_v1.json) + D413/D359 cumulative ledger check.
  ask      Single-pass low-latency VLM calls (detail="low", no swap) through ApiGuard.run (or deterministic --reader mock).
  eval     SCORING SIDE (reads GT ONLY here): 160-pair head-to-head vs N5, N3-L (tau=0.5/0.2) closed-loop replay on 28
           segments, and unified cross-model comparison table (OpenAI API, Colab L4 VLMs, Mac M3 OSNet-AIN ONNX).

GT isolation: ``sample``, ``dry-run``, and ``ask`` NEVER import scoring modules and NEVER read Ground Truth files.
All paid OpenAI calls MUST go through ``amidst.q1q5.api_budget.ApiGuard.run``. Identity stays ``UNCONFIRMED``.
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import math
import random
import statistics
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n5_cloud as N5  # noqa: E402

SCHEMA = 'amidst.tracker-propb-lowlat-vlm.v1'
CALLER = 'tracker_propb_lowlat_vlm'
MODEL = 'gpt-6.1-terra'
DETAIL = 'low'
JPEG_QUALITY = 85
DEFAULT_MAX_OUT = 300
DEFAULT_REASONING_EFFORT = 'low'
REASONING_EFFORT_CHOICES = ('minimal', 'low', 'medium', 'none', 'omit')
GROUP_CAP_USD = 5.00
CUMULATIVE_CAP_USD = 90.0
SEED = 928
TARGET_PAIRS = 160
WORKERS = 4
FIRST_CHECK_N = 10
FIRST_CHECK_MIN_VALID_RATE = 0.80

SYSTEM_PROMPT = (
    'Compare LEFT and RIGHT person crops from synthetic surveillance cameras (multiple people wear red). '
    'Decide if they show the same person (build, clothing details, bags, hair, trousers, shoes). '
    'If unsure, answer CANNOT_TELL. Identity is UNCONFIRMED. '
    'Reply JSON only: {"answer":"SAME"|"DIFFERENT"|"CANNOT_TELL","confidence":0..1}.'
)
USER_TEXT = 'LEFT=crop1, RIGHT=crop2.'
ANSWERS = N5.ANSWERS
CODE_FILES = ('scripts/evaluation/tracker_propb_lowlat_vlm.py',)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha_file(path: Path) -> str:
    return sha(Path(path).read_bytes())


def dump_bytes(doc) -> bytes:
    return json.dumps(doc, sort_keys=True, allow_nan=False, separators=(',', ':'), ensure_ascii=False).encode()


def dump(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False, ensure_ascii=False) + '\n', encoding='utf-8')


def jpeg_lowlat(image, quality: int = JPEG_QUALITY) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format='JPEG', quality=quality)
    return buf.getvalue()


def picture_order0(crops, p: dict) -> tuple[bytes, str, str]:
    ca, fa = crops.crop(p['case_id'], p['a'])
    cb, fb = crops.crop(p['case_id'], p['b'])
    return jpeg_lowlat(N5.compose(ca, cb)), fa, fb


def config_fingerprint(model: str, detail: str, max_out: int, reasoning_effort: str, jpeg_quality: int = JPEG_QUALITY) -> str:
    cfg = {
        'model': model,
        'detail': detail,
        'max_out': int(max_out),
        'reasoning_effort': reasoning_effort,
        'jpeg_quality': int(jpeg_quality),
        'system_prompt': SYSTEM_PROMPT,
        'user_text': USER_TEXT,
    }
    return sha(dump_bytes(cfg))[:16]


# ------------------------------------------------------------------------------------------------ sample (ZERO GT)
def stratified_sample(e_pairs: list[dict], target_n: int = TARGET_PAIRS, seed: int = SEED) -> tuple[list[dict], dict]:
    """Deterministically sample ``target_n`` set-E pairs stratified across all active families without reading GT.

    Water-filling allocation: distributes ``target_n`` as evenly as possible across active families (remainder
    assigned to largest families first, ties by family name). Within each family, samples deterministically using
    ``random.Random(f'{seed}|{family}')`` preserving original index order.
    """
    by_fam: dict[str, list[dict]] = {}
    for p in e_pairs:
        by_fam.setdefault(p['family'], []).append(p)
    fams = sorted(by_fam)
    order_for_rem = sorted(fams, key=lambda f: (-len(by_fam[f]), f))
    quotas = {f: 0 for f in fams}
    remaining = min(target_n, len(e_pairs))
    while remaining > 0:
        progressed = False
        for f in order_for_rem:
            if remaining <= 0:
                break
            if quotas[f] < len(by_fam[f]):
                quotas[f] += 1
                remaining -= 1
                progressed = True
        if not progressed:
            break
    sampled: list[dict] = []
    for f in fams:
        pool = by_fam[f]
        k = quotas[f]
        rng = random.Random(f'{seed}|{f}')
        idx = sorted(rng.sample(range(len(pool)), k))
        sampled.extend(pool[i] for i in idx)
    fam_counts = {f: {'available': len(by_fam[f]), 'sampled': quotas[f]} for f in fams}
    return sampled, fam_counts


def sample(n5_pairs_path: Path, out: Path, *, target_n: int = TARGET_PAIRS, seed: int = SEED) -> dict:
    raw = Path(n5_pairs_path).read_bytes()
    src = json.loads(raw)
    if src.get('gt_read') is not False:
        raise SystemExit('SOURCE_PAIRS_NOT_INFERENCE_SIDE')
    e_pairs = [p for p in src['pairs'] if p.get('set') == 'E']
    sampled, fam_counts = stratified_sample(e_pairs, target_n=target_n, seed=seed)
    all_pack_fams = sorted({p['family'] for p in src['pairs']})
    zero_e_fams = [f for f in all_pack_fams if f not in fam_counts]
    doc = {
        'schema': SCHEMA + '.pairs',
        'identity': 'UNCONFIRMED',
        'gt_read': False,
        'seed': int(seed),
        'target_n': int(target_n),
        'single_pass_no_swap': True,
        'source_pairs_sha256': sha(raw),
        'code_sha256': {p: sha_file(ROOT / p) for p in CODE_FILES},
        'totals': {
            'source_E': len(e_pairs),
            'sampled_E': len(sampled),
            'active_families': len(fam_counts),
            'zero_E_families': zero_e_fams,
        },
        'family_counts': fam_counts,
        'pairs': sampled,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / 'pairs.json').write_bytes(dump_bytes(doc))
    return doc


# ------------------------------------------------------------------------------------------------ cost / dry-run
def estimate_prompt_tokens() -> int:
    """Conservative token estimate for detail='low' (85 fixed image tokens + text chars // 3 + overhead)."""
    return (len(SYSTEM_PROMPT) + len(USER_TEXT)) // 3 + 85 + 20


def guard_config(max_usd: float = GROUP_CAP_USD, *, max_calls_per_min: int = 120):
    from amidst.q1q5 import api_budget as ab
    return ab.GuardConfig(
        enabled=True,
        max_usd_total=max_usd,
        max_usd_per_day=max_usd,
        max_calls_per_day=1000,
        max_usd_per_call=0.05,
        max_tokens_per_call=4000,
        max_calls_per_min=max_calls_per_min,
        prices=N5.prices(),
    )


def runtime_cap(cumulative_usd: float, group_cap_usd: float = GROUP_CAP_USD) -> float:
    return max(0.0, math.floor(min(group_cap_usd, CUMULATIVE_CAP_USD - cumulative_usd) * 1e6) / 1e6)


def dry_run(out: Path, evidence: Path, *, max_out: int = DEFAULT_MAX_OUT,
            reasoning_effort: str = DEFAULT_REASONING_EFFORT,
            group_cap_usd: float = GROUP_CAP_USD) -> dict:
    from amidst.q1q5 import api_budget as ab
    doc = json.loads((out / 'pairs.json').read_bytes())
    calls = len(doc['pairs'])
    est = estimate_prompt_tokens()
    p = N5.prices()
    worst = ab.estimate_run(
        questions=calls, model=MODEL, avg_prompt_tokens=est, avg_output_tokens=max_out,
        prices=p, config=guard_config(group_cap_usd),
    )
    typical = ab.estimate_run(
        questions=calls, model=MODEL, avg_prompt_tokens=est, avg_output_tokens=45,
        prices=p,
    )
    cum = N5.cumulative_since_baseline(evidence, exclude=out)
    res = {
        'schema': SCHEMA + '.precheck',
        'identity': 'UNCONFIRMED',
        'gt_read': False,
        'model': MODEL,
        'detail': DETAIL,
        'reasoning_effort': reasoning_effort,
        'max_out': int(max_out),
        'single_pass_no_swap': True,
        'calls_max': calls,
        'est_prompt_tokens': est,
        'worst_case': worst,
        'typical_out_45': typical,
        'group_cap_usd': group_cap_usd,
        'within_group_cap': worst['est_total_usd'] <= group_cap_usd,
        'cumulative': {
            **cum,
            'after_worst_usd': round(cum['current_usd_exact'] + worst['est_total_usd'], 4),
            'cap_usd': CUMULATIVE_CAP_USD,
            'within_cap': cum['current_usd_exact'] + worst['est_total_usd'] <= CUMULATIVE_CAP_USD,
        },
    }
    dump(out / 'PRECHECK.json', res)
    return res


def openai_guard(out: Path, evidence: Path, *, max_out: int = DEFAULT_MAX_OUT,
                 reasoning_effort: str = DEFAULT_REASONING_EFFORT,
                 group_cap_usd: float = GROUP_CAP_USD):
    from amidst.q1q5 import api_budget as ab
    pre = dry_run(out, evidence, max_out=max_out, reasoning_effort=reasoning_effort, group_cap_usd=group_cap_usd)
    if not (pre['within_group_cap'] and pre['cumulative']['within_cap']):
        raise SystemExit(
            f"DRY_RUN_OVER_CAP worst={pre['worst_case']['est_total_usd']} "
            f"group_cap={group_cap_usd} cumulative_after={pre['cumulative']['after_worst_usd']}"
        )
    cap = runtime_cap(pre['cumulative']['current_usd_exact'], group_cap_usd=group_cap_usd)
    return ab.ApiGuard(guard_config(cap), usage_dir=out / 'ledger'), cap


# ------------------------------------------------------------------------------------------------ asking (single-pass)
def oai_body(data_url: str, *, model: str = MODEL, max_out: int = DEFAULT_MAX_OUT,
             reasoning_effort: str = DEFAULT_REASONING_EFFORT, detail: str = DETAIL) -> dict:
    body: dict = {
        'model': model,
        'max_completion_tokens': int(max_out),
        'response_format': {'type': 'json_object'},
        'messages': [
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {
                'role': 'user',
                'content': [
                    {'type': 'text', 'text': USER_TEXT},
                    {'type': 'image_url', 'image_url': {'url': data_url, 'detail': detail}},
                ],
            },
        ],
    }
    if reasoning_effort not in ('omit', 'none'):
        body['reasoning_effort'] = reasoning_effort
    return body


def openai_reader(guard, *, post=None, retries: int = 1, stop: N5.SendGate | None = None,
                  max_out: int = DEFAULT_MAX_OUT, reasoning_effort: str = DEFAULT_REASONING_EFFORT):
    from amidst.evaluation import e8b_vispatrol as E8B
    post = post or E8B.openai_post
    est = estimate_prompt_tokens()

    def read(jpeg_bytes: bytes) -> dict:
        url = 'data:image/jpeg;base64,' + base64.b64encode(jpeg_bytes).decode('ascii')
        body = oai_body(url, model=MODEL, max_out=max_out, reasoning_effort=reasoning_effort, detail=DETAIL)
        last = None
        for attempt in range(1, retries + 2):
            if stop is not None and not stop.begin():
                raise N5.Stopped()
            t0 = time.perf_counter()
            try:
                res = guard.run(CALLER, MODEL, est, int(max_out), lambda: E8B._unpack(post(body)))
            except (OSError, TimeoutError, RuntimeError) as exc:
                last = f'{type(exc).__name__}: {str(exc)[:120]}'
                continue
            finally:
                if stop is not None:
                    stop.end()
            if not res.allowed:
                if stop is not None:
                    stop.set()
                raise N5.GuardDenied(str(res.reason))
            data, api_s = res.value, time.perf_counter() - t0
            ch = (data.get('choices') or [{}])[0]
            usage = data.get('usage') or {}
            text = (ch.get('message') or {}).get('content')
            top = {
                'model': data.get('model') or MODEL,
                'detail': DETAIL,
                'reasoning_effort': reasoning_effort,
                'max_completion_tokens': int(max_out),
                'finish_reason': ch.get('finish_reason'),
                'prompt_tokens': usage.get('prompt_tokens'),
                'completion_tokens': usage.get('completion_tokens'),
                'reasoning_tokens': (usage.get('completion_tokens_details') or {}).get('reasoning_tokens'),
                'cost_usd': res.est_cost_usd,
                'api_s': round(api_s, 4),
                'attempts': attempt,
                'raw_text': text[:2000] if isinstance(text, str) else None,
            }
            if top['finish_reason'] != 'stop':
                return {**top, 'status': 'ERROR', 'error': f"FINISH_{top['finish_reason']}", 'answer': None, 'confidence': None}
            return {**top, **N5.parse_text(text)}
        return {
            'model': MODEL, 'detail': DETAIL, 'reasoning_effort': reasoning_effort, 'max_completion_tokens': int(max_out),
            'status': 'ERROR', 'error': last, 'answer': None, 'confidence': None, 'attempts': retries + 1,
        }
    return read


def mock_reader(jpeg_bytes: bytes) -> dict:
    h = int(sha(jpeg_bytes)[:8], 16)
    ans = ANSWERS[h % 3]
    conf = 0.5 if ans == 'CANNOT_TELL' else round(0.5 + (h >> 4) % 50 / 100, 2)
    raw = json.dumps({'answer': ans, 'confidence': conf})
    return {
        'model': 'mock',
        'detail': DETAIL,
        'reasoning_effort': 'mock',
        'max_completion_tokens': DEFAULT_MAX_OUT,
        'finish_reason': 'stop',
        'prompt_tokens': 210,
        'completion_tokens': 24,
        'reasoning_tokens': 0,
        'cost_usd': 0.0,
        'api_s': round(0.8 + (h % 700) / 1000.0, 4),
        'attempts': 1,
        'raw_text': raw,
        **N5.parse_text(raw),
    }


def load_answers(path: Path, *, reader: str | None = None, config_fp: str | None = None,
                 pairs: list[dict] | None = None) -> dict[str, dict]:
    fps = None if pairs is None else {p['pair_id']: N5.pair_fp(p) for p in pairs}
    out: dict[str, dict] = {}
    if path.is_file():
        for line in path.read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if reader is not None and r.get('reader') != reader:
                continue
            if config_fp is not None and r.get('config_fp') != config_fp:
                continue
            if fps is not None and (r.get('pair_id') not in fps or r.get('pair_fp') != fps[r['pair_id']]):
                continue
            out[r['pair_id']] = r
    return out


def ask(out: Path, crops, reader, *, reader_name: str, cfg_fp: str, limit: int | None = None,
        workers: int = WORKERS, stop: N5.SendGate | None = None) -> dict:
    doc = json.loads((out / 'pairs.json').read_bytes())
    pairs = doc['pairs']
    path = out / 'answers.jsonl'
    done = load_answers(path, reader=reader_name, config_fp=cfg_fp, pairs=pairs)
    todo = [p for p in pairs if p['pair_id'] not in done]
    if limit is not None:
        todo = todo[:limit]
    stop = stop if stop is not None else N5.SendGate()
    lock, results = threading.Lock(), []

    def one(p: dict):
        if stop.is_set():
            return None
        pic, fa, fb = picture_order0(crops, p)
        if stop.is_set():
            return None
        try:
            r = reader(pic)
        except N5.Stopped:
            return None
        except N5.GuardDenied as exc:
            stop.set()
            return {'denied': str(exc)}
        rec = {
            'pair_id': p['pair_id'],
            'order': 0,
            'reader': reader_name,
            'config_fp': cfg_fp,
            'pair_fp': N5.pair_fp(p),
            'image_sha256': sha(pic),
            'image_bytes': len(pic),
            'frames_sha256': {'a': fa, 'b': fb},
            **r,
            'p_same': N5.p_same_of(r['answer'], r['confidence']) if r.get('status') == 'VALID' else None,
        }
        with lock:
            with open(path, 'a', encoding='utf-8') as fh:
                fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + '\n')
            results.append(rec)
        return rec

    denied = None
    need_first = max(0, FIRST_CHECK_N - len(done))
    head, tail = todo[:need_first], todo[need_first:]
    for p in head:
        r = one(p)
        if r and 'denied' in r:
            denied = r['denied']
            break
    cur = load_answers(path, reader=reader_name, config_fp=cfg_fp, pairs=pairs)
    first_recs = [cur[p['pair_id']] for p in pairs if p['pair_id'] in cur][:FIRST_CHECK_N]
    first_valid = sum(r['status'] == 'VALID' for r in first_recs)
    first_rate = first_valid / len(first_recs) if first_recs else 1.0
    if len(first_recs) >= FIRST_CHECK_N and first_rate < FIRST_CHECK_MIN_VALID_RATE:
        dump(out / 'FIRST_CHECK_FAILED.json', {
            'valid': first_valid, 'n': len(first_recs), 'valid_rate': round(first_rate, 4), 'records': first_recs,
        })
        raise SystemExit(f'FIRST_CHECK_LOW_VALID_RATE {first_valid}/{len(first_recs)} ({first_rate:.2f} < {FIRST_CHECK_MIN_VALID_RATE})')
    if denied is None and tail:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for r in ex.map(one, tail):
                if r and 'denied' in r:
                    denied = denied or r['denied']
    allrecs = load_answers(path, reader=reader_name, config_fp=cfg_fp, pairs=pairs)
    status = Counter(r['status'] for r in allrecs.values())
    lats = sorted(r['api_s'] for r in allrecs.values() if isinstance(r.get('api_s'), (int, float)))
    return {
        'asked_now': len(results),
        'answers_total': len(allrecs),
        'config_fp': cfg_fp,
        'status': dict(sorted(status.items())),
        'stopped': denied,
        'first_check': {'n': len(first_recs), 'valid': first_valid, 'valid_rate': round(first_rate, 4)},
        'api_s_p50': round(statistics.median(lats), 3) if lats else None,
        'api_s_p95': round(lats[min(len(lats) - 1, int(0.95 * (len(lats) - 1) + 0.5))], 3) if lats else None,
        'cost_usd_sum': round(sum(r.get('cost_usd') or 0.0 for r in allrecs.values()), 6),
    }


# ------------------------------------------------------------------------------------------------ eval (GT ONLY HERE)
def _percentile(sorted_vals: list[float], q: float) -> float | None:
    if not sorted_vals:
        return None
    idx = min(len(sorted_vals) - 1, int(q * (len(sorted_vals) - 1) + 0.5))
    return round(sorted_vals[idx], 4)


def _score_pair_predictions(S, E6, pairs: list[dict], lab: dict, per_pair: dict[str, dict],
                            families: list[str], calls_per_pair: int) -> dict:
    """Compute valid rate, latency, AUC(T vs A / B), accuracy, ECE, and cost on a common set of pairs."""
    ece_bins = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0000001)
    by_lbl: dict[str, list[tuple[str, float]]] = {}
    recs = []
    lats_call, lats_pair = [], []
    ptoks, ctoks, rtoks = [], [], []
    total_cost = 0.0
    total_calls = 0
    valid_calls = 0
    valid_pairs = 0
    for p in pairs:
        pid = p['pair_id']
        info = per_pair.get(pid)
        if not info:
            continue
        lbl = lab[pid]['b']
        total_calls += info['n_calls']
        valid_calls += info['n_valid_calls']
        total_cost += info['cost_usd']
        lats_call.extend(info['call_latencies_s'])
        if info['pair_latency_s'] is not None:
            lats_pair.append(info['pair_latency_s'])
        ptoks.extend(info['prompt_tokens'])
        ctoks.extend(info['completion_tokens'])
        rtoks.extend(info['reasoning_tokens'])
        if info['p_same'] is not None:
            valid_pairs += 1
            by_lbl.setdefault(lbl, []).append((p['family'], info['p_same']))
        for r in info['valid_records']:
            recs.append((lbl == 'T', r))

    vals = {k: [v for _, v in xs] for k, xs in by_lbl.items()}
    aucs = {}
    for neg in ('A', 'B'):
        a = E6.auc(vals.get('T', []), vals.get(neg, []))
        clusters = {f: [] for f in families}
        for lbl in ('T', neg):
            for fam, v in by_lbl.get(lbl, []):
                clusters.setdefault(fam, []).append((lbl, v))

        def stat(cs, neg=neg):
            pos = [v for c in cs for lbl, v in c if lbl == 'T']
            ng = [v for c in cs for lbl, v in c if lbl == neg]
            return E6.auc(pos, ng)
        ci = S.cluster_bootstrap({k: sorted(v) for k, v in clusters.items()}, stat) if a is not None else None
        aucs[f'auc_T_vs_{neg}'] = None if a is None else round(a, 4)
        aucs[f'auc_T_vs_{neg}_ci95'] = None if ci is None else [round(x, 4) for x in ci]

    def correct(is_t: bool, r: dict) -> bool:
        return (r['answer'] == 'SAME') == is_t

    decided = [(t, r) for t, r in recs if r['answer'] != 'CANNOT_TELL']
    scored = [(t, r, max(r['confidence'], 0.5)) for t, r in decided if r.get('confidence') is not None]
    ece_num = 0.0
    for lo, hi in zip(ece_bins, ece_bins[1:]):
        b = [(t, r, c) for t, r, c in scored if lo <= c < hi]
        if b:
            acc = sum(correct(t, r) for t, r, _ in b) / len(b)
            conf = sum(c for _, _, c in b) / len(b)
            ece_num += len(b) * abs(acc - conf)
    ece = round(ece_num / len(scored), 4) if scored else None
    acc_decided = round(sum(correct(t, r) for t, r in decided) / len(decided), 4) if decided else None
    acc_all_valid = round(sum(correct(t, r) for t, r in decided) / len(recs), 4) if recs else None
    high = [(t, r) for t, r, c in scored if c >= 0.9]
    high_acc = round(sum(correct(t, r) for t, r in high) / len(high), 4) if high else None
    non_t = [r for t, r in recs if not t]
    over = sum(r['answer'] == 'SAME' and r.get('confidence') is not None and r['confidence'] >= 0.9 for r in non_t)
    lats_call.sort()
    lats_pair.sort()
    return {
        'pairs': len(pairs),
        'valid_pairs': valid_pairs,
        'calls': total_calls,
        'valid_calls': valid_calls,
        'valid_rate': round(valid_calls / total_calls, 4) if total_calls else None,
        'answer_rate': round(len(decided) / len(recs), 4) if recs else None,
        'latency_call_p50_s': round(statistics.median(lats_call), 4) if lats_call else None,
        'latency_call_p95_s': _percentile(lats_call, 0.95),
        'latency_call_mean_s': round(statistics.mean(lats_call), 4) if lats_call else None,
        'latency_pair_p50_s': round(statistics.median(lats_pair), 4) if lats_pair else None,
        'latency_pair_p95_s': _percentile(lats_pair, 0.95),
        'n_by_label': {k: len(v) for k, v in sorted(vals.items())},
        'mean_p_same_by_label': {k: round(sum(v) / len(v), 4) for k, v in sorted(vals.items())},
        **aucs,
        'accuracy_decided': acc_decided,
        'accuracy_all_valid': acc_all_valid,
        'ece': ece,
        'high_conf_n': len(high),
        'high_conf_accuracy': high_acc,
        'overconf_same_nonT_rate': round(over / len(non_t), 4) if non_t else None,
        'cost_usd_total': round(total_cost, 6),
        'usd_per_100_calls': round(100.0 * total_cost / total_calls, 4) if total_calls else None,
        'usd_per_100_pairs': round(100.0 * total_cost / len(pairs), 4) if pairs else None,
        'calls_per_pair': calls_per_pair,
        'prompt_tokens_median': statistics.median(ptoks) if ptoks else None,
        'completion_tokens_median': statistics.median(ctoks) if ctoks else None,
        'reasoning_tokens_median': statistics.median(rtoks) if rtoks else None,
    }


class ScaledPropBCacheSource:
    """N3-L cache source replacing N5 latencies with Proposal B latency scale + substituting actual PropB LRs on sampled pairs."""
    name = 'propb-scaled-n5-cache'

    def __init__(self, n5_cache, n5_pairs_doc: dict, n5_apply_doc: dict, propb_answers: dict[str, dict],
                 scale_factor: float):
        self.sha256 = n5_cache.sha256
        self.scale_factor = float(scale_factor)
        self.entries = {}
        fits = n5_apply_doc['lr']['fits_leave_one_family_out']
        by_key_pair = {}
        for p in n5_pairs_doc['pairs']:
            if p['set'] == 'E':
                key = (p['case_id'], p['tick'], tuple(sorted(p['members'])))
                by_key_pair[key] = p
        self.substituted_pairs = 0
        self.scaled_pairs = 0
        for key, ent in n5_cache.entries.items():
            p = by_key_pair.get(key)
            pid = p['pair_id'] if p else None
            if pid and pid in propb_answers:
                r = propb_answers[pid]
                self.substituted_pairs += 1
                if r.get('status') == 'VALID' and r.get('p_same') is not None and r.get('api_s') is not None:
                    ps = float(r['p_same'])
                    cls = N5.lr_class(ps)
                    lr_cal = float(fits[p['family']]['lr'][cls])
                    lr_raw = float(N5.raw_lr(ps))
                    lat = float(r['api_s'])
                    self.entries[key] = {
                        'valid': True,
                        'lr': lr_cal,
                        'lr_raw': lr_raw,
                        'latencies_s': [lat],
                        'class': cls,
                        'orders': [{'valid': True, 'api_s': lat}],
                    }
                else:
                    self.entries[key] = {
                        'valid': False,
                        'lr': 1.0,
                        'lr_raw': 1.0,
                        'latencies_s': [],
                        'class': None,
                        'orders': [{'valid': False, 'api_s': r.get('api_s')}],
                    }
            else:
                self.scaled_pairs += 1
                if ent['valid'] and ent['latencies_s']:
                    pair_lat = max(ent['latencies_s'])
                    scaled_lat = round(pair_lat * self.scale_factor, 4)
                    self.entries[key] = {
                        'valid': True,
                        'lr': ent['lr'],
                        'lr_raw': ent['lr_raw'],
                        'latencies_s': [scaled_lat],
                        'class': ent['class'],
                        'orders': [{'valid': True, 'api_s': scaled_lat}],
                    }
                else:
                    self.entries[key] = dict(ent)

    def lookup(self, case_id: str, tick: int, members: tuple):
        return self.entries.get((case_id, tick, members))


def _replay_n3l_tau(N, L, inp: dict, source, reid, tau: float) -> dict:
    p = dict(N.PARAMS, tau_show=tau)
    out = {}
    for cid, meta in sorted(inp['cases'].items()):
        rows = inp['ticks'][cid]
        b1 = inp['b1'][cid]
        tr = L.N3LTracker(cid, meta['cameras'], inp['graph'], N.first_acquire(b1), L.A.reference_of(b1),
                          source, None, p, reid=reid, lspec={'temp': 'all'})
        last = rows[-1]['tick'] if rows else -1
        out_rows, beliefs = [], []
        for r in rows:
            row, belief = tr.step3(r['tick'], r['cands'], r['dets'], last)
            out_rows.append(row)
            beliefs.append(belief)
        tr.log['effective'] = tr.effective()
        out[cid] = {'rows': out_rows, 'beliefs': beliefs, 'log': tr.log}
    return out


def _summarize_arm_metrics(arm_eval: dict, n3l_res: dict, N3, L) -> dict:
    tot = arm_eval['totals']
    sec = arm_eval['seconds']
    q_counts = N3.query_counts(n3l_res)
    t_counts = L.temp_counts(n3l_res)
    delays = []
    for doc in n3l_res.values():
        for q in doc['log']['queries']:
            if q['status'] == 'ANSWERED' and q.get('t_a') is not None:
                delays.append((q['t_a'] - q['t_e']) * 0.2)
    return {
        'follow_rate': round(tot['follow_rate'], 6),
        'wrong_s': sec['wrong_s'],
        'same_color_s': sec['same_color_s'],
        'false_lock_s': sec['false_lock_s'],
        'wrong_plus_false_lock_s': sec['wrong_plus_false_lock_s'],
        'lost_s': sec['lost_s'],
        'wrong_cam_s': tot.get('wrong_cam_s'),
        'dp_correct': tot.get('dp_correct'),
        'dp_total': tot.get('dp_total', tot.get('dp_n', 116)),
        'c1_c5': arm_eval['verdict']['verdict'],
        'c1_c5_detail': arm_eval['verdict'],
        'queries': q_counts,
        'temp': t_counts,
        'arrival_delay_p50_s': round(statistics.median(delays), 2) if delays else None,
        'arrival_delay_p95_s': _percentile(sorted(delays), 0.95) if delays else None,
    }


def build_cross_model_table(evidence: Path, propb_stats: dict, n5_160_stats: dict) -> list[dict]:
    """Compile unified cross-model comparison table across OpenAI API, Colab L4 VLMs, and Mac M3 OSNet-AIN ONNX."""
    rows = []
    # 1. N5 gpt-6.1-terra (high, 2x swap)
    rows.append({
        'category': 'OpenAI API',
        'model': 'gpt-6.1-terra (N5 high, 2x swap)',
        'hardware': 'OpenAI Cloud',
        'task': 'Pairwise Re-ID (E 1,403 / 160-pair subset)',
        'valid_rate': n5_160_stats['valid_rate'],
        'latency_p50_s': n5_160_stats['latency_pair_p50_s'],
        'latency_p95_s': n5_160_stats['latency_pair_p95_s'],
        'quality_primary': f"AUC T/A={n5_160_stats['auc_T_vs_A']}, T/B={n5_160_stats['auc_T_vs_B']}, ECE={n5_160_stats['ece']} (160p); full 1403p: 0.919/0.938",
        'usd_per_100_calls': n5_160_stats['usd_per_100_calls'],
        'usd_per_100_pairs': n5_160_stats['usd_per_100_pairs'],
        'source': 'local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl',
    })
    # 2. Proposal B gpt-6.1-terra (low-lat, 1x)
    rows.append({
        'category': 'OpenAI API',
        'model': f"gpt-6.1-terra (PropB low-lat, 1x, detail={DETAIL})",
        'hardware': 'OpenAI Cloud',
        'task': 'Pairwise Re-ID (160-pair subset)',
        'valid_rate': propb_stats['valid_rate'],
        'latency_p50_s': propb_stats['latency_pair_p50_s'],
        'latency_p95_s': propb_stats['latency_pair_p95_s'],
        'quality_primary': f"AUC T/A={propb_stats['auc_T_vs_A']}, T/B={propb_stats['auc_T_vs_B']}, ECE={propb_stats['ece']}",
        'usd_per_100_calls': propb_stats['usd_per_100_calls'],
        'usd_per_100_pairs': propb_stats['usd_per_100_pairs'],
        'source': 'local/evidence/tracker-propb-20261205/answers.jsonl',
    })
    # 3. Adjudication OpenAI models
    oai_adj_path = evidence / 'live-mode-adjudication-20261116' / 'openai_score.json'
    if oai_adj_path.is_file():
        adj = json.loads(oai_adj_path.read_text(encoding='utf-8'))
        name_map = {'sol6.1': 'gpt-6.1-sol (adjudication, image)', 'astra6': 'gpt-6-astra (adjudication, image)'}
        for r in adj.get('rows', []):
            if r['variant'] == 'image' and r['model'] in name_map:
                rows.append({
                    'category': 'OpenAI API',
                    'model': name_map[r['model']],
                    'hardware': 'OpenAI Cloud',
                    'task': 'Live-mode adjudication (36q)',
                    'valid_rate': r['valid_rate'],
                    'latency_p50_s': round(r['latency_ms_valid_p50'] / 1000.0, 3),
                    'latency_p95_s': round(r['latency_ms_valid_p90'] / 1000.0, 3),
                    'latency_tail_metric': 'p90',
                    'quality_primary': f"Acc={r['accuracy_of_valid']} (33/36; chance 0.317)",
                    'usd_per_100_calls': round(r['usd_per_call'] * 100.0, 4),
                    'usd_per_100_pairs': None,
                    'source': 'local/evidence/live-mode-adjudication-20261116/openai_score.json',
                })
    # 4. Colab L4 local VLMs (adjudication)
    colab_adj_path = evidence / 'live-mode-adjudication-20261116' / 'colab_score.json'
    if colab_adj_path.is_file():
        cadj = json.loads(colab_adj_path.read_text(encoding='utf-8'))
        for r in cadj.get('rows', []):
            if r['variant'] == 'image':
                p50 = round(r['latency_ms_valid_p50'] / 1000.0, 3) if r['latency_ms_valid_p50'] is not None else None
                p90 = round(r['latency_ms_valid_p90'] / 1000.0, 3) if r['latency_ms_valid_p90'] is not None else None
                qual = f"Acc={r['accuracy_of_valid']} ({r['correct']}/{r['calls']})" if r['valid'] else f"ERROR 36/36 (0 valid)"
                rows.append({
                    'category': 'Colab L4 Local VLM',
                    'model': r['model'],
                    'hardware': 'Colab NVIDIA L4 (24 GB)',
                    'task': 'Live-mode adjudication (36q)',
                    'valid_rate': r['valid_rate'],
                    'latency_p50_s': p50,
                    'latency_p95_s': p90,
                    'latency_tail_metric': 'p90',
                    'quality_primary': qual,
                    'usd_per_100_calls': 0.0,
                    'usd_per_100_pairs': 0.0,
                    'source': 'local/evidence/live-mode-adjudication-20261116/colab_score.json',
                })
    # 5. Vega-U (E8-VEGA r2, Colab L4)
    vega_lat_path = evidence / 'e8-vega-20261129' / 'score-r2' / 'latency_breakdown.csv'
    vega_p50, vega_p95 = 0.342, 0.360
    if vega_lat_path.is_file():
        with open(vega_lat_path, encoding='utf-8') as fh:
            for row in csv.DictReader(fh):
                if row.get('segment') == 'vega_s':
                    vega_p50 = round(float(row['p50']), 3)
                    vega_p95 = round(float(row['p95']), 3)
    rows.append({
        'category': 'Colab L4 Local VLM',
        'model': 'Vega-U (E8-VEGA r2)',
        'hardware': 'Colab NVIDIA L4 (24 GB)',
        'task': 'Visual patrol mosaic (3 segs, 129 calls)',
        'valid_rate': 0.039,
        'latency_p50_s': vega_p50,
        'latency_p95_s': vega_p95,
        'quality_primary': 'Follow=0.200 vs B1 0.658; 100% ABSTAIN on 2+ cand (STOP_RULE)',
        'usd_per_100_calls': 0.0,
        'usd_per_100_pairs': 0.0,
        'source': 'local/evidence/e8-vega-20261129/score-r2/E8_VEGA_RESULTS.md',
    })
    # 6. Laya (E7)
    rows.append({
        'category': 'Colab L4 Local VLM',
        'model': 'Laya (E7 text/typed, no image)',
        'hardware': 'Colab NVIDIA L4 (24 GB)',
        'task': 'E3 16-seg stateless snapshot (5,223 ticks)',
        'valid_rate': 1.0,
        'latency_p50_s': 0.040,
        'latency_p95_s': None,
        'quality_primary': 'Follow=0.493 (text) / 0.541 (typed) vs B1 0.759; 72%/65% 1st-option bias',
        'usd_per_100_calls': 0.0,
        'usd_per_100_pairs': 0.0,
        'source': 'docs/evaluation/E7_LAYA_ANALYSIS_20261128.md',
    })
    # 7. Mac M3 Local Re-ID: OSNet-AIN ONNX (PR #916 + N6)
    rows.append({
        'category': 'Mac M3 Local Re-ID',
        'model': 'OSNet-AIN ONNX (N6 / PR #916)',
        'hardware': 'Apple M3 CPU (ONNX Runtime)',
        'task': 'Crop Re-ID embedding (N6 28 segs)',
        'valid_rate': 1.0,
        'latency_p50_s': 0.091,
        'latency_p95_s': 0.239,
        'latency_tail_metric': '3-cand batch (90.9ms 1-cand / 238.8ms 3-cand)',
        'quality_primary': 'AUC T/A=0.625, T/B=0.743 (below 0.80); useful as N3-L provisional LR',
        'usd_per_100_calls': 0.0,
        'usd_per_100_pairs': 0.0,
        'source': 'PR #916; docs/evaluation/TRACKER_N3_REID_20261201.md',
    })
    return rows


def eval_run(out: Path, report_dir: Path, *, pack_root: Path, mac_index: Path, gt_dirs: list[Path],
             f4_report: Path, n5_run: Path, reid_scores: Path, evidence: Path,
             reader: str, cfg_fp: str | None = None, allow_rebuilt_gt: bool = True) -> dict:
    """SCORING SIDE (reads GT ONLY here): 160-pair head-to-head + N3-L closed-loop replay + cross-model synthesis."""
    import tracker_n1 as N
    import tracker_n1_eval as N1E
    import tracker_n3 as N3
    import tracker_n3_reid as L
    import tracker_n3_reid_eval as LE
    import tracker_n5_cloud_eval as N5E
    import tracker_n6_eval as E6
    import tracker_stage0 as T

    # 1. Load stage-0 inputs & verify GT gates
    graph = T.load_graph(T.B1_GRAPH, T.B1_GRAPH_SHA)
    idx = json.loads(T.read_pinned(mac_index, T.MAC_INDEX_SHA, 'G0A_PIN_MISMATCH'))
    pack = T.PinnedPack(pack_root, T.PACK_MANIFEST_SHA)
    n_files = pack.verify_all()
    S = T.load_scorer()
    inp = T.load_inputs(pack, idx, gt_dirs)
    gt_set = T.check_gt_set(inp)
    T.check_tick_coverage(inp)
    rebuilt = sorted(c for c, s in inp['gt_source_by_case'].items() if s == 'rebuilt')
    if rebuilt and not (allow_rebuilt_gt and f4_report):
        raise SystemExit(f'GT_REBUILT_NEEDS_F4_REPORT {rebuilt}')
    regime_of = T.regimes(inp)
    b1 = T.score_group(S, inp, inp['b1'], regime_of)
    b1_counts = E6.error_counts(S, inp, inp['b1'], b1['classes'])

    # 2. Load Proposal B 160 pairs & answers + Frozen N5 answers on exact same 160 pairs
    propb_pairs_doc = json.loads((out / 'pairs.json').read_bytes())
    propb_pairs = propb_pairs_doc['pairs']
    propb_ans_path = out / 'answers.jsonl'
    propb_answers = load_answers(propb_ans_path, reader=reader, config_fp=cfg_fp, pairs=propb_pairs)
    if not propb_answers:
        raise SystemExit('NO_PROPB_ANSWERS_FOUND')

    n5_pairs_doc = json.loads((n5_run / 'pairs.json').read_bytes())
    n5_apply_doc = json.loads((n5_run / 'apply.json').read_bytes())
    n5_answers = N5.load_answers(n5_run / 'answers.jsonl', reader='openai', pairs=n5_pairs_doc['pairs'])

    # Label the 160 pairs using GT
    lab = N5E.labels(S, inp, propb_pairs)
    all_families = sorted({m['family'] for m in inp['cases'].values()})

    # Build per-pair dicts for PropB (1x), N5 (2x swap), and N5 (order-0 1x)
    propb_per_pair, n5_2x_per_pair, n5_1x_per_pair = {}, {}, {}
    for p in propb_pairs:
        pid = p['pair_id']
        r = propb_answers.get(pid)
        if r:
            is_v = r.get('status') == 'VALID'
            propb_per_pair[pid] = {
                'n_calls': 1,
                'n_valid_calls': 1 if is_v else 0,
                'cost_usd': float(r.get('cost_usd') or 0.0),
                'call_latencies_s': [float(r['api_s'])] if isinstance(r.get('api_s'), (int, float)) else [],
                'pair_latency_s': float(r['api_s']) if isinstance(r.get('api_s'), (int, float)) else None,
                'prompt_tokens': [int(r['prompt_tokens'])] if isinstance(r.get('prompt_tokens'), int) else [],
                'completion_tokens': [int(r['completion_tokens'])] if isinstance(r.get('completion_tokens'), int) else [],
                'reasoning_tokens': [int(r['reasoning_tokens'])] if isinstance(r.get('reasoning_tokens'), int) else [],
                'p_same': r['p_same'] if is_v else None,
                'valid_records': [r] if is_v else [],
            }
        r0 = n5_answers.get((pid, 0))
        r1 = n5_answers.get((pid, 1))
        recs2 = [x for x in (r0, r1) if x is not None]
        v2 = [x for x in recs2 if x.get('status') == 'VALID']
        lats2 = [float(x['api_s']) for x in recs2 if isinstance(x.get('api_s'), (int, float))]
        n5_2x_per_pair[pid] = {
            'n_calls': len(recs2),
            'n_valid_calls': len(v2),
            'cost_usd': sum(float(x.get('cost_usd') or 0.0) for x in recs2),
            'call_latencies_s': lats2,
            'pair_latency_s': max(lats2) if lats2 else None,
            'prompt_tokens': [int(x['prompt_tokens']) for x in recs2 if isinstance(x.get('prompt_tokens'), int)],
            'completion_tokens': [int(x['completion_tokens']) for x in recs2 if isinstance(x.get('completion_tokens'), int)],
            'reasoning_tokens': [int(x['reasoning_tokens']) for x in recs2 if isinstance(x.get('reasoning_tokens'), int)],
            'p_same': N5.pair_p_same(n5_answers, pid),
            'valid_records': v2,
        }
        if r0:
            v0 = r0.get('status') == 'VALID'
            n5_1x_per_pair[pid] = {
                'n_calls': 1,
                'n_valid_calls': 1 if v0 else 0,
                'cost_usd': float(r0.get('cost_usd') or 0.0),
                'call_latencies_s': [float(r0['api_s'])] if isinstance(r0.get('api_s'), (int, float)) else [],
                'pair_latency_s': float(r0['api_s']) if isinstance(r0.get('api_s'), (int, float)) else None,
                'prompt_tokens': [int(r0['prompt_tokens'])] if isinstance(r0.get('prompt_tokens'), int) else [],
                'completion_tokens': [int(r0['completion_tokens'])] if isinstance(r0.get('completion_tokens'), int) else [],
                'reasoning_tokens': [int(r0['reasoning_tokens'])] if isinstance(r0.get('reasoning_tokens'), int) else [],
                'p_same': r0['p_same'] if v0 else None,
                'valid_records': [r0] if v0 else [],
            }

    propb_stats = _score_pair_predictions(S, E6, propb_pairs, lab, propb_per_pair, all_families, calls_per_pair=1)
    n5_2x_stats = _score_pair_predictions(S, E6, propb_pairs, lab, n5_2x_per_pair, all_families, calls_per_pair=2)
    n5_1x_stats = _score_pair_predictions(S, E6, propb_pairs, lab, n5_1x_per_pair, all_families, calls_per_pair=1)

    # Ledger accounting for PropB
    ledger_path = out / 'ledger' / 'usage.jsonl'
    ledger_rows = []
    if ledger_path.is_file():
        for line in ledger_path.read_text(encoding='utf-8').splitlines():
            if line.strip():
                try:
                    ledger_rows.append(json.loads(line))
                except ValueError:
                    pass
    charged = [r for r in ledger_rows if r.get('outcome') != 'DENIED']
    ledger_cost_usd = round(sum(float(r.get('est_cost_usd') or 0.0) for r in charged), 6)

    # 3. N3-L Closed-Loop Replay (tau=0.5 and tau=0.2) on all 28 segments
    n_inp = N.load(N.Pack(pack_root))
    n5_cache = N3.CacheSource(n5_run)
    reid = L.ReidScores(reid_scores)

    all_n5_pair_lats = [max(ent['latencies_s']) for ent in n5_cache.entries.values() if ent['valid'] and ent['latencies_s']]
    median_n5_pair_s = statistics.median(all_n5_pair_lats)
    median_propb_s = propb_stats['latency_pair_p50_s']
    scale_factor = median_propb_s / median_n5_pair_s if (median_propb_s and median_n5_pair_s) else 1.0

    propb_source = ScaledPropBCacheSource(n5_cache, n5_pairs_doc, n5_apply_doc, propb_answers, scale_factor)

    n3l_runs = {
        'N3-L-base-tau0.5': _replay_n3l_tau(N, L, n_inp, n5_cache, reid, 0.5),
        'N3-L-base-tau0.2': _replay_n3l_tau(N, L, n_inp, n5_cache, reid, 0.2),
        'N3-L-PropB-tau0.5': _replay_n3l_tau(N, L, n_inp, propb_source, reid, 0.5),
        'N3-L-PropB-tau0.2': _replay_n3l_tau(N, L, n_inp, propb_source, reid, 0.2),
    }
    rows_by_arm = {arm: {c: res[c]['rows'] for c in sorted(res)} for arm, res in n3l_runs.items()}
    eval_arms = N1E.evaluate(S, inp, graph, rows_by_arm, b1, b1_counts, regime_of)
    replay_summary = {}
    for arm in n3l_runs:
        replay_summary[arm] = _summarize_arm_metrics(eval_arms[arm], n3l_runs[arm], N3, L)
    # Pairwise bootstrap deltas: PropB vs base at tau=0.5 and tau=0.2
    replay_deltas = {
        'tau0.5_PropB_minus_base': LE.versus_n3(
            S, inp, eval_arms['N3-L-PropB-tau0.5']['per_case_ticks'], eval_arms['N3-L-base-tau0.5']['per_case_ticks']
        ),
        'tau0.2_PropB_minus_base': LE.versus_n3(
            S, inp, eval_arms['N3-L-PropB-tau0.2']['per_case_ticks'], eval_arms['N3-L-base-tau0.2']['per_case_ticks']
        ),
    }

    # 4. Cross-Model Comparison Table
    cross_model = build_cross_model_table(evidence, propb_stats, n5_2x_stats)

    summary_doc = {
        'schema': SCHEMA + '.summary',
        'identity': 'UNCONFIRMED',
        'exploratory': True,
        'gt_pinned_to_e8_r1': gt_set == 'original',
        'gates': {'G0a_pack_files_verified': n_files, 'gt_source': gt_set},
        'inputs': {
            'propb_pairs_sha256': sha_file(out / 'pairs.json'),
            'propb_answers_sha256': sha_file(propb_ans_path),
            'propb_ledger_sha256': sha_file(ledger_path) if ledger_path.is_file() else None,
            'n5_cache_sha256': n5_cache.sha256,
            'reid_sha256': reid.sha256,
            'code_sha256': {p: sha_file(ROOT / p) for p in CODE_FILES},
        },
        'sampling': {
            'seed': propb_pairs_doc['seed'],
            'totals': propb_pairs_doc['totals'],
            'family_counts': propb_pairs_doc['family_counts'],
        },
        'ledger': {
            'charged_calls': len(charged),
            'denied_calls': sum(r.get('outcome') == 'DENIED' for r in ledger_rows),
            'ledger_cost_usd': ledger_cost_usd,
        },
        'head_to_head_160_pairs': {
            'propb_lowlat_1x': propb_stats,
            'n5_high_2x_swap': n5_2x_stats,
            'n5_high_order0_1x': n5_1x_stats,
            'speedup_vs_n5_pair_p50': round(n5_2x_stats['latency_pair_p50_s'] / propb_stats['latency_pair_p50_s'], 2)
            if (n5_2x_stats['latency_pair_p50_s'] and propb_stats['latency_pair_p50_s']) else None,
            'cost_ratio_per_pair_vs_n5': round(propb_stats['usd_per_100_pairs'] / n5_2x_stats['usd_per_100_pairs'], 3)
            if (n5_2x_stats['usd_per_100_pairs'] and propb_stats['usd_per_100_pairs']) else None,
        },
        'n3l_closed_loop_replay_28_segments': {
            'latency_scaling': {
                'median_n5_pair_s': round(median_n5_pair_s, 4),
                'median_propb_s': round(median_propb_s, 4) if median_propb_s else None,
                'scale_factor': round(scale_factor, 4),
                'substituted_pairs': propb_source.substituted_pairs,
                'scaled_pairs': propb_source.scaled_pairs,
            },
            'b1_reference': {
                'follow_rate': round(b1['totals']['follow_rate'], 6),
                'wrong_s': E6.seconds_of(b1_counts['total'])['wrong_s'],
                'same_color_s': E6.seconds_of(b1_counts['total'])['same_color_s'],
                'false_lock_s': E6.seconds_of(b1_counts['total'])['false_lock_s'],
                'wrong_plus_false_lock_s': T.seconds(b1_counts['total']['wrong'] + b1_counts['total']['false_lock']),
                'lost_s': E6.seconds_of(b1_counts['total'])['lost_s'],
                'dp_correct': b1['totals'].get('dp_correct'),
                'dp_total': b1['totals'].get('dp_total', b1['totals'].get('dp_n', 116)),
            },
            'arms': replay_summary,
            'deltas': replay_deltas,
        },
        'cross_model_comparison': cross_model,
    }

    report_dir.mkdir(parents=True, exist_ok=True)
    summary_path = report_dir / 'summary.json'
    dump(summary_path, summary_doc)
    manifest_lines = [
        '# Proposal B Low-Latency Cloud VLM Pilot — Data Manifest',
        '',
        '- Issue: #928',
        '- Identity: `UNCONFIRMED` (exploratory; synthetic 28-segment benchmark; rebuilt E3 GT)',
        f'- `summary.json` SHA-256: `{sha_file(summary_path)}`',
        f'- Script `scripts/evaluation/tracker_propb_lowlat_vlm.py` SHA-256: `{sha_file(ROOT / "scripts/evaluation/tracker_propb_lowlat_vlm.py")}`',
        '',
        '## LOCAL Artifacts (not committed)',
        '',
        f'- `local/evidence/tracker-propb-20261205/pairs.json`: `{summary_doc["inputs"]["propb_pairs_sha256"]}` (regenerable via `sample`)',
        f'- `local/evidence/tracker-propb-20261205/answers.jsonl`: `{summary_doc["inputs"]["propb_answers_sha256"]}` (paid API cache; cannot be regenerated without paid calls)',
        f'- `local/evidence/tracker-propb-20261205/ledger/usage.jsonl`: `{summary_doc["inputs"]["propb_ledger_sha256"]}` (ApiGuard ledger; USD `{ledger_cost_usd}`)',
        '',
    ]
    (report_dir / 'MANIFEST.md').write_text('\n'.join(manifest_lines), encoding='utf-8')
    return summary_doc


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('step', choices=['sample', 'dry-run', 'ask', 'eval'])
    ap.add_argument('--out', type=Path, default=ROOT / 'local/evidence/tracker-propb-20261205')
    ap.add_argument('--n5-pairs', type=Path, default=ROOT / 'local/evidence/tracker-n5-cloud-20261201/r1/pairs.json')
    ap.add_argument('--n5-run', type=Path, default=ROOT / 'local/evidence/tracker-n5-cloud-20261201/r1')
    ap.add_argument('--evidence', type=Path, default=ROOT / 'local/evidence')
    ap.add_argument('--frames-report', type=Path, default=ROOT / 'report/tracker/data/n6/frames.json')
    ap.add_argument('--pack', type=Path, default=ROOT / 'local/evidence/e8-pack-20261128/pack')
    ap.add_argument('--mac-index', type=Path, default=ROOT / 'local/evidence/e8-pack-20261128/mac_index.json')
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--f4-report', type=Path, default=ROOT / 'local/evidence/f4-658-20261122/report.json')
    ap.add_argument('--reid', type=Path, default=ROOT / 'local/evidence/tracker-n6-20261130/scores.json')
    ap.add_argument('--report-dir', type=Path, default=ROOT / 'report/tracker/data/propb-lowlat-vlm')
    ap.add_argument('--reader', choices=['mock', 'openai'], default='openai')
    ap.add_argument('--max-out', type=int, default=DEFAULT_MAX_OUT)
    ap.add_argument('--reasoning-effort', choices=list(REASONING_EFFORT_CHOICES), default=DEFAULT_REASONING_EFFORT)
    ap.add_argument('--group-cap-usd', type=float, default=GROUP_CAP_USD)
    ap.add_argument('--target-n', type=int, default=TARGET_PAIRS)
    ap.add_argument('--seed', type=int, default=SEED)
    ap.add_argument('--workers', type=int, default=WORKERS)
    ap.add_argument('--limit', type=int)
    ap.add_argument('--config-fp', type=str, default=None)
    a = ap.parse_args(argv)

    if a.step == 'sample':
        doc = sample(a.n5_pairs, a.out, target_n=a.target_n, seed=a.seed)
        print(json.dumps({'totals': doc['totals'], 'family_counts': doc['family_counts']}, indent=1))
        return 0
    if a.step == 'dry-run':
        res = dry_run(a.out, a.evidence, max_out=a.max_out, reasoning_effort=a.reasoning_effort,
                      group_cap_usd=a.group_cap_usd)
        print(json.dumps(res, indent=1))
        return 0 if (res['within_group_cap'] and res['cumulative']['within_cap']) else 2
    if a.step == 'ask':
        crops = N5.Crops(a.evidence, a.frames_report)
        stop = N5.SendGate()
        if a.reader == 'openai':
            guard, cap = openai_guard(a.out, a.evidence, max_out=a.max_out, reasoning_effort=a.reasoning_effort,
                                      group_cap_usd=a.group_cap_usd)
            print(json.dumps({'runtime_guard_max_usd_total': cap, 'reasoning_effort': a.reasoning_effort, 'max_out': a.max_out}))
            reader = openai_reader(guard, stop=stop, max_out=a.max_out, reasoning_effort=a.reasoning_effort)
            cfg_fp = config_fingerprint(MODEL, DETAIL, a.max_out, a.reasoning_effort)
        else:
            reader = mock_reader
            cfg_fp = 'mock'
        res = ask(a.out, crops, reader, reader_name=a.reader, cfg_fp=cfg_fp, limit=a.limit, workers=a.workers, stop=stop)
        print(json.dumps(res, indent=1))
        return 0 if not res['stopped'] else 3
    if a.step == 'eval':
        gt_dirs = a.gt_dir or [
            a.evidence / 'e3-gt-rebuilt-20261130',
            a.evidence / 'e6-formal-20261127',
        ]
        cfg_fp = a.config_fp
        if cfg_fp is None and a.reader == 'openai':
            cfg_fp = config_fingerprint(MODEL, DETAIL, a.max_out, a.reasoning_effort)
        elif cfg_fp is None:
            cfg_fp = 'mock'
        doc = eval_run(
            a.out, a.report_dir, pack_root=a.pack, mac_index=a.mac_index, gt_dirs=gt_dirs,
            f4_report=a.f4_report, n5_run=a.n5_run, reid_scores=a.reid, evidence=a.evidence,
            reader=a.reader, cfg_fp=cfg_fp,
        )
        print(json.dumps({
            'head_to_head_160_pairs': doc['head_to_head_160_pairs'],
            'n3l_arms': {k: {m: v[m] for m in ('follow_rate', 'wrong_s', 'false_lock_s', 'wrong_plus_false_lock_s', 'lost_s', 'dp_correct', 'arrival_delay_p50_s')}
                         for k, v in doc['n3l_closed_loop_replay_28_segments']['arms'].items()},
            'ledger': doc['ledger'],
        }, indent=1))
        return 0
    return 1


if __name__ == '__main__':
    sys.exit(main())
