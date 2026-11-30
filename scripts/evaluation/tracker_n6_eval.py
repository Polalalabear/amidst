"""#845 / D456, step 2 of 2: score N6 and N5. SCORING SIDE: reads Ground Truth (through ``tracker_stage0``) and the score file that
``tracker_n6_scores.py`` wrote without it. Nothing here fits or changes a parameter from Ground Truth. Definitions and criteria are
preregistered in ``docs/evaluation/TRACKER_N6_N5_20261130.md`` §7-§9 and are not tuned here. No model, render or paid call.
Identity stays UNCONFIRMED; output has no timestamps, so the same inputs give the same bytes.

  python scripts/evaluation/tracker_n6_eval.py --pack <e8-pack/pack> --mac-index <mac_index.json> --gt-dir <root> [--gt-dir <root>] \
    --allow-rebuilt-gt --f4-report <report.json> --frames-report <frames.json> --scores <scores.json> --out <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n6_appearance as A  # noqa: E402
import tracker_stage0 as T  # noqa: E402

from amidst.evaluation import e8_handoff as H  # noqa: E402

SCHEMA = 'amidst.tracker-n6.eval.v1'
CODE_FILES = ('scripts/evaluation/tracker_n6_eval.py', 'scripts/evaluation/tracker_n6_appearance.py') + T.CODE_FILES
METHODS = {'N6a': ('L_hue', 'L_bp', 'L_bd'), 'N6b': ('L_reid',), 'N6a+N6b': ('L_hue', 'L_bp', 'L_bd', 'L_reid')}
VERDICT_METHODS = tuple(METHODS)
ABLATIONS = {'hue_only': ('L_hue',), 'backpack_only': ('L_bp',), 'badge_only': ('L_bd',), 'frozen_red_ratio': ('red_ratio',),
             'raw_reid_cosine': ('cos',), 'raw_hue_similarity': ('hue_sim',)}
# arm -> (method, answer rule, options)
ARMS = {'B1+N6a': ('N6a', 'list', {}), 'B1+N6b': ('N6b', 'list', {}), 'B1+N6a+N6b': ('N6a+N6b', 'list', {}),
        'B1+N5': ('N6a+N6b', 'n5', {})}
SENSITIVITY = {'S1_no_not_visible|B1+N6a+N6b': ('N6a+N6b', 'list', {'allow_not_visible': False}),
               'S2_absent_zero|B1+N6a': ('N6a', 'list', {'absent_zero': True}),
               'S2_absent_zero|B1+N6a+N6b': ('N6a+N6b', 'list', {'absent_zero': True}),
               **{f'S3_ambiguous_only|{k}': (m, r, {'only_trigger': 'AMBIGUOUS'}) for k, (m, r, _) in ARMS.items()}}
AUC_MIN, WRONG_RATIO, FOLLOW_DROP = 0.80, Fraction(4, 5), Fraction(1, 50)
ECE_MAX, HIGH_MIN, LEVEL_MIN_N, POSITION_TOL = 0.10, 0.85, 20, 0.05
SHUFFLE_SEED = 456
ANSWERED = ('LOW', 'MEDIUM', 'HIGH')


# ------------------------------------------------------------------------------------------------ score lookup
class Scores:
    """det key -> log-LR of one method (or a raw field), from the inference-side score file."""

    def __init__(self, doc: dict):
        self.doc = doc
        self.field = {name: i for i, name in enumerate(doc['det_fields'])}

    def value(self, case_id: str, key: str, fields, *, absent_zero: bool = False) -> float:
        row = self.doc['cases'][case_id]['dets'][key]
        total = 0.0
        for name in fields:
            v = row[self.field[name]]
            if v is None:
                v = 0.0 if name.startswith('L_') else -math.inf
            if absent_zero and name in ('L_bp', 'L_bd') and v < 0:
                v = 0.0
            total += v
        return total

    def of(self, case_id: str, method: str, **kw):
        return lambda key: self.value(case_id, key, METHODS[method], **kw)

    def has_reference(self, case_id: str) -> bool:
        return self.doc['cases'][case_id]['reference'] is not None


# ------------------------------------------------------------------------------------------------ closed loop (§8)
class PolicyDecider(H.E8HandoffDecider):
    """The E8 hand-off decider (same triggers and application, zero latency, L2) answered by ``policy(request)``; keeps what it saw."""

    def __init__(self, policy, *, only_trigger: str | None = None, **kw):
        super().__init__(self._answer, level='L2', scene=None, scene_sha256=None, latency='ZERO_LATENCY', **kw)
        self.policy, self.only, self.seen, self._now = policy, only_trigger, [], None

    def trigger(self, tick, tracking):
        if self.only == 'AMBIGUOUS':                # as OracleDecider: a SWITCH event must not take the AMBIGUOUS tick
            kind = super().trigger(tick, {**tracking, 'events': []})
            return kind if kind == 'AMBIGUOUS' else None
        return super().trigger(tick, tracking)

    def _ask(self, kind, tick, t_s, tracker, tracking, out):
        self._now = (kind, tick, dict(tracking), out)
        super()._ask(kind, tick, t_s, tracker, tracking, out)

    def _answer(self, req):
        kind, tick, tracking, out = self._now
        self.seen.append({'tick': tick, 'trigger': kind, 'request': req, 'tracking': tracking, 'out': out})
        return self.policy(req), None, 0.0


def keep_policy(req):
    return {'answer': 'KEEP', 'option': None}


def run_arm(inp: dict, graph: dict, policy_of, only_trigger: str | None = None) -> tuple[dict, dict, dict]:
    """Closed loop over every case of ``inp``; ``policy_of(case_id) -> policy``. -> (rows, counts, asks seen per case)."""
    rows_by_case, seen = {}, {}
    info = {'asks': Counter(), 'answers': Counter(), 'applied': Counter()}
    for cid, meta in sorted(inp['cases'].items()):
        rows = inp['ticks'][cid]
        dec = PolicyDecider(policy_of(cid), only_trigger=only_trigger, case_id=cid, dataset_group=meta['dataset_group'],
                            camera_ids=meta['cameras'], cands_by_tick={r['tick']: r['cands'] for r in rows})
        with T.calibration(inp['cameras']):
            res = H.run_case(rows, meta['cameras'], T.NO_CATALOG_FILE, graph, inp['scene'][cid], dec)
        rows_by_case[cid], seen[cid] = res['rows'], dec.seen
        for e in res['log']:
            info['asks'][e['trigger']] += 1
            info['answers'][e['answer']] += 1
            info['applied'][e['applied']] += 1
    return rows_by_case, {k: dict(sorted(v.items())) for k, v in info.items()}, seen


def arm_policy(scores: Scores, spec: tuple):
    method, rule, opt = spec

    def of(cid):
        score_of = scores.of(cid, method, absent_zero=opt.get('absent_zero', False))
        has = scores.has_reference(cid)
        if rule == 'n5':
            return lambda req: A.answer_n5(req, score_of, has)
        return lambda req: A.answer_list(req, score_of, has, allow_not_visible=opt.get('allow_not_visible', True))
    return of


def actors_by_tick(gt_case: dict) -> dict:
    return {t['tick']: {a['id']: a for a in t['actors']} for t in gt_case['ticks']}


def error_counts(S, inp: dict, rows_by_case: dict, classes: dict) -> dict:
    """Tick counts behind the verdicts: correct / visible / wrong person, and the same-colour confusions (stage 0 §7.4 definition:
    same-camera wrong person on A or B; ``ab_all_wrong`` adds the wrong-camera ticks whose box is on A or B)."""
    total, per_case = Counter(), {}
    for cid in sorted(inp['cases']):
        gt = actors_by_tick(inp['gt'][cid])
        rows, cls = rows_by_case[cid], classes[cid]
        c = Counter({'correct': 0, 'visible': 0, 'wrong': 0, 'same_color': 0, 'ab_all_wrong': 0, 'false_lock': 0, 'lost': 0})
        for v in cls.values():
            c['correct'] += v == 'CORRECT'
            c['visible'] += v in S.VISIBLE_CLASSES
            c['wrong'] += v in ('WRONG_PERSON', 'WRONG_CAMERA')
            c['false_lock'] += v == 'FALSE_LOCK'
            c['lost'] += v == 'LOST'
        c['same_color'] = sum(r['category'].startswith('SAME_COLOR_') for r in T.wrong_person_ticks(S, rows, cls, gt))
        c['ab_all_wrong'] = c['same_color']
        for r in rows:
            if cls.get(r['tick']) == 'WRONG_CAMERA':
                tr = r['tracking']
                c['ab_all_wrong'] += T.actor_under(S, gt[r['tick']], tr['active_cam'], tr.get('box'), tr['est_xy']) in T.SAME_COLOR
        per_case[cid] = dict(c)
        total.update(c)
    return {'total': dict(total), 'per_case': per_case}


def closed_loop_verdict(arm: dict, b1: dict) -> dict:
    """§9.3 on exact tick counts: wrong <= 0.8 x B1 and same colour < B1 and follow rate >= B1 - 2 points."""
    if arm['visible'] != b1['visible'] or not b1['visible']:
        raise SystemExit('VISIBLE_TICKS_DIFFER')
    checks = {'wrong_person_reduced_20pct': Fraction(arm['wrong']) <= WRONG_RATIO * b1['wrong'] and b1['wrong'] > 0,
              'same_color_reduced': arm['same_color'] < b1['same_color'],
              'follow_rate_kept': Fraction(arm['correct'] - b1['correct'], b1['visible']) >= -FOLLOW_DROP}
    return {**checks, 'pass': all(checks.values())}


def method_verdict(single_pass: bool, closed_pass: bool) -> str:
    return {2: 'EFFECTIVE', 1: 'PARTIAL', 0: 'NOT_EFFECTIVE'}[int(single_pass) + int(closed_pass)]


def seconds_of(counts: dict) -> dict:
    return {f'{k}_s': T.seconds(counts[k]) for k in ('wrong', 'same_color', 'ab_all_wrong', 'false_lock', 'lost')}


def evaluate_arm(S, inp: dict, rows: dict, regime_of: dict, b1_scored: dict, b1_counts: dict) -> dict:
    scored = T.score_group(S, inp, rows, regime_of)
    counts = error_counts(S, inp, rows, scored['classes'])
    return {**{k: scored[k] for k in ('totals', 'per_case', 'per_family')}, **T.gain(S, inp, scored, b1_scored),
            'ticks': counts['total'], 'seconds': seconds_of(counts['total']),
            'per_case_ticks': counts['per_case'],
            'verdict': closed_loop_verdict(counts['total'], b1_counts)}


# ------------------------------------------------------------------------------------------------ single point (§9.1)
def auc(positive: list[float], negative: list[float]) -> float | None:
    """P(positive > negative) + 0.5 P(equal), by ranks."""
    if not positive or not negative:
        return None
    merged = sorted([(v, 1) for v in positive] + [(v, 0) for v in negative])
    rank_sum, i = 0.0, 0
    while i < len(merged):
        j = i
        while j < len(merged) and merged[j][0] == merged[i][0]:
            j += 1
        rank_sum += (i + j + 1) / 2 * sum(label for _, label in merged[i:j])
        i = j
    n = len(positive)
    return (rank_sum - n * (n + 1) / 2) / (n * len(negative))


def label_of(S, actors: dict, camera: str, box) -> str:
    """T / A / B / C under a detection box (GT-visible in that camera, primary hit, largest IoU), else NONE."""
    hits = []
    for aid, a in actors.items():
        body = (a.get('gt_boxes') or {}).get(camera)
        if not a.get('present') or camera not in (a.get('gt_visible') or []) or body is None:
            continue
        j = S.judge_box(box, body, T.SIZE)
        if j['primary']:
            hits.append((-j['iou'], not j['center_in'], aid))
    return min(hits)[2] if hits else 'NONE'


def labels_at(S, row: dict, actors: dict) -> dict:
    return {A.det_key(row['tick'], cam, i): label_of(S, actors, cam, d['bbox'])
            for cam, dets in row['dets'].items() for i, d in enumerate(dets)}


def ask_table(S, inp: dict, seen: dict) -> list[dict]:
    """One entry per ambiguity ask of the passive run: labels of every detection at that tick and what B1 showed."""
    out = []
    for cid in sorted(inp['cases']):
        rows = {r['tick']: r for r in inp['ticks'][cid]}
        gt = {t['tick']: t for t in inp['gt'][cid]['ticks']}
        for s in seen[cid]:
            actors = {a['id']: a for a in gt[s['tick']]['actors']}
            t = actors.get(T.TARGET)
            visible = bool(t and t.get('present') and t.get('gt_visible'))
            out.append({'case_id': cid, 'family': inp['cases'][cid]['family'], 'tick': s['tick'], 'trigger': s['trigger'],
                        'request': s['request'], 'labels': labels_at(S, rows[s['tick']], actors), 'visible': visible,
                        'correct': T.correct_options(S, s['request']['options'], actors),
                        'b1_display': T.display_state(S, gt[s['tick']], s['tick'], s['tracking'], s['out'])})
    return out


def pooled(asks: list[dict], scores: Scores, fields) -> dict:
    """case family -> [(score, label)] over every labelled detection at the asks (cases with a reference only)."""
    out = defaultdict(list)
    for a in asks:
        if scores.has_reference(a['case_id']):
            for key, label in sorted(a['labels'].items()):
                out[a['family']].append((scores.value(a['case_id'], key, fields), label))
    return dict(out)


def auc_of(values: list, negative: str) -> float | None:
    return auc([s for s, y in values if y == 'T'], [s for s, y in values if y == negative])


def single_point(S, asks: list[dict], scores: Scores, fields, *, bootstrap: bool = False) -> dict:
    by_family = pooled(asks, scores, fields)
    flat = [x for f in sorted(by_family) for x in by_family[f]]
    out = {'crops': dict(sorted(Counter(y for _, y in flat).items()))}
    for other in ('A', 'B', 'C'):
        value = auc_of(flat, other)
        out[f'auc_T_vs_{other}'] = None if value is None else round(value, 6)
        wins = n = 0
        for a in asks:
            if not scores.has_reference(a['case_id']):
                continue
            pos = [scores.value(a['case_id'], k, fields) for k, y in a['labels'].items() if y == 'T']
            neg = [scores.value(a['case_id'], k, fields) for k, y in a['labels'].items() if y == other]
            wins += sum((p > q) + 0.5 * (p == q) for p in pos for q in neg)
            n += len(pos) * len(neg)
        out[f'within_ask_T_vs_{other}'] = {'win_rate': None if not n else round(wins / n, 6), 'pairs': n}
    if bootstrap:
        for other in ('A', 'B'):
            ci = S.cluster_bootstrap({f: sorted(v) for f, v in by_family.items()},
                                     lambda groups, other=other: auc_of([x for g in groups for x in g], other))
            out[f'auc_T_vs_{other}_ci95_family_bootstrap'] = None if ci is None else [round(v, 4) for v in ci]
    n = hit = 0
    for a in asks:
        if not (a['visible'] and a['correct'] and scores.has_reference(a['case_id'])):
            continue
        options = a['request']['options']
        s = A.option_scores(options, a['tick'], lambda k, c=a['case_id']: scores.value(c, k, fields))
        best = max(range(len(options)), key=lambda i: (s[i], -i))
        n += 1
        hit += options[best]['key'] in a['correct']
    out['top1'] = {'asks': n, 'correct': hit, 'rate': None if not n else round(hit / n, 6)}
    return out


def top1_references(asks: list[dict], scores: Scores) -> dict:
    """On the same asks as top1: how often B1's own display was correct, and a uniform pick among the red options."""
    n = b1 = 0
    red_expect = 0.0
    for a in asks:
        if not (a['visible'] and a['correct'] and scores.has_reference(a['case_id'])):
            continue
        n += 1
        b1 += a['b1_display'] == 'CORRECT'
        red = [o['key'] for o in a['request']['options'] if 'red' in o.get('colors', [])]
        red_expect += len(set(red) & set(a['correct'])) / len(red) if red else 0.0
    return {'asks': n, 'b1_display_correct_rate': None if not n else round(b1 / n, 6),
            'random_red_option_expected_rate': None if not n else round(red_expect / n, 6)}


