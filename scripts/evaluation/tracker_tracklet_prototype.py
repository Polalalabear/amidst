"""#925 (M3-a): Tracklet-level single-query evidence propagation + ByteTrack-style low-score box retention offline prototype.

0 USD, no paid API calls, no network, no rendering, no model inference.
Strict GT isolation:
- INFERENCE SIDE (`OnlineTrackletBuilder`, `TrackletN3LTracker`, `ByteTrackN3LTracker`, `run_inference_arm`):
  reads only the frozen E8 pack (`cands`, `dets`, `b1` first-ACQUIRE + reference), the Baseline camera graph,
  the frozen N5 answer cache (`pairs.json`, `answers.jsonl`, `apply.json`, whitelisted fields), and the
  frozen N6 inference-side re-ID scores (`scores.json`, `gt_read: false`). Never reads GT.
- SCORING SIDE (`score_arms`, `versus_n3l`, `audit_det_scores`):
  runs only after inference completes, using `tracker_stage0.score_group`, `tracker_n6_eval.error_counts`,
  and 16-family cluster bootstrap (`S.cluster_bootstrap`).

Exploratory: same 28 segments, E3 GT is rebuilt (`gt_pinned_to_e8_r1: false`), no multiple-comparison
correction. Identity stays UNCONFIRMED.

Usage:
  PYTHONPATH=src python scripts/evaluation/tracker_tracklet_prototype.py \
    --pack local/evidence/e8-pack-20261128/pack \
    --mac-index local/evidence/e8-pack-20261128/mac_index.json \
    --gt-dir local/evidence/e6-formal-20261127 \
    --gt-dir local/evidence/e3-gt-rebuilt-20261130 \
    --n5-run local/evidence/tracker-n5-cloud-20261201/r1 \
    --reid local/evidence/tracker-n6-20261130/scores.json \
    --out report/tracker/data/tracklet-prototype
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

SCHEMA = 'amidst.tracker-tracklet-prototype.v1'
CODE_FILES = (
    'scripts/evaluation/tracker_tracklet_prototype.py',
    'scripts/evaluation/tracker_n3_reid.py',
    'scripts/evaluation/tracker_n3.py',
    'scripts/evaluation/tracker_n1.py',
    'scripts/evaluation/tracker_n6_appearance.py',
)

# Frozen N3-L (tau=0.5) gate-check targets from report/tracker/data/n3-l/entry_b.json & arms_report.json
FROZEN_N3L_GATE = {
    'follow_rate': 0.6811,
    'correct_ticks': 3712,
    'visible_ticks': 5450,
    'wrong_person_s': 58.2,
    'false_lock_s': 40.6,
    'wrong_plus_false_lock_s': 98.8,
    'lost_s': 289.4,
    'questions_excluding_too_small': 1375,
}

TRACKLET_MIN_IOU = 0.35
TRACKLET_MAX_DIST_M = 1.2
TRACKLET_DECAY_PER_S = 0.85
DEDUP_MAX_AGE_TICKS = 25     # 5.0 s at 5 Hz
PERSIST_MAX_AGE_TICKS = 15   # 3.0 s at 5 Hz


# ================================================================================================
# INFERENCE SIDE (gt_read: false — never reads GT, never imports scoring modules)
# ================================================================================================
def bbox_iou(a: list[float] | tuple[float, ...], b: list[float] | tuple[float, ...]) -> float:
    """Axis-aligned 2D bounding-box IoU for [x0, y0, x1, y1]."""
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix1 - ix0), max(0.0, iy1 - iy0)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    denom = area_a + area_b - inter
    return inter / denom if denom > 0.0 else 0.0


def _det_bbox(cam: str, did: str, dets: dict, fallback_box=None) -> list[float]:
    """Exact float bbox from dets[cam][idx]['bbox'], falling back to cand['box'] if absent."""
    cam_dets = dets.get(cam) or []
    idx = int(did[1:]) - 1
    if 0 <= idx < len(cam_dets) and 'bbox' in cam_dets[idx]:
        return [float(v) for v in cam_dets[idx]['bbox']]
    return [float(v) for v in fallback_box]


class OnlineTrackletBuilder:
    """Causal, deterministic, zero-GT single-camera online tracklet builder.

    Two detections in the same camera on consecutive ticks (tick - 1 -> tick) belong to the
    same unbroken tracklet iff IoU >= min_iou AND ground_xy Euclidean distance <= max_dist_m.
    Matched 1-to-1 greedily in deterministic order (-iou, dist, prev_tid, cur_did).
    """

    def __init__(self, min_iou: float = TRACKLET_MIN_IOU, max_dist_m: float = TRACKLET_MAX_DIST_M):
        self.min_iou = float(min_iou)
        self.max_dist_m = float(max_dist_m)
        self._next_seq: dict[str, int] = {}
        self._prev_tick: int | None = None
        # cam -> {tid: (bbox, ground_xy)}
        self._active: dict[str, dict[str, tuple[list[float], list[float]]]] = {}

    def _new_tid(self, cam: str) -> str:
        seq = self._next_seq.get(cam, 0) + 1
        self._next_seq[cam] = seq
        return f'{cam}:T{seq}'

    def update(self, tick: int, cands: list[dict], dets: dict) -> dict[str, str]:
        """Advance one tick and return mapping ``"cam:did" -> tracklet_id``."""
        consecutive = self._prev_tick is not None and tick == self._prev_tick + 1
        by_cam: dict[str, list[tuple[str, list[float], list[float]]]] = {}
        for c in cands:
            xy = c.get('ground_xy')
            if xy is None:
                continue
            cam, did = c['camera_id'], c['detection_id']
            box = _det_bbox(cam, did, dets, c.get('box'))
            by_cam.setdefault(cam, []).append((did, box, [float(xy[0]), float(xy[1])]))

        mapping: dict[str, str] = {}
        next_active: dict[str, dict[str, tuple[list[float], list[float]]]] = {}

        for cam in sorted(by_cam):
            cur_list = sorted(by_cam[cam], key=lambda x: x[0])
            prev_map = self._active.get(cam, {}) if consecutive else {}
            pairs: list[tuple[float, float, str, str]] = []
            for did, box, xy in cur_list:
                for tid, (pbox, pxy) in prev_map.items():
                    iou = bbox_iou(pbox, box)
                    if iou < self.min_iou:
                        continue
                    dist = math.dist(pxy, xy)
                    if dist > self.max_dist_m:
                        continue
                    pairs.append((-iou, dist, tid, did))
            pairs.sort()

            used_tids: set[str] = set()
            matched_did: dict[str, str] = {}
            for _, _, tid, did in pairs:
                if tid in used_tids or did in matched_did:
                    continue
                used_tids.add(tid)
                matched_did[did] = tid

            cam_next: dict[str, tuple[list[float], list[float]]] = {}
            for did, box, xy in cur_list:
                tid = matched_did.get(did) or self._new_tid(cam)
                mapping[f'{cam}:{did}'] = tid
                cam_next[tid] = (box, xy)
            next_active[cam] = cam_next

        self._active = next_active
        self._prev_tick = tick
        return mapping


class TrackletN3LTracker(L.N3LTracker):
    """N3-L with online single-camera tracklet evidence propagation and optional single-query deduplication.

    tspec keys:
      - mode: 'none' | 'dedup' | 'persist'
      - decay_per_s: float (default 0.85)
      - max_age_ticks: int (default 25 for dedup, 15 for persist)
      - dedup_expiry_ticks: int | None (default None = historical once-per-tracklet policy used
        in the frozen #925 run; set to e.g. `max_age_ticks` to expire suppression when propagated
        LR ages out, or 0 to disable suppression for neutral-setting verification)
      - min_iou: float (default 0.35)
      - max_dist_m: float (default 1.2)
    """

    def __init__(self, *args, tspec: dict | None = None, **kw):
        super().__init__(*args, **kw)
        ts = dict(tspec or {})
        self.t_mode = ts.get('mode', 'none')
        self.t_decay = float(ts.get('decay_per_s', TRACKLET_DECAY_PER_S))
        default_age = DEDUP_MAX_AGE_TICKS if self.t_mode == 'dedup' else PERSIST_MAX_AGE_TICKS
        self.t_max_age = int(ts.get('max_age_ticks', default_age))
        raw_expiry = ts.get('dedup_expiry_ticks', None)
        self.t_dedup_expiry_ticks: int | None = None if raw_expiry is None else int(raw_expiry)
        self.tracklet_builder = OnlineTrackletBuilder(
            min_iou=float(ts.get('min_iou', TRACKLET_MIN_IOU)),
            max_dist_m=float(ts.get('max_dist_m', TRACKLET_MAX_DIST_M)),
        )
        self.tracklet_map: dict[int, dict[str, str]] = {}
        # tracklet_id -> tick of most recent answer (cloud or provisional Re-ID)
        self.answered_tracklets: dict[str, int] = {}
        self.log['dedup_skipped'] = []
        # Cumulative _lr_vector call count (includes replays and post-_accept reruns, not unique tick events)
        self.log['propagated_applied'] = 0

    def _is_tracklet_answered(self, tid: str, tick: int) -> bool:
        """Return True iff `tid` still suppresses dedup queries at `tick`.

        When `self.t_dedup_expiry_ticks is None` (historical once-per-tracklet policy),
        an answered tracklet suppresses queries for its entire unbroken lifetime.
        When set to an integer `E`, suppression expires once `tick - answered_tick >= E`.
        """
        ans_tick = self.answered_tracklets.get(tid)
        if ans_tick is None:
            return False
        if self.t_dedup_expiry_ticks is None:
            return True
        return (tick - ans_tick) < self.t_dedup_expiry_ticks

    def step3(self, tick: int, cands: list[dict], dets: dict, last_tick: int) -> tuple[dict, dict]:
        if self.t_mode in ('dedup', 'persist'):
            self.tracklet_map[tick] = self.tracklet_builder.update(tick, cands, dets)
            keep_from = tick - self.n3['window_ticks'] - self.t_max_age - 5
            for old in [k for k in self.tracklet_map if k < keep_from]:
                del self.tracklet_map[old]
        return super().step3(tick, cands, dets, last_tick)

    def _propagated_lr_for_obs(self, tick: int, obs_members: tuple[str, ...]) -> float | None:
        """Find the freshest decayed LR from an earlier evidence tick on the same unbroken tracklet.

        Strictly causal: reads only `self.arrived` (already arrived cloud answers) and `self.temp`
        (provisional Re-ID answers) at `t_e < tick` within `self.t_max_age`. Cloud wins over temp
        at the same `t_e`.
        """
        tmap_now = self.tracklet_map.get(tick)
        if not tmap_now:
            return None
        obs_tids = {tmap_now[m] for m in obs_members if m in tmap_now}
        if not obs_tids:
            return None

        start_t = max(0, tick - self.t_max_age)
        for t_e in range(tick - 1, start_t - 1, -1):
            arr = self.arrived.get(t_e) or {}
            tmp = self.temp.get(t_e) or {}
            if not arr and not tmp:
                continue
            tmap_e = self.tracklet_map.get(t_e)
            if not tmap_e:
                continue
            # Deterministic search over all keys at t_e; cloud preferred over temp
            candidates: list[tuple[int, tuple[str, ...], float]] = []
            for members in sorted(set(arr) | set(tmp)):
                m_tids = {tmap_e[m] for m in members if m in tmap_e}
                if not (obs_tids & m_tids):
                    continue
                if members in arr:
                    candidates.append((0, members, arr[members]))
                else:
                    candidates.append((1, members, tmp[members]))
            if candidates:
                candidates.sort()
                base_lr = float(candidates[0][2])
                dt_s = (tick - t_e) * self.p['dt_s']
                decayed_log_lr = math.log(base_lr) * (self.t_decay ** dt_s)
                return min(L.LR_CLAMP, max(1.0 / L.LR_CLAMP, math.exp(decayed_log_lr)))
        return None

    def _lr_vector(self, tick: int, obs: list[dict]) -> dict:
        out = super()._lr_vector(tick, obs)
        if self.t_mode not in ('dedup', 'persist') or self.t_max_age <= 0:
            return out
        for j, o in enumerate(obs):
            if j in out:
                continue
            prop = self._propagated_lr_for_obs(tick, N3.members_key(o))
            if prop is not None:
                out[j] = prop
                # Call count across _lr_vector invocations (includes replays & post-_accept reruns)
                self.log['propagated_applied'] += 1
        return dict(sorted(out.items()))

    def _ask(self, tick: int, obs: list[dict], asc: dict, had: list, dets: dict, last_tick: int) -> list[dict]:
        if self.t_mode != 'dedup':
            return super()._ask(tick, obs, asc, had, dets, last_tick)

        n3 = self.n3
        if tick % n3['query_stride_ticks'] or self.reference is None:
            return []
        ti = next((i for i, t in enumerate(had) if t.tid == self.target), None)
        if ti is None:
            return []
        p_t = asc['p_assign'][ti]
        if self.spec['trigger'] == 'ambiguous' and self.prev_shown and max(p_t, default=0.0) >= n3['ambiguous_max_p']:
            return []
        cands = sorted(
            [(N3.members_key(o), p_t[j]) for j, o in enumerate(obs) if p_t[j] >= n3['min_p']],
            key=lambda x: (-x[1], x[0]),
        )
        tmap_now = self.tracklet_map.get(tick) or {}
        mode = self.lspec['temp']
        now: list[dict] = []

        for members, pt in cands[:n3['top_k']]:
            rec = {'t_e': tick, 'members': list(members), 'p_T': N.r6(pt)}
            if N3.crop_rows(N3.representative(members, dets)['box']) < n3['min_crop_rows']:
                self.log['queries'].append({**rec, 'status': 'TOO_SMALL'})
                continue

            m_tids = {tmap_now[m] for m in members if m in tmap_now}
            if m_tids and any(self._is_tracklet_answered(tid, tick) for tid in m_tids):
                self.log['dedup_skipped'].append({**rec, 'tracklets': sorted(m_tids)})
                continue

            # Not yet answered on this unbroken tracklet: perform cloud lookup + provisional Re-ID
            ans = self.source.lookup(self.case_id, tick, members)
            q_rec: dict
            if ans is None:
                q_rec = {**rec, 'status': 'NOT_CACHED'}
            elif not ans['valid'] or not ans['latencies_s']:
                if self.spec['latency'] == 'queue':
                    self._queue(tick, self._orders(ans))
                q_rec = {**rec, 'status': 'NO_ANSWER'}
            else:
                lr = 1.0 if self.spec['force_lr_one'] else float(ans[self.spec['lr_field']])
                t_a = self._arrival(tick, ans)
                status = 'ANSWERED'
                if t_a - tick > n3['window_ticks']:
                    status = 'LATE_DROPPED'
                elif t_a > last_tick:
                    status = 'ARRIVES_AFTER_END'
                q_rec = {**rec, 'status': status, 'lr': lr, 't_a': t_a, 'class': ans.get('class')}
                if status == 'ANSWERED':
                    item = {'t_e': tick, 'members': members, 'lr': lr, 't_a': t_a}
                    (now if t_a == tick else self.pending.setdefault(t_a, [])).append(item)
            self.log['queries'].append(q_rec)

            st = q_rec['status']
            got_answer = st == 'ANSWERED'
            apply_temp = True
            if mode == 'fill' and st != 'NOT_CACHED':
                apply_temp = False
            elif mode == 'wait' and st not in L.CACHE_HIT:
                apply_temp = False

            if apply_temp:
                v = self.reid.lr(self.case_id, tick, N3.representative(members, dets))
                if v is None:
                    q_rec['temp_status'] = 'NO_REID'
                else:
                    lr_t = 1.0 if self.lspec['force_temp_one'] else v ** self.lspec['temp_power']
                    q_rec['temp_status'], q_rec['lr_temp'] = 'APPLIED', lr_t
                    self.log['temp'].append({
                        't_e': tick, 'members': list(members), 'lr_temp': lr_t, 'cloud_status': st,
                        'lr_cloud': q_rec.get('lr'), 't_a': q_rec.get('t_a') if st == 'ANSWERED' else None,
                    })
                    now.append({'t_e': tick, 'members': members, 'lr': lr_t, 't_a': tick, 'temp': True})
                    got_answer = True

            if got_answer and m_tids:
                for tid in m_tids:
                    self.answered_tracklets[tid] = tick

        return now


class ByteTrackN3LTracker(L.N3LTracker):
    """N3-L with ByteTrack-style two-stage association or hard low-score box dropping.

    bspec keys:
      - mode: 'drop' | 'bytetrack'
      - low_thresh: float (e.g. 0.35 or 0.25)
    In 'drop' mode: candidates with score < low_thresh are dropped before merge_observations.
    In 'bytetrack' mode:
      - Stage 1 associates all active tracks with high-score observations (score >= low_thresh).
      - New births are spawned ONLY from unexplained high-score observations.
      - Stage 2 associates only tracks unmatched in Stage 1 (p_miss > 0.5) with low-score
        observations (score < low_thresh), rescuing them if Stage 2 improves match probability.
        Low-score observations NEVER spawn new births.
    """

    def __init__(self, *args, bspec: dict | None = None, **kw):
        super().__init__(*args, **kw)
        bs = dict(bspec or {})
        self.b_mode = bs.get('mode', 'bytetrack')
        self.low_thresh = float(bs.get('low_thresh', 0.35))
        # Cumulative _belief_step call counts (include replays and post-_accept reruns, not unique tick events)
        self.log['low_births_blocked'] = 0
        self.log['stage2_rescues'] = 0

    def _build_obs(self, cands: list[dict]) -> list[dict]:
        if self.b_mode == 'drop':
            kept = [c for c in cands if c['score'] >= self.low_thresh]
            return N.merge_observations(kept, self.p)
        high_cands = [c for c in cands if c['score'] >= self.low_thresh]
        low_cands = [c for c in cands if c['score'] < self.low_thresh]
        high_obs = N.merge_observations(high_cands, self.p)
        if not low_cands:
            return high_obs
        low_obs = N.merge_observations(low_cands, self.p)
        for o in high_obs:
            o['_low'] = False
        for o in low_obs:
            o['_low'] = True
        return high_obs + low_obs

    def _belief_step(self, tick: int, obs: list[dict]):
        if self.b_mode == 'drop':
            return super()._belief_step(tick, obs)

        p = self.p
        high_obs = [o for o in obs if not o.get('_low')]
        low_obs = [o for o in obs if o.get('_low')]
        n_high, n_low = len(high_obs), len(low_obs)

        preds = []
        for t in self.tracks:
            mu, P, q = N.predict(t, p)
            preds.append({'mu': mu, 'P': P, 'q': q, 'color': t.color})
        ti = next((i for i, t in enumerate(self.tracks) if t.tid == self.target), None)

        lr_all = self._lr_vector(tick, obs)
        lr_high = {j: v for j, v in lr_all.items() if j < n_high}
        lr_low = {j - n_high: v for j, v in lr_all.items() if j >= n_high}

        # Stage 1: primary association on high-score observations
        asc1 = N3.association_lr(preds, high_obs, p, ti, lr_high, self.spec['alpha'], exclusive=self.exclusive)

        if not low_obs:
            asc = asc1
        else:
            K = len(preds)
            p_assign = [list(asc1['p_assign'][i]) + [0.0] * n_low for i in range(K)]
            p_miss = list(asc1['p_miss'])
            gauss_part = [list(asc1['gauss_part'][i]) + [0.0] * n_low for i in range(K)]
            p_unexplained = list(asc1['p_unexplained']) + [1.0] * n_low

            # Stage 2: secondary association on low-score observations for tracks unmatched in Stage 1
            unmatched = [i for i in range(K) if asc1['p_miss'][i] > 0.5]
            if unmatched:
                sub_preds = [preds[i] for i in unmatched]
                ti_sub = unmatched.index(ti) if ti in unmatched else None
                asc2 = N3.association_lr(sub_preds, low_obs, p, ti_sub, lr_low, self.spec['alpha'], exclusive=self.exclusive)
                for sub_i, i in enumerate(unmatched):
                    if asc2['p_miss'][sub_i] < asc1['p_miss'][i]:
                        p_assign[i] = [0.0] * n_high + list(asc2['p_assign'][sub_i])
                        p_miss[i] = asc2['p_miss'][sub_i]
                        gauss_part[i] = [0.0] * n_high + list(asc2['gauss_part'][sub_i])
                        # Call count across _belief_step invocations (includes replays & post-_accept reruns)
                        self.log['stage2_rescues'] += 1
                for j2 in range(n_low):
                    p_unexplained[n_high + j2] = asc2['p_unexplained'][j2]

            asc = {
                'p_assign': p_assign,
                'p_miss': p_miss,
                'p_unexplained': p_unexplained,
                'gauss_part': gauss_part,
                'n_hypotheses': asc1['n_hypotheses'],
                'truncated': asc1['truncated'],
                'n_components': asc1['n_components'],
                'max_component_obs': asc1['max_component_obs'],
                'beam_components': asc1['beam_components'],
            }

        had = list(self.tracks)
        for i, t in enumerate(had):
            N.update_track(t, preds[i], obs, asc['p_assign'][i], asc['p_miss'][i], asc['gauss_part'][i], p)

        # Births: STRICTLY high-score observations only; low-score observations NEVER spawn births
        for j in range(n_high):
            if asc1['p_unexplained'][j] >= p['birth_p']:
                self._new_track(high_obs[j]['xy'], high_obs[j]['color'])
        for j2 in range(n_low):
            if asc['p_unexplained'][n_high + j2] >= p['birth_p']:
                # Call count across _belief_step invocations (includes replays & post-_accept reruns)
                self.log['low_births_blocked'] += 1

        acquired = False
        acq_tick, acq_xy = self.acquire if self.acquire else (None, None)
        if self.target is None and acq_tick is not None and tick == acq_tick:
            near = [(math.dist(t.mu[:2], acq_xy), -t.q, t.tid) for t in self.tracks if math.dist(t.mu[:2], acq_xy) <= N.ACQUIRE_RADIUS_M]
            self.target = min(near)[2] if near else self._new_track(acq_xy, 'red').tid
            acquired = True
        return asc, had, acquired

    def step3(self, tick: int, cands: list[dict], dets: dict, last_tick: int) -> tuple[dict, dict]:
        obs = self._build_obs(cands)
        self.obs_at[tick] = obs
        w = self.n3['window_ticks']
        for old in [k for k in self.obs_at if k < tick - w - 1]:
            del self.obs_at[old]
        for old in [k for k in self.snaps if k < tick - w - 2]:
            del self.snaps[old]
        arriving = self.pending.pop(tick, [])
        if arriving:
            start = self._accept(arriving, tick)
            if start is not None and start < tick:
                self._replay(start, tick - 1)
        asc, had, acquired = self._belief_step(tick, obs)
        snap_before = self.snaps.get(tick - 1)
        now = self._ask(tick, obs, asc, had, dets, last_tick) if not acquired else []
        if now and self._accept(now, tick) is not None:
            if snap_before is None:
                raise RuntimeError(f'NO_SNAPSHOT {self.case_id} {tick}')
            self._restore(snap_before)
            asc, had, acquired = self._belief_step(tick, obs)
        events, shown = [], None
        if acquired:
            acq_xy = self.acquire[1]
            near_obs = [(math.dist(o['xy'], acq_xy), j) for j, o in enumerate(obs) if math.dist(o['xy'], acq_xy) <= N.ACQUIRE_RADIUS_M]
            if near_obs:
                shown = (min(near_obs)[1], 1.0)
            events.append({'tick': tick, 'type': 'ACQUIRE', 'cam': None, 'detail': {'by': 'B1_ACQUIRE'}})
        elif self.target is not None:
            ti = next((i for i, t in enumerate(had) if t.tid == self.target), None)
            if ti is not None and obs:
                j = max(range(len(obs)), key=lambda k: (asc['p_assign'][ti][k], -k))
                if asc['p_assign'][ti][j] >= self.p['tau_show']:
                    shown = (j, asc['p_assign'][ti][j])
        self._prune()
        self.snaps[tick] = self._snapshot()
        row = self._row(tick, obs, shown, events, dets)
        self.prev_shown = shown is not None
        return row, self._belief(tick, obs, asc, had)


def replay_case_arm(case_id: str, rows: list[dict], cameras: list[str], graph: dict, b1_rows: list[dict],
                    source, reid, arm_cfg: dict) -> tuple[list[dict], list[dict], dict]:
    """Run one inference arm on one case (zero GT)."""
    p = dict(N.PARAMS, tau_show=float(arm_cfg.get('tau_show', 0.5)))
    kind = arm_cfg['kind']
    acq = N.first_acquire(b1_rows)
    ref = A.reference_of(b1_rows)
    if kind == 'n3l':
        tr = L.N3LTracker(case_id, cameras, graph, acq, ref, source, spec={}, p=p, reid=reid, lspec={'temp': 'all'})
    elif kind == 'tracklet':
        tr = TrackletN3LTracker(case_id, cameras, graph, acq, ref, source, spec={}, p=p, reid=reid,
                                lspec={'temp': 'all'}, tspec=arm_cfg['tspec'])
    elif kind == 'bytetrack':
        tr = ByteTrackN3LTracker(case_id, cameras, graph, acq, ref, source, spec={}, p=p, reid=reid,
                                 lspec={'temp': 'all'}, bspec=arm_cfg['bspec'])
    else:
        raise ValueError(f'Unknown arm kind: {kind}')
    last = rows[-1]['tick'] if rows else -1
    out_rows, beliefs = [], []
    for r in rows:
        row, belief = tr.step3(r['tick'], r['cands'], r['dets'], last)
        out_rows.append(row)
        beliefs.append(belief)
    tr.log['effective'] = tr.effective()
    return out_rows, beliefs, tr.log


def run_inference_arm(inp: dict, source, reid, arm_cfg: dict) -> dict:
    """Run one inference arm over all cases in `inp` (zero GT)."""
    out = {}
    for cid, meta in sorted(inp['cases'].items()):
        rows, beliefs, log = replay_case_arm(
            cid, inp['ticks'][cid], meta['cameras'], inp['graph'], inp['b1'][cid], source, reid, arm_cfg
        )
        out[cid] = {'rows': rows, 'beliefs': beliefs, 'log': log}
    return out


def arm_configs() -> dict[str, dict]:
    return {
        # Part 1: Tracklet persistence & deduplication (tau=0.5 and tau=0.2)
        'N3-L_tau0.5': {'kind': 'n3l', 'tau_show': 0.5, 'group': 'baseline'},
        'N3-L_tau0.2': {'kind': 'n3l', 'tau_show': 0.2, 'group': 'baseline'},
        # Historical once-per-tracklet policy (`dedup_expiry_ticks=None`) preserved explicitly to match
        # the frozen #925 summary; propagation remains capped at DEDUP_MAX_AGE_TICKS (25 ticks / 5 s).
        'tracklet_dedup_tau0.5': {
            'kind': 'tracklet', 'tau_show': 0.5, 'group': 'part1_tracklet',
            'tspec': {
                'mode': 'dedup',
                'decay_per_s': TRACKLET_DECAY_PER_S,
                'max_age_ticks': DEDUP_MAX_AGE_TICKS,
                'dedup_expiry_ticks': None,
            },
        },
        'tracklet_dedup_tau0.2': {
            'kind': 'tracklet', 'tau_show': 0.2, 'group': 'part1_tracklet',
            'tspec': {
                'mode': 'dedup',
                'decay_per_s': TRACKLET_DECAY_PER_S,
                'max_age_ticks': DEDUP_MAX_AGE_TICKS,
                'dedup_expiry_ticks': None,
            },
        },
        'tracklet_persist_no_dedup_tau0.5': {
            'kind': 'tracklet', 'tau_show': 0.5, 'group': 'part1_tracklet',
            'tspec': {'mode': 'persist', 'decay_per_s': TRACKLET_DECAY_PER_S, 'max_age_ticks': PERSIST_MAX_AGE_TICKS},
        },
        'tracklet_persist_no_dedup_tau0.2': {
            'kind': 'tracklet', 'tau_show': 0.2, 'group': 'part1_tracklet',
            'tspec': {'mode': 'persist', 'decay_per_s': TRACKLET_DECAY_PER_S, 'max_age_ticks': PERSIST_MAX_AGE_TICKS},
        },
        # Part 2: ByteTrack-style low-score box drop vs retention (tau=0.5)
        'drop_lt_0.35_tau0.5': {
            'kind': 'bytetrack', 'tau_show': 0.5, 'group': 'part2_bytetrack',
            'bspec': {'mode': 'drop', 'low_thresh': 0.35},
        },
        'drop_lt_0.25_tau0.5': {
            'kind': 'bytetrack', 'tau_show': 0.5, 'group': 'part2_bytetrack',
            'bspec': {'mode': 'drop', 'low_thresh': 0.25},
        },
        'bytetrack_0.35_tau0.5': {
            'kind': 'bytetrack', 'tau_show': 0.5, 'group': 'part2_bytetrack',
            'bspec': {'mode': 'bytetrack', 'low_thresh': 0.35},
        },
        'bytetrack_0.25_tau0.5': {
            'kind': 'bytetrack', 'tau_show': 0.5, 'group': 'part2_bytetrack',
            'bspec': {'mode': 'bytetrack', 'low_thresh': 0.25},
        },
    }


WRAPPER_LOG_KEYS = ('dedup_skipped', 'propagated_applied', 'low_births_blocked', 'stage2_rescues')


def neutral_guard_configs(tau_show: float = 0.5) -> dict[str, dict]:
    """Neutral wrapper configurations that must remain bit-identical to frozen N3-L."""
    return {
        'tracklet_mode_none': {
            'kind': 'tracklet', 'tau_show': tau_show,
            'tspec': {'mode': 'none'},
        },
        'tracklet_dedup_neutral': {
            'kind': 'tracklet', 'tau_show': tau_show,
            'tspec': {'mode': 'dedup', 'max_age_ticks': 0, 'dedup_expiry_ticks': 0},
        },
        'bytetrack_low_thresh_0': {
            'kind': 'bytetrack', 'tau_show': tau_show,
            'bspec': {'mode': 'bytetrack', 'low_thresh': 0.0},
        },
        'drop_low_thresh_0': {
            'kind': 'bytetrack', 'tau_show': tau_show,
            'bspec': {'mode': 'drop', 'low_thresh': 0.0},
        },
    }


def _canonical_n3l_output(res: dict) -> bytes:
    """Canonical byte serialization of rows, beliefs, and non-wrapper N3-L log fields."""
    payload = {}
    for cid in sorted(res):
        doc = res[cid]
        clean_log = {k: v for k, v in doc['log'].items() if k not in WRAPPER_LOG_KEYS}
        payload[cid] = {'rows': doc['rows'], 'beliefs': doc['beliefs'], 'log': clean_log}
    return N.dump_bytes(payload)


def check_neutral_baseline_guards(inp_inf: dict, source, reid, base_res: dict, tau_show: float = 0.5) -> dict[str, bool]:
    """Verify wrapper trackers under neutral settings are bit-identical to frozen N3-L."""
    base_bytes = _canonical_n3l_output(base_res)
    results: dict[str, bool] = {}
    for name, cfg in neutral_guard_configs(tau_show=tau_show).items():
        got = run_inference_arm(inp_inf, source, reid, cfg)
        ok = _canonical_n3l_output(got) == base_bytes
        results[name] = ok
        if not ok:
            raise SystemExit(f'NEUTRAL_BASELINE_GUARD_MISMATCH {name}')
    return results


def query_summary(res: dict) -> dict:
    """Inference-side query and tracklet/bytetrack diagnostics (no GT).

    Note: `propagated_applied`, `low_births_blocked`, and `stage2_rescues` are cumulative call
    counts across `_lr_vector` / `_belief_step` invocations (including `_replay` and post-`_accept`
    reruns), not unique per-tick event counts.
    """
    qc = N3.query_counts(res)
    dedup_skipped = sum(len(d['log'].get('dedup_skipped', [])) for d in res.values())
    propagated = sum(int(d['log'].get('propagated_applied', 0)) for d in res.values())
    low_births_blocked = sum(int(d['log'].get('low_births_blocked', 0)) for d in res.values())
    stage2_rescues = sum(int(d['log'].get('stage2_rescues', 0)) for d in res.values())
    return {
        'query_count': qc['questions_excluding_too_small'],
        'too_small': qc['status'].get('TOO_SMALL', 0),
        'answered': qc['status'].get('ANSWERED', 0),
        'not_cached': qc['status'].get('NOT_CACHED', 0),
        'arrives_after_end': qc['status'].get('ARRIVES_AFTER_END', 0),
        'no_answer': qc['status'].get('NO_ANSWER', 0),
        'late_dropped': qc['status'].get('LATE_DROPPED', 0),
        'dedup_skipped': dedup_skipped,
        'propagated_applied': propagated,          # _lr_vector call count (includes replays/reruns)
        'low_births_blocked': low_births_blocked,  # _belief_step call count (includes replays/reruns)
        'stage2_rescues': stage2_rescues,          # _belief_step call count (includes replays/reruns)
        'replays': qc['replays'],
        'replay_ticks': qc['replay_ticks'],
    }


def tracklet_stats_on_pack(inp: dict) -> dict:
    """Inference-side statistics of online single-camera tracklets across all 28 segments (no GT)."""
    lengths: list[int] = []
    n_dets = 0
    for cid in sorted(inp['cases']):
        builder = OnlineTrackletBuilder()
        tid_len: Counter = Counter()
        for r in inp['ticks'][cid]:
            mp = builder.update(r['tick'], r['cands'], r['dets'])
            n_dets += len(mp)
            for tid in mp.values():
                tid_len[tid] += 1
        lengths.extend(tid_len.values())
    arr = np.array(lengths, dtype=int) if lengths else np.array([0])
    return {
        'n_detections_with_ground_xy': int(n_dets),
        'n_tracklets': int(len(lengths)),
        'mean_len_ticks': round(float(arr.mean()), 2),
        'mean_len_s': round(float(arr.mean() * N.PARAMS['dt_s']), 2),
        'median_len_ticks': int(np.median(arr)),
        'p90_len_ticks': int(np.percentile(arr, 90)),
        'max_len_ticks': int(arr.max()),
        'pct_tracklets_gt_5s': round(float(100.0 * (arr > DEDUP_MAX_AGE_TICKS).mean()), 2),
        'pct_dets_in_multi_tick_tracklets': round(float(100.0 * sum(x for x in lengths if x > 1) / max(1, n_dets)), 2),
    }


# ================================================================================================
# SCORING SIDE (reads GT only here, after inference is complete)
# ================================================================================================
def audit_det_scores(S, inp_gt: dict, inp_inf: dict) -> dict:
    """Audit detection & candidate score distributions across all 28 segments, plus GT label breakdown."""
    import tracker_n6_eval as E6

    det_scores: list[float] = []
    cand_scores: list[float] = []
    by_bin: dict[str, Counter] = {
        '<0.25': Counter(),
        '0.25-0.35': Counter(),
        '>=0.35': Counter(),
    }
    for cid in sorted(inp_inf['cases']):
        gt = E6.actors_by_tick(inp_gt['gt'][cid])
        for r in inp_inf['ticks'][cid]:
            actors = gt.get(r['tick'], {})
            for c in r['cands']:
                cand_scores.append(float(c['score']))
            for cam, ds in r['dets'].items():
                for d in ds:
                    sc = float(d['score'])
                    det_scores.append(sc)
                    b = '<0.25' if sc < 0.25 else ('0.25-0.35' if sc < 0.35 else '>=0.35')
                    lbl = E6.label_of(S, actors, cam, d['bbox']) or 'BG'
                    by_bin[b][lbl] += 1

    arr_d = np.array(det_scores, dtype=float)
    arr_c = np.array(cand_scores, dtype=float)
    thresholds = [0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50]
    return {
        'n_dets': int(len(arr_d)),
        'n_cands': int(len(arr_c)),
        'det_score_quantiles': {
            'min': round(float(arr_d.min()), 4),
            'p5': round(float(np.percentile(arr_d, 5)), 4),
            'p10': round(float(np.percentile(arr_d, 10)), 4),
            'p25': round(float(np.percentile(arr_d, 25)), 4),
            'p50': round(float(np.percentile(arr_d, 50)), 4),
            'p75': round(float(np.percentile(arr_d, 75)), 4),
            'max': round(float(arr_d.max()), 4),
        },
        'det_below_threshold': {
            f'<{t:.2f}': {'count': int((arr_d < t).sum()), 'pct': round(float(100.0 * (arr_d < t).mean()), 2)}
            for t in thresholds
        },
        'cand_below_threshold': {
            f'<{t:.2f}': {'count': int((arr_c < t).sum()), 'pct': round(float(100.0 * (arr_c < t).mean()), 2)}
            for t in thresholds
        },
        'gt_label_by_det_score_bin': {
            b: {
                'total': int(sum(cnt.values())),
                'target_T': int(cnt.get('T', 0)),
                'target_T_pct': round(float(100.0 * cnt.get('T', 0) / max(1, sum(cnt.values()))), 2),
                'counts': dict(sorted(cnt.items())),
            }
            for b, cnt in by_bin.items()
        },
    }


def bootstrap_vs_ref(S, T, inp_gt: dict, arm_per_case: dict, ref_per_case: dict) -> dict:
    """16-family cluster bootstrap 95% CIs of (arm - ref) for follow_rate, wrong+blind_FL, wrong, blind_FL, lost."""
    clusters: dict[str, list[tuple[int, int, int, int, int, int]]] = {}
    for cid, meta in inp_gt['cases'].items():
        a, b = arm_per_case[cid], ref_per_case[cid]
        if a['visible'] != b['visible']:
            raise SystemExit(f'VISIBLE_TICKS_DIFFER {cid}')
        clusters.setdefault(meta['family'], []).append((
            a['correct'] - b['correct'],
            a['visible'],
            (a['wrong'] + a['false_lock']) - (b['wrong'] + b['false_lock']),
            a['wrong'] - b['wrong'],
            a['false_lock'] - b['false_lock'],
            a['lost'] - b['lost'],
        ))
    cl = {k: sorted(v) for k, v in clusters.items()}

    def rate_diff(vs):
        num = sum(x[0] for v in vs for x in v)
        den = sum(x[1] for v in vs for x in v)
        return num / den if den else None

    def sec_diff(idx: int):
        def f(vs):
            return sum(x[idx] for v in vs for x in v) * T.TICK_S
        return f

    out = {}
    specs = (
        ('follow_rate_diff', rate_diff, 6),
        ('wrong_plus_blind_fl_diff_s', sec_diff(2), 1),
        ('wrong_person_diff_s', sec_diff(3), 1),
        ('blind_fl_diff_s', sec_diff(4), 1),
        ('lost_diff_s', sec_diff(5), 1),
    )
    for name, fn, ndigits in specs:
        pt = fn(list(cl.values()))
        ci = S.cluster_bootstrap(cl, fn)
        out[name] = {
            'point': None if pt is None else round(float(pt), ndigits),
            'ci95_family_bootstrap': None if ci is None else [round(float(x), ndigits) for x in ci],
        }
    return out


def run_all(args) -> dict:
    import tracker_n6_eval as E6
    import tracker_stage0 as T

    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}

    # --- Stage-0 pinned input gates ---
    graph = T.load_graph(T.B1_GRAPH, T.B1_GRAPH_SHA)
    idx = json.loads(T.read_pinned(args.mac_index, T.MAC_INDEX_SHA, 'G0A_PIN_MISMATCH'))
    pack_gt = T.PinnedPack(args.pack, T.PACK_MANIFEST_SHA)
    n_files = pack_gt.verify_all()
    S = T.load_scorer()
    inp_gt = T.load_inputs(pack_gt, idx, args.gt_dir)
    gt_set = T.check_gt_set(inp_gt)
    T.check_tick_coverage(inp_gt)
    regime_of = T.regimes(inp_gt)
    b1_scored = T.score_group(S, inp_gt, inp_gt['b1'], regime_of)
    b1_got = {k: b1_scored['totals'][k] for k in T.E8_B1}
    if b1_got != T.E8_B1:
        raise SystemExit(f'G0C_B1_TOTALS_DIFFER {b1_got} != {T.E8_B1}')

    # --- Inference side (zero GT) ---
    inp_inf = N.load(N.Pack(args.pack))
    cache = N3.CacheSource(args.n5_run)
    reid = L.ReidScores(args.reid)
    cfgs = arm_configs()

    inf_results: dict[str, dict] = {}
    for arm_name, cfg in cfgs.items():
        inf_results[arm_name] = run_inference_arm(inp_inf, cache, reid, cfg)

    # Determinism spot-check on one Part-1 and one Part-2 arm
    det_check = {}
    for check_arm in ('tracklet_dedup_tau0.5', 'bytetrack_0.35_tau0.5'):
        again = run_inference_arm(inp_inf, cache, reid, cfgs[check_arm])
        det_check[check_arm] = N.dump_bytes({c: inf_results[check_arm][c]['rows'] for c in sorted(inf_results[check_arm])}) == \
            N.dump_bytes({c: again[c]['rows'] for c in sorted(again)})
        if not det_check[check_arm]:
            raise SystemExit(f'NON_DETERMINISTIC {check_arm}')

    # Neutral-setting baseline guards: wrapper trackers under neutral configs must match frozen N3-L bit-for-bit
    neutral_check = check_neutral_baseline_guards(inp_inf, cache, reid, inf_results['N3-L_tau0.5'], tau_show=0.5)

    tracklet_diag = tracklet_stats_on_pack(inp_inf)

    # --- Scoring side ---
    scored_arms: dict[str, dict] = {}
    per_case_ticks: dict[str, dict] = {}
    for arm_name, res in inf_results.items():
        rows_by_case = {cid: doc['rows'] for cid, doc in res.items()}
        sc = T.score_group(S, inp_gt, rows_by_case, regime_of)
        cnt = E6.error_counts(S, inp_gt, rows_by_case, sc['classes'])
        qs = query_summary(res)
        per_case_ticks[arm_name] = cnt['per_case']
        scored_arms[arm_name] = {
            'group': cfgs[arm_name]['group'],
            'tau_show': cfgs[arm_name]['tau_show'],
            'metrics': {
                'follow_rate': sc['totals']['follow_rate'],
                'follow_rate_pct': round(100.0 * sc['totals']['follow_rate'], 2),
                'wrong_person_s': T.seconds(cnt['total']['wrong']),
                'blind_fl_s': T.seconds(cnt['total']['false_lock']),
                'wrong_plus_blind_fl_s': T.seconds(cnt['total']['wrong'] + cnt['total']['false_lock']),
                'lost_s': T.seconds(cnt['total']['lost']),
                'same_color_s': T.seconds(cnt['total']['same_color']),
                'query_count': qs['query_count'],
            },
            'ticks': cnt['total'],
            'queries': qs,
        }

    # --- Gate check: exact reproduction of frozen N3-L (tau=0.5) ---
    base_m = scored_arms['N3-L_tau0.5']['metrics']
    base_t = scored_arms['N3-L_tau0.5']['ticks']
    gate_actual = {
        'follow_rate': base_m['follow_rate'],
        'correct_ticks': base_t['correct'],
        'visible_ticks': base_t['visible'],
        'wrong_person_s': base_m['wrong_person_s'],
        'false_lock_s': base_m['blind_fl_s'],
        'wrong_plus_false_lock_s': base_m['wrong_plus_blind_fl_s'],
        'lost_s': base_m['lost_s'],
        'questions_excluding_too_small': base_m['query_count'],
    }
    if gate_actual != FROZEN_N3L_GATE:
        raise SystemExit(f'GATE_N3L_MISMATCH actual={gate_actual} expected={FROZEN_N3L_GATE}')

    # --- Relative comparisons (16-family bootstrap CIs + query reduction %) ---
    for arm_name, entry in scored_arms.items():
        tau = entry['tau_show']
        ref_same_tau = f'N3-L_tau{tau:.1f}'
        base_q = scored_arms[ref_same_tau]['metrics']['query_count']
        arm_q = entry['metrics']['query_count']
        q_red_pct = round(100.0 * (base_q - arm_q) / base_q, 2) if base_q else 0.0
        entry['query_reduction_vs_same_tau_pct'] = q_red_pct
        if arm_name != ref_same_tau:
            entry['vs_same_tau_n3l'] = bootstrap_vs_ref(S, T, inp_gt, per_case_ticks[arm_name], per_case_ticks[ref_same_tau])
        if arm_name != 'N3-L_tau0.5':
            entry['vs_frozen_n3l_tau0.5'] = bootstrap_vs_ref(S, T, inp_gt, per_case_ticks[arm_name], per_case_ticks['N3-L_tau0.5'])

    det_audit = audit_det_scores(S, inp_gt, inp_inf)

    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')

    doc = {
        'schema': SCHEMA,
        'identity': 'UNCONFIRMED',
        'exploratory': True,
        'evaluation_only': True,
        'paid_api_calls': 0,
        'cost_usd': 0.0,
        'gates': {
            'G0a_pack_files_verified': n_files,
            'G0c_b1_totals': b1_got,
            'frozen_n3l_tau0.5_reproduced': True,
            'frozen_n3l_gate_actual': gate_actual,
            'determinism_verified': det_check,
            'neutral_baseline_guards_verified': neutral_check,
        },
        'inputs': {
            'pack_manifest_sha256': T.PACK_MANIFEST_SHA,
            'mac_index_sha256': T.MAC_INDEX_SHA,
            'b1_graph_sha256': T.B1_GRAPH_SHA,
            'gt_source': gt_set,
            'gt_pinned_to_e8_r1': gt_set == 'original',
            'gt_list_sha256': inp_gt['gt_list_sha256'],
            'n5_cache_sha256': cache.sha256,
            'reid_scores_sha256': reid.sha256,
        },
        'code_sha256': code,
        'parameters': {
            'tracklet_min_iou': TRACKLET_MIN_IOU,
            'tracklet_max_dist_m': TRACKLET_MAX_DIST_M,
            'tracklet_decay_per_s': TRACKLET_DECAY_PER_S,
            'dedup_max_age_ticks': DEDUP_MAX_AGE_TICKS,
            'dedup_expiry_ticks': None,  # Historical once-per-tracklet policy (see report for expiry tradeoff)
            'persist_max_age_ticks': PERSIST_MAX_AGE_TICKS,
            'bytetrack_thresholds': [0.35, 0.25],
            'diagnostic_counter_unit': 'calls_including_replays_and_post_accept_reruns',
        },
        'tracklet_diagnostics': tracklet_diag,
        'det_score_audit': det_audit,
        'arms': scored_arms,
    }
    return doc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, default=Path('local/evidence/e8-pack-20261128/pack'))
    ap.add_argument('--mac-index', type=Path, default=Path('local/evidence/e8-pack-20261128/mac_index.json'))
    ap.add_argument('--gt-dir', type=Path, action='append', default=[])
    ap.add_argument('--n5-run', type=Path, default=Path('local/evidence/tracker-n5-cloud-20261201/r1'))
    ap.add_argument('--reid', type=Path, default=Path('local/evidence/tracker-n6-20261130/scores.json'))
    ap.add_argument('--out', type=Path, default=Path('report/tracker/data/tracklet-prototype'))
    args = ap.parse_args(argv)
    if not args.gt_dir:
        args.gt_dir = [
            Path('local/evidence/e6-formal-20261127'),
            Path('local/evidence/e3-gt-rebuilt-20261130'),
        ]
    doc = run_all(args)
    args.out.mkdir(parents=True, exist_ok=True)
    summary_path = args.out / 'summary.json'
    summary_path.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False, ensure_ascii=False) + '\n')
    print(f'Wrote {summary_path} (sha256={hashlib.sha256(summary_path.read_bytes()).hexdigest()})')
    for arm, entry in doc['arms'].items():
        m = entry['metrics']
        print(
            f"  {arm:34s} follow={m['follow_rate_pct']:5.2f}%  wrong={m['wrong_person_s']:5.1f}s  "
            f"fl={m['blind_fl_s']:5.1f}s  w+fl={m['wrong_plus_blind_fl_s']:5.1f}s  "
            f"lost={m['lost_s']:5.1f}s  q={m['query_count']:4d} (red={entry['query_reduction_vs_same_tau_pct']:+6.2f}%)"
        )
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
