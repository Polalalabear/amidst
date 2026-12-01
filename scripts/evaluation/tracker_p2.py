"""#886 / #845, P2 "confirmation continuation": N3 with the answers carried along the observation track. INFERENCE SIDE (``gt_read: false``).

Preregistration: ``docs/evaluation/TRACKER_P2_CONTINUATION_20261201.md`` (confirmed D484, SHA-256 9e5f9102...b948). An answered observation
(likelihood ratio LR0 > 1 or < 1) opens a track at its evidence tick t_e. At each later tick u = t_e+1 .. t_e+k the track follows the
observation itself (same colour, inside the gate, unique nearest with a ratio test, mutually nearest) and multiplies the target's edge to
that observation by clip(LR0, 1/c, c) ** (rho ** age). Nothing but the observations (ground point, colour, member keys) and the answers
that have arrived is read; the carry is recomputed from them at every tick (no state), so the N3 retroactive replay stays consistent. With
``k_ticks`` = 0 (or every LR = 1) the program is N3 (N1) bit for bit. N1 and N3 are imported unchanged.

Reads the E8 pack and the N5 answer cache (inference-side fields only, through N3); opens no Ground Truth file, imports no scoring module
and no network path. Identity stays UNCONFIRMED. 0 paid calls.

  PYTHONPATH=src python scripts/evaluation/tracker_p2.py --entry gates --pack <e8-pack/pack> [--n5-run <run>] --report <json>
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n6_appearance as A  # noqa: E402

SCHEMA = 'amidst.tracker-p2.v1'
CODE_FILES = ('scripts/evaluation/tracker_p2.py',) + N3.CODE_FILES

# the preregistered P2 settings (§2.2 and the JSON block of §9); a test compares this dict with the document text
P2_PARAMS = {'k_ticks': 10, 'rho_per_tick': 0.9, 'lr_cap': 5.0, 'link_gate_m': 1.5, 'link_margin_ratio': 2.0, 'carry_negative': True,
             'alpha': 1.0}
# the preregistered descriptive arms (§3); names -> overrides of P2_PARAMS (oracle-full line only)
SENSITIVITY = {
    'P2-pos': {'carry_negative': False},
    'P2-k5': {'k_ticks': 5},
    'P2-k25': {'k_ticks': 25, 'rho_per_tick': 0.95},
    'P2-k50': {'k_ticks': 50, 'rho_per_tick': 0.97},
    'P2-nodecay': {'rho_per_tick': 1.0},
}
CEIL_N3 = {'query_stride_ticks': 1}          # §3 CEIL-every-tick: ask at every tick (oracle-full, no P2)
OFF = {'k_ticks': 0}                          # P2 switched off = N3


def sha_bytes(raw: bytes) -> str:
    return N3.sha_bytes(raw)


# ------------------------------------------------------------------------------------------------ the observation link (§2.3)
def link(prev_obs: list, ia: int, cur_obs: list, p2: dict) -> tuple[int | None, str]:
    """Successor of observation ``ia`` of the previous tick among the observations of this tick: (index, 'OK') or (None, reason).
    Same colour, inside the gate, unique nearest (second nearest at least ``link_margin_ratio`` times as far), mutually nearest."""
    head = prev_obs[ia]
    if not cur_obs:
        return None, 'NO_LINK'
    same = [(math.dist(head['xy'], o['xy']), j) for j, o in enumerate(cur_obs) if o['color'] == head['color']]
    if not same:
        return None, 'COLOR'
    same.sort()
    d1, j1 = same[0]
    if d1 > p2['link_gate_m']:
        return None, 'GATE'
    if len(same) > 1:
        d2 = same[1][0]
        if not (d2 > d1 and d2 >= p2['link_margin_ratio'] * d1):
            return None, 'AMBIGUOUS'
    cur = cur_obs[j1]
    d_head = math.dist(cur['xy'], head['xy'])
    for ib, o in enumerate(prev_obs):
        if ib != ia and o['color'] == cur['color'] and math.dist(cur['xy'], o['xy']) <= d_head:
            return None, 'NOT_MUTUAL'
    return j1, 'OK'


def carry_factor(lr0: float, age: int, p2: dict) -> float:
    """clip(LR0, 1/c, c) ** (rho ** age): never stronger than a fresh answer, towards 1 with age (§2.2)."""
    c = p2['lr_cap']
    return min(max(lr0, 1.0 / c), c) ** (p2['rho_per_tick'] ** age)


# ------------------------------------------------------------------------------------------------ the tracker
class P2Tracker(N3.N3Tracker):
    """N3 with the answers carried along the observation tracks. Only ``_lr_vector`` (and the recording of what was applied) differs."""

    def __init__(self, *args, p2: dict = P2_PARAMS, **kw):
        super().__init__(*args, **kw)
        self.p2 = dict(p2)
        self._in_replay = False
        self._memo: dict[tuple, tuple] = {}              # (t_e, members, u) -> (index in obs_at[u] or None, reason): geometry only
        self.log['carry'] = []                           # applications that shaped a written row: [tick, t_e, source members, age, lr_carry, successor members]
        self.log['chain_end'] = {}                       # reason -> number of tracks that ended that way
        self._ended: set = set()

    # ---- geometry
    def _path_step(self, t_e: int, members: tuple, u: int) -> tuple[int | None, str]:
        """Index in ``obs_at[u]`` of the track (t_e, members) at tick u, or (None, reason). Pure function of the observations."""
        key = (t_e, members, u)
        if key in self._memo:
            return self._memo[key]
        if u == t_e:
            idx = {N3.members_key(o): j for j, o in enumerate(self.obs_at[t_e])}.get(members)
            out = (idx, 'OK' if idx is not None else 'NO_LINK')
        else:
            prev_j, why = self._path_step(t_e, members, u - 1)
            out = (None, why) if prev_j is None else link(self.obs_at[u - 1], prev_j, self.obs_at[u], self.p2)
        self._memo[key] = out
        return out

    def _carry_vector(self, tick: int, obs: list, fresh: dict) -> tuple[dict, list]:
        """{observation index: carried LR} at ``tick`` from every accepted answer of the last k ticks, and the application records."""
        p2 = self.p2
        k = p2['k_ticks']
        if k <= 0:
            return {}, []
        best: dict[int, tuple] = {}                       # j -> (t_e, lr_carry, age, members): the newest evidence wins (S4)
        ended = []
        for t_e in sorted(self.arrived):
            if not (t_e < tick <= t_e + k):
                continue
            for members, lr0 in sorted(self.arrived[t_e].items()):
                if lr0 == 1.0 or (lr0 < 1.0 and not p2['carry_negative']):
                    continue
                j, why = None, 'OK'
                for u in range(t_e + 1, tick + 1):
                    j, why = self._path_step(t_e, members, u)
                    if j is None:
                        break
                    if u < tick and N3.members_key(self.obs_at[u][j]) in (self.arrived.get(u) or {}):
                        j, why = None, 'FRESH_ANSWER'       # S3: a fresh answer on the successor takes over
                        break
                if j is None:
                    ended.append(((t_e, members), why))
                    continue
                if j in fresh:                                          # S3 at this tick
                    ended.append(((t_e, members), 'FRESH_ANSWER'))
                    continue
                age = tick - t_e
                if j not in best or t_e > best[j][0]:
                    if j in best:
                        ended.append(((best[j][0], best[j][3]), 'SUPERSEDED'))
                    best[j] = (t_e, carry_factor(lr0, age, p2), age, members)
                else:
                    ended.append(((t_e, members), 'SUPERSEDED'))
        vec = {j: v[1] for j, v in best.items()}
        recs = [[tick, v[0], list(v[3]), v[2], v[1], list(N3.members_key(obs[j]))] for j, v in sorted(best.items())]
        if not self._in_replay:
            for key, why in ended:
                if key not in self._ended:
                    self._ended.add(key)
                    self.log['chain_end'][why] = self.log['chain_end'].get(why, 0) + 1
        return vec, recs

    def _lr_vector(self, tick: int, obs: list) -> dict:
        fresh = super()._lr_vector(tick, obs)
        vec, recs = self._carry_vector(tick, obs, fresh)
        self._last_carry = recs
        out = dict(vec)
        out.update(fresh)                                  # a fresh answer is never overridden by a carry
        return out

    def _belief_step(self, tick: int, obs: list):
        res = super()._belief_step(tick, obs)
        if not self._in_replay:                            # the last non-replay call of a tick is the one that wrote the row
            while self.log['carry'] and self.log['carry'][-1][0] == tick:      # a zero-latency redo of this tick replaces the first pass
                self.log['carry'].pop()
            self.log['carry'].extend(self._last_carry)
        return res

    def _replay(self, start: int, end: int) -> None:
        self._in_replay = True
        try:
            super()._replay(start, end)
        finally:
            self._in_replay = False


# ------------------------------------------------------------------------------------------------ replay of the 28 cases
def replay_case(case_id: str, rows: list[dict], cameras: list[str], graph: dict, b1_rows: list[dict], source, spec: dict | None = None,
                p2: dict = P2_PARAMS, n3: dict = N3.N3_PARAMS):
    tr = P2Tracker(case_id, cameras, graph, N.first_acquire(b1_rows), A.reference_of(b1_rows), source, spec, n3=n3, p2=p2)
    last = rows[-1]['tick'] if rows else -1
    out_rows, beliefs = [], []
    for r in rows:
        row, belief = tr.step3(r['tick'], r['cands'], r['dets'], last)
        out_rows.append(row)
        beliefs.append(belief)
    return out_rows, beliefs, tr.log


def run_all(inp: dict, source, spec: dict | None = None, p2: dict = P2_PARAMS, n3: dict = N3.N3_PARAMS) -> dict:
    out = {}
    for cid, meta in sorted(inp['cases'].items()):
        rows, beliefs, log = replay_case(cid, inp['ticks'][cid], meta['cameras'], inp['graph'], inp['b1'][cid], source, spec, p2, n3)
        out[cid] = {'rows': rows, 'beliefs': beliefs, 'log': log}
    return out


def check_carry_causal(res: dict) -> list[str]:
    """A14: every carry that shaped a written row came from an answer accepted at or before that row's tick, inside k ticks, and from
    an answered (never a cached-but-unanswered) observation."""
    bad = []
    for cid, doc in res.items():
        acc = {(x['t_e'], tuple(x['members'])): x['at'] for x in doc['log']['accepted']}
        for tick, t_e, members, age, lr, _succ in doc['log'].get('carry', []):
            at = acc.get((t_e, tuple(members)))
            if at is None or at > tick:
                bad.append(f'A14_CARRY_BEFORE_ARRIVAL {cid} {tick} {t_e}')
            if age != tick - t_e or age < 1:
                bad.append(f'A14_CARRY_AGE {cid} {tick} {t_e}')
    return bad


def format_gates(inp: dict, res: dict) -> dict:
    fails = {}
    for cid, meta in sorted(inp['cases'].items()):
        bad = N.check_format(res[cid]['rows'], inp['b1'][cid], inp['ticks'][cid], meta['cameras'], res[cid]['beliefs'])
        if bad:
            fails[cid] = bad[:5]
    return {'A2_A7_format_failures': fails, 'A10_causal_failures': N3.check_causal(res), 'A14_carry_failures': check_carry_causal(res)}


def carry_counts(res: dict) -> dict:
    """Descriptive, no GT: carry applications (positive / negative), the tracks' end reasons."""
    pos = neg = 0
    ends: dict[str, int] = {}
    for doc in res.values():
        for _, _, _, _, lr, _ in doc['log'].get('carry', []):
            pos += lr > 1.0
            neg += lr < 1.0
        for k, v in doc['log'].get('chain_end', {}).items():
            ends[k] = ends.get(k, 0) + v
    return {'applications': pos + neg, 'positive': pos, 'negative': neg, 'track_ends': dict(sorted(ends.items()))}


