"""#886 / #845, P2 "confirmation continuation": run the oracle arms and score them against Ground Truth. SCORING SIDE.

Preregistration: ``docs/evaluation/TRACKER_P2_CONTINUATION_20261201.md`` (D484, SHA-256 9e5f9102...b948). Every group answers with the N3
oracle (``tracker_n3_eval.OracleSource``, unchanged: LR 20 for the target box, 1/20 otherwise; GT labels are read only here). The
masked group takes only the *availability and latency* of the N5 cache, never an answer. 0 paid calls, no network, no rendering.

Two stages (the second only after the first passed its gates, before any effect number is computed):

  --stage arms   run every group twice (determinism), write rows / logs, the structural gates A2-A7 / A10 / A14, G2 (the P2 program with
                 the carry off gives the N3 groups bit for bit) and G3 (frozen file hashes); no scoring of any P2 group
  --stage score  stage-0 gates G0a-G0d, the published N3 oracle counts (G2b), then C1-C5, the differences with 95% family-bootstrap
                 intervals, the verdicts of section 4.2, the swap rate and the display-flip table

  PYTHONPATH=src python scripts/evaluation/tracker_p2_eval.py --stage arms --pack <pack> --mac-index <mac_index.json> --gt-dir <e3 rebuilt> \
    --gt-dir <e6 root> --allow-rebuilt-gt --f4-report <report.json> --n5-run <run> --out <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n1_eval as N1E  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_eval as N3E  # noqa: E402
import tracker_lost_decomp as LD  # noqa: E402
import tracker_n6_eval as E6  # noqa: E402
import tracker_p2 as P2  # noqa: E402
import tracker_stage0 as T  # noqa: E402

from amidst.evaluation import e8_handoff as H  # noqa: E402

SCHEMA = 'amidst.tracker-p2.eval.v1'
CODE_FILES = ('scripts/evaluation/tracker_p2_eval.py', 'scripts/evaluation/tracker_lost_decomp.py') + P2.CODE_FILES + N3E.CODE_FILES
# section 9 of the preregistration: the frozen files, hashed on main 93ed0727
FROZEN_SHA256 = {
    'scripts/evaluation/tracker_n1.py': '9f07a26dc65540cfc8ec401fd3f6f0f3d40b41af6e76e31ece20025e5fa6165c',
    'scripts/evaluation/tracker_n3.py': '580171df7f0308fcf3fbb224f1fe6fddb54fec852aafbc76fe34fc53fb8bdf1c',
    'scripts/evaluation/tracker_n3_eval.py': '035ebd7b2f8f94451feedf29b44667b34b7fa0739e81008c1d5d2ebddf84d618',
    'scripts/evaluation/tracker_n1_eval.py': '70a9c569254b69f298b7615c5cef1e6126e4aa18deaea962fe41e23182add3e7',
    'scripts/evaluation/tracker_n6_appearance.py': '37bdf9f88fb8393ae55a652d4ab17b0ee6ffa4d15372dd4f67f4220bd5f64998',
    'scripts/evaluation/tracker_stage0.py': 'edbd6c3487e6eaeff76fbd23707c69311be3e2e41e9fb8f8ad823cfc0536b022',
    'scripts/evaluation/tracker_n6_eval.py': '3d9ecc2a9a71247b8f8fcdfbde90fc6b3c2a4a78cec553eed73ed95ced736006',
}
N3_ENTRY_B_SHA256 = 'c472a723edd548a6d0337bfaa59fee518f57f45c28f734bb9961014e66edac08'
# section 9 of the preregistration (JSON block of the criteria constants); a test compares this with the document text
CRITERIA = {'min_follow_gain_pt': 2.0, 'trade_ratio': 2, 'upper_bound_fraction_of_gain': 0.5, 'mechanism_fraction': 0.5,
            'swap_rate_max': 0.1, 'bootstrap_seed': 660, 'bootstrap_n': 2000}
TICK_S = T.TICK_S if hasattr(T, 'TICK_S') else 0.2


def arm_table(cache) -> dict:
    """Every group of section 3: name -> how it is run. ``mask``: the oracle answers only the questions the N5 cache has a valid
    answer for (and takes their measured latencies); ``spec``: the N3 spec (latency); ``p2``: carry settings; ``n3``: N3 overrides."""
    full = {'latency': 'zero'}
    table = {
        'N3-oracle': {'mask': True, 'spec': {}, 'p2': P2.OFF, 'base': None, 'line': 'delay'},
        'N3-oracle-full': {'mask': False, 'spec': full, 'p2': P2.OFF, 'base': None, 'line': 'full'},
        'P2-oracle': {'mask': True, 'spec': {}, 'p2': {}, 'base': 'N3-oracle', 'line': 'delay'},
        'P2-oracle-full': {'mask': False, 'spec': full, 'p2': {}, 'base': 'N3-oracle-full', 'line': 'full'},
        'CEIL-every-tick': {'mask': False, 'spec': full, 'p2': P2.OFF, 'base': 'N3-oracle-full', 'line': 'ceiling',
                            'n3': P2.CEIL_N3},
    }
    for name, over in P2.SENSITIVITY.items():
        table[name] = {'mask': False, 'spec': full, 'p2': over, 'base': 'N3-oracle-full', 'line': 'sensitivity'}
    return table


def merged_p2(over: dict) -> dict:
    return dict(P2.P2_PARAMS, **over)


# ------------------------------------------------------------------------------------------------ criteria (section 4.2)
def difference(S, inp: dict, arm_ticks: dict, base_ticks: dict, bq_ticks: dict | None = None) -> dict:
    """Arm minus base on exact tick counts: follow rate (points), correct / wrong / false-lock / wrong + false-lock seconds, and the
    ``BETWEEN_QUESTIONS`` seconds when given. 95% intervals: 16-family cluster bootstrap (``cluster_bootstrap``, seed 660, 2000)."""
    clusters = {}
    for cid, meta in inp['cases'].items():
        a, b = arm_ticks[cid], base_ticks[cid]
        if a['visible'] != b['visible']:
            raise SystemExit(f'VISIBLE_TICKS_DIFFER {cid}')
        bq = 0 if bq_ticks is None else bq_ticks['arm'][cid] - bq_ticks['base'][cid]
        clusters.setdefault(meta['family'], []).append((a['correct'] - b['correct'], a['visible'], a['wrong'] - b['wrong'],
                                                        a['false_lock'] - b['false_lock'], bq))

    def total(vs, i):
        return sum(x[i] for v in vs for x in v)
    stats = {
        'follow_pt': lambda vs: 100 * total(vs, 0) / total(vs, 1) if total(vs, 1) else None,
        'correct_s': lambda vs: T.seconds(total(vs, 0)),
        'wrong_s': lambda vs: T.seconds(total(vs, 2)),
        'false_lock_s': lambda vs: T.seconds(total(vs, 3)),
        'wrong_plus_false_lock_s': lambda vs: T.seconds(total(vs, 2) + total(vs, 3)),
    }
    if bq_ticks is not None:
        stats['between_questions_s'] = lambda vs: T.seconds(total(vs, 4))
    out = {}
    allv = list(clusters.values())
    for name, fn in stats.items():
        point = fn(allv)
        ci = S.cluster_bootstrap({k: sorted(v) for k, v in clusters.items()}, fn)
        out[name] = {'point': point, 'lo': None if ci is None else ci[0], 'hi': None if ci is None else ci[1]}
    d = {'correct': total(allv, 0), 'visible': total(allv, 1), 'wrong': total(allv, 2), 'false_lock': total(allv, 3)}
    out['ticks'] = {**d, 'error': d['wrong'] + d['false_lock'], 'follow_fraction': str(Fraction(d['correct'], d['visible']))}
    out['between_questions_available'] = bq_ticks is not None
    return out


STAT_KEYS = ('follow_pt', 'correct_s', 'wrong_s', 'false_lock_s', 'wrong_plus_false_lock_s', 'between_questions_s')


def round_diff(diff: dict) -> dict:
    """The report form of ``difference``: every statistic rounded to 6 decimals. The verdicts use the unrounded values (a follow gain of
    1.9999996 pt is not +2.0 pt)."""
    out = dict(diff)
    for k in STAT_KEYS:
        if k in diff:
            out[k] = {x: None if v is None else round(v, 6) for x, v in diff[k].items()}
    return out


def verdict_p2(diff: dict, regressed: list, swap: tuple | None, line: str) -> dict:
    """Section 4.2 on the numbers of ``difference``. ``regressed``: the C1-C5 keys the base passes and the arm fails. ``line``: ``full``
    (decides EFFECTIVE) or ``delay`` (never EFFECTIVE: the delay and the mask limit the carry; section 4.2 last paragraph).
    ``swap``: (positive carry applications on a non-target, all positive carry applications) from the log of the written rows, or None /
    a zero denominator when there is none (H4 is then not estimable). H4 compares the exact fraction, never a rounded rate."""
    cr = CRITERIA
    swap_rate = None if not swap or not swap[1] else round(swap[0] / swap[1], 6)                     # the reported value only
    f, e, w, fl = diff['follow_pt'], diff['wrong_plus_false_lock_s'], diff['wrong_s'], diff['false_lock_s']
    gain_s, t = diff['correct_s']['point'], diff['ticks']
    harm = {'H1_wrong_plus_false_lock_lower_gt_0': e['lo'] > 0,
            'H2_wrong_or_false_lock_lower_gt_0': w['lo'] > 0 or fl['lo'] > 0,
            'H3_a_criterion_the_base_passes_now_fails': bool(regressed),
            'H4_positive_carry_on_non_target_gt_10pct': bool(swap and swap[1] and Fraction(swap[0], swap[1]) > Fraction(str(cr['swap_rate_max'])))}
    # H4 cannot be estimated without a single positive carry application in the log of the written rows (a zero denominator is not 0%)
    bq = diff['between_questions_s']['point'] if diff.get('between_questions_available') else None
    eff = {'E1_follow_point_gt_0_and_lower_gt_0': f['point'] > 0 and f['lo'] > 0,
           'E2_follow_point_ge_min_gain': f['point'] >= cr['min_follow_gain_pt'],
           'E3_trade_ratio': t['correct'] > 0 and t['correct'] >= cr['trade_ratio'] * max(t['error'], 0),
           'E4_error_upper_le_half_of_gain': e['hi'] <= cr['upper_bound_fraction_of_gain'] * gain_s,
           'E5_between_questions_explains_the_gain': None if bq is None else (bq < 0 and -bq >= cr['mechanism_fraction'] * gain_s)}
    known = all(v for k, v in eff.items() if k != 'E5_between_questions_explains_the_gain')
    e5 = eff['E5_between_questions_explains_the_gain']
    if any(harm.values()):
        label = 'HARMFUL'
    elif f['point'] <= 0:
        label = 'NO_GAIN'
    elif known and e5 is True:
        label = 'EFFECTIVE' if line == 'full' else 'E_ALL_MET_NOT_DECIDED'
    elif known and e5 is None:
        label = 'PENDING_E5' if line == 'full' else 'E_ALL_MET_NOT_DECIDED'
    else:
        label = 'SAME_DIRECTION'
    return {'verdict': label, 'harm': harm, 'h4_estimable': swap_rate is not None, 'effective_conditions': eff,
            'regressed_criteria': regressed, 'swap_rate': swap_rate, 'line': line}


def regressed_criteria(base_verdict: dict, arm_verdict: dict) -> list:
    return sorted(k for k in base_verdict if k.startswith('C') and base_verdict[k] and not arm_verdict[k])


def swap_stats(S, res: dict, gt_actors: dict, ticks: dict) -> dict:
    """Section 6.3: label the successor observation of every carry application with GT (``label_of`` of its representative box)."""
    cnt = Counter()
    for cid, doc in res.items():
        for tick, _t_e, _src, _age, lr, succ in doc['log'].get('carry', []):
            rep = N3.representative(tuple(succ), ticks[cid][tick]['dets'])
            label = E6.label_of(S, gt_actors[cid].get(tick, {}), rep['camera_id'], rep['box'])
            cnt[('positive' if lr > 1.0 else 'negative', 'target' if label == 'T' else 'non_target')] += 1
    pos = cnt[('positive', 'target')] + cnt[('positive', 'non_target')]
    neg = cnt[('negative', 'target')] + cnt[('negative', 'non_target')]
    return {'positive_on_target': cnt[('positive', 'target')], 'positive_on_non_target': cnt[('positive', 'non_target')],
            'negative_on_target': cnt[('negative', 'target')], 'negative_on_non_target': cnt[('negative', 'non_target')],
            'swap_rate': round(cnt[('positive', 'non_target')] / pos, 6) if pos else None,           # None: no application, not estimable
            'false_suppress_rate': round(cnt[('negative', 'target')] / neg, 6) if neg else None}


def between_questions_ticks(S, n_inp: dict, gt_actors: dict, rows_by_case: dict, classes: dict, has_ref: dict) -> dict:
    """E5: LOST ticks whose first reason (PR #885 ``tracker_lost_decomp.lost_reason``, imported, not copied) is BETWEEN_QUESTIONS.
    That bucket needs only the tracking state, the target detections and observations, and the question stride, so no trace is passed."""
    out = {}
    for cid, rows in rows_by_case.items():
        by_tick = {r['tick']: r for r in n_inp['ticks'][cid]}
        n = 0
        for r in rows:
            tick = r['tick']
            if classes[cid].get(tick) != 'LOST':
                continue
            tdets = LD.target_dets(S, by_tick[tick], gt_actors[cid].get(tick, {}))
            obs = N.merge_observations(by_tick[tick]['cands'], N.PARAMS)
            obs_t = [o for o in obs if any(LD.member_key(m) in tdets for m in o['members'])]
            n += LD.lost_reason(tick, r['tracking'], tdets, obs_t, None, [], has_ref[cid]) == 'BETWEEN_QUESTIONS'
        out[cid] = n
    return out


def flip_table(arm_classes: dict, base_classes: dict) -> dict:
    """Ticks whose class differs between an arm and its base: ``base>arm`` -> count."""
    c = Counter()
    for cid in base_classes:
        for tick, cls in base_classes[cid].items():
            if arm_classes[cid].get(tick) != cls:
                c[f'{cls}>{arm_classes[cid].get(tick)}'] += 1
    return dict(sorted(c.items()))


def baseline_gate(published: dict, got: dict) -> list[str]:
    """G2b: the N3 oracle groups regenerated here against ``entry_b.json`` of N3: every per-case tick count equal."""
    bad = []
    for arm, per_case in published.items():
        for cid, want in per_case.items():
            if got[arm][cid] != want:
                bad.append(f'G2B_COUNTS_DIFFER {arm} {cid}')
        if set(got[arm]) != set(per_case):
            bad.append(f'G2B_CASES_DIFFER {arm}')
    return bad


# ------------------------------------------------------------------------------------------------ groups
def build_source(spec_row: dict, S, gt_actors: dict, ticks: dict, cache):
    return N3E.OracleSource(S, gt_actors, ticks, cache if spec_row['mask'] else None)


def run_group(row: dict, n_inp: dict, source) -> dict:
    n3 = dict(N3.N3_PARAMS, **row.get('n3', {}))
    return P2.run_all(n_inp, source, row['spec'], merged_p2(row['p2']), n3)


def write_group(out: Path, arm: str, res: dict) -> dict:
    d = out / arm
    d.mkdir(parents=True, exist_ok=True)
    cases = {}
    for cid, doc in res.items():
        raw = N.dump_bytes({'schema': P2.SCHEMA, 'case_id': cid, 'arm': arm, 'identity': 'UNCONFIRMED', 'rows': doc['rows']})
        (d / f'{cid}.rows.json').write_bytes(raw)
        (d / f'{cid}.log.json').write_bytes(N.dump_bytes(doc['log']))
        cases[cid] = {'sha256': hashlib.sha256(raw).hexdigest(), 'ticks': len(doc['rows'])}
    return cases


def frozen_hashes() -> dict:
    return {f: T.sha_file(ROOT / f) for f in FROZEN_SHA256}


def load_pinned(args):
    idx = json.loads(T.read_pinned(args.mac_index, T.MAC_INDEX_SHA, 'G0A_PIN_MISMATCH'))
    pack = T.PinnedPack(args.pack, T.PACK_MANIFEST_SHA)
    n_files = pack.verify_all()
    S = T.load_scorer()
    inp = T.load_inputs(pack, idx, args.gt_dir)
    gt_set = T.check_gt_set(inp)
    T.check_tick_coverage(inp)
    rebuilt = sorted(c for c, s in inp['gt_source_by_case'].items() if s == 'rebuilt')
    if rebuilt and not (args.allow_rebuilt_gt and args.f4_report):
        raise SystemExit(f'GT_REBUILT_NEEDS_DECISION_AND_F4_REPORT {rebuilt}')
    return idx, n_files, S, inp, gt_set, rebuilt


def stage_arms(args) -> int:
    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}
    if frozen_hashes() != FROZEN_SHA256:
        raise SystemExit('G3_FROZEN_FILE_HASH_DIFFERS')
    _, n_files, S, inp, _, _ = load_pinned(args)
    n_inp = N.load(N.Pack(args.pack))
    cache = N3.CacheSource(args.n5_run)
    gt_actors = {cid: E6.actors_by_tick(inp['gt'][cid]) for cid in inp['cases']}
    ticks = {cid: {r['tick']: r for r in n_inp['ticks'][cid]} for cid in n_inp['cases']}
    table = arm_table(cache)
    report = {'schema': SCHEMA, 'stage': 'arms', 'identity': 'UNCONFIRMED', 'paid_calls': 0, 'gt_used_only_by': 'N3E.OracleSource',
              'p2_parameters': P2.P2_PARAMS, 'n3_parameters': N3.N3_PARAMS, 'n5_cache_sha256': cache.sha256,
              'g0a_pack_files_verified': n_files, 'g3_frozen_files': frozen_hashes(), 'code_sha256': code, 'arms': {}}
    n3_rows = {}
    for arm, row in table.items():
        src = build_source(row, S, gt_actors, ticks, cache)
        res, again = run_group(row, n_inp, src), run_group(row, n_inp, src)
        entry = {'deterministic': N.dump_bytes(res) == N.dump_bytes(again), 'questions': N3.query_counts(res),
                 'carry': P2.carry_counts(res), **P2.format_gates(n_inp, res), 'line': row['line'], 'base': row['base'],
                 'p2': merged_p2(row['p2']), 'cases': write_group(args.out, arm, res)}
        if row['p2'] == P2.OFF and 'n3' not in row:           # G2: carry off = the frozen N3 program, bit for bit (rows, beliefs, answer logs)
            ref = N3.run_all(n_inp, src, row['spec'])
            same = all(N.dump_bytes(res[c]['rows']) == N.dump_bytes(ref[c]['rows']) and N.dump_bytes(res[c]['beliefs']) == N.dump_bytes(ref[c]['beliefs'])
                       and N.dump_bytes(res[c]['log']['queries']) == N.dump_bytes(ref[c]['log']['queries']) for c in res)
            entry['G2_equals_frozen_n3'] = same
        report['arms'][arm] = entry
        print(arm, entry['deterministic'], entry['questions']['questions_excluding_too_small'], entry['carry'], flush=True)
    report['passed'] = all(v['deterministic'] and not v['A2_A7_format_failures'] and not v['A10_causal_failures']
                           and not v['A14_carry_failures'] and v.get('G2_equals_frozen_n3', True) for v in report['arms'].values())
    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'arms_report.json').write_text(json.dumps(report, sort_keys=True, indent=1, allow_nan=False) + '\n')
    print(json.dumps({'passed': report['passed']}))
    return 0 if report['passed'] else 1


EVAL_ONLY_CODE = ('scripts/evaluation/tracker_p2_eval.py', 'scripts/evaluation/tracker_lost_decomp.py')
GATE_SECTIONS = ('G1_k0_equals_n3', 'G6_lr_one_equals_n1', 'G5_deterministic')


def sha_file_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def make_log_receipts(out: Path, arms_report: dict, cases) -> dict:
    """Receipt of every ``<arm>/<case>.log.json`` (SHA-256 and the number of carry applications) taken from the files the arms stage wrote.
    The carry counts must add up to the arms report's own ``carry`` totals (written before any score existed)."""
    rec = {'schema': SCHEMA, 'arms': {}}
    for arm, info in arms_report['arms'].items():
        per, pos, neg = {}, 0, 0
        for cid in sorted(cases):
            raw = (out / arm / f'{cid}.log.json').read_bytes()
            carry = json.loads(raw).get('carry', [])
            per[cid] = {'sha256': sha_file_bytes(raw), 'carry_applications': len(carry)}
            pos += sum(1 for r in carry if r[4] > 1.0)
            neg += sum(1 for r in carry if r[4] < 1.0)
        want = info['carry']
        if (pos, neg) != (want['positive'], want['negative']):
            raise SystemExit(f'LOG_CARRY_COUNTS_DIFFER_FROM_ARMS_REPORT {arm} {(pos, neg)} != {(want["positive"], want["negative"])}')
        rec['arms'][arm] = per
    return rec


def read_log(out: Path, receipts: dict, arm: str, cid: str) -> dict:
    """One log file, accepted only if its SHA-256 and carry count equal the receipt."""
    raw = (out / arm / f'{cid}.log.json').read_bytes()
    want = receipts['arms'][arm][cid]
    log = json.loads(raw)
    if sha_file_bytes(raw) != want['sha256'] or len(log.get('carry', [])) != want['carry_applications']:
        raise SystemExit(f'LOG_FILE_DIFFERS_FROM_RECEIPT {arm} {cid}')
    return log


GATE_SOURCES = ('null', 'mock', 'mock_zero_latency', 'n5_cache')
GATE_FORMAT_KEYS = ('A2_A7_format_failures', 'A10_causal_failures', 'A14_carry_failures')


def check_gates_receipt(doc: dict | None, inference_code: dict) -> list[str]:
    """The LOCAL gates receipt (``tracker_p2.py --entry gates``) must exist, carry every required field, pass every section for all four
    sources, and have been produced by the same inference-side code (``tracker_p2.py`` and the frozen N1 / N3 files it imports). A missing
    field fails: nothing is passed by default."""
    if not doc:
        return ['GATES_RECEIPT_MISSING']
    bad = []
    g = doc.get('gates') or {}
    if doc.get('passed') is not True or doc.get('gt_read') is not False or g.get('passed') is not True:
        bad.append('GATES_RECEIPT_NOT_PASSED')
    for sec in GATE_SECTIONS:
        v = g.get(sec) or {}
        if set(v) != set(GATE_SOURCES) or not all(x.get('passed') is True for x in v.values()):
            bad.append(f'GATES_RECEIPT_SECTION_FAILED_OR_INCOMPLETE {sec}')
    fc = g.get('format_causal') or {}
    if set(fc) != set(GATE_SOURCES) or any(k not in x or x[k] for x in fc.values() for k in GATE_FORMAT_KEYS):
        bad.append('GATES_RECEIPT_FORMAT_CAUSAL_FAILED_OR_INCOMPLETE')
    have = doc.get('code_sha256') or {}
    required = {f: h for f, h in inference_code.items() if f in P2.CODE_FILES}
    if set(required) != set(P2.CODE_FILES) or any(have.get(f) != h for f, h in required.items()):
        bad.append('GATES_RECEIPT_CODE_DIFFERS_OR_MISSING')
    if doc.get('pack_manifest_sha256') != N.PACK_MANIFEST_SHA:
        bad.append('GATES_RECEIPT_PACK_PIN_DIFFERS_OR_MISSING')
    return bad


def verify_all_logs(out: Path, receipts: dict, arms_report: dict, cases) -> dict:
    """Every log of every group (all arms, the two baselines too) against its receipt (SHA-256, carry count), the receipts against the
    groups of the arms report, and the positive / negative carry totals of the verified files against the arms report's own totals
    (written before any score existed). Returns the verified logs."""
    if set(receipts.get('arms', {})) != set(arms_report['arms']) or any(set(v) != set(cases) for v in receipts['arms'].values()):
        raise SystemExit('LOG_RECEIPTS_DO_NOT_COVER_ALL_GROUPS_AND_CASES')
    logs = {}
    for arm, info in arms_report['arms'].items():
        logs[arm] = {cid: read_log(out, receipts, arm, cid) for cid in sorted(cases)}
        carry = [r for log in logs[arm].values() for r in log.get('carry', [])]
        got = (sum(1 for r in carry if r[4] > 1.0), sum(1 for r in carry if r[4] < 1.0))
        if got != (info['carry']['positive'], info['carry']['negative']):
            raise SystemExit(f'LOG_CARRY_TOTALS_DIFFER_FROM_ARMS_REPORT {arm} {got}')
    return logs


def rel_path(path: Path | None) -> str | None:
    """A path as recorded in the report: from ``local/`` on, or the file name; never a home directory."""
    if path is None:
        return None
    s = str(path)
    return 'local/' + s.split('/local/', 1)[1] if '/local/' in s else Path(s).name


def ledger_rows(path: Path | None) -> int | None:
    """Rows of the ApiGuard ledger (read only; this program never imports ApiGuard). None when no ledger path is given."""
    if path is None or not Path(path).is_file():
        return None
    return sum(1 for ln in Path(path).read_text('utf-8').splitlines() if ln.strip())


def score_doc(args) -> dict:
    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}
    arms_report = json.loads((args.out / 'arms_report.json').read_bytes())
    # the rows come from the inference side and the frozen N3 files; the scoring files may change after the arms stage (their hashes are kept)
    inference_code = {p: h for p, h in code.items() if p not in EVAL_ONLY_CODE}
    if ({p: arms_report['code_sha256'].get(p) for p in inference_code} != inference_code or not arms_report['passed']
            or frozen_hashes() != FROZEN_SHA256):
        raise SystemExit('ARMS_NOT_PASSED_OR_CODE_DIFFERS')
    gates_doc = json.loads(args.gates.read_bytes()) if args.gates and args.gates.is_file() else None
    problems = check_gates_receipt(gates_doc, inference_code)
    if problems:
        raise SystemExit('GATES_RECEIPT_CHECK_FAILED ' + '; '.join(problems))
    receipts = json.loads(args.log_receipts.read_bytes()) if args.log_receipts and args.log_receipts.is_file() else None
    if receipts is None:
        raise SystemExit('LOG_RECEIPTS_MISSING')
    logs_by_arm = verify_all_logs(args.out, receipts, arms_report, sorted(arms_report['arms']['N3-oracle']['cases']))
    published_raw = args.n3_entry_b.read_bytes()
    if hashlib.sha256(published_raw).hexdigest() != N3_ENTRY_B_SHA256:
        raise SystemExit('N3_ENTRY_B_PIN_MISMATCH')
    published = json.loads(published_raw)
    graph = T.load_graph(T.B1_GRAPH, T.B1_GRAPH_SHA)
    _, n_files, S, inp, gt_set, rebuilt = load_pinned(args)
    rows, _ = T.replay_arm(S, inp, graph, None, None)
    if not all(H.b1_reproduced(rows[c], inp['b1'][c])['ok'] for c in sorted(inp['cases'])):
        raise SystemExit('G0B_B1_NOT_REPRODUCED')
    regime_of = T.regimes(inp)
    b1 = T.score_group(S, inp, inp['b1'], regime_of)
    got = {k: b1['totals'][k] for k in T.E8_B1}
    if got != T.E8_B1:
        raise SystemExit(f'G0C_B1_TOTALS_DIFFER {got} != {T.E8_B1}')
    g0d = None
    if rebuilt:
        report = json.loads(T.read_pinned(args.f4_report, T.F4_REPORT_SHA, 'G0D_F4_REPORT_PIN_MISMATCH'))
        compared, bad = T.f4_case_differences(b1['per_case'], report)
        if bad or compared != len(rebuilt):
            raise SystemExit(f'G0D_E3_CASES_DIFFER compared {compared} of {len(rebuilt)}: {bad}')
        g0d = {'f4_report_sha256': T.F4_REPORT_SHA, 'rebuilt_cases_identical': compared}
    b1_counts = E6.error_counts(S, inp, inp['b1'], b1['classes'])
    n_inp = N.load(N.Pack(args.pack))
    rows_by_arm = {'N1': {c: r['rows'] for c, r in N.run_all(n_inp).items()}}
    for arm in arms_report['arms']:
        rows_by_arm[arm] = {}
        for cid in sorted(inp['cases']):
            raw = (args.out / arm / f'{cid}.rows.json').read_bytes()
            if hashlib.sha256(raw).hexdigest() != arms_report['arms'][arm]['cases'][cid]['sha256']:
                raise SystemExit(f'ARMS_FILE_SHA_MISMATCH {arm} {cid}')
            rows_by_arm[arm][cid] = json.loads(raw)['rows']
    for arm, rbc in rows_by_arm.items():
        if any(len(rbc[c]) != len(inp['b1'][c]) for c in rbc):
            raise SystemExit(f'ARM_ROW_COUNT_DIFFERS {arm}')
    # G2b: the two N3 groups regenerated here equal the published N3 oracle counts, before anything about P2 is computed
    base_scored = {a: T.score_group(S, inp, rows_by_arm[a], regime_of) for a in ('N3-oracle', 'N3-oracle-full')}
    base_counts = {a: E6.error_counts(S, inp, rows_by_arm[a], base_scored[a]['classes']) for a in base_scored}
    bad = baseline_gate({a: published['oracle_reference'][{'N3-oracle': 'N3-oracle', 'N3-oracle-full': 'N3-oracle-full'}[a]]['per_case_ticks']
                         for a in base_scored}, {a: base_counts[a]['per_case'] for a in base_scored})
    if bad:
        raise SystemExit('G2B_BASELINE_NOT_REPRODUCED ' + '; '.join(bad[:5]))
    res = N1E.evaluate(S, inp, graph, rows_by_arm, b1, b1_counts, regime_of)
    for arm in res:
        if arm != 'N1':
            res[arm]['versus_n1'] = N3E.versus_n1(S, inp, res[arm]['per_case_ticks'], res['N1']['per_case_ticks'])
    # carry diagnostics need GT labels of the successor observations
    n_ticks = {cid: {r['tick']: r for r in n_inp['ticks'][cid]} for cid in n_inp['cases']}
    gt_actors = {cid: E6.actors_by_tick(inp['gt'][cid]) for cid in inp['cases']}
    classes = {a: T.score_group(S, inp, rows_by_arm[a], regime_of)['classes'] for a in rows_by_arm if a != 'N1'}
    has_ref = {cid: N3.A.reference_of(inp['b1'][cid]) is not None for cid in inp['cases']}
    bq = {a: between_questions_ticks(S, n_inp, gt_actors, rows_by_arm[a], classes[a], has_ref) for a in classes if a != 'CEIL-every-tick'}
    comparisons = {}
    for arm, info in arms_report['arms'].items():
        if info['base'] is None:
            continue
        logs = {cid: {'log': logs_by_arm[arm][cid]} for cid in inp['cases']}
        swap = swap_stats(S, logs, gt_actors, n_ticks)
        diff = difference(S, inp, res[arm]['per_case_ticks'], res[info['base']]['per_case_ticks'],
                          {'arm': bq[arm], 'base': bq[info['base']]} if arm in bq else None)      # unrounded; the report gets ``round_diff``
        reg = regressed_criteria(res[info['base']]['verdict'], res[arm]['verdict'])
        decided = info['line'] in ('full', 'delay')                # the ceiling and the sensitivity groups are described, not judged
        decided = decided and arm in bq
        comparisons[arm] = {'base': info['base'], 'line': info['line'], 'difference': round_diff(diff), 'swap': swap,
                            'flip_table': flip_table(classes[arm], classes[info['base']]),
                            'verdict': verdict_p2(diff, reg, (swap['positive_on_non_target'],
                                                              swap['positive_on_non_target'] + swap['positive_on_target']), info['line'])
                            if decided else None,
                            'h4_note': None if swap['swap_rate'] is not None else
                            'H4 cannot be estimated from the log of the written rows (no positive carry application); not a 0% rate'}
    meta = {'schema': SCHEMA, 'stage': 'score', 'identity': 'UNCONFIRMED', 'exploratory': True, 'paid_calls': 0,
            'gates': {'G0a_pack_files_verified': n_files, 'G0b_b1_reproduced_cases': len(inp['cases']), 'G0c_b1_totals': got,
                      'G0d_f4_per_case': g0d, 'G2b_n3_oracle_counts_equal_published': True,
                      'arms_report_passed_and_inference_side_code_equal': True,
                      'scoring_side_files_not_compared_with_arms_report': list(EVAL_ONLY_CODE)},
            'inputs': {'pack_manifest_sha256': T.PACK_MANIFEST_SHA, 'gt_source': gt_set, 'gt_source_by_case': inp['gt_source_by_case'],
                       'gt_pinned_to_e8_r1': gt_set == 'original', 'gt_list_sha256': inp['gt_list_sha256'],
                       'scorer_sha256': T.F4.SCORER_SHA, 'n5_cache_sha256': arms_report['n5_cache_sha256'],
                       'n3_entry_b_sha256': N3_ENTRY_B_SHA256, 'arms_report_sha256': hashlib.sha256((args.out / 'arms_report.json').read_bytes()).hexdigest()},
            'code_sha256': code, 'arms_run_eval_code_sha256': {p: arms_report['code_sha256'].get(p) for p in EVAL_ONLY_CODE},
            'receipts': {'gates_json_sha256': sha_file_bytes(args.gates.read_bytes()),
                         'log_receipts_sha256': sha_file_bytes(args.log_receipts.read_bytes())},
            'p2_parameters': P2.P2_PARAMS, 'criteria': CRITERIA,
            'questions': {a: v['questions'] for a, v in arms_report['arms'].items()},
            'carry': {a: v['carry'] for a, v in arms_report['arms'].items()},
            'between_questions_s': {a: T.seconds(sum(v.values())) for a, v in bq.items()}}
    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    b1_doc = {**{k: b1[k] for k in ('totals', 'per_case', 'per_family')}, 'ticks': b1_counts['total'],
              'seconds': {**E6.seconds_of(b1_counts['total']),
                          'wrong_plus_false_lock_s': T.seconds(b1_counts['total']['wrong'] + b1_counts['total']['false_lock'])}}
    return {**meta, 'b1': b1_doc, 'groups': res, 'comparisons': comparisons}


