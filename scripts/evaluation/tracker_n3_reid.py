"""#882 / #845: N3-L = N3 with the local pretrained re-ID score (N6b, OSNet-AIN) as PROVISIONAL evidence while the cloud answer is in
flight. INFERENCE SIDE (``gt_read: false``).

Preregistration: issue #882 (confirmed D473). At the question tick t_e every question that is not TOO_SMALL gets LR_temp =
clamp(exp(L_reid(representative box)), 1/20, 20) at once (N3's zero-latency path). When the cloud answer of the same (t_e, members)
arrives, its LR REPLACES LR_temp (withdraw, not stack) and the belief is replayed from t_e with N3's retroactive machinery. Questions
with no cloud answer keep LR_temp. ``L_reid`` is the frozen N6 inference-side score (self-supervised, leave-one-family-out; no GT); N1,
N3, N5 and N6 settings are all frozen. Nothing is fitted here, no call is made, nothing is charged. Identity stays UNCONFIRMED.

  PYTHONPATH=src python scripts/evaluation/tracker_n3_reid.py --entry A12L --pack <pack> --n5-run <run> --reid <scores.json> --report <json>
  PYTHONPATH=src python scripts/evaluation/tracker_n3_reid.py --entry counts --pack <pack> --n5-run <run> --reid <scores.json> --report <json>
  PYTHONPATH=src python scripts/evaluation/tracker_n3_reid.py --entry arms --pack <pack> --n5-run <run> --reid <scores.json> --out <dir>
"""
from __future__ import annotations

import argparse
import hashlib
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

SCHEMA = 'amidst.tracker-n3-reid.v1'
CODE_FILES = ('scripts/evaluation/tracker_n3_reid.py',) + N3.CODE_FILES
LR_CLAMP = 20.0                                   # #882 §1.1: [1/20, 20], as N5 / N3
REID_FIELD_INDEX = 7                              # scores.json det_fields[7] == 'L_reid'
# #882 §2
L_ARMS = {
    'N3-L': {'temp': 'all'},
    'N3-L-fill': {'temp': 'fill'},
    'N3-L-wait': {'temp': 'wait'},
    'N3-L-stack': {'temp': 'all', 'stack': True},
    'N3-L-half': {'temp': 'all', 'temp_power': 0.5},
}
REFERENCE_ARMS = {'N3': {}, 'N3-0lat': {'latency': 'zero'}}     # N3 reproduced (hash = #879) and its zero-latency reference
DEFAULT_L = {'temp': 'all', 'stack': False, 'temp_power': 1.0, 'force_temp_one': False}
CACHE_HIT = ('ANSWERED', 'ARRIVES_AFTER_END', 'LATE_DROPPED', 'NO_ANSWER')


# ------------------------------------------------------------------------------------------------ the frozen N6 re-ID score
def _no_duplicate_keys(pairs):
    """Input boundary: a JSON object with the same key twice (e.g. one detection with two scores) is rejected, not silently resolved."""
    out = {}
    for k, v in pairs:
        if k in out:
            raise SystemExit(f'REID_DUPLICATE_KEY {k}')
        out[k] = v
    return out


class ReidScores:
    """``L_reid`` of every detection from the N6 inference-side score file. Whitelist: schema, gt_read, identity, det_fields and the
    eighth value of every detection; nothing else (in particular nothing of the scoring side) is kept."""

    def __init__(self, path: Path):
        raw = Path(path).read_bytes()
        self.sha256 = hashlib.sha256(raw).hexdigest()
        doc = json.loads(raw, object_pairs_hook=_no_duplicate_keys)
        if doc.get('gt_read') is not False or doc.get('schema') != 'amidst.tracker-n6.scores.v1':
            raise SystemExit('REID_SCORES_NOT_INFERENCE_SIDE')
        if doc['det_fields'][REID_FIELD_INDEX] != 'L_reid':
            raise SystemExit('REID_FIELD_MOVED')
        self.L = {cid: {k: v[REID_FIELD_INDEX] for k, v in c['dets'].items()} for cid, c in doc['cases'].items()}

    def lr(self, case_id: str, tick: int, rep: dict):
        v = self.L.get(case_id, {}).get(f"{tick}|{rep['camera_id']}|{rep['detection_id']}")
        if v is None:
            return None
        return min(LR_CLAMP, max(1.0 / LR_CLAMP, math.exp(v)))


class FixedReid:
    """Tests and A12-L: the same LR_temp for every question (None = no score)."""
    sha256 = None

    def __init__(self, value):
        self.value = value

    def lr(self, case_id, tick, rep):
        return self.value


