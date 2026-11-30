"""#845 / D456: N6 appearance signals and their self-supervised calibration. INFERENCE SIDE: pixels, frozen detections and the frozen
B1 log only. No Ground Truth and no scoring module is imported or opened here (``tests/evaluation/test_tracker_n6.py`` checks the
imports). Definitions are preregistered in ``docs/evaluation/TRACKER_N6_N5_20261130.md`` §4-§7 and are not tuned here.

Evaluation-only: the re-ID part is outside the contract (§1 excludes OSNet / ReID) and nothing under ``src/`` imports this file.
Identity stays UNCONFIRMED.
"""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

from amidst.live_mode.color import _hsv

SIZE = (320, 180)
TORSO = (0.18, 0.52)
CHROMA_S, CHROMA_V, CHROMA_MIN = 0.35, 0.20, 6
DARK_V, BACKPACK_FRAC, BACKPACK_MIN_H = 0.28, 0.08, 30
BADGE_V, BADGE_S, BADGE_FRAC, BADGE_MIN_PX, BADGE_MIN_H = 0.60, 0.25, 0.015, 3, 40
# a-priori Bernoulli likelihoods (declared guesses, fitted to nothing): P(detected | target), P(detected | not target)
ATTRIBUTE_P = {'backpack': (0.5, 0.1), 'badge': (0.3, 0.1)}
LOGLR_CLIP = math.log(100.0)

CAL_STRIDE = 5            # calibration pairs come from ticks divisible by this
CHAIN_TICKS = 10          # P2: same-camera chain of 2 s
CHAIN_IOU = 0.3
XCAM_SAME_M = 0.5         # P1
XCAM_FAR_M = 3.0          # N2
NEG_IOU = 0.1             # N1
PAIR_TYPES = ('P1', 'P2', 'N1', 'N2')
RIDGE = 1e-6

REID_SIZE = (128, 256)    # width, height
REID_MEAN = np.array((0.485, 0.456, 0.406), dtype=np.float32)
REID_STD = np.array((0.229, 0.224, 0.225), dtype=np.float32)


# ------------------------------------------------------------------------------------------------ crops and attributes (§4)
def pixel_box(box, size=SIZE) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    w, h = size
    return max(0, min(w, x0)), max(0, min(h, y0)), max(0, min(w, x1)), max(0, min(h, y1))


def crop_of(frame: np.ndarray, box) -> np.ndarray:
    x0, y0, x1, y1 = pixel_box(box, (frame.shape[1], frame.shape[0]))
    return frame[y0:max(y0, y1), x0:max(x0, x1)]


def attributes(crop: np.ndarray) -> dict:
    """Torso hue (turns, None without enough chromatic pixels), backpack and badge detected (None = not measurable)."""
    none = {'hue': None, 'backpack': None, 'badge': None}
    if crop.size == 0:
        return none
    n = crop.shape[0]
    torso = crop[int(math.floor(TORSO[0] * n)):int(math.ceil(TORSO[1] * n))]
    if torso.size == 0:
        return none
    h, s, v = _hsv(torso)
    chroma = (s >= CHROMA_S) & (v >= CHROMA_V)
    count = int(chroma.sum())
    if count < CHROMA_MIN:
        return none
    w = (s * v)[chroma].astype(np.float64)
    ang = 2 * math.pi * h[chroma].astype(np.float64)
    hue = (math.atan2(float((w * np.sin(ang)).sum()), float((w * np.cos(ang)).sum())) / (2 * math.pi)) % 1.0
    area = chroma.size
    backpack = badge = None
    if n >= BACKPACK_MIN_H:
        dark = (v < DARK_V) & chroma.any(axis=1, keepdims=True)
        backpack = bool(int(dark.sum()) / area >= BACKPACK_FRAC)
    if n >= BADGE_MIN_H:
        left = np.zeros_like(chroma)
        right = np.zeros_like(chroma)
        left[:, 1:] = np.logical_or.accumulate(chroma, axis=1)[:, :-1]
        right[:, :-1] = np.logical_or.accumulate(chroma[:, ::-1], axis=1)[:, ::-1][:, 1:]
        bright = (v >= BADGE_V) & (s <= BADGE_S) & left & right
        c = int(bright.sum())
        badge = bool(c >= BADGE_MIN_PX and c / area >= BADGE_FRAC)
    return {'hue': hue, 'backpack': backpack, 'badge': badge}


