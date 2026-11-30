"""#845 / #861, tracking-architecture step 2: N1 minimal tracker skeleton. INFERENCE SIDE (``gt_read: false``).

Joint multi-person tracking with a ground-plane belief per person, **positive observations only**: every person has a Gaussian
position/velocity belief plus a mass ``1 - q`` on "not in any view" (UNLOCALIZED); the frozen detections of one tick are merged across
cameras into world observations and assigned to the persons jointly and mutually exclusively (an observation belongs to at most one
person). Offline replay of the E8 frozen detections: 0 inference, 0 paid calls, 0 rendering. Output rows have the B1 format
(``tick`` / ``tracking`` / ``ranking`` / ``events``) plus a belief record. Definitions and the preregistered thresholds:
``docs/evaluation/TRACKER_N1_20261130.md``.

Reads only the E8 pack (candidates, frozen B1 rows for the first ACQUIRE, the B1 camera graph). Opens no Ground Truth file and imports no
scoring module; the scoring side (entry B) is a separate program that reads what this writes. Identity stays UNCONFIRMED.

  PYTHONPATH=src python scripts/evaluation/tracker_n1.py --entry A --pack <e8-pack/pack> --out <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import deque
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]

SCHEMA = 'amidst.tracker-n1.v1'
PACK_MANIFEST_SHA = 'e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be'
B1_GRAPH = ROOT / 'configs/q1q5/graphs/r004/camera_graph_v3.json'
B1_GRAPH_SHA = '9896be11'          # prefix of the frozen graph hash (checked against the b-log's graph_sha256 prefix at run time)
CODE_FILES = ('scripts/evaluation/tracker_n1.py',)
COLORS = ('red', 'blue')           # = live_mode.candidates.COLORS: the only colours B1 uses
ACQUIRE_RADIUS_M = 1.5             # = e8_handoff.BOX_RADIUS_M
STATES = ('SEARCHING', 'TRACKING', 'LOST')

# the preregistered parameters (TRACKER_N1_20261130.md §2 and its addenda); a test compares this dict with the JSON blocks of the document
PARAMS = {
    'dt_s': 0.2, 'sigma_a_mps2': 1.0, 'sigma_v0_mps': 1.0, 'sigma_m_m': 0.6, 'p_d': 0.8, 'kappa_per_s': 0.15,
    'reentry_per_tick': 0.04, 'floor_area_m2': 306.6, 'lambda_u_per_m2': 0.0001, 'color_mismatch': 0.0001, 'merge_m': 1.5,
    'beam_width': 500, 'max_tracks': 8, 'drop_q': 0.01, 'birth_p': 0.5, 'tau_show': 0.5, 'lost_after_ticks': 15,
}


# ------------------------------------------------------------------------------------------------ observations
def merge_observations(cands: list[dict], p: dict = PARAMS) -> list[dict]:
    """Candidates of one tick -> world observations. Only red / blue boxes; a box joins the nearest same-colour group within
    ``merge_m`` that has no box of the same camera yet (two boxes of one camera are two people)."""
    boxes = [c for c in cands if c.get('colors') and c['colors'][0] in COLORS and c.get('ground_xy') is not None]
    boxes.sort(key=lambda c: (-c['score'], c['camera_id'], c['detection_id']))
    groups: list[dict] = []
    for c in boxes:
        color, xy = c['colors'][0], c['ground_xy']
        best, best_d = None, None
        for g in groups:
            if g['color'] != color or c['camera_id'] in g['cams']:
                continue
            d = math.dist(xy, g['xy'])
            if d <= p['merge_m'] and (best is None or d < best_d):
                best, best_d = g, d
        if best is None:
            groups.append({'color': color, 'xy': list(xy), 'w': c['score'], 'cams': {c['camera_id']}, 'members': [c]})
            continue
        w = best['w'] + c['score']
        best['xy'] = [(best['xy'][k] * best['w'] + xy[k] * c['score']) / w for k in (0, 1)]
        best['w'] = w
        best['cams'].add(c['camera_id'])
        best['members'].append(c)
    return [{'xy': g['xy'], 'color': g['color'], 'members': [{'camera_id': m['camera_id'], 'detection_id': m['detection_id'],
                                                           'score': m['score'], 'ground_xy': m['ground_xy']} for m in g['members']]}
            for g in groups]


# ------------------------------------------------------------------------------------------------ one person
class Track:
    __slots__ = ('tid', 'mu', 'P', 'q', 'color')

    def __init__(self, tid: int, xy, color: str, p: dict):
        self.tid, self.color, self.q = tid, color, 1.0
        self.mu = np.array([xy[0], xy[1], 0.0, 0.0])
        self.P = initial_cov(p)


def initial_cov(p: dict) -> np.ndarray:
    return np.diag([p['sigma_m_m'] ** 2, p['sigma_m_m'] ** 2, p['sigma_v0_mps'] ** 2, p['sigma_v0_mps'] ** 2])


def motion(p: dict) -> tuple[np.ndarray, np.ndarray]:
    """Constant velocity with white-noise acceleration; state (x, y, vx, vy)."""
    dt, s2 = p['dt_s'], p['sigma_a_mps2'] ** 2
    F = np.eye(4)
    F[0, 2] = F[1, 3] = dt
    q = np.array([[dt ** 4 / 4, dt ** 3 / 2], [dt ** 3 / 2, dt ** 2]]) * s2
    Q = np.zeros((4, 4))
    Q[np.ix_([0, 2], [0, 2])] = q
    Q[np.ix_([1, 3], [1, 3])] = q
    return F, Q


H = np.array([[1.0, 0, 0, 0], [0, 1.0, 0, 0]])


def predict(t: Track, p: dict) -> tuple[np.ndarray, np.ndarray, float]:
    F, Q = motion(p)
    return F @ t.mu, F @ t.P @ F.T + Q, t.q * math.exp(-p['kappa_per_s'] * p['dt_s'])


def density(o, mu, P, p: dict) -> tuple[float, np.ndarray, np.ndarray]:
    """N(o; H mu, H P H' + R) and the Kalman gain / innovation covariance ingredients."""
    S = H @ P @ H.T + np.eye(2) * p['sigma_m_m'] ** 2
    r = np.asarray(o) - H @ mu
    Sinv = np.linalg.inv(S)
    val = math.exp(-0.5 * float(r @ Sinv @ r)) / (2 * math.pi * math.sqrt(float(np.linalg.det(S))))
    return val, S, Sinv


def color_factor(track_color: str, obs_color: str, p: dict) -> float:
    return 1.0 if track_color == obs_color else p['color_mismatch']


# ------------------------------------------------------------------------------------------------ joint association
EXACT_MAX_OBS = 16       # a connected component with at most this many observations is enumerated exactly (addendum 4)
PRUNE_RATIO = 1e-9       # an edge whose weight / the person's miss weight is below this is dropped (addendum 4; independent of any result)


def pair_weights(preds: list[dict], obs: list[dict], p: dict) -> tuple[list[float], list[list[float]], list[list[float]]]:
    """miss weights m_i, pair weights r_ij (relative to the unexplained density) and the Gaussian-source share of each pair."""
    K, M = len(preds), len(obs)
    rho_in = p['reentry_per_tick'] / p['floor_area_m2']
    miss, ratio, gauss_part = [], [[0.0] * M for _ in range(K)], [[0.0] * M for _ in range(K)]
    for i, t in enumerate(preds):
        miss.append(t['q'] * (1 - p['p_d']) + (1 - t['q']))
        for j, o in enumerate(obs):
            n, _, _ = density(o['xy'], t['mu'], t['P'], p)
            c = color_factor(t['color'], o['color'], p)
            a, b = t['q'] * p['p_d'] * n * c, (1 - t['q']) * rho_in * c
            gauss_part[i][j] = a / (a + b) if a + b > 0 else 0.0
            ratio[i][j] = (a + b) / p['lambda_u_per_m2']
    return miss, ratio, gauss_part


def solve_exact(miss: list[float], ratio: list[list[float]], M: int) -> tuple[list[list[float]], list[float], list[float]]:
    """Exact marginals of the exclusive assignment by dynamic programming over the set of used observations (forward-backward on
    2^M subsets): the sum over all joint hypotheses, no truncation."""
    K = len(miss)
    idx = np.arange(1 << M)
    src = [idx[((idx >> j) & 1) == 0] for j in range(M)]
    dst = [s | (1 << j) for j, s in enumerate(src)]
    fwd = [np.zeros(1 << M)]
    fwd[0][0] = 1.0
    for i in range(K):
        nxt = miss[i] * fwd[i]
        for j in range(M):
            if ratio[i][j] > 0:
                nxt[dst[j]] += ratio[i][j] * fwd[i][src[j]]
        fwd.append(nxt)
    bwd = [None] * (K + 1)
    bwd[K] = np.ones(1 << M)
    for i in range(K - 1, -1, -1):
        cur = miss[i] * bwd[i + 1]
        for j in range(M):
            if ratio[i][j] > 0:
                cur[src[j]] += ratio[i][j] * bwd[i + 1][dst[j]]
        bwd[i] = cur
    Z = float(bwd[0][0])
    p_miss = [float(miss[i] * np.dot(fwd[i], bwd[i + 1]) / Z) for i in range(K)]
    p_assign = [[float(ratio[i][j] * np.dot(fwd[i][src[j]], bwd[i + 1][dst[j]]) / Z) if ratio[i][j] > 0 else 0.0
                 for j in range(M)] for i in range(K)]
    p_unexplained = [float(fwd[K][src[j]].sum() / Z) for j in range(M)]
    return p_assign, p_miss, p_unexplained


def solve_beam(miss: list[float], ratio: list[list[float]], M: int, beam_width: int):
    """Beam search over persons in order (approximate once the hypothesis count exceeds ``beam_width``)."""
    K = len(miss)
    beam = [(0.0, ())]                                   # (log weight, assignment: -1 = miss, else observation index)
    truncated = False
    for i in range(K):
        nxt = []
        for lw, asg in beam:
            used = {a for a in asg if a >= 0}
            nxt.append((lw + math.log(miss[i]), asg + (-1,)))
            for j in range(M):
                if j not in used and ratio[i][j] > 0:
                    nxt.append((lw + math.log(ratio[i][j]), asg + (j,)))
        nxt.sort(key=lambda h: (-h[0], h[1]))
        if len(nxt) > beam_width:
            truncated = True
            nxt = nxt[:beam_width]
        beam = nxt
    top = beam[0][0]
    weights = [math.exp(lw - top) for lw, _ in beam]
    z = sum(weights)
    p_assign, p_miss, p_unexplained = [[0.0] * M for _ in range(K)], [0.0] * K, [0.0] * M
    for w, (_, asg) in zip(weights, beam):
        for i, a in enumerate(asg):
            if a < 0:
                p_miss[i] += w / z
            else:
                p_assign[i][a] += w / z
        for j in set(range(M)) - {a for a in asg if a >= 0}:
            p_unexplained[j] += w / z
    return p_assign, p_miss, p_unexplained, len(beam), truncated


def components(miss: list[float], ratio: list[list[float]], M: int) -> list[tuple[list[int], list[int]]]:
    """Connected components of the person-observation graph whose edges are the pairs that survive the pruning rule. Returns
    (persons, observations) per component; isolated persons / observations are their own components."""
    K = len(miss)
    parent = list(range(K + M))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i in range(K):
        for j in range(M):
            if ratio[i][j] > 0 and ratio[i][j] / miss[i] >= PRUNE_RATIO:
                parent[find(i)] = find(K + j)
    groups: dict[int, tuple[list[int], list[int]]] = {}
    for x in range(K + M):
        g = groups.setdefault(find(x), ([], []))
        (g[0] if x < K else g[1]).append(x if x < K else x - K)
    return [g for _, g in sorted(groups.items())]


def association(preds: list[dict], obs: list[dict], p: dict = PARAMS, *, exclusive: bool = True, solver: str = 'exact') -> dict:
    """Marginals of the joint assignment. ``preds[i]`` = {mu, P, q, color}. Hypothesis weight (relative to the unexplained-observation
    density) = prod over persons of m_i (miss) or r_ij (observation j); an observation is taken by at most one person when
    ``exclusive``. ``solver='exact'``: pruned edges (weight / miss < PRUNE_RATIO) dropped, connected components solved exactly
    (2^M dynamic programming; beam search only for a component with more than EXACT_MAX_OBS observations). ``solver='beam'``: the
    original beam search over all persons (kept for the computation-quality check)."""
    K, M = len(preds), len(obs)
    miss, ratio, gauss_part = pair_weights(preds, obs, p)
    p_assign, p_miss, p_unexplained = [[0.0] * M for _ in range(K)], [1.0] * K, [1.0] * M
    info = {'n_hypotheses': 0, 'truncated': False, 'n_components': 0, 'max_component_obs': 0, 'beam_components': 0}
    if K and not exclusive:
        for i in range(K):
            z = miss[i] + sum(ratio[i])
            p_miss[i] = miss[i] / z
            p_assign[i] = [r / z for r in ratio[i]]
        for j in range(M):
            u = 1.0
            for i in range(K):
                u *= 1 - p_assign[i][j]
            p_unexplained[j] = u
    elif K and solver == 'beam':
        p_assign, p_miss, p_unexplained, info['n_hypotheses'], info['truncated'] = solve_beam(miss, ratio, M, p['beam_width'])
    elif K:
        for ts, os_ in components(miss, ratio, M):
            if not ts or not os_:
                continue
            info['n_components'] += 1
            info['max_component_obs'] = max(info['max_component_obs'], len(os_))
            sub_miss = [miss[i] for i in ts]
            sub_ratio = [[ratio[i][j] if ratio[i][j] / miss[i] >= PRUNE_RATIO else 0.0 for j in os_] for i in ts]
            if len(os_) <= EXACT_MAX_OBS:
                pa, pm, pu = solve_exact(sub_miss, sub_ratio, len(os_))
            else:
                pa, pm, pu, n, trunc = solve_beam(sub_miss, sub_ratio, len(os_), p['beam_width'])
                info['n_hypotheses'] += n
                info['truncated'] |= trunc
                info['beam_components'] += 1
            for a, i in enumerate(ts):
                p_miss[i] = pm[a]
                for b, j in enumerate(os_):
                    p_assign[i][j] = pa[a][b]
            for b, j in enumerate(os_):
                p_unexplained[j] = pu[b]
    return {'p_assign': p_assign, 'p_miss': p_miss, 'p_unexplained': p_unexplained, 'gauss_part': gauss_part, **info}


def update_track(t: Track, pred: dict, obs: list[dict], probs: list[float], p_miss: float, gauss_part: list[float], p: dict) -> None:
    """JPDA-style posterior: a Gaussian-source component and a re-entry component per observation, a stay-localized component and an
    UNLOCALIZED component for a miss; the localized ones are moment-matched into one Gaussian, q is their total weight."""
    mu, P, q = pred['mu'], pred['P'], pred['q']
    comps: list[tuple[float, np.ndarray, np.ndarray]] = []
    for j, o in enumerate(obs):
        if probs[j] <= 0:
            continue
        phi = gauss_part[j]
        if phi > 0:
            _, S, Sinv = density(o['xy'], mu, P, p)
            K = P @ H.T @ Sinv
            mu_j = mu + K @ (np.asarray(o['xy']) - H @ mu)
            IKH = np.eye(4) - K @ H
            P_j = IKH @ P @ IKH.T + K @ (np.eye(2) * p['sigma_m_m'] ** 2) @ K.T
            comps.append((probs[j] * phi, mu_j, P_j))
        if phi < 1:
            comps.append((probs[j] * (1 - phi), np.array([o['xy'][0], o['xy'][1], 0.0, 0.0]), initial_cov(p)))
    # a miss is NOT evidence about q here (constant P_D says nothing about blind spots; that is step 3, TRACKER_N1 §3.3 / addendum 2):
    # q after a miss stays the predicted q, so q only decays with time (kappa) and is restored by a positive observation
    stay = p_miss * q
    if stay > 0:
        comps.append((stay, mu, P))
    total = sum(w for w, _, _ in comps)
    if total <= 1e-12:
        t.mu, t.P, t.q = mu, P, 0.0
        return
    mean = sum(w * m for w, m, _ in comps) / total
    cov = sum(w * (C + np.outer(m - mean, m - mean)) for w, m, C in comps) / total
    t.mu, t.P, t.q = mean, (cov + cov.T) / 2, min(1.0, total)


# ------------------------------------------------------------------------------------------------ the tracker
def graph_hops(graph: dict, active: str) -> dict:
    adj = {c['camera_id']: set() for c in graph['cameras']}
    for e in graph['transitions']:
        adj[e['from_camera_id']].add(e['to_camera_id'])
        adj[e['to_camera_id']].add(e['from_camera_id'])
    if active not in adj:
        return {}
    dist, todo = {active: 0}, deque([active])
    while todo:
        a = todo.popleft()
        for b in sorted(adj[a] - dist.keys()):
            dist[b] = dist[a] + 1
            todo.append(b)
    return dist


def rank_b1(graph: dict, active, cameras: list[str]) -> list[str]:
    d = graph_hops(graph, active) if active else {}
    return sorted([c for c in cameras if c in d], key=lambda c: (d[c], c))


def exclusive_shadow(tracker) -> bool:
    return tracker.exclusive


def r6(x):
    return None if x is None else round(float(x), 6)


class N1Tracker:
    """One case. ``acquire`` = (tick, est_xy) of the first B1 ACQUIRE, or None (then the tracker never shows anything)."""

    def __init__(self, cameras: list[str], graph: dict, acquire, p: dict = PARAMS, *, exclusive: bool = True, shadow: tuple = ()):
        self.shadow, self.shadow_log = tuple(shadow), []
        self.cams, self.graph, self.acquire, self.p, self.exclusive = list(cameras), graph, acquire, p, exclusive
        self.tracks: list[Track] = []
        self.next_id = 0
        self.target: int | None = None
        self.active: str | None = None
        self.lost = 0
        self.shown_once = False
        self.state = 'SEARCHING'

    def _new_track(self, xy, color) -> Track:
        t = Track(self.next_id, xy, color, self.p)
        self.next_id += 1
        self.tracks.append(t)
        return t

    def step(self, tick: int, cands: list[dict], dets: dict) -> tuple[dict, dict]:
        p = self.p
        obs = merge_observations(cands, p)
        preds = []
        for t in self.tracks:
            mu, P, q = predict(t, p)
            preds.append({'mu': mu, 'P': P, 'q': q, 'color': t.color})
        asc = association(preds, obs, p, exclusive=self.exclusive)
        had = list(self.tracks)
        if self.shadow and exclusive_shadow(self) and self.target is not None:
            self._shadow_check(tick, preds, obs, asc)
        for i, t in enumerate(had):
            update_track(t, preds[i], obs, asc['p_assign'][i], asc['p_miss'][i], asc['gauss_part'][i], p)
        for j, o in enumerate(obs):
            if asc['p_unexplained'][j] >= p['birth_p']:
                self._new_track(o['xy'], o['color'])
        events = []
        shown = None                                          # (observation index, probability)
        acq_tick, acq_xy = self.acquire if self.acquire else (None, None)
        if self.target is None and acq_tick is not None and tick == acq_tick:
            near = [(math.dist(t.mu[:2], acq_xy), -t.q, t.tid) for t in self.tracks if math.dist(t.mu[:2], acq_xy) <= ACQUIRE_RADIUS_M]
            if near:
                self.target = min(near)[2]
            else:
                self.target = self._new_track(acq_xy, 'red').tid
            near_obs = [(math.dist(o['xy'], acq_xy), j) for j, o in enumerate(obs) if math.dist(o['xy'], acq_xy) <= ACQUIRE_RADIUS_M]
            if near_obs:
                shown = (min(near_obs)[1], 1.0)
            events.append({'tick': tick, 'type': 'ACQUIRE', 'cam': None, 'detail': {'by': 'B1_ACQUIRE'}})
        elif self.target is not None:
            ti = next((i for i, t in enumerate(had) if t.tid == self.target), None)
            if ti is not None and obs:
                j = max(range(len(obs)), key=lambda k: (asc['p_assign'][ti][k], -k))
                if asc['p_assign'][ti][j] >= p['tau_show']:
                    shown = (j, asc['p_assign'][ti][j])
        self._prune()
        row = self._row(tick, obs, shown, events, dets)
        return row, self._belief(tick, obs, asc, had)

    def _shadow_check(self, tick, preds, obs, asc) -> None:
        """Computation-quality check only (never feeds back): the target's marginals under the beam search of the given widths
        against the exact solution on the same inputs."""
        ti = next((i for i, t in enumerate(self.tracks) if t.tid == self.target), None)
        if ti is None or not obs:
            return
        exact = asc['p_assign'][ti]
        for bw in self.shadow:
            beam = association(preds, obs, dict(self.p, beam_width=bw), solver='beam')['p_assign'][ti]
            self.shadow_log.append({'tick': tick, 'beam_width': bw, 'max_abs_diff': max(abs(x - y) for x, y in zip(exact, beam)),
                                    'flip': (max(exact) >= self.p['tau_show']) != (max(beam) >= self.p['tau_show'])})

    def _prune(self) -> None:
        keep = [t for t in self.tracks if t.tid == self.target or t.q >= self.p['drop_q']]
        others = sorted([t for t in keep if t.tid != self.target], key=lambda t: (-t.q, t.tid))
        room = self.p['max_tracks'] - (1 if any(t.tid == self.target for t in keep) else 0)
        keep_ids = {t.tid for t in others[:max(room, 0)]} | ({self.target} if self.target is not None else set())
        self.tracks = [t for t in keep if t.tid in keep_ids]

    def _row(self, tick, obs, shown, events, dets) -> dict:
        p = self.p
        tgt = next((t for t in self.tracks if t.tid == self.target), None)
        box = None
        if self.target is None:
            tracking = {'state': 'SEARCHING', 'active_cam': None, 'est_xy': None, 'lost_ticks': 0, 'box': None}
            self.state = 'SEARCHING'
        elif shown is not None:
            o = obs[shown[0]]
            cams = {m['camera_id']: m for m in o['members']}
            prev = self.active
            if prev in cams:
                cam = prev
            else:
                cam = max(sorted(cams), key=lambda c: (dets[c][int(cams[c]['detection_id'][1:]) - 1]['bbox'][3]
                                                       - dets[c][int(cams[c]['detection_id'][1:]) - 1]['bbox'][1]))
            if prev is not None and cam != prev and self.shown_once:
                events.append({'tick': tick, 'type': 'SWITCH', 'cam': cam, 'detail': {'from': prev, 'by': 'N1'}})
            self.active, self.lost, self.shown_once, self.state = cam, 0, True, 'TRACKING'
            box = [float(x) for x in dets[cam][int(cams[cam]['detection_id'][1:]) - 1]['bbox']]
            tracking = {'state': 'TRACKING', 'active_cam': cam, 'est_xy': [r6(o['xy'][0]), r6(o['xy'][1])], 'lost_ticks': 0,
                        'box': box}
        else:
            self.lost += 1
            self.state = 'LOST' if self.lost >= p['lost_after_ticks'] else 'TRACKING'
            est = [r6(tgt.mu[0]), r6(tgt.mu[1])] if tgt is not None else None
            tracking = {'state': self.state, 'active_cam': self.active, 'est_xy': est, 'lost_ticks': self.lost, 'box': None}
        for e in events:
            if e['type'] == 'ACQUIRE':
                e['cam'] = tracking['active_cam']
        return {'tick': tick, 'tracking': tracking, 'ranking': rank_b1(self.graph, self.active, self.cams),
                'decision_source': 'N1_JOINT', 'events': events}

    def _belief(self, tick, obs, asc, had) -> dict:
        tgt = next((t for t in self.tracks if t.tid == self.target), None)
        out = {'tick': tick, 'n_observations': len(obs), 'n_tracks': len(self.tracks), 'n_hypotheses': asc['n_hypotheses'],
               'beam_truncated': asc['truncated'], 'n_components': asc['n_components'], 'max_component_obs': asc['max_component_obs'], 'target': None, 'others': []}
        ids = [t.tid for t in had]
        if tgt is not None:
            ti = ids.index(tgt.tid) if tgt.tid in ids else None
            out['target'] = {'q': r6(tgt.q), 'mu': [r6(tgt.mu[0]), r6(tgt.mu[1])], 'var': [r6(tgt.P[0, 0]), r6(tgt.P[1, 1])],
                             'p_miss': None if ti is None else r6(asc['p_miss'][ti]),
                             'assign': [] if ti is None else
                             [{'members': [f"{m['camera_id']}:{m['detection_id']}" for m in o['members']],
                               'p': r6(asc['p_assign'][ti][j])} for j, o in enumerate(obs) if asc['p_assign'][ti][j] > 1e-6]}
        out['others'] = [{'id': t.tid, 'q': r6(t.q), 'mu': [r6(t.mu[0]), r6(t.mu[1])]} for t in self.tracks if t.tid != self.target]
        out['unexplained'] = [r6(u) for u in asc['p_unexplained']]
        out['assign_all'] = [[r6(x) for x in row] for row in asc['p_assign']]
        return out


# ------------------------------------------------------------------------------------------------ pack and replay
def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class Pack:
    """The E8 pack behind its pinned MANIFEST; every read checks the bytes it returns."""

    def __init__(self, root: Path):
        self.root = Path(root)
        raw = (self.root / 'MANIFEST.sha256').read_bytes()
        if sha_bytes(raw) != PACK_MANIFEST_SHA:
            raise SystemExit('A1_PACK_MANIFEST_PIN_MISMATCH')
        self.files = {rel.strip().lstrip('*'): want for want, rel in (ln.split(maxsplit=1) for ln in raw.decode().splitlines() if ln.strip())}

    def read(self, rel: str) -> bytes:
        if rel not in self.files:
            raise SystemExit(f'PACK_FILE_NOT_IN_MANIFEST {rel}')
        raw = (self.root / rel).read_bytes()
        if sha_bytes(raw) != self.files[rel]:
            raise SystemExit(f'A1_PACK_FILE_SHA_MISMATCH {rel}')
        return raw


def first_acquire(b1_rows: list[dict]):
    for r in b1_rows:
        for e in r.get('events') or []:
            if e.get('type') == 'ACQUIRE':
                return r['tick'], list(r['tracking']['est_xy'])
    return None


def replay_case(rows: list[dict], cameras: list[str], graph: dict, acquire, p: dict = PARAMS, *, exclusive: bool = True):
    tr = N1Tracker(cameras, graph, acquire, p, exclusive=exclusive)
    out_rows, beliefs = [], []
    for r in rows:
        row, belief = tr.step(r['tick'], r['cands'], r['dets'])
        out_rows.append(row)
        beliefs.append(belief)
    return out_rows, beliefs


def load(pack: Pack) -> dict:
    cases = json.loads(pack.read('part2/cases.json'))
    graph_raw = B1_GRAPH.read_bytes()
    if not sha_bytes(graph_raw).startswith(B1_GRAPH_SHA):
        raise SystemExit('A1_GRAPH_PIN_MISMATCH')
    return {'cases': cases, 'graph': json.loads(graph_raw),
            'ticks': {c: [json.loads(x) for x in pack.read(m['ticks']).decode().splitlines() if x.strip()] for c, m in cases.items()},
            'b1': {c: json.loads(pack.read(m['b1_frozen']))['rows'] for c, m in cases.items()}}


def run_all(inp: dict, p: dict = PARAMS, *, exclusive: bool = True) -> dict:
    out = {}
    for cid, meta in sorted(inp['cases'].items()):
        rows, beliefs = replay_case(inp['ticks'][cid], meta['cameras'], inp['graph'], first_acquire(inp['b1'][cid]), p,
                                    exclusive=exclusive)
        out[cid] = {'rows': rows, 'beliefs': beliefs}
    return out


def dump_bytes(doc) -> bytes:
    return json.dumps(doc, sort_keys=True, allow_nan=False, separators=(',', ':')).encode()


def quality_check(inp: dict, widths: tuple = (500, 5000)) -> dict:
    """Computation quality (no GT, no accuracy): at every tick of the exact run, the target's marginals under beam search of each
    width against the exact ones; the largest absolute difference and the ticks on which the show / not-show decision at tau_show
    would flip."""
    out = {w: {'ticks': 0, 'max_abs_diff': 0.0, 'flips': 0, 'ticks_with_diff_gt_0.01': 0} for w in widths}
    for cid, meta in sorted(inp['cases'].items()):
        tr = N1Tracker(meta['cameras'], inp['graph'], first_acquire(inp['b1'][cid]), shadow=widths)
        for r in inp['ticks'][cid]:
            tr.step(r['tick'], r['cands'], r['dets'])
        for e in tr.shadow_log:
            o = out[e['beam_width']]
            o['ticks'] += 1
            o['max_abs_diff'] = max(o['max_abs_diff'], e['max_abs_diff'])
            o['flips'] += e['flip']
            o['ticks_with_diff_gt_0.01'] += e['max_abs_diff'] > 0.01
    return {str(w): {k: (round(v, 6) if isinstance(v, float) else v) for k, v in d.items()} for w, d in out.items()}


# ------------------------------------------------------------------------------------------------ entry A (format gate)
def finite_xy(v) -> bool:
    return isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) and math.isfinite(x) for x in v)


