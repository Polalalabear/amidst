"""#884: aggregation, summary and figures of the evidence-channel sweep (report entry). SIMULATED CHANNEL, NOT MODEL CAPABILITY.

Reads the per-replay JSON of the LOCAL folder (``tracker_evidence_sweep.py --entry sweep``), applies the preregistered criteria (§4) and
writes ``cells.json``, ``summary.json`` and ``figures/``. No Ground Truth is read here: it only aggregates the tick counts the scoring side wrote.
"""
from __future__ import annotations

import json
import statistics
from pathlib import Path

DISCLAIMER = '模擬證據通道，不是模型能力'
AXIS_LABEL = {'auc': 'AUC', 'coverage': '覆蓋率', 'lat_p50_s': '延遲 p50（s）', 'lat_ratio': '延遲 p95／p50', 'ece': 'ECE（過度自信）',
              'consistency': '順序一致率', 'kappa': 'κ（錯誤持續性）'}


def evaluate(W, S, cell: dict, reps: list[dict], families: dict, b1: dict, n1_cases: dict | None) -> dict:
    """The §4 record of one cell from a list of replay records (all of its repetitions, or the first three for the map view)."""
    per_case = [r['per_case'] for r in reps]
    rep_totals = [W.totals_of(pc) for pc in per_case]
    mean_cases = W.mean_cases(per_case)
    b1_total = W.totals_of(b1['per_case'])
    verdict = W.cell_verdict(rep_totals, b1_total)
    ci = W.intervals(S, families, mean_cases, b1['per_case'])
    cls = W.classify(verdict, ci)
    n = len(reps)
    mean_t = {k: sum(t[k] for t in rep_totals) / n for k in W.COUNT_KEYS}
    follow = [t['correct'] / t['visible'] for t in rep_totals]
    errs = [t['wrong'] + t['false_lock'] for t in rep_totals]
    q = [r['questions'] for r in reps]
    asked = [x['questions_excluding_too_small'] for x in q]
    cov_real = [(a - x['status'].get('NOT_CACHED', 0) - x['status'].get('NO_ANSWER', 0)) / a if a else None for a, x in zip(asked, q)]
    cov_mean = statistics.mean(c for c in cov_real if c is not None) if any(c is not None for c in cov_real) else None
    status = {}
    for x in q:
        for k, v in x['status'].items():
            status[k] = status.get(k, 0) + v / n
    rq = [r['realised_quality'] for r in reps]

    def mean_of(key):
        v = [x[key] for x in rq if x.get(key) is not None]
        return round(statistics.mean(v), 4) if v else None
    classes = {}
    for r in reps:
        for k, v in r['classes'].items():
            classes[k] = classes.get(k, 0) + v / n
    out = {
        'id': cell['id'], 'params': cell['params'], 'tags': cell['tags'], 'repeats_used': n,
        'follow_rate': round(mean_t['correct'] / mean_t['visible'], 6),
        'follow_rate_repeats': {'min': round(min(follow), 6), 'max': round(max(follow), 6),
                                'std': round(statistics.pstdev(follow), 6) if n > 1 else 0.0, 'values': [round(x, 6) for x in follow]},
        'wrong_plus_false_lock_s': round(sum(errs) / n * 0.2, 2),
        'wrong_plus_false_lock_repeats_s': {'min': round(min(errs) * 0.2, 1), 'max': round(max(errs) * 0.2, 1)},
        'seconds': {k: round(mean_t[k] * 0.2, 2) for k in ('wrong', 'same_color', 'false_lock', 'lost')},
        'tick_means': {k: round(v, 3) for k, v in mean_t.items()},
        'classes_mean': {k: round(v, 2) for k, v in sorted(classes.items())},
        'dp_correct_mean': round(statistics.mean(r['dp_correct'] for r in reps), 2), 'dp_n': reps[0]['dp_n'],
        'verdict': verdict, 'criteria_mean': {k: verdict['mean'][k] for k in W.CKEY},
        'intervals_family_bootstrap': ci, **cls,
        'below_N3_coverage_gate': cov_mean is not None and cov_mean < 0.5,
        'questions_mean': {'asked_excluding_too_small': round(statistics.mean(asked), 1), 'status': {k: round(v, 1) for k, v in sorted(status.items())},
                           'realised_coverage': None if cov_mean is None else round(cov_mean, 4),
                           'replays': round(statistics.mean(x['replays'] for x in q), 1),
                           'max_replay_depth': max(x['max_replay_depth'] for x in q)},
        'realised_quality_mean': {k: mean_of(k) for k in ('auc', 'ece', 'consistency', 'answer_rate', 'lr_clip_share', 'lat_p50_s', 'lat_p95_s')},
        'false_lock_composition_rep1': reps[0]['false_lock_composition'],
        'rows_sha256_rep1': reps[0]['rows_sha256'],
    }
    if n1_cases is not None:
        from tracker_n3_eval import versus_n1
        fam_inp = {'cases': {c: {'family': f} for c, f in families.items()}}
        v = versus_n1(S, fam_inp, mean_cases, n1_cases)
        out['versus_n1'] = {k: v[k] for k in ('follow_rate_diff', 'follow_rate_diff_ci95_family_bootstrap', 'D1_follow_rate_gain_ci_excludes_0',
                                              'D2_trade_ratio_ge_2', 'versus_n1')}
    return out