def hue_similarity(a: float | None, b: float | None) -> float | None:
    """Minus the circular hue distance in turns (0 = same hue, -0.5 = opposite)."""
    if a is None or b is None:
        return None
    d = abs(a - b) % 1.0
    return -min(d, 1.0 - d)


def attribute_loglr(name: str, detected: bool | None) -> float:
    if detected is None:
        return 0.0
    target, other = ATTRIBUTE_P[name]
    return math.log(target / other) if detected else math.log((1 - target) / (1 - other))


# ------------------------------------------------------------------------------------------------ re-ID (§5)
def reid_input(crop: np.ndarray) -> np.ndarray:
    from PIL import Image
    im = Image.fromarray(crop).resize(REID_SIZE, Image.BILINEAR)
    x = (np.asarray(im, dtype=np.float32) / 255.0 - REID_MEAN) / REID_STD
    return x.transpose(2, 0, 1)


def reid_embed(session, crops: list[np.ndarray], batch: int = 32) -> list[np.ndarray | None]:
    """L2-normalised embeddings, in order; None for an empty crop. ``session`` = an onnxruntime InferenceSession."""
    out: list[np.ndarray | None] = [None] * len(crops)
    live = [i for i, c in enumerate(crops) if c.size]
    name = session.get_inputs()[0].name
    for k in range(0, len(live), batch):
        ids = live[k:k + batch]
        y = session.run(None, {name: np.stack([reid_input(crops[i]) for i in ids]).astype(np.float32)})[0]
        for i, e in zip(ids, np.asarray(y, dtype=np.float64), strict=True):
            norm = float(np.linalg.norm(e))
            out[i] = e / norm if norm > 0 else None
    return out


def cosine(a: np.ndarray | None, b: np.ndarray | None) -> float | None:
    return None if a is None or b is None else float(np.dot(a, b))


# ------------------------------------------------------------------------------------------------ reference (§5)
def reference_of(b1_rows: list[dict]) -> dict | None:
    """First displayed B1 box at or after the first ACQUIRE event (same rule as ``build_e8_colab_pack.reference_of``)."""
    acq = next((r['tick'] for r in b1_rows if any(e.get('type') == 'ACQUIRE' for e in r.get('events') or [])), None)
    if acq is None:
        return None
    for r in b1_rows:
        tr = r['tracking']
        if r['tick'] >= acq and tr.get('box') is not None:
            return {'tick': r['tick'], 'camera_id': tr['active_cam'], 'box': list(tr['box'])}
    return None


# ------------------------------------------------------------------------------------------------ calibration pairs (§6)
def det_key(tick: int, cam: str, index: int) -> str:
    return f'{tick}|{cam}|D{index + 1}'


def iou(a, b) -> float:
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def ground_points(row: dict) -> dict:
    return {(c['camera_id'], c['detection_id']): c.get('ground_xy') for c in row['cands']}


def same_tick_pairs(row: dict) -> list[tuple[str, str, str]]:
    """P1 (cross-camera, mutually nearest within 0.5 m), N1 (same camera, IoU < 0.1) and N2 (cross-camera, >= 3 m) of one tick."""
    t, xy = row['tick'], ground_points(row)
    dets = [(cam, i, d) for cam in sorted(row['dets']) for i, d in enumerate(row['dets'][cam])]
    out, near = [], {}
    for a, (ca, ia, da) in enumerate(dets):
        pa = xy.get((ca, f'D{ia + 1}'))
        for b, (cb, ib, db) in enumerate(dets):
            pb = xy.get((cb, f'D{ib + 1}'))
            if ca != cb and pa is not None and pb is not None:
                d = math.dist(pa, pb)
                if a not in near or d < near[a][0]:
                    near[a] = (d, b)
            if b <= a:
                continue
            ka, kb = det_key(t, ca, ia), det_key(t, cb, ib)
            if ca == cb:
                if iou(da['bbox'], db['bbox']) < NEG_IOU:
                    out.append(('N1', ka, kb))
            elif pa is not None and pb is not None and math.dist(pa, pb) >= XCAM_FAR_M:
                out.append(('N2', ka, kb))
    for a, (d, b) in sorted(near.items()):
        if a < b and d <= XCAM_SAME_M and near.get(b, (None, None))[1] == a:
            out.append(('P1', det_key(t, dets[a][0], dets[a][1]), det_key(t, dets[b][0], dets[b][1])))
    return out


