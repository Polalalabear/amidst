"""#887 / #845: score P1 + P3 against Ground Truth. SCORING SIDE.

Preregistration: ``docs/evaluation/TRACKER_P1P3_20261201.md`` (D486). Two stages, so that no effect number is computed before every gate
has passed:

  ``--stage gates``  G3 frozen hashes, G0a-G0d, G7 ledger, the baselines (N3-oracle, N3-oracle-full) reproduced with both flags off
                     (G1: byte-equal to ``tracker_n3.run_all``; G2: tick counts equal to the published ``entry_b.json``), every other
                     arm run twice (G5) with the format / causality gates (A2-A7, A10, A14, A15). Writes the per-arm rows and logs and
                     ``gates.json``. Scores only the two baselines (their published numbers are the gate).
  ``--stage score``  refuses to run unless ``gates.json`` passed under the same code hashes; then scores every arm: C1-C5 against Baseline,
                     the paired differences to the baseline with 16-family bootstrap intervals, H1-H5, E1-E5, the verdicts, the flip
                     tables and the diagnostics.

The oracle answers need GT labels (``tracker_n3_eval.OracleSource``), so the oracle arms are produced here by running the inference
side ``tracker_p1p3.P1P3Tracker``. E3 GT is the rebuilt set (``gt_pinned_to_e8_r1: false``). Exploratory: same 28 segments, no
multiple-comparison correction. Identity UNCONFIRMED. 0 paid calls.

  PYTHONPATH=src python scripts/evaluation/tracker_p1p3_eval.py --stage gates --pack <pack> --mac-index <mac_index.json> \
    --gt-dir <e3 rebuilt> --gt-dir <e6 root> --allow-rebuilt-gt --f4-report <report.json> --n5-run <run> --ledger <usage.jsonl> \
    --a12-report <a12.json> --arms-dir <dir> --out <gates.json>
  PYTHONPATH=src python scripts/evaluation/tracker_p1p3_eval.py --stage score ... --arms-dir <dir> --gates <gates.json> --out <dir>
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

import tracker_lost_decomp as D  # noqa: E402
import tracker_n1 as N  # noqa: E402
import tracker_n1_eval as N1E  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_eval as N3E  # noqa: E402
import tracker_n6_eval as E6  # noqa: E402
import tracker_p1p3 as P  # noqa: E402
import tracker_stage0 as T  # noqa: E402

from amidst.evaluation import e8_handoff as H  # noqa: E402

SCHEMA = 'amidst.tracker-p1p3.eval.v1'
CODE_FILES = (('scripts/evaluation/tracker_p1p3_eval.py', 'scripts/evaluation/tracker_n3_eval.py', 'scripts/evaluation/tracker_n1_eval.py',
               'scripts/evaluation/tracker_lost_decomp.py') + P.CODE_FILES + T.CODE_FILES)
DOC = 'docs/evaluation/TRACKER_P1P3_20261201.md'
ENTRY_B_N3 = 'report/tracker/data/n3/entry_b.json'            # moved unchanged by #891 (SHA-256 as frozen in §9)
A12_SOURCES = ('null', 'mock', 'mock_measured_latency', 'mock_zero_latency', 'n5_cache')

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
# §9: criteria constants (a test compares this dict with the document's JSON block)
CONSTS = {
    'min_effect_fraction': 0.14, 'min_effect_floor_pt': 0.5, 'R_P1_pt': 4.238532, 'R_P3_pt': 0.495413, 'R_P13_pt': 4.733945,
    'theta_P1_pt': 0.593394, 'theta_P3_pt': 0.5, 'theta_P13_pt': 0.662752, 'ceiling_below_floor': ['P3'],
    'decomp_summary_sha256': '143694f3e02f4cf526e27a55183f2864cb73800a8884d119dbd767b5a518b9c5', 'pt_seconds': 10.9, 'trade_ratio': 2,
    'upper_bound_fraction_of_gain': 0.5, 'mechanism_fraction': 0.5, 'wrong_merge_rate_max': 0.1, 'ext_error_rate_max': 0.1,
    'bootstrap_seed': 660, 'bootstrap_n': 2000,
}
BUCKETS = {'P1': {'SPLIT_SAME_CAM'}, 'P3': {'SPLIT_CROSS'}, 'P13': {'SPLIT_SAME_CAM', 'SPLIT_CROSS'}}
CKEY = ('C1_wrong_person_le_0.8_b1', 'C2_same_colour_lt_b1', 'C3_follow_rate_ge_b1_minus_2pt', 'C4_false_lock_le_b1',
        'C5_wrong_plus_false_lock_le_b1')


# ------------------------------------------------------------------------------------------------ arms
def arm_plans() -> dict:
    """Every arm of §3. ``line`` A = masked by the N5 cache + measured latency, B = full + zero latency; ``base`` = its baseline."""
    ora = N3E.ORACLE
    plans = {a: {'kind': 'BASE', 'line': 'A' if o['mask'] else 'B', 'mask': o['mask'], 'spec': dict(o['spec']), 'pspec': {}}
             for a, o in ora.items()}
    for kind in ('P1', 'P3', 'P13'):
        for name, o in ora.items():
            suffix = name[len('N3'):]                                    # '-oracle' / '-oracle-full'
            plans[f'{kind}{suffix}'] = {'kind': kind, 'line': 'A' if o['mask'] else 'B', 'base': name, 'mask': o['mask'],
                                        'spec': dict(o['spec']), 'pspec': P.pspec_of(kind)}
    for s in P.SENSITIVITY:
        plans[f'{s}-oracle-full'] = {'kind': s, 'line': 'B', 'base': 'N3-oracle-full', 'mask': False, 'spec': dict(ora['N3-oracle-full']['spec']),
                                     'pspec': P.pspec_of(s), 'descriptive': True}
    plans['N1+P1'] = {'kind': 'N1+P1', 'line': None, 'null': True, 'spec': {}, 'pspec': {'p1': True}, 'descriptive': True}
    return plans


def judged(plan: dict) -> bool:
    return plan['kind'] in ('P1', 'P3', 'P13')


def source_for(plan: dict, S, gt_actors: dict, ticks: dict, cache):
    if plan.get('null'):
        return N3.NullSource()
    return N3E.OracleSource(S, gt_actors, ticks, cache if plan['mask'] else None)


# ------------------------------------------------------------------------------------------------ pinned constants and gates
def require_pinned(consts: dict) -> None:
    """§4.4: R and theta must be frozen numbers before any scoring."""
    missing = sorted(k for k, v in consts.items() if (k.startswith('R_') or k.startswith('theta_')) and v is None)
    if missing:
        raise SystemExit(f'THRESHOLDS_NOT_PINNED {missing}')


def theta_of(r_pt: float, fraction: float, floor: float) -> tuple[float, bool]:
    """§4.4: theta = max(floor, fraction * R); R < floor means EFFECTIVE is not available (CEILING_BELOW_FLOOR)."""
    return max(floor, round(fraction * r_pt, 6)), r_pt < floor


def frozen_hash_gate(root: Path, table: dict) -> dict:
    """G3: files whose SHA-256 differs from the recorded value (or are missing)."""
    bad = {}
    for rel, want in sorted(table.items()):
        p = Path(root) / rel
        got = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
        if got != want:
            bad[rel] = {'got': got, 'want': want}
    return bad


def baseline_gate(now: dict, ref: dict) -> list[str]:
    """G2: per-case tick counts of a reproduced baseline against the published ones."""
    bad = [f'CASE_SET_DIFFERS {sorted(set(now) ^ set(ref))}'] if set(now) != set(ref) else []
    for cid in sorted(set(now) & set(ref)):
        if now[cid] != ref[cid]:
            bad.append(f'TICKS_DIFFER {cid}')
    return bad


def ledger_rows(path: Path | None) -> int | None:
    """Rows of the ApiGuard ledger; ``None`` when it is missing (G7 then fails: an absent ledger proves nothing)."""
    p = Path(path) if path else None
    return len([x for x in p.read_text('utf-8').splitlines() if x.strip()]) if p and p.is_file() else None


def ledger_gate(before: int | None, after: int | None) -> list[str]:
    """G7: no paid call. Missing ledger or a changed row count fails."""
    if before is None or after is None:
        return ['LEDGER_MISSING']
    return [] if before == after else [f'LEDGER_ROWS_CHANGED {before} -> {after}']


def b1_totals_gate(got: dict, want: dict) -> list[str]:
    """G0c: the reproduced Baseline totals against the frozen E8 r1 values."""
    return [] if got == want else [f'G0C_B1_TOTALS_DIFFER {got} != {want}']


def a12_binding_gate(report: dict, *, code: dict, pack_sha: str, n5_sha: str, n_cases: int) -> list[str]:
    """The A12 report must belong to this code, pack and N5 cache and cover every source on all cases (a bare passed flag is refused)."""
    bad = []
    if report.get('schema') != P.SCHEMA:
        bad.append('A12_SCHEMA')
    if report.get('entry') != 'A12':
        bad.append('A12_ENTRY')
    if report.get('gt_read') is not False:
        bad.append('A12_GT_READ')
    if report.get('code_sha256') != code:
        bad.append('A12_CODE_SHA')
    if report.get('pack_manifest_sha256') != pack_sha:
        bad.append('A12_PACK_SHA')
    if report.get('n5_cache_sha256') != n5_sha:
        bad.append('A12_N5_CACHE_SHA')
    srcs = report.get('a12') if isinstance(report.get('a12'), dict) else {}
    if sorted(srcs) != sorted(A12_SOURCES):
        bad.append(f'A12_SOURCES {sorted(srcs)}')
    for name in A12_SOURCES:
        v = srcs.get(name) or {}
        if not (v.get('passed') is True and v.get('cases') == n_cases and v.get('p1_acting') is True
                and not (v.get('G1_flags_off_equals_n3_differing') or v.get('G1b_p3_lr1_equals_n1_differing')
                         or v.get('G1c_impossible_threshold_equals_n3_differing') or v.get('G1d_p13_lr1_equals_p1_lr1_differing'))):
            bad.append(f'A12_SOURCE_NOT_PASSED {name}')
    if report.get('passed') is not True:
        bad.append('A12_NOT_PASSED')
    return bad


def scoring_binding(root: Path, *, gt_list_sha: str, scorer_sha: str, n5_sha: str) -> dict:
    """Everything the scoring side depends on besides ``CODE_FILES``: the frozen files (``label_of`` lives in ``tracker_n6_eval.py``),
    the approved GT list, the pinned scorer and the N5 cache. Written into gates.json and compared again by the score stage."""
    return {'frozen_sha256': {rel: hashlib.sha256((Path(root) / rel).read_bytes()).hexdigest() if (Path(root) / rel).is_file() else None
                              for rel in sorted(FROZEN)},
            'gt_list_sha256': gt_list_sha, 'scorer_sha256': scorer_sha, 'n5_cache_sha256': n5_sha}


def score_binding_gate(gates_doc: dict, now: dict) -> list[str]:
    """Score entry: every item of the binding written by the gates stage must be unchanged (and the binding must exist)."""
    was = gates_doc.get('scoring_binding')
    if not isinstance(was, dict):
        return ['SCORING_BINDING_MISSING']
    bad = [f'BINDING_FROZEN_DIFFERS {rel}' for rel in sorted(set(now['frozen_sha256']) | set(was.get('frozen_sha256', {})))
           if now['frozen_sha256'].get(rel) != was.get('frozen_sha256', {}).get(rel)]
    bad += [f'BINDING_DIFFERS {k}' for k in ('gt_list_sha256', 'scorer_sha256', 'n5_cache_sha256') if now[k] != was.get(k)]
    return bad


# ------------------------------------------------------------------------------------------------ paired statistics (§4.2)
def paired(S, inp: dict, arm_cases: dict, base_cases: dict) -> dict:
    """Tick differences (arm - base), summed over the 28 cases, with 16-family cluster bootstrap 95 % intervals (seed 660, 2000)."""
    clusters = {}
    for cid, meta in inp['cases'].items():
        a, b = arm_cases[cid], base_cases[cid]
        if a['visible'] != b['visible']:
            raise SystemExit(f'VISIBLE_TICKS_DIFFER {cid}')
        clusters.setdefault(meta['family'], []).append((a['correct'] - b['correct'], a['visible'], a['wrong'] - b['wrong'],
                                                        a['false_lock'] - b['false_lock']))
    cl = {k: sorted(v) for k, v in clusters.items()}
    allv = [x for v in cl.values() for x in v]

    def rate(vs):
        den = sum(x[1] for v in vs for x in v)
        return sum(x[0] for v in vs for x in v) / den if den else None

    def total(idx):
        return lambda vs: sum(sum(x[i] for i in idx) for v in vs for x in v)
    num, den = sum(x[0] for x in allv), sum(x[1] for x in allv)
    ci = lambda stat: S.cluster_bootstrap(cl, stat, CONSTS['bootstrap_n'], CONSTS['bootstrap_seed'])   # noqa: E731
    return {'follow_num': num, 'follow_den': den, 'follow_ci': ci(rate),
            'd_correct': num, 'd_wrong': sum(x[2] for x in allv), 'd_false_lock': sum(x[3] for x in allv),
            'd_errors': sum(x[2] + x[3] for x in allv),
            'wrong_ci': ci(total((2,))), 'false_lock_ci': ci(total((3,))), 'errors_ci': ci(total((2, 3)))}


def closure(verdicts: dict) -> str:
    """§4.3 (decision rule, handed to the coordinator, not automatic). ``verdicts``: arm name -> verdict of the six judged arms.
    A group is adoptable alone only if its oracle-full verdict is EFFECTIVE and its masked line is not HARMFUL."""
    v = lambda g, line: verdicts.get(f'{g}{line}')                                  # noqa: E731
    if v('P13', '-oracle-full') == 'EFFECTIVE' and v('P13', '-oracle') != 'HARMFUL':
        return 'WORTH_A_NEW_PREREGISTRATION_WITH_REAL_ANSWERS'
    if v('P13', '-oracle-full') == 'HARMFUL' or v('P13', '-oracle') == 'HARMFUL':
        alone = [g for g in ('P1', 'P3') if v(g, '-oracle-full') == 'EFFECTIVE' and v(g, '-oracle') != 'HARMFUL']
        if alone:
            return 'ADOPT_ALONE:' + '+'.join(alone)
    if any(x == 'HARMFUL' for x in verdicts.values()) or v('P13', '-oracle-full') == 'NO_GAIN':
        return 'CLOSE_INVALID_OR_HARMFUL'
    if v('P13', '-oracle-full') == 'SAME_DIRECTION':
        return 'REPORT_GAP_COORDINATOR_DECIDES'
    return 'UNDECIDED'


def rate_fraction(num: int, den: int) -> Fraction | None:
    return Fraction(num, den) if den else None


def judge(d: dict, *, line: str, theta_pt: float, effective_available: bool, base_pass: dict, arm_pass: dict, h4: dict | None,
          h5: dict | None, recovered_ticks: int, consts: dict = CONSTS) -> dict:
    """§4.2: HARMFUL (H1-H5), EFFECTIVE (E1-E5, line B only and only when a ceiling above the floor exists), SAME_DIRECTION, NO_GAIN.
    ``d`` is ``paired``'s dict. All comparisons that can be exact are exact (ticks, fractions)."""
    ci, wci, fci, eci = d['follow_ci'], d['wrong_ci'], d['false_lock_ci'], d['errors_ci']
    h = {'H1_errors_ci_lower_gt_0': eci is not None and eci[0] > 0,
         'H2_wrong_or_false_lock_ci_lower_gt_0': bool((wci is not None and wci[0] > 0) or (fci is not None and fci[0] > 0)),
         'H3_a_baseline_criterion_lost': any(base_pass[c] and not arm_pass[c] for c in CKEY)}
    max_rate = Fraction(str(consts['ext_error_rate_max']))
    max_merge = Fraction(str(consts['wrong_merge_rate_max']))
    r4 = rate_fraction(h4['wrong_positive'], h4['positive']) if h4 else None
    h['H4_extension_error_rate_gt_max'] = r4 is not None and r4 > max_rate
    r5 = rate_fraction(h5['wrong'], h5['decisions']) if h5 else None
    r5t = rate_fraction(h5['target_wrong'], h5['target_decisions']) if h5 else None
    h['H5_wrong_merge_rate_gt_max'] = bool((r5 is not None and r5 > max_merge) or (r5t is not None and r5t > max_merge))
    follow = Fraction(d['follow_num'], d['follow_den']) if d['follow_den'] else None
    dc, de = d['d_correct'], d['d_errors']
    e = {'E1_follow_gain_point_gt_0_and_ci_lower_gt_0': follow is not None and follow > 0 and ci is not None and ci[0] > 0,
         'E2_follow_gain_ge_theta': follow is not None and follow * 100 >= Fraction(str(theta_pt)),
         'E3_trade_ratio': dc > 0 and dc >= consts['trade_ratio'] * max(de, 0),
         'E4_errors_ci_upper_le_half_of_gain': dc > 0 and eci is not None and Fraction(str(consts['upper_bound_fraction_of_gain'])) * dc >= eci[1],
         'E5_gain_comes_from_the_target_bucket': dc > 0 and recovered_ticks >= Fraction(str(consts['mechanism_fraction'])) * dc}
    harmful = any(h.values())
    can_effective = line == 'B' and effective_available
    if harmful:
        verdict = 'HARMFUL'
    elif can_effective and all(e.values()):
        verdict = 'EFFECTIVE'
    elif follow is not None and follow > 0:
        verdict = 'SAME_DIRECTION'
    else:
        verdict = 'NO_GAIN'
    return {'verdict': verdict, 'harmful': h, 'effective': e, 'effective_available': can_effective, 'theta_pt': theta_pt,
            'ext_error_rate': None if r4 is None else float(r4), 'wrong_merge_rate': None if r5 is None else float(r5),
            'wrong_merge_rate_target': None if r5t is None else float(r5t)}


