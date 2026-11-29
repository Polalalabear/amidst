"""E8 Vega pack builder (#811): synthetic fixtures only (no local dataset, no GT from disk)."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts' / 'evaluation'))
_spec = importlib.util.spec_from_file_location('build_e8_vega_pack', ROOT / 'scripts/evaluation/build_e8_vega_pack.py')
B = importlib.util.module_from_spec(_spec)
sys.modules['build_e8_vega_pack'] = B
_spec.loader.exec_module(B)

ORDER = ['CAM_W1', 'CAM_W2']


class FakeProjector:
    def ground(self, cam, u, v, w, h):
        return [u / 10.0, v / 10.0]


def fixture(tmp_path, *, seed=True):
    src = tmp_path / 'src'
    ticks = []
    for t in range(11):
        paths = {}
        for cam in ORDER:
            p = src / cam / f'{t:05d}.png'
            p.parent.mkdir(parents=True, exist_ok=True)
            Image.new('RGB', (320, 180), (t * 10, 40, 80)).save(p)
            paths[cam] = p
        dets = {'CAM_W1': [{'bbox': [10.0 + t, 20.0, 30.0 + t, 90.0], 'score': 0.7, 'colors': ['red'], 'qualified': True}],
                'CAM_W2': [{'bbox': [100.0, 30.0, 120.0, 100.0], 'score': 0.4, 'colors': ['blue'], 'qualified': False}]}
        ticks.append((t, dets, paths))
    b1 = tmp_path / 'B1.k1.json'
    ev = [{'type': 'ACQUIRE', 'tick': 0, 'cam': 'CAM_W1'}] if seed else []
    b1.write_text(json.dumps({'rows': [{'tick': 0, 'events': ev, 'ranking': ['CAM_W1'], 'tracking': {
        'active_cam': 'CAM_W1', 'box': [10.0, 20.0, 30.0, 90.0], 'state': 'TRACKING', 'est_xy': [1, 2], 'lost_ticks': 0}}]}))
    graph = tmp_path / 'graph.json'
    graph.write_text(json.dumps({'cameras': [], 'transitions': [{'from_camera_id': 'CAM_W1', 'to_camera_id': 'CAM_W2'}]}))
    catalog = tmp_path / 'cameras.catalog.json'
    catalog.write_text('{"cameras": []}')
    loader = lambda root, cid: {'case_id': cid, 'cameras': ORDER, 'ticks': ticks, 'index_content_sha256': 'i',  # noqa: E731
                                'records_file_sha256': 'r', 'rgb_index_sha256': 'g'}
    sources = {'E3-C2': {'root': src, 'b1': b1, 'dataset_group': 'e3', 'family': 'E3-C'}}
    return sources, catalog, graph, loader


def build(tmp_path, **kw):
    sources, catalog, graph, loader = fixture(tmp_path, **kw)
    return B.build_vega_pack(tmp_path / 'pack', sources, catalog, None, graph=graph, case_loader=loader, projector=FakeProjector())


def test_pack_has_no_hsv_rule_b1_or_gt(tmp_path):
    res = build(tmp_path)
    pack = tmp_path / 'pack'
    assert res['gate']['status'] == 'OK' and res['identity'] == 'UNCONFIRMED'
    assert res['counts']['E3-C2'] == {'source_ticks': 11, 'patrol_ticks_1hz': 2, 'candidates_total': 22, 'candidates_max': 2}
    blob = '\n'.join(p.read_text() for p in pack.rglob('*') if p.suffix in ('.json', '.jsonl'))
    for word in ('colors', 'qualified', 'red', 'blue', 'ranking', 'est_xy', 'ACQUIRE', 'gt_'):
        assert word not in blob, word
    case = json.loads((pack / 'cases.json').read_text())['E3-C2']
    assert case['start'] == {'tick': 0, 'camera_id': 'CAM_W1', 'box': [10.0, 20.0, 30.0, 90.0], 'ground_xy': [2.0, 9.0]}
    assert case['adjacency'] == {'CAM_W1': ['CAM_W2'], 'CAM_W2': ['CAM_W1']}
    r5 = [json.loads(x) for x in (pack / 'rounds' / 'E3-C2.jsonl').read_text().splitlines()][5]
    assert [c['id'] for c in r5['cands']] == ['P01', 'P02'] and r5['frames']['CAM_W2'] == 'frames/E3-C2/t000005/CAM_W2.png'
    assert (pack / r5['frames']['CAM_W2']).is_file() and Image.open(pack / 'ref' / 'E3-C2.png').size == (20, 70)


def test_verify_rejects_gt_files_and_dirty_keys(tmp_path):
    build(tmp_path)
    pack = tmp_path / 'pack'
    (pack / 'gt-boxes').mkdir()
    (pack / 'gt-boxes' / 'x.json').write_text('{}')
    with pytest.raises(ValueError, match='FORBIDDEN_PACK_PATH'):
        B.verify_vega_pack(pack)
    (pack / 'gt-boxes' / 'x.json').unlink()
    (pack / 'gt-boxes').rmdir()
    doc = json.loads((pack / 'cases.json').read_text())
    doc['E3-C2']['colors'] = ['red']
    (pack / 'cases.json').write_text(json.dumps(doc))
    with pytest.raises(ValueError, match='FORBIDDEN_INPUT_KEY'):
        B.verify_vega_pack(pack)


def test_no_seed_stops_and_deletes_pack(tmp_path):
    with pytest.raises(ValueError, match='NO_SEED'):
        build(tmp_path, seed=False)
    assert not (tmp_path / 'pack').exists()
