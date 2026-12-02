"""#884 / #845: the simulated evidence channel (GT-free pure math). SIMULATION, NOT MODEL CAPABILITY.

Preregistration ``docs/evaluation/tracker_evidence_channel_sweep_20261202/PREREG_FROZEN.md`` (SHA-256 ``55e54965…``, D487), §2.

This module generates the simulated answers of a vision model for one question, fits the generator's knobs to target quality numbers on a
synthetic sample, and measures the realised quality. It receives only a bit ``y`` (is the representative box the target) and an opaque
group string per question from the scoring side; it imports no tracker, no scoring module, no network path (AST test). Nothing here
reads Ground Truth, and nothing here is a model: the answers are random numbers with the stated marginals.

Answer model (§2.2): per order o in {0, 1}, score x_o = (y - 1/2) m + sqrt(rho) (sqrt(kappa) h + sqrt(1 - kappa) g) + sqrt(1 - rho) e_o,
report l_o = c (m x_o + logit pi_ref), p_o = sigmoid(l_o); class SAME if p_o >= 1/2 + w, DIFFERENT if p_o <= 1/2 - w, else CANNOT_TELL.
LR = clip(p_hat / (1 - p_hat), 1/20, 20) with p_hat the mean of the single-answer p_same (0.5 for CANNOT_TELL). Perfect mode (AUC 1.0):
LR 20 / 1/20.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

MASTER_SEED = 884
FIT_SEED, TEST_SEED = 884001, 884002
N_FIT = N_TEST = 200_000
PI_REF = 859 / 1403
LR_CLIP = 20.0
PERFECT_LR = 20.0
ECE_BINS = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
MAX_FIT_SWEEPS = 60
FIT_TOL = {'auc': 0.005, 'ece': 0.005, 'consistency': 0.01, 'answer_rate': 0.01}
TEST_TOL = {'auc': 0.01, 'ece': 0.01, 'consistency': 0.02, 'answer_rate': 0.02}
REF_TARGET = {'auc': 0.93, 'ece': 0.016, 'consistency': 0.766, 'answer_rate': 0.846}
Z95 = NormalDist().inv_cdf(0.95)
_ND = NormalDist()
_LOGIT_PI = math.log(PI_REF / (1 - PI_REF))


# ------------------------------------------------------------------------------------------------ random numbers (§2.7)
def u01(rep, stream: str, case: str = '', tick='', members: str = '') -> float:
    """SHA-256("884|rep|stream|case|tick|members") first 52 bits -> a uniform in (0, 1). No quality parameter enters the hash."""
    h = hashlib.sha256(f'{MASTER_SEED}|{rep}|{stream}|{case}|{tick}|{members}'.encode()).digest()
    return (int.from_bytes(h[:7], 'big') >> 4) / 4503599627370496.0 + 0.5 / 4503599627370496.0


def z01(rep, stream: str, case: str = '', tick='', members: str = '') -> float:
    return _ND.inv_cdf(u01(rep, stream, case, tick, members))


# ------------------------------------------------------------------------------------------------ answer model (§2.2), scalar
def sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-min(x, 700.0)))
    e = math.exp(max(x, -700.0))
    return e / (1.0 + e)


@dataclass(frozen=True)
class Quality:
    """Knobs of the generator. ``perfect``: AUC 1.0 (LR is the oracle value, every other knob is ignored)."""
    m: float = 0.0
    c: float = 1.0
    rho: float = 0.0
    w: float = 0.0
    kappa: float = 0.0
    perfect: bool = False


def order_scores(y: int, q: Quality, g: float, e0: float, e1: float, h: float = 0.0) -> tuple[float, float]:
    shared = math.sqrt(q.rho) * (math.sqrt(q.kappa) * h + math.sqrt(1 - q.kappa) * g)
    base = (y - 0.5) * q.m + shared
    k = math.sqrt(1 - q.rho)
    return base + k * e0, base + k * e1


def single_report(x: float, q: Quality) -> tuple[float, str]:
    """(p_o, class) of one order's answer."""
    p = sigmoid(q.c * (q.m * x + _LOGIT_PI))
    return p, ('SAME' if p >= 0.5 + q.w else 'DIFFERENT' if p <= 0.5 - q.w else 'CANNOT_TELL')


