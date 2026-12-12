"""#926: Offline Backward / Fixed-Lag Smoothing Comparison on N3-L (Real-time vs Non-real-time Upper Bound, 0 USD).

Strict GT isolation:
- The inference functions and classes (``transition_matrix``, ``emission_vector``, ``backward_smooth_window``,
  ``SmoothingN3LTracker``, ``rows_from_posteriors``, ``run_case_smoothing``, ``run_inference_all``)
  never read Ground Truth, import no scoring module, and make 0 paid API calls.
- All N1, N3, N5, and N6 parameters are frozen; no parameters are fitted or tuned here.

Arms evaluated at tau_show in {0.5, 0.2} on all 28 segments (and Post-Acquisition 26-case slice t >= t_seed):
  - N3-L-online        : lag L = 0 ticks (reproduces frozen N3-L online bit-for-bit at tau=0.5)
  - N3-L-lag2s         : fixed-lag replay + backward smoothing, L = 10 ticks (2.0 s)
  - N3-L-lag5s         : fixed-lag replay + backward smoothing, L = 25 ticks (5.0 s)
  - N3-L-lag10s        : fixed-lag replay + backward smoothing, L = 50 ticks (10.0 s)
  - N3-L-offline-fb-meas: full-sequence HMM alpha-beta backward smoothing on measured-latency N3-L (L = infinity limit)
  - N3-L-0lat-fwd      : 0 cloud arrival lag, forward filter only (0-lag forward reference; also alters 1 Hz query stream)
  - N3-L-offline-fb    : 0 cloud arrival lag + full-sequence HMM alpha-beta backward smoothing (0-lag offline upper bound)

Usage:
  PYTHONPATH=src python scripts/evaluation/tracker_offline_smoothing.py \
    --pack local/evidence/e8-pack-20261128/pack \
    --mac-index local/evidence/e8-pack-20261128/mac_index.json \
    --gt-dir local/evidence/e6-formal-20261127 \
    --gt-dir local/evidence/e3-gt-rebuilt-20261130 \
    --f4-report local/evidence/f4-658-20261122/report.json \
    --n5-run local/evidence/tracker-n5-cloud-20261201/r1 \
    --reid local/evidence/tracker-n6-20261130/scores.json \
    --n3l-arms-report report/tracker/data/n3-l/arms_report.json \
    --out report/tracker/data/offline-smoothing
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_reid as L  # noqa: E402
import tracker_n6_appearance as A  # noqa: E402

SCHEMA = 'amidst.tracker-offline-smoothing.v1'
LAGS_TICKS = (10, 25, 50)   # 2 s, 5 s, 10 s at 5 Hz (dt = 0.2 s)
TAUS = (0.5, 0.2)
N3L_ARMS_REPORT_SHA = '2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13'
FROZEN_N3L_FOLLOW_RATE = 0.6811
FROZEN_N3L_ERR_S = 98.8
FROZEN_B1_FOLLOW_RATE = 0.7534
FROZEN_B1_ERR_S = 247.4

INFERENCE_CODE_FILES = (
    'scripts/evaluation/tracker_offline_smoothing.py',
) + L.CODE_FILES


# ------------------------------------------------------------------------------------------------
# INFERENCE SIDE (gt_read: false — zero GT, zero scoring imports, zero paid calls)
# ------------------------------------------------------------------------------------------------

def transition_matrix(obs_u: list[dict], obs_next: list[dict], tgt_color: str, p: dict = N.PARAMS) -> np.ndarray:
    """Row-normalized HMM transition matrix A_u of shape (M_u + 1, M_{u+1} + 1).

    States 0..M-1 are the world observations at that tick; state M is MISS (UNLOCALIZED).
    Uses only frozen N1 physical motion, persistence, detection, color, and re-entry parameters.
    """
    mu_n, mn_n = len(obs_u), len(obs_next)
    mat = np.zeros((mu_n + 1, mn_n + 1), dtype=np.float64)
    F, Q = N.motion(p)
    P_step = F @ N.initial_cov(p) @ F.T + Q
    q_stay = math.exp(-p['kappa_per_s'] * p['dt_s'])
    miss_w = q_stay * (1.0 - p['p_d']) + (1.0 - q_stay)
    rho_in = p['reentry_per_tick'] / p['floor_area_m2']
    lam_u = p['lambda_u_per_m2']

    for s, ou in enumerate(obs_u):
        mu_s = np.array([ou['xy'][0], ou['xy'][1], 0.0, 0.0], dtype=np.float64)
        for sp, on in enumerate(obs_next):
            dens, _, _ = N.density(on['xy'], mu_s, P_step, p)
            c = N.color_factor(ou['color'], on['color'], p)
            mat[s, sp] = (q_stay * p['p_d'] * dens * c + (1.0 - q_stay) * rho_in * c) / lam_u
        mat[s, mn_n] = miss_w
        row_sum = float(mat[s].sum())
        if row_sum > 0.0:
            mat[s] /= row_sum
        else:
            mat[s, mn_n] = 1.0

    # MISS -> next state: physical re-entry rate p['reentry_per_tick'] split across observations
    if mn_n == 0:
        mat[mu_n, 0] = 1.0
    else:
        c_vals = np.array([N.color_factor(tgt_color, on['color'], p) for on in obs_next], dtype=np.float64)
        p_re = p['reentry_per_tick']
        same_mask = c_vals >= 1.0 - 1e-12
        if np.any(same_mask):
            obs_probs = p_re * (c_vals / float(c_vals.sum()))
        else:
            obs_probs = np.full(mn_n, p_re * p['color_mismatch'] / mn_n, dtype=np.float64)
        mat[mu_n, :mn_n] = obs_probs
        mat[mu_n, mn_n] = max(0.0, 1.0 - float(obs_probs.sum()))
        mat[mu_n] /= float(mat[mu_n].sum())
    return mat


def emission_vector(n_obs: int, lr_vec: dict[int, float] | None, alpha_pow: float = N3.N3_PARAMS['alpha']) -> np.ndarray:
    """Emission likelihood vector E_u of length n_obs + 1 (E[MISS] = 1.0)."""
    e = np.ones(n_obs + 1, dtype=np.float64)
    if lr_vec:
        for j, v in lr_vec.items():
            if 0 <= j < n_obs and v != 1.0:
                e[j] = float(v) ** alpha_pow
    return e


def backward_smooth_window(
    alphas: list[np.ndarray],
    lrs: list[dict[int, float]],
    obs_list: list[list[dict]],
    tgt_colors: list[str],
    p: dict = N.PARAMS,
    alpha_pow: float = N3.N3_PARAMS['alpha'],
    trans_cache: dict[tuple[int, int, str], np.ndarray] | None = None,
    tick_indices: list[int] | None = None,
    return_all: bool = False,
) -> list[np.ndarray] | np.ndarray:
    """HMM alpha-beta backward smoothing over a contiguous window of ticks [0..K-1].

    Given forward filtered posteriors ``alphas[k]`` (each summing to 1.0), effective appearance LRs ``lrs[k]``,
    and observations ``obs_list[k]`` for k = 0..K-1:
      - beta[K-1] = 1
      - beta[k] proportional to A_k @ (E_{k+1} * beta[k+1])
      - gamma[k] = normalize(alphas[k] * beta[k])
    If ``return_all`` is False, returns only ``gamma[0]`` (used for fixed-lag smoothing at tick t).
    If ``return_all`` is True, returns the full list ``[gamma[0], ..., gamma[K-1]]``.
    """
    K = len(alphas)
    if K == 0:
        return [] if return_all else np.array([], dtype=np.float64)
    if any(a is None for a in alphas):
        raise ValueError('backward_smooth_window requires non-None alphas over a contiguous window')
    if tick_indices is not None and (
        len(tick_indices) != K
        or any(tick_indices[k + 1] != tick_indices[k] + 1 for k in range(K - 1))
    ):
        raise ValueError('backward_smooth_window requires contiguous tick_indices matching alphas')
    betas = [None] * K
    betas[K - 1] = np.ones(len(alphas[K - 1]), dtype=np.float64)
    for k in range(K - 2, -1, -1):
        cache_key = (
            (tick_indices[k], tick_indices[k + 1], tgt_colors[k])
            if (trans_cache is not None and tick_indices is not None)
            else None
        )
        if cache_key is not None and cache_key in trans_cache:
            A_k = trans_cache[cache_key]
        else:
            A_k = transition_matrix(obs_list[k], obs_list[k + 1], tgt_colors[k], p)
            if cache_key is not None:
                trans_cache[cache_key] = A_k
        E_next = emission_vector(len(obs_list[k + 1]), lrs[k + 1], alpha_pow)
        b = A_k @ (E_next * betas[k + 1])
        b_sum = float(b.sum())
        if b_sum > 0.0 and math.isfinite(b_sum):
            b /= b_sum
        else:
            b = np.ones(len(alphas[k]), dtype=np.float64)
        betas[k] = b

    def _combine(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        g = a * b
        s = float(g.sum())
        if s > 0.0 and math.isfinite(s):
            return g / s
        a_s = float(a.sum())
        return (a / a_s) if a_s > 0.0 else np.full_like(a, 1.0 / len(a))

    if not return_all:
        return _combine(alphas[0], betas[0])
    return [_combine(alphas[k], betas[k]) for k in range(K)]


class SmoothingN3LTracker(L.N3LTracker):
    """N3LTracker with non-intrusive state recording for causal fixed-lag & offline backward smoothing.

    Online behavior (belief updates, queries, replays, and returned rows) is bit-for-bit identical to
    ``tracker_n3_reid.N3LTracker``.
    """

    def __init__(self, *args, lags: tuple[int, ...] = LAGS_TICKS, **kw):
        super().__init__(*args, **kw)
        self.lags = tuple(lags)
        self._all_obs: dict[int, list[dict]] = {}
        self._latest_state: dict[int, dict] = {}
        self._trans_cache: dict[tuple[int, int, str], np.ndarray] = {}
        # lag -> {tick: {'gamma': np.ndarray | None, 'meta': dict}}
        self.lag_posteriors: dict[int, dict[int, dict]] = {lag: {} for lag in (0,) + self.lags}

    def _record_state(self, tick: int, obs: list[dict], asc: dict, had: list, acquired: bool) -> None:
        ti = next((i for i, t in enumerate(had) if t.tid == self.target), None)
        tgt_track = next((t for t in self.tracks if t.tid == self.target), None)
        tgt_mu = [float(tgt_track.mu[0]), float(tgt_track.mu[1])] if tgt_track is not None else None
        tgt_color = tgt_track.color if tgt_track is not None else 'red'
        lr_vec = dict(self._lr_vector(tick, obs))
        if acquired:
            acq_xy = self.acquire[1]
            near_obs = [(math.dist(o['xy'], acq_xy), j) for j, o in enumerate(obs)
                        if math.dist(o['xy'], acq_xy) <= N.ACQUIRE_RADIUS_M]
            alpha = np.zeros(len(obs) + 1, dtype=np.float64)
            if near_obs:
                j_acq = min(near_obs)[1]
                alpha[j_acq] = 1.0
            else:
                alpha[len(obs)] = 1.0
            self._latest_state[tick] = {
                'has_target': True, 'acquired': True, 'alpha': alpha, 'lr': lr_vec,
                'tgt_mu': tgt_mu, 'tgt_color': tgt_color,
            }
        elif ti is not None:
            alpha = np.array(list(asc['p_assign'][ti]) + [asc['p_miss'][ti]], dtype=np.float64)
            s = float(alpha.sum())
            if s > 0.0:
                alpha /= s
            else:
                alpha = np.zeros(len(obs) + 1, dtype=np.float64)
                alpha[len(obs)] = 1.0
            self._latest_state[tick] = {
                'has_target': True, 'acquired': False, 'alpha': alpha, 'lr': lr_vec,
                'tgt_mu': tgt_mu, 'tgt_color': tgt_color,
            }
        else:
            self._latest_state[tick] = {
                'has_target': self.target is not None, 'acquired': False, 'alpha': None, 'lr': lr_vec,
                'tgt_mu': tgt_mu, 'tgt_color': tgt_color,
            }

    def _belief_step(self, tick: int, obs: list[dict]):
        asc, had, acquired = super()._belief_step(tick, obs)
        self._record_state(tick, obs, asc, had, acquired)
        return asc, had, acquired

    def _emit_lag_tick(self, lag: int, t: int, horizon: int) -> None:
        st = self._latest_state.get(t)
        if st is None or not st['has_target'] or st['alpha'] is None or t not in self._all_obs:
            self.lag_posteriors[lag][t] = {
                'gamma': None,
                'has_target': False if st is None else st['has_target'],
                'acquired': False if st is None else st['acquired'],
                'tgt_mu': None if st is None else st['tgt_mu'],
            }
            return
        if lag == 0 or st['acquired'] or horizon <= t:
            self.lag_posteriors[lag][t] = {
                'gamma': st['alpha'].copy(), 'has_target': True, 'acquired': st['acquired'],
                'tgt_mu': st['tgt_mu'],
            }
            return
        ticks_w: list[int] = []
        for u in range(t, horizon + 1):
            st_u = self._latest_state.get(u)
            if (
                st_u is None
                or u not in self._all_obs
                or not st_u['has_target']
                or st_u['alpha'] is None
                or (u > t and st_u['acquired'])
            ):
                break
            ticks_w.append(u)
        if len(ticks_w) <= 1:
            self.lag_posteriors[lag][t] = {
                'gamma': st['alpha'].copy(), 'has_target': True, 'acquired': False,
                'tgt_mu': st['tgt_mu'],
            }
            return
        alphas_w = [self._latest_state[u]['alpha'] for u in ticks_w]
        lrs_w = [self._latest_state[u]['lr'] for u in ticks_w]
        obs_w = [self._all_obs[u] for u in ticks_w]
        colors_w = [self._latest_state[u]['tgt_color'] for u in ticks_w]
        gamma_t = backward_smooth_window(
            alphas_w, lrs_w, obs_w, colors_w, p=self.p, alpha_pow=self.spec['alpha'],
            trans_cache=self._trans_cache, tick_indices=ticks_w, return_all=False,
        )
        self.lag_posteriors[lag][t] = {
            'gamma': gamma_t, 'has_target': True, 'acquired': False,
            'tgt_mu': st['tgt_mu'],
        }

    def step3(self, tick: int, cands: list[dict], dets: dict, last_tick: int) -> tuple[dict, dict]:
        obs = N.merge_observations(cands, self.p)
        self._all_obs[tick] = obs
        row, belief = super().step3(tick, cands, dets, last_tick)
        # Lag 0 (online)
        self._emit_lag_tick(0, tick, tick)
        # Fixed lags L: emit tick (tick - L) using ONLY information available at horizon = tick
        for lag in self.lags:
            t_ready = tick - lag
            if t_ready >= 0:
                self._emit_lag_tick(lag, t_ready, tick)
        # At the final tick of the segment, flush the remaining tail ticks with horizon = last_tick
        if tick == last_tick:
            for lag in self.lags:
                start_tail = max(0, last_tick - lag + 1)
                for t_tail in range(start_tail, last_tick + 1):
                    if t_tail not in self.lag_posteriors[lag]:
                        self._emit_lag_tick(lag, t_tail, last_tick)
        return row, belief

    def full_sequence_smoothed(self, ticks: list[int]) -> dict[int, dict]:
        """Run full-sequence HMM alpha-beta backward smoothing per contiguous post-acquire run."""
        out: dict[int, dict] = {}
        runs: list[list[int]] = []
        current_run: list[int] = []
        for t in ticks:
            st = self._latest_state.get(t)
            if st is None or not st['has_target'] or st['alpha'] is None:
                if current_run:
                    runs.append(current_run)
                    current_run = []
                out[t] = {
                    'gamma': None,
                    'has_target': False if st is None else st['has_target'],
                    'acquired': False if st is None else st['acquired'],
                    'tgt_mu': None if st is None else st['tgt_mu'],
                }
            elif st['acquired']:
                if current_run:
                    runs.append(current_run)
                    current_run = []
                out[t] = {
                    'gamma': st['alpha'].copy(), 'has_target': True, 'acquired': True,
                    'tgt_mu': st['tgt_mu'],
                }
            elif t not in self._all_obs:
                if current_run:
                    runs.append(current_run)
                    current_run = []
                out[t] = {
                    'gamma': None, 'has_target': st['has_target'], 'acquired': False,
                    'tgt_mu': st['tgt_mu'],
                }
            else:
                if current_run and t != current_run[-1] + 1:
                    runs.append(current_run)
                    current_run = []
                current_run.append(t)
        if current_run:
            runs.append(current_run)

        for run in runs:
            if len(run) == 1:
                u = run[0]
                st = self._latest_state[u]
                out[u] = {'gamma': st['alpha'].copy(), 'has_target': True, 'acquired': False, 'tgt_mu': st['tgt_mu']}
                continue
            alphas_w = [self._latest_state[u]['alpha'] for u in run]
            lrs_w = [self._latest_state[u]['lr'] for u in run]
            obs_w = [self._all_obs[u] for u in run]
            colors_w = [self._latest_state[u]['tgt_color'] for u in run]
            gammas = backward_smooth_window(
                alphas_w, lrs_w, obs_w, colors_w, p=self.p, alpha_pow=self.spec['alpha'],
                trans_cache=self._trans_cache, tick_indices=run, return_all=True,
            )
            for u, g in zip(run, gammas):
                st = self._latest_state[u]
                out[u] = {'gamma': g, 'has_target': True, 'acquired': False, 'tgt_mu': st['tgt_mu']}
        return out


def rows_from_posteriors(
    tick_rows: list[dict],
    obs_by_tick: dict[int, list[dict]],
    posteriors: dict[int, dict],
    cameras: list[str],
    graph: dict,
    acquire,
    tau_show: float,
    p: dict = N.PARAMS,
) -> list[dict]:
    """Generate Baseline-format output rows from per-tick target posteriors using N1's exact display rules."""
    active: str | None = None
    lost = 0
    shown_once = False
    out_rows: list[dict] = []

    for r in tick_rows:
        tick = r['tick']
        dets = r['dets']
        obs = obs_by_tick[tick]
        post = posteriors[tick]
        events = []
        shown = None

        if not post['has_target']:
            tracking = {'state': 'SEARCHING', 'active_cam': None, 'est_xy': None, 'lost_ticks': 0, 'box': None}
        else:
            if post['acquired']:
                acq_xy = acquire[1]
                near_obs = [(math.dist(o['xy'], acq_xy), j) for j, o in enumerate(obs)
                            if math.dist(o['xy'], acq_xy) <= N.ACQUIRE_RADIUS_M]
                if near_obs:
                    shown = (min(near_obs)[1], 1.0)
                events.append({'tick': tick, 'type': 'ACQUIRE', 'cam': None, 'detail': {'by': 'B1_ACQUIRE'}})
            elif post['gamma'] is not None and obs:
                g = post['gamma']
                j = max(range(len(obs)), key=lambda k: (float(g[k]), -k))
                if float(g[j]) >= tau_show:
                    shown = (j, float(g[j]))

            if shown is not None:
                o = obs[shown[0]]
                cams = {m['camera_id']: m for m in o['members']}
                prev = active
                if prev in cams:
                    cam = prev
                else:
                    cam = max(
                        sorted(cams),
                        key=lambda c: (
                            dets[c][int(cams[c]['detection_id'][1:]) - 1]['bbox'][3]
                            - dets[c][int(cams[c]['detection_id'][1:]) - 1]['bbox'][1]
                        ),
                    )
                if prev is not None and cam != prev and shown_once:
                    events.append({'tick': tick, 'type': 'SWITCH', 'cam': cam, 'detail': {'from': prev, 'by': 'N1'}})
                active, lost, shown_once = cam, 0, True
                box = [float(x) for x in dets[cam][int(cams[cam]['detection_id'][1:]) - 1]['bbox']]
                tracking = {
                    'state': 'TRACKING', 'active_cam': cam,
                    'est_xy': [N.r6(o['xy'][0]), N.r6(o['xy'][1])], 'lost_ticks': 0, 'box': box,
                }
            else:
                lost += 1
                state = 'LOST' if lost >= p['lost_after_ticks'] else 'TRACKING'
                est = [N.r6(post['tgt_mu'][0]), N.r6(post['tgt_mu'][1])] if post['tgt_mu'] is not None else None
                tracking = {'state': state, 'active_cam': active, 'est_xy': est, 'lost_ticks': lost, 'box': None}

        for e in events:
            if e['type'] == 'ACQUIRE':
                e['cam'] = tracking['active_cam']
        out_rows.append({
            'tick': tick, 'tracking': tracking,
            'ranking': N.rank_b1(graph, active, cameras),
            'decision_source': 'N1_JOINT', 'events': events,
        })
    return out_rows


