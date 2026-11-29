"""E8b visual patrol, OAI group on the Mac (#834). INFERENCE SIDE: reads only the Vega pack (no GT), calls OpenAI through ApiGuard.

  # offline estimate, no network, no key read:
  python scripts/evaluation/e8b_vispatrol_run.py --dry-run --pack local/evidence/e8-vega-pack-20261129/pack \
      --out local/evidence/e8b-oai-<date>/dry
  # mock reader, no network (pipeline check):
  python scripts/evaluation/e8b_vispatrol_run.py --smoke --pack ... --out <scratch>/smoke
  # the one formal run (pre-registration §6: once per model):
  python scripts/evaluation/e8b_vispatrol_run.py --execute --pack ... --out local/evidence/e8b-oai-<date>/r1

The run reuses ``e8_vega.quality_replay`` unchanged (129 rounds, reversed-order probe on 2+ candidate rounds, E3-C2 tick 78
diagnostic, first-10 check) with the ``e8b_vispatrol.openai_ask`` adapter. Output layout = the Vega notebook's (quality/<case>.json,
RUN_NOTES.json, MANIFEST.sha256, one zip), so ``e8_vega_score_run.py`` and ``e8b_vispatrol_score.py`` read it directly.
No latency run and no period replay for OAI (§7 item 3). Every paid call: ``ApiGuard.run`` (caller e8b_vispatrol), ledger in
``<out>/ledger/usage.jsonl``; the group cap ``MAX_USD`` 2.00 is the guard's total budget for that ledger.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from amidst.evaluation import e8_vega as V  # noqa: E402
from amidst.evaluation import e8b_vispatrol as E  # noqa: E402
from amidst.q1q5 import api_budget as ab  # noqa: E402

PRICE_TABLE = ROOT / 'configs' / 'agent_eval' / 'wp5_price_table_v1.json'
LEDGER_BASELINE_USD = 48.22          # D413 platform reconciliation (RECONCILIATION_20261127.json)
CUMULATIVE_CAP_USD = 90.0            # D359
TYPICAL_OUT = 80
FIRST_CHECK_N = E.FIRST_CHECK_N


def prices() -> dict:
    t = json.loads(PRICE_TABLE.read_text())['models']
    return {v['api_model_id']: {'input_usd_per_mtok': v['input_usd_per_mtok'], 'output_usd_per_mtok': v['output_usd_per_mtok']}
            for v in t.values()}


def guard_config(max_usd: float) -> ab.GuardConfig:
    return ab.GuardConfig(enabled=True, max_usd_total=max_usd, max_usd_per_day=max_usd, max_calls_per_day=400,
                          max_usd_per_call=0.01, max_tokens_per_call=4000, max_calls_per_min=60, prices=prices())


def load_frame_fn(pack_root: Path):
    from PIL import Image

    def load(rel):
        with Image.open(pack_root / rel) as im:
            return im.convert('RGB')
    return load


def dry_run(pack: dict, model: str = E.OAI_MODEL, max_usd: float = E.OAI_MAX_USD) -> dict:
    """Offline estimate over the pack's real rounds (no image is rendered: mosaic size from the layout rule)."""
    rows = []
    for cid, case in pack['cases'].items():
        st = V.PatrolState.from_start(case['start'])
        for r in pack['rounds'][cid]:
            if r['tick'] <= 0 or r['tick'] % V.PATROL_STRIDE:
                continue
            size = V.mosaic_size(len(case['cameras']), len(r['cands']))
            req = V.build_request(case_id=cid, tick=r['tick'], cands=r['cands'], cameras=case['cameras'], adjacency=case['adjacency'],
                                  state=st, mosaic_layout={'size': list(size), 'missing_frames': []}, image_sha='DRY')
            rows.append({'n': len(r['cands']), 'est': E.estimate_prompt_tokens(req['questions'], size), 'size': size})
    n2 = sum(1 for x in rows if x['n'] >= 2)
    calls = len(rows) + n2 + 1                     # quality + reversed-order probes + E3-C2 t78 diagnostic
    avg_in = round(sum(x['est'] for x in rows) / len(rows))
    p = prices()
    worst = ab.estimate_run(questions=calls, model=model, avg_prompt_tokens=max(x['est'] for x in rows),
                            avg_output_tokens=E.OAI_MAX_OUT, prices=p, config=guard_config(max_usd))
    mean_worst = ab.estimate_run(questions=calls, model=model, avg_prompt_tokens=avg_in, avg_output_tokens=E.OAI_MAX_OUT, prices=p)
    typical = ab.estimate_run(questions=calls, model=model, avg_prompt_tokens=avg_in, avg_output_tokens=TYPICAL_OUT, prices=p)
    return {'model': model, 'rounds_1hz': len(rows), 'rounds_2plus': n2, 'calls': calls,
            'mosaic_sizes': sorted({tuple(x['size']) for x in rows}), 'prompt_tokens_min_avg_max': [min(x['est'] for x in rows), avg_in,
                                                                                                 max(x['est'] for x in rows)],
            'worst_case_all_max_prompt': worst, 'worst_case_mean_prompt': mean_worst, 'typical_out_80': typical,
            'max_usd': max_usd, 'within_cap': worst['est_total_usd'] <= max_usd,
            'cumulative': {'baseline_usd': LEDGER_BASELINE_USD, 'after_worst_usd': round(LEDGER_BASELINE_USD + worst['est_total_usd'], 4),
                           'cap_usd': CUMULATIVE_CAP_USD,
                           'within_cap': LEDGER_BASELINE_USD + worst['est_total_usd'] <= CUMULATIVE_CAP_USD}}