# ------------------------------------------------------------------------------------------------ H4 / H5 (§6.3), flips, buckets
def wrong_merge_stats(decisions: list[dict]) -> dict:
    """``decisions``: ``{'kept': label, 'dropped': label}`` per P1 decision. A wrong merge = the two boxes have different labels."""
    n = len(decisions)
    wrong = [x for x in decisions if x['kept'] != x['dropped']]
    tgt = [x for x in decisions if 'T' in (x['kept'], x['dropped'])]
    return {'decisions': n, 'wrong': len(wrong), 'target_decisions': len(tgt),
            'target_wrong': sum(1 for x in tgt if x['kept'] != x['dropped']),
            'actor_vs_actor_wrong': sum(1 for x in wrong if 'NONE' not in (x['kept'], x['dropped'])),
            'with_none': sum(1 for x in wrong if 'NONE' in (x['kept'], x['dropped'])),
            'label_pairs': dict(sorted(Counter('|'.join(sorted((x['kept'], x['dropped']))) for x in wrong).items())),
            'target_box_dropped': sum(1 for x in decisions if x['dropped'] == 'T' and x['kept'] != 'T')}


def ext_error_stats(events: list[dict]) -> dict:
    """``events``: ``{'lr_ext': float, 'on_target': bool}`` per P3 extension. A positive extension on a non-target observation is an
    error; a negative extension on the target observation is counted for the description."""
    pos = [x for x in events if x['lr_ext'] > 1]
    return {'extensions': len(events), 'positive': len(pos), 'wrong_positive': sum(1 for x in pos if not x['on_target']),
            'negative': sum(1 for x in events if x['lr_ext'] < 1),
            'negative_on_target': sum(1 for x in events if x['lr_ext'] < 1 and x['on_target'])}


