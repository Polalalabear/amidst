"""#876 / #845, tracking-architecture step 8b: N3 = the N1 tracker with the vision model's pairwise answers as evidence. INFERENCE SIDE
(``gt_read: false``).

Preregistration: issue #876 (confirmed D469). The answer of a pair (reference crop of the target vs the representative crop of world
observation j at the evidence tick t_e) enters the N1 joint assignment as a likelihood ratio on the target's row only,
r'_Tj = r_Tj * LR_j ** alpha; the N1 solver, update, births and pruning are reused unchanged (N1 parameters frozen), so the answer changes
the belief itself (closed loop). An answer arrives at t_a = t_e + ceil(latency / dt); on arrival the tracker restores the snapshot of
t_e - 1 and replays to the current tick with every answer that has arrived so far (retroactive application). Rows already written are
never rewritten; the output at tick t uses only answers with t_a <= t. Answers come only from the N5 answer cache (#873): a pair not in
the cache is NOT_CACHED (LR 1); no call is made, nothing is charged.

Reads the E8 pack (candidates, frozen B1 rows for the first ACQUIRE and the reference box) and, for the cache source, the N5 inference-side
files ``pairs.json`` / ``answers.jsonl`` / ``apply.json`` (whitelisted fields only). Opens no Ground Truth file, imports no scoring module
and no network path. Identity stays UNCONFIRMED.

  PYTHONPATH=src python scripts/evaluation/tracker_n3.py --entry A12 --pack <e8-pack/pack> [--n5-run <run>] --report <json>
  PYTHONPATH=src python scripts/evaluation/tracker_n3.py --entry mock --pack <e8-pack/pack> --report <json>
  PYTHONPATH=src python scripts/evaluation/tracker_n3.py --entry coverage --pack <e8-pack/pack> --n5-run <run> --report <json>
  PYTHONPATH=src python scripts/evaluation/tracker_n3.py --entry arms --pack <e8-pack/pack> --n5-run <run> --out <dir>
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n6_appearance as A  # noqa: E402

SCHEMA = 'amidst.tracker-n3.v1'
CODE_FILES = ('scripts/evaluation/tracker_n3.py', 'scripts/evaluation/tracker_n1.py', 'scripts/evaluation/tracker_n6_appearance.py')

# the preregistered N3 settings (#876 §1); a test compares this dict with the issue text copied into the result document
N3_PARAMS = {
    'alpha': 1.0,                 # §1.1
    'query_stride_ticks': 5,      # §1.2: 1 Hz
    'min_p': 0.02,                # §1.2: candidates with p'_T(j) >= 0.02
    'top_k': 3,                   # §1.2: at most 3 pairs per tick
    'min_crop_rows': 20,          # §1.2: TOO_SMALL below
    'ambiguous_max_p': 0.9,       # §1.2 N3-amb: ask only when max p'_T < 0.9 or the previous tick was not shown
    'window_ticks': 150,          # §1.3: W = 30 s
    'queue_calls_per_s': 1.0,     # §3 N3-queue: FIFO, ApiGuard 60 per minute
}
ARMS = {
    'N3': {},
    'N3-raw': {'lr_field': 'lr_raw'},
    'N3-alpha0.5': {'alpha': 0.5},
    'N3-0lat': {'latency': 'zero'},
    'N3-queue': {'latency': 'queue'},
    'N3-amb': {'trigger': 'ambiguous'},
}
DEFAULT_SPEC = {'lr_field': 'lr', 'alpha': N3_PARAMS['alpha'], 'latency': 'measured', 'trigger': 'always', 'force_lr_one': False}
# fields read from the N5 cache (inference side); anything else is ignored (a label of the scoring side must never reach this program)
N5_PAIR_FIELDS = ('pair_id', 'set', 'case_id', 'tick', 'members')
N5_ANSWER_FIELDS = ('pair_id', 'order', 'status', 'api_s')
N5_APPLY_FIELDS = ('p_same', 'class', 'lr', 'lr_raw')


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


# ------------------------------------------------------------------------------------------------ association with the answer's LR (§1.1)
def association_lr(preds: list[dict], obs: list[dict], p: dict, target_index: int | None, lr: dict, alpha: float,
                   *, exclusive: bool = True) -> dict:
    """``tracker_n1.association`` with the target's row multiplied by LR_j ** alpha (``lr``: observation index -> LR). Every other weight,
    the pruning rule and the exact component solver are N1's. With no LR (or all LR = 1 and alpha = 1) the result is bit-identical."""
    K, M = len(preds), len(obs)
    miss, ratio, gauss_part = N.pair_weights(preds, obs, p)
    if target_index is not None:
        for j, v in lr.items():
            if v != 1.0:
                ratio[target_index][j] *= v ** alpha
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
    elif K:
        for ts, os_ in N.components(miss, ratio, M):
            if not ts or not os_:
                continue
            info['n_components'] += 1
            info['max_component_obs'] = max(info['max_component_obs'], len(os_))
            sub_miss = [miss[i] for i in ts]
            sub_ratio = [[ratio[i][j] if ratio[i][j] / miss[i] >= N.PRUNE_RATIO else 0.0 for j in os_] for i in ts]
            if len(os_) <= N.EXACT_MAX_OBS:
                pa, pm, pu = N.solve_exact(sub_miss, sub_ratio, len(os_))
            else:
                pa, pm, pu, n, trunc = N.solve_beam(sub_miss, sub_ratio, len(os_), p['beam_width'])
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


