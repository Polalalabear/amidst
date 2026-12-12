"""Build the E8 Vega visual-patrol Colab pack (#811; docs/operations/e8-visual-patrol/README.md). Mac only.

Layout written to --out:
  PACK_INFO.json, MANIFEST.sha256
  cases.json                         per case: camera order, adjacency (camera graph v3), tick-0 start box, reference crop, rounds
  rounds/<case>.jsonl                every 5 Hz source tick: round candidates (P01.. ids; camera, raw bbox, score, ground_xy) and
                                     the frame path of every camera (None = missing)
  frames/<case>/t<tick>/<cam>.png    source RGB, copied byte for byte from the pinned rgb index
  ref/<case>.png                     reference crop of the tick-0 start box from the tick-0 source RGB
  models/rtdetr/...                  official RT-DETR R18 source + weights (hash-checked by OfficialRTDetrR18), for the latency run
  cameras.catalog.json               camera catalog (ground projection in the latency run)

What is NOT in the pack: Ground Truth (``gt-boxes``, a-logs), HSV colour labels and qualification flags, rule rankings, cross-
camera merges and every Baseline output except the tick-0 start box (the frozen ``ACQUIRE`` box, decision doc §1). Every JSON passes
``e8_vega.assert_clean_input``; ``verify_vega_pack`` re-scans the written pack and the build is deleted on any failure.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from amidst.evaluation import e8_vega as V  # noqa: E402

PACK_SCHEMA = 'e8_vega_pack_v1'
CASES = ('E3-C2', 'E3-C1', 'E6-S03')
GRAPH = ROOT / 'configs' / 'q1q5' / 'graphs' / 'r004' / 'camera_graph_v3.json'
FORBIDDEN_NAMES = ('gt-boxes', 'a-log', 'answer_table', 'b1_frozen')


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def write_manifest(out: Path) -> str:
    lines = [f'{sha256_file(p)}  {p.relative_to(out).as_posix()}' for p in sorted(out.rglob('*'))
             if p.is_file() and p.name != 'MANIFEST.sha256']
    data = '\n'.join(lines) + '\n'
    (out / 'MANIFEST.sha256').write_text(data)
    return hashlib.sha256(data.encode()).hexdigest()


def start_box(b1_rows: list[dict]) -> dict | None:
    """The tick-0 start box: Baseline's frozen tick-0 display after its ``ACQUIRE`` (decision doc §1). None = NO_SEED."""
    r0 = next((r for r in b1_rows if r['tick'] == 0), None)
    if r0 is None or not any(e.get('type') == 'ACQUIRE' for e in r0.get('events') or []):
        return None
    tr = r0['tracking']
    if tr.get('box') is None:
        return None
    return {'tick': 0, 'camera_id': tr['active_cam'], 'box': [float(v) for v in tr['box']]}


def frame_rel(cid: str, tick: int, cam: str) -> str:
    return f'frames/{cid}/t{tick:06d}/{cam}.png'


def case_rounds(cid: str, ticks: list, order: list[str], ground: Callable) -> tuple[list[dict], list[tuple[Path, str]]]:
    """rounds rows + (source path, pack path) copies. ``ticks`` = e3_f4_run.load_case ticks [(tick, dets, paths)]."""
    rows, copies = [], []
    for tick, dets, paths in ticks:
        cands = V.candidates_from_detections(dets, order, ground)
        frames = {}
        for cam in order:
            if cam in paths:
                rel = frame_rel(cid, tick, cam)
                frames[cam] = rel
                copies.append((Path(paths[cam]), rel))
            else:
                frames[cam] = None
        rows.append({'tick': tick, 'source_t_s': round(tick * V.TICK_S, 3), 'cands': cands, 'frames': frames})
    return rows, copies


def _json(path: Path, doc: Any, where: str) -> None:
    V.assert_clean_input(doc, where)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, sort_keys=True, ensure_ascii=False) + '\n')


