"""#845 / D456: camera frames for N6 — accept the 14 re-recorded E3 segments and check the 14 surviving ones (§3 of
``docs/evaluation/TRACKER_N6_N5_20261130.md``). INFERENCE SIDE: pixels, wire receipts and the E8 pack only; no Ground Truth.

  assemble: copy pixels/<case> and the wire receipt of the re-recorded cases into the LOCAL evidence folder and write
            SHA256SUMS + MANIFEST.json (no case / a-log file is copied: those hold actor states).
  check:    per case, ACCEPT_EXACT (rgb_index_sha256 equal to the pack pin) -> else ACCEPT_HSV (every frozen detection's colour,
            red_ratio and blue_ratio recomputed from the frames are equal) -> else EXCLUDED. Fewer than 24 accepted cases = stop.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

from amidst.live_mode.color import judge  # noqa: E402

SCHEMA = 'amidst.tracker-n6.frames.v1'
PACK_MANIFEST_SHA = 'e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be'
COLOR_WEAK = 0.2                      # = e3_f4_run.CONFIG['color_weak']
MIN_ACCEPTED = 24
REBUILT = ('E3-A1', 'E3-A2', 'E3-A3', 'E3-B1', 'E3-B2', 'E3-D1', 'E3-D2',
           'E3-B3', 'E3-B4', 'E3-B5', 'E3-C3', 'E3-C4', 'E3-C5', 'E3-C6')
VEGA = ('E3-C1', 'E3-C2')
E6 = tuple(f'E6-S{i:02d}' for i in range(1, 13))
ROOTS = {'rebuilt': 'e3-frames-rebuilt-20261130', 'vega': 'e8-vega-pack-20261129/pack', 'e6': 'e6-formal-20261127'}


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class Pack:
    """The E8 pack behind its pinned MANIFEST: every read checks the bytes it returns."""

    def __init__(self, root: Path, manifest_sha: str = PACK_MANIFEST_SHA):
        self.root = Path(root)
        raw = (self.root / 'MANIFEST.sha256').read_bytes()
        if sha(raw) != manifest_sha:
            raise SystemExit('PACK_MANIFEST_SHA_MISMATCH')
        self.files = {rel.strip().lstrip('*'): want for want, rel in
                      (line.split(maxsplit=1) for line in raw.decode().splitlines() if line.strip())}

    def read(self, rel: str) -> bytes:
        raw = (self.root / rel).read_bytes()
        if rel not in self.files or sha(raw) != self.files[rel]:
            raise SystemExit(f'PACK_FILE_MISMATCH {rel}')
        return raw

    def cases(self) -> dict:
        return json.loads(self.read('part2/cases.json'))

    def rows(self, rel: str) -> list[dict]:
        return [json.loads(x) for x in self.read(rel).decode().splitlines() if x.strip()]


def frames_source(case_id: str) -> tuple[str, str]:
    """-> (root key, 'rebuilt' | 'original')."""
    if case_id in REBUILT:
        return 'rebuilt', 'rebuilt'
    return ('vega', 'original') if case_id in VEGA else ('e6', 'original')


def frame_path(evidence: Path, case_id: str, tick: int, cam: str) -> Path:
    key, _ = frames_source(case_id)
    if key == 'vega':
        return evidence / ROOTS[key] / 'frames' / case_id / f't{tick:06d}' / f'{cam}.png'
    return evidence / ROOTS[key] / 'pixels' / case_id / f'{tick:05d}-{cam}.jpg'


def load_frame(path: Path) -> tuple[np.ndarray, str]:
    """(RGB array, SHA-256 of the file bytes that were decoded)."""
    from PIL import Image
    raw = path.read_bytes()
    return np.asarray(Image.open(io.BytesIO(raw)).convert('RGB')), sha(raw)


def rgb_index_sha(root: Path, case_id: str) -> str:
    """The ``rgb_index.json`` digest ``e3_cases/index.py`` would write for this recording, built in memory."""
    from PIL import Image
    wire = json.loads((root / f'{case_id}.replay1.wire.json').read_text())
    rows = {}
    for i, capture in enumerate(wire[:-1]):          # the last capture is the endpoint guard sample
        for f in capture['frames']:
            rel = Path(f['path'])
            if rel.is_absolute() or '..' in rel.parts or rel.parts[:2] != ('pixels', case_id):
                raise SystemExit(f'UNSAFE_PIXEL_PATH {case_id}')
            raw = (root / rel).read_bytes()
            if sha(raw) != f['sha256']:
                raise SystemExit(f'JPEG_HASH_MISMATCH {case_id} {rel}')
            png = io.BytesIO()
            Image.open(io.BytesIO(raw)).convert('RGB').save(png, format='PNG')
            target = Path('rgb') / case_id / f['cam'] / f'{i:05d}.png'
            rows[f['cam'], i] = {'camera_id': f['cam'], 'frame_index': i, 'timestamp_s': i / 5, 'file_sha256': sha(png.getvalue()),
                                 'relative_path': target.as_posix(), 'source_jpeg_sha256': f['sha256']}
    doc = {'schema_version': 'controlled-scene.rgb-index.v1', 'run_id': case_id, 'clock_id': f'live-{case_id}-5hz-v1',
           'records': [rows[k] for k in sorted(rows)], 'missing': [],
           'provenance': {'gt_read': False, 'conversion': 'JPEG_DECODE_TO_LOSSLESS_PNG'}}
    return sha((json.dumps(doc, sort_keys=True, allow_nan=False) + '\n').encode())


def hsv_check(evidence: Path, case_id: str, rows: list[dict]) -> dict:
    """Every frozen detection's HSV judgement recomputed from the frame; a missing frame counts as different."""
    total = equal = missing = 0
    for r in rows:
        for cam, dets in r['dets'].items():
            if not dets:
                continue
            path = frame_path(evidence, case_id, r['tick'], cam)
            arr = load_frame(path)[0] if path.is_file() else None
            for d in dets:
                total += 1
                if arr is None:
                    missing += 1
                    continue
                j = judge(arr, d['bbox'], COLOR_WEAK)
                equal += all(j[k] == d[k] for k in ('color', 'red_ratio', 'blue_ratio'))
    return {'detections': total, 'equal': equal, 'missing_frames': missing}