def members_key(o: dict) -> tuple:
    return tuple(sorted(f"{m['camera_id']}:{m['detection_id']}" for m in o['members']))


def representative(members: tuple, dets: dict) -> dict:
    """The member box with the largest box height; ties by camera id (= tracker_n5_cloud.representative)."""
    best = None
    for m in members:
        cam, did = m.split(':')
        box = [float(v) for v in dets[cam][int(did[1:]) - 1]['bbox']]
        key = (-(box[3] - box[1]), cam, did)
        if best is None or key < best[0]:
            best = (key, {'camera_id': cam, 'detection_id': did, 'box': box})
    return best[1]


def crop_rows(box) -> int:
    x0, y0, x1, y1 = A.pixel_box(box)
    return max(0, y1 - y0) if x1 > x0 else 0


# ------------------------------------------------------------------------------------------------ answer sources (§2.3)
class NullSource:
    """No answers at all (every question NOT_CACHED)."""
    name = 'null'

    def lookup(self, case_id: str, tick: int, members: tuple):
        return None


class CacheSource:
    """The N5 answer cache (#873): E pairs keyed by (case, tick, sorted members); per-pair LR from N5's leave-one-family-out table
    (``apply.json``) and the measured latency of each valid order (``answers.jsonl`` ``api_s``). Whitelisted fields only."""
    name = 'n5-cache'

    def __init__(self, run: Path):
        run = Path(run)
        raws = {f: (run / f).read_bytes() for f in ('pairs.json', 'answers.jsonl', 'apply.json')}
        self.sha256 = {f: sha_bytes(r) for f, r in raws.items()}
        pairs_doc, apply_doc = json.loads(raws['pairs.json']), json.loads(raws['apply.json'])
        if pairs_doc.get('gt_read') is not False or apply_doc.get('gt_read') is not False:
            raise SystemExit('N5_CACHE_NOT_INFERENCE_SIDE')
        if apply_doc.get('missing_answers'):
            raise SystemExit(f"N5_CACHE_INCOMPLETE missing_answers={apply_doc['missing_answers']}")
        ins = apply_doc.get('inputs') or {}           # apply.json must have been computed from these very pairs and answers
        if ins.get('pairs_sha256') != self.sha256['pairs.json'] or ins.get('answers_sha256') != self.sha256['answers.jsonl']:
            raise SystemExit('N5_CACHE_FILES_DO_NOT_BELONG_TOGETHER')
        answers = {}
        for line in raws['answers.jsonl'].decode().splitlines():
            if line.strip():
                r = json.loads(line)
                answers[(r['pair_id'], r['order'])] = {k: r.get(k) for k in N5_ANSWER_FIELDS}
        self.entries = {}
        for raw_pair in pairs_doc['pairs']:
            pr = {k: raw_pair.get(k) for k in N5_PAIR_FIELDS}
            if pr['set'] != 'E':
                continue
            lrp = {k: apply_doc['pairs'][pr['pair_id']].get(k) for k in N5_APPLY_FIELDS}
            orders = [{'valid': answers[(pr['pair_id'], o)]['status'] == 'VALID', 'api_s': answers[(pr['pair_id'], o)]['api_s']}
                      for o in (0, 1) if (pr['pair_id'], o) in answers]
            lat = [x['api_s'] for x in orders if x['valid'] and x['api_s'] is not None]
            key = (pr['case_id'], pr['tick'], tuple(sorted(pr['members'])))
            self.entries[key] = {'valid': lrp['p_same'] is not None, 'lr': lrp['lr'], 'lr_raw': lrp['lr_raw'],
                                 'latencies_s': [float(x) for x in lat], 'class': lrp['class'],
                                 'orders': [{'valid': x['valid'], 'api_s': None if x['api_s'] is None else float(x['api_s'])}
                                            for x in orders]}

    def lookup(self, case_id: str, tick: int, members: tuple):
        return self.entries.get((case_id, tick, members))