def flip_table(base_cls: dict, arm_cls: dict) -> dict:
    """Class of the baseline x class of the arm, only ticks that changed."""
    c = Counter()
    for cid in base_cls:
        for tick, b in base_cls[cid].items():
            a = arm_cls[cid].get(tick)
            if a != b:
                c[f'{b}->{a}'] += 1
    return dict(sorted(c.items()))


def recovered_ticks(base_cls: dict, arm_cls: dict, bucket_of: dict, searching: set, buckets: set) -> int:
    """E5: ticks LOST in the baseline, in one of ``buckets`` (by the baseline's own observations), CORRECT in the arm."""
    n = 0
    for cid in base_cls:
        for tick, b in base_cls[cid].items():
            if b == 'LOST' and arm_cls[cid].get(tick) == 'CORRECT' and bucket_of.get((cid, tick)) in buckets and (cid, tick) not in searching:
                n += 1
    return n


def question_status(logs: dict) -> dict:
    """§4.5: question statuses of an arm (answer coverage; the masked line's NOT_CACHED changes when P1 changes the observations)."""
    st = Counter(q['status'] for l in logs.values() for q in l['queries'])
    asked = sum(v for k, v in st.items() if k != 'TOO_SMALL')
    return {'status': dict(sorted(st.items())), 'questions_excluding_too_small': asked,
            'cache_hit_rate': round((asked - st.get('NOT_CACHED', 0)) / asked, 4) if asked else None}