def accept(exact: bool | None, hsv: dict) -> str:
    if exact:
        return 'ACCEPT_EXACT'
    ok = hsv['detections'] > 0 and hsv['equal'] == hsv['detections']
    return 'ACCEPT_HSV' if ok else 'EXCLUDED'


def check(evidence: Path, pack: Pack) -> dict:
    out = {}
    for cid, meta in sorted(pack.cases().items()):
        key, source = frames_source(cid)
        exact = None
        root = evidence / ROOTS[key]
        if (root / f'{cid}.replay1.wire.json').is_file():
            exact = rgb_index_sha(root, cid) == meta['inputs']['rgb_index_sha256']
        hsv = hsv_check(evidence, cid, pack.rows(meta['ticks']))
        verdict = accept(exact, hsv)
        if source == 'original' and verdict != 'EXCLUDED' and hsv['equal'] != hsv['detections']:
            verdict = 'EXCLUDED'                     # §3: the surviving originals must pass the HSV rule as well
        out[cid] = {'frames_source': source, 'folder': f'local/evidence/{ROOTS[key]}', 'rgb_index_sha256_equal': exact,
                    'hsv': hsv, 'acceptance': verdict}
        print(cid, source, verdict, exact, f"{hsv['equal']}/{hsv['detections']}", flush=True)
    return out


def assemble(sources: list[Path], dest: Path, meta: dict) -> dict:
    """Copy only pixels and wire receipts of the rebuilt cases; refuse to overwrite an existing folder."""
    if dest.exists():
        raise SystemExit(f'REFUSE_EXISTING {dest.name}')
    found = {}
    for cid in REBUILT:
        hits = [s for s in sources if (s / f'{cid}.replay1.wire.json').is_file() and (s / 'pixels' / cid).is_dir()]
        if len(hits) != 1:
            raise SystemExit(f'RECORDING_NOT_UNIQUE {cid} {len(hits)}')
        found[cid] = hits[0]
    dest.mkdir(parents=True)
    for cid, src in found.items():
        shutil.copytree(src / 'pixels' / cid, dest / 'pixels' / cid)
        shutil.copy2(src / f'{cid}.replay1.wire.json', dest / f'{cid}.replay1.wire.json')
    lines, size = [], 0
    for p in sorted(x for x in dest.rglob('*') if x.is_file()):
        raw = p.read_bytes()
        size += len(raw)
        lines.append(f'{sha(raw)}  {p.relative_to(dest).as_posix()}')
    (dest / 'SHA256SUMS').write_text('\n'.join(lines) + '\n')
    manifest = {**meta, 'schema': SCHEMA, 'cases': list(REBUILT), 'files': len(lines), 'bytes': size,
                'sha256sums_sha256': sha((dest / 'SHA256SUMS').read_bytes())}
    (dest / 'MANIFEST.json').write_text(json.dumps(manifest, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    a_ = sub.add_parser('assemble')
    a_.add_argument('--source', type=Path, action='append', required=True, help='recorder output folder(s)')
    a_.add_argument('--dest', type=Path, required=True)
    a_.add_argument('--meta', type=Path, required=True, help='JSON: commands, commits, Chrome version, asset hashes')
    c_ = sub.add_parser('check')
    c_.add_argument('--pack', type=Path, required=True)
    c_.add_argument('--evidence', type=Path, required=True, help='local/evidence')
    c_.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == 'assemble':
        m = assemble(a.source, a.dest, json.loads(a.meta.read_text()))
        print(json.dumps({k: m[k] for k in ('files', 'bytes', 'sha256sums_sha256')}))
        return 0
    cases = check(a.evidence, Pack(a.pack))
    accepted = [c for c, v in cases.items() if v['acceptance'] != 'EXCLUDED']
    manifest = a.evidence / ROOTS['rebuilt'] / 'MANIFEST.json'
    doc = {'schema': SCHEMA, 'identity': 'UNCONFIRMED', 'pack_manifest_sha256': PACK_MANIFEST_SHA,
           'rebuilt_manifest_sha256': sha(manifest.read_bytes()), 'color_weak': COLOR_WEAK, 'min_accepted': MIN_ACCEPTED,
           'accepted': accepted, 'excluded': sorted(set(cases) - set(accepted)), 'cases': cases,
           'code_sha256': {'scripts/evaluation/tracker_n6_frames.py': sha(Path(__file__).read_bytes())}}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False) + '\n')
    if len(accepted) < MIN_ACCEPTED:
        raise SystemExit(f'TOO_FEW_ACCEPTED {len(accepted)} < {MIN_ACCEPTED}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
