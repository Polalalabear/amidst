"""#884 / #845: evidence-channel sweep -- the operating range of the tracker (N1 + N3 likelihood-ratio hook) against a SIMULATED vision-model
channel. SCORING SIDE. SIMULATION, NOT MODEL CAPABILITY. 0 USD.

Preregistration (frozen, SHA-256 ``55e54965…``, D487): ``docs/evaluation/tracker_evidence_channel_sweep_20261202/PREREG_FROZEN.md``.
The grid, thresholds and criteria below are copied from it and a test compares ``SWEEP_PARAMS`` with its JSON block.

The only thing Ground Truth does here is give the bit ``y`` (is the representative box of the question the target) and the label class used as
the persistence group (kappa) -- exactly the role of ``tracker_n3_eval.OracleSource``. The generator (``evidence_channel_sim``) never sees GT; the
trackers (``tracker_n1`` / ``tracker_n3``, frozen) never see GT and never learn the label (the record's class is the constant 'SIM').

Entries:
  fit     fit the generator's knobs on the synthetic sample (§2.4, G6); writes ``fit.json`` before any replay
  gates   LOCAL gates G0-G8 (§6.2), stage-0 style; writes ``gates.json`` (+ Baseline / N1 per-case tick counts); no effect number is looked at
  sweep   every (cell, repetition) replay of the 28 segments, ``--workers`` processes; one JSON per replay in the LOCAL folder; resumable
  report  aggregate: C1-C5 vs Baseline per cell (repeat-mean and every repeat), 16-family bootstrap, operating range, summary, figures

  PYTHONPATH=src python scripts/evaluation/tracker_evidence_sweep.py --entry fit --out <docs dir>
  PYTHONPATH=src python scripts/evaluation/tracker_evidence_sweep.py --entry gates --pack <pack> --mac-index <idx> --gt-dir <e3> --gt-dir <e6> \
    --allow-rebuilt-gt --f4-report <report.json> --ledger <usage.jsonl> --local <dir> --out <docs dir>
  PYTHONPATH=src python scripts/evaluation/tracker_evidence_sweep.py --entry sweep --workers 4 ... --local <dir> --out <docs dir>
  PYTHONPATH=src python scripts/evaluation/tracker_evidence_sweep.py --entry report --local <dir> --out <docs dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing as mp
import shutil
import sys
import time
from collections import Counter
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence_channel_sim as E  # noqa: E402
import tracker_n1 as N  # noqa: E402
import tracker_n1_eval as N1E  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_eval as N3E  # noqa: E402
import tracker_n6_appearance as A  # noqa: E402
import tracker_n6_eval as E6  # noqa: E402
import tracker_stage0 as T  # noqa: E402

from amidst.evaluation import e8_handoff as H  # noqa: E402

SCHEMA = 'amidst.tracker-evidence-sweep.v1'
PREREG_SHA = '55e5496556574807644f33338de060e4e5e4042666a770f68c1d476e09eea33a'
DOC_DIR = 'docs/evaluation/tracker_evidence_channel_sweep_20261202'
PREREG = f'{DOC_DIR}/PREREG_FROZEN.md'
ENTRY_B_N3 = 'report/tracker/data/n3/entry_b.json'            # moved unchanged by #891; SHA-256 as frozen in §9
CODE_FILES = ('scripts/evaluation/tracker_evidence_sweep.py', 'scripts/evaluation/evidence_channel_sim.py')

# §9: frozen inputs (SHA-256), checked by G3
FROZEN = {
    'scripts/evaluation/tracker_n1.py': '9f07a26dc65540cfc8ec401fd3f6f0f3d40b41af6e76e31ece20025e5fa6165c',
    'scripts/evaluation/tracker_n3.py': '580171df7f0308fcf3fbb224f1fe6fddb54fec852aafbc76fe34fc53fb8bdf1c',
    'scripts/evaluation/tracker_n3_eval.py': '035ebd7b2f8f94451feedf29b44667b34b7fa0739e81008c1d5d2ebddf84d618',
    'scripts/evaluation/tracker_n1_eval.py': '70a9c569254b69f298b7615c5cef1e6126e4aa18deaea962fe41e23182add3e7',
    'scripts/evaluation/tracker_n6_appearance.py': '37bdf9f88fb8393ae55a652d4ab17b0ee6ffa4d15372dd4f67f4220bd5f64998',
    'scripts/evaluation/tracker_stage0.py': 'edbd6c3487e6eaeff76fbd23707c69311be3e2e41e9fb8f8ad823cfc0536b022',
    'scripts/evaluation/tracker_n6_eval.py': '3d9ecc2a9a71247b8f8fcdfbde90fc6b3c2a4a78cec553eed73ed95ced736006',
    ENTRY_B_N3: 'c472a723edd548a6d0337bfaa59fee518f57f45c28f734bb9961014e66edac08',
}
# §9: the parameter block (a test compares this dict with the JSON block of the preregistration)
SWEEP_PARAMS = {
    'master_seed': 884, 'fit_seed': 884001, 'test_seed': 884002, 'n_fit': 200000, 'n_test': 200000,
    'pi_ref': '859/1403', 'lr_clip': 20.0, 'perfect_lr': 20.0, 'ece_bins': [0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
    'ref': {'auc': 0.93, 'ece': 0.016, 'consistency': 0.766, 'answer_rate': 0.846, 'coverage': 0.803,
            'lat_p50_s': 8.1, 'lat_p95_s': 17.2, 'lat_ratio': 2.1235, 'kappa': 0.0},
    'fit_tol': {'auc': 0.005, 'ece': 0.005, 'consistency': 0.01, 'answer_rate': 0.01},
    'test_tol': {'auc': 0.01, 'ece': 0.01, 'consistency': 0.02, 'answer_rate': 0.02},
    'realised_tol': {'coverage_abs': 0.01, 'latency_quantile_rel': 0.03},
    'max_fit_sweeps': 60,
    'bases': {'R0': {'auc': 0.93, 'ece': 0.016, 'consistency': 0.766, 'coverage': 0.803, 'lat_p50_s': 8.1, 'lat_ratio': 2.1235, 'kappa': 0.0},
              'S': {'auc': 0.93, 'ece': 0.016, 'consistency': 0.766, 'coverage': 1.0, 'lat_p50_s': 0.0, 'lat_ratio': 2.1235, 'kappa': 0.0}},
    'sweeps_from_R0': {'auc': [0.60, 0.70, 0.80, 0.85, 0.90, 0.93, 0.96, 0.98, 1.00],
                       'coverage': [0.0, 0.2, 0.4, 0.5, 0.6, 0.7, 0.803, 0.9, 1.0],
                       'lat_p50_s': [0.0, 1.0, 2.0, 4.0, 8.1, 12.0, 16.0],
                       'lat_ratio_at_p50_8.1': [1.0, 2.1235, 4.0]},
    'sweeps_from_S': {'auc': [0.60, 0.70, 0.80, 0.85, 0.90, 0.93, 0.96, 0.98, 1.00],
                      'ece': [0.0, 0.016, 0.05, 0.10, 0.20],
                      'consistency': [1.0, 0.95, 0.90, 0.766, 0.65, 0.55],
                      'kappa': [0.0, 0.25, 0.5, 0.75],
                      'coverage': [0.2, 0.4, 0.5, 0.6, 0.7, 0.803, 0.9, 1.0],
                      'lat_p50_s': [0.0, 1.0, 2.0, 4.0, 8.1, 12.0, 16.0]},
    'maps': {'A': {'x': 'coverage', 'x_values': [0.2, 0.4, 0.6, 0.803, 1.0], 'y': 'lat_p50_s', 'y_values': [0.0, 2.0, 4.0, 8.1, 12.0],
                   'fixed': {'auc': 0.93}},
             'B': {'x': 'auc', 'x_values': [0.70, 0.80, 0.90, 0.93, 1.0], 'y': 'lat_p50_s', 'y_values': [0.0, 2.0, 4.0, 8.1, 12.0],
                   'fixed': {'coverage': 1.0}},
             'C': {'x': 'auc', 'x_values': [0.70, 0.80, 0.90, 0.93, 1.0], 'y': 'coverage', 'y_values': [0.2, 0.4, 0.6, 0.803, 1.0],
                   'fixed': {'lat_p50_s': 0.0}}},
    'queue_points': {'bases': ['R0', 'S'], 'latency': 'queue', 'queue_calls_per_s': 1.0, 'repeats': 5, 'descriptive_only': True,
                     'exempt_from_reduction_ladder': True},
    'order_latency_split': {'longer_order_by': 'u_ord', 'other_factor': '0.5 + 0.5 * u_f'},
    'repeats_one_d': 5, 'repeats_maps': 3, 'unique_cells': 102, 'one_d_cells': 59, 'queue_cells': 2, 'map_new_cells': 41,
    'total_replays_planned': 440,
    'tau_show': 0.5, 'n3_params': 'frozen (tracker_n3.N3_PARAMS)', 'latency_mode': 'measured (queue only for queue_points)',
    'bootstrap': {'seed': 660, 'n': 2000, 'cluster': 'family'},
    'optional_sweeps': ['lat_ratio_at_p50_8.1', 'kappa'], 'optional_sweeps_kept': True,
    'decisions': {'D487': 'tau 0.5 default with LOFO rule; N3-L excluded (separate ruling after #890 merges, drawn separately); P2 per rule; '
                          'optional sweeps kept; queue points added'},
}
CKEY = ('C1_wrong_person_le_0.8_b1', 'C2_same_colour_lt_b1', 'C3_follow_rate_ge_b1_minus_2pt', 'C4_false_lock_le_b1',
        'C5_wrong_plus_false_lock_le_b1')
COUNT_KEYS = ('correct', 'visible', 'wrong', 'same_color', 'ab_all_wrong', 'false_lock', 'lost')
TAU_K = 0.2                        # P-1: #880's N3-LOFO chose tau = 0.2 in 16 of 16 folds (D515); K set = R0, S, perfect S, maps A and B
MIN_FREE_GIB = 5.0                 # §7 stop 5
RECORD_FIELDS = ('valid', 'lr', 'lr_raw', 'class', 'latencies_s', 'orders')   # what the tracker may receive (§2.1)
QUEUE_ARRIVAL_CELLS = ('R0', 'S', 'R0-queue', 'S-queue')
REF_SHARES = {'N1': 0.4220, 'N3': 0.5154, 'N3-0lat': 0.6083, 'N3-oracle': 0.5385, 'N3-oracle-full': 0.7572, 'B1': 0.7534}
GATE_ORACLE_FULL = {'follow_rate': 0.7572, 'lost_s': 243.2, 'wrong_s': 21.4, 'false_lock_s': 17.2}


# ------------------------------------------------------------------------------------------------ the grid (§3)
def _cid(p: dict) -> str:
    return (f"a{p['auc']}_e{p['ece']}_c{p['consistency']}_k{p['kappa']}_v{p['coverage']}_p{p['lat_p50_s']}_r{p['lat_ratio']}"
            f"_{p['latency']}")


def _cell(base: dict, **over) -> dict:
    p = {**base, 'latency': 'measured', **over}
    return {'params': p, 'id': _cid(p)}


def grid_entries(sp: dict = SWEEP_PARAMS) -> dict:
    """Every listed entry of §3.2 / §3.3 in order, with its origin tag (before removing duplicates). ``one_d`` and ``maps`` hold dicts
    ``{'tag', 'params', 'id'}``."""
    one_d = []
    r0, s = sp['bases']['R0'], sp['bases']['S']
    for side, base, sweeps in (('R0', r0, sp['sweeps_from_R0']), ('S', s, sp['sweeps_from_S'])):
        for axis, values in sweeps.items():
            if axis == 'lat_ratio_at_p50_8.1':
                values = [v for v in values if v != sp['ref']['lat_ratio']]       # 2.1235 is R0 itself (§3.2: 2 points)
                knob = 'lat_ratio'
            else:
                knob = {'auc': 'auc', 'ece': 'ece', 'consistency': 'consistency', 'kappa': 'kappa', 'coverage': 'coverage',
                        'lat_p50_s': 'lat_p50_s'}[axis]
            for v in values:
                c = _cell(base, **{knob: v})
                one_d.append({**c, 'tag': [side, axis, v]})
    queue = []
    for name in sp['queue_points']['bases']:
        base = sp['bases'][name]
        p = {**base, 'latency': 'queue'}
        queue.append({'params': p, 'id': _cid(p), 'tag': [f'{name}-queue', 'queue', None]})
    maps = {}
    for name, m in sp['maps'].items():
        cells = []
        for y in m['y_values']:
            for x in m['x_values']:
                base = {**s, **m['fixed'], m['x']: x, m['y']: y}
                c = _cell(base)
                cells.append({**c, 'tag': [f'map{name}', m['x'], x, m['y'], y]})
        maps[name] = cells
    return {'one_d': one_d, 'queue': queue, 'maps': maps}


def build_grid(sp: dict = SWEEP_PARAMS) -> dict:
    """Unique cells by parameters. Repetitions: 5 (1-D and queue points; coverage 0 is N1: 1), 3 for cells only in a map. A map cell that
    is also a 1-D cell uses that cell's first 3 repetitions in the map view."""
    ent = grid_entries(sp)
    cells: dict[str, dict] = {}
    for kind, items in (('one_d', ent['one_d']), ('queue', ent['queue'])):
        for e in items:
            c = cells.setdefault(e['id'], {'id': e['id'], 'params': e['params'], 'tags': [], 'kind': kind})
            c['tags'].append(e['tag'])
    for name, items in ent['maps'].items():
        for e in items:
            c = cells.setdefault(e['id'], {'id': e['id'], 'params': e['params'], 'tags': [], 'kind': 'map_only'})
            c['tags'].append(e['tag'])
    for c in cells.values():
        c['reps'] = 1 if c['params']['coverage'] == 0 else sp['repeats_maps'] if c['kind'] == 'map_only' else sp['repeats_one_d']
        c['in_maps'] = sorted({t[0] for t in c['tags'] if t[0].startswith('map')})
    counts = {'listed_one_d': len(ent['one_d']), 'unique_one_d_by_parameters': sum(c['kind'] == 'one_d' for c in cells.values()),
              'queue': len(ent['queue']), 'map_only': sum(c['kind'] == 'map_only' for c in cells.values()), 'unique_total': len(cells),
              'replays': sum(c['reps'] for c in cells.values())}
    return {'cells': cells, 'counts': counts}


