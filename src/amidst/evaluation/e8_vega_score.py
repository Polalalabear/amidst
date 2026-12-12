"""E8 Vega visual patrol, Mac-side scoring (#811). SCORING SIDE: the only E8 Vega code that reads Ground Truth.

Inputs are the Colab run (Vega b-log rows and records), the frozen Baseline b-logs and the GT a-logs. The pinned ``e3_scoring`` module
(``e3_f4_score.load_scorer``) classifies every tick; this module only selects ticks, pools cases and applies the decision
document's expansion gate. Groups:

- ``VEGA_1HZ``  Vega 1 Hz quality replay (zero-latency sampling), ticks 5, 10, ... (one sample = 1 s)
- ``B1_1HZ``    frozen Baseline at the same ticks (the paired reference of the expansion gate)
- ``VEGA_PERIOD`` Vega at the measured candidate period, held display, every 5 Hz tick
- ``B1_5HZ``    frozen Baseline at 5 Hz (Demo reference)
"""
from __future__ import annotations

from typing import Any

GROUPS = ('VEGA_1HZ', 'B1_1HZ', 'VEGA_PERIOD', 'B1_5HZ')
TICK_US_5HZ = 200_000
TICK_US_1HZ = 1_000_000
STRIDE = 5
FAIL = ('ABSTAIN', 'INVALID_ID', 'ERROR', 'EXPIRED')
CATEGORIES = ('CORRECT', 'WRONG_BOX', 'MISSED_BOX', 'VISIBLE_NO_QUALIFYING_BOX_SELECTED', 'VISIBLE_NO_QUALIFYING_BOX_NOT_VISIBLE',
              'CORRECT_NONE', 'BLIND_FALSE_LOCK', 'MODEL_FAILURE')
CATEGORY_ZH = {'CORRECT': '選對', 'WRONG_BOX': '有框選錯', 'MISSED_BOX': '可見但漏框',
               'VISIBLE_NO_QUALIFYING_BOX_SELECTED': '可見無合格框（選了框）',
               'VISIBLE_NO_QUALIFYING_BOX_NOT_VISIBLE': '可見無合格框（回 NOT_VISIBLE）', 'CORRECT_NONE': '正確無目標',
               'BLIND_FALSE_LOCK': '盲區誤鎖', 'MODEL_FAILURE': '模型失敗'}
POOL_KEYS = ('wrong_camera_s', 'wrong_person_only_s', 'wrong_person_s', 'lost_s', 'false_lock_s', 'mislocalized_s', 'visible_s')