def label_boxes(S, gt_actors: dict, ticks: dict, cid: str, tick: int, members: list[str]) -> list[str]:
    out = []
    for m in members:
        cam, did = m.split(':')
        box = ticks[cid][tick]['dets'][cam][int(did[1:]) - 1]['bbox']
        out.append(E6.label_of(S, gt_actors[cid].get(tick, {}), cam, box))
    return out


def p1_decisions(S, gt_actors: dict, ticks: dict, logs: dict) -> list[dict]:
    out = []
    for cid, log in sorted(logs.items()):
        for tick, cam, _col, kept, dropped, _frac in log.get('p1', []):
            kl, dl = (label_boxes(S, gt_actors, ticks, cid, tick, [f'{cam}:{x}'])[0] for x in (kept, dropped))
            out.append({'kept': kl, 'dropped': dl})
    return out


def p3_events(S, gt_actors: dict, ticks: dict, logs: dict) -> list[dict]:
    out = []
    for cid, log in sorted(logs.items()):
        for key, (_lr, ext) in sorted(log.get('p3', {}).items()):
            t_e, _j, k = key.split('|')
            out.append({'lr_ext': ext, 'on_target': 'T' in label_boxes(S, gt_actors, ticks, cid, int(t_e), k.split('+'))})
    return out