def fit_key(p: dict) -> tuple:
    return (p['auc'], p['ece'], p['consistency'])


def needed_fits(cells: dict) -> list[tuple]:
    return sorted({fit_key(c['params']) for c in cells.values()}, key=lambda k: (k != (0.93, 0.016, 0.766), k))


def fit_key_name(k: tuple) -> str:
    return f'auc{k[0]}_ece{k[1]}_cons{k[2]}'


def run_fit(sp: dict = SWEEP_PARAMS) -> dict:
    """§2.4: the reference fit first (``w_ref`` frozen), then one fit per axis value. INFEASIBLE entries are listed, never repaired."""
    ref_t = sp['ref']
    targets = {'auc': ref_t['auc'], 'ece': ref_t['ece'], 'consistency': ref_t['consistency'], 'answer_rate': ref_t['answer_rate']}
    fit_s, test_s = E.draw_sample(sp['fit_seed'], sp['n_fit']), E.draw_sample(sp['test_seed'], sp['n_test'])
    free_all = ('m', 'c', 'rho', 'w')
    ref = E.check_on_test(test_s, E.fit_quality(fit_s, targets, free_all, tol=sp['fit_tol'], max_sweeps=sp['max_fit_sweeps']),
                          targets, free_all, tol=sp['test_tol'])
    out = {'schema': SCHEMA, 'entry': 'fit', 'preregistration_sha256': PREREG_SHA, 'sim_sha256': hashlib.sha256(
        (ROOT / CODE_FILES[1]).read_bytes()).hexdigest(), 'targets_ref': targets, 'reference': ref, 'fits': {}, 'infeasible': []}
    if ref['status'] != 'CONVERGED':
        out['stop'] = 'STOP_1_REFERENCE_FIT_FAILED'
        return out
    qr = E.Quality(**ref['quality'])
    cells = build_grid(sp)['cells']
    for key in needed_fits(cells):
        auc, ece, cons = key
        name = fit_key_name(key)
        if auc >= 1.0:
            out['fits'][name] = {'status': 'PERFECT', 'quality': E.Quality(perfect=True).__dict__}
            continue
        t = dict(targets, auc=auc, ece=ece, consistency=cons)
        q0, free = qr, ()
        if (auc, ece, cons) == (ref_t['auc'], ref_t['ece'], ref_t['consistency']):
            out['fits'][name] = {'status': 'CONVERGED', 'quality': ref['quality'], 'fit_metrics': ref['fit_metrics'],
                                 'test_metrics': ref['test_metrics'], 'same_as': 'reference'}
            continue
        if ece != ref_t['ece']:                                        # ECE axis: c only (0.0 -> c = 1, not fitted)
            if ece == 0.0:
                q = E.Quality(**{**qr.__dict__, 'c': 1.0})
                out['fits'][name] = {'status': 'CONVERGED', 'quality': q.__dict__, 'fit_metrics': E.sample_metrics(fit_s, q),
                                     'test_metrics': E.sample_metrics(test_s, q), 'note': 'c = 1, not fitted (§2.4)'}
                continue
            free = ('c',)
        elif cons != ref_t['consistency']:                              # consistency axis: rho and m (AUC stays 0.93)
            if cons == 1.0:
                q0, free = E.Quality(**{**qr.__dict__, 'rho': 1.0}), ('m',)
            else:
                free = ('m', 'rho')
        else:                                                           # AUC axis: m only
            free = ('m',)
        res = E.fit_quality(fit_s, t, free, start=q0, tol=sp['fit_tol'], max_sweeps=sp['max_fit_sweeps'])
        res = E.check_on_test(test_s, res, t, free, tol=sp['test_tol'])
        res['free'] = list(free)
        out['fits'][name] = res
        if res['status'] != 'CONVERGED':
            out['infeasible'].append({'fit': name, 'auc': auc, 'ece': ece, 'consistency': cons, 'reason': res.get('reason')})
    return out