def axis_points(records: dict, cells: dict, grid: dict, side: str, axis: str, sp: dict) -> list[dict]:
    """The tested values of one axis of one side with the cell result (or the INFEASIBLE mark)."""
    out = []
    for t in sorted((t for c in grid['cells'].values() for t in c['tags'] if t[0] == side and t[1] == axis), key=lambda t: t[2]):
        cid = next(c['id'] for c in grid['cells'].values() if t in c['tags'])
        rec = records.get(cid)
        if rec is None:
            out.append({'value': t[2], 'cell': cid, 'status': 'INFEASIBLE_OR_NOT_RUN', 'feasible': False, 'safe_feasible': False})
        else:
            out.append({'value': t[2], 'cell': cid, 'status': 'RUN', 'follow_rate': rec['follow_rate'], 'verdict': rec['verdict']['mean']['verdict'],
                        'feasible': rec['feasible'], 'safe_feasible': rec['safe_feasible'],
                        'wrong_plus_false_lock_s': rec['wrong_plus_false_lock_s'], 'below_N3_coverage_gate': rec['below_N3_coverage_gate']})
    return out


def sentence(rec: dict) -> str:
    p = rec['params']
    word = {'EFFECTIVE': '有效', 'PARTIAL': '部分', 'NOT_EFFECTIVE': '無效'}[rec['verdict']['mean']['verdict']]
    q = f"AUC={p['auc']}，ECE={p['ece']}，順序一致率={p['consistency']}，κ={p['kappa']}"
    return (f"在模擬證據通道〔品質＝{q}，覆蓋＝{p['coverage']}，延遲 p50＝{p['lat_p50_s']} s〕下，追蹤器對 B1 判準〔{word}〕；"
            f"這不代表任何實際模型通過。")


def main(a, W) -> int:
    fits = json.loads((a.out / 'fit.json').read_bytes())
    gates = json.loads((a.out / 'gates.json').read_bytes())
    if not gates.get('passed'):
        raise SystemExit('GATES_NOT_PASSED')
    import tracker_stage0 as T
    S = T.load_scorer()
    grid = W.build_grid()
    cells = W.feasible_cells(grid, fits)
    families = gates['case_family']
    b1 = json.loads((a.local / 'b1_counts.json').read_bytes())
    n1 = json.loads((a.local / 'n1_counts.json').read_bytes())
    sp = W.SWEEP_PARAMS
    records, map_view, missing = {}, {}, []
    for cid, c in sorted(cells.items()):
        reps = W.read_reps(a.local, c)
        if len(reps) < min(c['reps'], 3):
            missing.append({'cell': cid, 'have': len(reps), 'planned': c['reps']})
            continue
        for r in reps:
            if r['A2_A7_format_failures'] or r['A10_causal_failures']:
                raise SystemExit(f'STOP_2_G4_FAILED {cid} rep{r["rep"]}')
        records[cid] = {**evaluate(W, S, c, reps, families, b1, n1['per_case']), 'repeats_planned': c['reps']}
        if c['kind'] != 'map_only' and len(reps) > 3 and c['in_maps']:
            map_view[cid] = evaluate(W, S, c, reps[:3], families, b1, None)
    ordered = {cid: records[cid] for cid in sorted(records)}
    W._dump(a.out / 'cells.json', {'schema': W.SCHEMA, 'disclaimer': DISCLAIMER, 'grid_counts': grid['counts'], 'missing': missing,
                                   'infeasible_fits': fits['infeasible'], 'cells': ordered,
                                   'map_view_first_3_repeats': {k: {x: v[x] for x in ('follow_rate', 'feasible', 'safe_feasible', 'verdict')}
                                                                 for k, v in map_view.items()}})
    # axes
    axes = {}
    for side, sweeps in (('R0', sp['sweeps_from_R0']), ('S', sp['sweeps_from_S'])):
        for axis in sweeps:
            pts = axis_points(records, cells, grid, side, axis, sp)
            axes[f'{side}:{axis}'] = {'points': pts, 'brackets': W.axis_brackets([p for p in pts if p['status'] == 'RUN']),
                                      'any_feasible': any(p['feasible'] for p in pts), 'any_safe': any(p['safe_feasible'] for p in pts)}
    # maps (first 3 repetitions when a cell has more)
    maps = {}
    for name, m in sp['maps'].items():
        mat = []
        for y in m['y_values']:
            row = []
            for x in m['x_values']:
                cid = next(c['id'] for c in grid['cells'].values() if any(t[0] == f'map{name}' and t[2] == x and t[4] == y for t in c['tags']))
                r = map_view.get(cid) or records.get(cid)
                row.append(None if r is None else {'cell': cid, 'follow_rate': r['follow_rate'], 'feasible': r['feasible'],
                                                  'safe_feasible': r['safe_feasible'], 'verdict': r['verdict']['mean']['verdict'],
                                                  'below_N3_coverage_gate': r['below_N3_coverage_gate'], 'repeats': r['repeats_used']})
            mat.append(row)
        maps[name] = {'x': m['x'], 'x_values': m['x_values'], 'y': m['y'], 'y_values': m['y_values'], 'fixed': m['fixed'], 'cells': mat}
    # reference points and surface validity
    base_ids = {k: W._cid({**W.sim_config(grid, k)['params']}) for k in ('R0', 'S')}
    queue_ids = {k: W._cid({**sp['bases'][k], 'latency': 'queue'}) for k in ('R0', 'S')}
    summary = {'schema': W.SCHEMA, 'disclaimer': DISCLAIMER, 'preregistration_sha256': W.PREREG_SHA,
               'grid_counts': grid['counts'], 'missing': missing, 'infeasible_fits': fits['infeasible'],
               'axes': axes, 'maps': maps, 'reference_published': W.REF_SHARES,
               'bases': {k: {'cell': cid, 'sentence': sentence(records[cid]) if cid in records else None,
                             'follow_rate': records.get(cid, {}).get('follow_rate'), 'verdict': records.get(cid, {}).get('verdict', {}).get('mean', {}).get('verdict'),
                             'feasible': records.get(cid, {}).get('feasible'), 'safe_feasible': records.get(cid, {}).get('safe_feasible')}
                         for k, cid in base_ids.items()}}
    summary['queue_points'] = queue_comparison(W, a.local, grid, records, base_ids, queue_ids)
    r0 = records.get(base_ids['R0'])
    if r0:
        summary['surface_validity_R0_vs_N3'] = {'R0_follow_rate': r0['follow_rate'], 'N3_main_follow_rate': 0.5154, 'N3_raw': 0.5105,
                                               'N3_oracle': 0.5385, 'diff_to_N3_main_pt': round((r0['follow_rate'] - 0.5154) * 100, 2),
                                               'exceeds_5pt': abs(r0['follow_rate'] - 0.5154) > 0.05,
                                               'R0_lost_s': r0['seconds']['lost'], 'R0_wrong_plus_false_lock_s': r0['wrong_plus_false_lock_s'],
                                               'R0_arrives_after_end_mean': r0['questions_mean']['status'].get('ARRIVES_AFTER_END', 0)}
    W._dump(a.out / 'summary.json', summary)
    from tracker_evidence_sweep_figures import make_figures
    make_figures(a.out / 'figures', summary, ordered)
    print(json.dumps({'cells': len(ordered), 'missing': len(missing), 'bases': summary['bases'],
                      'surface_validity': summary.get('surface_validity_R0_vs_N3')}, indent=1, ensure_ascii=False))
    return 0


