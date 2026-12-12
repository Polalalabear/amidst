"""#845 / D456, step 1 of 2: per-detection appearance scores. INFERENCE SIDE: camera frames, the E8 pack (frozen detections, candidates,
frozen Baseline rows) and the re-ID weights. It opens no Ground Truth file and imports no scoring module; step 2
(``tracker_n6_eval.py``) reads what this writes. Definitions: ``docs/evaluation/TRACKER_N6_N5_20261130.md`` §4-§6.

The re-ID model is an evaluation arm only (contract §1 excludes OSNet / ReID); identity stays UNCONFIRMED. Output has no timestamps
and onnxruntime runs single-threaded, so the same inputs give the same bytes.

  python scripts/evaluation/tracker_n6_scores.py --pack <e8-pack/pack> --evidence local/evidence --frames-report <frames.json> \
    --weights <osnet_ain_x1_0_msmt17.onnx> --out <scores.json> --calibration-out <calibration.json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n6_appearance as A  # noqa: E402
import tracker_n6_frames as FR  # noqa: E402

SCHEMA = 'amidst.tracker-n6.scores.v1'
WEIGHTS_SHA = 'f11a8fa82c3980f13f563210ddf197346bbd8d1bd0dca364c4ad6c4e39794116'
WEIGHTS = {'repo_id': 'mprib/osnet-ain-x1-0-msmt17-onnx', 'revision': '306c3dca7875c91a7cbffe48dadc673de73fbb1b',
           'file': 'osnet_ain_x1_0_msmt17.onnx', 'bytes': 8742442, 'sha256': WEIGHTS_SHA, 'license': 'MIT',
           'upstream_repo_id': 'kaiyangzhou/osnet',
           'upstream_sha256': '8a07e8da38946f7cee37f4561617bf8b6d2fe8f3a4027852893ea092e46d919f',
           'equivalence_to_upstream': 'NOT_VERIFIED_HERE'}
# the manifests that pin the frame files of each frame root; the rebuilt one is pinned through the frames report
FRAME_MANIFESTS = {'vega': ('MANIFEST.sha256', 'fa87372c950d1cb9a45b49abea15bf4a98dbd4f4df7a376ac5cd49bf3df6503f'),
                   'e6': ('MANIFEST.sha256', 'e929713224851394bca1adaea0008eb0076169f9b8265528a79131c3eda44efc'),
                   'rebuilt': ('SHA256SUMS', None)}
CODE_FILES = ('scripts/evaluation/tracker_n6_scores.py', 'scripts/evaluation/tracker_n6_appearance.py',
              'scripts/evaluation/tracker_n6_frames.py', 'src/amidst/live_mode/color.py')
DET_FIELDS = ('hue_sim', 'backpack', 'badge', 'cos', 'L_hue', 'L_bp', 'L_bd', 'L_reid', 'red_ratio')


def sha_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frame_pins(evidence: Path, report: dict) -> dict:
    """root key -> {path relative to that root: SHA-256}, each manifest itself checked against its pin."""
    out = {}
    for key, (name, want) in FRAME_MANIFESTS.items():
        root = evidence / FR.ROOTS[key]
        raw = (root / name).read_bytes()
        if key == 'rebuilt':
            manifest_raw = (root / 'MANIFEST.json').read_bytes()
            if hashlib.sha256(manifest_raw).hexdigest() != report['rebuilt_manifest_sha256']:
                raise SystemExit('REBUILT_MANIFEST_MISMATCH')
            want = json.loads(manifest_raw)['sha256sums_sha256']
        if hashlib.sha256(raw).hexdigest() != want:
            raise SystemExit(f'FRAME_MANIFEST_MISMATCH {key}')
        out[key] = {rel.strip().lstrip('*'): digest for digest, rel in
                    (line.split(maxsplit=1) for line in raw.decode().splitlines() if line.strip())}
    return out


class Frames:
    """Decoded frames whose file bytes match their folder manifest."""

    def __init__(self, evidence: Path, pins: dict):
        self.evidence, self.pins = evidence, pins

    def load(self, case_id: str, tick: int, cam: str) -> np.ndarray:
        key, _ = FR.frames_source(case_id)
        path = FR.frame_path(self.evidence, case_id, tick, cam)
        rel = path.relative_to(self.evidence / FR.ROOTS[key]).as_posix()
        arr, digest = FR.load_frame(path)
        if self.pins[key].get(rel) != digest:
            raise SystemExit(f'FRAME_PIN_MISMATCH {case_id} {rel}')
        return arr


def case_signals(case_id: str, rows: list[dict], b1_rows: list[dict], frames, session) -> dict:
    """Attributes and embeddings of every detection of one case, plus the reference crop's and the calibration pairs."""
    dets, crops, keys = {}, [], []
    for r in rows:
        for cam in sorted(r['dets']):
            if not r['dets'][cam]:
                continue
            frame = frames.load(case_id, r['tick'], cam)
            for i, d in enumerate(r['dets'][cam]):
                key = A.det_key(r['tick'], cam, i)
                crop = A.crop_of(frame, d['bbox']).copy()
                dets[key] = {**A.attributes(crop), 'red_ratio': d['red_ratio']}
                keys.append(key)
                crops.append(crop)
    ref = A.reference_of(b1_rows)
    if ref is not None:
        crop = A.crop_of(frames.load(case_id, ref['tick'], ref['camera_id']), ref['box']).copy()
        crops.append(crop)
        ref = {**ref, **A.attributes(crop)}
    embeddings = A.reid_embed(session, crops)
    ref_embedding = embeddings.pop() if ref is not None else None
    for key, e in zip(keys, embeddings, strict=True):
        dets[key]['embedding'] = e
    return {'reference': ref, 'ref_embedding': ref_embedding, 'dets': dets, 'pairs': A.calibration_pairs(rows)}