def chain_pairs(rows_by_tick: dict, tick: int) -> list[tuple[str, str, str]]:
    """P2: a same-camera box followed tick by tick for 10 ticks while exactly one next box has IoU >= 0.3."""
    out = []
    for cam in sorted(rows_by_tick[tick]['dets']):
        for i, d in enumerate(rows_by_tick[tick]['dets'][cam]):
            box, last = d['bbox'], None
            for step in range(1, CHAIN_TICKS + 1):
                row = rows_by_tick.get(tick + step)
                hits = [] if row is None else [(j, e) for j, e in enumerate(row['dets'].get(cam, [])) if iou(box, e['bbox']) >= CHAIN_IOU]
                if len(hits) != 1:
                    break
                box, last = hits[0][1]['bbox'], hits[0][0]
            else:
                out.append(('P2', det_key(tick, cam, i), det_key(tick + CHAIN_TICKS, cam, last)))
    return out


def calibration_pairs(rows: list[dict]) -> list[tuple[str, str, str]]:
    by_tick = {r['tick']: r for r in rows}
    out = []
    for t in sorted(by_tick):
        if t % CAL_STRIDE == 0:
            out += same_tick_pairs(by_tick[t]) + chain_pairs(by_tick, t)
    return out


# ------------------------------------------------------------------------------------------------ calibration fit (§6)
def pair_weights(types: list[str]) -> np.ndarray:
    """Each class totals 0.5; inside a class the two pair types share it equally (all of it if only one type exists)."""
    counts = defaultdict(int)
    for t in types:
        counts[t] += 1
    share = {}
    for group in (('P1', 'P2'), ('N1', 'N2')):
        present = [t for t in group if counts[t]]
        for t in present:
            share[t] = 0.5 / len(present) / counts[t]
    return np.array([share[t] for t in types], dtype=np.float64)


def fit_calibration(scores: list[float], types: list[str]) -> dict:
    """Weighted logistic regression of same / different on one similarity score (ridge 1e-6, damped Newton). With balanced class
    weights the logit is the log likelihood ratio. ``informative`` is False when a class is missing or the slope is not positive."""
    counts = {t: types.count(t) for t in PAIR_TYPES}
    base = {'w0': 0.0, 'w1': 0.0, 'informative': False, 'pairs': counts}
    if not (counts['P1'] + counts['P2']) or not (counts['N1'] + counts['N2']):
        return base
    x = np.asarray(scores, dtype=np.float64)
    y = np.array([1.0 if t.startswith('P') else 0.0 for t in types])
    w = pair_weights(types)
    mean = float((w * x).sum() / w.sum())
    X = np.stack([np.ones_like(x), x - mean], axis=1)

    def loss(beta):
        z = X @ beta
        return float((w * (np.logaddexp(0.0, z) - y * z)).sum() + 0.5 * RIDGE * (beta @ beta))
    beta = np.zeros(2)
    current = loss(beta)
    for _ in range(200):
        z = X @ beta
        p = 0.5 * (1.0 + np.tanh(0.5 * z))
        grad = X.T @ (w * (p - y)) + RIDGE * beta
        if float(np.abs(grad).max()) < 1e-12:
            break
        hess = (X * (w * p * (1 - p))[:, None]).T @ X + RIDGE * np.eye(2)
        step = np.linalg.solve(hess, grad)
        scale = 1.0
        while scale > 1e-10:
            trial = loss(beta - scale * step)
            if trial < current:
                break
            scale *= 0.5
        if scale <= 1e-10:
            break
        beta, current = beta - scale * step, trial
    w1 = float(beta[1])
    return {'w0': float(beta[0]) - w1 * mean, 'w1': w1, 'informative': w1 > 0, 'pairs': counts}