def quality_of(fits: dict, p: dict) -> E.Quality:
    f = fits['fits'][fit_key_name(fit_key(p))]
    q = E.Quality(**f['quality'])
    return E.Quality(**{**q.__dict__, 'kappa': p['kappa']}) if not q.perfect else q


def feasible_cells(grid: dict, fits: dict) -> dict:
    """Cells whose fit is INFEASIBLE are dropped from the sweep (§2.4); returns {id: cell}."""
    bad = {fit_key_name((i['auc'], i['ece'], i['consistency'])) for i in fits['infeasible']}
    return {cid: c for cid, c in grid['cells'].items() if fit_key_name(fit_key(c['params'])) not in bad}


def channel_of(fits: dict, cell: dict, rep: int) -> E.Channel:
    p = cell['params']
    return E.Channel(quality_of(fits, p), p['coverage'], p['lat_p50_s'], p['lat_ratio'], rep)


# ------------------------------------------------------------------------------------------------ the simulated source (scoring side)
def assert_record_clean(rec: dict) -> dict:
    """The record handed to the tracker has exactly the whitelisted fields, class 'SIM' and numeric fields only (no label string; §2.1)."""
    if set(rec) != set(RECORD_FIELDS) or rec['class'] != 'SIM' or not isinstance(rec['valid'], bool) or \
            not all(isinstance(x, float) for x in rec['latencies_s']) or \
            any(set(o) != {'valid', 'api_s'} or not isinstance(o['api_s'], float) for o in rec['orders']):
        raise SystemExit(f'RECORD_NOT_WHITELISTED {sorted(rec)} {rec.get("class")}')
    return rec


class SimSource:
    """Same place and interface as ``tracker_n3_eval.OracleSource``: GT label -> bit y -> simulated answer. The record handed to the tracker
    carries exactly valid / lr / lr_raw / class ('SIM') / latencies_s / orders; no label string."""
    name = 'sim'

    def __init__(self, S, gt_actors: dict, ticks: dict, channel: E.Channel, keep_log: bool = True):
        self.S, self.gt, self.ticks, self.channel, self.keep_log = S, gt_actors, ticks, channel, keep_log
        self.log: list[dict] = []

    def lookup(self, case_id: str, tick: int, members: tuple):
        rep = N3.representative(members, self.ticks[case_id][tick]['dets'])
        label = E6.label_of(self.S, self.gt[case_id].get(tick, {}), rep['camera_id'], rep['box'])
        rec, a = self.channel.answer_with_math(case_id, tick, '|'.join(members), 1 if label == 'T' else 0, label)
        if rec is None:
            return None
        assert_record_clean(rec)                                          # on the very path the tracker reads
        if self.keep_log:
            self.log.append({'y': 1 if label == 'T' else 0, 'math': a, 'L': max(rec['latencies_s'])})
        return rec