def at_1hz(rows: list[dict], stride: int = STRIDE) -> list[dict]:
    """Rows of the 1 Hz decision ticks (tick 5, 10, ...), renumbered tick // stride so that one sample counts as 1 s."""
    return [{**r, 'tick': r['tick'] // stride} for r in rows if r['tick'] > 0 and r['tick'] % stride == 0]


def actor(a_tick: dict | None, target: str) -> dict | None:
    if a_tick is None:
        return None
    return next((x for x in a_tick.get('actors') or [] if x['id'] == target), None)


def visible_of(gt: dict | None) -> frozenset:
    return frozenset(gt.get('gt_visible') or []) if gt and gt.get('present') else frozenset()


def qualifying(S, cands: list[dict], gt: dict | None, size: tuple) -> list[str]:
    """Candidate IDs whose box hits the target under the scorer's primary rule in a camera where it is visible (any one counts)."""
    vis = visible_of(gt)
    out = []
    for c in cands:
        body = ((gt or {}).get('gt_boxes') or {}).get(c['camera_id']) if c['camera_id'] in vis else None
        if body is not None and S.judge_box(c['box'], body, size)['primary']:
            out.append(c['id'])
    return out


def categorize(status: str, choice: str | None, qual: list[str], visible: bool) -> str:
    if status in FAIL:
        return 'MODEL_FAILURE'
    if visible:
        if qual:
            if status == 'OK':
                return 'CORRECT' if choice in qual else 'WRONG_BOX'
            return 'MISSED_BOX'
        return 'VISIBLE_NO_QUALIFYING_BOX_SELECTED' if status == 'OK' else 'VISIBLE_NO_QUALIFYING_BOX_NOT_VISIBLE'
    return 'CORRECT_NONE' if status == 'NOT_VISIBLE' else 'BLIND_FALSE_LOCK'


def point_rows(S, records: list[dict], a_by_tick: dict, target: str, size: tuple) -> list[dict]:
    """One row per Vega decision (scoring side). For ABSTAIN the would-be choice is judged too (open-loop diagnostic only)."""
    out = []
    for r in records:
        gt = actor(a_by_tick.get(r['tick']), target)
        vis = visible_of(gt)
        qual = qualifying(S, r['request']['candidates'], gt, size)
        row = {'request_id': r['request_id'], 'tick': r['tick'], 't_s': r['source_t_s'], 'status': r['status'], 'choice': r['choice'],
               'n_candidates': r['n_candidates'], 'visible_cameras': sorted(vis), 'qualifying_ids': qual,
               'category': categorize(r['status'], r['choice'], qual, bool(vis))}
        row['abstain_choice_hit'] = None
        if r['status'] == 'ABSTAIN':
            row['abstain_choice_hit'] = r['choice'] in qual if r['choice'] not in (None, 'NOT_VISIBLE') else (r['choice'] == 'NOT_VISIBLE' and not vis)
        out.append(row)
    return out


def count_categories(points: list[dict]) -> dict:
    out = {c: 0 for c in CATEGORIES}
    for p in points:
        out[p['category']] += 1
    return out


def pool(metrics: list[dict]) -> dict:
    """Pool per-case ``e3_scoring.metrics`` (primary): seconds summed, follow rate = CORRECT / visible ticks over all cases."""
    ms = [m for m in metrics if m.get('available')]
    counts: dict[str, int] = {}
    for m in ms:
        for k, v in m['counts'].items():
            counts[k] = counts.get(k, 0) + v
    nv = sum(m['visible_ticks'] for m in ms)
    out = {k: round(sum(m[k] for m in ms), 3) for k in POOL_KEYS}
    out.update({'cases': len(ms), 'visible_ticks': nv, 'follow_rate': round(counts.get('CORRECT', 0) / nv, 4) if nv else None,
                'counts': counts})
    return out


def expansion_decision(vega: dict, b1: dict, latency: dict | None) -> dict:
    """Decision doc: vs the same-time Baseline, fewer wrong-camera seconds, follow rate not lower, lost seconds not higher, and warm
    end-to-end p95 <= 1 s; all four -> run the 28 cases."""
    p95 = ((latency or {}).get('segments') or {}).get('end_to_end_s', {}).get('p95')
    checks = {
        'wrong_camera_fewer': vega['wrong_camera_s'] < b1['wrong_camera_s'],
        'follow_rate_not_lower': (vega['follow_rate'] or 0) >= (b1['follow_rate'] or 0),
        'lost_not_more': vega['lost_s'] <= b1['lost_s'],
        'latency_p95_le_1s': (p95 is not None and p95 <= 1.0) if latency else 'MISSING',
    }
    expand = all(v is True for v in checks.values())
    return {'checks': checks, 'end_to_end_p95_s': p95, 'expand_to_28': expand,
            'vega': {k: vega[k] for k in ('wrong_camera_s', 'follow_rate', 'lost_s')},
            'b1': {k: b1[k] for k in ('wrong_camera_s', 'follow_rate', 'lost_s')}}


# decision doc, deviation record r2: pre-declared stop rule, judged on the Mac (the r2 notebook always runs to the end)
STOP_RULE_THRESHOLDS = {'first_option_rate': 0.90, 'probe_new_first_rate': 0.80, 'abstain_rate': 0.90}


def stop_rule(summaries: list[dict], thresholds: dict | None = None) -> dict:
    """Pool ``e8_vega.order_probe_summary`` results (one per case) over the quality rounds with 2+ candidates and apply the stop
    rule: first-option rate >= 0.90, reversed-probe new-first rate >= 0.80, or abstain rate >= 0.90 -> STOP (no r3).
    A rate with an empty denominator is None and cannot trigger. Verdict: STOP if any rule fires; CONTINUE if none fires and
    every rate is known; NOT_DETERMINED otherwise (e.g. a run without the order probe, such as r1, that triggers nothing)."""
    thr = dict(STOP_RULE_THRESHOLDS if thresholds is None else thresholds)
    n = sum(s['rounds_2plus'] for s in summaries)
    probes = sum(s['probes'] for s in summaries)
    counts = {'rounds_2plus': n, 'chose_first_option': sum(s['chose_first_option'] for s in summaries), 'probes': probes,
              'probe_chose_new_first_option': sum(s['probe_chose_new_first_option'] for s in summaries),
              'probe_same_choice': sum(s['probe_same_choice'] for s in summaries),
              'abstain': sum((s.get('statuses') or {}).get('ABSTAIN', 0) for s in summaries)}
    rates = {'first_option_rate': counts['chose_first_option'] / n if n else None,
             'probe_new_first_rate': counts['probe_chose_new_first_option'] / probes if probes else None,
             'abstain_rate': counts['abstain'] / n if n else None}
    fired = [k for k, t in thr.items() if rates[k] is not None and rates[k] >= t]
    verdict = 'STOP' if fired else ('CONTINUE' if all(v is not None for v in rates.values()) else 'NOT_DETERMINED')
    return {'verdict': verdict, 'triggered': fired, 'rates': rates, 'thresholds': thr, 'counts': counts}


def timeline(S, a_by_tick: dict, target: str, vega_rows: list[dict], b1_rows: list[dict], points: list[dict], size: tuple,
             *, stride: int = STRIDE) -> list[dict]:
    """Per decision tick: GT-visible cameras, Vega's answer and class, Baseline's camera and class (E3-C2 timeline)."""
    a_list = [a for a in a_by_tick.values()]
    vt = {t.t_us: t for t in S.ticks_from_live(a_list, vega_rows, target, tick_us=TICK_US_5HZ, size=size)}
    bt = {t.t_us: t for t in S.ticks_from_live(a_list, b1_rows, target, tick_us=TICK_US_5HZ, size=size)}
    pt = {p['tick']: p for p in points}
    vr = {r['tick']: r for r in vega_rows}
    br = {r['tick']: r for r in b1_rows}
    out = []
    for tick in sorted(t for t in vr if t % stride == 0 and t > 0):
        tu = tick * TICK_US_5HZ
        p = pt.get(tick, {})
        out.append({'tick': tick, 't_s': round(tick * 0.2, 1),
                    'gt_visible_cameras': '|'.join(sorted(visible_of(actor(a_by_tick.get(tick), target)))),
                    'vega_status': p.get('status'), 'vega_choice': p.get('choice'),
                    'vega_camera': (vr[tick]['tracking'] or {}).get('active_cam'),
                    'vega_class': S.classify(vt[tu]) if tu in vt else None, 'vega_category': p.get('category'),
                    'qualifying_ids': '|'.join(p.get('qualifying_ids') or []),
                    'b1_camera': ((br.get(tick) or {}).get('tracking') or {}).get('active_cam'),
                    'b1_class': S.classify(bt[tu]) if tu in bt else None})
    return out


def table_md(header: list[str], rows: list[list[Any]]) -> str:
    def f(v):
        if isinstance(v, float):
            return f'{v:.4f}' if abs(v) < 1 else f'{v:.2f}'
        return '—' if v is None else str(v)
    lines = ['| ' + ' | '.join(header) + ' |', '| ' + ' | '.join('---' for _ in header) + ' |']
    lines += ['| ' + ' | '.join(f(v) for v in r) + ' |' for r in rows]
    return '\n'.join(lines)