def run_case_smoothing(
    case_id: str,
    tick_rows: list[dict],
    cameras: list[str],
    graph: dict,
    b1_rows: list[dict],
    source,
    reid,
    lags: tuple[int, ...] = LAGS_TICKS,
    taus: tuple[float, ...] = TAUS,
) -> dict:
    """Run causal online + fixed-lag smoothing AND 0-latency offline forward-backward for one case (zero GT)."""
    acquire = N.first_acquire(b1_rows)
    ref = A.reference_of(b1_rows)
    lspec = L.L_ARMS['N3-L']
    last_tick = tick_rows[-1]['tick'] if tick_rows else -1
    ticks = [r['tick'] for r in tick_rows]

    # 1. Single causal forward pass (measured cloud latency) -> Online (L=0) + Fixed-Lag L in {10, 25, 50}
    tr_meas = SmoothingN3LTracker(
        case_id, cameras, graph, acquire, ref, source, spec={}, reid=reid, lspec=lspec, lags=lags,
    )
    online_direct_rows = []
    for r in tick_rows:
        row, _ = tr_meas.step3(r['tick'], r['cands'], r['dets'], last_tick)
        online_direct_rows.append(row)

    # 2. Single 0-latency forward pass (all valid cached cloud answers at t_a = t_e) -> 0lat-fwd + Offline-FB
    tr_0lat = SmoothingN3LTracker(
        case_id, cameras, graph, acquire, ref, source, spec={'latency': 'zero'}, reid=reid, lspec=lspec, lags=(),
    )
    for r in tick_rows:
        tr_0lat.step3(r['tick'], r['cands'], r['dets'], last_tick)
    offline_fb_meas_post = tr_meas.full_sequence_smoothed(ticks)
    offline_fb_post = tr_0lat.full_sequence_smoothed(ticks)

    posteriors_by_method = {
        'N3-L-online': tr_meas.lag_posteriors[0],
        **{f'N3-L-lag{int(round(lag * N.PARAMS["dt_s"]))}s': tr_meas.lag_posteriors[lag] for lag in lags},
        'N3-L-offline-fb-meas': offline_fb_meas_post,
        'N3-L-0lat-fwd': tr_0lat.lag_posteriors[0],
        'N3-L-offline-fb': offline_fb_post,
    }
    obs_map = {
        'N3-L-online': tr_meas._all_obs,
        **{f'N3-L-lag{int(round(lag * N.PARAMS["dt_s"]))}s': tr_meas._all_obs for lag in lags},
        'N3-L-offline-fb-meas': tr_meas._all_obs,
        'N3-L-0lat-fwd': tr_0lat._all_obs,
        'N3-L-offline-fb': tr_0lat._all_obs,
    }

    rows_by_arm: dict[str, list[dict]] = {}
    for method, post in posteriors_by_method.items():
        for tau in taus:
            arm = f'{method}|tau={tau:.1f}'
            rows_by_arm[arm] = rows_from_posteriors(
                tick_rows, obs_map[method], post, cameras, graph, acquire, tau_show=tau,
            )

    return {
        'online_direct_rows': online_direct_rows,
        'rows_by_arm': rows_by_arm,
        'queries_measured': len(tr_meas.log['queries']),
        'queries_0lat': len(tr_0lat.log['queries']),
        'replays_measured': tr_meas.log['replays'],
    }