def single_point_report(S, asks: list[dict], scores: Scores) -> dict:
    subsets = {'all_triggers': asks, 'AMBIGUOUS_only': [a for a in asks if a['trigger'] == 'AMBIGUOUS']}
    out = {}
    for name, sub in subsets.items():
        out[name] = {'asks': len(sub), 'asks_by_trigger': dict(sorted(Counter(a['trigger'] for a in sub).items())),
                     'methods': {m: single_point(S, sub, scores, f, bootstrap=True) for m, f in METHODS.items()},
                     'ablations': {m: single_point(S, sub, scores, f) for m, f in ABLATIONS.items()},
                     'top1_references': top1_references(sub, scores)}
    return out


def single_point_pass(entry: dict) -> bool:
    return all(entry[f'auc_T_vs_{x}'] is not None and entry[f'auc_T_vs_{x}'] >= AUC_MIN for x in ('A', 'B'))


# ------------------------------------------------------------------------------------------------ N5 (§7)
def n5_trials(asks: list[dict], scores: Scores) -> tuple[list[dict], list[dict]]:
    """(pairs with exactly one target option, pairs with none), in an order shuffled by one seeded generator."""
    rng = random.Random(SHUFFLE_SEED)
    one, none = [], []
    for a in asks:
        if not scores.has_reference(a['case_id']):
            continue
        options = a['request']['options']
        s = A.option_scores(options, a['tick'], scores.of(a['case_id'], 'N6a+N6b'))
        is_t = [a['labels'][f"{a['tick']}|{o['camera_id']}|{o['detection_id']}"] == 'T' for o in options]
        for i in range(len(options)):
            for j in range(i + 1, len(options)):
                if is_t[i] and is_t[j]:
                    continue
                first, second = (i, j) if rng.random() < 0.5 else (j, i)
                res = A.pairwise(s[first], s[second])
                swap = A.pairwise(s[second], s[first])
                chosen = None if res['winner'] is None else (first, second)[res['winner']]
                swapped = None if swap['winner'] is None else (second, first)[swap['winner']]
                trial = {'level': res['level'], 'p_winner': res['p_winner'], 'winner': res['winner'],
                         'consistent': chosen == swapped and swap['level'] == res['level'], 'family': a['family'],
                         'correct': None if chosen is None else is_t[chosen]}
                (one if is_t[i] or is_t[j] else none).append(trial)
    return one, none