class MockSource:
    """Pipeline check only: answers every question deterministically from a hash of its key (full coverage), no GT, no model.
    ``lr_one`` forces LR = 1 while keeping the latencies (exercises the retroactive replay)."""
    name = 'mock'
    TABLE = {'DIFF_HIGH': 0.1, 'DIFF_LOW': 0.5, 'CT': 1.0, 'SAME_LOW': 2.0, 'SAME_HIGH': 8.0}

    def __init__(self, lr_one: bool = False):
        self.lr_one = lr_one

    def lookup(self, case_id: str, tick: int, members: tuple):
        h = int(sha_bytes(f'{case_id}|{tick}|{"|".join(members)}'.encode())[:12], 16)
        cls = list(self.TABLE)[h % 5]
        lr = 1.0 if self.lr_one else self.TABLE[cls]
        return {'valid': True, 'lr': lr, 'lr_raw': lr, 'class': cls,
                'latencies_s': [5.0 + (h >> 8) % 1500 / 100, 5.0 + (h >> 20) % 1500 / 100]}


# ------------------------------------------------------------------------------------------------ the tracker (§1)
class N3Tracker(N.N1Tracker):
    """N1 with answers. Belief state = N1's tracks / id counter / target; display state (active camera, lost counter) follows the rows
    actually written and is never changed by a replay."""

    def __init__(self, case_id: str, cameras: list[str], graph: dict, acquire, reference, source, spec: dict | None = None,
                 p: dict = N.PARAMS, n3: dict = N3_PARAMS):
        super().__init__(cameras, graph, acquire, p)
        self.case_id, self.reference, self.source, self.n3 = case_id, reference, source, n3
        self.spec = dict(DEFAULT_SPEC, **(spec or {}))
        self.obs_at: dict[int, list[dict]] = {}          # observations per tick (inside the window)
        self.snaps: dict[int, tuple] = {}                # belief snapshot after each tick (inside the window)
        self.arrived: dict[int, dict[tuple, float]] = {}  # evidence tick -> {members: LR} of answers that have arrived
        self.pending: dict[int, list[dict]] = {}         # arrival tick -> answers
        self.queue_free_s = 0.0                          # N3-queue: time the next call can be sent
        self.log = {'queries': [], 'replays': 0, 'replay_ticks': 0, 'max_replay_depth': 0, 'accepted': [], 'duplicates': 0,
                    'lr_unmatched': []}
        self.prev_shown = False

    # ---------------------------------------------------------------- belief
    def _snapshot(self) -> tuple:
        return copy.deepcopy(self.tracks), self.next_id, self.target

    def _restore(self, snap: tuple) -> None:
        tracks, self.next_id, self.target = snap
        self.tracks = copy.deepcopy(tracks)

    def _lr_vector(self, tick: int, obs: list[dict]) -> dict:
        lr = self.arrived.get(tick) or {}
        if not lr:
            return {}
        keys = {members_key(o): j for j, o in enumerate(obs)}
        for m in lr:                                   # an arrived answer must name an observation of its evidence tick
            if m not in keys and [tick, list(m)] not in self.log['lr_unmatched']:
                self.log['lr_unmatched'].append([tick, list(m)])
        return {keys[m]: v for m, v in lr.items() if m in keys}

    def _belief_step(self, tick: int, obs: list[dict]):
        """N1 ``step`` up to the display decision: predict, joint association (with LR), update, births, target designation, prune."""
        p = self.p
        preds = []
        for t in self.tracks:
            mu, P, q = N.predict(t, p)
            preds.append({'mu': mu, 'P': P, 'q': q, 'color': t.color})
        ti = next((i for i, t in enumerate(self.tracks) if t.tid == self.target), None)
        asc = association_lr(preds, obs, p, ti, self._lr_vector(tick, obs), self.spec['alpha'], exclusive=self.exclusive)
        had = list(self.tracks)
        for i, t in enumerate(had):
            N.update_track(t, preds[i], obs, asc['p_assign'][i], asc['p_miss'][i], asc['gauss_part'][i], p)
        for j, o in enumerate(obs):
            if asc['p_unexplained'][j] >= p['birth_p']:
                self._new_track(o['xy'], o['color'])
        acquired = False
        acq_tick, acq_xy = self.acquire if self.acquire else (None, None)
        if self.target is None and acq_tick is not None and tick == acq_tick:
            near = [(math.dist(t.mu[:2], acq_xy), -t.q, t.tid) for t in self.tracks if math.dist(t.mu[:2], acq_xy) <= N.ACQUIRE_RADIUS_M]
            self.target = min(near)[2] if near else self._new_track(acq_xy, 'red').tid
            acquired = True
        return asc, had, acquired

    def _run_belief(self, tick: int, obs: list[dict]):
        res = self._belief_step(tick, obs)
        self._prune()
        self.snaps[tick] = self._snapshot()
        return res

    def _replay(self, start: int, end: int) -> None:
        """Restore the snapshot after ``start - 1`` and re-run the belief over ticks start..end (inclusive) with the arrived answers."""
        if start - 1 not in self.snaps:
            raise RuntimeError(f'REPLAY_OUTSIDE_WINDOW {self.case_id} {start}')
        self._restore(self.snaps[start - 1])
        for u in range(start, end + 1):
            _, _, acquired = self._run_belief(u, self.obs_at[u])
            if acquired:
                raise RuntimeError(f'REPLAY_CROSSES_ACQUIRE {self.case_id} {u}')
        self.log['replays'] += 1
        self.log['replay_ticks'] += end - start + 1
        self.log['max_replay_depth'] = max(self.log['max_replay_depth'], end - start + 1)

    # ---------------------------------------------------------------- questions (§1.2, §1.3)
    @staticmethod
    def _orders(ans: dict) -> list[dict]:
        """Every call of the pair in order (valid or not); sources without per-order records give only their valid latencies."""
        return ans.get('orders') or [{'valid': True, 'api_s': x} for x in ans['latencies_s']]

    def _queue(self, tick: int, orders: list[dict]) -> list[float]:
        """N3-queue: every call of the pair (also an invalid one) takes a FIFO slot; returns the completion times of the valid calls."""
        dt, done = self.p['dt_s'], []
        for o in orders:
            send = max(tick * dt, self.queue_free_s)
            self.queue_free_s = send + 1.0 / self.n3['queue_calls_per_s']
            if o['valid'] and o['api_s'] is not None:
                done.append(send + o['api_s'])
        return done

    def _arrival(self, tick: int, ans: dict) -> int:
        dt = self.p['dt_s']
        mode = self.spec['latency']
        if mode == 'zero':
            return tick
        if mode == 'queue':
            done = self._queue(tick, self._orders(ans))
            return tick + max(0, math.ceil(round((max(done) - tick * dt) / dt, 9)))
        return tick + math.ceil(round(max(ans['latencies_s']) / dt, 9))

    def _ask(self, tick: int, obs: list[dict], asc: dict, had: list, dets: dict, last_tick: int) -> list[dict]:
        n3 = self.n3
        if tick % n3['query_stride_ticks'] or self.reference is None:
            return []
        ti = next((i for i, t in enumerate(had) if t.tid == self.target), None)
        if ti is None:
            return []
        p_t = asc['p_assign'][ti]
        if self.spec['trigger'] == 'ambiguous' and self.prev_shown and max(p_t, default=0.0) >= n3['ambiguous_max_p']:
            return []
        cands = sorted([(members_key(o), p_t[j]) for j, o in enumerate(obs) if p_t[j] >= n3['min_p']], key=lambda x: (-x[1], x[0]))
        now = []
        for members, pt in cands[:n3['top_k']]:
            rec = {'t_e': tick, 'members': list(members), 'p_T': N.r6(pt)}
            if crop_rows(representative(members, dets)['box']) < n3['min_crop_rows']:
                self.log['queries'].append({**rec, 'status': 'TOO_SMALL'})
                continue
            ans = self.source.lookup(self.case_id, tick, members)
            if ans is None:
                self.log['queries'].append({**rec, 'status': 'NOT_CACHED'})
                continue
            if not ans['valid'] or not ans['latencies_s']:
                if self.spec['latency'] == 'queue':    # the calls were still sent and occupy the queue
                    self._queue(tick, self._orders(ans))
                self.log['queries'].append({**rec, 'status': 'NO_ANSWER'})
                continue
            lr = 1.0 if self.spec['force_lr_one'] else float(ans[self.spec['lr_field']])
            t_a = self._arrival(tick, ans)
            status = 'ANSWERED'
            if t_a - tick > n3['window_ticks']:
                status = 'LATE_DROPPED'
            elif t_a > last_tick:
                status = 'ARRIVES_AFTER_END'
            self.log['queries'].append({**rec, 'status': status, 'lr': lr, 't_a': t_a, 'class': ans.get('class')})
            if status == 'ANSWERED':
                item = {'t_e': tick, 'members': members, 'lr': lr, 't_a': t_a}
                (now if t_a == tick else self.pending.setdefault(t_a, [])).append(item)
        return now

    def _accept(self, items: list[dict], now: int) -> int | None:
        """Store the arrived answers; returns the earliest evidence tick among the newly accepted ones (None if all were duplicates)."""
        new = []
        for it in items:
            slot = self.arrived.setdefault(it['t_e'], {})
            if it['members'] in slot:
                self.log['duplicates'] += 1             # never expected (one question per evidence tick and observation)
                continue
            slot[it['members']] = it['lr']
            new.append(it['t_e'])
            self.log['accepted'].append({'at': now, 't_e': it['t_e'], 'members': list(it['members']), 't_a': it['t_a']})
        return min(new) if new else None

    # ---------------------------------------------------------------- one tick
    def step3(self, tick: int, cands: list[dict], dets: dict, last_tick: int) -> tuple[dict, dict]:
        obs = N.merge_observations(cands, self.p)
        self.obs_at[tick] = obs
        w = self.n3['window_ticks']
        for old in [k for k in self.obs_at if k < tick - w - 1]:
            del self.obs_at[old]
        for old in [k for k in self.snaps if k < tick - w - 2]:
            del self.snaps[old]
        arriving = self.pending.pop(tick, [])
        if arriving:                                   # answers that arrive now: re-update from their evidence tick to tick - 1
            start = self._accept(arriving, tick)
            if start is not None and start < tick:
                self._replay(start, tick - 1)
        asc, had, acquired = self._belief_step(tick, obs)
        snap_before = self.snaps.get(tick - 1)
        now = self._ask(tick, obs, asc, had, dets, last_tick) if not acquired else []
        if now and self._accept(now, tick) is not None:   # zero-latency answers: redo this tick with them
            if snap_before is None:
                raise RuntimeError(f'NO_SNAPSHOT {self.case_id} {tick}')
            self._restore(snap_before)
            asc, had, acquired = self._belief_step(tick, obs)
        # display: N1 step after the belief (same rule, same order: decision, prune, row)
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