def realised_quality(log: list[dict]) -> dict:
    """Quality of the answers the tracker actually received (description; §2.4 last bullet). Perfect mode has no p."""
    import numpy as np
    n = len(log)
    out = {'answers': n}
    if not n:
        return out
    lats = [x['L'] for x in log]
    out.update({'lat_p50_s': E.quantile(lats, 0.5), 'lat_p95_s': E.quantile(lats, 0.95)})
    if log[0]['math']['p_hat'] is None:
        return out
    code = {'SAME': 1, 'DIFFERENT': -1, 'CANNOT_TELL': 0}
    y = np.array([x['y'] for x in log])
    o = [(np.array([x['math']['p'][i] for x in log]), np.array([code[x['math']['cls'][i]] for x in log])) for i in (0, 1)]
    out.update(E.pair_metrics(y, o[0], o[1]) if 0 < y.sum() < n else {'note': 'one class only'})
    return out


# ------------------------------------------------------------------------------------------------ world (inputs shared by every replay)
def load_world(a) -> dict:
    graph = T.load_graph(T.B1_GRAPH, T.B1_GRAPH_SHA)
    idx = json.loads(T.read_pinned(a.mac_index, T.MAC_INDEX_SHA, 'G0A_PIN_MISMATCH'))
    pack = T.PinnedPack(a.pack, T.PACK_MANIFEST_SHA)
    n_files = pack.verify_all()
    S = T.load_scorer()
    inp = T.load_inputs(pack, idx, a.gt_dir)
    gt_set = T.check_gt_set(inp)
    T.check_tick_coverage(inp)
    rebuilt = sorted(c for c, s in inp['gt_source_by_case'].items() if s == 'rebuilt')
    if rebuilt and not (a.allow_rebuilt_gt and a.f4_report):
        raise SystemExit(f'GT_REBUILT_NEEDS_DECISION_AND_F4_REPORT {rebuilt}')
    n_inp = N.load(N.Pack(a.pack))
    gt_actors = {cid: E6.actors_by_tick(inp['gt'][cid]) for cid in inp['cases']}
    ticks = {cid: {r['tick']: r for r in n_inp['ticks'][cid]} for cid in n_inp['cases']}
    return {'graph': graph, 'idx': idx, 'pack': pack, 'n_files': n_files, 'S': S, 'inp': inp, 'gt_set': gt_set, 'rebuilt': rebuilt,
            'n_inp': n_inp, 'gt_actors': gt_actors, 'ticks': ticks, 'regime_of': T.regimes(inp)}


def score_rows(W: dict, rows_by_case: dict) -> dict:
    """C1-C5 inputs of one replay: tick counts per case (``E6.error_counts``), the class tally and the false-lock composition."""
    S, inp = W['S'], W['inp']
    scored = T.score_group(S, inp, rows_by_case, W['regime_of'])
    counts = E6.error_counts(S, inp, rows_by_case, scored['classes'])
    cls = Counter(v for c in scored['classes'].values() for v in c.values())
    return {'per_case': counts['per_case'], 'total': counts['total'], 'classes': dict(sorted(cls.items())),
            'dp_correct': scored['totals']['dp_correct'], 'dp_n': scored['totals']['dp_n'],
            'false_lock_composition': N1E.false_lock_composition(S, inp, rows_by_case, scored['classes'])}


def run_all_tau(inp: dict, source, spec: dict | None, tau: float) -> dict:
    """``N3.run_all`` with the display threshold ``tau_show`` changed (the same construction as ``tracker_n3_tau.run_n3``; tau only changes what
    is displayed, never the belief or the questions)."""
    p = dict(N.PARAMS, tau_show=tau)
    out = {}
    for cid, meta in sorted(inp['cases'].items()):
        rows, b1 = inp['ticks'][cid], inp['b1'][cid]
        tr = N3.N3Tracker(cid, meta['cameras'], inp['graph'], N.first_acquire(b1), A.reference_of(b1), source, spec, p)
        last = rows[-1]['tick'] if rows else -1
        res = [tr.step3(r['tick'], r['cands'], r['dets'], last) for r in rows]
        out[cid] = {'rows': [r for r, _ in res], 'beliefs': [b for _, b in res], 'log': tr.log}
    return out


def replay_cell(W: dict, channel: E.Channel, spec: dict, keep_log: bool = True, tau: float | None = None):
    src = SimSource(W['S'], W['gt_actors'], W['ticks'], channel, keep_log)
    res = N3.run_all(W['n_inp'], src, spec) if tau is None else run_all_tau(W['n_inp'], src, spec, tau)
    return res, src


def rows_sha(res: dict) -> str:
    return hashlib.sha256(N.dump_bytes({c: res[c]['rows'] for c in sorted(res)})).hexdigest()


def binding_of(W: dict, fits_sha: str) -> dict:
    """What every receipt is bound to: the replay-path code, the fit file, the approved GT list and the scorer."""
    return {'code_sha256': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in CODE_FILES}, 'fit_json_sha256': fits_sha,
            'gt_list_sha256': W['inp']['gt_list_sha256'], 'scorer_sha256': T.F4.SCORER_SHA}


def replay_record(W: dict, cell: dict, rep: int, fits: dict, tau: float | None = None, binding: dict | None = None,
                  keep_res: bool = False) -> dict:
    """One (cell, repetition): replay, structural gates (A2-A7, A10 = G4), scoring. The JSON written to LOCAL (the receipt)."""
    t0 = time.time()
    p = cell['params']
    spec = {'latency': p['latency']}
    res, src = replay_cell(W, channel_of(fits, cell, rep), spec, tau=tau)
    t1 = time.time()
    gates = N3.format_gates(W['n_inp'], res)
    sc = score_rows(W, {c: res[c]['rows'] for c in sorted(res)})
    q = N3.query_counts(res)
    rec = {'schema': SCHEMA, 'cell': cell['id'], 'rep': rep, 'tau': tau, 'params': p, 'binding': binding, 'rows_sha256': rows_sha(res), **sc,
           'questions': q, 'realised_quality': realised_quality(src.log),
           'A2_A7_format_failures': gates['A2_A7_format_failures'], 'A10_causal_failures': gates['A10_causal_failures'],
           'seconds': {'replay': round(t1 - t0, 2), 'score': round(time.time() - t1, 2)}}
    if cell['id'] in WORLD_KEEP_QUERIES and tau is None:
        rec['queries'] = {c: [[x['t_e'], x['members'], x['status'], x.get('t_a')] for x in res[c]['log']['queries']] for c in sorted(res)}
    if keep_res:
        rec['_full'] = {'res': {c: {k: res[c][k] for k in ('rows', 'beliefs', 'log')} for c in sorted(res)}, 'sim_log': src.log}
    return rec


def g4_clean(rec: dict) -> bool:
    return not rec['A2_A7_format_failures'] and not rec['A10_causal_failures']


def g4_summary(recs: list[dict]) -> dict:
    """G4 over a list of receipts: counts and the failing (cell, rep, tau)."""
    bad = [(r['cell'], r['rep'], r.get('tau')) for r in recs if not g4_clean(r)]
    return {'replays': len(recs), 'failures': len(bad), 'failing': bad}


