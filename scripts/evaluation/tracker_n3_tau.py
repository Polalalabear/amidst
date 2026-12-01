"""#880 / #845: the N3 display-threshold sweep, INFERENCE SIDE (``gt_read: false``). Preregistration: issue #880 (confirmed D472).

Replays N3 (``tracker_n3``, every rule of D469 unchanged) and N1 with ``tau_show`` in {0.2, ..., 0.9}; only the display threshold
changes. Gates before any scoring: G1 (N3-tau0.5 = the N3 main arm of #879; N1-tau0.5 = N1), G2 (the eight N3 arms have bit-identical
question logs and belief records: tau must not feed back into the belief; if not, stop), G3 (two replays bit-identical, format A2-A7 and
causality A10 clean). Answers only from the N5 cache; no call, nothing charged. Identity UNCONFIRMED.

  PYTHONPATH=src python scripts/evaluation/tracker_n3_tau.py --pack <e8-pack/pack> --n5-run <run> --n3-arms <#879 arms dir> --out <dir>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n6_appearance as A  # noqa: E402

SCHEMA = 'amidst.tracker-n3-tau.v1'
CODE_FILES = ('scripts/evaluation/tracker_n3_tau.py',) + N3.CODE_FILES
TAUS = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
N1_MAIN_ROWS_SHA = '33f2c7a40321fb3dce74734b300ddfc7169edbb8b5751d5867ce7b9d82ba5beb'   # #876 A12 (all 28 cases, rows only)


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def arm_name(model: str, tau: float) -> str:
    return f'{model}-tau{tau:.1f}'


def run_n3(inp: dict, source, tau: float) -> dict:
    p = dict(N.PARAMS, tau_show=tau)
    out = {}
    for cid, meta in sorted(inp['cases'].items()):
        rows = inp['ticks'][cid]
        b1 = inp['b1'][cid]
        tr = N3.N3Tracker(cid, meta['cameras'], inp['graph'], N.first_acquire(b1), A.reference_of(b1), source, None, p)
        last = rows[-1]['tick'] if rows else -1
        res = [tr.step3(r['tick'], r['cands'], r['dets'], last) for r in rows]
        out[cid] = {'rows': [r for r, _ in res], 'beliefs': [b for _, b in res], 'log': tr.log}
    return out


def run_n1(inp: dict, tau: float) -> dict:
    return N.run_all(inp, dict(N.PARAMS, tau_show=tau))


def all_rows_sha(res: dict) -> str:
    return sha_bytes(N.dump_bytes({c: res[c]['rows'] for c in sorted(res)}))


def gate_g2(per_tau: dict) -> dict:
    """The question logs and belief records of every tau arm must equal those of tau 0.5."""
    ref = per_tau[0.5]
    diff = {}
    for tau, res in per_tau.items():
        bad = [c for c in sorted(res) if N.dump_bytes(res[c]['log']) != N.dump_bytes(ref[c]['log'])
               or N.dump_bytes(res[c]['beliefs']) != N.dump_bytes(ref[c]['beliefs'])]
        if bad:
            diff[f'{tau:.1f}'] = bad
    return {'passed': not diff, 'differing_cases_by_tau': diff}


def gate_g1(inp: dict, n3_05: dict, n1_05: dict, n3_arms: Path) -> dict:
    """N3-tau0.5 rows equal the #879 N3 main-arm rows bit for bit (canonical serialisation of the rows; the files differ in their
    outer fields, so their SHA-256 are not compared to ours), each #879 file matches the SHA in its report, and N1-tau0.5 equals N1."""
    report = json.loads((n3_arms / 'arms_report.json').read_bytes())
    bad = []
    for cid in sorted(inp['cases']):
        raw = (n3_arms / 'N3' / f'{cid}.rows.json').read_bytes()
        if (sha_bytes(raw) != report['arms']['N3']['cases'][cid]['sha256']
                or N.dump_bytes(json.loads(raw)['rows']) != N.dump_bytes(n3_05[cid]['rows'])):
            bad.append(cid)
    n1_ok = all_rows_sha(n1_05) == N1_MAIN_ROWS_SHA
    return {'passed': not bad and n1_ok, 'n3_tau0.5_differs_from_879': bad, 'n1_tau0.5_equals_n1': n1_ok,
            'n3_879_arms_report_sha256': sha_bytes((n3_arms / 'arms_report.json').read_bytes())}


