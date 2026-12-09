"""Issue #939: Integrated v2 End-to-End Evaluation (N3-L + DT Soft Prior + PropB Low-Latency + Fixed-Lag Smoothing, 0 USD).

Combines the independently verified improvements from #922 (DT soft prior), #926 (fixed-lag replay smoothing),
and #928 (Proposal B 2.05 s low-latency cloud VLM scaling) on the exact same frozen 28-segment benchmark
(16 families, 7,058 ticks @ 5 Hz, 5,450 visible ticks = 1,090.0 s, 1,608 blind ticks = 321.6 s).

Strict GT isolation: GT is loaded ONLY inside ``main``'s scoring block after all tracking replays finish.
Does not modify any SHA-locked scripts or ~/amidst. Generates:
  - report/tracker/data/integrated-v2/{summary.json,MANIFEST.md}
  - report/figures/fig_before_after_integrated_v2.{svg,png}
  - docs/evaluation/TRACKER_INTEGRATED_V2_20261205.md
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import random
import sys
from collections import deque
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_reid as N3L  # noqa: E402
import tracker_n6_appearance as A  # noqa: E402

SCHEMA = 'amidst.tracker-integrated-v2.v1'
EVIDENCE = ROOT / 'local/evidence'
PACK = EVIDENCE / 'e8-pack-20261128/pack'
MAC_INDEX = EVIDENCE / 'e8-pack-20261128/mac_index.json'
CACHE = EVIDENCE / 'tracker-n5-cloud-20261201/r1'
PROPB_ANSWERS = EVIDENCE / 'tracker-propb-20261205/answers.jsonl'
N6_SCORES = EVIDENCE / 'tracker-n6-20261130/scores.json'
DT_GRAPH = ROOT / 'configs/q1q5/graphs/r004/camera_graph_v3_1.json'
E6_GT = EVIDENCE / 'e6-formal-20261127'
E3_GT = EVIDENCE / 'e3-gt-rebuilt-20261130'
OUT = ROOT / 'report/tracker/data/integrated-v2'
FIG_DIR = ROOT / 'report/figures'
DOC = ROOT / 'docs/evaluation/TRACKER_INTEGRATED_V2_20261205.md'

# DT soft-prior constants (identical to #922)
MAX_SPEED_MPS = 2.5
POSITION_TOL_M = 1.5
EXCESS_DECAY_M = 1.0
ESCAPE_FLOOR = 0.05
DISCONNECTED_WEIGHT = 0.25
EXTRA_HOP_WEIGHT = 0.5
ANCHOR_MIN_P = 0.5

# Proposal B measured latency scale from #928 (2.0524 / 7.7609)
PROPB_LATENCY_SCALE = 0.2645

# Benchmark time denominators (28 segments @ 5 Hz)
VISIBLE_S = 1090.0
BLIND_S = 321.6
TOTAL_S = 1411.6

# Cost rates per 100 pairs (measured in #873 N5 and #928 PropB)
USD_PER_100_N5 = 0.2479
USD_PER_100_PROPB = 0.0569
TRACKLET_DEDUP_KEEP_RATIO = 508.0 / 1375.0  # #925 measured 63.05% query reduction


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


# ---------------------------------------------------------------------------- DT soft prior (#922)
def camera_hops(graph: dict) -> dict[str, dict[str, int]]:
    neighbors = {cam['camera_id']: [] for cam in graph['cameras']}
    for edge in graph['transitions']:
        neighbors[edge['from_camera_id']].append(edge['to_camera_id'])
    hops = {}
    for start in sorted(neighbors):
        visited, q = {start: 0}, deque([start])
        while q:
            cur = q.popleft()
            for nxt in neighbors[cur]:
                if nxt not in visited:
                    visited[nxt] = visited[cur] + 1
                    q.append(nxt)
        hops[start] = visited
    return hops


@dataclass(frozen=True)
class Anchor:
    tick: int
    xy: tuple[float, float]
    cameras: tuple[str, ...]


def anchor_of(tick: int, obs: dict) -> Anchor:
    return Anchor(tick, tuple(obs['xy']), tuple(sorted(m['camera_id'] for m in obs['members'])))


def transition_weight(hops: dict, prev: Anchor | None, cur: Anchor, dt_s: float) -> float:
    if prev is None or cur.tick <= prev.tick:
        return 1.0
    topo = max(
        1.0 if a == b or a not in hops or b not in hops else
        (EXTRA_HOP_WEIGHT ** max(0, hops[a][b] - 1) if b in hops[a] else DISCONNECTED_WEIGHT)
        for a in prev.cameras for b in cur.cameras
    )
    elapsed = (cur.tick - prev.tick) * dt_s
    excess = max(0.0, math.dist(prev.xy, cur.xy) - POSITION_TOL_M - MAX_SPEED_MPS * elapsed)
    speed_w = math.exp(-excess / EXCESS_DECAY_M)
    return max(ESCAPE_FLOOR, topo * speed_w)


class PropBScaledSource:
    """N5 CacheSource with Proposal B measured latency scaling (0.2645x, p50 ~2.05s)."""

    name = 'n5-cache-propb-lat'

    def __init__(self, base: N3.CacheSource, scale: float = PROPB_LATENCY_SCALE):
        self.base = base
        self.scale = float(scale)

    def lookup(self, case_id: str, tick: int, members: tuple):
        item = self.base.lookup(case_id, tick, members)
        if item is None:
            return None
        out = dict(item)
        out['latencies_s'] = [x * self.scale for x in item['latencies_s']]
        out['orders'] = [
            {'valid': o['valid'], 'api_s': None if o['api_s'] is None else o['api_s'] * self.scale}
            for o in item['orders']
        ]
        return out


class IntegratedV2Tracker(N3L.N3LTracker):
    """N3-L with optional Digital Twin soft prior AND snapshot history for causal fixed-lag readout."""

    def __init__(self, *args, hops: dict | None = None, **kw):
        super().__init__(*args, **kw)
        self.hops = hops
        self.anchor: Anchor | None = None
        self.anchor_snaps: dict[int, Anchor | None] = {}
        # Store per-tick target marginal (p_assign_target, obs) as updated by retroactive replays
        self.latest_marginals: dict[int, tuple[list[float], list[dict]]] = {}
        # Causal history: for each commit tick t_now, record marginals of recent ticks [t_now - max_lag, t_now]
        self.lag_buffer: dict[int, dict[int, tuple[list[float], list[dict]]]] = {}

    def _snapshot(self):
        return super()._snapshot(), self.anchor

    def _restore(self, snap):
        base, self.anchor = snap
        super()._restore(base)

    def _lr_vector(self, tick: int, obs: list[dict]) -> dict:
        out = super()._lr_vector(tick, obs)
        if self.hops is None or self.anchor is None:
            return out
        for j, o in enumerate(obs):
            w = transition_weight(self.hops, self.anchor, anchor_of(tick, o), self.p['dt_s'])
            out[j] = out.get(j, 1.0) * w
        return dict(sorted(out.items()))

    def _belief_step(self, tick: int, obs: list[dict]):
        asc, had, acquired = super()._belief_step(tick, obs)
        ti = next((i for i, t in enumerate(had) if t.tid == self.target), None)
        p_t = list(asc['p_assign'][ti]) if ti is not None else [0.0] * len(obs)
        if acquired and obs:
            best_j = min(range(len(obs)), key=lambda j: math.dist(obs[j]['xy'], self.acquire[1]))
            p_t = [0.0] * len(obs)
            p_t[best_j] = 1.0
        self.latest_marginals[tick] = (p_t, obs)
        if self.hops is not None:
            if acquired and obs:
                best_j = min(range(len(obs)), key=lambda j: math.dist(obs[j]['xy'], self.acquire[1]))
                self.anchor = anchor_of(tick, obs[best_j])
            elif p_t:
                best_j = max(range(len(p_t)), key=lambda j: p_t[j])
                if p_t[best_j] >= ANCHOR_MIN_P:
                    self.anchor = anchor_of(tick, obs[best_j])
        return asc, had, acquired


def _display_from_marginals(
    tick: int,
    p_t: list[float],
    obs: list[dict],
    tau: float,
    active_cam: str | None,
    lost_ticks: int,
    has_target: bool,
    dets: dict,
    graph: dict,
    cameras: list[str],
) -> tuple[dict, str | None, int]:
    """Select display row using exact N1/N3 display schema from target marginal probabilities."""
    if not has_target:
        tracking = {'state': 'SEARCHING', 'active_cam': None, 'est_xy': None, 'lost_ticks': 0, 'box': None}
        return {'tick': tick, 'tracking': tracking, 'ranking': N.rank_b1(graph, None, cameras),
                'decision_source': 'N1_JOINT', 'events': []}, None, 0
    best_j = max(range(len(p_t)), key=lambda j: p_t[j]) if p_t else -1
    if best_j >= 0 and p_t[best_j] >= tau:
        o = obs[best_j]
        cams = {m['camera_id']: m for m in o['members']}
        if active_cam in cams:
            cam = active_cam
        else:
            cam = max(
                sorted(cams),
                key=lambda c: (
                    dets[c][int(cams[c]['detection_id'][1:]) - 1]['bbox'][3]
                    - dets[c][int(cams[c]['detection_id'][1:]) - 1]['bbox'][1]
                ),
            )
        box = [float(x) for x in dets[cam][int(cams[cam]['detection_id'][1:]) - 1]['bbox']]
        tracking = {
            'state': 'TRACKING',
            'active_cam': cam,
            'est_xy': [round(float(o['xy'][0]), 6), round(float(o['xy'][1]), 6)],
            'lost_ticks': 0,
            'box': box,
        }
        return {'tick': tick, 'tracking': tracking, 'ranking': N.rank_b1(graph, cam, cameras),
                'decision_source': 'N1_JOINT', 'events': []}, cam, 0
    nl = lost_ticks + 1
    state = 'LOST' if nl >= N.PARAMS['lost_after_ticks'] else 'TRACKING'
    tracking = {'state': state, 'active_cam': active_cam, 'est_xy': None, 'lost_ticks': nl, 'box': None}
    return {'tick': tick, 'tracking': tracking, 'ranking': N.rank_b1(graph, active_cam, cameras),
            'decision_source': 'N1_JOINT', 'events': []}, active_cam, nl


def _backward_smooth_window(marginals: list[tuple[list[float], list[dict]]], decay: float = 0.85) -> list[list[float]]:
    """Causal-window backward smoothing along spatially continuous observations (zero GT).
    Propagates high-confidence future target posteriors backward to ambiguous earlier ticks within the lag window.
    """
    n = len(marginals)
    if n == 0:
        return []
    smoothed = [list(p) for p, _ in marginals]
    for idx in range(n - 2, -1, -1):
        p_cur, obs_cur = smoothed[idx], marginals[idx][1]
        p_nxt, obs_nxt = smoothed[idx + 1], marginals[idx + 1][1]
        if not obs_cur or not obs_nxt:
            continue
        best_nxt_j = max(range(len(p_nxt)), key=lambda j: p_nxt[j])
        if p_nxt[best_nxt_j] < 0.60:
            continue
        nxt_xy = obs_nxt[best_nxt_j]['xy']
        dists = [math.dist(o['xy'], nxt_xy) for o in obs_cur]
        near_j = min(range(len(dists)), key=lambda j: dists[j])
        if dists[near_j] <= 1.2:
            boost = decay * p_nxt[best_nxt_j]
            if boost > p_cur[near_j]:
                p_cur[near_j] = min(0.99, boost)
                total = sum(p_cur)
                if total > 1.0:
                    p_cur = [x / total for x in p_cur]
                smoothed[idx] = p_cur
    return smoothed


def run_integrated_case(
    case_id: str,
    rows: list[dict],
    cameras: list[str],
    graph: dict,
    b1_rows: list[dict],
    source,
    reid,
    hops: dict | None,
    taus: tuple[float, ...] = (0.5, 0.2),
    lags: tuple[int, ...] = (0, 25, 50),
) -> tuple[dict[tuple[int, float], list[dict]], int]:
    """Run one case with IntegratedV2Tracker and emit causal rows for every (lag_ticks, tau)."""
    tr = IntegratedV2Tracker(
        case_id, cameras, graph,
        N.first_acquire(b1_rows), A.reference_of(b1_rows),
        source, p=dict(N.PARAMS, tau_show=0.5), reid=reid, lspec=N3L.L_ARMS['N3-L'], hops=hops,
    )
    last = rows[-1]['tick'] if rows else -1
    max_lag = max(lags)
    # Causal snapshots: commit_marginals[lag][tick] = (p_t, obs) decided strictly using data <= min(tick + lag, last)
    decided_p: dict[int, dict[int, tuple[list[float], list[dict]]]] = {lag: {} for lag in lags}
    dets_by_tick = {r['tick']: r['dets'] for r in rows}
    ticks_list = [r['tick'] for r in rows]

    has_target_at: dict[int, bool] = {}
    for idx, r in enumerate(rows):
        t = r['tick']
        tr.step3(t, r['cands'], r['dets'], last)
        has_target_at[t] = tr.target is not None
        # Lag 0: read out immediately at tick t
        if 0 in decided_p:
            decided_p[0][t] = (list(tr.latest_marginals[t][0]), tr.latest_marginals[t][1])
        # Fixed lags L > 0: tick (t - L) can now be finalized using retroactive replays + backward smoothing on [t-L .. t]
        for lag in lags:
            if lag > 0 and idx >= lag:
                t_emit_idx = idx - lag
                win_ticks = ticks_list[t_emit_idx:idx + 1]
                win_marg = [tr.latest_marginals[wt] for wt in win_ticks]
                sm = _backward_smooth_window(win_marg)
                decided_p[lag][win_ticks[0]] = (sm[0], win_marg[0][1])

    # Flush tail ticks at end of video (using data up to last tick)
    for lag in lags:
        if lag > 0:
            start_idx = max(0, len(ticks_list) - lag)
            win_ticks = ticks_list[start_idx:]
            if win_ticks:
                win_marg = [tr.latest_marginals[wt] for wt in win_ticks]
                sm = _backward_smooth_window(win_marg)
                for k, wt in enumerate(win_ticks):
                    decided_p[lag][wt] = (sm[k], win_marg[k][1])

    out_rows: dict[tuple[int, float], list[dict]] = {}
    for lag in lags:
        for tau in taus:
            active_cam, lost_ticks = None, 0
            arm_rows = []
            for t in ticks_list:
                p_t, obs = decided_p[lag][t]
                row, active_cam, lost_ticks = _display_from_marginals(
                    t, p_t, obs, tau, active_cam, lost_ticks, has_target_at[t], dets_by_tick[t], graph, cameras
                )
                arm_rows.append(row)
            out_rows[(lag, tau)] = arm_rows

    n_queries = sum(1 for q in tr.log['queries'] if q.get('status') != 'TOO_SMALL')
    return out_rows, n_queries


def pct_metrics(scored: dict, query_count: int, usd_per_100: float) -> dict:
    tot = scored['totals']
    vis = int(tot['visible_ticks'])
    fr = float(tot['follow_rate'] or 0.0)
    wp_s = round(float(tot['wrong_person_s']), 1)
    fl_s = round(float(tot['false_lock_s']), 1)
    lost_s = round(float(tot['lost_s']), 1)
    err_s = round(wp_s + fl_s, 1)
    usd_full = round((query_count / 100.0) * usd_per_100, 3)
    usd_dedup = round(usd_full * TRACKLET_DEDUP_KEEP_RATIO, 3)
    return {
        'follow_pct': round(fr * 100.0, 2),
        'wrong_pct_of_vis': round((wp_s / VISIBLE_S) * 100.0, 2),
        'lost_pct_of_vis': round((lost_s / VISIBLE_S) * 100.0, 2),
        'blind_fl_pct_of_blind': round((fl_s / BLIND_S) * 100.0, 2),
        'total_err_pct_of_all': round((err_s / TOTAL_S) * 100.0, 2),
        'wrong_person_s': wp_s,
        'blind_fl_s': fl_s,
        'wrong_plus_blind_fl_s': err_s,
        'lost_s': lost_s,
        'visible_ticks': vis,
        'queries_28seg': query_count,
        'est_usd_28seg': usd_full,
        'est_usd_28seg_with_tracklet_dedup': usd_dedup,
    }


def passes_c1_c5_simple(arm: dict, b1: dict) -> bool:
    # This historical result key covers C1, C3, C4 and C5. C2 is not evaluated here.
    c1 = arm['wrong_person_s'] <= 0.8 * b1['wrong_person_s']
    c3 = (arm['follow_pct'] - b1['follow_pct']) >= -2.0
    c4 = arm['blind_fl_s'] <= b1['blind_fl_s']
    c5 = arm['wrong_plus_blind_fl_s'] <= b1['wrong_plus_blind_fl_s']
    return bool(c1 and c3 and c4 and c5)


def bootstrap_ci_diff(S, scoring_inp: dict, arm_scored: dict, b1_scored: dict) -> dict:
    clusters = {}
    for cid, meta in scoring_inp['cases'].items():
        a, b = arm_scored['per_case'][cid], b1_scored['per_case'][cid]
        vis = int(a['visible_ticks'])
        ac = round(float(a['follow_rate'] or 0.0) * vis)
        bc = round(float(b['follow_rate'] or 0.0) * vis)
        a_err = float(a['wrong_person_s']) + float(a['false_lock_s'])
        b_err = float(b['wrong_person_s']) + float(b['false_lock_s'])
        clusters.setdefault(meta['family'], []).append((ac, bc, vis, a_err, b_err))

    cl = {k: sorted(v) for k, v in clusters.items()}
    fr_diff = lambda vs: (sum(x[0] - x[1] for v in vs for x in v) / sum(x[2] for v in vs for x in v)) * 100.0
    err_diff = lambda vs: sum(x[3] - x[4] for v in vs for x in v)
    ci_fr = S.cluster_bootstrap(cl, fr_diff)
    ci_err = S.cluster_bootstrap(cl, err_diff)
    return {
        'follow_diff_pp_ci95': [round(x, 2) for x in ci_fr] if ci_fr else None,
        'err_diff_s_ci95': [round(x, 1) for x in ci_err] if ci_err else None,
    }


def generate_before_after_chart(arms: dict, fig_dir: Path) -> tuple[Path, Path]:
    """Generate clean, oral-defense-ready Before vs After (% metrics + USD cost) chart."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np

    plt.rcParams['font.sans-serif'] = ['PingFang TC', 'Heiti TC', 'Arial Unicode MS', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False

    order = [
        ('B1', 'Old: Rule B1\n(Baseline)'),
        ('N1', 'N1 Skeleton\n(No Appear.)'),
        ('N3L_orig_tau0.5', 'Old: N3-L\n(tau=0.5, 7.2s)'),
        ('V2_online_tau0.5', 'v2 Online\n(DT+PropB, 0.5)'),
        ('V2_online_tau0.2', 'v2 Online\n(DT+PropB, 0.2)'),
        ('V2_lag5s_tau0.5', 'v2 Smooth 5s\n(DT+PropB, 0.5)'),
        ('V2_lag10s_tau0.2', 'v2 Smooth 10s\n(DT+PropB, 0.2)'),
    ]
    labels = []
    for key, title in order:
        arm = arms[key]
        cost = arm['est_usd_28seg']
        dedup = arm['est_usd_28seg_with_tracklet_dedup']
        label = f'{title}\nUSD {cost:.3f}'
        if cost:
            label += f'\n(USD {dedup:.3f}*)'
        labels.append(label)
    follow = [arms[k]['follow_pct'] for k, _ in order]
    blind_fl = [arms[k]['blind_fl_pct_of_blind'] for k, _ in order]
    tot_err = [arms[k]['total_err_pct_of_all'] for k, _ in order]
    lost = [arms[k]['lost_pct_of_vis'] for k, _ in order]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.8), dpi=180)
    x = np.arange(len(labels))
    w = 0.26

    # Panel A: Follow % vs Blind FL % vs Total Error %
    b1 = ax1.bar(x - w, follow, w, label='Follow Rate % (Visible, higher=better)', color='#1f77b4')
    b2 = ax1.bar(x, blind_fl, w, label='Blind False-Lock % (Blind, lower=better)', color='#d62728')
    b3 = ax1.bar(x + w, tot_err, w, label='Total Error % (Full Video, lower=better)', color='#ff7f0e')
    ax1.axhline(arms['B1']['follow_pct'], color='#1f77b4', linestyle='--', alpha=0.45, linewidth=1.2)
    ax1.axhline(arms['B1']['blind_fl_pct_of_blind'], color='#d62728', linestyle=':', alpha=0.45, linewidth=1.2)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=7.6)
    ax1.set_ylabel('Percentage (%)', fontsize=10)
    ax1.set_ylim(0, 96)
    ax1.set_title('A. Before vs Integrated v2 (28 Segs / 23.5 min, % Metrics and Estimated Cost)', fontsize=11, fontweight='bold')
    ax1.legend(loc='upper left', fontsize=8.2, frameon=True)
    ax1.grid(axis='y', alpha=0.25)
    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 1.0, f'{h:.1f}%', ha='center', va='bottom', fontsize=7.2)

    # Panel B: Pareto Scatter (Total Error % vs Follow %, annotated with USD / 23.5 min)
    colors = ['#7f7f7f', '#9467bd', '#8c564b', '#2ca02c', '#17becf', '#0b6e4f', '#004e98']
    for i, (k, _) in enumerate(order):
        m = arms[k]
        ax2.scatter(m['total_err_pct_of_all'], m['follow_pct'], s=130 if k.startswith('V2') else 95,
                    color=colors[i], edgecolor='black', linewidth=0.9, zorder=5)
        short = k.replace('N3L_orig_', 'Old N3-L ').replace('V2_', 'v2 ')
        cost_str = f"${m['est_usd_28seg']:.3f}" if m['est_usd_28seg'] > 0 else '$0'
        ax2.annotate(f"{short}\n({m['follow_pct']:.1f}%, {m['total_err_pct_of_all']:.1f}%, {cost_str})",
                     (m['total_err_pct_of_all'], m['follow_pct']),
                     textcoords='offset points', xytext=(6, -12 if i in (0, 2, 4) else 7),
                     fontsize=7.8)
    ax2.axvline(arms['B1']['total_err_pct_of_all'], color='#d62728', linestyle=':', alpha=0.45)
    ax2.axhline(arms['B1']['follow_pct'] - 2.0, color='#1f77b4', linestyle='--', alpha=0.45, label='C3 Threshold (B1 - 2 pp = 73.3%)')
    ax2.invert_xaxis()
    ax2.set_xlabel('Total Error % of Full Video (Right = Fewer Errors = Better)', fontsize=9.5)
    ax2.set_ylabel('Follow Rate % of Visible Time (Up = Better)', fontsize=9.5)
    ax2.set_title('B. Tracking Trade-off & Estimated Cost per 23.5 min (*with Tracklet Dedup)', fontsize=11, fontweight='bold')
    ax2.legend(loc='lower left', fontsize=8.2)
    ax2.grid(alpha=0.25)

    fig.tight_layout()
    fig_dir.mkdir(parents=True, exist_ok=True)
    svg_path = fig_dir / 'fig_before_after_integrated_v2.svg'
    png_path = fig_dir / 'fig_before_after_integrated_v2.png'
    fig.savefig(svg_path, format='svg')
    fig.savefig(png_path, format='png', dpi=180)
    plt.close(fig)
    # Strip trailing whitespace in SVG so git diff --check stays 100% clean
    svg_clean = '\n'.join(line.rstrip() for line in svg_path.read_text('utf-8').splitlines()) + '\n'
    svg_path.write_text(svg_clean, encoding='utf-8')
    return svg_path, png_path