def p_same_of(p: float, cls: str) -> float:
    return p if cls != 'CANNOT_TELL' else 0.5


def lr_of(p_hat: float) -> float:
    return min(LR_CLIP, max(1.0 / LR_CLIP, p_hat / (1.0 - p_hat))) if p_hat < 1.0 else LR_CLIP


def answer_math(y: int, q: Quality, g: float, e0: float, e1: float, h: float = 0.0) -> dict:
    """One question's two single answers and the pair's LR. Perfect mode: the oracle LR (bit-identical to ``OracleSource``)."""
    if q.perfect:
        lr = PERFECT_LR if y else 1.0 / PERFECT_LR
        return {'lr': lr, 'p_hat': None, 'p': [None, None], 'cls': [None, None]}
    xs = order_scores(y, q, g, e0, e1, h)
    reps = [single_report(x, q) for x in xs]
    p_hat = (p_same_of(*reps[0]) + p_same_of(*reps[1])) / 2
    return {'lr': lr_of(p_hat), 'p_hat': p_hat, 'p': [r[0] for r in reps], 'cls': [r[1] for r in reps]}


@dataclass(frozen=True)
class Channel:
    """The channel of one grid cell: quality, coverage, latency (§2.5). ``rep`` selects the independent repetition of the draws."""
    quality: Quality
    coverage: float
    lat_p50_s: float
    lat_ratio: float
    rep: int = 1

    @property
    def sigma(self) -> float:
        return math.log(self.lat_ratio) / Z95

    def latency_pair(self, case: str, tick, members: str) -> tuple[float, float]:
        """[L0, L1]: one order takes L = p50 exp(sigma z), the other L (0.5 + 0.5 u_f); ``u_ord`` says which is longer (§2.5)."""
        if self.lat_p50_s == 0:
            return 0.0, 0.0
        longer = self.lat_p50_s * math.exp(self.sigma * z01(self.rep, 'lat', case, tick, members))
        other = longer * (0.5 + 0.5 * u01(self.rep, 'lat_f', case, tick, members))
        return (longer, other) if u01(self.rep, 'u_ord', case, tick, members) < 0.5 else (other, longer)

    def answer_with_math(self, case: str, tick, members: str, y: int, group: str) -> tuple[dict | None, dict | None]:
        """(record for the tracker, the generator's own numbers for the scoring side's realised-quality log). ``(None, None)`` = not
        answered (N3 records NOT_CACHED). The record has exactly: valid, lr, lr_raw, class ('SIM', never a label), latencies_s, orders."""
        if not u01(self.rep, 'cov', case, tick, members) < self.coverage:
            return None, None
        q = self.quality
        h = z01(self.rep, f'h:{case}:{group}') if (q.kappa > 0 and not q.perfect) else 0.0
        a = answer_math(y, q, z01(self.rep, 'g', case, tick, members), z01(self.rep, 'e0', case, tick, members),
                        z01(self.rep, 'e1', case, tick, members), h)
        lat = list(self.latency_pair(case, tick, members))
        rec = {'valid': True, 'lr': a['lr'], 'lr_raw': a['lr'], 'class': 'SIM', 'latencies_s': lat,
               'orders': [{'valid': True, 'api_s': x} for x in lat]}
        return rec, a

    def answer(self, case: str, tick, members: str, y: int, group: str) -> dict | None:
        return self.answer_with_math(case, tick, members, y, group)[0]