def full_output_bytes(rec: dict) -> bytes:
    """G5: everything deterministic a replay produces (rows, beliefs, per-question logs, the generator's log, the whole scoring record)."""
    full = rec['_full']
    scoring = {k: v for k, v in rec.items() if k not in ('_full', 'seconds')}
    return N.dump_bytes({'res': full['res'], 'sim_log': full['sim_log'], 'scoring': scoring})


def g5_check(r1: dict, r2: dict) -> dict:
    return {'identical_full_output': full_output_bytes(r1) == full_output_bytes(r2), 'g4_both_runs_clean': g4_clean(r1) and g4_clean(r2)}


def g0_check(n_repro: int, n_cases: int, totals_equal: bool, f4_compared, n_rebuilt: int, b1_ticks_ok: bool, n1_ticks_ok: bool) -> list[str]:
    """G0b-G0d (+ published-tick checks): the list of failed conditions."""
    bad = []
    if n_repro != n_cases:
        bad.append('G0B_B1_NOT_REPRODUCED')
    if not totals_equal:
        bad.append('G0C_B1_TOTALS_DIFFER')
    if f4_compared != n_rebuilt:
        bad.append('G0D_E3_CASES_DIFFER')
    if not b1_ticks_ok:
        bad.append('B1_TICKS_NE_PUBLISHED')
    if not n1_ticks_ok:
        bad.append('N1_TICKS_NE_PUBLISHED')
    return bad


def g8_projection(planned: int, seconds_per_replay: float, workers: int, ladder_hours: float = 8.0) -> dict:
    """G8 (§3.4): projected wall clock; the reduction ladder starts only above 8 h (executed by ``--max-reps-one-d`` after reporting)."""
    hours = planned * seconds_per_replay / workers / 3600
    return {'planned_replays': planned, 'seconds_per_replay_R0': seconds_per_replay, 'workers': workers,
            'projected_wall_hours': round(hours, 2), 'ladder_needed': hours > ladder_hours}


def disk_ok(path: Path, min_gib: float = MIN_FREE_GIB) -> bool:
    return shutil.disk_usage(path).free / 2 ** 30 >= min_gib


WORLD_KEEP_QUERIES: set = set()


# ------------------------------------------------------------------------------------------------ gates (§6.2)
def frozen_hash_gate(root: Path, table: dict) -> dict:
    """G3: files whose SHA-256 differs from the recorded value (or are missing)."""
    bad = {}
    for rel, want in sorted(table.items()):
        p = Path(root) / rel
        got = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
        if got != want:
            bad[rel] = {'got': got, 'want': want}
    return bad


def ledger_rows(path: Path | None) -> int | None:
    p = Path(path) if path else None
    return len([x for x in p.read_text('utf-8').splitlines() if x.strip()]) if p and p.is_file() else None


def ledger_gate(before: int | None, after: int | None) -> list[str]:
    """G7: no paid call. A missing ledger or a changed row count fails."""
    if before is None or after is None:
        return ['LEDGER_MISSING']
    return [] if before == after else [f'LEDGER_ROWS_CHANGED {before} -> {after}']


def rows_beliefs_equal(res_a: dict, res_b: dict) -> list[str]:
    """Rows and beliefs of two N3 runs byte for byte (the log is not compared: its ``class`` field differs by design)."""
    bad = []
    for cid in sorted(res_a):
        if N.dump_bytes(res_a[cid]['rows']) != N.dump_bytes(res_b[cid]['rows']) or \
                N.dump_bytes(res_a[cid]['beliefs']) != N.dump_bytes(res_b[cid]['beliefs']):
            bad.append(cid)
    return bad


def sim_config(grid: dict, key: str) -> dict:
    """The cell dict of a named configuration (reference points, gates)."""
    sp = SWEEP_PARAMS
    named = {'R0': {**sp['bases']['R0'], 'latency': 'measured'}, 'S': {**sp['bases']['S'], 'latency': 'measured'},
             'perfect_S': {**sp['bases']['S'], 'auc': 1.0, 'latency': 'measured'},
             'cov0': {**sp['bases']['R0'], 'coverage': 0.0, 'latency': 'measured'},
             'auc070_cov1_lat0': {**sp['bases']['S'], 'auc': 0.70, 'latency': 'measured'},
             'cov04_lat12': {**sp['bases']['S'], 'auc': 0.93, 'coverage': 0.4, 'lat_p50_s': 12.0, 'latency': 'measured'},
             'S_kappa05': {**sp['bases']['S'], 'kappa': 0.5, 'latency': 'measured'}}
    p = named[key]
    return {'id': _cid(p), 'params': p}