# ------------------------------------------------------------------------------------------------ replay of the 28 cases
def replay_case(case_id: str, rows: list[dict], cameras: list[str], graph: dict, b1_rows: list[dict], source, spec: dict | None = None):
    tr = N3Tracker(case_id, cameras, graph, N.first_acquire(b1_rows), A.reference_of(b1_rows), source, spec)
    last = rows[-1]['tick'] if rows else -1
    out_rows, beliefs = [], []
    for r in rows:
        row, belief = tr.step3(r['tick'], r['cands'], r['dets'], last)
        out_rows.append(row)
        beliefs.append(belief)
    return out_rows, beliefs, tr.log


def run_all(inp: dict, source, spec: dict | None = None) -> dict:
    out = {}
    for cid, meta in sorted(inp['cases'].items()):
        rows, beliefs, log = replay_case(cid, inp['ticks'][cid], meta['cameras'], inp['graph'], inp['b1'][cid], source, spec)
        out[cid] = {'rows': rows, 'beliefs': beliefs, 'log': log}
    return out


def query_counts(res: dict) -> dict:
    """Coverage (§2.3): questions and cache hits only; no answer content, no GT."""
    st: dict[str, int] = {}
    for doc in res.values():
        for q in doc['log']['queries']:
            st[q['status']] = st.get(q['status'], 0) + 1
    asked = sum(v for k, v in st.items() if k != 'TOO_SMALL')
    hit = asked - st.get('NOT_CACHED', 0)
    return {'status': dict(sorted(st.items())), 'questions_excluding_too_small': asked, 'cache_hits': hit,
            'cache_hit_rate': round(hit / asked, 6) if asked else None,
            'valid_answer_coverage': round((asked - st.get('NOT_CACHED', 0) - st.get('NO_ANSWER', 0)) / asked, 6) if asked else None,
            'replays': sum(d['log']['replays'] for d in res.values()),
            'replay_ticks': sum(d['log']['replay_ticks'] for d in res.values()),
            'max_replay_depth': max([d['log']['max_replay_depth'] for d in res.values()] or [0])}