def pair_scores(cases: dict, exclude_family: str) -> tuple[dict, dict]:
    """Calibration inputs of the leave-one-family-out fit: (scores, types) for 'hue' and 'reid' from every other family."""
    scores, types = {'hue': [], 'reid': []}, {'hue': [], 'reid': []}
    for cid in sorted(cases):
        c = cases[cid]
        if c['family'] == exclude_family:
            continue
        for kind, a, b in c['pairs']:
            x, y = c['dets'][a], c['dets'][b]
            for name, s in (('hue', A.hue_similarity(x['hue'], y['hue'])), ('reid', A.cosine(x['embedding'], y['embedding']))):
                if s is not None:
                    scores[name].append(s)
                    types[name].append(kind)
    return scores, types


def score_case(case: dict, cal: dict) -> dict:
    """det key -> the DET_FIELDS values against this case's reference."""
    ref, ref_e = case['reference'], case['ref_embedding']
    out = {}
    for key, d in case['dets'].items():
        hs = None if ref is None else A.hue_similarity(d['hue'], ref['hue'])
        cos = A.cosine(d['embedding'], ref_e)
        out[key] = [hs, d['backpack'], d['badge'], cos, A.loglr(cal['hue'], hs), A.attribute_loglr('backpack', d['backpack']),
                    A.attribute_loglr('badge', d['badge']), A.loglr(cal['reid'], cos), d['red_ratio']]
    return out


def calibrate(cases: dict) -> dict:
    out = {}
    for family in sorted({c['family'] for c in cases.values()}):
        scores, types = pair_scores(cases, family)
        out[family] = {name: A.fit_calibration(scores[name], types[name]) for name in ('hue', 'reid')}
    return out


def dump(path: Path, doc, indent=1) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=indent, sort_keys=True, allow_nan=False, ensure_ascii=False,
                               separators=None if indent else (',', ':')) + '\n')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--evidence', type=Path, required=True, help='local/evidence')
    ap.add_argument('--frames-report', type=Path, required=True, help='frames.json from tracker_n6_frames.py check')
    ap.add_argument('--weights', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--calibration-out', type=Path, required=True)
    a = ap.parse_args(argv)
    code = {p: sha_file(ROOT / p) for p in CODE_FILES}
    weights = a.weights.read_bytes()
    if hashlib.sha256(weights).hexdigest() != WEIGHTS_SHA:
        raise SystemExit('WEIGHTS_SHA_MISMATCH')
    report_raw = a.frames_report.read_bytes()
    report = json.loads(report_raw)
    pack = FR.Pack(a.pack)
    meta_cases = pack.cases()
    accepted = report['accepted']
    if report['pack_manifest_sha256'] != FR.PACK_MANIFEST_SHA or len(accepted) < FR.MIN_ACCEPTED:
        raise SystemExit('FRAMES_REPORT_NOT_USABLE')
    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    session = ort.InferenceSession(weights, opts, providers=['CPUExecutionProvider'])
    frames = Frames(a.evidence, frame_pins(a.evidence, report))
    cases = {}
    for cid in sorted(accepted):
        m = meta_cases[cid]
        b1 = json.loads(pack.read(m['b1_frozen']))['rows']
        cases[cid] = {**case_signals(cid, pack.rows(m['ticks']), b1, frames, session), 'family': m['family']}
        print(cid, len(cases[cid]['dets']), 'detections', len(cases[cid]['pairs']), 'pairs', flush=True)
    cal = calibrate(cases)
    inputs = {'pack_manifest_sha256': FR.PACK_MANIFEST_SHA, 'frames_report_sha256': hashlib.sha256(report_raw).hexdigest(),
              'weights': WEIGHTS}
    runtime = {'python': platform.python_version(), 'machine': platform.machine(), 'onnxruntime': ort.__version__,
               'numpy': np.__version__, 'pillow': __import__('PIL').__version__, 'provider': 'CPUExecutionProvider', 'threads': 1}
    doc = {'schema': SCHEMA, 'identity': 'UNCONFIRMED', 'evaluation_only': True, 'gt_read': False, 'inputs': inputs,
           'runtime': runtime, 'code_sha256': code, 'det_fields': list(DET_FIELDS), 'calibration': cal,
           'cases': {cid: {'family': c['family'], 'frames_source': FR.frames_source(cid)[1], 'reference': c['reference'],
                           'dets': score_case(c, cal[c['family']]), 'pairs': c['pairs']} for cid, c in cases.items()}}
    if code != {p: sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    dump(a.out, doc, indent=None)
    refs = {cid: c['reference'] for cid, c in cases.items()}
    dump(a.calibration_out, {'schema': 'amidst.tracker-n6.calibration.v1', 'identity': 'UNCONFIRMED', 'inputs': inputs,
                             'runtime': runtime, 'code_sha256': code, 'calibration': cal, 'references': refs,
                             'scores_file_sha256': sha_file(a.out),
                             'detections': {cid: len(c['dets']) for cid, c in cases.items()}})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