def check_format(rows: list[dict], b1_rows: list[dict], tick_rows: list[dict], cameras: list[str], beliefs: list[dict],
                 p: dict = PARAMS) -> list[str]:
    """Gates A2-A7 for one case; returns the failures (empty = pass). Looks at structure only, never at accuracy."""
    bad = []
    if [r['tick'] for r in rows] != [r['tick'] for r in tick_rows]:
        return ['A2_TICKS_DIFFER']
    for r, b1, tk in zip(rows, b1_rows, tick_rows):
        if set(r) != set(b1) or set(r['tracking']) != set(b1['tracking']):
            bad.append(f"A3_KEYS tick {r['tick']}")
            continue
        tr = r['tracking']
        if tr['state'] not in STATES or not isinstance(tr['lost_ticks'], int):
            bad.append(f"A3_STATE tick {r['tick']}")
        if tr['active_cam'] is not None and tr['active_cam'] not in cameras:
            bad.append(f"A4_ACTIVE_CAM tick {r['tick']}")
        if tr['est_xy'] is not None and not finite_xy(tr['est_xy']):
            bad.append(f"A4_EST_XY tick {r['tick']}")
        if tr['box'] is not None:
            boxes = [d['bbox'] for d in tk['dets'].get(tr['active_cam'], [])]
            if not any(list(map(float, b)) == tr['box'] for b in boxes):
                bad.append(f"A4_BOX tick {r['tick']}")
        if len(set(r['ranking'])) != len(r['ranking']) or not set(r['ranking']) <= set(cameras):
            bad.append(f"A4_RANKING tick {r['tick']}")
        if not {e['type'] for e in r['events']} <= {'ACQUIRE', 'SWITCH'}:
            bad.append(f"A4_EVENTS tick {r['tick']}")
        if tr['state'] == 'TRACKING' and (tr['lost_ticks'] == 0) != (tr['box'] is not None):
            bad.append(f"A5_DISPLAY tick {r['tick']}")
    prev_lost = None
    for r in rows:
        tr = r['tracking']
        if tr['state'] == 'SEARCHING':
            continue
        if tr['box'] is not None:
            if tr['lost_ticks'] != 0:
                bad.append(f"A5_SHOWN_LOST_TICKS tick {r['tick']}")
        elif tr['lost_ticks'] != (prev_lost or 0) + 1:
            bad.append(f"A5_LOST_COUNT tick {r['tick']}")
        if tr['box'] is None and (tr['state'] == 'LOST') != (tr['lost_ticks'] >= p['lost_after_ticks']):
            bad.append(f"A5_LOST_STATE tick {r['tick']}")
        prev_lost = tr['lost_ticks']
    acq_b1, acq_n1 = first_acquire(b1_rows), first_acquire(rows)
    if (acq_b1 is None) != (acq_n1 is None) or (acq_b1 and acq_b1[0] != acq_n1[0]):
        bad.append('A6_ACQUIRE_DIFFERS')
    if acq_n1 is None:
        bad += [f"A6_SEARCHING tick {r['tick']}" for r in rows if r['tracking']['state'] != 'SEARCHING']
    else:
        bad += [f"A6_BEFORE_ACQUIRE tick {r['tick']}" for r in rows if r['tick'] < acq_n1[0] and r['tracking']['state'] != 'SEARCHING']
    for b in beliefs:
        t = b['target']
        if t is not None:
            if not 0 <= t['q'] <= 1 or min(t['var']) < 0:
                bad.append(f"A7_BELIEF tick {b['tick']}")
            if t['p_miss'] is not None and abs(t['p_miss'] + sum(a['p'] for a in t['assign']) - 1) > 1e-4:
                bad.append(f"A7_TARGET_SUM tick {b['tick']}")
        for row in b['assign_all']:
            if row and sum(row) > 1 + 1e-4:
                bad.append(f"A7_ROW_SUM tick {b['tick']}")
        for j in range(b['n_observations']):
            if sum(row[j] for row in b['assign_all']) > 1 + 1e-4:
                bad.append(f"A7_EXCLUSION tick {b['tick']}")
    return bad