def n5_report(one: list[dict], none: list[dict]) -> dict:
    levels = {}
    for level in A.LEVELS:
        sub = [t for t in one if t['level'] == level]
        answered = level in ANSWERED
        levels[level] = {'n': len(sub),
                         'accuracy': round(sum(t['correct'] for t in sub) / len(sub), 6) if answered and sub else None,
                         'mean_p_winner': round(sum(t['p_winner'] for t in sub) / len(sub), 6) if sub else None}
    answered = [t for t in one if t['level'] in ANSWERED]
    ece = None
    if answered:
        ece = 0.0
        for level in ANSWERED:
            sub = [t for t in answered if t['level'] == level]
            if sub:
                ece += abs(sum(t['correct'] for t in sub) - sum(t['p_winner'] for t in sub)) / len(answered)
    first = sum(t['winner'] == 0 for t in answered) / len(answered) if answered else None
    consistent = sum(t['consistent'] for t in one + none) / len(one + none) if one or none else None
    neither = [t for t in none if t['level'] in ANSWERED]
    return {'trials_one_target': len(one), 'levels': levels,
            'cannot_tell_share': round(levels['CANNOT_TELL']['n'] / len(one), 6) if one else None,
            'answered': len(answered),
            'accuracy_answered': round(sum(t['correct'] for t in answered) / len(answered), 6) if answered else None,
            'ece': None if ece is None else round(ece, 6), 'first_chosen_share': None if first is None else round(first, 6),
            'swap_consistency': None if consistent is None else round(consistent, 6),
            'neither_target': {'trials': len(none), 'answered': len(neither),
                               'high_share': round(sum(t['level'] == 'HIGH' for t in none) / len(none), 6) if none else None},
            'verdicts': n5_verdicts(levels, ece, first, consistent)}