def stage_score(args) -> int:
    """Score twice (bit for bit equal) and note the ApiGuard ledger rows before and after (the shared ledger can grow from other
    sessions' calls; this program makes none and imports no ApiGuard)."""
    before = ledger_rows(args.ledger)
    first, second = score_doc(args), score_doc(args)
    if N.dump_bytes(first) != N.dump_bytes(second):
        raise SystemExit('SCORE_NOT_DETERMINISTIC')
    after = ledger_rows(args.ledger)
    doc = {**first, 'score_run_twice_identical': True, 'api_ledger_rows': {'before': before, 'after': after, 'unchanged': None if None in (before, after) else before == after,
                                                                         'path': rel_path(args.ledger)}}
    N1E.dump(args.out / 'entry_b.json', doc)
    print(json.dumps({'verdicts': {a: c['verdict'] and c['verdict']['verdict'] for a, c in doc['comparisons'].items()},
                      'ledger': doc['api_ledger_rows']}, sort_keys=True))
    return 0


def stage_receipts(args) -> int:
    arms_report = json.loads((args.out / 'arms_report.json').read_bytes())
    rec = make_log_receipts(args.out, arms_report, sorted(arms_report['arms']['N3-oracle']['cases']))
    (args.out / 'log_receipts.json').write_text(json.dumps(rec, sort_keys=True, indent=1) + '\n')
    print(json.dumps({'arms': len(rec['arms']), 'files': sum(len(v) for v in rec['arms'].values())}))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stage', choices=['arms', 'receipts', 'score'], required=True)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--allow-rebuilt-gt', action='store_true')
    ap.add_argument('--f4-report', type=Path)
    ap.add_argument('--n5-run', type=Path, required=True)
    ap.add_argument('--n3-entry-b', type=Path, help='docs/evaluation/tracker_n3_20261201/entry_b.json (score stage)')
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--gates', type=Path, help='LOCAL gates receipt written by tracker_p2.py --entry gates (score stage)')
    ap.add_argument('--log-receipts', type=Path, help='log_receipts.json written by --stage receipts (score stage)')
    ap.add_argument('--ledger', type=Path, help='ApiGuard usage.jsonl: rows are counted before and after scoring (read only)')
    a = ap.parse_args(argv)
    if a.stage == 'score' and a.log_receipts is None:
        a.log_receipts = a.out / 'log_receipts.json'
    return {'arms': stage_arms, 'receipts': stage_receipts, 'score': stage_score}[a.stage](a)


if __name__ == '__main__':
    raise SystemExit(main())