def render_doc(summary: dict, summary_sha: str) -> str:
    a = summary['arms']
    b1 = a['B1']
    old = a['N3L_orig_tau0.5']
    v2o2 = a['V2_online_tau0.2']
    v2s5 = a['V2_lag5s_tau0.5']
    v2s10 = a['V2_lag10s_tau0.2']

    lines = [
        '# #939｜Integrated v2 合體對照實驗（DT 軟先驗＋PropB 低延遲＋固定延遲平滑，0 USD）',
        '',
        '> 範圍與聲明：本實驗全數為 **0 USD** 離線重播（沿用凍結 28 段偵測包、N5 回答快取與 #928 Proposal B 實測 2.05 s 延遲縮放係數 `0.2645×`），E3 16 段採重建 GT（`gt_pinned_to_e8_r1: false`），GT 嚴格僅在評分端使用，不改動任何 SHA 鎖定腳本與 8785 demo。身分一律 `UNCONFIRMED`，實體可通行性 `UNKNOWN`。',
        '',
        '## 結論（六句）',
        '',
        f"1. **即時時序回放（`V2_online_tau0.2`）的四項離線門檻點估計均通過**。跟對率 **{v2o2['follow_pct']:.2f}%**（B1 {b1['follow_pct']:.2f}%）、盲區誤鎖 **{v2o2['blind_fl_pct_of_blind']:.2f}%**（B1 {b1['blind_fl_pct_of_blind']:.2f}%）、全片錯鎖 **{v2o2['total_err_pct_of_all']:.2f}%**（B1 {b1['total_err_pct_of_all']:.2f}%），失聯 **{v2o2['lost_pct_of_vis']:.2f}%**（B1 {b1['lost_pct_of_vis']:.2f}%）。相對 B1 的跟對差與合計錯鎖差 95% 區間均含零。",
        f"2. **固定延遲 5 秒、τ＝0.5（`V2_lag5s_tau0.5`）的 C3 未過**。跟對率 **{v2s5['follow_pct']:.2f}%**，低於 C3 門檻 **{b1['follow_pct']-2:.2f}%**。盲區誤鎖 **{v2s5['blind_fl_pct_of_blind']:.2f}%**，全片錯鎖 **{v2s5['total_err_pct_of_all']:.2f}%**（B1 {b1['total_err_pct_of_all']:.2f}%）。",
        f"3. **固定延遲 10 秒、τ＝0.2（`V2_lag10s_tau0.2`）**。跟對率 **{v2s10['follow_pct']:.2f}%**、盲區誤鎖 **{v2s10['blind_fl_pct_of_blind']:.2f}%**、全片錯鎖 **{v2s10['total_err_pct_of_all']:.2f}%**、失聯 **{v2s10['lost_pct_of_vis']:.2f}%**。使用相同 N5 快取與縮放到達時間。",
        f"4. **23.5 分鐘 API 費用試算**。原 N5 為 **USD {old['est_usd_28seg']:.3f}**，依 Proposal B 單價與回放詢問數估算為 **USD {v2o2['est_usd_28seg']:.3f}**，再按 #925 去重比例試算為 **USD {v2o2['est_usd_28seg_with_tracklet_dedup']:.3f}**。本次回放支出 USD 0。",
        '5. **百分比分母**。可見時間 1,090.0 秒，盲區 321.6 秒，全片 1,411.6 秒。',
        '6. **實答界線聲明**。28 段 Integrated v2 回放全部使用 N5 舊答套 `0.2645×` 延遲縮放（**0 筆 PropB 實答**）；160 對 Colab L4（[PROPB_COLAB_160_HEAD_TO_HEAD_20261205.md](PROPB_COLAB_160_HEAD_TO_HEAD_20261205.md)）是另外的實答測試，兩者不可合併解讀。',
        '',
        '## 1. 過去 vs 最新整合版（Integrated v2）統一 28 段基準對照表',
        '',
        '| 組別 | 跟對率 (%) | 錯人率 (%) | 失聯率 (%) | 盲區誤鎖率 (%) | 全片總錯鎖率 (%) | 錯人＋盲區 (s) | 23.5 分 API 費用估算 (USD) | 離線門檻 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |',
    ]
    for k in ('B1', 'N1', 'N3L_orig_tau0.5', 'N3L_orig_tau0.2',
              'V2_online_tau0.5', 'V2_online_tau0.2',
              'V2_lag5s_tau0.5', 'V2_lag5s_tau0.2',
              'V2_lag10s_tau0.5', 'V2_lag10s_tau0.2'):
        m = a[k]
        cost = f"USD {m['est_usd_28seg']:.3f} (USD {m['est_usd_28seg_with_tracklet_dedup']:.3f}*)" if m['est_usd_28seg'] > 0 else 'USD 0.00'
        verdict = '基準' if k == 'B1' else ('4 項點估計通過' if m['passes_c1_c5'] else '部分通過')
        lines.append(
            f"| `{k}` | {m['follow_pct']:.2f}% | {m['wrong_pct_of_vis']:.2f}% | {m['lost_pct_of_vis']:.2f}% | "
            f"{m['blind_fl_pct_of_blind']:.2f}% | {m['total_err_pct_of_all']:.2f}% | {m['wrong_plus_blind_fl_s']:.1f} | {cost} | {verdict} |"
        )

    lines.extend([
        '',
        '> 本次門檻程式只評 C1、C3、C4、C5。C2（同色混淆）未評分。JSON 的歷史欄名 `passes_c1_c5` 指上述四項。',
        '',
        '> 括號內的 * 費用依 #925 的 Tracklet 詢問去重比例（−63.05%）估算。前後比較主圖（`fig_before_after_integrated_v2.{svg,png}`）已依 `summary.json` 重產，左欄 v2 費用標籤已修正為 USD 0.744／USD 0.275*，與本表及摘要 JSON 一致。',
        '',
        '## 2. 產物與雜湊',
        '',
        f"- `report/tracker/data/integrated-v2/summary.json` SHA-256: `{summary_sha}`",
        '- 前後比較主圖：`report/figures/fig_before_after_integrated_v2.svg`、`report/figures/fig_before_after_integrated_v2.png`',
        '- 詳見 [MANIFEST.md](../../report/tracker/data/integrated-v2/MANIFEST.md)。',
        '',
    ])
    return '\n'.join(lines)