# ------------------------------------------------------------------------------------------------ the tracker
class N3LTracker(N3.N3Tracker):
    """N3 with provisional LRs. ``self.arrived`` keeps the cloud LRs (N3's dict); ``self.temp`` keeps the provisional ones; the LR used
    for (t_e, members) is cloud if it has arrived (or temp x cloud with ``stack``), else temp."""

    def __init__(self, *args, reid=None, lspec: dict | None = None, **kw):
        super().__init__(*args, **kw)
        self.reid = reid
        self.lspec = dict(DEFAULT_L, **(lspec or {}))
        self.temp: dict[int, dict[tuple, float]] = {}
        self.log['temp'] = []
        self.log['temp_unmatched'] = []

    def _lr_vector(self, tick: int, obs: list[dict]) -> dict:
        """Cloud LRs through N3 (which also records unmatched answers), then the provisional ones: cloud wins (or temp x cloud with
        ``stack``); a provisional LR is used only while no cloud LR of the same key has arrived."""
        out = super()._lr_vector(tick, obs)
        temp = self.temp.get(tick) or {}
        if not temp:
            return out
        keys = {N3.members_key(o): j for j, o in enumerate(obs)}
        for k, v in temp.items():
            if k not in keys:
                if [tick, list(k)] not in self.log['temp_unmatched']:
                    self.log['temp_unmatched'].append([tick, list(k)])
                continue
            j = keys[k]
            if j in out:
                if self.lspec['stack']:
                    out[j] = out[j] * v
            else:
                out[j] = v
        return dict(sorted(out.items()))

    def _accept(self, items: list[dict], now: int) -> int | None:
        """Cloud answers go through N3's ``_accept`` (acceptance record, duplicate count, None when nothing new); provisional LRs are
        kept apart in ``self.temp`` (never in N3's acceptance record) and a second provisional LR for the same key is a conflict.
        Returns the earliest evidence tick among everything newly stored, or None."""
        cloud = [it for it in items if not it.get('temp')]
        starts = []
        if cloud:
            s = super()._accept(cloud, now)
            if s is not None:
                starts.append(s)
        for it in items:
            if not it.get('temp'):
                continue
            store = self.temp.setdefault(it['t_e'], {})
            if it['members'] in store:
                raise RuntimeError(f"DUPLICATE_PROVISIONAL_EVIDENCE {self.case_id} {it['t_e']}")
            store[it['members']] = it['lr']
            starts.append(it['t_e'])
        return min(starts) if starts else None

    def _ask(self, tick: int, obs: list[dict], asc: dict, had: list, dets: dict, last_tick: int) -> list[dict]:
        n_before = len(self.log['queries'])
        now = super()._ask(tick, obs, asc, had, dets, last_tick)
        mode = self.lspec['temp']
        for q in self.log['queries'][n_before:]:
            st = q['status']
            if st == 'TOO_SMALL':
                continue
            if mode == 'fill' and st != 'NOT_CACHED':
                continue
            if mode == 'wait' and st not in CACHE_HIT:
                continue
            members = tuple(q['members'])
            v = self.reid.lr(self.case_id, tick, N3.representative(members, dets))
            if v is None:
                q['temp_status'] = 'NO_REID'
                continue
            lr = 1.0 if self.lspec['force_temp_one'] else v ** self.lspec['temp_power']
            q['temp_status'], q['lr_temp'] = 'APPLIED', lr
            self.log['temp'].append({'t_e': tick, 'members': list(members), 'lr_temp': lr, 'cloud_status': st,
                                     'lr_cloud': q.get('lr'), 't_a': q.get('t_a') if st == 'ANSWERED' else None})
            now.append({'t_e': tick, 'members': members, 'lr': lr, 't_a': tick, 'temp': True})
        return now

    def effective(self) -> list[dict]:
        """A14: the LR finally in force for every provisional key (inside the kept window)."""
        out = []
        for t_e in sorted(self.temp):
            for k in sorted(self.temp[t_e]):
                cloud = (self.arrived.get(t_e) or {}).get(k)
                eff = self.temp[t_e][k] if cloud is None else (cloud * self.temp[t_e][k] if self.lspec['stack'] else cloud)
                out.append({'t_e': t_e, 'members': list(k), 'lr_temp': self.temp[t_e][k], 'lr_cloud': cloud, 'lr_effective': eff})
        return out


