"""E8b visual patrol, Mac-side decision (#834 pre-registration §3–§6). SCORING SIDE: works on ``e8_vega_score.point_rows``
(already judged against GT by the pinned scorer); this module itself never opens a GT file.

- P1 selection hit over the quality rounds with 2+ candidates: OK on a qualifying box, or NOT_VISIBLE when the target is not
  visible. Baselines: uniform guess E = Σ qualifying/candidates (r2: 43.1), always the first option (r2: 58), Vega r2 (50).
- One-tailed exact Poisson-binomial test against the uniform guess (p_i = qualifying/candidates), Holm over the two models.
- Verdict per model: USABLE (test passes and hits > 58), ABOVE_CHANCE_ONLY (test passes only), NOT_USABLE (test fails), with the
  position-bound override (reversed probe new-first >= 0.80, or first option >= 0.90) -> NOT_USABLE.
"""
from __future__ import annotations

from typing import Iterable

ALPHA = 0.05
FIRST_OPTION_HITS_R2 = 58            # #834 §3/§5 (b): fixed in the pre-registration
VEGA_R2_HITS = 50
UNIFORM_R2_EXPECTED = 43.1
POSITION_PROBE_NEW_FIRST = 0.80
POSITION_FIRST_OPTION = 0.90


def is_hit(p: dict) -> bool:
    if p['status'] == 'OK':
        return p['choice'] in p['qualifying_ids']
    if p['status'] == 'NOT_VISIBLE':
        return not p['visible_cameras']
    return False


def chance(p: dict) -> float:
    return len(p['qualifying_ids']) / p['n_candidates'] if p['n_candidates'] else 0.0


def poisson_binomial_sf(ps: Iterable[float], k: int) -> float:
    """P(X >= k) for X = sum of independent Bernoulli(p_i), exact by dynamic programming."""
    dist = [1.0]
    for p in ps:
        nxt = [0.0] * (len(dist) + 1)
        for j, v in enumerate(dist):
            nxt[j] += v * (1 - p)
            nxt[j + 1] += v * p
        dist = nxt
    return float(min(1.0, sum(dist[max(0, k):])))


def holm(pvals: dict[str, float | None], alpha: float = ALPHA) -> dict[str, dict]:
    """Holm step-down with m = len(pvals) (the pre-registration fixes m = 2). A model without a p-value yet is PENDING. While one
    is pending, a known p is FINAL only when it decides under every order: p < alpha/m (reject) or p >= alpha (keep); in between
    it is PROVISIONAL (reject None) until the other model is scored."""
    m = len(pvals)
    out = {k: {'p': None, 'threshold': None, 'reject': None, 'status': 'PENDING'} for k, p in pvals.items() if p is None}
    known = sorted((p, k) for k, p in pvals.items() if p is not None)
    if out:
        for p, k in known:
            if p < alpha / m:
                out[k] = {'p': p, 'threshold': alpha / m, 'reject': True, 'status': 'FINAL'}
            elif p >= alpha:
                out[k] = {'p': p, 'threshold': alpha, 'reject': False, 'status': 'FINAL'}
            else:
                out[k] = {'p': p, 'threshold': [alpha / m, alpha], 'reject': None, 'status': 'PROVISIONAL'}
        return out
    still = True
    for i, (p, k) in enumerate(known):
        thr = alpha / (m - i)
        still = still and p < thr
        out[k] = {'p': p, 'threshold': thr, 'reject': still, 'status': 'FINAL'}
    return out


def p1_summary(points: list[dict]) -> dict:
    multi = [p for p in points if p['n_candidates'] >= 2]
    hits = sum(1 for p in multi if is_hit(p))
    ps = [chance(p) for p in multi]
    withq = [p for p in multi if p['qualifying_ids']]
    return {'rounds_2plus': len(multi), 'hits': hits, 'hit_rate': round(hits / len(multi), 4) if multi else None,
            'uniform_expected': round(sum(ps), 2), 'p_one_tailed': poisson_binomial_sf(ps, hits),
            'always_first_option_hits': sum(1 for p in multi if 'P01' in p['qualifying_ids']),
            'rounds_with_qualifying_box': len(withq), 'hits_with_qualifying_box': sum(1 for p in withq if is_hit(p)),
            'statuses': {s: sum(1 for p in multi if p['status'] == s) for s in sorted({p['status'] for p in multi})}}


def position_bound(stop: dict) -> dict:
    r = stop['rates']
    fired = [k for k, (v, t) in {'probe_new_first_rate': (r.get('probe_new_first_rate'), POSITION_PROBE_NEW_FIRST),
                                 'first_option_rate': (r.get('first_option_rate'), POSITION_FIRST_OPTION)}.items()
             if v is not None and v >= t]
    return {'position_bound': bool(fired), 'triggered': fired}


def verdict(p1: dict, test: dict, pos: dict) -> dict:
    """#834 §5. ``test`` = this model's entry of ``holm``."""
    if pos['position_bound']:
        v = 'NOT_USABLE_POSITION_BOUND'
    elif test['reject'] is None:
        v = 'PENDING'
    elif not test['reject']:
        v = 'NOT_USABLE'
    else:
        v = 'USABLE' if p1['hits'] > FIRST_OPTION_HITS_R2 else 'ABOVE_CHANCE_ONLY'
    return {'verdict': v, 'final': pos['position_bound'] or test['status'] == 'FINAL',
            'a_test_passes': test['reject'], 'b_hits_gt_first_option': p1['hits'] > FIRST_OPTION_HITS_R2, 'holm': test}