# ------------------------------------------------------------------------------------------------ stage 0 gates (same as N3 eval)
def open_stage0(a) -> dict:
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
    if not all(H.b1_reproduced(rows[c], inp['b1'][c])['ok'] for c in sorted(inp['cases'])):
        raise SystemExit('G0B_B1_NOT_REPRODUCED')
    regime_of = T.regimes(inp)
    b1 = T.score_group(S, inp, inp['b1'], regime_of)
    got = {k: b1['totals'][k] for k in T.E8_B1}
    if b1_totals_gate(got, T.E8_B1):
        raise SystemExit(b1_totals_gate(got, T.E8_B1)[0])
    g0d = None
    if rebuilt:
        report = json.loads(T.read_pinned(a.f4_report, T.F4_REPORT_SHA, 'G0D_F4_REPORT_PIN_MISMATCH'))
        compared, bad = T.f4_case_differences(b1['per_case'], report)
        if bad or compared != len(rebuilt):
            raise SystemExit(f'G0D_E3_CASES_DIFFER compared {compared} of {len(rebuilt)}: {bad}')
        g0d = {'f4_report_sha256': T.F4_REPORT_SHA, 'rebuilt_cases_identical': compared}
    n_inp = N.load(N.Pack(a.pack))
    gt_actors = {cid: E6.actors_by_tick(inp['gt'][cid]) for cid in inp['cases']}
    ticks = {cid: {r['tick']: r for r in n_inp['ticks'][cid]} for cid in n_inp['cases']}
    b1_counts = E6.error_counts(S, inp, inp['b1'], b1['classes'])
    return {'S': S, 'inp': inp, 'graph': graph, 'n_inp': n_inp, 'gt_actors': gt_actors, 'ticks': ticks, 'b1': b1, 'b1_counts': b1_counts,
            'regime_of': regime_of, 'gt_set': gt_set,
            'gates': {'G0a_pack_files_verified': n_files, 'G0b_b1_reproduced_cases': len(inp['cases']), 'G0c_b1_totals': got,
                      'G0d_f4_per_case': g0d}}