def verify_vega_pack(out: Path) -> dict:
    """Re-scan the written pack: no GT/Baseline/answer-table file names, every JSON/JSONL clean, MANIFEST complete."""
    out = Path(out)
    n_json = 0
    for p in out.rglob('*'):
        low = p.relative_to(out).as_posix().lower()
        if any(f in low for f in FORBIDDEN_NAMES) or p.suffix.lower() == '.blend':
            raise ValueError(f'FORBIDDEN_PACK_PATH {low}')
        if not p.is_file() or low.startswith('models/'):
            continue
        if p.suffix == '.json':
            V.assert_clean_input(json.loads(p.read_text()), low)
            n_json += 1
        elif p.suffix == '.jsonl':
            for i, line in enumerate(p.read_text().splitlines()):
                if line.strip():
                    V.assert_clean_input(json.loads(line), f'{low}:{i + 1}')
            n_json += 1
    listed = {ln.split('  ', 1)[1] for ln in (out / 'MANIFEST.sha256').read_text().splitlines() if ln.strip()}
    files = {p.relative_to(out).as_posix() for p in out.rglob('*') if p.is_file() and p.name != 'MANIFEST.sha256'}
    if listed != files:
        raise ValueError(f'MANIFEST_INCOMPLETE {sorted(files ^ listed)[:5]}')
    return {'status': 'OK', 'json_files_scanned': n_json, 'files': len(files)}


def build_vega_pack(out: Path, sources: dict[str, dict], catalog: Path, rtdetr: Path | None, *, graph: Path = GRAPH,
                    source_commit: str = 'UNKNOWN', case_loader: Callable | None = None, projector=None,
                    now: dt.datetime | None = None) -> dict:
    """``sources[case_id] = {'root': detection root, 'b1': frozen Baseline b-log path, 'dataset_group', 'family'}``."""
    out = Path(out)
    if out.exists():
        raise FileExistsError(f'PACK_EXISTS: {out}')
    if case_loader is None:
        import e3_f4_run as F
        case_loader = F.load_case
    if projector is None:
        from amidst.live_mode.tracker import Projector, load_cameras
        projector = Projector(load_cameras(str(catalog)))
    graph_doc = json.loads(Path(graph).read_text())
    out.mkdir(parents=True)
    try:
        from PIL import Image
        cases, counts, n_frames = {}, {}, 0
        for cid, src in sources.items():
            case = case_loader(Path(src['root']), cid)
            order = case['cameras']
            b1 = json.loads(Path(src['b1']).read_text())
            seed = start_box(b1['rows'])
            if seed is None:
                raise ValueError(f'NO_SEED {cid}')        # the three first-batch cases all have a tick-0 ACQUIRE box
            ticks_by = {t: (d, p) for t, d, p in case['ticks']}
            b = seed['box']
            xy = projector.ground(seed['camera_id'], (b[0] + b[2]) / 2, b[3], *V.FRAME_SIZE)
            seed['ground_xy'] = [round(float(v), 3) for v in xy] if xy is not None else None
            rows, copies = case_rounds(cid, case['ticks'], order, projector.ground)
            for srcp, rel in copies:
                (out / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(srcp, out / rel)
            n_frames += len(copies)
            with Image.open(ticks_by[0][1][seed['camera_id']]) as im:
                ref = im.convert('RGB').crop(tuple(int(round(v)) for v in b))
            (out / 'ref').mkdir(exist_ok=True)
            ref.save(out / 'ref' / f'{cid}.png')
            (out / 'rounds').mkdir(exist_ok=True)
            with (out / 'rounds' / f'{cid}.jsonl').open('w') as f:
                for i, r in enumerate(rows):
                    V.assert_clean_input(r, f'rounds/{cid}:{i + 1}')
                    f.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + '\n')
            patrol = V.patrol_ticks(rows)
            counts[cid] = {'source_ticks': len(rows), 'patrol_ticks_1hz': len(patrol),
                           'candidates_total': sum(len(r['cands']) for r in rows),
                           'candidates_max': max(len(r['cands']) for r in rows)}
            cases[cid] = {'case_id': cid, 'cameras': order, 'adjacency': V.adjacency_from_graph(graph_doc, order), 'start': seed,
                          'ref': f'ref/{cid}.png', 'rounds': f'rounds/{cid}.jsonl', 'dataset_group': src['dataset_group'],
                          'family': src['family'], 'inputs': {k: case.get(k) for k in ('index_content_sha256', 'records_file_sha256',
                                                                                         'rgb_index_sha256')}}
        _json(out / 'cases.json', cases, 'cases.json')
        shutil.copyfile(catalog, out / 'cameras.catalog.json')
        if rtdetr is not None:
            shutil.copytree(rtdetr, out / 'models' / 'rtdetr', ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.DS_Store'))
        diag_case, diag_tick = V.DIAG_POINT
        info = {'schema_version': PACK_SCHEMA, 'request_schema': V.SCHEMA_REQUEST, 'cases': list(sources), 'counts': counts,
                'patrol_calls_1hz': sum(c['patrol_ticks_1hz'] for c in counts.values()),
                'diag_point': {'case_id': diag_case, 'tick': diag_tick} if diag_case in sources else None,
                'frames': n_frames, 'tick_hz': 5, 'patrol_stride': V.PATROL_STRIDE, 'frame_size': list(V.FRAME_SIZE),
                'min_score': V.MIN_SCORE, 'camera_min_scores': V.CAMERA_MIN_SCORES,
                'camera_catalog_sha256': sha256_file(Path(catalog)), 'camera_graph_sha256': sha256_file(Path(graph)),
                'rtdetr_included': rtdetr is not None, 'source_git_commit': source_commit, 'identity': 'UNCONFIRMED',
                'created_utc': (now or dt.datetime.now(dt.timezone.utc)).strftime('%Y-%m-%dT%H:%M:%SZ'),
                'notes': 'frozen RT-DETR person boxes without HSV fields; no GT, no Baseline output except the tick-0 start box'}
        _json(out / 'PACK_INFO.json', info, 'PACK_INFO.json')
        manifest_sha = write_manifest(out)
        gate = verify_vega_pack(out)
        return {**info, 'manifest_sha256': manifest_sha, 'gate': gate}
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)
        raise