def stage_gates(a) -> int:
    fits = json.loads((a.out / 'fit.json').read_bytes())
    if fits.get('stop') or fits['reference']['status'] != 'CONVERGED':
        raise SystemExit('G6_REFERENCE_FIT_NOT_CONVERGED')
    grid = build_grid()
    if fits['sim_sha256'] != E_sha():
        raise SystemExit('FIT_JSON_FROM_OTHER_SIM_CODE')
    a.local.mkdir(parents=True, exist_ok=True)
    ledger_before = ledger_rows(a.ledger)
    g = {'schema': SCHEMA, 'entry': 'gates', 'preregistration_sha256': PREREG_SHA}
    g['G3_frozen_hash_mismatch'] = frozen_hash_gate(ROOT, FROZEN)
    prereg_ok = hashlib.sha256((ROOT / PREREG).read_bytes()).hexdigest() == PREREG_SHA
    g['preregistration_hash_ok'] = prereg_ok
    if g['G3_frozen_hash_mismatch'] or not prereg_ok:
        _dump(a.out / 'gates.json', {**g, 'passed': False})
        raise SystemExit('STOP_4_FROZEN_HASH_OR_PREREG_MISMATCH')
    W = load_world(a)
    S, inp = W['S'], W['inp']
    graph = W['graph']
    rows0, _ = T.replay_arm(S, inp, graph, None, None)
    gate_b = {cid: H.b1_reproduced(rows0[cid], inp['b1'][cid]) for cid in sorted(inp['cases'])}
    g['G0b_b1_reproduced_cases'] = sum(r['ok'] for r in gate_b.values())
    b1 = T.score_group(S, inp, inp['b1'], W['regime_of'])
    got = {k: b1['totals'][k] for k in T.E8_B1}
    g['G0c_b1_totals_equal_e8_r1'] = got == T.E8_B1
    report = json.loads(T.read_pinned(a.f4_report, T.F4_REPORT_SHA, 'G0D_F4_REPORT_PIN_MISMATCH'))
    compared, bad = T.f4_case_differences(b1['per_case'], report)
    g['G0d_f4_rebuilt_cases_identical'] = compared if not bad and compared == len(W['rebuilt']) else None
    g0_inputs = {'n_repro': g['G0b_b1_reproduced_cases'], 'n_cases': len(inp['cases']), 'totals_equal': g['G0c_b1_totals_equal_e8_r1'],
                 'f4_compared': g['G0d_f4_rebuilt_cases_identical'], 'n_rebuilt': len(W['rebuilt'])}
    g['G0a_pack_files_verified'] = W['n_files']
    b1_counts = E6.error_counts(S, inp, inp['b1'], b1['classes'])
    entry_b = json.loads((ROOT / ENTRY_B_N3).read_bytes())
    ok_b1 = b1_counts['total'] == entry_b['b1']['ticks']
    g['G0_b1_ticks_equal_published_entry_b'] = ok_b1
    _dump(a.local / 'b1_counts.json', b1_counts)
    n1 = N.run_all(W['n_inp'])
    n1_res = {c: {'rows': n1[c]['rows'], 'beliefs': n1[c]['beliefs'], 'log': {}} for c in n1}
    n1_sc = score_rows(W, {c: n1[c]['rows'] for c in sorted(n1)})
    g['G0_n1_ticks_equal_published_entry_b'] = n1_sc['total'] == entry_b['n1']['ticks']
    g['G0_failed_conditions'] = g0_check(**g0_inputs, b1_ticks_ok=ok_b1, n1_ticks_ok=g['G0_n1_ticks_equal_published_entry_b'])
    _dump(a.local / 'n1_counts.json', {'per_case': n1_sc['per_case'], 'total': n1_sc['total']})
    # G1: perfect, coverage 1, latency 0 == N3-oracle-full (rows and beliefs byte for byte), scores equal the published numbers
    cfg = sim_config(grid, 'perfect_S')
    res_sim, _ = replay_cell(W, channel_of(fits, cfg, 1), {'latency': 'measured'})
    res_or = N3.run_all(W['n_inp'], N3E.OracleSource(S, W['gt_actors'], W['ticks'], None), N3E.ORACLE['N3-oracle-full']['spec'])
    d1 = rows_beliefs_equal(res_sim, res_or)
    sc1 = score_rows(W, {c: res_sim[c]['rows'] for c in sorted(res_sim)})
    ref_full = entry_b['oracle_reference']['N3-oracle-full']
    g['G1_oracle_full'] = {'differing_cases': d1, 'ticks_equal_published': sc1['total'] == ref_full['ticks'],
                           'follow_rate': round(sc1['total']['correct'] / sc1['total']['visible'], 4),
                           'seconds': {k: T.seconds(sc1['total'][k]) for k in ('lost', 'wrong', 'false_lock')},
                           'passed': not d1 and sc1['total'] == ref_full['ticks']}
    # G2: coverage 0 == N1 (rows and beliefs)
    res_c0, _ = replay_cell(W, channel_of(fits, sim_config(grid, 'cov0'), 1), {'latency': 'measured'})
    d2 = rows_beliefs_equal(res_c0, n1_res)
    g['G2_coverage0_equals_n1'] = {'differing_cases': d2, 'passed': not d2}
    # G9: the display-threshold path at tau = 0.5 equals the default path (rows, beliefs); K-set replays use it with tau = 0.2
    cfg = sim_config(grid, 'S')
    r_def, _ = replay_cell(W, channel_of(fits, cfg, 1), {'latency': 'measured'})
    r_tau, _ = replay_cell(W, channel_of(fits, cfg, 1), {'latency': 'measured'}, tau=0.5)
    r_t2, _ = replay_cell(W, channel_of(fits, cfg, 1), {'latency': 'measured'}, tau=TAU_K)
    g['G9_tau_path'] = {'tau0.5_equals_default': not rows_beliefs_equal(r_def, r_tau),
                        'tau0.2_beliefs_equal_tau0.5': all(N.dump_bytes(r_t2[c]['beliefs']) == N.dump_bytes(r_def[c]['beliefs']) for c in r_def),
                        'tau0.2_rows_differ': bool(rows_beliefs_equal(r_t2, r_def))}
    # G4 + G5 + G8 on the five determinism cells (R0 rep 1 is also the timing run); G5 compares the complete deterministic output of
    # two replays and applies G4 to both
    det_cells = ['R0', 'S', 'auc070_cov1_lat0', 'cov04_lat12', 'S_kappa05']
    g['G5_determinism'], g['G4_format_causal'], g['G8_timing'] = {}, {}, {}
    for name in det_cells:
        cfg = sim_config(grid, name)
        t0 = time.time()
        r1 = replay_record(W, cfg, 1, fits, keep_res=True)
        dt1 = time.time() - t0
        r2 = replay_record(W, cfg, 1, fits, keep_res=True)
        g['G5_determinism'][name] = g5_check(r1, r2)
        g['G4_format_causal'][name] = {'A2_A7': r1['A2_A7_format_failures'], 'A10': r1['A10_causal_failures']}
        g['G8_timing'][name] = {'replay_plus_score_s': round(dt1, 1), **r1['seconds']}
        r1.pop('_full')
        _dump(a.local / 'gate_cells' / f'{name}.rep1.json', r1)
    plan_n = len(build_plan(feasible_cells(grid, fits), grid, a.local))
    per = g['G8_timing']['R0']['replay_plus_score_s']
    g['G8_projection'] = g8_projection(plan_n, per, 4)
    g['G7_ledger'] = ledger_gate(ledger_before, ledger_rows(a.ledger))
    g['G7_ledger_rows_at_gates'] = ledger_before
    g['gt_source'] = {'gt_source': W['gt_set'], 'gt_pinned_to_e8_r1': W['gt_set'] == 'original'}
    g['case_family'] = {c: m['family'] for c, m in inp['cases'].items()}
    g['scoring_binding'] = {'code_sha256': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in CODE_FILES},
                            'frozen_sha256': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in sorted(FROZEN)},
                            'fit_json_sha256': hashlib.sha256((a.out / 'fit.json').read_bytes()).hexdigest(),
                            'gt_list_sha256': inp['gt_list_sha256'], 'scorer_sha256': T.F4.SCORER_SHA}
    g9 = g['G9_tau_path']
    g['passed'] = (not g['G0_failed_conditions'] and g['G1_oracle_full']['passed'] and g['G2_coverage0_equals_n1']['passed']
                   and all(all(v.values()) for v in g['G5_determinism'].values())
                   and not any(v['A2_A7'] or v['A10'] for v in g['G4_format_causal'].values()) and not g['G7_ledger']
                   and g9['tau0.5_equals_default'] and g9['tau0.2_beliefs_equal_tau0.5'] and g9['tau0.2_rows_differ'])
    _dump(a.out / 'gates.json', g)
    print(json.dumps({k: g[k] for k in g if k not in ('case_family', 'scoring_binding')}, indent=1, sort_keys=True, ensure_ascii=False)[:5000])
    return 0 if g['passed'] else 2