def same_as_n3(inp: dict, source, spec: dict | None, p2: dict) -> dict:
    """G1: P2 with the given settings against N3 (rows, beliefs and answer logs), bit for bit."""
    a, b = run_all(inp, source, spec, p2), N3.run_all(inp, source, spec)
    diff = [cid for cid in sorted(inp['cases'])
            if N.dump_bytes(a[cid]['rows']) != N.dump_bytes(b[cid]['rows']) or N.dump_bytes(a[cid]['beliefs']) != N.dump_bytes(b[cid]['beliefs'])
            or N.dump_bytes(a[cid]['log']['queries']) != N.dump_bytes(b[cid]['log']['queries'])]
    return {'identical_cases': len(inp['cases']) - len(diff), 'cases': len(inp['cases']), 'differing': diff, 'passed': not diff,
            'carry': carry_counts(a)}


def gates(inp: dict, sources: dict, p2: dict = P2_PARAMS) -> dict:
    """G1 (k = 0 is N3), G1b / G6 (every LR = 1 with the carry on is N1), G5 (two runs identical) and the format / causal gates."""
    out = {'G1_k0_equals_n3': {}, 'G6_lr_one_equals_n1': {}, 'G5_deterministic': {}, 'format_causal': {}}
    n1 = N.run_all(inp)
    for name, (source, spec) in sources.items():
        out['G1_k0_equals_n3'][name] = same_as_n3(inp, source, spec, dict(p2, k_ticks=0))
        res = run_all(inp, source, dict(spec, force_lr_one=True), p2)
        diff = [cid for cid in sorted(inp['cases'])
                if N.dump_bytes(res[cid]['rows']) != N.dump_bytes(n1[cid]['rows'])
                or N.dump_bytes(res[cid]['beliefs']) != N.dump_bytes(n1[cid]['beliefs'])]
        out['G6_lr_one_equals_n1'][name] = {'identical_cases': len(inp['cases']) - len(diff), 'cases': len(inp['cases']),
                                            'differing': diff, 'passed': not diff, 'carry': carry_counts(res)}
        r1, r2 = run_all(inp, source, spec, p2), run_all(inp, source, spec, p2)
        out['G5_deterministic'][name] = {'passed': N.dump_bytes(r1) == N.dump_bytes(r2), 'carry': carry_counts(r1)}
        out['format_causal'][name] = format_gates(inp, r1)
    out['passed'] = (all(v['passed'] for k in ('G1_k0_equals_n3', 'G6_lr_one_equals_n1', 'G5_deterministic') for v in out[k].values())
                     and all(not v['A2_A7_format_failures'] and not v['A10_causal_failures'] and not v['A14_carry_failures']
                             for v in out['format_causal'].values()))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--entry', choices=['gates'], required=True)
    ap.add_argument('--pack', type=Path, required=True, help='e8-pack-20261128/pack')
    ap.add_argument('--n5-run', type=Path, help='N5 run directory (inference-side fields only); adds the cache source to the gates')
    ap.add_argument('--report', type=Path, help='where to write the JSON report')
    a = ap.parse_args(argv)
    code = {f: sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}
    inp = N.load(N.Pack(a.pack))
    sources = {'null': (N3.NullSource(), {}), 'mock': (N3.MockSource(), {}), 'mock_zero_latency': (N3.MockSource(), {'latency': 'zero'})}
    if a.n5_run:
        sources['n5_cache'] = (N3.CacheSource(a.n5_run), {})
    report = {'schema': SCHEMA, 'entry': 'gates', 'gt_read': False, 'p2_parameters': P2_PARAMS, 'gates': gates(inp, sources)}
    report['passed'] = report['gates']['passed']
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
