"""E8b visual patrol: Mac scoring and the pre-registered decision (#834 §3–§6). SCORING SIDE (reads GT through the pinned scorer).

  python scripts/evaluation/e8b_vispatrol_score.py --run local/evidence/e8b-oai-<date>/r1/e8b-openai-run-<date>-r1.zip \
      --model OAI --pack local/evidence/e8-vega-pack-20261129/pack --e8-pack local/evidence/e8-pack-20261128/pack \
      --mac-index local/evidence/e8-pack-20261128/mac_index.json --out local/evidence/e8b-oai-<date>/score-r1 \
      [--other-p QWEN7B=<p or none>]

Runs ``e8_vega_score_run.score`` unchanged (per-case and pooled 1 Hz scores against the same-time Baseline, points, stop-rule rates), then
adds P1 (selection hit vs the uniform guess, exact Poisson-binomial, Holm over OAI and QWEN7B), the position-bound check, the
verdict, and the secondary numbers read from the run records (API latency, confidence, cost). Writes E8B_RESULTS.json / .md and
the scorer's own E8_VEGA_RESULTS.json in --out. The run is incomplete for the Vega layout (no latency / period for OAI), so the
expansion latency check is the cross-hardware estimate of §7 item 3.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import e8_vega_score_run as R  # noqa: E402
from amidst.evaluation import e8_vega as V  # noqa: E402
from amidst.evaluation import e8_vega_score as VS  # noqa: E402
from amidst.evaluation import e8b_vispatrol_score as B  # noqa: E402

MODELS = ('OAI', 'QWEN7B')
VEGA_R2_DETECTOR_SIDE_P95_S = 0.138      # #834 §7 item 3: Colab L4, warm


def records_of(run_dir: Path) -> list[dict]:
    out = []
    for p in sorted((run_dir / 'quality').glob('*.json')):
        out += json.loads(p.read_text())['result']['records']
    return out


def secondary(recs: list[dict]) -> dict:
    tops = [((r.get('raw') or {}).get('reply_top') or (r.get('raw') or {})) for r in recs]
    api = [t.get('api_s') for t in tops if isinstance(t.get('api_s'), (int, float))]
    wall = [r['timestamps']['vega_s'] for r in recs]
    conf = [(r.get('raw') or {}).get('confidence') for r in recs if r['n_candidates'] >= 2]
    conf = [c for c in conf if isinstance(c, (int, float))]
    cost = [t.get('cost_usd') for t in tops if isinstance(t.get('cost_usd'), (int, float))]
    probes = [r['order_probe'] for r in recs if r.get('order_probe')]
    n = len(recs)
    return {'calls_quality': n, 'probes': len(probes),
            'ask_wall_s': {'p50': V.percentile(wall, .5), 'p95': V.percentile(wall, .95), 'max': max(wall) if wall else None},
            'api_s': {'p50': V.percentile(api, .5), 'p95': V.percentile(api, .95)} if api else 'NOT_RECORDED',
            'confidence_2plus_median': V.percentile(conf, .5) if conf else None,
            'cost_quality_usd': round(sum(cost), 6) if cost else None,
            'cost_per_call_usd_mean': round(sum(cost) / len(cost), 6) if cost else None,
            'rates': {s: round(sum(1 for r in recs if r['status'] == s) / n, 4) for s in ('INVALID_ID', 'ERROR', 'ABSTAIN')} if n else None,
            'probe_same_choice_rate': round(sum(1 for p in probes if p['same_choice']) / len(probes), 4) if probes else None,
            'finish_reasons': sorted({str(t.get('finish_reason')) for t in tops})}


def parse_other(vals: list[str]) -> dict:
    out = {m: None for m in MODELS}
    for v in vals or []:
        k, _, p = v.partition('=')
        out[k] = None if p.lower() in ('', 'none') else float(p)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run', type=Path, required=True)
    ap.add_argument('--model', choices=MODELS, required=True)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--e8-pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--other-p', action='append', default=[], help='MODEL=p (the other model\'s P1 p-value, or none if not run)')
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out) as tmp:
        run_dir = R.open_run(a.run, Path(tmp))
        res = R.score(run_dir, a.pack, a.e8_pack, a.mac_index)
        recs = records_of(run_dir)
    res['inputs'] = {'run': str(a.run), 'run_sha256': R.sha256_file(a.run) if a.run.is_file() else 'DIRECTORY'}
    (a.out / 'E8_VEGA_RESULTS.json').write_text(json.dumps(res, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
    points = [p for ps in res['points'].values() for p in ps]
    p1 = B.p1_summary(points)
    pv = parse_other(a.other_p)
    pv[a.model] = p1['p_one_tailed']
    tests = B.holm(pv)
    pos = B.position_bound(res['stop_rule'])
    ver = B.verdict(p1, tests[a.model], pos)
    sec = secondary(recs)
    api_p95 = sec['api_s']['p95'] if isinstance(sec['api_s'], dict) else None
    pooled = res['pooled']
    p2 = {'model_1hz': {k: pooled['VEGA_1HZ'].get(k) for k in ('follow_rate', 'wrong_camera_s', 'wrong_person_only_s', 'lost_s',
                                                               'false_lock_s', 'visible_ticks')},
          'b1_1hz': {k: pooled['B1_1HZ'].get(k) for k in ('follow_rate', 'wrong_camera_s', 'wrong_person_only_s', 'lost_s',
                                                         'false_lock_s', 'visible_ticks')}}
    p2['model_1hz']['correct'] = (pooled['VEGA_1HZ'].get('counts') or {}).get('CORRECT')
    p2['b1_1hz']['correct'] = (pooled['B1_1HZ'].get('counts') or {}).get('CORRECT')
    if res.get('latency'):              # QWEN: same-GPU RT-DETR + reader latency run (Vega notebook cell 7)
        exp = dict(res['expansion'], latency_note='measured in the run (same GPU, same process)')
    else:                               # OAI: #834 §7 item 3 cross-hardware estimate
        est_e2e = VEGA_R2_DETECTOR_SIDE_P95_S + api_p95 if api_p95 is not None else None
        exp = VS.expansion_decision(pooled['VEGA_1HZ'], pooled['B1_1HZ'], None)
        exp['checks']['latency_p95_le_1s'] = (est_e2e <= 1.0) if est_e2e is not None else 'MISSING'
        exp['end_to_end_p95_s'] = est_e2e
        exp['latency_note'] = 'cross-hardware estimate: Vega r2 RT-DETR detector side p95 0.138 s (Colab L4) + OAI API p95 (Mac)'
        exp['expand_to_28'] = all(v is True for v in exp['checks'].values())
    out = {'schema_version': 'e8b_vispatrol_results_v1', 'issue': 834, 'model': a.model, 'identity': 'UNCONFIRMED',
           'scorer_sha256': res['scorer_sha256'], 'run_notes': res['run_notes'], 'inputs': res['inputs'], 'missing': res['missing'],
           'p1': p1, 'holm': tests, 'position': pos, 'verdict': ver, 'p2': p2, 'stop_rule': res['stop_rule'],
           'categories_total': res['categories_total'], 'diag_e3c2_t78': {k: (res['diag_e3c2_t78'] or {}).get(k) for k in (
               'status', 'choice', 'chosen_camera', 'qualifying_ids', 'category')}, 'secondary': sec, 'expansion': exp,
           'latency': res.get('latency'), 'per_case': {cid: {'scores': c['scores'], 'statuses': c['statuses'], 'order_probe': c['order_probe']}
                        for cid, c in res['per_case'].items()},
           'reference': {'uniform_expected_r2': B.UNIFORM_R2_EXPECTED, 'always_first_r2': B.FIRST_OPTION_HITS_R2,
                         'vega_r2_hits': B.VEGA_R2_HITS}}
    (a.out / 'E8B_RESULTS.json').write_text(json.dumps(out, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
    print(json.dumps({k: out[k] for k in ('p1', 'holm', 'position', 'verdict', 'p2', 'stop_rule', 'secondary', 'expansion',
                                          'diag_e3c2_t78')}, indent=1, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