def loglr(cal: dict, score: float | None) -> float:
    if score is None or not cal['informative']:
        return 0.0
    return max(-LOGLR_CLIP, min(LOGLR_CLIP, cal['w0'] + cal['w1'] * score))


# ------------------------------------------------------------------------------------------------ answer rules (§7, §8)
MARGIN = math.log(3.0)
LEVELS = ('CANNOT_TELL', 'LOW', 'MEDIUM', 'HIGH')
CONFIDENT = ('MEDIUM', 'HIGH')


def confidence_level(p_winner: float) -> str:
    if p_winner < 0.60:
        return 'CANNOT_TELL'
    if p_winner < 0.75:
        return 'LOW'
    return 'MEDIUM' if p_winner < 0.90 else 'HIGH'


def pairwise(first: float, second: float) -> dict:
    """Which of two log-LRs looks more like the target: sigma(first - second), winner 0 or 1, and the confidence level."""
    p = 0.5 * (1.0 + math.tanh(0.5 * (first - second)))
    p_w = max(p, 1.0 - p)
    level = confidence_level(p_w)
    return {'winner': None if level == 'CANNOT_TELL' else 0 if p > 0.5 else 1, 'p_winner': p_w, 'level': level}


def option_scores(options: list[dict], tick: int, score_of) -> list[float]:
    """Option score = the best member box. ``score_of(det_key) -> log-LR``."""
    return [max(score_of(f'{tick}|{cam}|{did}') for cam, did in o['members']) for o in options]


def _keep_info(req: dict, score_of):
    keep = req.get('keep_display')
    if not keep:
        return None, None
    member = [keep['camera_id'], keep['detection_id']]
    holder = next((i for i, o in enumerate(req['options']) if member in [list(m) for m in o['members']]), None)
    return score_of(f"{req['tick']}|{member[0]}|{member[1]}"), holder


def _answer(answer: str, option: str | None = None) -> dict:
    return {'answer': answer, 'option': option}


def answer_list(req: dict, score_of, has_reference: bool, *, allow_not_visible: bool = True) -> dict:
    """§8 N6 arms (first rule that holds)."""
    if not has_reference:
        return _answer('KEEP')
    options = req['options']
    scores = option_scores(options, req['tick'], score_of)
    if not options or max(scores) < 0:
        return _answer('NOT_VISIBLE' if allow_not_visible else 'KEEP')
    best = max(range(len(options)), key=lambda i: (scores[i], -i))
    keep, holder = _keep_info(req, score_of)
    if keep is not None and (best == holder or scores[best] - keep < MARGIN):
        return _answer('KEEP')
    return _answer('SELECT', options[best]['key'])


def answer_n5(req: dict, score_of, has_reference: bool) -> dict:
    """§8 N5 arm: pairwise comparison with confidence gating."""
    if not has_reference:
        return _answer('KEEP')
    options = req['options']
    scores = option_scores(options, req['tick'], score_of)
    if not options or all(s < -MARGIN for s in scores):
        return _answer('NOT_VISIBLE')
    order = sorted(range(len(options)), key=lambda i: (-scores[i], i))
    keep, holder = _keep_info(req, score_of)
    if keep is not None:
        challenger = next((i for i in order if i != holder), None)
        if challenger is not None:
            res = pairwise(scores[challenger], keep)
            if res['winner'] == 0 and res['level'] in CONFIDENT and scores[challenger] > 0:
                return _answer('SELECT', options[challenger]['key'])
        return _answer('NOT_VISIBLE') if keep < -MARGIN else _answer('KEEP')
    if len(order) == 1:
        return _answer('SELECT', options[order[0]]['key']) if scores[order[0]] > MARGIN else _answer('KEEP')
    a, b = order[0], order[1]
    res = pairwise(scores[a], scores[b])
    if res['winner'] is not None and res['level'] in CONFIDENT:
        win = (a, b)[res['winner']]
        if scores[win] > 0:
            return _answer('SELECT', options[win]['key'])
    return _answer('KEEP')