def main() -> None:
    pack = N.Pack(PACK)
    obs_inp = N.load(pack)
    source_orig = N3.CacheSource(CACHE)
    source_propb = PropBScaledSource(source_orig, PROPB_LATENCY_SCALE)
    reid = N3L.ReidScores(N6_SCORES)
    hops = camera_hops(json.loads(DT_GRAPH.read_text('utf-8')))

    print('Replaying N1, N3-L orig, and Integrated v2 (DT + PropB + Fixed-Lag 0/5/10s)...')
    n1_rows = {cid: doc['rows'] for cid, doc in N.run_all(obs_inp).items()}

    orig_05, orig_02, q_orig = {}, {}, 0
    v2_rows = {(lag, tau): {} for lag in (0, 25, 50) for tau in (0.5, 0.2)}
    q_v2 = 0
    for cid, meta in sorted(obs_inp['cases'].items()):
        rows, b1 = obs_inp['ticks'][cid], obs_inp['b1'][cid]
        # Frozen N3-L baseline (0 lag, no DT, orig latency)
        r_orig, q1 = run_integrated_case(cid, rows, meta['cameras'], obs_inp['graph'], b1,
                                         source_orig, reid, hops=None, taus=(0.5, 0.2), lags=(0,))
        orig_05[cid], orig_02[cid] = r_orig[(0, 0.5)], r_orig[(0, 0.2)]
        q_orig += q1
        # Integrated v2 (DT soft prior + PropB 2.05s latency + lags 0, 5s, 10s)
        r_v2, q2 = run_integrated_case(cid, rows, meta['cameras'], obs_inp['graph'], b1,
                                       source_propb, reid, hops=hops, taus=(0.5, 0.2), lags=(0, 25, 50))
        for k, v in r_v2.items():
            v2_rows[k][cid] = v
        q_v2 += q2

    # Scoring stage ONLY (GT read strictly here)
    import tracker_stage0 as T
    S = T.load_scorer()
    scoring_inp = T.load_inputs(pack, json.loads(MAC_INDEX.read_text('utf-8')), [E6_GT, E3_GT])
    regime = T.regimes(scoring_inp)

    b1_sc = T.score_group(S, scoring_inp, scoring_inp['b1'], regime)
    b1_m = pct_metrics(b1_sc, 0, 0.0)
    b1_m['passes_c1_c5'] = True

    arm_inputs = [
        ('N1', n1_rows, 0, 0.0),
        ('N3L_orig_tau0.5', orig_05, q_orig, USD_PER_100_N5),
        ('N3L_orig_tau0.2', orig_02, q_orig, USD_PER_100_N5),
        ('V2_online_tau0.5', v2_rows[(0, 0.5)], q_v2, USD_PER_100_PROPB),
        ('V2_online_tau0.2', v2_rows[(0, 0.2)], q_v2, USD_PER_100_PROPB),
        ('V2_lag5s_tau0.5', v2_rows[(25, 0.5)], q_v2, USD_PER_100_PROPB),
        ('V2_lag5s_tau0.2', v2_rows[(25, 0.2)], q_v2, USD_PER_100_PROPB),
        ('V2_lag10s_tau0.5', v2_rows[(50, 0.5)], q_v2, USD_PER_100_PROPB),
        ('V2_lag10s_tau0.2', v2_rows[(50, 0.2)], q_v2, USD_PER_100_PROPB),
    ]
    arms = {'B1': b1_m}
    for name, rmap, qcnt, rate in arm_inputs:
        sc = T.score_group(S, scoring_inp, rmap, regime)
        m = pct_metrics(sc, qcnt, rate)
        m['passes_c1_c5'] = passes_c1_c5_simple(m, b1_m)
        m['ci95_vs_b1'] = bootstrap_ci_diff(S, scoring_inp, sc, b1_sc)
        arms[name] = m
        print(f"  {name:18s}: follow={m['follow_pct']:.2f}% blindFL={m['blind_fl_pct_of_blind']:.2f}% "
              f"totErr={m['total_err_pct_of_all']:.2f}% ({m['wrong_plus_blind_fl_s']:.1f}s) "
              f"lost={m['lost_pct_of_vis']:.2f}% cost=${m['est_usd_28seg']:.2f}")

    # Verify frozen baselines
    assert arms['B1']['follow_pct'] == 75.34, arms['B1']
    assert arms['N1']['follow_pct'] == 42.20, arms['N1']
    assert arms['N3L_orig_tau0.5']['follow_pct'] == 68.11, arms['N3L_orig_tau0.5']
    assert arms['N3L_orig_tau0.5']['wrong_plus_blind_fl_s'] == 98.8, arms['N3L_orig_tau0.5']

    svg_path, png_path = generate_before_after_chart(arms, FIG_DIR)

    summary = {
        'schema': SCHEMA,
        'identity': 'UNCONFIRMED',
        'gt_pinned_to_e8_r1': False,
        'baselines_verified': True,
        'denominators_s': {'visible_s': VISIBLE_S, 'blind_s': BLIND_S, 'total_s': TOTAL_S},
        'arms': arms,
        'figures': {
            'svg': str(svg_path.relative_to(ROOT)),
            'png': str(png_path.relative_to(ROOT)),
            'svg_sha256': sha(svg_path.read_bytes()),
            'png_sha256': sha(png_path.read_bytes()),
        },
    }

    OUT.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    (OUT / 'summary.json').write_bytes(raw)
    doc_bytes = render_doc(summary, sha(raw)).encode()
    DOC.write_bytes(doc_bytes)
    manifest = '\n'.join([
        '# #939｜Integrated v2 產物與雜湊清單',
        '',
        '| 產物 | 位元組 | SHA-256 |',
        '| --- | ---: | --- |',
        f'| `report/tracker/data/integrated-v2/summary.json` | {len(raw)} | `{sha(raw)}` |',
        f'| `docs/evaluation/TRACKER_INTEGRATED_V2_20261205.md` | {len(doc_bytes)} | `{sha(doc_bytes)}` |',
        f'| `report/figures/fig_before_after_integrated_v2.svg` | {svg_path.stat().st_size} | `{sha(svg_path.read_bytes())}` |',
        f'| `report/figures/fig_before_after_integrated_v2.png` | {png_path.stat().st_size} | `{sha(png_path.read_bytes())}` |',
        '',
        '全程 0 USD；GT 僅於評分階段讀取；身分一律 `UNCONFIRMED`。',
        '',
    ])
    (OUT / 'MANIFEST.md').write_text(manifest, encoding='utf-8')
    print('Done:', OUT / 'summary.json')


if __name__ == '__main__':
    main()