def check_causal(res: dict) -> list[str]:
    """A10 from the acceptance record: every answer entered the belief exactly at its arrival tick (so row t used only answers with
    t_a <= t), inside the window, each ANSWERED question was accepted once, no duplicate, every accepted answer matched an observation."""
    bad, w = [], N3_PARAMS['window_ticks']
    for cid, doc in res.items():
        log = doc['log']
        acc = log['accepted']
        for x in acc:
            if x['at'] != x['t_a'] or not (x['t_e'] <= x['t_a'] <= x['t_e'] + w):
                bad.append(f"A10_ACCEPT_TIME {cid} {x['t_e']}")
        answered = sorted((q['t_e'], q['members'], q['t_a']) for q in log['queries'] if q['status'] == 'ANSWERED')
        if answered != sorted((x['t_e'], x['members'], x['t_a']) for x in acc):
            bad.append(f'A10_ACCEPTED_NE_ANSWERED {cid}')
        if log['duplicates']:
            bad.append(f'A10_DUPLICATES {cid}')
        if log['lr_unmatched']:
            bad.append(f'A10_UNMATCHED {cid}')
        rows = doc.get('rows') or []
        if rows and max(x['at'] for x in acc + [{'at': -1}]) > rows[-1]['tick']:
            bad.append(f'A10_AFTER_END {cid}')
    return bad