def sources_from_args(e3: list[tuple[str, str]], e6: tuple[str, str, str] | None, cases: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for corpus, runs in e3:
        doc = json.loads(Path(corpus).read_text())
        for c in doc['cases']:
            if c['case_id'] in cases:
                out[c['case_id']] = {'root': Path(corpus).parent, 'b1': Path(runs) / c['case_id'] / 'B1.k1.json',
                                     'dataset_group': 'e3', 'family': f"E3-{c['family']}"}
    if e6:
        frozen, det_root, b1_dir = e6
        for c in json.loads(Path(frozen).read_text())['formal_cases']:
            if c['case_id'] in cases:
                out[c['case_id']] = {'root': Path(det_root), 'b1': Path(b1_dir) / c['case_id'] / 'B1.k1.json',
                                     'dataset_group': 'e6', 'family': c['family_id']}
    missing = [c for c in cases if c not in out]
    if missing:
        raise SystemExit(f'CASES_NOT_FOUND {missing}')
    return {c: out[c] for c in cases}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--e3', nargs=2, action='append', default=[], metavar=('CORPUS_JSON', 'BASELINE_RUNS_DIR'))
    ap.add_argument('--e6', nargs=3, metavar=('FROZEN_JSON', 'DET_ROOT', 'BASELINE_DIR'))
    ap.add_argument('--cases', nargs='+', default=list(CASES))
    ap.add_argument('--cameras', type=Path, required=True)
    ap.add_argument('--rtdetr', type=Path, help='models/rtdetr folder (source + weights); omit only for a SMOKE pack')
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--zip', type=Path, help='also write this zip and its .sha256 sidecar')
    ap.add_argument('--source-commit', default='UNKNOWN')
    a = ap.parse_args(argv)
    res = build_vega_pack(a.out, sources_from_args(a.e3, tuple(a.e6) if a.e6 else None, a.cases), a.cameras, a.rtdetr,
                          source_commit=a.source_commit)
    if a.zip:
        from amidst.evaluation.e7_colab_runtime import make_pack_zip
        res['zip'] = make_pack_zip(a.out, a.zip)
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