def git_head() -> str:
    try:
        return subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
    except Exception:
        return 'UNKNOWN'


def run(pack_root: Path, out: Path, ask, *, label: str, backend: str, smoke: bool, ledger: Path | None) -> dict:
    from amidst.evaluation.e7_decider_eval import verify_manifest_sha256
    man = verify_manifest_sha256(pack_root)
    pack = V.load_pack(pack_root)
    load = load_frame_fn(pack_root)
    fp = {'git_commit': git_head(), 'smoke': smoke, 'pack_manifest_sha256': man.get('manifest_sha256') if isinstance(man, dict) else None,
          'reader': backend, 'run_label': label, 'adapter': E.SCHEMA_ADAPTER}
    out.mkdir(parents=True, exist_ok=True)
    quality, state = {}, {'first': None}
    deviations, stopped = [], None

    def check(records):
        if state['first'] is None and len(records) == FIRST_CHECK_N:
            try:
                state['first'] = E.first10_check(records)
            except RuntimeError as exc:
                (out / 'FIRST_CHECK_FAILED.json').write_text(V.dumps({'error': str(exc), 'records': records}) + '\n')
                raise
            print('FIRST-10 CHECK PASS:', json.dumps(state['first']['statuses']), flush=True)

    t_all = time.perf_counter()
    try:
        for cid, case in pack['cases'].items():
            done = V.load_result(out, 'quality', cid, fp)
            if done is not None:
                quality[cid] = done
                print(cid, 'resumed', done['counts'], flush=True)
                continue
            diag = pack['info'].get('diag_point') or {}
            t0 = time.perf_counter()
            res = V.quality_replay(case, pack['rounds'][cid], ask, load, load(case['ref']),
                                   diag_tick=diag.get('tick') if diag.get('case_id') == cid else None,
                                   save_mosaic=V.mosaic_saver(out, 'quality'), on_record=check, order_probe=True)
            res['wall_s'] = time.perf_counter() - t0
            V.save_result(out, 'quality', cid, res, fp)
            quality[cid] = res
            print(f"{cid}: {len(res['records'])} rounds in {res['wall_s']:.1f} s, statuses {res['counts']}", flush=True)
    except E.GuardDenied as exc:
        stopped = f'GUARD_DENIED {exc}'
        deviations.append(f'[{label}] stopped by ApiGuard: {exc}; finished cases listed, the rest NOT RUN')
    if state['first'] is None and quality:
        state['first'] = E.first10_check(next(iter(quality.values()))['records'])
    recs = [r for q in quality.values() for r in q['records']]
    probe = V.order_probe_summary(recs) if recs else None
    spend = ledger_total(ledger) if ledger else 0.0
    notes = {'schema_version': 'e8b_vispatrol_run_notes_v1', 'experiment': 'E8b', 'issue': 834, 'notebook_version': f'mac-{backend}',
             'git_commit': fp['git_commit'], 'smoke_mode': smoke, 'run_label': label, 'reader_provenance': E.provenance(backend),
             'vega_provenance': E.provenance(backend), 'hardware': {'gpu_name': 'NONE (Mac, remote API)' if backend == 'openai' else 'NONE'},
             'pack_manifest_sha256': fp['pack_manifest_sha256'], 'pack_info': pack['info'], 'first_check': state['first'],
             'order_probe': probe, 'calls': {'quality': len(recs), 'diag': sum(1 for q in quality.values() if q.get('diag')),
                                             'probes': sum(1 for r in recs if r.get('order_probe'))},
             'deviations': deviations, 'stopped': stopped, 'identity_status': 'UNCONFIRMED', 'cost_usd': round(spend, 6),
             'ledger': str(ledger) if ledger else None, 'wall_s': round(time.perf_counter() - t_all, 1),
             'latency_run': 'NOT_RUN (#834 §7 item 3)', 'period_replay': 'NOT_RUN (#834 §7 item 3)'}
    tag = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d')
    pkg = V.package_vega_run(out, f'e8b-{backend}-run-{tag}-{label}', notes)
    return {'notes': notes, 'package': pkg}