def run_inference_all(
    n_inp: dict,
    source,
    reid,
    lags: tuple[int, ...] = LAGS_TICKS,
    taus: tuple[float, ...] = TAUS,
) -> tuple[dict[str, dict[str, list[dict]]], dict[str, list[dict]], dict]:
    """Run all smoothing arms on every case of ``n_inp`` (zero GT)."""
    rows_by_arm: dict[str, dict[str, list[dict]]] = {}
    online_direct: dict[str, list[dict]] = {}
    diag = {'queries_measured': 0, 'queries_0lat': 0, 'replays_measured': 0}

    for cid, meta in sorted(n_inp['cases'].items()):
        res = run_case_smoothing(
            cid, n_inp['ticks'][cid], meta['cameras'], n_inp['graph'], n_inp['b1'][cid],
            source, reid, lags=lags, taus=taus,
        )
        online_direct[cid] = res['online_direct_rows']
        diag['queries_measured'] += res['queries_measured']
        diag['queries_0lat'] += res['queries_0lat']
        diag['replays_measured'] += res['replays_measured']
        for arm, rows in res['rows_by_arm'].items():
            rows_by_arm.setdefault(arm, {})[cid] = rows
    return rows_by_arm, online_direct, diag


# ------------------------------------------------------------------------------------------------
# SCORING SIDE (GT read only inside main / evaluate_smoothing)
# ------------------------------------------------------------------------------------------------

