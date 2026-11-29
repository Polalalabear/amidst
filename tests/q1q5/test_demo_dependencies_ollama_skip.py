"""D448: the unexecuted ollama weights may be absent; everything else (and a present or executed model) is still verified."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'scripts'))
import check_demo_dependencies as chk  # noqa: E402

CONFIG = {'models': {'ollama_models': 'models/ollama', 'execution': 'NOT_IN_THIS_RECORDED_DEMO'}}
OLLAMA_FILES = ['manifests/registry.ollama.ai/library/qwen3/1.7b-q4_K_M'] + [f'blobs/sha256-{i}' for i in range(5)]


def entry(group, rel, data):
    return {'group': group, 'kind': 'file', 'path': rel, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


@pytest.fixture
def owned(tmp_path):
    """A fake owned root plus a manifest with 6 OLLAMA entries, 2 PLAYWRIGHT and 1 RTDETR entry."""
    files = []
    for rel in OLLAMA_FILES:
        files.append(('OLLAMA', 'models/ollama/' + rel, rel.encode()))
    files += [('PLAYWRIGHT', 'tooling/playwright-core/a.js', b'a'), ('PLAYWRIGHT', 'tooling/playwright-core/b.js', b'b'),
              ('RTDETR', 'models/rtdetr/w.pth', b'weights')]
    for _, rel, data in files:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    manifest = {'files': [entry(g, rel, data) for g, rel, data in files]}
    return tmp_path, manifest


def drop_ollama(root):
    import shutil
    shutil.rmtree(root / 'models/ollama')


def test_absent_unexecuted_model_is_skipped_and_counted(owned):
    root, manifest = owned
    drop_ollama(root)
    skip = chk.ollama_skipped(CONFIG, root)
    assert skip is True
    paths, total, skipped = chk.verify_owned_files(manifest, root, skip)
    assert skipped == 6 and len(paths) == 9
    assert total == len(b'a') + len(b'b') + len(b'weights')
    assert chk.verify_ollama_models(CONFIG, root, {}, skip) == []
    assert chk.SKIPPED_NOT_EXECUTED == 'SKIPPED_NOT_EXECUTED'


def test_intact_ollama_folder_is_still_verified(owned):
    root, manifest = owned
    skip = chk.ollama_skipped(CONFIG, root)
    assert skip is False
    _, _, skipped = chk.verify_owned_files(manifest, root, skip)
    assert skipped == 0


def test_partial_ollama_folder_still_fails(owned):
    root, manifest = owned
    (root / 'models/ollama/blobs/sha256-3').unlink()
    skip = chk.ollama_skipped(CONFIG, root)
    assert skip is False
    with pytest.raises(FileNotFoundError):
        chk.verify_owned_files(manifest, root, skip)


def test_corrupt_ollama_blob_still_fails(owned):
    root, manifest = owned
    (root / 'models/ollama/blobs/sha256-1').write_bytes(b'XXXXXXXXXXX')
    with pytest.raises(ValueError, match='OWNED_SIZE_MISMATCH|OWNED_HASH_MISMATCH'):
        chk.verify_owned_files(manifest, root, chk.ollama_skipped(CONFIG, root))


def test_other_execution_value_with_missing_models_fails(owned):
    root, manifest = owned
    drop_ollama(root)
    config = {'models': {**CONFIG['models'], 'execution': 'LOCAL_QWEN'}}
    skip = chk.ollama_skipped(config, root)
    assert skip is False
    with pytest.raises(FileNotFoundError):
        chk.verify_owned_files(manifest, root, skip)


@pytest.mark.parametrize('rel', ['tooling/playwright-core/a.js', 'models/rtdetr/w.pth'])
def test_skip_never_hides_other_groups_missing(owned, rel):
    root, manifest = owned
    drop_ollama(root)
    (root / rel).unlink()
    with pytest.raises(FileNotFoundError):
        chk.verify_owned_files(manifest, root, chk.ollama_skipped(CONFIG, root))


@pytest.mark.parametrize('rel', ['tooling/playwright-core/b.js', 'models/rtdetr/w.pth'])
def test_skip_never_hides_other_groups_bad_sha(owned, rel):
    root, manifest = owned
    drop_ollama(root)
    (root / rel).write_bytes(b'?' * len((root / rel).read_bytes()))
    with pytest.raises(ValueError, match='OWNED_HASH_MISMATCH'):
        chk.verify_owned_files(manifest, root, chk.ollama_skipped(CONFIG, root))


def test_shipped_manifest_has_six_ollama_entries():
    manifest = json.loads((REPO / 'configs/demo_dependencies_manifest_v1.json').read_text())
    ollama = [e for e in manifest['files'] if e['group'] == 'OLLAMA']
    assert len(ollama) == 6 and all(e['path'].startswith('models/ollama/') for e in ollama)