def entry_a(inp: dict, out_dir: Path | None, report_path: Path | None, *, quality: bool = False) -> dict:
    first, second = run_all(inp), run_all(inp)
    failures, n_rows, per_case, truncated, comps = {}, 0, {}, 0, {'max_component_obs': 0, 'beam_fallback_ticks': 0, 'ticks': 0}
    for cid, meta in sorted(inp['cases'].items()):
        bad = check_format(first[cid]['rows'], inp['b1'][cid], inp['ticks'][cid], meta['cameras'], first[cid]['beliefs'])
        if len(first[cid]['rows']) != len(inp['b1'][cid]):
            bad.append('A2_ROW_COUNT')
        if bad:
            failures[cid] = bad[:5]
        n_rows += len(first[cid]['rows'])
        truncated += sum(b['beam_truncated'] for b in first[cid]['beliefs'])
        comps['max_component_obs'] = max([comps['max_component_obs']] + [b['max_component_obs'] for b in first[cid]['beliefs']])
        per_case[cid] = {'rows': len(first[cid]['rows']), 'rows_sha256': sha_bytes(dump_bytes(first[cid]['rows'])),
                         'belief_sha256': sha_bytes(dump_bytes(first[cid]['beliefs']))}
    deterministic = dump_bytes(first) == dump_bytes(second)
    gates = {'A1_pack_pinned': True, 'A2_A7_format_failures': failures, 'A8_deterministic': deterministic,
             'A9_gt_read': False}
    passed = not failures and deterministic
    report = {'schema': SCHEMA, 'entry': 'A', 'identity': 'UNCONFIRMED', 'gt_read': False, 'passed': passed, 'cases': len(per_case),
              'rows': n_rows, 'beam_truncated_ticks': truncated, 'solver': {'exact_max_obs': EXACT_MAX_OBS, 'prune_ratio': PRUNE_RATIO,
              'max_component_obs': comps['max_component_obs']},
              'computation_quality': quality_check(inp) if quality else None, 'gates': gates, 'parameters': PARAMS, 'per_case': per_case,
              'code_sha256': {f: sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}, 'pack_manifest_sha256': PACK_MANIFEST_SHA,
              'note': 'format gate only: no display rate, no state distribution, no comparison with B1 (TRACKER_N1_20261130.md §6)'}
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        for cid, doc in first.items():
            (out_dir / f'{cid}.n1.json').write_bytes(dump_bytes({'schema': SCHEMA, 'case_id': cid, 'identity': 'UNCONFIRMED', **doc}))
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, sort_keys=True, indent=1, allow_nan=False) + '\n')
    return report