def n5_verdicts(levels: dict, ece: float | None, first: float | None, consistent: float | None) -> dict:
    enough = {k: levels[k]['n'] >= LEVEL_MIN_N for k in ANSWERED}
    checks = {'ece_ok': None if ece is None else ece <= ECE_MAX,
              'high_accuracy_ok': levels['HIGH']['accuracy'] >= HIGH_MIN if enough['HIGH'] else None,
              'monotone_ok': (levels['LOW']['accuracy'] <= levels['MEDIUM']['accuracy'] <= levels['HIGH']['accuracy']
                              if all(enough.values()) else None)}
    values = list(checks.values())
    confidence = 'UNUSABLE' if False in values else 'UNDETERMINED' if None in values else 'USABLE'
    position = None if first is None else abs(first - 0.5) <= POSITION_TOL + 1e-12 and consistent == 1.0
    return {**checks, 'confidence': confidence, 'position_pipeline_check': position}


# ------------------------------------------------------------------------------------------------ descriptive
def pair_purity(S, inp: dict, scores: Scores) -> dict:
    """How often the self-supervised calibration pairs are what their type claims (evaluation side; nothing is fed back)."""
    out = defaultdict(Counter)
    for cid in sorted(inp['cases']):
        rows = {r['tick']: r for r in inp['ticks'][cid]}
        actors = actors_by_tick(inp['gt'][cid])
        pairs = scores.doc['cases'][cid]['pairs']
        ticks = {int(k.split('|')[0]) for _, a, b in pairs for k in (a, b)}
        labels = {k: v for t in ticks for k, v in labels_at(S, rows[t], actors[t]).items()}
        for kind, a, b in pairs:
            x, y = labels[a], labels[b]
            out[kind]['pairs'] += 1
            if 'NONE' not in (x, y):
                out[kind]['both_labelled'] += 1
                out[kind]['same_actor'] += x == y
    return {k: dict(sorted(v.items())) for k, v in sorted(out.items())}