def _bootstrap_comparison(S, inp: dict, arm_ticks: dict, base_ticks: dict, case_ids: list[str]) -> dict:
    """16-family cluster bootstrap 95% CIs for follow_rate diff and (wrong + false_lock) seconds diff."""
    clusters: dict[str, list] = {}
    for cid in case_ids:
        fam = inp['cases'][cid]['family']
        a, b = arm_ticks[cid], base_ticks[cid]
        if a['visible'] != b['visible']:
            raise SystemExit(f'VISIBLE_TICKS_DIFFER {cid}')
        clusters.setdefault(fam, []).append((
            a['correct'] - b['correct'],
            a['visible'],
            (a['wrong'] + a['false_lock']) - (b['wrong'] + b['false_lock']),
            a['wrong'] - b['wrong'],
            a['false_lock'] - b['false_lock'],
        ))
    cl = {k: sorted(v) for k, v in clusters.items()}

    def rate_diff(vs):
        num = sum(x[0] for v in vs for x in v)
        den = sum(x[1] for v in vs for x in v)
        return num / den if den else None

    def err_diff_s(vs):
        return sum(x[2] for v in vs for x in v) * 0.2

    pt_rate = rate_diff(list(cl.values()))
    ci_rate = S.cluster_bootstrap(cl, rate_diff)
    pt_err = err_diff_s(list(cl.values()))
    ci_err = S.cluster_bootstrap(cl, err_diff_s)
    return {
        'n_families': len(cl),
        'n_cases': len(case_ids),
        'follow_rate_diff': None if pt_rate is None else round(pt_rate, 6),
        'follow_rate_diff_pp': None if pt_rate is None else round(pt_rate * 100.0, 2),
        'follow_rate_diff_ci95': None if ci_rate is None else [round(x, 6) for x in ci_rate],
        'follow_rate_diff_ci95_pp': None if ci_rate is None else [round(x * 100.0, 2) for x in ci_rate],
        'wrong_plus_fl_diff_s': round(pt_err, 1),
        'wrong_plus_fl_diff_ci95_s': None if ci_err is None else [round(x, 1) for x in ci_err],
        'wrong_diff_s': round(sum(x[3] for v in cl.values() for x in v) * 0.2, 1),
        'false_lock_diff_s': round(sum(x[4] for v in cl.values() for x in v) * 0.2, 1),
    }