def gate_g3_arm(inp: dict, res: dict, again: dict, model: str) -> dict:
    """G3 for one arm: the two complete replays (rows, beliefs and, for N3, the question / acceptance log) are bit-identical, and
    both replays pass the format gates A2-A7 and (N3 arms only) causality A10."""
    fmt, causal = {}, []
    for k, run in (('1', res), ('2', again)):
        for c in sorted(run):
            bad = N.check_format(run[c]['rows'], inp['b1'][c], inp['ticks'][c], inp['cases'][c]['cameras'], run[c]['beliefs'])[:5]
            if bad:
                fmt[f'{c}#{k}'] = bad
        if model == 'N3':
            causal += [f'{b}#{k}' for b in N3.check_causal(run)]
    det = N.dump_bytes(res) == N.dump_bytes(again)
    return {'deterministic': det, 'format_failures': fmt, 'causal_failures': causal,
            'passed': det and not fmt and not causal}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--n5-run', type=Path, required=True)
    ap.add_argument('--n3-arms', type=Path, required=True, help='arms dir of #879 (tracker_n3.py --entry arms)')
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    code = {f: sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}
    inp = N.load(N.Pack(a.pack))
    src = N3.CacheSource(a.n5_run)
    n3 = {tau: run_n3(inp, src, tau) for tau in TAUS}
    n1 = {tau: run_n1(inp, tau) for tau in TAUS}
    g1 = gate_g1(inp, n3[0.5], n1[0.5], a.n3_arms)
    g2 = gate_g2(n3)
    report = {'schema': SCHEMA, 'identity': 'UNCONFIRMED', 'gt_read': False, 'taus': list(TAUS), 'source_sha256': src.sha256,
              'n1_parameters': N.PARAMS, 'n3_parameters': N3.N3_PARAMS, 'code_sha256': code, 'gates': {'G1': g1, 'G2': g2}, 'arms': {}}
    a.out.mkdir(parents=True, exist_ok=True)
    if not g2['passed']:
        report['stopped'] = 'G2_FAILED: tau feeds back into the belief or the questions; not scored (D472)'
    else:
        g3 = {}
        for tau in TAUS:
            again3, again1 = run_n3(inp, src, tau), run_n1(inp, tau)
            for model, res, again in (('N3', n3[tau], again3), ('N1', n1[tau], again1)):
                arm = arm_name(model, tau)
                g3[arm] = gate_g3_arm(inp, res, again, model)
                (a.out / arm).mkdir(parents=True, exist_ok=True)
                report['arms'][arm] = {}
                for cid, doc in res.items():
                    raw = N.dump_bytes({'schema': SCHEMA, 'case_id': cid, 'arm': arm, 'identity': 'UNCONFIRMED', 'rows': doc['rows']})
                    (a.out / arm / f'{cid}.rows.json').write_bytes(raw)
                    report['arms'][arm][cid] = {'sha256': sha_bytes(raw), 'ticks': len(doc['rows'])}
        report['gates']['G3'] = {'passed': all(v['passed'] for v in g3.values()), 'arms': g3}
        report['questions_N3'] = N3.query_counts(n3[0.5])
    report['passed'] = g1['passed'] and g2['passed'] and report['gates'].get('G3', {}).get('passed', False)
    if code != {f: sha_bytes((ROOT / f).read_bytes()) for f in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    (a.out / 'tau_report.json').write_text(json.dumps(report, sort_keys=True, indent=1, allow_nan=False) + '\n')
    print(json.dumps({'gates': {k: v['passed'] for k, v in report['gates'].items()}, 'passed': report['passed'],
                      'stopped': report.get('stopped')}, indent=1))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
