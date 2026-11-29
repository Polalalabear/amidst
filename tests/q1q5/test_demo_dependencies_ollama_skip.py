"""D448: the unexecuted ollama weights may be absent; a present or executed model is still verified."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'scripts'))
import check_demo_dependencies as chk  # noqa: E402

CONFIG = {'models': {'ollama_models': 'models/ollama', 'execution': 'NOT_IN_THIS_RECORDED_DEMO'}}


def test_absent_unexecuted_model_is_skipped(tmp_path):
    assert chk.ollama_skipped(CONFIG, tmp_path) is True
    assert chk.SKIPPED_NOT_EXECUTED == 'SKIPPED_NOT_EXECUTED'


def test_present_model_is_still_verified_even_if_partial(tmp_path):
    (tmp_path / 'models/ollama').mkdir(parents=True)
    assert chk.ollama_skipped(CONFIG, tmp_path) is False


def test_executed_model_is_never_skipped(tmp_path):
    config = {'models': {**CONFIG['models'], 'execution': 'LOCAL_QWEN'}}
    assert chk.ollama_skipped(config, tmp_path) is False


def test_shipped_manifest_ollama_group_is_the_only_skippable_group():
    import json
    manifest = json.loads((REPO / 'configs/demo_dependencies_manifest_v1.json').read_text())
    ollama = [e for e in manifest['files'] if e['group'] == 'OLLAMA']
    assert ollama and all(e['path'].startswith('models/ollama/') for e in ollama)