def E_sha() -> str:
    return hashlib.sha256((ROOT / CODE_FILES[1]).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ sweep
_WORLD: dict = {}
_FITS: dict = {}


def build_plan(cells: dict, grid: dict, local: Path, max_reps_one_d: int | None = None) -> list[dict]:
    """The approved execution list: every (cell, repetition, tau) with its receipt path. Main sweep (tau 0.5): repetitions 1-3 of every cell first,
    then 4-5 of the 1-D cells (so the preregistered reduction ladder 5 -> 3 only drops the tail; queue points are never reduced, §3.4). K set
    (P-1, tau 0.2): R0, S, perfect S and every cell of maps A and B, repetitions 1-3."""
    plan = []
    for stage in (range(1, 4), range(4, 6)):
        for cid, c in sorted(cells.items()):
            for rep in stage:
                if rep > c['reps'] or (max_reps_one_d is not None and c['kind'] == 'one_d' and rep > max_reps_one_d):
                    continue
                plan.append({'cell': cid, 'rep': rep, 'tau': None, 'path': str(local / 'cells' / cid / f'rep{rep}.json')})
    for cid in sorted(k_set_ids(grid)):
        for rep in range(1, 4):
            plan.append({'cell': cid, 'rep': rep, 'tau': TAU_K, 'path': str(local / f'cells_tau{TAU_K}' / cid / f'rep{rep}.json')})
    return plan


def k_set_ids(grid: dict) -> set:
    ids = {c['id'] for c in grid['cells'].values() if any(t[0] in ('mapA', 'mapB') for t in c['tags'])}
    return ids | {sim_config(grid, k)['id'] for k in ('R0', 'S', 'perfect_S')}


def plan_sha(plan: list[dict]) -> str:
    return hashlib.sha256(json.dumps([[x['cell'], x['rep'], x['tau']] for x in plan], sort_keys=True).encode()).hexdigest()


def validate_receipt(rec: dict, item: dict, cell: dict, binding: dict) -> list[str]:
    """A receipt is accepted only if it is exactly the planned one: cell, repetition, tau, parameters, code / fit / GT / scorer binding and a
    clean G4. Anything else is a reason to stop (never to skip)."""
    bad = []
    if rec.get('schema') != SCHEMA:
        bad.append('SCHEMA')
    if (rec.get('cell'), rec.get('rep'), rec.get('tau')) != (item['cell'], item['rep'], item['tau']):
        bad.append('IDENTITY')
    if rec.get('params') != cell['params']:
        bad.append('PARAMS')
    if rec.get('binding') != binding:
        bad.append('BINDING')
    if not g4_clean(rec):
        bad.append('G4')
    return bad


def earlier_g4_failures(local: Path) -> list[str]:
    """Receipts a failed (G4) replay left behind; any of them stops the next sweep (they are never skipped)."""
    return sorted(str(x) for x in Path(local).rglob('*.g4fail.json'))


def verify_plan(plan: list[dict], cells: dict, binding: dict) -> dict:
    """Read every planned receipt; returns {'missing': [...], 'invalid': {path: reasons}, 'valid': n, 'g4': summary}."""
    missing, invalid, recs = [], {}, []
    for it in plan:
        p = Path(it['path'])
        if not p.is_file():
            missing.append(it['path'])
            continue
        rec = json.loads(p.read_bytes())
        bad = validate_receipt(rec, it, cells[it['cell']], binding)
        if bad:
            invalid[it['path']] = bad
        recs.append(rec)
    return {'missing': missing, 'invalid': invalid, 'valid': len(recs) - len(invalid), 'g4': g4_summary(recs)}


def _worker(task: tuple) -> dict:
    item, cell = task
    path = Path(item['path'])
    rec = replay_record(_WORLD['W'], cell, item['rep'], _FITS, item['tau'], _WORLD['binding'])
    path.parent.mkdir(parents=True, exist_ok=True)
    if not g4_clean(rec):                                   # a failing replay never becomes a receipt the next run could skip
        path.with_suffix('.g4fail.json').write_text(json.dumps(rec, sort_keys=True, allow_nan=False) + '\n')
        return {'cell': cell['id'], 'rep': item['rep'], 'tau': item['tau'], 'g4_failed': True}
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(rec, sort_keys=True, allow_nan=False) + '\n')
    tmp.replace(path)
    return {'cell': cell['id'], 'rep': item['rep'], 'tau': item['tau'], 'g4_failed': False, 'seconds': rec['seconds']}


def stage_sweep(a) -> int:
    gates = json.loads((a.out / 'gates.json').read_bytes())
    fits = json.loads((a.out / 'fit.json').read_bytes())
    if not gates.get('passed'):
        raise SystemExit('GATES_NOT_PASSED')
    now = {'code_sha256': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in CODE_FILES},
           'frozen_sha256': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in sorted(FROZEN)},
           'fit_json_sha256': hashlib.sha256((a.out / 'fit.json').read_bytes()).hexdigest()}
    was = gates['scoring_binding']
    if any(now[k] != was[k] for k in now):
        raise SystemExit('GATES_FOR_DIFFERENT_CODE')
    grid = build_grid()
    cells = feasible_cells(grid, fits)
    WORLD_KEEP_QUERIES.update({_cid({**sim_config(grid, k)['params']}) for k in ('R0', 'S')} |
                              {c['id'] for c in grid['cells'].values() if c['params']['latency'] == 'queue'})
    _WORLD['W'] = load_world(a)
    binding = binding_of(_WORLD['W'], now['fit_json_sha256'])
    if binding['gt_list_sha256'] != was['gt_list_sha256'] or binding['scorer_sha256'] != was['scorer_sha256']:
        raise SystemExit('GATES_FOR_DIFFERENT_GT_OR_SCORER')
    _WORLD['binding'] = binding
    _FITS.update(fits)
    plan = build_plan(cells, grid, a.local, a.max_reps_one_d)
    fails = earlier_g4_failures(a.local)
    if fails:
        raise SystemExit(f'STOP_2_EARLIER_G4_FAILURE_RECEIPTS {fails[:3]}')
    check = verify_plan([x for x in plan if Path(x['path']).is_file()], cells, binding)
    if check['invalid']:
        raise SystemExit(f'STOP_INVALID_RECEIPTS {dict(list(check["invalid"].items())[:3])}')
    todo = [x for x in plan if not Path(x['path']).is_file()]
    ledger_before = ledger_rows(a.ledger)
    print(json.dumps({'cells': len(cells), 'plan': len(plan), 'todo': len(todo), 'workers': a.workers, 'ledger_rows': ledger_before}), flush=True)
    done, failed, t0 = 0, [], time.time()
    ctx = mp.get_context('fork')
    with ctx.Pool(a.workers) as pool:
        for r in pool.imap_unordered(_worker, [(x, cells[x['cell']]) for x in todo], chunksize=1):
            done += 1
            if r.get('g4_failed'):
                failed.append(r)
                print('STOP_2_G4_FAILED', r, flush=True)
                pool.terminate()
                break
            if done % 10 == 0 and not disk_ok(a.local):
                print('STOP_5_DISK_BELOW_5_GIB', flush=True)
                pool.terminate()
                failed.append({'disk': True})
                break
            if done % 5 == 0 or done == len(todo):
                el = time.time() - t0
                print(f'{done}/{len(todo)} elapsed {el / 60:.1f} min eta {(el / done * (len(todo) - done)) / 60:.1f} min', flush=True)
    if failed:
        return 2
    final = verify_plan(plan, cells, binding)
    ledger_after = ledger_rows(a.ledger)
    summary = {'planned': len(plan), 'plan_sha256': plan_sha(plan), 'valid_receipts': final['valid'], 'missing': final['missing'],
               'invalid': final['invalid'], 'G4': final['g4'], 'G7_ledger_rows_before_sweep': ledger_before, 'G7_ledger_rows_after_sweep': ledger_after,
               'G7_ledger_rows_at_gates': gates.get('G7_ledger_rows_at_gates'),
               'G7_failures': ledger_gate(ledger_before, ledger_after) + ledger_gate(gates.get('G7_ledger_rows_at_gates'), ledger_before),
               'binding': binding}
    summary['passed'] = (final['valid'] == len(plan) and not final['missing'] and not final['invalid'] and final['g4']['failures'] == 0
                         and not summary['G7_failures'])
    gates['sweep'] = summary
    _dump(a.out / 'gates.json', gates)
    print(json.dumps({k: v for k, v in summary.items() if k != 'binding'}, indent=1, default=str)[:2000])
    return 0 if summary['passed'] else 2