def _slice_counts(S, classes_by_case: dict, acq_ticks: dict[str, int | None], post_acq_only: bool) -> dict[str, dict]:
    """Per-case tick counts for either all 28 cases or the 26 acquired cases with tick >= t_seed."""
    per_case: dict[str, dict] = {}
    for cid, cls_map in sorted(classes_by_case.items()):
        t_seed = acq_ticks[cid]
        if post_acq_only and t_seed is None:
            continue
        c = Counter()
        for tick, cls in cls_map.items():
            if post_acq_only and tick < t_seed:
                continue
            if cls in S.VISIBLE_CLASSES:
                c['visible'] += 1
            if cls == 'CORRECT':
                c['correct'] += 1
            elif cls in ('WRONG_PERSON', 'WRONG_CAMERA'):
                c['wrong'] += 1
            elif cls == 'FALSE_LOCK':
                c['false_lock'] += 1
            elif cls == 'LOST':
                c['lost'] += 1
        per_case[cid] = {
            'visible': int(c['visible']),
            'correct': int(c['correct']),
            'wrong': int(c['wrong']),
            'false_lock': int(c['false_lock']),
            'lost': int(c['lost']),
        }
    return per_case


def _aggregate_counts(per_case: dict[str, dict]) -> dict:
    tot = Counter()
    for d in per_case.values():
        tot.update(d)
    vis = int(tot['visible'])
    cor = int(tot['correct'])
    w = int(tot['wrong'])
    fl = int(tot['false_lock'])
    lost = int(tot['lost'])
    return {
        'n_cases': len(per_case),
        'visible_ticks': vis,
        'correct_ticks': cor,
        'wrong_ticks': w,
        'false_lock_ticks': fl,
        'lost_ticks': lost,
        'follow_rate': round(cor / vis, 4) if vis else None,
        'follow_rate_pct': round(100.0 * cor / vis, 2) if vis else None,
        'wrong_s': round(w * 0.2, 1),
        'false_lock_s': round(fl * 0.2, 1),
        'wrong_plus_false_lock_s': round((w + fl) * 0.2, 1),
        'lost_s': round(lost * 0.2, 1),
    }


