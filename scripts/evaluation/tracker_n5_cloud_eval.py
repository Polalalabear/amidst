"""#873 / #845, N5 with a cloud vision model: SCORING SIDE (reads Ground Truth; nothing here feeds back into inference).

Reads the inference outputs of ``tracker_n5_cloud.py`` (``pairs.json``, ``answers.jsonl``, ``apply.json`` and the N1+V rows, all
read-only and checked by SHA-256) and applies the preregistered criteria A-E of issue #873 (``TRACKER_N5_CLOUD_20261201.md`` §5),
after the stage-0 gates G0a-G0d. The E3 GT is the rebuilt set (``gt_pinned_to_e8_r1: false``). Exploratory; identity UNCONFIRMED.

  PYTHONPATH=src python scripts/evaluation/tracker_n5_cloud_eval.py --pack <e8-pack/pack> --mac-index <mac_index.json> \
    --gt-dir <e6 root> --gt-dir <e3 rebuilt root> --allow-rebuilt-gt --f4-report <report.json> --n1-arms <dir> --run <run> --out <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1_eval as N1E  # noqa: E402
import tracker_n5_cloud as M  # noqa: E402
import tracker_n6_eval as E6  # noqa: E402
import tracker_stage0 as T  # noqa: E402

from amidst.evaluation import e8_handoff as H  # noqa: E402

SCHEMA = 'amidst.tracker-n5-cloud.eval.v1'
CODE_FILES = ('scripts/evaluation/tracker_n5_cloud_eval.py', 'scripts/evaluation/tracker_n1_eval.py') + M.CODE_FILES + T.CODE_FILES
USABLE_MIN = Fraction(95, 100)          # A
AUC_MIN = 0.80                          # B
ECE_MAX = 0.10                          # C1
HIGH_ACC_MIN = Fraction(85, 100)        # C2
OVERCONF_MAX = Fraction(10, 100)        # C3
ANSWER_RATE_MIN = Fraction(30, 100)     # C4
SWAP_MIN = Fraction(90, 100)            # D
MIN_N = 20
ECE_BINS = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0000001)
ARMS = ('N1', 'N1+V', 'N1+V-raw', 'N1+oracle')


def subset_ticks(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r['tick'] % M.QUERY_STRIDE == 0]


# ------------------------------------------------------------------------------------------------ labels
def labels(S, inp: dict, pairs: list[dict]) -> dict:
    """pair_id -> {'a': label, 'b': label} (T / A / B / C / NONE under each box at its tick)."""
    out, actors = {}, {}
    for p in pairs:
        cid = p['case_id']
        if cid not in actors:
            actors[cid] = E6.actors_by_tick(inp['gt'][cid])
        out[p['pair_id']] = {k: E6.label_of(S, actors[cid][p[k]['tick']], p[k]['camera_id'], p[k]['box']) for k in ('a', 'b')}
    return out


# ------------------------------------------------------------------------------------------------ A-D
def frac(n: int, d: int):
    return None if d == 0 else round(n / d, 4)


def check_apply_receipt(apply_doc: dict) -> None:
    """Only a receipt of the current format is scored (review #878, round 4): an older apply.json may have chosen its answers
    under other rules than the ones this scorer reloads with, and mixing its LR / arms with them would be silently inconsistent."""
    if apply_doc.get('receipt_version') != M.APPLY_RECEIPT_VERSION or 'reader' not in apply_doc or 'legacy_rejected' not in apply_doc:
        raise SystemExit('APPLY_RECEIPT_OUTDATED: rerun tracker_n5_cloud.py apply --reader ... --evidence ...')


def ledger_for(reader: str, rows: list[dict] | None) -> list[dict] | None:
    """A's denominator is the ledger of the reader that wrote the answers (review #878, 7c): an OpenAI run needs a ledger
    whose every row is this probe's caller and model; a mock run must have no charged rows (it is then counted per record)."""
    if reader == 'openai':
        if rows is None:
            raise SystemExit('LEDGER_MISSING_FOR_OPENAI')
        odd = [r for r in rows if r.get('caller') != M.CALLER or r.get('model') != M.MODEL]
        if odd:
            raise SystemExit(f'LEDGER_READER_MISMATCH {len(odd)} rows not {M.CALLER}/{M.MODEL}')
        return rows
    if rows and any(r.get('outcome') != 'DENIED' for r in rows):
        raise SystemExit(f'LEDGER_READER_MISMATCH {reader} answers with a charged ledger')
    return None


def ledger_rows(run: Path) -> list[dict]:
    """Only the file the guard writes (``ledger/usage.jsonl``; review #878, round 3)."""
    from amidst.q1q5 import api_budget as ab
    out = []
    f = run / 'ledger' / ab.LEDGER_NAME
    if f.is_file():
        for line in f.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def usability(pairs: list[dict], answers: dict, ledger: list[dict] | None = None) -> dict:
    """A: valid answers / calls actually charged. Every charged attempt counts (failed transport attempts and retries
    included, from the guard's ledger; review #878, 7); without a ledger, one call per cached record."""
    calls = [answers[(p['pair_id'], o)] for p, o in M.jobs_of(pairs) if (p['pair_id'], o) in answers]
    valid = [r for r in calls if r['status'] == 'VALID']
    status = Counter(r['status'] for r in calls)
    by_set = {s: frac(sum(r['status'] == 'VALID' for r in calls if r['pair_id'][0] == s), sum(r['pair_id'][0] == s for r in calls))
              for s in ('E', 'K')}
    lat = sorted(r['api_s'] for r in calls if isinstance(r.get('api_s'), (int, float)))
    decided = sum(r['answer'] != 'CANNOT_TELL' for r in valid)
    expected = 2 * len(pairs)
    charged = [r for r in (ledger or []) if r.get('outcome') != 'DENIED']
    attempts = len(charged) if ledger is not None else sum(int(r.get('attempts') or 1) for r in calls)
    if attempts < len(calls):
        raise SystemExit(f'LEDGER_SHORTER_THAN_ANSWERS {attempts} < {len(calls)}')
    return {'calls': len(calls), 'expected_calls': expected, 'valid': len(valid), 'status': dict(sorted(status.items())),
            'attempts_charged': attempts, 'denied': sum(r.get('outcome') == 'DENIED' for r in (ledger or [])),
            'ledger_cost_usd': None if ledger is None else round(sum(r['est_cost_usd'] for r in charged
                                                                    if isinstance(r.get('est_cost_usd'), (int, float))), 6),
            'usable_rate': frac(len(valid), attempts), 'usable_rate_by_set': by_set,
            'pass': len(calls) == expected and Fraction(len(valid), max(1, attempts)) >= USABLE_MIN,
            'answer_rate_all_valid': frac(decided, len(valid)),
            'api_s_p50': round(statistics.median(lat), 3) if lat else None,
            'api_s_p95': round(lat[min(len(lat) - 1, int(0.95 * (len(lat) - 1) + 0.5))], 3) if lat else None,
            'cost_usd': round(sum(r.get('cost_usd') or 0.0 for r in calls), 6),
            'prompt_tokens_median': statistics.median([r['prompt_tokens'] for r in calls if r.get('prompt_tokens')] or [0]),
            'completion_tokens_median': statistics.median([r['completion_tokens'] for r in calls if r.get('completion_tokens')] or [0])}


def discrimination(S, e_pairs: list[dict], lab: dict, answers: dict, families: list[str]) -> dict:
    """B. The bootstrap resamples all ``families`` (16; a family without such pairs adds none), and the 0.80 test uses the
    unrounded AUC (review #878, 4)."""
    by = {}
    for p in e_pairs:
        ps = M.pair_p_same(answers, p['pair_id'])
        if ps is not None:
            by.setdefault(lab[p['pair_id']]['b'], []).append((p['family'], ps))
    vals = {k: [v for _, v in xs] for k, xs in by.items()}
    res = {'n_by_label': {k: len(v) for k, v in sorted(vals.items())}, 'mean_p_same_by_label':
           {k: round(sum(v) / len(v), 4) for k, v in sorted(vals.items())}}
    for neg in ('A', 'B', 'C'):
        a = E6.auc(vals.get('T', []), vals.get(neg, []))
        clusters = {f: [] for f in families}
        for lbl in ('T', neg):
            for fam, v in by.get(lbl, []):
                clusters.setdefault(fam, []).append((lbl, v))

        def stat(cs, neg=neg):
            pos = [v for c in cs for lbl, v in c if lbl == 'T']
            ng = [v for c in cs for lbl, v in c if lbl == neg]
            return E6.auc(pos, ng)
        ci = S.cluster_bootstrap({k: sorted(v) for k, v in clusters.items()}, stat) if a is not None else None
        res[f'auc_T_vs_{neg}'] = None if a is None else round(a, 4)
        res[f'auc_T_vs_{neg}_ci95'] = None if ci is None else [round(x, 4) for x in ci]
        res[f'_raw_{neg}'] = a
    ta, tb = res.pop('_raw_A'), res.pop('_raw_B')
    res.pop('_raw_C')
    res['bootstrap_families'] = len(families)
    res['pass'] = ta is not None and tb is not None and ta >= AUC_MIN and tb >= AUC_MIN
    return res


def confidence(e_pairs: list[dict], lab: dict, answers: dict, *, exclude_none: bool = False) -> dict:
    """C1-C4 on every valid answer (each order separately). A non-T candidate = any label other than T (NONE included unless
    ``exclude_none``)."""
    recs = []
    for p in e_pairs:
        lbl = lab[p['pair_id']]['b']
        if exclude_none and lbl == 'NONE':
            continue
        for o in (0, 1):
            r = answers.get((p['pair_id'], o))
            if r and r['status'] == 'VALID':
                recs.append((lbl == 'T', r))
    decided = [(t, r) for t, r in recs if r['answer'] != 'CANNOT_TELL']
    scored = [(t, r, max(r['confidence'], 0.5)) for t, r in decided if r['confidence'] is not None]

    def correct(t, r):
        return (r['answer'] == 'SAME') == t
    bins, ece_num = [], 0.0
    for lo, hi in zip(ECE_BINS, ECE_BINS[1:]):
        b = [(t, r, c) for t, r, c in scored if lo <= c < hi]
        if b:
            acc = sum(correct(t, r) for t, r, _ in b) / len(b)
            conf = sum(c for _, _, c in b) / len(b)
            ece_num += len(b) * abs(acc - conf)
            bins.append({'bin': [lo, round(min(hi, 1.0), 1)], 'n': len(b), 'accuracy': round(acc, 4), 'mean_confidence': round(conf, 4)})
    ece = ece_num / len(scored) if scored else None
    high = [(t, r) for t, r, c in scored if c >= 0.9]
    high_ok = sum(correct(t, r) for t, r in high)
    nonT = [r for t, r in recs if not t]
    over = sum(r['answer'] == 'SAME' and r['confidence'] is not None and r['confidence'] >= 0.9 for r in nonT)
    c = {'C1_ece_le_0.10': None if len(scored) < MIN_N else ece <= ECE_MAX,
         'C2_high_accuracy_ge_0.85': None if len(high) < MIN_N else Fraction(high_ok, len(high)) >= HIGH_ACC_MIN,
         'C3_overconfident_same_on_nonT_le_0.10': None if len(nonT) < MIN_N else Fraction(over, len(nonT)) <= OVERCONF_MAX,
         'C4_answer_rate_ge_0.30': None if len(recs) < MIN_N else Fraction(len(decided), len(recs)) >= ANSWER_RATE_MIN}
    verdict = 'UNDETERMINED' if any(v is None for v in c.values()) else 'USABLE' if all(c.values()) else 'UNUSABLE'
    answers_by = Counter((('T' if t else 'nonT'), r['answer']) for t, r in recs)
    return {**c, 'verdict': verdict, 'ece': None if ece is None else round(ece, 4), 'ece_bins': bins, 'n_valid_answers': len(recs),
            'n_decided': len(decided), 'n_with_confidence': len(scored),
            'n_confidence_below_0.5_counted_as_0.5': sum(r['confidence'] < 0.5 for _, r in decided if r['confidence'] is not None), 'answer_rate': frac(len(decided), len(recs)),
            'high': {'n': len(high), 'correct': high_ok, 'accuracy': frac(high_ok, len(high))},
            'overconfident_same_on_nonT': {'n': len(nonT), 'count': over, 'rate': frac(over, len(nonT))},
            'answers_by_truth': {f'{a}|{b}': n for (a, b), n in sorted(answers_by.items())}}


def order(pairs: list[dict], answers: dict) -> dict:
    both = [(p, answers[(p['pair_id'], 0)], answers[(p['pair_id'], 1)]) for p in pairs
            if all((p['pair_id'], o) in answers and answers[(p['pair_id'], o)]['status'] == 'VALID' for o in (0, 1))]
    same = sum(a['answer'] == b['answer'] for _, a, b in both)
    e = [(a, b) for p, a, b in both if p['set'] == 'E']
    left = frac(sum(a['answer'] == 'SAME' for a, _ in e), len(e))
    right = frac(sum(b['answer'] == 'SAME' for _, b in e), len(e))
    return {'pairs_both_valid': len(both), 'consistent': same, 'consistency': frac(same, len(both)),
            'consistency_by_set': {s: frac(sum(a['answer'] == b['answer'] for p, a, b in both if p['set'] == s),
                                           sum(p['set'] == s for p, _, _ in both)) for s in ('E', 'K')},
            'E_same_rate_reference_left': left, 'E_same_rate_reference_right': right,
            'pass': bool(both) and len(both) >= MIN_N and Fraction(same, len(both)) >= SWAP_MIN}


def k_purity(k_pairs: list[dict], lab: dict) -> dict:
    out = {}
    for typ in ('P1', 'N1'):
        ps = [lab[p['pair_id']] for p in k_pairs if p['type'] == typ]
        both = [x for x in ps if x['a'] != 'NONE' and x['b'] != 'NONE']
        same = sum(x['a'] == x['b'] for x in both)
        out[typ] = {'pairs': len(ps), 'both_labelled': len(both), 'same_person': same,
                    'purity': frac(same if typ == 'P1' else len(both) - same, len(both))}
    return out


def lr_check(e_pairs: list[dict], lab: dict, apply_doc: dict) -> dict:
    """Description: per LR class, the calibrated LR (all-families fit) and the empirical T / non-T LR on E."""
    fit = apply_doc['lr']['all_families_description']
    n = {True: Counter(), False: Counter()}
    for p in e_pairs:
        c = apply_doc['pairs'][p['pair_id']]['class']
        if c is not None:
            n[lab[p['pair_id']]['b'] == 'T'][c] += 1
    nt, nn = sum(n[True].values()), sum(n[False].values())
    return {c: {'lr_calibrated_K': round(fit['lr'][c], 4), 'E_T': n[True][c], 'E_nonT': n[False][c],
                'lr_empirical_E': None if not nt or not nn else round(((n[True][c] + 0.5) / (nt + 2.5)) / ((n[False][c] + 0.5) / (nn + 2.5)), 4)}
            for c in M.LR_CLASSES}


# ------------------------------------------------------------------------------------------------ E (display-override proxy)
def oracle_rows(inp: dict, pack_rows: dict, n1_arms: Path, n1_report: dict, e_pairs: list[dict], lab: dict) -> dict:
    maps = {}
    for p in e_pairs:
        maps.setdefault(p['case_id'], {})[(p['tick'], tuple(p['members']))] = M.LR_CLIP if lab[p['pair_id']]['b'] == 'T' else 1 / M.LR_CLIP
    out = {}
    for cid in sorted(inp['cases']):
        rows, beliefs = M.load_n1(n1_arms, cid, n1_report)
        out[cid], _ = M.override_case(rows, beliefs, pack_rows[cid], maps.get(cid, {}))
    return out


def false_lock_composition_1hz(S, inp: dict, rows_by_case: dict, classes: dict) -> dict:
    """As tracker_n1_eval.false_lock_composition on the 1 Hz subset: each tick is 1.0 s and a run continues over a
    QUERY_STRIDE gap (review #878, 5); the origin is the class of the previous 1 Hz tick."""
    on, origin = Counter(), Counter()
    for cid in sorted(inp['cases']):
        gt, cls = E6.actors_by_tick(inp['gt'][cid]), classes[cid]
        order_ = sorted(cls)
        prev = {t: cls[q] for q, t in zip(order_, order_[1:])}
        runs = []
        for r in sorted(rows_by_case[cid], key=lambda r: r['tick']):
            if cls.get(r['tick']) != 'FALSE_LOCK':
                continue
            if runs and r['tick'] == runs[-1][-1]['tick'] + M.QUERY_STRIDE:
                runs[-1].append(r)
            else:
                runs.append([r])
        for run in runs:
            org = T.false_lock_origin(prev.get(run[0]['tick']))
            for r in run:
                tr, actors = r['tracking'], gt[r['tick']]
                locked = T.actor_under(S, actors, tr['active_cam'], tr.get('box'), tr['est_xy'])
                t = actors.get(T.TARGET)
                if locked == 'NONE' and t and t.get('present') and math.dist(tr['est_xy'], t['xy']) <= T.NEAR_M:
                    locked = 'TARGET_NEAR'
                on[locked] += 1
                origin[org] += 1
    n = sum(on.values())

    def tal(c):
        return {k: {'seconds': float(v), 'share': frac(v, n)} for k, v in sorted(c.items())}
    return {'seconds': float(n), 'locked_on': tal(on), 'origin': tal(origin)}


def subset_counts(S, inp: dict, rows_by_case: dict, regime_of: dict) -> dict:
    scored = T.score_group(S, inp, rows_by_case, regime_of)
    sub_rows = {c: subset_ticks(r) for c, r in rows_by_case.items()}
    sub_cls = {c: {t: v for t, v in scored['classes'][c].items() if t % M.QUERY_STRIDE == 0} for c in rows_by_case}
    counts = E6.error_counts(S, inp, sub_rows, sub_cls)
    return {'counts': counts, 'classes': sub_cls, 'rows': sub_rows}


def seconds_1hz(c: dict) -> dict:
    return {**{f'{k}_s': float(c[k]) for k in ('wrong', 'same_color', 'false_lock', 'lost')},
            'wrong_plus_false_lock_s': float(c['wrong'] + c['false_lock']),
            'follow_rate': frac(c['correct'], c['visible']), 'visible_ticks': c['visible']}


def family_bootstrap(S, inp: dict, a_case: dict, b_case: dict, fn) -> dict:
    clusters = {}
    for cid, meta in inp['cases'].items():
        clusters.setdefault(meta['family'], []).append((a_case[cid], b_case[cid]))
    point = fn(list(clusters.values()))
    ci = S.cluster_bootstrap({k: sorted(v, key=lambda x: json.dumps(x, sort_keys=True)) for k, v in clusters.items()}, fn)
    return {'point': None if point is None else round(point, 4), 'ci95_family_bootstrap': None if ci is None else [round(x, 4) for x in ci]}


def follow_diff(vs):
    a = sum(x['correct'] for v in vs for x, _ in v)
    b = sum(y['correct'] for v in vs for _, y in v)
    vis = sum(y['visible'] for v in vs for _, y in v)
    return (a - b) / vis if vis else None


def wfl_diff(vs):
    return float(sum(x['wrong'] + x['false_lock'] - y['wrong'] - y['false_lock'] for v in vs for x, y in v))


def proxy(S, inp: dict, regime_of: dict, rows_by_arm: dict) -> dict:
    b1 = subset_counts(S, inp, inp['b1'], regime_of)
    res = {'B1': {'ticks': b1['counts']['total'], 'seconds_1hz': seconds_1hz(b1['counts']['total'])}}
    per = {'B1': b1['counts']['per_case']}
    for arm, rows in rows_by_arm.items():
        c = subset_counts(S, inp, rows, regime_of)
        per[arm] = c['counts']['per_case']
        res[arm] = {'ticks': c['counts']['total'], 'seconds_1hz': seconds_1hz(c['counts']['total']),
                    'verdict_vs_b1': N1E.verdict(c['counts']['total'], b1['counts']['total']),
                    'false_lock_composition': false_lock_composition_1hz(S, inp, c['rows'], c['classes']),
                    'per_case_ticks': c['counts']['per_case']}
    main = 'N1+V'
    res['bootstrap'] = {'N1+V_minus_N1_follow_rate': family_bootstrap(S, inp, per[main], per['N1'], follow_diff),
                        'N1+V_minus_N1_wrong_plus_false_lock_s': family_bootstrap(S, inp, per[main], per['N1'], wfl_diff),
                        'N1+V_minus_B1_follow_rate': family_bootstrap(S, inp, per[main], per['B1'], follow_diff),
                        'N1+V_minus_B1_wrong_plus_false_lock_s': family_bootstrap(S, inp, per[main], per['B1'], wfl_diff)}
    return res


def overall(a: dict, b: dict, c: dict, d: dict, e_verdict: str) -> str:
    e_pass = e_verdict == 'EFFECTIVE'
    if a['pass'] and b['pass'] and c['verdict'] == 'USABLE' and d['pass'] and e_pass:
        return 'PASS'
    if a['pass'] and (b['pass'] or c['verdict'] == 'USABLE' or e_pass):
        return 'PARTIAL'
    return 'FAIL'


def dump(path: Path, doc) -> None:
    path.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False, ensure_ascii=False) + '\n')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--allow-rebuilt-gt', action='store_true')
    ap.add_argument('--f4-report', type=Path)
    ap.add_argument('--n1-arms', type=Path, required=True)
    ap.add_argument('--run', type=Path, required=True, help='the tracker_n5_cloud.py output folder')
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}
    # inference outputs, checked against apply.json
    pairs_raw = (a.run / 'pairs.json').read_bytes()
    answers_raw = (a.run / 'answers.jsonl').read_bytes()
    apply_raw = (a.run / 'apply.json').read_bytes()
    apply_doc = json.loads(apply_raw)
    if (apply_doc['inputs']['pairs_sha256'] != hashlib.sha256(pairs_raw).hexdigest()
            or apply_doc['inputs']['answers_sha256'] != hashlib.sha256(answers_raw).hexdigest() or apply_doc['gt_read']):
        raise SystemExit('APPLY_INPUTS_DIFFER')
    pairs_doc = json.loads(pairs_raw)
    if pairs_doc['gt_read']:
        raise SystemExit('PAIRS_READ_GT')
    pairs = pairs_doc['pairs']
    check_apply_receipt(apply_doc)
    answers = M.load_answers(a.run / 'answers.jsonl', reader=apply_doc['reader'], pairs=pairs,
                             reject={tuple(k) for k in apply_doc['legacy_rejected']})   # the same answers apply used
    n1_report = json.loads((a.n1_arms / 'arms_report.json').read_bytes())
    if hashlib.sha256((a.n1_arms / 'arms_report.json').read_bytes()).hexdigest() != pairs_doc['inputs']['n1_arms_report_sha256']:
        raise SystemExit('N1_ARMS_DIFFER_FROM_SAMPLING')
    # stage-0 gates (as tracker_n1_eval)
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
    rows, _ = T.replay_arm(S, inp, graph, None, None)
    gate_b = {cid: H.b1_reproduced(rows[cid], inp['b1'][cid]) for cid in sorted(inp['cases'])}
    if not all(r['ok'] for r in gate_b.values()):
        raise SystemExit('G0B_B1_NOT_REPRODUCED')
    regime_of = T.regimes(inp)
    b1 = T.score_group(S, inp, inp['b1'], regime_of)
    got = {k: b1['totals'][k] for k in T.E8_B1}
    if got != T.E8_B1:
        raise SystemExit(f'G0C_B1_TOTALS_DIFFER {got} != {T.E8_B1}')
    g0d = None
    if rebuilt:
        report = json.loads(T.read_pinned(a.f4_report, T.F4_REPORT_SHA, 'G0D_F4_REPORT_PIN_MISMATCH'))
        compared, bad = T.f4_case_differences(b1['per_case'], report)
        if bad or compared != len(rebuilt):
            raise SystemExit(f'G0D_E3_CASES_DIFFER compared {compared} of {len(rebuilt)}: {bad}')
        g0d = {'f4_report_sha256': T.F4_REPORT_SHA, 'rebuilt_cases_identical': compared}
    # rows of every arm
    rows_by_arm = {'N1': N1E.load_rows(a.n1_arms, n1_report, 'N1', inp['cases'])}
    for arm in ('N1+V', 'N1+V-raw'):
        rows_by_arm[arm] = {}
        for cid in sorted(inp['cases']):
            raw = (a.run / 'arms' / arm / f'{cid}.rows.json').read_bytes()
            if hashlib.sha256(raw).hexdigest() != apply_doc['arms'][arm][cid]['sha256']:
                raise SystemExit(f'ARM_FILE_SHA_MISMATCH {arm} {cid}')
            rows_by_arm[arm][cid] = json.loads(raw)['rows']
    e_pairs = [p for p in pairs if p['set'] == 'E']
    k_pairs = [p for p in pairs if p['set'] == 'K']
    lab = labels(S, inp, pairs)
    pack_rows = {cid: {r['tick']: r for r in inp['ticks'][cid]} for cid in inp['cases']}
    rows_by_arm['N1+oracle'] = oracle_rows(inp, pack_rows, a.n1_arms, n1_report, e_pairs, lab)
    for arm, rbc in rows_by_arm.items():
        if any(len(rbc[c]) != len(inp['b1'][c]) for c in rbc):
            raise SystemExit(f'ARM_ROW_COUNT_DIFFERS {arm}')
    A_ = usability(pairs, answers, ledger_for(apply_doc['reader'],
                                               ledger_rows(a.run) if (a.run / 'ledger' / 'usage.jsonl').is_file() else None))
    B_ = discrimination(S, e_pairs, lab, answers, sorted({m['family'] for m in inp['cases'].values()}))
    C_ = confidence(e_pairs, lab, answers)
    C_desc = confidence(e_pairs, lab, answers, exclude_none=True)
    D_ = order(pairs, answers)
    E_ = proxy(S, inp, regime_of, rows_by_arm)
    e_verdict = E_['N1+V']['verdict_vs_b1']['verdict']
    ref_labels = {cid: E6.label_of(S, E6.actors_by_tick(inp['gt'][cid])[r['tick']], r['camera_id'], r['box'])
                  for cid, r in pairs_doc['references'].items() if r is not None}
    doc = {'schema': SCHEMA, 'identity': 'UNCONFIRMED', 'exploratory': True, 'evaluation_only': True,
           'gates': {'G0a_pack_files_verified': n_files, 'G0b_b1_reproduced_cases': len(gate_b), 'G0c_b1_totals': got,
                     'G0d_f4_per_case': g0d},
           'inputs': {'pack_manifest_sha256': T.PACK_MANIFEST_SHA, 'mac_index_sha256': T.MAC_INDEX_SHA, 'gt_source': gt_set,
                      'gt_source_by_case': inp['gt_source_by_case'], 'gt_pinned_to_e8_r1': gt_set == 'original',
                      'scorer_sha256': T.F4.SCORER_SHA, 'pairs_sha256': hashlib.sha256(pairs_raw).hexdigest(),
                      'answers_sha256': hashlib.sha256(answers_raw).hexdigest(), 'apply_sha256': hashlib.sha256(apply_raw).hexdigest(),
                      'n1_arms_report_sha256': pairs_doc['inputs']['n1_arms_report_sha256']},
           'code_sha256': code, 'pairs_totals': pairs_doc['totals'], 'reference_labels': ref_labels,
           'A_usability': A_, 'B_discrimination': B_, 'C_confidence': C_, 'C_confidence_excluding_NONE_description': C_desc,
           'D_order': D_, 'E_display_override_proxy': E_, 'K_purity': k_purity(k_pairs, lab), 'lr_check_description': lr_check(e_pairs, lab, apply_doc),
           'verdict': {'A': A_['pass'], 'B': B_['pass'], 'C': C_['verdict'], 'D': D_['pass'], 'E': e_verdict,
                       'overall': overall(A_, B_, C_, D_, e_verdict)}}
    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    a.out.mkdir(parents=True, exist_ok=True)
    dump(a.out / 'eval.json', doc)
    print(json.dumps({'verdict': doc['verdict'], 'A': {k: A_[k] for k in ('usable_rate', 'answer_rate_all_valid', 'api_s_p95', 'cost_usd')},
                      'B': {k: B_[k] for k in ('auc_T_vs_A', 'auc_T_vs_B')}, 'C': {k: C_[k] for k in ('ece', 'verdict')},
                      'D': D_['consistency'], 'E': {arm: E_[arm]['seconds_1hz'] for arm in ('B1',) + ARMS}}, indent=1, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