def a12(inp: dict, sources: dict) -> dict:
    """A12: with every LR forced to 1, N3 reproduces N1 (rows and beliefs) bit for bit, for each given source."""
    n1 = N.run_all(inp)
    out = {}
    for name, (source, spec) in sources.items():
        res = run_all(inp, source, dict(spec, force_lr_one=True))
        diff = [cid for cid in sorted(inp['cases'])
                if N.dump_bytes(res[cid]['rows']) != N.dump_bytes(n1[cid]['rows'])
                or N.dump_bytes(res[cid]['beliefs']) != N.dump_bytes(n1[cid]['beliefs'])]
        out[name] = {'identical_cases': len(inp['cases']) - len(diff), 'cases': len(inp['cases']), 'differing': diff,
                     'rows_sha256': sha_bytes(N.dump_bytes({c: res[c]['rows'] for c in sorted(res)})),
                     'replays': query_counts(res)['replays'], 'replay_ticks': query_counts(res)['replay_ticks'],
                     'passed': not diff}
    out['n1_rows_sha256'] = sha_bytes(N.dump_bytes({c: n1[c]['rows'] for c in sorted(n1)}))
    return out


def format_gates(inp: dict, res: dict) -> dict:
    """A2-A7 (N1's structural check) and A10 on N3 output; structure only, no accuracy."""
    fails = {}
    for cid, meta in sorted(inp['cases'].items()):
        bad = N.check_format(res[cid]['rows'], inp['b1'][cid], inp['ticks'][cid], meta['cameras'], res[cid]['beliefs'])
        if bad:
            fails[cid] = bad[:5]
    return {'A2_A7_format_failures': fails, 'A10_causal_failures': check_causal(res)}