def reference_labels(S, inp: dict, scores: Scores) -> dict:
    out = {}
    for cid in sorted(inp['cases']):
        ref = scores.doc['cases'][cid]['reference']
        if ref is None:
            out[cid] = None
            continue
        out[cid] = label_of(S, actors_by_tick(inp['gt'][cid])[ref['tick']], ref['camera_id'], ref['box'])
    return out


def subset(inp: dict, accepted: list[str]) -> dict:
    keep = set(accepted)
    return {**inp, 'cases': {c: m for c, m in inp['cases'].items() if c in keep},
            'dps': [d for d in inp['dps'] if d['case_id'] in keep]}


def analyze(S, inp: dict, graph: dict, scores: Scores) -> dict:
    regime_of = T.regimes(inp)
    b1 = T.score_group(S, inp, inp['b1'], regime_of)
    b1_counts = error_counts(S, inp, inp['b1'], b1['classes'])
    passive_rows, _, seen = run_arm(inp, graph, lambda cid: keep_policy)
    gate = {cid: H.b1_reproduced(passive_rows[cid], inp['b1'][cid]) for cid in sorted(inp['cases'])}
    failed = [c for c, r in gate.items() if not r['ok']]
    if failed:
        raise SystemExit(f'G_PASSIVE_B1_NOT_REPRODUCED {failed}')
    asks = ask_table(S, inp, seen)
    single = single_point_report(S, asks, scores)
    one, none = n5_trials(asks, scores)
    n5 = {'all_triggers': n5_report(one, none),
          'AMBIGUOUS_only': n5_report(*n5_trials([a for a in asks if a['trigger'] == 'AMBIGUOUS'], scores))}
    arms = {}
    for name, spec in {**ARMS, **SENSITIVITY}.items():
        rows, info, _ = run_arm(inp, graph, arm_policy(scores, spec), spec[2].get('only_trigger'))
        arms[name] = {**evaluate_arm(S, inp, rows, regime_of, b1, b1_counts['total']), **info}
    oracle_rows, oracle_info = T.replay_arm(S, inp, graph, 'perfect', None)
    arms['ORACLE_PERFECT'] = {**evaluate_arm(S, inp, oracle_rows, regime_of, b1, b1_counts['total']), **oracle_info}
    verdicts = {}
    for method in VERDICT_METHODS:
        sp = single_point_pass(single['all_triggers']['methods'][method])
        cl = arms[f'B1+{method}']['verdict']['pass']
        verdicts[method] = {'single_point_pass': sp, 'closed_loop_pass': cl, 'verdict': method_verdict(sp, cl)}
    verdicts['N5'] = {'closed_loop_pass': arms['B1+N5']['verdict']['pass'], **n5['all_triggers']['verdicts']}
    return {'gate_passive_cases': len(gate), 'single_point': single, 'n5': n5,
            'b1': {**{k: b1[k] for k in ('totals', 'per_case', 'per_family')}, 'ticks': b1_counts['total'],
                   'seconds': seconds_of(b1_counts['total']), 'per_case_ticks': b1_counts['per_case']},
            'arms': {k: v for k, v in arms.items() if k not in SENSITIVITY},
            'sensitivity': {k: v for k, v in arms.items() if k in SENSITIVITY}, 'verdicts': verdicts,
            'calibration_pair_purity': pair_purity(S, inp, scores), 'reference_labels': reference_labels(S, inp, scores)}