def dump_arm(out_dir: Path, arm: str, res: dict) -> dict:
    (out_dir / arm).mkdir(parents=True, exist_ok=True)
    cases = {}
    for cid, doc in sorted(res.items()):
        raw = N.dump_bytes({'schema': P.SCHEMA, 'case_id': cid, 'arm': arm, 'identity': 'UNCONFIRMED', 'rows': doc['rows']})
        lraw = N.dump_bytes(doc['log'])
        (out_dir / arm / f'{cid}.rows.json').write_bytes(raw)
        (out_dir / arm / f'{cid}.log.json').write_bytes(lraw)
        cases[cid] = {'sha256': N3.sha_bytes(raw), 'log_sha256': N3.sha_bytes(lraw), 'ticks': len(doc['rows'])}
    return cases


def gates_passed(arms: dict, a15: list, ledger_before: int | None, ledger_after: int | None) -> bool:
    """Every per-arm gate (G5 determinism, A2-A7, A10, A14, G1, G2), A15 and G7."""
    return (not a15 and not ledger_gate(ledger_before, ledger_after) and all(
        v['deterministic'] and not v['A2_A7_format_failures'] and not v['A10_causal_failures'] and not v['A14_failures']
        and not v.get('G1_differs_from_n3') and not v.get('G2_differs_from_published') for v in arms.values()))


def stage_gates(a) -> int:
    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}
    require_pinned(CONSTS)
    ledger_before = ledger_rows(a.ledger)
    frozen_bad = frozen_hash_gate(ROOT, FROZEN)
    if frozen_bad:
        raise SystemExit(f'G3_FROZEN_HASH_MISMATCH {frozen_bad}')
    ctx = open_stage0(a)
    S, inp, n_inp, gt_actors, ticks = ctx['S'], ctx['inp'], ctx['n_inp'], ctx['gt_actors'], ctx['ticks']
    cache = N3.CacheSource(a.n5_run)
    a12_bad = a12_binding_gate(json.loads(Path(a.a12_report).read_bytes()), code={f: T.sha_file(ROOT / f) for f in P.CODE_FILES},
                               pack_sha=T.PACK_MANIFEST_SHA, n5_sha=cache.sha256, n_cases=len(inp['cases']))
    if a12_bad:
        raise SystemExit(f'A12_REPORT_NOT_BOUND {a12_bad}')
    regime_of = ctx['regime_of']
    ref = json.loads(Path(ROOT / ENTRY_B_N3).read_bytes())['oracle_reference']
    plans = arm_plans()
    gates = {**ctx['gates'], 'G3_frozen_hashes_checked': len(FROZEN), 'a12_report_sha256': hashlib.sha256(Path(a.a12_report).read_bytes()).hexdigest()}
    arms = {}
    a.arms_dir.mkdir(parents=True, exist_ok=True)
    for arm, plan in plans.items():
        source = source_for(plan, S, gt_actors, ticks, cache)
        res = P.run_all(n_inp, source, plan['spec'], plan['pspec'])
        again = P.run_all(n_inp, source_for(plan, S, gt_actors, ticks, cache), plan['spec'], plan['pspec'])
        entry = {'deterministic': N.dump_bytes(res) == N.dump_bytes(again), **P.format_gates(n_inp, res)}
        if plan['kind'] == 'BASE':                                                # G1: both flags off = N3, byte for byte
            n3 = N3.run_all(n_inp, source_for(plan, S, gt_actors, ticks, cache), plan['spec'])
            entry['G1_differs_from_n3'] = P.same_outputs(n3, res, logs=True)
            scored = T.score_group(S, inp, {c: res[c]['rows'] for c in sorted(res)}, regime_of)
            counts = E6.error_counts(S, inp, {c: res[c]['rows'] for c in sorted(res)}, scored['classes'])
            entry['G2_differs_from_published'] = baseline_gate(counts['per_case'], ref[arm]['per_case_ticks'])
        entry['cases'] = dump_arm(a.arms_dir, arm, res)
        arms[arm] = entry
    a15 = P.check_a15(n_inp)
    ledger_after = ledger_rows(a.ledger)
    gates.update({'A15_failures': a15, 'G7_ledger_rows_before': ledger_before, 'G7_ledger_rows_after': ledger_after})
    passed = gates_passed(arms, a15, ledger_before, ledger_after)
    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    doc = {'schema': SCHEMA, 'stage': 'gates', 'identity': 'UNCONFIRMED', 'passed': passed, 'gates': gates, 'arms': arms,
           'code_sha256': code, 'n5_cache_sha256': cache.sha256, 'gt_source_by_case': ctx['inp']['gt_source_by_case'],
           'scoring_binding': scoring_binding(ROOT, gt_list_sha=inp['gt_list_sha256'], scorer_sha=T.F4.SCORER_SHA, n5_sha=cache.sha256),
           'gt_pinned_to_e8_r1': ctx['gt_set'] == 'original', 'constants': CONSTS, 'p1p3_parameters': P.P1P3_PARAMS}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, sort_keys=True, indent=1, allow_nan=False) + '\n')
    print(json.dumps({'passed': passed, 'G7': [ledger_before, ledger_after], 'A15_failures': len(a15),
                      'arms': {k: {'deterministic': v['deterministic'], 'G1': v.get('G1_differs_from_n3'), 'G2': v.get('G2_differs_from_published'),
                                   'A10': len(v['A10_causal_failures']), 'A14': len(v['A14_failures']),
                                   'A2_A7': len(v['A2_A7_format_failures'])} for k, v in arms.items()}}, indent=1, sort_keys=True))
    return 0 if passed else 1