def replay_case(case_id, rows, cameras, graph, b1_rows, source, reid, spec=None, lspec=None):
    tr = N3LTracker(case_id, cameras, graph, N.first_acquire(b1_rows), A.reference_of(b1_rows), source, spec, reid=reid, lspec=lspec)
    last = rows[-1]['tick'] if rows else -1
    out_rows, beliefs = [], []
    for r in rows:
        row, belief = tr.step3(r['tick'], r['cands'], r['dets'], last)
        out_rows.append(row)
        beliefs.append(belief)
    tr.log['effective'] = tr.effective()
    return out_rows, beliefs, tr.log


def run_all(inp: dict, source, reid, spec=None, lspec=None) -> dict:
    out = {}
    for cid, meta in sorted(inp['cases'].items()):
        rows, beliefs, log = replay_case(cid, inp['ticks'][cid], meta['cameras'], inp['graph'], inp['b1'][cid], source, reid, spec, lspec)
        out[cid] = {'rows': rows, 'beliefs': beliefs, 'log': log}
    return out


def temp_counts(res: dict) -> dict:
    """Provisional-evidence counts (no GT): applied, replaced by a cloud LR, kept (by cloud status), and direction agreement of the
    replaced ones (both > 1 or both < 1; inference-side values only)."""
    c = {'applied': 0, 'replaced_by_cloud': 0, 'kept_by_cloud_status': {}, 'no_reid': 0, 'agree': 0, 'disagree': 0, 'either_one': 0}
    for doc in res.values():
        for q in doc['log']['queries']:
            if q.get('temp_status') == 'NO_REID':
                c['no_reid'] += 1
        for t in doc['log']['temp']:
            c['applied'] += 1
            if t['cloud_status'] == 'ANSWERED':
                c['replaced_by_cloud'] += 1
                a, b = t['lr_temp'], t['lr_cloud']
                if a == 1.0 or b == 1.0:
                    c['either_one'] += 1
                elif (a > 1) == (b > 1):
                    c['agree'] += 1
                else:
                    c['disagree'] += 1
            else:
                c['kept_by_cloud_status'][t['cloud_status']] = c['kept_by_cloud_status'].get(t['cloud_status'], 0) + 1
    c['kept_by_cloud_status'] = dict(sorted(c['kept_by_cloud_status'].items()))
    return c


def check_a14(res: dict, stack: bool) -> list[str]:
    """A14 (bookkeeping): every provisional LR is stored under its t_e, a cloud LR never arrives before its t_e (t_a == t_e is legal with
    zero latency) and, once the cloud LR arrived inside the segment, the LR in force equals the cloud LR (or temp x cloud with stack); a
    key without an arrived cloud LR keeps LR_temp. That the replay really withdraws LR_temp from the belief is tested on synthetic data
    (tests/evaluation/test_tracker_n3_reid.py, non-neutral LRs, and the same test fails with the replay disabled)."""
    bad = []
    for cid, doc in res.items():
        if doc['log'].get('temp_unmatched'):
            bad.append(f'A14_TEMP_UNMATCHED {cid}')
        for e in doc['log']['effective']:
            want = e['lr_temp'] if e['lr_cloud'] is None else (e['lr_temp'] * e['lr_cloud'] if stack else e['lr_cloud'])
            if e['lr_effective'] != want:
                bad.append(f"A14 {cid} {e['t_e']}")
        for t in doc['log']['temp']:
            if t['cloud_status'] == 'ANSWERED' and not t['t_e'] <= t['t_a']:
                bad.append(f"A14_ARRIVAL {cid} {t['t_e']}")
    return bad


def a12l(inp: dict, sources: dict) -> dict:
    """A12-L: with every LR_temp forced to 1, each N3-L arm reproduces N3 (same source, same N3 spec) bit for bit (rows and beliefs)."""
    out = {}
    for name, (source, spec) in sources.items():
        n3 = N3.run_all(inp, source, spec)
        ref = N.dump_bytes({c: n3[c]['rows'] for c in sorted(n3)})
        for arm, lspec in L_ARMS.items():
            res = run_all(inp, source, FixedReid(3.0), spec, dict(lspec, force_temp_one=True))
            diff = [c for c in sorted(inp['cases']) if N.dump_bytes(res[c]['rows']) != N.dump_bytes(n3[c]['rows'])
                    or N.dump_bytes(res[c]['beliefs']) != N.dump_bytes(n3[c]['beliefs'])]
            out[f'{name}/{arm}'] = {'identical_cases': len(inp['cases']) - len(diff), 'cases': len(inp['cases']), 'differing': diff,
                                    'temp_applied': temp_counts(res)['applied'], 'passed': not diff}
        out[f'{name}/N3_rows_sha256'] = N3.sha_bytes(ref)
    return out