def queue_comparison(W, local: Path, grid: dict, records: dict, base_ids: dict, queue_ids: dict) -> dict:
    """§4.5: measured vs queue; extra arrival delay on the questions asked in both modes, and the dropped / late counts."""
    out = {}
    for k in ('R0', 'S'):
        qc, mc = grid['cells'].get(queue_ids[k]), grid['cells'].get(base_ids[k])
        if not qc or not mc or queue_ids[k] not in records or base_ids[k] not in records:
            continue
        diffs, n_both = [], 0
        for rep in range(1, min(qc['reps'], mc['reps']) + 1):
            pq = local / 'cells' / qc['id'] / f'rep{rep}.json'
            pm = local / 'cells' / mc['id'] / f'rep{rep}.json'
            if not (pq.is_file() and pm.is_file()):
                continue
            q, m = json.loads(pq.read_bytes()).get('queries'), json.loads(pm.read_bytes()).get('queries')
            if not q or not m:
                continue
            for cid in q:
                mm = {(x[0], tuple(x[1])): x for x in m.get(cid, []) if x[3] is not None}
                for x in q[cid]:
                    y = mm.get((x[0], tuple(x[1])))
                    if x[3] is not None and y is not None:
                        diffs.append((x[3] - y[3]) * 0.2)
                        n_both += 1
        rq, rm = records[queue_ids[k]], records[base_ids[k]]
        out[k] = {'measured_cell': base_ids[k], 'queue_cell': queue_ids[k],
                  'follow_rate': {'measured': rm['follow_rate'], 'queue': rq['follow_rate']},
                  'verdict': {'measured': rm['verdict']['mean']['verdict'], 'queue': rq['verdict']['mean']['verdict']},
                  'extra_arrival_s_mean_on_common_questions': round(statistics.mean(diffs), 3) if diffs else None,
                  'extra_arrival_s_p95': round(sorted(diffs)[int(0.95 * (len(diffs) - 1))], 3) if diffs else None,
                  'common_questions': n_both,
                  'late_dropped_mean': {'measured': rm['questions_mean']['status'].get('LATE_DROPPED', 0),
                                        'queue': rq['questions_mean']['status'].get('LATE_DROPPED', 0)},
                  'arrives_after_end_mean': {'measured': rm['questions_mean']['status'].get('ARRIVES_AFTER_END', 0),
                                             'queue': rq['questions_mean']['status'].get('ARRIVES_AFTER_END', 0)},
                  'reference_N3_queue_follow_rate': 0.4462}
    return out