# ------------------------------------------------------------------------------------------------ stage score
def load_arm(arms_dir: Path, gates: dict, arm: str, cases: dict) -> tuple[dict, dict]:
    rows, logs = {}, {}
    for cid in sorted(cases):
        raw = (arms_dir / arm / f'{cid}.rows.json').read_bytes()
        lraw = (arms_dir / arm / f'{cid}.log.json').read_bytes()
        want = gates['arms'][arm]['cases'][cid]
        if N3.sha_bytes(raw) != want['sha256'] or N3.sha_bytes(lraw) != want['log_sha256']:
            raise SystemExit(f'ARMS_FILE_SHA_MISMATCH {arm} {cid}')
        rows[cid], logs[cid] = json.loads(raw)['rows'], json.loads(lraw)
    return rows, logs


def stage_score(a) -> int:
    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}
    require_pinned(CONSTS)
    gates = json.loads(Path(a.gates).read_bytes())
    if not gates.get('passed') or gates['code_sha256'] != code:
        raise SystemExit('GATES_NOT_PASSED_OR_CODE_DIFFERS')
    ctx = open_stage0(a)
    S, inp, n_inp, gt_actors, ticks = ctx['S'], ctx['inp'], ctx['n_inp'], ctx['gt_actors'], ctx['ticks']
    frozen_bad = frozen_hash_gate(ROOT, FROZEN)
    binding_bad = score_binding_gate(gates, scoring_binding(ROOT, gt_list_sha=inp['gt_list_sha256'], scorer_sha=T.F4.SCORER_SHA,
                                                            n5_sha=N3.CacheSource(a.n5_run).sha256))
    if frozen_bad or binding_bad:
        raise SystemExit(f'SCORING_BINDING_MISMATCH {frozen_bad} {binding_bad}')
    b1, b1_counts, regime_of = ctx['b1'], ctx['b1_counts'], ctx['regime_of']
    plans = arm_plans()
    n1 = N.run_all(n_inp)
    rows_by_arm = {'N1': {c: n1[c]['rows'] for c in sorted(n1)}}
    logs_by_arm = {}
    for arm in plans:
        rows_by_arm[arm], logs_by_arm[arm] = load_arm(a.arms_dir, gates, arm, inp['cases'])
    for arm, rbc in rows_by_arm.items():
        if any(len(rbc[c]) != len(inp['b1'][c]) for c in rbc):
            raise SystemExit(f'ARM_ROW_COUNT_DIFFERS {arm}')
    res, classes = {}, {}
    for arm, rows in rows_by_arm.items():
        scored = T.score_group(S, inp, rows, regime_of)
        classes[arm] = scored['classes']
        counts = E6.error_counts(S, inp, rows, scored['classes'])
        res[arm] = {**{k: scored[k] for k in ('totals', 'per_case', 'per_family')}, **T.gain(S, inp, scored, b1), 'ticks': counts['total'],
                    'seconds': {**E6.seconds_of(counts['total']),
                                'wrong_plus_false_lock_s': T.seconds(counts['total']['wrong'] + counts['total']['false_lock'])},
                    'per_case_ticks': counts['per_case'], 'verdict_vs_b1': N1E.verdict(counts['total'], b1_counts['total'])}
        if arm != 'N1':
            res[arm]['versus_n1'] = N3E.versus_n1(S, inp, counts['per_case'], res['N1']['per_case_ticks'])
    # buckets of the baseline's own observations (D: tracker_lost_decomp, #885) and the SEARCHING ticks of each baseline
    bucket_of = {}
    for cid in sorted(inp['cases']):
        for r in n_inp['ticks'][cid]:
            act = gt_actors[cid].get(r['tick'], {})
            tdets = D.target_dets(S, r, act)
            obs_t = [o for o in N.merge_observations(r['cands'], N.PARAMS) if any(D.member_key(m) in tdets for m in o['members'])]
            kind = D.split_kind(obs_t, tdets)
            if kind in ('SPLIT_SAME_CAM', 'SPLIT_CROSS'):
                bucket_of[(cid, r['tick'])] = kind
    searching = {b: {(cid, r['tick']) for cid in inp['cases'] for r in rows_by_arm[b][cid] if r['tracking']['state'] == 'SEARCHING'}
                 for b in ('N3-oracle', 'N3-oracle-full')}
    out_arms = {}
    for arm, plan in plans.items():
        doc = {k: v for k, v in res[arm].items()}
        doc['plan'] = {k: plan[k] for k in ('kind', 'line') if k in plan}
        if plan['kind'] == 'BASE':
            out_arms[arm] = doc
            continue
        logs = logs_by_arm[arm]
        h5 = wrong_merge_stats(p1_decisions(S, gt_actors, ticks, logs)) if plan['pspec'].get('p1') else None
        h4 = ext_error_stats(p3_events(S, gt_actors, ticks, logs)) if plan['pspec'].get('p3') else None
        doc['p1_wrong_merge'], doc['p3_extension_errors'] = h5, h4
        doc['questions'] = question_status(logs)
        doc['diagnostics'] = {'p1_decisions': sum(len(l.get('p1', [])) for l in logs.values()),
                              'p1_observations_changed': sum(n for l in logs.values() for _, n in l.get('p1_obs_changed', [])),
                              'p3_extensions': sum(len(l.get('p3', {})) for l in logs.values()),
                              'p3_outcomes': dict(sorted(Counter(v for l in logs.values() for v in l.get('p3_outcome', {}).values()).items()))}
        if plan['line'] is not None:
            base = plan['base']
            d = paired(S, inp, res[arm]['per_case_ticks'], res[base]['per_case_ticks'])
            base_pass = {c: res[base]['verdict_vs_b1'][c] for c in CKEY}
            arm_pass = {c: res[arm]['verdict_vs_b1'][c] for c in CKEY}
            kind = plan['kind'] if judged(plan) else {'P1-gate': 'P1', 'P3-w1': 'P3', 'P3-pos': 'P3'}[plan['kind']]
            theta = CONSTS[f'theta_{kind}_pt']
            avail = kind not in CONSTS['ceiling_below_floor']
            rec = recovered_ticks(classes[base], classes[arm], bucket_of, searching[base], BUCKETS[kind])
            doc['paired_vs_baseline'] = {**d, 'baseline': base}
            doc['judgement'] = judge(d, line=plan['line'], theta_pt=theta, effective_available=avail, base_pass=base_pass,
                                     arm_pass=arm_pass, h4=h4, h5=h5, recovered_ticks=rec)
            doc['recovered_from_target_bucket_ticks'] = rec
            doc['flip_table_vs_baseline'] = flip_table(classes[base], classes[arm])
            doc['judged_as_main'] = judged(plan)
        out_arms[arm] = doc
    meta = {'schema': SCHEMA, 'stage': 'score', 'identity': 'UNCONFIRMED', 'exploratory': True, 'evaluation_only': True,
            'gates': {**gates['gates'], 'arms_gates_passed_same_code': True},
            'inputs': {'pack_manifest_sha256': T.PACK_MANIFEST_SHA, 'mac_index_sha256': T.MAC_INDEX_SHA, 'gt_source': ctx['gt_set'],
                       'gt_source_by_case': inp['gt_source_by_case'], 'gt_pinned_to_e8_r1': ctx['gt_set'] == 'original',
                       'gt_list_sha256': inp['gt_list_sha256'], 'scorer_sha256': T.F4.SCORER_SHA,
                       'gates_sha256': hashlib.sha256(Path(a.gates).read_bytes()).hexdigest()},
            'code_sha256': code, 'constants': CONSTS, 'p1p3_parameters': P.P1P3_PARAMS, 'n1_parameters': N.PARAMS,
            'n3_parameters': N3.N3_PARAMS}
    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    a.out.mkdir(parents=True, exist_ok=True)
    b1_doc = {**{k: b1[k] for k in ('totals', 'per_case', 'per_family')}, 'ticks': b1_counts['total'],
              'seconds': {**E6.seconds_of(b1_counts['total']),
                          'wrong_plus_false_lock_s': T.seconds(b1_counts['total']['wrong'] + b1_counts['total']['false_lock'])}}
    meta['closure_4_3'] = closure({arm: d['judgement']['verdict'] for arm, d in out_arms.items() if d.get('judged_as_main')})
    N1E.dump(a.out / 'results.json', {**meta, 'b1': b1_doc, 'n1': res['N1'], 'arms': out_arms})
    print(json.dumps({arm: {'follow': d['totals']['follow_rate'], 'verdict': d.get('judgement', {}).get('verdict')}
                      for arm, d in out_arms.items()}, indent=1, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stage', choices=['gates', 'score'], required=True)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--allow-rebuilt-gt', action='store_true')
    ap.add_argument('--f4-report', type=Path)
    ap.add_argument('--n5-run', type=Path, required=True)
    ap.add_argument('--ledger', type=Path, help='ApiGuard usage.jsonl: its row count must not change (G7)')
    ap.add_argument('--a12-report', type=Path, help='gates stage: the passed tracker_p1p3.py --entry A12 report')
    ap.add_argument('--arms-dir', type=Path, required=True)
    ap.add_argument('--gates', type=Path, help='score stage: gates.json of the same code')
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    return stage_gates(a) if a.stage == 'gates' else stage_score(a)


if __name__ == '__main__':
    raise SystemExit(main())