def _sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--gt-dir', type=Path, action='append', required=True)
    ap.add_argument('--f4-report', type=Path, required=True)
    ap.add_argument('--n5-run', type=Path, required=True)
    ap.add_argument('--reid', type=Path, required=True)
    ap.add_argument('--n3l-arms-report', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)

    # Import scoring modules ONLY inside main() (scoring side)
    import tracker_n1_eval as N1E  # noqa: E402
    import tracker_n6_eval as E6  # noqa: E402
    import tracker_stage0 as T  # noqa: E402
    from amidst.evaluation import e8_handoff as H  # noqa: E402

    code_files = tuple(sorted(set(INFERENCE_CODE_FILES + T.CODE_FILES)))
    code_sha = {p: _sha_file(ROOT / p) for p in code_files}

    # ------------------------------------------------------------------ Stage-0 gates (G0a-G0d)
    graph = T.load_graph(T.B1_GRAPH, T.B1_GRAPH_SHA)
    idx = json.loads(T.read_pinned(a.mac_index, T.MAC_INDEX_SHA, 'G0A_PIN_MISMATCH'))
    pack_scored = T.PinnedPack(a.pack, T.PACK_MANIFEST_SHA)
    n_files = pack_scored.verify_all()
    S = T.load_scorer()
    inp = T.load_inputs(pack_scored, idx, a.gt_dir)
    gt_set = T.check_gt_set(inp)
    T.check_tick_coverage(inp)
    rebuilt = sorted(c for c, s in inp['gt_source_by_case'].items() if s == 'rebuilt')
    b1_repro_rows, _ = T.replay_arm(S, inp, graph, None, None)
    if not all(H.b1_reproduced(b1_repro_rows[c], inp['b1'][c])['ok'] for c in sorted(inp['cases'])):
        raise SystemExit('G0B_B1_NOT_REPRODUCED')
    regime_of = T.regimes(inp)
    b1_scored = T.score_group(S, inp, inp['b1'], regime_of)
    got_b1 = {k: b1_scored['totals'][k] for k in T.E8_B1}
    if got_b1 != T.E8_B1:
        raise SystemExit(f'G0C_B1_TOTALS_DIFFER {got_b1} != {T.E8_B1}')
    f4_doc = json.loads(T.read_pinned(a.f4_report, T.F4_REPORT_SHA, 'G0D_F4_REPORT_PIN_MISMATCH'))
    compared, bad = T.f4_case_differences(b1_scored['per_case'], f4_doc)
    if bad or compared != len(rebuilt):
        raise SystemExit(f'G0D_E3_CASES_DIFFER compared {compared} of {len(rebuilt)}: {bad}')
    b1_counts = E6.error_counts(S, inp, inp['b1'], b1_scored['classes'])
    b1_err_s = T.seconds(b1_counts['total']['wrong'] + b1_counts['total']['false_lock'])
    if b1_scored['totals']['follow_rate'] != FROZEN_B1_FOLLOW_RATE or b1_err_s != FROZEN_B1_ERR_S:
        raise SystemExit(f'B1_BASELINE_MISMATCH {b1_scored["totals"]["follow_rate"]} / {b1_err_s}')

    # ------------------------------------------------------------------ Inference (zero GT)
    n_inp = N.load(N.Pack(a.pack))
    cache = N3.CacheSource(a.n5_run)
    reid = L.ReidScores(a.reid)
    rows_by_arm, online_direct, inf_diag = run_inference_all(n_inp, cache, reid, lags=LAGS_TICKS, taus=TAUS)

    # ------------------------------------------------------------------ Gate check: exact frozen N3-L reproduction
    n3l_report_raw = T.read_pinned(a.n3l_arms_report, N3L_ARMS_REPORT_SHA, 'N3L_ARMS_REPORT_PIN_MISMATCH')
    n3l_report = json.loads(n3l_report_raw)
    ref_cases = n3l_report['arms']['N3-L']['cases']
    online_tau05 = rows_by_arm['N3-L-online|tau=0.5']
    for cid in sorted(inp['cases']):
        # 1. Direct N3LTracker rows match frozen N3-L arms_report SHA-256 bit-for-bit
        raw_direct = N.dump_bytes({
            'schema': L.SCHEMA, 'case_id': cid, 'arm': 'N3-L', 'identity': 'UNCONFIRMED',
            'rows': online_direct[cid],
        })
        if hashlib.sha256(raw_direct).hexdigest() != ref_cases[cid]['sha256']:
            raise SystemExit(f'GATE_N3L_DIRECT_SHA_MISMATCH {cid}')
        # 2. Posterior-formatted lag=0 tau=0.5 rows match online_direct bit-for-bit
        if N.dump_bytes(online_tau05[cid]) != N.dump_bytes(online_direct[cid]):
            raise SystemExit(f'GATE_N3L_POSTERIOR_FORMAT_MISMATCH {cid}')

    # ------------------------------------------------------------------ Scoring (all 28 + post-acq 26)
    acq_ticks = {cid: (acq[0] if (acq := N.first_acquire(inp['b1'][cid])) is not None else None)
                 for cid in sorted(inp['cases'])}
    all_28_ids = sorted(inp['cases'])
    post_26_ids = sorted(cid for cid, t_seed in acq_ticks.items() if t_seed is not None)

    b1_28_ticks = _slice_counts(S, b1_scored['classes'], acq_ticks, post_acq_only=False)
    b1_26_ticks = _slice_counts(S, b1_scored['classes'], acq_ticks, post_acq_only=True)

    scored_arms: dict[str, dict] = {}
    ticks_28_by_arm: dict[str, dict] = {}
    ticks_26_by_arm: dict[str, dict] = {}

    for arm in sorted(rows_by_arm):
        sc = T.score_group(S, inp, rows_by_arm[arm], regime_of)
        t28 = _slice_counts(S, sc['classes'], acq_ticks, post_acq_only=False)
        t26 = _slice_counts(S, sc['classes'], acq_ticks, post_acq_only=True)
        ec = E6.error_counts(S, inp, rows_by_arm[arm], sc['classes'])
        ticks_28_by_arm[arm] = t28
        ticks_26_by_arm[arm] = t26
        scored_arms[arm] = {
            'all_28': _aggregate_counts(t28),
            'post_acq_26': _aggregate_counts(t26),
            'verdict_vs_b1': N1E.verdict(ec['total'], b1_counts['total']),
        }

    # Verify frozen N3-L online (tau=0.5) metrics match 68.11% / 98.8 s exactly
    n3l_05_28 = scored_arms['N3-L-online|tau=0.5']['all_28']
    if (n3l_05_28['follow_rate'] != FROZEN_N3L_FOLLOW_RATE
            or n3l_05_28['wrong_plus_false_lock_s'] != FROZEN_N3L_ERR_S):
        raise SystemExit(
            f"GATE_N3L_METRIC_MISMATCH got {n3l_05_28['follow_rate']} / {n3l_05_28['wrong_plus_false_lock_s']} "
            f"!= {FROZEN_N3L_FOLLOW_RATE} / {FROZEN_N3L_ERR_S}"
        )

    # Bootstrap comparisons vs Online N3-L (same tau) and vs Baseline
    for arm in sorted(rows_by_arm):
        tau_str = arm.split('|tau=')[1]
        base_online = f'N3-L-online|tau={tau_str}'
        scored_arms[arm]['vs_online_n3l_all_28'] = _bootstrap_comparison(
            S, inp, ticks_28_by_arm[arm], ticks_28_by_arm[base_online], all_28_ids,
        )
        scored_arms[arm]['vs_online_n3l_post_acq_26'] = _bootstrap_comparison(
            S, inp, ticks_26_by_arm[arm], ticks_26_by_arm[base_online], post_26_ids,
        )
        scored_arms[arm]['vs_b1_all_28'] = _bootstrap_comparison(
            S, inp, ticks_28_by_arm[arm], b1_28_ticks, all_28_ids,
        )
        scored_arms[arm]['vs_b1_post_acq_26'] = _bootstrap_comparison(
            S, inp, ticks_26_by_arm[arm], b1_26_ticks, post_26_ids,
        )

    if code_sha != {p: _sha_file(ROOT / p) for p in code_files}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')

    doc = {
        'schema': SCHEMA,
        'identity': 'UNCONFIRMED',
        'exploratory': True,
        'paid_calls': 0,
        'paid_usd': 0.0,
        'gates': {
            'G0a_pack_files_verified': n_files,
            'G0b_b1_reproduced_cases': len(inp['cases']),
            'G0c_b1_totals': got_b1,
            'G0d_f4_rebuilt_cases_identical': compared,
            'n3l_online_reproduced_28_cases_sha_exact': True,
            'n3l_online_tau05_follow_rate': n3l_05_28['follow_rate'],
            'n3l_online_tau05_wrong_plus_fl_s': n3l_05_28['wrong_plus_false_lock_s'],
        },
        'inputs': {
            'pack_manifest_sha256': T.PACK_MANIFEST_SHA,
            'mac_index_sha256': T.MAC_INDEX_SHA,
            'gt_source': gt_set,
            'gt_pinned_to_e8_r1': gt_set == 'original',
            'gt_list_sha256': inp['gt_list_sha256'],
            'f4_report_sha256': T.F4_REPORT_SHA,
            'n5_cache_sha256': cache.sha256,
            'reid_sha256': reid.sha256,
            'n3l_arms_report_sha256': N3L_ARMS_REPORT_SHA,
        },
        'code_sha256': code_sha,
        'inference_diagnostics': inf_diag,
        'slices': {
            'all_28': {'n_cases': len(all_28_ids), 'n_families': len({inp['cases'][c]['family'] for c in all_28_ids})},
            'post_acq_26': {
                'n_cases': len(post_26_ids),
                'n_families': len({inp['cases'][c]['family'] for c in post_26_ids}),
                'excluded_no_acquire_cases': sorted(c for c, t in acq_ticks.items() if t is None),
            },
        },
        'b1': {
            'all_28': _aggregate_counts(b1_28_ticks),
            'post_acq_26': _aggregate_counts(b1_26_ticks),
        },
        'arms': scored_arms,
    }

    a.out.mkdir(parents=True, exist_ok=True)
    summary_path = a.out / 'summary.json'
    summary_path.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False, ensure_ascii=False) + '\n')
    print(json.dumps({
        'gates': doc['gates'],
        'b1': {'all_28': (doc['b1']['all_28']['follow_rate_pct'], doc['b1']['all_28']['wrong_plus_false_lock_s']),
               'post_acq_26': (doc['b1']['post_acq_26']['follow_rate_pct'], doc['b1']['post_acq_26']['wrong_plus_false_lock_s'])},
        'arms': {
            arm: {
                'all_28': (d['all_28']['follow_rate_pct'], d['all_28']['wrong_plus_false_lock_s']),
                'post_acq_26': (d['post_acq_26']['follow_rate_pct'], d['post_acq_26']['wrong_plus_false_lock_s']),
            }
            for arm, d in doc['arms'].items()
        },
    }, indent=1, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