# ------------------------------------------------------------------------------------------------ vectorised model for fitting
def draw_sample(seed: int, n: int) -> dict:
    """The synthetic fit / test sample: y ~ Bernoulli(pi_ref) and the standard normals g, e0, e1 (same hash generator, no kappa, no coverage)."""
    ys = np.array([1 if u01(seed, 'y', 'fit', i) < PI_REF else 0 for i in range(n)])
    nd = lambda s: np.array([_ND.inv_cdf(u01(seed, s, 'fit', i)) for i in range(n)])   # noqa: E731
    return {'y': ys, 'g': nd('g'), 'e0': nd('e0'), 'e1': nd('e1'), 'seed': seed, 'n': n}


def _vec_orders(sample: dict, q: Quality, h=0.0):
    shared = math.sqrt(q.rho) * (math.sqrt(q.kappa) * h + math.sqrt(1 - q.kappa) * sample['g'])
    base = (sample['y'] - 0.5) * q.m + shared
    k = math.sqrt(1 - q.rho)
    out = []
    for e in (sample['e0'], sample['e1']):
        x = base + k * e
        l = np.clip(q.c * (q.m * x + _LOGIT_PI), -700, 700)
        p = 1.0 / (1.0 + np.exp(-l))
        cls = np.where(p >= 0.5 + q.w, 1, np.where(p <= 0.5 - q.w, -1, 0))        # 1 SAME, -1 DIFFERENT, 0 CANNOT_TELL
        out.append((p, cls))
    return out


def average_ranks(score: np.ndarray) -> np.ndarray:
    order = np.argsort(score, kind='mergesort')
    s = score[order]
    _, first, counts = np.unique(s, return_index=True, return_counts=True)
    avg = first + (counts + 1) / 2.0
    ranks = np.empty(len(s))
    ranks[order] = np.repeat(avg, counts)
    return ranks


def auc_of(score: np.ndarray, y: np.ndarray) -> float:
    """Mann-Whitney AUC of ``score`` for y = 1 against y = 0 (average ranks for ties)."""
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float('nan')
    r = average_ranks(np.asarray(score, dtype=float))
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def ece_of(p: np.ndarray, cls: np.ndarray, y: np.ndarray) -> float:
    """N5 §5-C1: SAME / DIFFERENT single answers; correct = SAME and y = 1, or DIFFERENT and y = 0; confidence max(p, 1 - p) in five bins
    [0.5, 0.6) ... [0.9, 1.0]; weighted |accuracy - mean confidence|."""
    keep = cls != 0
    if not keep.any():
        return float('nan')
    conf = np.where(p >= 0.5, p, 1 - p)[keep]
    correct = np.where(cls[keep] == 1, y[keep] == 1, y[keep] == 0).astype(float)
    idx = np.clip(np.digitize(conf, ECE_BINS[1:-1]), 0, len(ECE_BINS) - 2)
    total = 0.0
    for b in range(len(ECE_BINS) - 1):
        sel = idx == b
        if sel.any():
            total += sel.sum() * abs(correct[sel].mean() - conf[sel].mean())
    return float(total / keep.sum())


def pair_metrics(y, o0, o1, which=('auc', 'ece', 'consistency', 'answer_rate', 'lr_clip_share')) -> dict:
    """Quality of a set of pairs: ``o0`` / ``o1`` = (p, cls) arrays of the two orders."""
    (p0, c0), (p1, c1) = o0, o1
    out = {}
    ps = (np.where(c0 != 0, p0, 0.5) + np.where(c1 != 0, p1, 0.5)) / 2
    if 'auc' in which:
        out['auc'] = auc_of(ps, y)
    if 'ece' in which:
        out['ece'] = ece_of(np.concatenate([p0, p1]), np.concatenate([c0, c1]), np.concatenate([y, y]))
    if 'consistency' in which:
        out['consistency'] = float((c0 == c1).mean())
    if 'answer_rate' in which:
        out['answer_rate'] = float(((c0 != 0).sum() + (c1 != 0).sum()) / (2 * len(y)))
    if 'lr_clip_share' in which:
        odds = ps / np.maximum(1 - ps, 1e-300)
        out['lr_clip_share'] = float(((odds >= LR_CLIP) | (odds <= 1 / LR_CLIP)).mean())
    return out