# ------------------------------------------------------------------------------------------------ criteria and aggregation (§4)
def totals_of(per_case: dict) -> dict:
    return {k: sum(c[k] for c in per_case.values()) for k in COUNT_KEYS}


def scaled_b1(b1_total: dict, n: int) -> dict:
    return {k: v * n for k, v in b1_total.items()}


def cell_verdict(rep_totals: list[dict], b1_total: dict) -> dict:
    """§4.1: the frozen ``N1E.verdict`` on the repeat-mean (exact: sums of n repeats against n x Baseline) and on each repeat."""
    n = len(rep_totals)
    summed = {k: sum(t[k] for t in rep_totals) for k in COUNT_KEYS}
    mean_v = N1E.verdict(summed, scaled_b1(b1_total, n))
    per_rep = [N1E.verdict(t, b1_total) for t in rep_totals]
    return {'mean': mean_v, 'per_repeat_verdicts': [v['verdict'] for v in per_rep],
            'all_repeats_effective': all(v['verdict'] == 'EFFECTIVE' for v in per_rep)}


def mean_cases(rep_cases: list[dict]) -> dict:
    n = len(rep_cases)
    return {cid: {k: sum(r[cid][k] for r in rep_cases) / n for k in COUNT_KEYS} for cid in rep_cases[0]}


def intervals(S, families: dict, arm_cases: dict, b1_cases: dict, sp: dict = SWEEP_PARAMS) -> dict:
    """§4.2: 16-family cluster bootstrap 95 % (seed 660, 2000) of the follow rate, wrong / false-lock / (wrong + false-lock) seconds and
    the difference to Baseline; cluster values are the repeat-mean counts of the family's segments."""
    cl: dict = {}
    for cid, fam in families.items():
        a, b = arm_cases[cid], b1_cases[cid]
        cl.setdefault(fam, []).append((a['correct'], a['visible'], a['wrong'], a['false_lock'], b['correct'], b['visible'], b['wrong'], b['false_lock']))
    cl = {k: sorted(v) for k, v in cl.items()}
    n, seed = sp['bootstrap']['n'], sp['bootstrap']['seed']

    def ci(stat):
        r = S.cluster_bootstrap(cl, stat, n, seed)
        return None if r is None else [float(x) for x in r]          # unrounded: decisions use these; reports round

    def rate(i, j):
        return lambda vs: (sum(x[i] for v in vs for x in v) / sum(x[j] for v in vs for x in v)) if sum(x[j] for v in vs for x in v) else None

    def secs(*idx, minus=()):
        return lambda vs: sum(sum(x[i] for i in idx) - sum(x[i] for i in minus) for v in vs for x in v) * T.TICK_S
    return {'follow_rate': ci(rate(0, 1)), 'follow_rate_minus_b1': ci(lambda vs: rate(0, 1)(vs) - rate(4, 5)(vs)),
            'wrong_s': ci(secs(2)), 'false_lock_s': ci(secs(3)), 'wrong_plus_false_lock_s': ci(secs(2, 3)),
            'wrong_plus_false_lock_minus_b1_s': ci(secs(2, 3, minus=(6, 7))),
            'wrong_minus_b1_s': ci(secs(2, minus=(6,))), 'false_lock_minus_b1_s': ci(secs(3, minus=(7,)))}


def classify(verdict: dict, ci: dict) -> dict:
    """§4.3: feasible = EFFECTIVE on the repeat-mean and in every repeat; safe = feasible and the upper bound of (wrong + false-lock) minus
    Baseline <= 0."""
    feasible = verdict['mean']['verdict'] == 'EFFECTIVE' and verdict['all_repeats_effective']
    hi = (ci['wrong_plus_false_lock_minus_b1_s'] or [None, None])[1]
    return {'feasible': feasible, 'safe_feasible': feasible and hi is not None and hi <= 0}


def axis_brackets(points: list[dict]) -> list[dict]:
    """Adjacent tested values between which feasibility flips (§4.3: no interpolation, nothing outside the tested range)."""
    out = []
    for a, b in zip(points, points[1:]):
        if a['feasible'] != b['feasible']:
            out.append({'between': [a['value'], b['value']], 'passing': a['value'] if a['feasible'] else b['value'],
                        'failing': b['value'] if a['feasible'] else a['value']})
    return out


def _dump(path: Path, doc) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False, ensure_ascii=False) + '\n')


def read_reps(local: Path, cell: dict, n: int | None = None) -> list[dict]:
    """Repetitions 1..n of a cell, all required (a missing one stops the report; nothing is filled in)."""
    out = []
    for rep in range(1, (n or cell['reps']) + 1):
        p = local / 'cells' / cell['id'] / f'rep{rep}.json' if 'cells_tau' not in str(local) else local / cell['id'] / f'rep{rep}.json'
        if not p.is_file():
            raise SystemExit(f'RECEIPT_MISSING {p}')
        out.append(json.loads(p.read_bytes()))
    return out


def stage_report(a) -> int:
    import tracker_evidence_sweep_report as R      # figures and summary text live in a separate module (no replay dependencies)
    return R.main(a, sys.modules[__name__])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--entry', choices=['fit', 'gates', 'sweep', 'report'], required=True)
    ap.add_argument('--pack', type=Path)
    ap.add_argument('--mac-index', type=Path)
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--allow-rebuilt-gt', action='store_true')
    ap.add_argument('--f4-report', type=Path)
    ap.add_argument('--ledger', type=Path)
    ap.add_argument('--local', type=Path, help='LOCAL folder for per-replay JSON')
    ap.add_argument('--out', type=Path, required=True, help='docs folder for fit.json / gates.json / cells.json / summary.json / figures')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--max-reps-one-d', type=int, help='reduction ladder step 1 (§3.4); only after reporting to the coordinator')
    a = ap.parse_args(argv)
    if a.entry == 'fit':
        doc = run_fit()
        _dump(a.out / 'fit.json', doc)
        print(json.dumps({'reference': doc['reference'].get('quality'), 'status': doc['reference']['status'],
                          'infeasible': doc['infeasible'], 'fits': {k: v['status'] for k, v in doc['fits'].items()}}, indent=1))
        return 0 if doc['reference']['status'] == 'CONVERGED' else 2
    if a.entry == 'gates':
        return stage_gates(a)
    if a.entry == 'sweep':
        return stage_sweep(a)
    return stage_report(a)


if __name__ == '__main__':
    raise SystemExit(main())