def ledger_total(ledger_dir: Path) -> float:
    p = Path(ledger_dir) / ab.LEDGER_NAME
    if not p.is_file():
        return 0.0
    tot = 0.0
    for ln in p.read_text().splitlines():
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if r.get('outcome') != 'DENIED' and isinstance(r.get('est_cost_usd'), (int, float)):
            tot += r['est_cost_usd']
    return tot


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--dry-run', action='store_true', help='offline cost estimate (no network, no key)')
    mode.add_argument('--smoke', action='store_true', help='mock reader, no network')
    mode.add_argument('--execute', action='store_true', help='the formal OAI run (paid, through ApiGuard)')
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--label', default='r1')
    ap.add_argument('--max-usd', type=float, default=E.OAI_MAX_USD)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    pack = V.load_pack(a.pack)
    est = dry_run(pack, max_usd=a.max_usd)
    (a.out / 'PRECHECK.json').write_text(json.dumps(est, indent=1, default=list) + '\n')
    if a.dry_run:
        print(json.dumps(est, indent=1, default=list))
        return 0
    if a.smoke:
        res = run(a.pack, a.out, E.mock_ask, label=a.label, backend='mock', smoke=True, ledger=None)
    else:
        if sys.platform != 'darwin':
            raise SystemExit('PAID_E8B_RUN_REQUIRES_MAC')
        if not (est['within_cap'] and est['cumulative']['within_cap']):
            raise SystemExit(f"DRY_RUN_OVER_CAP {est['worst_case_all_max_prompt']['est_total_usd']} > {a.max_usd}")
        if not math.isfinite(a.max_usd) or a.max_usd <= 0 or a.max_usd > E.OAI_MAX_USD:
            raise SystemExit('MAX_USD_OUT_OF_RANGE')
        ledger = a.out / 'ledger'
        guard = ab.ApiGuard(guard_config(a.max_usd), usage_dir=ledger)
        res = run(a.pack, a.out, E.openai_ask(guard), label=a.label, backend='openai', smoke=False, ledger=ledger)
    print(json.dumps({'package': res['package'], 'cost_usd': res['notes']['cost_usd'], 'stopped': res['notes']['stopped'],
                      'order_probe': res['notes']['order_probe']}, indent=1))
    return 0 if not res['notes']['stopped'] else 3


if __name__ == '__main__':
    raise SystemExit(main())
