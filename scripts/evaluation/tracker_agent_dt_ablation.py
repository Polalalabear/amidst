"""Offline #948 fixed-question Agent × Digital Twin factorial replay."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
import importlib.util
import json
import math
from pathlib import Path
import random
import sys

import numpy as np

import tracker_n1 as n1
import tracker_n3 as n3
import tracker_n3_reid as n3l

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'report/tracker/data'
GRAPH = ROOT / 'configs/q1q5/graphs/r004/camera_graph_v3_1.json'
DT_REVISION = '3c7c5d19bdb1851d87f58bbabb615a1c03c51224'
DT_SCRIPT_SHA = '8f206fa6108c1376c06c36b7c932a809eb95dfa3944dca27a13931cd981fa0f2'
N1_REPORT_SHA = 'fbca7091c1f5594b88283e286c78c5847fdbe9b947700c42479e07611ccbf2cb'
N3L_REPORT_SHA = '2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13'
N5_LEDGER_SHA = 'dbcb75b31f7864fe0c945b31efae363cfc3f08fddb7bbfbdefe5ef2c2b884dec'
GRAPH_SHA = 'e250413a0d0a2aeb61bd98bb1763236b1e39127f919cee1ee3ca3bd906b78409'
ARMS = ('local', 'local_dt', 'openai', 'openai_dt')
PROPB_PAIRS_SHA = 'c0d9ccf6b3cb37c1fc373ad3bf7ccd34cb839bd0cc404cca3a41878258b607e9'
TAUS = (0.2, 0.5)
COUNTS = ('correct', 'wrong_or_wrong_camera', 'false_lock', 'lost', 'visible', 'blind', 'all')
METRICS = ('follow_pct', 'visible_wrong_pct', 'blind_false_lock_pct', 'visible_lost_pct', 'all_wrong_lock_pct')
CONTRASTS = {
    'agent_without_dt': (-1, 0, 1, 0),
    'agent_with_dt': (0, -1, 0, 1),
    'dt_without_agent': (-1, 1, 0, 0),
    'dt_with_agent': (0, 0, -1, 1),
    'agent_average': (-0.5, -0.5, 0.5, 0.5),
    'dt_average': (-0.5, 0.5, -0.5, 0.5),
    'interaction': (1, -1, -1, 1),
}


def sha(doc):
    return n1.sha_bytes(n1.dump_bytes(doc))


def pinned_bytes(path, digest):
    raw = path.read_bytes()
    if n1.sha_bytes(raw) != digest:
        raise SystemExit(f'PIN_MISMATCH {path.name}')
    return raw


def load_pilot(path):
    pinned_bytes(path, DT_SCRIPT_SHA)
    spec = importlib.util.spec_from_file_location('tracker_dt_softprior_pilot', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def freeze_questions(reference):
    """Keep the same query and Re-ID evidence even when the cloud channel is off."""
    return {cid: doc['log']['queries'] for cid, doc in reference.items()}


class FixedQuestions(n3l.N3LTracker):
    """Inject scheduled evidence through the normal N3-L accept and replay path."""

    def __init__(self, *args, questions, use_agent, **kwargs):
        super().__init__(*args, **kwargs)
        self.use_agent = use_agent
        self.questions_at = defaultdict(list)
        for question in questions:
            self.questions_at[question['t_e']].append(question)

    def _ask(self, tick, obs, asc, had, dets, last_tick):
        now = []
        for question in self.questions_at.get(tick, ()):
            members = tuple(question['members'])
            self.log['queries'].append(question if self.use_agent else {
                **question, 'status': 'DISABLED', 't_a': None, 'lr': None,
            })
            if question.get('temp_status') == 'APPLIED':
                temp = {'t_e': tick, 'members': members, 'lr': question['lr_temp'], 't_a': tick, 'temp': True}
                now.append(temp)
                self.log['temp'].append({
                    't_e': tick, 'members': list(members), 'lr_temp': temp['lr'],
                    'cloud_status': question['status'] if self.use_agent else 'DISABLED',
                    't_a': question['t_a'] if self.use_agent and question['status'] == 'ANSWERED' else None,
                })
            if self.use_agent and question['status'] == 'ANSWERED':
                arrival = question['t_a']
                cloud = {'t_e': tick, 'members': members, 'lr': question['lr'], 't_a': arrival}
                (now if arrival == tick else self.pending.setdefault(arrival, [])).append(cloud)
        return now


def replay(inp, questions, tracker_type, agent, tau, **options):
    results = {}
    for cid, meta in sorted(inp['cases'].items()):
        ticks, b1 = inp['ticks'][cid], inp['b1'][cid]
        params = dict(n1.PARAMS, tau_show=tau)
        tracker = tracker_type(cid, meta['cameras'], inp['graph'], n1.first_acquire(b1),
                               n3.A.reference_of(b1), n3.NullSource(), p=params,
                               questions=questions[cid], use_agent=agent, **options)
        rows, beliefs = zip(*(tracker.step3(row['tick'], row['cands'], row['dets'], ticks[-1]['tick'])
                              for row in ticks))
        tracker.log['effective'] = tracker.effective()
        problems = n1.check_format(list(rows), b1, ticks, meta['cameras'], list(beliefs), params)
        temp = [(q['t_e'], q['members'], q['lr_temp']) for q in questions[cid]
                if q.get('temp_status') == 'APPLIED']
        actual = [(q['t_e'], list(q['members']), q['lr_temp']) for q in tracker.log['temp']]
        if problems or tracker.pending or actual != temp:
            raise SystemExit(f'REPLAY_GATE {cid}: {problems[:5]}')
        results[cid] = {'rows': list(rows), 'beliefs': list(beliefs), 'log': tracker.log}
    problems = n3.check_causal(results) + n3l.check_a14(results, False)
    if problems:
        raise SystemExit(f'CAUSAL_OR_REID_GATE {problems[:5]}')
    return results


def rows_of(results):
    return {cid: doc['rows'] for cid, doc in results.items()}


def verify_rows(n1_rows, n3l_rows, n1_report, n3l_report):
    if set(n1_rows) != set(n1_report['per_case']) or set(n3l_rows) != set(n3l_report['arms']['N3-L']['cases']):
        raise SystemExit('FROZEN_CASES_DIFFER')
    for cid, rows in n1_rows.items():
        if sha(rows) != n1_report['per_case'][cid]['rows_sha256']:
            raise SystemExit(f'FROZEN_N1_ROWS_DIFFER {cid}')
    for cid, rows in n3l_rows.items():
        doc = {'schema': n3l.SCHEMA, 'case_id': cid, 'arm': 'N3-L', 'identity': 'UNCONFIRMED', 'rows': rows}
        if sha(doc) != n3l_report['arms']['N3-L']['cases'][cid]['sha256']:
            raise SystemExit(f'FROZEN_N3L_ROWS_DIFFER {cid}')


def replay_cell(inp, questions, pilot_path, hops, arm, tau):
    cls, options = FixedQuestions, {}
    if arm.endswith('_dt'):
        pilot = load_pilot(pilot_path)

        class FixedQuestionsWithDt(pilot.SoftPrior, FixedQuestions):
            "Use #929 DT weighting with the same scheduled evidence."

        cls, options = FixedQuestionsWithDt, {'hops': hops}
    print(f'Replaying {arm}, tau={tau}', flush=True)
    return replay(inp, questions, cls, arm.startswith('openai'), tau, **options)


def run_inference(evidence, pilot_path, workers):
    pack = n1.Pack(evidence / 'e8-pack-20261128/pack')
    inp = n1.load(pack)
    cache = n3.CacheSource(evidence / 'tracker-n5-cloud-20261201/r1')
    reid = n3l.ReidScores(evidence / 'tracker-n6-20261130/scores.json')
    n1_report = json.loads(pinned_bytes(DATA / 'n1/entry_a.json', N1_REPORT_SHA))
    n3l_report = json.loads(pinned_bytes(DATA / 'n3-l/arms_report.json', N3L_REPORT_SHA))
    if cache.sha256 != n3l_report['source_sha256'] or reid.sha256 != n3l_report['reid_sha256']:
        raise SystemExit('CACHE_OR_REID_PIN_MISMATCH')
    code_pins = {**n1_report['code_sha256'], **n3l_report['code_sha256']}
    for path, digest in code_pins.items():
        pinned_bytes(ROOT / path, digest)
    pilot = load_pilot(pilot_path)
    graph = json.loads(pinned_bytes(GRAPH, GRAPH_SHA))
    hops = pilot.camera_hops(graph)
    params = n1.PARAMS
    # #929 gate: the smallest possible weighted association clears numeric pruning.
    min_lr = min(1 / n3l.LR_CLAMP, *(v['lr'] for v in cache.entries.values() if v['lr'] is not None))
    base = (-math.expm1(-params['kappa_per_s'] * params['dt_s']) * params['reentry_per_tick']
            / params['floor_area_m2'] * params['color_mismatch'] / params['lambda_u_per_m2'])
    if base * pilot.ESCAPE_FLOOR * min_lr <= n1.PRUNE_RATIO:
        raise SystemExit('DT_ESCAPE_WEIGHT_COULD_TRIGGER_NUMERIC_PRUNING')

    print('Reproducing frozen dynamic N3-L and N1 baselines', flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        ref_job = pool.submit(n3l.run_all, inp, cache, reid, lspec=n3l.L_ARMS['N3-L'])
        n1_job = pool.submit(n1.run_all, inp)
        reference = ref_job.result()
        questions = freeze_questions(reference)
        n1_rows = rows_of(n1_job.result())
        verify_rows(n1_rows, rows_of(reference), n1_report, n3l_report)
        provenance = api_provenance(evidence, questions)
        print(f'Frozen baselines verified. API provenance: {json.dumps(provenance, sort_keys=True)}', flush=True)
        jobs = {(arm, tau): pool.submit(replay_cell, inp, questions, pilot_path, hops, arm, tau)
                for arm in ARMS for tau in TAUS}
        output, receipts = verify_cells(jobs, reference)
    return output, {'B1': inp['b1'], 'N1': n1_rows}, provenance, receipts, code_pins, cache.sha256, reid.sha256


def verify_cells(jobs, reference):
    output = {f'{tau:.1f}': {} for tau in TAUS}
    receipts = {}
    for arm in ARMS:
        agent = arm.startswith('openai')
        expected = sha({cid: doc['log']['accepted'] if agent else [] for cid, doc in reference.items()})
        anchor = None
        for tau in TAUS:
            result = jobs.pop((arm, tau)).result()
            rows = rows_of(result)
            belief_and_log = sha({c: (d['beliefs'], d['log']) for c, d in result.items()})
            if anchor is not None and anchor != belief_and_log:
                raise SystemExit(f'TAU_AFFECTED_INFERENCE {arm}')
            anchor = belief_and_log
            output[f'{tau:.1f}'][arm] = rows
            # Confirm identical accepted evidence in both DT settings and zero when muted.
            accepted = sha({cid: entry['log']['accepted'] for cid, entry in result.items()})
            if accepted != expected:
                raise SystemExit(f'ACCEPTANCE_SCHEDULE_CHANGED {arm}')
            if arm == 'openai' and tau == 0.5 and any(
                    result[cid]['beliefs'] != doc['beliefs'] or rows[cid] != doc['rows']
                    for cid, doc in reference.items()):
                raise SystemExit('FIXED_OPENAI_BASELINE_INFERENCE_CHANGED')
            print(f'Verified {arm}, tau={tau}', flush=True)
        receipts[arm] = {'belief_and_log_sha256_both_taus': anchor, 'accepted_schedule_sha256': accepted}
    return output, receipts


def percent_metrics(counts):
    correct, wrong, false_lock, lost, visible, blind, ticks = np.moveaxis(np.asarray(counts), -1, 0)
    return 100 * np.stack((correct / visible, wrong / visible, false_lock / blind, lost / visible,
                           (wrong + false_lock) / ticks), axis=-1)


def interval(samples):
    "Empirical percentile interval over the same paired family draw in every cell."
    ordered = np.sort(samples, axis=0)
    lo, hi = int(0.025 * len(ordered)), min(int(0.975 * len(ordered)), len(ordered) - 1)
    return {name: [round(float(ordered[i, j]), 6) for i in (lo, hi)] for j, name in enumerate(METRICS)}


def values(vector):
    return dict(zip(METRICS, map(lambda v: round(float(v), 6), vector)))


def score_counts(scored, inp, scorer, families):
    counts = {f: Counter() for f in families}
    for cid, classes in scored['classes'].items():
        if sorted(classes) != [row['tick'] for row in inp['ticks'][cid]]:
            raise SystemExit(f'SCORER_TICK_COVERAGE_DIFFERS {cid}')
        counts[inp['cases'][cid]['family']].update(classes.values())
    return np.array([
        (c['CORRECT'], c['WRONG_PERSON'] + c['WRONG_CAMERA'], c['FALSE_LOCK'], c['LOST'],
         sum(c[name] for name in scorer.VISIBLE_CLASSES), sum(c[name] for name in scorer.BLIND_CLASSES),
         c.total()) for c in counts.values()
    ], dtype=int)


def score(evidence, cells, references):
    """Open GT only after the inference outputs and receipts are finalized."""
    import tracker_stage0 as s0

    pack = s0.PinnedPack(evidence / 'e8-pack-20261128/pack', s0.PACK_MANIFEST_SHA)
    idx = json.loads(pinned_bytes(evidence / 'e8-pack-20261128/mac_index.json', s0.MAC_INDEX_SHA))
    f4 = json.loads(pinned_bytes(evidence / 'f4-658-20261122/report.json', s0.F4_REPORT_SHA))
    inp = s0.load_inputs(pack, idx, [evidence / 'e3-gt-rebuilt-20261130', evidence / 'e6-formal-20261127'])
    s0.check_tick_coverage(inp)
    if s0.check_gt_set(inp) != 'rebuilt':
        raise SystemExit('EXPECTED_REBUILT_E3_GT')
    scorer, regimes = s0.load_scorer(), s0.regimes(inp)
    families = sorted({meta['family'] for meta in inp['cases'].values()})
    if (len(inp['cases']), len(families)) != (28, 16):
        raise SystemExit('SCORE_COHORT_CHANGED')
    rng = random.Random(scorer.BOOT_SEED)
    indices = np.array([[rng.randrange(len(families)) for _ in families] for _ in range(scorer.BOOT_N)])
    baseline = s0.score_group(scorer, inp, references['B1'], regimes)
    compared, bad = s0.f4_case_differences(baseline['per_case'], f4)
    if compared != 16 or bad or {k: baseline['totals'][k] for k in s0.E8_B1} != s0.E8_B1:
        raise SystemExit('FROZEN_B1_SCORE_DIFFERS')
    expected = score_counts(baseline, inp, scorer, families)[:, -3:]
    if list(expected.sum(axis=0)) != [5450, 1608, 7058]:
        raise SystemExit('SCORING_DENOMINATORS_CHANGED')

    def evaluate(arms):
        reports, points, boot = {}, [], []
        for arm, rows in arms.items():
            counts = score_counts(s0.score_group(scorer, inp, rows, regimes), inp, scorer, families)
            if not np.array_equal(counts[:, -3:], expected):
                raise SystemExit(f'ARM_DENOMINATORS_CHANGED {arm}')
            totals = counts.sum(axis=0)
            point = percent_metrics(totals)
            replicates = percent_metrics(counts[indices].sum(axis=1))
            points.append(point)
            boot.append(replicates)
            reports[arm] = {
                'metrics_pct': values(point), 'ci95_pct': interval(replicates),
                'counts': dict(zip(COUNTS, totals.tolist())),
                'family_counts': {f: dict(zip(COUNTS, c.tolist())) for f, c in zip(families, counts)},
                'case_rows_sha256': {cid: sha(row) for cid, row in sorted(rows.items())},
            }
        return reports, np.asarray(points), np.asarray(boot)

    tables, contrasts = {}, {}
    for tau, table in cells.items():
        tables[tau], points, boot = evaluate(table)
        contrasts[tau] = {name: {'delta_pp': values(w @ points),
                                 'ci95_pp': interval(np.einsum('a,abm->bm', w, boot))}
                          for name, w in CONTRASTS.items()}
    return {
        'cohort': {'segments': 28, 'families': 16, 'tick_s': n1.PARAMS['dt_s'],
                   'visible_ticks': 5450, 'blind_ticks': 1608, 'all_ticks': 7058},
        'bootstrap': {'unit': 'paired family', 'replicates': scorer.BOOT_N, 'seed': scorer.BOOT_SEED, 'level': 0.95},
        'cells': tables, 'contrasts': contrasts, 'historical_references': evaluate(references)[0],
        'score_sources': {'pack_manifest_sha256': s0.PACK_MANIFEST_SHA, 'mac_index_sha256': s0.MAC_INDEX_SHA,
                          'f4_report_sha256': s0.F4_REPORT_SHA, 'gt_list_sha256': inp['gt_list_sha256'],
                          'gt_source_by_case': inp['gt_source_by_case'], 'scorer_sha256': s0.F4.SCORER_SHA},
    }


def api_provenance(evidence, questions):
    root = evidence / 'tracker-n5-cloud-20261201/r1'
    ledger = [json.loads(line) for line in pinned_bytes(root / 'ledger/usage.jsonl', N5_LEDGER_SHA).splitlines()]
    answers = [json.loads(line) for line in (root / 'answers.jsonl').read_bytes().splitlines()]
    paid = [r for r in ledger if r['outcome'] == 'OK']
    calls_model = {r['model'] for r in paid}
    if calls_model != {'gpt-6.1-terra'} or len(answers) != len(paid) or any(r['status'] != 'VALID' for r in answers):
        raise SystemExit('N5_API_PROVENANCE_CHANGED')
    all_queries = [q for case in questions.values() for q in case]
    status = Counter(q['status'] for q in all_queries)
    accepted = [q for q in all_queries if q['status'] == 'ANSWERED']
    arrived = [(q['t_a'] - q['t_e']) * n1.PARAMS['dt_s'] for q in accepted]
    unique = {(cid, q['t_e'], tuple(q['members'])): q for cid, case in questions.items() for q in case
              if q['status'] != 'TOO_SMALL'}
    propb_pairs_doc = json.loads(pinned_bytes(evidence / 'tracker-propb-20261205/pairs.json', PROPB_PAIRS_SHA))
    propb_keys = {(p['case_id'], p['tick'], tuple(sorted(p['members']))) for p in propb_pairs_doc['pairs']}
    if (propb_pairs_doc['source_pairs_sha256'] != n1.sha_bytes((root / 'pairs.json').read_bytes())
            or len(propb_keys) != 160 or len(unique) != len(all_queries) - status['TOO_SMALL']):
        raise SystemExit('PROPB_PAIRS_OR_SCHEDULE_KEYS_CHANGED')
    propb_overlap = propb_keys & unique.keys()
    return {
        'model': calls_model.pop(), 'detail': 'high', 'orders_per_pair': 2,
        'new_calls': 0, 'new_spend_usd': 0,
        'historical_guard_ok_calls': len(paid), 'historical_guard_outcomes': dict(Counter(r['outcome'] for r in ledger)),
        'historical_guard_estimated_usd': str(sum(Decimal(str(r['est_cost_usd'])) for r in paid)),
        'historical_ledger_sha256': N5_LEDGER_SHA,
        'historical_per_call_latency_p50_p95_s': [round(float(x), 3) for x in np.percentile(
            [r['api_s'] for r in answers], [50, 95])],
        'accepted_pair_latency_p50_p95_s': [round(float(x), 3) for x in np.percentile(arrived, [50, 95])],
        'status_counts': dict(status), 'questions_eligible': len(all_queries) - status['TOO_SMALL'],
        'openai_lr_applied': len(accepted),
        'reid_lr_applied': sum(q.get('temp_status') == 'APPLIED' for q in all_queries),
        'question_schedule_sha256': sha(questions),
        'proposal_b_sample_coverage': {
            'pairs_sha256': PROPB_PAIRS_SHA, 'sample_pairs': len(propb_keys),
            'overlap_with_fixed_eligible_queries': len(propb_overlap),
            'overlap_with_in_segment_cloud_evidence': sum(unique[k]['status'] == 'ANSWERED' for k in propb_overlap),
            'missing_for_fixed_cache_support': sum(q['status'] != 'NOT_CACHED' for q in unique.values()) - len(propb_overlap),
            'missing_for_all_fixed_eligible_queries': len(unique) - len(propb_overlap),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--dt-pilot', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    cells, refs, provenance, receipts, code, cache, reid = run_inference(args.evidence, args.dt_pilot, args.workers)
    report = score(args.evidence, cells, refs)
    report.update(schema='amidst.tracker-agent-dt-ablation.v1', identity='UNCONFIRMED',
                  physical_walkability='UNKNOWN', api=provenance, inference_receipts=receipts,
                  inference_sources={'n5_cache_sha256': cache, 'n6_reid_sha256': reid, 'code_sha256': code,
                                     'n1_report_sha256': N1_REPORT_SHA, 'n3l_report_sha256': N3L_REPORT_SHA,
                                     'dt_revision': DT_REVISION, 'dt_code_sha256': DT_SCRIPT_SHA, 'dt_graph_sha256': GRAPH_SHA})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
    print(f'Wrote {args.out} (28 segments, 16 families, zero API calls)')


if __name__ == '__main__':
    main()