def sample_metrics(sample: dict, q: Quality, which=('auc', 'ece', 'consistency', 'answer_rate', 'lr_clip_share')) -> dict:
    o0, o1 = _vec_orders(sample, q)
    return pair_metrics(sample['y'], o0, o1, which)


# ------------------------------------------------------------------------------------------------ fitting (§2.4)
_NAME = {'m': 'auc', 'c': 'ece', 'rho': 'consistency', 'w': 'answer_rate'}
_BOUNDS = {'m': (0.0, 30.0), 'c': (1.0, 400.0), 'rho': (0.0, 1.0), 'w': (0.0, 0.4999)}
_INCREASING = {'m': True, 'c': True, 'rho': True, 'w': False}      # direction of the metric in the knob


def _bisect(sample: dict, q: Quality, knob: str, target: float, iters: int = 38) -> Quality:
    lo, hi = _BOUNDS[knob]
    name, inc = _NAME[knob], _INCREASING[knob]
    for _ in range(iters):
        mid = (lo + hi) / 2
        v = sample_metrics(sample, _with(q, knob, mid), (name,))[name]
        if (v < target) == inc:
            lo = mid
        else:
            hi = mid
    return _with(q, knob, (lo + hi) / 2)


def _with(q: Quality, knob: str, v: float) -> Quality:
    return Quality(**{**q.__dict__, knob: v})


def fit_quality(sample: dict, targets: dict, free: tuple, start: Quality | None = None, *, tol: dict = FIT_TOL,
                max_sweeps: int = MAX_FIT_SWEEPS) -> dict:
    """Cyclic coordinate bisection: each free knob is fitted to its own metric (m<->AUC, c<->ECE, rho<->consistency, w<->answer rate), the others
    held. Tolerances and targets are never relaxed or changed: no convergence within ``max_sweeps`` -> status INFEASIBLE."""
    q = start or Quality(m=2.4, c=1.05, rho=0.5, w=0.1)
    if 'c' not in free and start is None:
        q = _with(q, 'c', 1.0)
    for sweep in range(1, max_sweeps + 1):
        for knob in free:
            q = _bisect(sample, q, knob, targets[_NAME[knob]])
        got = sample_metrics(sample, q, tuple(_NAME[k] for k in free))
        if all(abs(got[_NAME[k]] - targets[_NAME[k]]) <= tol[_NAME[k]] for k in free):
            return {'status': 'CONVERGED', 'sweeps': sweep, 'quality': q.__dict__, 'fit_metrics': got}
    return {'status': 'INFEASIBLE', 'reason': 'NO_CONVERGENCE_IN_FIT_SAMPLE', 'sweeps': max_sweeps, 'quality': q.__dict__,
            'fit_metrics': got}


def check_on_test(test: dict, fit: dict, targets: dict, free: tuple, *, tol: dict = TEST_TOL) -> dict:
    """The independent check of a converged fit; any miss turns it INFEASIBLE (nothing is adjusted)."""
    if fit['status'] != 'CONVERGED':
        return fit
    q = Quality(**fit['quality'])
    got = sample_metrics(test, q)
    bad = {_NAME[k]: round(got[_NAME[k]], 6) for k in free if abs(got[_NAME[k]] - targets[_NAME[k]]) > tol[_NAME[k]]}
    return {**fit, 'test_metrics': got, 'status': 'INFEASIBLE' if bad else 'CONVERGED',
            **({'reason': f'TEST_SAMPLE_OUT_OF_TOLERANCE {bad}'} if bad else {})}


def within_tolerance(got: dict, targets: dict, keys: tuple, tol: dict = TEST_TOL) -> bool:
    return all(abs(got[k] - targets[k]) <= tol[k] for k in keys)


# ------------------------------------------------------------------------------------------------ latency summary
def quantile(values: list[float], p: float) -> float | None:
    """Linear-interpolation quantile (no numpy dependency on the replay path)."""
    if not values:
        return None
    v = sorted(values)
    pos = (len(v) - 1) * p
    lo = math.floor(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)