def write_arms(inp: dict, source, out_dir: Path) -> dict:
    report = {'schema': SCHEMA, 'entry': 'arms', 'identity': 'UNCONFIRMED', 'gt_read': False, 'source': source.name,
              'source_sha256': getattr(source, 'sha256', None), 'n3_parameters': N3_PARAMS, 'n1_parameters': N.PARAMS,
              'code_sha256': {f: sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}, 'arms': {}}
    for arm, spec in ARMS.items():
        res, again = run_all(inp, source, spec), run_all(inp, source, spec)
        report['arms'][arm] = {'deterministic': N.dump_bytes(res) == N.dump_bytes(again), 'questions': query_counts(res),
                               **format_gates(inp, res), 'cases': {}}
        (out_dir / arm).mkdir(parents=True, exist_ok=True)
        for cid, doc in res.items():
            raw = N.dump_bytes({'schema': SCHEMA, 'case_id': cid, 'arm': arm, 'identity': 'UNCONFIRMED', 'rows': doc['rows']})
            (out_dir / arm / f'{cid}.rows.json').write_bytes(raw)
            (out_dir / arm / f'{cid}.log.json').write_bytes(N.dump_bytes(doc['log']))
            report['arms'][arm]['cases'][cid] = {'sha256': sha_bytes(raw), 'ticks': len(doc['rows'])}
    (out_dir / 'arms_report.json').write_text(json.dumps(report, sort_keys=True, indent=1, allow_nan=False) + '\n')
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--entry', choices=['A12', 'mock', 'coverage', 'arms'], required=True)
    ap.add_argument('--pack', type=Path, required=True, help='e8-pack-20261128/pack')
    ap.add_argument('--n5-run', type=Path, help='N5 run directory (pairs.json, answers.jsonl, apply.json); inference side only')
    ap.add_argument('--out', type=Path, help='arms: directory for the per-case rows (LOCAL)')
    ap.add_argument('--report', type=Path, help='where to write the JSON report')
    a = ap.parse_args(argv)
    code = {f: sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}
    inp = N.load(N.Pack(a.pack))
    if a.entry == 'A12':
        sources = {'null': (NullSource(), {}), 'mock_lr1_measured_latency': (MockSource(lr_one=True), {}),
                   'mock_lr1_zero_latency': (MockSource(lr_one=True), {'latency': 'zero'}),
                   'mock_lr1_queue': (MockSource(lr_one=True), {'latency': 'queue'})}
        if a.n5_run:
            sources['n5_cache_lr1'] = (CacheSource(a.n5_run), {})
        report = {'schema': SCHEMA, 'entry': 'A12', 'gt_read': False, 'a12': a12(inp, sources)}
        report['passed'] = all(v['passed'] for k, v in report['a12'].items() if isinstance(v, dict))
    elif a.entry == 'mock':
        res, again = run_all(inp, MockSource()), run_all(inp, MockSource())
        report = {'schema': SCHEMA, 'entry': 'mock', 'gt_read': False, 'deterministic': N.dump_bytes(res) == N.dump_bytes(again),
                  'questions': query_counts(res), **format_gates(inp, res),
                  'note': 'mock answers (hash of the key), pipeline check only: no GT, no score, not a result'}
        report['passed'] = report['deterministic'] and not report['A2_A7_format_failures'] and not report['A10_causal_failures']
    elif a.entry == 'coverage':
        src = CacheSource(a.n5_run)
        report = {'schema': SCHEMA, 'entry': 'coverage', 'gt_read': False, 'source_sha256': src.sha256,
                  'arms': {arm: query_counts(run_all(inp, src, spec)) for arm, spec in ARMS.items()},
                  'note': 'question and cache-hit counts only (no GT, no display rate); may not be used to change any rule (D469)'}
        report['passed'] = True
    else:
        report = write_arms(inp, CacheSource(a.n5_run), a.out)
        report['passed'] = all(v['deterministic'] and not v['A2_A7_format_failures'] and not v['A10_causal_failures']
                               for v in report['arms'].values())
    report['code_sha256'] = code
    report['pack_manifest_sha256'] = N.PACK_MANIFEST_SHA
    if code != {f: sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    if a.report:
        a.report.parent.mkdir(parents=True, exist_ok=True)
        a.report.write_text(json.dumps(report, sort_keys=True, indent=1, allow_nan=False) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k not in ('code_sha256',)}, indent=1, sort_keys=True)[:4000])
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