ARMS = {'N1': {}, 'N1-nox': {'exclusive': False}, 'N1-tau0.4': {'tau_show': 0.4}, 'N1-tau0.6': {'tau_show': 0.6}}


def write_arms(inp: dict, out_dir: Path) -> dict:
    """Entry B, inference step: the rows of the main arm and of the description-only arms (no scoring, no GT). The scorer
    (``tracker_n1_eval.py``) reads these files; their SHA-256 are in the returned report."""
    report = {'schema': SCHEMA, 'entry': 'B-infer', 'identity': 'UNCONFIRMED', 'gt_read': False,
              'code_sha256': {f: sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}, 'parameters': PARAMS, 'arms': {}}
    for arm, spec in ARMS.items():
        p = dict(PARAMS, **{k: v for k, v in spec.items() if k != 'exclusive'})
        res = run_all(inp, p, exclusive=spec.get('exclusive', True))
        report['arms'][arm] = {}
        for cid, doc in res.items():
            raw = dump_bytes({'schema': SCHEMA, 'case_id': cid, 'arm': arm, 'identity': 'UNCONFIRMED', 'rows': doc['rows'],
                              'beams_truncated_ticks': sum(b['beam_truncated'] for b in doc['beliefs'])})
            (out_dir / arm).mkdir(parents=True, exist_ok=True)
            (out_dir / arm / f'{cid}.rows.json').write_bytes(raw)
            report['arms'][arm][cid] = {'sha256': sha_bytes(raw), 'beam_truncated_ticks': sum(b['beam_truncated'] for b in doc['beliefs']),
                                         'ticks': len(doc['rows'])}
        if arm == 'N1':
            for cid, doc in res.items():
                (out_dir / arm / f'{cid}.beliefs.json').write_bytes(dump_bytes(doc['beliefs']))
    (out_dir / 'arms_report.json').write_text(json.dumps(report, sort_keys=True, indent=1, allow_nan=False) + '\n')
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--entry', choices=['A', 'arms'], required=True,
                    help='A = output-format gate (no accuracy numbers); arms = entry B inference step (rows only; scoring is tracker_n1_eval.py)')
    ap.add_argument('--pack', type=Path, required=True, help='e8-pack-20261128/pack')
    ap.add_argument('--out', type=Path, help='directory for the per-case N1 rows and beliefs (LOCAL)')
    ap.add_argument('--quality', action='store_true', help='also run the beam 500 / 5000 vs exact computation-quality check (slow)')
    ap.add_argument('--report', type=Path, default=ROOT / 'docs/evaluation/tracker_n1_20261130/entry_a.json')
    a = ap.parse_args(argv)
    code = {f: sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}
    if a.entry == 'arms':
        report = write_arms(load(Pack(a.pack)), a.out)
        print(json.dumps({arm: sum(c['beam_truncated_ticks'] for c in cs.values()) for arm, cs in report['arms'].items()}))
        return 0
    report = entry_a(load(Pack(a.pack)), a.out, a.report, quality=a.quality)
    if code != {f: sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    print(json.dumps({k: report[k] for k in ('passed', 'cases', 'rows', 'gates')}, indent=1, sort_keys=True))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