def write_arms(inp: dict, source, reid, out_dir: Path) -> dict:
    report = {'schema': SCHEMA, 'entry': 'arms', 'identity': 'UNCONFIRMED', 'gt_read': False, 'source_sha256': source.sha256,
              'reid_sha256': reid.sha256, 'n3_parameters': N3.N3_PARAMS, 'n1_parameters': N.PARAMS, 'lr_clamp': LR_CLAMP,
              'code_sha256': {f: N3.sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}, 'arms': {}}
    plan = {**{a: ('n3', s, None) for a, s in REFERENCE_ARMS.items()}, **{a: ('l', {}, ls) for a, ls in L_ARMS.items()}}
    for arm, (kind, spec, lspec) in plan.items():
        def go():
            return N3.run_all(inp, source, spec) if kind == 'n3' else run_all(inp, source, reid, spec, lspec)
        res, again = go(), go()
        entry = {'deterministic': N.dump_bytes(res) == N.dump_bytes(again), 'questions': N3.query_counts(res),
                 **N3.format_gates(inp, res), 'cases': {}}
        if kind == 'l':
            entry['temp'] = temp_counts(res)
            entry['A14_failures'] = check_a14(res, bool(lspec.get('stack')))
        (out_dir / arm).mkdir(parents=True, exist_ok=True)
        for cid, doc in res.items():
            raw = N.dump_bytes({'schema': N3.SCHEMA if kind == 'n3' else SCHEMA, 'case_id': cid, 'arm': arm, 'identity': 'UNCONFIRMED',
                                'rows': doc['rows']})
            (out_dir / arm / f'{cid}.rows.json').write_bytes(raw)
            (out_dir / arm / f'{cid}.log.json').write_bytes(N.dump_bytes(doc['log']))
            entry['cases'][cid] = {'sha256': N3.sha_bytes(raw), 'ticks': len(doc['rows'])}
        report['arms'][arm] = entry
    (out_dir / 'arms_report.json').write_text(json.dumps(report, sort_keys=True, indent=1, allow_nan=False) + '\n')
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--entry', choices=['A12L', 'counts', 'arms'], required=True)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--n5-run', type=Path, required=True)
    ap.add_argument('--reid', type=Path, help='N6 inference-side scores.json (not read by A12L)')
    ap.add_argument('--out', type=Path)
    ap.add_argument('--report', type=Path)
    a = ap.parse_args(argv)
    code = {f: N3.sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}
    inp = N.load(N.Pack(a.pack))
    cache = N3.CacheSource(a.n5_run)
    if a.entry == 'A12L':                 # before any L_reid is read (#882 §4)
        sources = {'null': (N3.NullSource(), {}), 'mock_lr1': (N3.MockSource(lr_one=True), {}), 'n5_cache': (cache, {})}
        report = {'schema': SCHEMA, 'entry': 'A12L', 'gt_read': False, 'reid_read': False, 'a12l': a12l(inp, sources)}
        report['passed'] = all(v['passed'] for v in report['a12l'].values() if isinstance(v, dict))
    elif a.entry == 'counts':             # counts only: questions, re-ID availability; no rows, no GT (D469 precedent)
        reid = ReidScores(a.reid)
        arms = {}
        for arm, lspec in L_ARMS.items():
            res = run_all(inp, cache, reid, None, lspec)
            arms[arm] = {'questions': N3.query_counts(res), 'temp': {k: v for k, v in temp_counts(res).items()
                                                                     if k in ('applied', 'replaced_by_cloud', 'kept_by_cloud_status', 'no_reid')}}
        report = {'schema': SCHEMA, 'entry': 'counts', 'gt_read': False, 'reid_sha256': reid.sha256, 'source_sha256': cache.sha256,
                  'arms': arms, 'note': 'question / provisional-evidence counts only; no rows, no display rate, no GT; may not change rules'}
        report['passed'] = True
    else:
        report = write_arms(inp, cache, ReidScores(a.reid), a.out)
        report['passed'] = all(v['deterministic'] and not v['A2_A7_format_failures'] and not v['A10_causal_failures']
                               and not v.get('A14_failures') for v in report['arms'].values())
    report['code_sha256'] = code
    report['pack_manifest_sha256'] = N.PACK_MANIFEST_SHA
    if code != {f: N3.sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    if a.report:
        a.report.parent.mkdir(parents=True, exist_ok=True)
        a.report.write_text(json.dumps(report, sort_keys=True, indent=1, allow_nan=False) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'code_sha256'}, indent=1, sort_keys=True)[:4000])
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