def dump(path: Path, doc) -> None:
    path.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False, ensure_ascii=False) + '\n')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--allow-rebuilt-gt', action='store_true')
    ap.add_argument('--f4-report', type=Path)
    ap.add_argument('--frames-report', type=Path, required=True)
    ap.add_argument('--scores', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}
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
    all_b1 = T.score_group(S, inp, inp['b1'], T.regimes(inp))
    got = {k: all_b1['totals'][k] for k in T.E8_B1}
    if got != T.E8_B1:
        raise SystemExit(f'G0C_B1_TOTALS_DIFFER {got} != {T.E8_B1}')
    g0d = None
    if rebuilt:
        report = json.loads(T.read_pinned(a.f4_report, T.F4_REPORT_SHA, 'G0D_F4_REPORT_PIN_MISMATCH'))
        compared, bad = T.f4_case_differences(all_b1['per_case'], report)
        if bad or compared != len(rebuilt):
            raise SystemExit(f'G0D_E3_CASES_DIFFER compared {compared} of {len(rebuilt)}: {bad}')
        g0d = {'f4_report_sha256': T.F4_REPORT_SHA, 'rebuilt_cases_identical': compared}
    frames_raw = a.frames_report.read_bytes()
    frames = json.loads(frames_raw)
    scores_raw = a.scores.read_bytes()
    doc = json.loads(scores_raw)
    if doc['inputs']['frames_report_sha256'] != hashlib.sha256(frames_raw).hexdigest() or doc['gt_read'] \
            or sorted(doc['cases']) != sorted(frames['accepted']) or len(frames['accepted']) < 24:
        raise SystemExit('SCORES_DO_NOT_MATCH_FRAMES_REPORT')
    inp_sub = subset(inp, frames['accepted'])
    res = analyze(S, inp_sub, graph, Scores(doc))
    meta = {'schema': SCHEMA, 'identity': 'UNCONFIRMED', 'exploratory': True, 'evaluation_only': True,
            'cases': sorted(inp_sub['cases']), 'excluded_cases': frames['excluded'],
            'frames_source_by_case': {c: frames['cases'][c]['frames_source'] for c in sorted(inp_sub['cases'])},
            'gates': {'G0a_pack_files_verified': n_files, 'G0b_b1_reproduced_cases': len(gate_b), 'G0c_b1_totals': got,
                      'G0d_f4_per_case': g0d, 'G_passive_cases': res['gate_passive_cases']},
            'inputs': {'pack_manifest_sha256': T.PACK_MANIFEST_SHA, 'mac_index_sha256': T.MAC_INDEX_SHA, 'gt_source': gt_set,
                       'gt_pinned_to_e8_r1': gt_set == 'original', 'gt_list_sha256': inp['gt_list_sha256'],
                       'scorer_sha256': T.F4.SCORER_SHA, 'b1_graph_sha256': T.B1_GRAPH_SHA,
                       'frames_report_sha256': hashlib.sha256(frames_raw).hexdigest(),
                       'scores_file_sha256': hashlib.sha256(scores_raw).hexdigest(), 'weights': doc['inputs']['weights']},
            'code_sha256': code}
    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    a.out.mkdir(parents=True, exist_ok=True)
    dump(a.out / 'single_point.json', {**meta, 'single_point': res['single_point'], 'reference_labels': res['reference_labels'],
                                       'calibration_pair_purity': res['calibration_pair_purity']})
    dump(a.out / 'n5.json', {**meta, 'n5': res['n5'], 'verdicts': res['verdicts']['N5']})
    dump(a.out / 'closed_loop.json', {**meta, 'b1': res['b1'], 'arms': res['arms'], 'sensitivity': res['sensitivity'],
                                      'verdicts': res['verdicts']})
    print(json.dumps({'verdicts': res['verdicts'],
                      'b1': res['b1']['totals'], 'arms': {k: v['totals'] for k, v in res['arms'].items()}}, indent=1, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
