"""Gate configuration, RESULT.txt format and fail-closed behaviour of scripts/demo_gate.py (#849).

No candidate server and no real browser is started: these run in CI on Linux. The error-logging
server wrapper is exercised with a tiny loopback server, the browser guard with a fake Playwright.
"""
import copy
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / 'scripts' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gate_module = load('demo_gate')
demo_pin = load('demo_pin')
CONFIG_PATH = REPO / 'configs/demo_gate_v1.json'
HEAD = 'c' * 40


@pytest.fixture
def config():
    return gate_module.load_config(CONFIG_PATH)


def run_git(repo, *args):
    subprocess.run(['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@invalid', *args],
                   check=True, capture_output=True)


def repository(path, files):
    path.mkdir(parents=True)
    run_git(path, 'init', '-q')
    commit(path, files, 'first')
    return path


def commit(path, files, message):
    for name, text in files.items():
        target = path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')
    run_git(path, 'add', '-A')
    run_git(path, 'commit', '-qm', message)


def shell(**extra):
    return {'PATH': os.environ.get('PATH', ''), **extra}


def make_gate(tmp_path, config, *, environ=None, candidate=None, demo=None, base='HEAD', clone_deps=False):
    candidate = candidate or repository(tmp_path / 'candidate', {'.gitignore': 'local/\n'})
    demo = demo or repository(tmp_path / 'demo', {'.gitignore': 'local/\n'})
    return gate_module.Gate(config, CONFIG_PATH, candidate, base, demo, tmp_path / 'out',
                            environ=environ if environ is not None else shell(), clone_deps=clone_deps)


def result_lines(gate):
    return (gate.out / 'RESULT.txt').read_text(encoding='utf-8').splitlines()


def preflight_line(gate):
    return next(line for line in result_lines(gate) if line.startswith('preflight '))


# -- committed configuration

def test_committed_config_points_at_files_in_the_repository(config):
    for path in config['pytest']['paths']:
        assert (REPO / path).exists(), path
    for check in config['browser']:
        assert (REPO / check['script']).is_file(), check['script']
    for suite in config['node_suites']:
        assert list(REPO.glob(suite['glob'])), suite['glob']
    for script in ('qa_demo_update.py', 'start_q1q5_demo.py', 'demo_gate_serve.py', 'demo_gate_playwright.mjs'):
        assert (REPO / 'scripts' / script).is_file()


def test_committed_config_covers_the_last_gate(config):
    names = gate_module.planned_checks(config)
    for name in ('unit-node-workbench-v2', 'unit-node-live', 'unit-pytest', 'dependency-smoke', 'rule-real-e2e-900',
                 'rule-real-e2e-1300', 'recorded-full-flow', 'red-b1-demo', 'recorded-query-followups',
                 'b05-replay-server', 'candidate-server-log', 'b05-replay-log', 'paid-calls', 'source-unchanged'):
        assert name in names
    for test in ('test_service_core_track', 'test_api', 'test_cross_camera_demo', 'test_demo_track_boxes',
                 'test_nl_query_parse', 'test_clock_mapping'):
        assert f'tests/q1q5/{test}.py' in config['pytest']['paths']
    assert {'AMIDST_DEMO_HOME', 'AMIDST_ROOT_8CAM'} <= set(config['required_env'])
    browser = {c['name']: c for c in config['browser']}
    assert [browser[n]['env']['UI_QA_HEIGHT'] for n in ('rule-real-e2e-900', 'rule-real-e2e-1300')] == ['900', '1300']
    assert all(c['env']['UI_QA_REQUIRE_8CAM'] == '1' for c in config['browser'] if c['kind'] == 'real-e2e')
    assert {n: c['min_checks'] for n, c in browser.items()} == {
        'rule-real-e2e-900': 363, 'rule-real-e2e-1300': 363, 'recorded-full-flow': 91, 'red-b1-demo': 20,
        'recorded-query-followups': 24}
    assert browser['red-b1-demo']['request_mode'] == 'RULES'
    assert {8785, 8791} <= set(config['protected_ports'])


def test_restart_disk_floor_matches_the_server():
    source = (REPO / 'scripts/demo_dependency_config.py').read_text(encoding='utf-8')
    assert re.search(r'^MIN_FREE = 8 \* 1024\*\*3$', source, re.M)
    assert demo_pin.RESTART_MIN_FREE == 8 * 1024 ** 3


def test_allowed_skips_name_tests_that_exist(config):
    sources = ''.join(p.read_text(encoding='utf-8') for p in (REPO / 'frontend/live-mode/test').glob('*.test.mjs'))
    live = next(s for s in config['node_suites'] if s['name'] == 'unit-node-live')
    assert len(live['allowed_skips']) == 2
    for name in live['allowed_skips']:
        assert f"'{name}'" in sources, name


def test_replay_manifest_pin_matches_the_server_pin(config):
    source = (REPO / 'scripts/serve_demo_integration.py').read_text(encoding='utf-8')
    pin = re.search(r"^P1_PIN = '([0-9a-f]{64})'", source, re.M).group(1)
    assert config['b05_replay']['manifest_sha256'] == pin


@pytest.mark.parametrize('change, code', [
    (lambda c: c.update(version=2), 'version'),
    (lambda c: c.pop('browser'), 'missing'),
    (lambda c: c.update(skip_missing_env=True), 'unknown'),
    (lambda c: c.update(required_env=['AMIDST_DEMO_HOME']), 'demo-roots'),
    (lambda c: c.update(protected_ports=[8791]), '8785'),
    (lambda c: c['required_paths'].remove(gate_module.PLAYWRIGHT), 'playwright'),
    (lambda c: c['browser'][0].update(kind='exit-code-only'), 'browser.kind'),
    (lambda c: c['browser'][0].pop('min_checks'), 'missing'),
    (lambda c: c['browser'][1].update(name=c['browser'][0]['name']), 'duplicate'),
    (lambda c: c['browser'][0].update(name='two words'), 'names:format'),
    (lambda c: c['browser'][0]['env'].update(UI_QA_BASE_URL='{pin_url}'), 'placeholder'),
    (lambda c: c['browser'][0]['env'].update(UI_QA_BASE_URL='http://127.0.0.1:8785'), 'literal-url'),
    (lambda c: c['browser'][0]['env'].update(G1_PIN_URL='{workbench_url}'), 'forbidden'),
    (lambda c: c['pytest'].update(paths=['/etc/passwd']), 'relative-path'),
    (lambda c: c['pytest'].update(max_skipped=-1), 'max_skipped'),
    (lambda c: c['node_suites'].clear(), 'node_suites'),
    (lambda c: c['b05_replay'].update(manifest_sha256='abc'), 'manifest_sha256'),
])
def test_invalid_configuration_is_rejected(tmp_path, config, change, code):
    broken = copy.deepcopy(config)
    change(broken)
    path = tmp_path / 'config.json'
    path.write_text(json.dumps(broken), encoding='utf-8')
    with pytest.raises(gate_module.GateError, match=re.escape(code)):
        gate_module.load_config(path)


def test_command_line_offers_no_way_to_replace_the_check_list(capsys):
    with pytest.raises(SystemExit):
        gate_module.main(['run', '--help'])
    assert '--config' not in capsys.readouterr().out


# -- RESULT.txt, sealing and demo_pin.py approve

def approve(monkeypatch, tmp_path, result, head=HEAD):
    monkeypatch.setattr(demo_pin, 'state', lambda: (head, ''))
    monkeypatch.setattr(demo_pin, 'PIN', tmp_path / 'pin/demo-pin.json')
    return demo_pin.approve('tester', result)


def finished_gate(tmp_path, config, failing=()):
    gate = make_gate(tmp_path, config)
    gate.out.mkdir()
    gate.head, gate.base = HEAD, 'b' * 40
    gate.facts['started'] = '2026-11-30T00:00:00+08:00'
    for name in gate_module.planned_checks(config):
        detail = f'{HEAD}-clean-checkout' if name == 'target' else 'detail with FAIL inside a PASS line'
        gate.record(name, name not in failing, detail)
    for name in gate_module.required_evidence(config):
        if name not in ('NOTES.md', 'RESULT.txt'):          # written by finalize()
            (gate.out / name).parent.mkdir(parents=True, exist_ok=True)
            (gate.out / name).write_text(f'{name}\n', encoding='utf-8')
    return gate


def test_all_pass_result_is_accepted_by_demo_pin(tmp_path, config, monkeypatch):
    gate = finished_gate(tmp_path, config)
    assert gate.finalize() is True
    lines = result_lines(gate)
    assert [line.split(' ')[0] for line in lines] == gate_module.planned_checks(config) + ['gate-overall']
    assert all(re.fullmatch(r'[a-z0-9-]+ \S+ PASS', line) for line in lines)
    assert lines[-1].startswith('gate-overall READY-candidate-cccccccc-')
    assert not (gate.out / 'RESULT.tmp').exists()
    assert approve(monkeypatch, tmp_path, gate.out / 'RESULT.txt') == 0
    assert json.loads((tmp_path / 'pin/demo-pin.json').read_text())['commit'] == HEAD


def test_one_failed_check_blocks_approval(tmp_path, config, monkeypatch):
    gate = finished_gate(tmp_path, config, failing={'red-b1-demo'})
    assert gate.finalize() is False
    lines = result_lines(gate)
    assert [line.split(' ')[0] for line in lines if line.endswith(' FAIL')] == ['red-b1-demo', 'gate-overall']
    assert 'failed-red-b1-demo' in lines[-1]
    with pytest.raises(SystemExit, match='GATE_NOT_PASSING'):
        approve(monkeypatch, tmp_path, gate.out / 'RESULT.txt')


def test_approve_refuses_a_gate_of_another_commit(tmp_path, config, monkeypatch):
    gate = finished_gate(tmp_path, config)
    gate.finalize()
    with pytest.raises(SystemExit, match='GATE_TARGET_IS_NOT_HEAD'):
        approve(monkeypatch, tmp_path, gate.out / 'RESULT.txt', head='d' * 40)
    assert not (tmp_path / 'pin/demo-pin.json').exists()


@pytest.mark.parametrize('damage, code', [
    ('drop-a-check', 'CHECK_LIST_DIFFERS_FROM_CONFIG'),
    ('one-pass-line', 'CHECK_LIST_DIFFERS_FROM_CONFIG'),
    ('edit-a-detail', 'RESULT_NOT_SEALED'),
    ('no-sums', 'RESULT_NOT_SEALED'),
    ('only-the-result', 'EVIDENCE_NOT_LISTED'),
    ('drop-a-receipt', 'EVIDENCE_MISSING_OR_CHANGED'),
    ('edit-a-log', 'EVIDENCE_MISSING_OR_CHANGED'),
    ('receipt-never-listed', 'EVIDENCE_NOT_LISTED'),
])
def test_approve_refuses_incomplete_or_edited_gates(tmp_path, config, monkeypatch, damage, code):
    gate = finished_gate(tmp_path, config)
    gate.finalize()
    result = gate.out / 'RESULT.txt'
    lines = result_lines(gate)
    if damage == 'drop-a-check':
        result.write_text('\n'.join(line for line in lines if not line.startswith('red-b1-demo ')) + '\n')
        gate_module.write_sums(gate.out)
    elif damage == 'one-pass-line':
        result.write_text('unit PASS\n')
        gate_module.write_sums(gate.out)
    elif damage == 'edit-a-detail':
        result.write_text('\n'.join(lines).replace('detail', 'edited', 1) + '\n')
    elif damage == 'only-the-result':
        digest = gate_module.sha256_file(result)
        (gate.out / 'SHA256SUMS').write_text(f'{digest}  ./RESULT.txt\n')
    elif damage == 'drop-a-receipt':
        (gate.out / 'red-b1-demo/receipt.json').unlink()
    elif damage == 'edit-a-log':
        (gate.out / 'logs/unit-pytest.log').write_text('different\n')
    elif damage == 'receipt-never-listed':
        (gate.out / 'red-b1-demo/receipt.json').unlink()
        gate_module.write_sums(gate.out)
    else:
        (gate.out / 'SHA256SUMS').unlink()
    with pytest.raises(SystemExit, match=code):
        approve(monkeypatch, tmp_path, result)


def test_verify_is_a_read_only_preview_of_approve(tmp_path, config, monkeypatch):
    gate = finished_gate(tmp_path, config)
    gate.finalize()
    pin = tmp_path / 'pin/demo-pin.json'
    monkeypatch.setattr(demo_pin, 'PIN', pin)
    home = tmp_path / 'demo-home'
    (home / 'state').mkdir(parents=True)
    free = {home / 'state': 9 * 1024 ** 3}     # only the state folder's disk matters; every other disk is full
    monkeypatch.setattr(demo_pin.shutil, 'disk_usage',
                        lambda path: shutil._ntuple_diskusage(0, 0, free.get(Path(path), 0)))
    tools = {'uv': '/opt/bin/uv'}
    monkeypatch.setattr(demo_pin.shutil, 'which', tools.get)
    result = str(gate.out / 'RESULT.txt')

    def verify(head=HEAD, demo_home=home):
        return demo_pin.main(['verify', '--gate', result, '--head', head, '--demo-home', str(demo_home)])

    assert verify() == 0
    free[home / 'state'] = int(7.9 * 1024 ** 3)  # the gate passed, but the demo could not start again
    with pytest.raises(SystemExit, match='DISK_BELOW_8_GIB'):
        verify()
    free[home / 'state'] = 9 * 1024 ** 3
    with pytest.raises(SystemExit, match='DEMO_STATE_FOLDER_MISSING'):
        verify(demo_home=tmp_path / 'elsewhere')
    (tmp_path / 'linked-home').symlink_to(home)           # the server refuses a symlinked owned root
    with pytest.raises(SystemExit, match='DEMO_HOME_NOT_CANONICAL'):
        free[tmp_path / 'linked-home/state'] = 9 * 1024 ** 3
        verify(demo_home=tmp_path / 'linked-home')
    with monkeypatch.context() as patched:
        patched.setattr(demo_pin.os, 'access', lambda path, mode: False)
        with pytest.raises(SystemExit, match='DEMO_STATE_FOLDER_NOT_WRITABLE'):
            verify()
    del tools['uv']
    with pytest.raises(SystemExit, match='UV_NOT_ON_PATH'):
        verify()
    tools['uv'] = '/opt/bin/uv'
    written = (gate.out / 'RESULT.txt').stat().st_mtime
    old = written - 23 * 3600 - 60                          # still approvable, but not for another hour
    os.utime(gate.out / 'RESULT.txt', (old, old))
    with pytest.raises(SystemExit, match='GATE_EXPIRES_WITHIN_1H'):
        verify()
    os.utime(gate.out / 'RESULT.txt', (written, written))
    assert verify() == 0
    with pytest.raises(SystemExit, match='GATE_TARGET_IS_NOT_HEAD'):
        verify('d' * 40)
    with pytest.raises(SystemExit, match='FULL_HEAD_SHA_REQUIRED'):
        verify(HEAD[:8])
    with pytest.raises(SystemExit):              # the state disk can never be left unstated
        demo_pin.main(['verify', '--gate', result, '--head', HEAD])
    (gate.out / 'logs/unit-pytest.log').unlink()
    with pytest.raises(SystemExit, match='EVIDENCE_MISSING_OR_CHANGED'):
        verify()
    assert not pin.exists()


@pytest.mark.parametrize('broken', ['write_notes', 'write_sums'])
def test_no_result_is_published_when_sealing_fails(tmp_path, config, monkeypatch, broken):
    gate = finished_gate(tmp_path, config)

    def full_disk(*args, **kwargs):
        raise OSError('No space left on device')
    monkeypatch.setattr(gate_module.Gate if broken == 'write_notes' else gate_module, broken, full_disk)
    with pytest.raises(OSError):
        gate.finalize()
    assert not (gate.out / 'RESULT.txt').exists()


def test_checks_that_never_ran_are_failures(tmp_path, config, monkeypatch):
    gate = make_gate(tmp_path, config)
    gate.out.mkdir()
    gate.facts['started'] = '2026-11-30T00:00:00+08:00'
    gate.record('target', True, 'clean')
    assert gate.finalize() is False
    lines = result_lines(gate)
    assert len(lines) == len(gate_module.planned_checks(config)) + 1
    assert 'unit-pytest not-run FAIL' in lines
    with pytest.raises(SystemExit, match='GATE_NOT_PASSING'):
        approve(monkeypatch, tmp_path, gate.out / 'RESULT.txt')


def test_interrupted_run_is_not_ready_even_if_every_check_passed(tmp_path, config):
    gate = finished_gate(tmp_path, config)
    assert gate.finalize(interrupted=True) is False
    assert result_lines(gate)[-1].endswith(' FAIL')


def test_unplanned_check_names_are_refused(tmp_path, config):
    gate = make_gate(tmp_path, config)
    with pytest.raises(gate_module.GateError, match='UNPLANNED_CHECK'):
        gate.record('hand-added-check', True, 'x')


def test_seal_follows_note_edits_but_never_a_changed_result(tmp_path, config):
    gate = finished_gate(tmp_path, config)
    gate.finalize()
    result = (gate.out / 'RESULT.txt').read_bytes()
    before = (gate.out / 'SHA256SUMS').read_text(encoding='utf-8')
    (gate.out / 'NOTES.md').write_text('edited\n', encoding='utf-8')
    (gate.out / 'extra-comparison.json').write_text('{}\n', encoding='utf-8')
    assert gate_module.main(['seal', '--out', str(gate.out)]) == 0
    after = (gate.out / 'SHA256SUMS').read_text(encoding='utf-8')
    assert before != after and 'SHA256SUMS' not in after and './extra-comparison.json' in after
    assert f'{gate_module.sha256_file(gate.out / "NOTES.md")}  ./NOTES.md' in after
    assert (gate.out / 'RESULT.txt').read_bytes() == result
    for name in ('logs/unit-pytest.log', 'RESULT.txt'):
        original = (gate.out / name).read_bytes()
        (gate.out / name).write_text('gate-overall hand-edited PASS\n', encoding='utf-8')
        assert gate_module.main(['seal', '--out', str(gate.out)]) == 2
        (gate.out / name).write_bytes(original)
    (gate.out / 'red-b1-demo/receipt.json').unlink()
    assert gate_module.main(['seal', '--out', str(gate.out)]) == 2
    assert (gate.out / 'SHA256SUMS').read_text(encoding='utf-8') == after
    assert gate_module.main(['seal', '--out', str(tmp_path / 'nothing')]) == 2


# -- fail closed before anything is started

def forbid_processes(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError('preflight failure must not start checks or servers')
    for name in ('execute', 'start_server', 'checks'):
        monkeypatch.setattr(gate_module.Gate, name, refuse)


def test_missing_required_environment_fails_the_gate(tmp_path, config, monkeypatch):
    forbid_processes(monkeypatch)
    gate = make_gate(tmp_path, config)
    assert gate.run() == 1
    line = preflight_line(gate)
    assert line.endswith(' FAIL')
    assert 'MISSING_ENV:AMIDST_DEMO_HOME' in line and 'MISSING_ENV:AMIDST_ROOT_8CAM' in line
    lines = result_lines(gate)
    assert 'unit-pytest not-run FAIL' in lines
    assert all(line.endswith(' FAIL') for line in lines if not line.startswith('target '))
    assert (gate.out / 'NOTES.md').is_file() and (gate.out / 'SHA256SUMS').is_file()
    assert not (gate.candidate / 'local').exists()


def test_symlinked_or_relative_demo_home_fails(tmp_path, config, monkeypatch):
    forbid_processes(monkeypatch)
    (tmp_path / 'bundle').mkdir()
    (tmp_path / 'link').symlink_to(tmp_path / 'bundle')
    gate = make_gate(tmp_path, config, environ=shell(AMIDST_DEMO_HOME=str(tmp_path / 'link'),
                                                     AMIDST_ROOT_8CAM=str(tmp_path / 'bundle')))
    assert gate.run() == 1
    assert 'ENV_NOT_CANONICAL_ABSOLUTE_PATH:AMIDST_DEMO_HOME' in preflight_line(gate)


@pytest.mark.parametrize('full', ['candidate', 'out', 'temp', 'home'])
def test_every_written_disk_counts_toward_the_disk_check(tmp_path, config, monkeypatch, full):
    (tmp_path / 'home').mkdir()
    gate = make_gate(tmp_path, config, environ=shell(AMIDST_DEMO_HOME=str(tmp_path / 'home')))
    gate.out.mkdir()
    gate.temp_base = tmp_path / 'temp'
    gate.temp_base.mkdir()
    low = {'candidate': gate.candidate, 'out': gate.out, 'temp': gate.temp_base, 'home': tmp_path / 'home'}[full]
    monkeypatch.setattr(gate_module.shutil, 'disk_usage', lambda path: shutil._ntuple_diskusage(
        0, 0, (4 if Path(path) == low else 9) * 1024 ** 3))
    gate.facts['disk_start'] = 9.0
    passed, detail = gate.check_disk()
    assert not passed and 'min-4.00' in detail


def test_environment_pointing_nowhere_fails(tmp_path, config, monkeypatch):
    forbid_processes(monkeypatch)
    (tmp_path / 'bundle').mkdir()
    gate = make_gate(tmp_path, config, environ=shell(AMIDST_DEMO_HOME=str(tmp_path / 'absent'),
                                                     AMIDST_ROOT_8CAM=str(tmp_path / 'bundle')))
    assert gate.run() == 1
    assert 'ENV_NOT_DIRECTORY:AMIDST_DEMO_HOME' in preflight_line(gate)


@pytest.mark.parametrize('where', ['same', 'inside'])
def test_demo_checkout_is_never_used_as_candidate_nor_written(tmp_path, config, monkeypatch, where):
    forbid_processes(monkeypatch)
    demo = repository(tmp_path / 'demo', {'.gitignore': 'local/\n'})
    candidate = demo if where == 'same' else repository(demo / 'local/clone', {'a.txt': 'a\n'})

    def no_clone(*args):
        raise AssertionError('no dependency may be written')
    monkeypatch.setattr(gate_module, 'clone_dependencies', no_clone)
    gate = make_gate(tmp_path, config, candidate=candidate, demo=demo, clone_deps=True)
    assert gate.run() == 1
    assert 'CANDIDATE_OVERLAPS_DEMO_CHECKOUT' in preflight_line(gate)


@pytest.mark.parametrize('linked', ['local/evidence', 'local', '.venv'])
def test_symlinked_write_folders_in_the_candidate_are_refused(tmp_path, config, monkeypatch, linked):
    forbid_processes(monkeypatch)
    shared = tmp_path / 'shared'
    shared.mkdir()
    candidate = repository(tmp_path / 'candidate', {'.gitignore': 'local\n.venv\n'})
    (candidate / linked).parent.mkdir(parents=True, exist_ok=True)
    (candidate / linked).symlink_to(shared)
    gate = make_gate(tmp_path, config, candidate=candidate, clone_deps=True)
    assert gate.run() == 1
    assert f'CANDIDATE_PATH_IS_SYMLINK:{linked}' in preflight_line(gate)
    assert list(shared.iterdir()) == []


@pytest.mark.parametrize('pin', [None, 'not json', '{"commit": "abc"}'])
def test_a_current_pin_is_required(tmp_path, config, monkeypatch, pin):
    forbid_processes(monkeypatch)
    demo = repository(tmp_path / 'demo', {'.gitignore': 'local/\n'})
    if pin is not None:
        (demo / 'local').mkdir()
        (demo / 'local/demo-pin.json').write_text(pin, encoding='utf-8')
    gate = make_gate(tmp_path, config, demo=demo)          # --base HEAD must not stand in for the pin
    assert gate.run() == 1
    assert 'NO_CURRENT_PIN_IN_DEMO_CHECKOUT' in preflight_line(gate)


def test_temporary_folder_may_not_sit_in_a_protected_folder(tmp_path, config, monkeypatch):
    forbid_processes(monkeypatch)
    gate = make_gate(tmp_path, config)
    (gate.demo / 'local/tmp').mkdir(parents=True)
    monkeypatch.setattr(gate_module.tempfile, 'tempdir', str(gate.demo / 'local/tmp'))
    assert gate.run() == 1
    assert 'TEMP_FOLDER_INSIDE_PROTECTED_FOLDER' in preflight_line(gate)
    assert list((gate.demo / 'local/tmp').iterdir()) == []


def test_a_protected_tmpdir_is_refused_without_probing_it(tmp_path, config, monkeypatch):
    gate = make_gate(tmp_path, config)
    (gate.demo / 'local/tmp').mkdir(parents=True)
    monkeypatch.setenv('TMPDIR', str(gate.demo / 'local/tmp'))
    monkeypatch.setattr(gate_module.tempfile, 'gettempdir', lambda: pytest.fail('would write a probe file'))
    assert gate.temporary_folder_is_protected() is True


def test_hard_linked_dependencies_are_refused(tmp_path, config, monkeypatch):
    forbid_processes(monkeypatch)
    demo = repository(tmp_path / 'demo', {'.gitignore': 'local/\n.venv/\n'})
    (demo / '.venv/lib').mkdir(parents=True)
    (demo / '.venv/lib/a.py').write_text('x = 1\n', encoding='utf-8')
    candidate = repository(tmp_path / 'candidate', {'.gitignore': 'local/\n.venv/\n'})
    (candidate / '.venv/lib').mkdir(parents=True)
    os.link(demo / '.venv/lib/a.py', candidate / '.venv/lib/a.py')
    gate = make_gate(tmp_path, config, candidate=candidate, demo=demo, clone_deps=True)
    assert gate.run() == 1
    assert 'DEPENDENCY_SHARES_FILES_WITH_SOURCE:.venv' in preflight_line(gate)
    items = config['dependency_clones']
    os.unlink(candidate / '.venv/lib/a.py')
    (candidate / '.venv/lib/a.py').write_text('x = 1\n', encoding='utf-8')
    assert gate_module.shared_dependencies(candidate, demo, items) == []


def test_candidate_probe_does_not_follow_redirects(tmp_path, config):
    reached = []

    class Target(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            reached.append(self.path)
            self.send_response(200)
            self.end_headers()

    class Redirect(Target):
        def do_GET(self):
            self.send_response(302)
            self.send_header('Location', f'http://127.0.0.1:{target.server_port}/config')
            self.end_headers()

    target, front = (ThreadingHTTPServer(('127.0.0.1', 0), handler) for handler in (Target, Redirect))
    threads = [threading.Thread(target=server.serve_forever, daemon=True) for server in (target, front)]
    for thread in threads:
        thread.start()
    try:
        gate = make_gate(tmp_path, config)
        assert gate.probe(f'http://127.0.0.1:{target.server_port}/ok') == target.server_port
        with pytest.raises(urllib.error.HTTPError):
            gate.probe(f'http://127.0.0.1:{front.server_port}/workbench-v2/')
        assert reached == ['/ok']
    finally:
        for server in (target, front):
            server.shutdown()
            server.server_close()


def test_base_must_be_the_commit_in_the_demo_pin_file(tmp_path, config, monkeypatch):
    forbid_processes(monkeypatch)
    demo = repository(tmp_path / 'demo', {'.gitignore': 'local/\n'})
    (demo / 'local').mkdir()
    (demo / 'local/demo-pin.json').write_text(json.dumps({'commit': 'e' * 40}), encoding='utf-8')
    gate = make_gate(tmp_path, config, demo=demo)          # base = candidate HEAD, an empty diff
    assert gate.run() == 1
    assert 'BASE_IS_NOT_THE_CURRENT_PIN:eeeeeeeeeeee' in preflight_line(gate)


def test_dirty_candidate_and_unknown_base_fail(tmp_path, config, monkeypatch):
    forbid_processes(monkeypatch)
    candidate = repository(tmp_path / 'candidate', {'a.txt': 'a\n'})
    (candidate / 'a.txt').write_text('changed\n', encoding='utf-8')
    gate = make_gate(tmp_path, config, candidate=candidate, base='0' * 40)
    assert gate.run() == 1
    lines = result_lines(gate)
    assert lines[0].startswith('target ') and lines[0].endswith('-dirty-checkout FAIL')
    assert 'CANDIDATE_DIRTY' in lines[1] and 'BASE_COMMIT_UNKNOWN' in lines[1]


def test_existing_evidence_is_never_overwritten(tmp_path, config):
    gate = make_gate(tmp_path, config)
    gate.out.mkdir()
    (gate.out / 'RESULT.txt').write_text('old PASS\n', encoding='utf-8')
    with pytest.raises(gate_module.GateError, match='OUT_MUST_BE_NEW_OR_EMPTY'):
        gate.run()
    assert (gate.out / 'RESULT.txt').read_text(encoding='utf-8') == 'old PASS\n'


@pytest.mark.parametrize('where, code', [
    ('demo', 'OUT_IN_DEMO_CHECKOUT'),
    ('demo/docs/gate-pin-x', 'OUT_IN_DEMO_CHECKOUT'),
    ('demo/local/runtime/live-main', 'OUT_IN_DEMO_CHECKOUT'),
    ('demo/local/evidence/api-usage', 'OUT_IN_DEMO_CHECKOUT'),
    ('demo/local/evidence/api-usage/gate-x', 'OUT_IN_DEMO_CHECKOUT'),
    ('demo/local/gate-x', 'OUT_IN_DEMO_CHECKOUT'),
    ('owned/gate-x', 'OUT_INSIDE_SOURCE_DATA'),
])
def test_out_may_not_touch_the_demo_checkout_or_source_data(tmp_path, config, where, code):
    (tmp_path / 'owned').mkdir()
    gate = make_gate(tmp_path, config, environ=shell(AMIDST_DEMO_HOME=str(tmp_path / 'owned')))
    gate.out = (tmp_path / where).resolve()
    existed = gate.out.exists()
    with pytest.raises(gate_module.GateError, match=code):
        gate.run()
    assert gate.out.exists() is existed and not (gate.out / 'RESULT.txt').exists()


def test_out_under_the_demo_local_folder_is_allowed(tmp_path, config):
    gate = make_gate(tmp_path, config)
    gate.out = gate.demo / 'local/evidence/gate-pin-x'
    gate.check_out()


def test_command_line_requires_base_demo_checkout_and_out(capsys):
    with pytest.raises(SystemExit) as error:
        gate_module.main(['run'])
    assert error.value.code == 2
    assert '--demo-checkout' in capsys.readouterr().err


def test_a_crashing_check_is_recorded_and_does_not_stop_the_gate(tmp_path, config):
    gate = make_gate(tmp_path, config)

    def crash():
        raise RuntimeError('boom')
    assert gate.step('git-diff-check', crash) is False
    assert gate.results['git-diff-check'] == (False, 'RuntimeError:boom')


def test_checks_are_not_started_below_the_disk_stop_line(tmp_path, config, monkeypatch):
    gate = make_gate(tmp_path, config)
    monkeypatch.setattr(gate, 'free_gib', lambda: 4.9)
    assert gate.guarded('unit-pytest', lambda: pytest.fail('must not start')) is False
    assert gate.results['unit-pytest'] == (False, 'not-run-disk-4.90-GiB-below-5')


# -- judging test output

def test_candidate_environment_drops_paid_pin_and_headful_variables():
    environ = {'PATH': '/bin', 'HOME': '/h', 'OPENAI_API_KEY': 'k', 'AMIDST_API_ENABLED': '1',
               'AMIDST_API_MAX_USD_TOTAL': '9', 'AMIDST_RECORDED_AGENT': 'openai', 'AMIDST_HEADFUL': '1',
               'AMIDST_ROOT': '/x', 'G1_PIN_URL': 'u', 'RECORDED_NL_VERIFY_API': '1', 'UI_QA_BASE_URL': 'u',
               'DEMO_GATE_ALLOWED_ORIGINS': 'u', 'http_proxy': 'p', 'HTTPS_PROXY': 'p', 'PYTHONPATH': '/other'}
    env = gate_module.sanitized_env(environ, {'AMIDST_DEMO_HOME': '/d'})
    assert env == {'PATH': '/bin', 'HOME': '/h', 'AMIDST_DEMO_HOME': '/d', 'NO_PROXY': '127.0.0.1,localhost',
                   'no_proxy': '127.0.0.1,localhost', 'PYTHONDONTWRITEBYTECODE': '1'}


def node_output(skipped_names=('b one',), skipped=None, todo=0, failed=0):
    lines = ['✔ a (1ms)', *(f'﹣ {name} (0.427125ms) # SKIP' for name in skipped_names), 'ℹ tests 10',
             'ℹ suites 0', 'ℹ pass 9', f'ℹ fail {failed}', 'ℹ cancelled 0',
             f'ℹ skipped {len(skipped_names) if skipped is None else skipped}', f'ℹ todo {todo}']
    return '\n'.join(lines) + '\n'


@pytest.mark.parametrize('output, allowed, passed', [
    (node_output(), ['b one'], True),
    (node_output(()), [], True),
    (node_output(), [], False),                          # a skip nobody allowed
    (node_output(('b one', 'new skip')), ['b one', 'b two'], False),
    (node_output(skipped=2), ['b one'], False),          # a skip whose name cannot be read
    (node_output((), todo=1), [], False),
    (node_output((), failed=1), [], False),
])
def test_node_results_allow_only_the_named_skips(output, allowed, passed):
    assert gate_module.judge_node(gate_module.parse_node_summary(output), allowed)[0] is passed


def test_node_summary_must_exist():
    with pytest.raises(gate_module.GateError, match='NODE_SUMMARY_MISSING'):
        gate_module.parse_node_summary('crashed before the summary\n')


@pytest.mark.parametrize('summary, passed', [
    ('697 passed in 13.99s', True),
    ('685 passed, 12 skipped in 20.01s', False),
    ('697 passed, 12 deselected in 13.99s', False),
    ('696 passed, 1 xfailed in 13.99s', False),
    ('696 passed, 1 xpassed in 13.99s', False),
    ('== 1 failed, 288 passed, 2 errors in 90.00s (0:01:30) ==', False),
])
def test_pytest_results_count_every_test_that_did_not_run(summary, passed):
    found = gate_module.parse_pytest_summary(f'....\n{summary}\n')
    assert gate_module.judge_pytest(found, 0)[0] is passed


def test_pytest_summary_must_exist():
    with pytest.raises(gate_module.GateError, match='PYTEST_SUMMARY_MISSING'):
        gate_module.parse_pytest_summary('INTERNALERROR\n')


MARK = gate_module.SERVER_ERROR_MARK
STARTED = '{"url": "http://127.0.0.1:1/workbench-v2/"}\n'


def request_error(*names):
    return MARK + json.dumps({'exceptions': list(names)}) + '\n'


def test_server_log_accepts_only_closed_connections():
    log = STARTED + request_error('BrokenPipeError', 'BrokenPipeError') + request_error('ConnectionResetError')
    assert gate_module.judge_server_log(log) == (True, '1-startup-lines-2-closed-connections-0-unexpected-lines')


@pytest.mark.parametrize('log', [
    STARTED + request_error('ValueError'),
    STARTED + request_error('BrokenPipeError', 'KeyError'),     # a real error behind a closed connection
    STARTED + request_error(),
    STARTED + MARK + 'not json\n',
    STARTED + 'Traceback (most recent call last):\n  x  # BrokenPipeError\nStopIteration\n',
    STARTED + 'ERROR something went wrong\n',
    STARTED + STARTED,
    '',
])
def test_server_log_fails_on_anything_else(log):
    assert not gate_module.judge_server_log(log)[0]


def spec(kind, least, **extra):
    return {'kind': kind, 'min_checks': least, **extra}


CHECKS = [{'passed': True}] * 3
RULES = [{'mode': 'RULES', 'status': 200}]


@pytest.mark.parametrize('config_spec, document, passed', [
    (spec('real-e2e', 363, min_screenshots=1), {'checks': 363, 'errors': [], 'http': [], 'results': [{}]}, True),
    (spec('real-e2e', 363, min_screenshots=2), {'checks': 363, 'errors': [], 'http': [], 'results': [{}]}, False),
    (spec('real-e2e', 363), {'checks': 362, 'errors': [], 'http': []}, False),
    (spec('real-e2e', 1), {'checks': 363, 'errors': ['x'], 'http': []}, False),
    (spec('real-e2e', 1), {'checks': 363, 'errors': [], 'http': [500]}, False),
    (spec('real-e2e', 1), {}, False),
    (spec('check-list', 3), {'checks': CHECKS, 'errors': []}, True),
    (spec('check-list', 4), {'checks': CHECKS, 'errors': []}, False),
    (spec('check-list', 1), {'checks': CHECKS + [{'passed': False}], 'errors': []}, False),
    (spec('check-list', 1), {'checks': CHECKS}, False),
    (spec('check-list', 3, request_mode='RULES'), {'checks': CHECKS, 'errors': [], 'requests': RULES}, True),
    (spec('check-list', 3, request_mode='RULES'), {'checks': CHECKS, 'errors': [], 'requests': []}, False),
    (spec('check-list', 3, request_mode='RULES'),
     {'checks': CHECKS, 'errors': [], 'requests': RULES + [{'mode': 'API', 'status': 200}]}, False),
    (spec('check-count', 24), {'checks': 24, 'errors': [], 'realAPI': False}, True),
    (spec('check-count', 24), {'checks': 23, 'errors': [], 'realAPI': False}, False),
    (spec('check-count', 24), {'checks': 24, 'errors': [], 'realAPI': True}, False),
    (spec('check-count', 24), {'checks': 24, 'errors': []}, False),
])
def test_browser_receipts(config_spec, document, passed):
    assert gate_module.judge_receipt(config_spec, document)[0] is passed


@pytest.mark.parametrize('log, passed', [
    ('GUARD_ACTIVE\n', True),
    ('GUARD_ACTIVE\nBLOCKED GET http://127.0.0.1:8791 /config\n', True),
    ('GUARD_ACTIVE\nBLOCKED POST http://127.0.0.1:8791 /config\n', False),
    ('BLOCKED GET http://127.0.0.1:8791 /config\n', False),
    ('', False),
])
def test_network_guard_log(log, passed):
    assert gate_module.judge_network(log)[0] is passed


def test_changed_tests_since_base_are_selected(tmp_path):
    repo = repository(tmp_path / 'r', {'tests/q1q5/test_old.py': '1\n', 'tests/q1q5/test_gone.py': '1\n',
                                       'src/a.py': '1\n'})
    base = gate_module.git(repo, 'rev-parse', 'HEAD')
    (repo / 'tests/q1q5/test_gone.py').unlink()
    commit(repo, {'tests/q1q5/test_old.py': '2\n', 'tests/q1q5/test_new.py': '1\n', 'tests/q1q5/conftest.py': '1\n',
                  'tests/q1q5/test_data.json': '{}\n', 'src/a.py': '2\n'}, 'second')
    assert gate_module.changed_tests(repo, base, ['tests/q1q5']) == [
        'tests/q1q5/test_new.py', 'tests/q1q5/test_old.py']
    assert gate_module.changed_tests(repo, base, []) == []


# -- helpers that touch processes

def test_dependency_clones_share_nothing_writable_with_the_source(tmp_path):
    source, candidate = tmp_path / 'source', tmp_path / 'candidate'
    (source / '.venv/bin').mkdir(parents=True)
    (source / '.venv/pyvenv.cfg').write_text('home = x\n', encoding='utf-8')
    (source / '.venv/bin/python').symlink_to('/nonexistent/python3.12')
    (source / 'deps/pkg').mkdir(parents=True)
    (source / 'deps/pkg/a.js').write_text('a\n', encoding='utf-8')
    candidate.mkdir()
    items = [{'path': '.venv', 'source': '.venv'}, {'path': 'frontend/node_modules', 'source': 'deps'}]
    assert gate_module.clone_dependencies(candidate, source, items) == ['.venv', 'frontend/node_modules']
    assert os.readlink(candidate / '.venv/bin/python') == '/nonexistent/python3.12'
    cloned = candidate / '.venv/pyvenv.cfg'
    assert cloned.stat().st_ino != (source / '.venv/pyvenv.cfg').stat().st_ino
    cloned.chmod(0o600)
    cloned.write_text('changed by the candidate\n', encoding='utf-8')
    assert (source / '.venv/pyvenv.cfg').read_text(encoding='utf-8') == 'home = x\n'
    assert (candidate / 'frontend/node_modules/pkg/a.js').read_text(encoding='utf-8') == 'a\n'
    assert gate_module.clone_dependencies(candidate, source, items) == []
    with pytest.raises(gate_module.GateError, match='DEPENDENCY_SOURCE_MISSING'):
        gate_module.clone_dependencies(candidate, source, [{'path': 'new', 'source': 'absent'}])


def test_kill_group_waits_for_children_that_ignore_sigterm():
    child = 'import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print("up", flush=True); time.sleep(60)'
    parent = ('import subprocess,sys; p=subprocess.Popen([sys.executable,"-c",sys.argv[1]],stdout=subprocess.PIPE); '
              'p.stdout.readline(); print(p.pid, flush=True)')
    process = subprocess.Popen([sys.executable, '-c', parent, child], stdout=subprocess.PIPE, text=True,
                               start_new_session=True)
    grandchild = int(process.stdout.readline())
    process.wait(30)                                       # the leader has already exited
    try:
        assert gate_module.group_alive(process.pid)
        assert gate_module.kill_group(process, grace_s=2) is True
        assert not gate_module.group_alive(process.pid)
    finally:
        try:
            os.kill(grandchild, signal.SIGKILL)
        except ProcessLookupError:
            pass


def test_leftover_processes_are_found_by_their_command_line(tmp_path):
    process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)', str(tmp_path)])
    try:
        deadline = time.monotonic() + 10
        while process.pid not in gate_module.processes_mentioning(str(tmp_path)):
            assert time.monotonic() < deadline
            time.sleep(0.1)
    finally:
        process.kill()
        process.wait()


SERVER = '''
import json, threading, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        if self.path == '/closed':
            try: raise BrokenPipeError(32, 'Broken pipe')
            except OSError: raise ConnectionResetError(54, 'reset')
        raise KeyError(self.path)
server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
server.daemon_threads = False
thread = threading.Thread(target=server.serve_forever); thread.start()
print(json.dumps({'url': f'http://127.0.0.1:{server.server_port}/'}), flush=True)
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
for path in PATHS:
    try: opener.open(f'http://127.0.0.1:{server.server_port}{path}', timeout=10)
    except Exception: pass
server.shutdown(); server.server_close()
'''


@pytest.mark.parametrize('paths, passed', [(['/closed'] * 8, True), (['/closed', '/real'], False)])
def test_server_wrapper_writes_one_line_per_request_error(tmp_path, paths, passed):
    script = tmp_path / 'server.py'
    script.write_text(f'PATHS = {paths!r}\n{SERVER}', encoding='utf-8')
    done = subprocess.run([sys.executable, '-B', str(REPO / 'scripts/demo_gate_serve.py'), str(script)],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60, check=True)
    errors = [line for line in done.stdout.splitlines() if line.startswith(MARK)]
    assert len(errors) == len(paths) and 'Traceback' not in done.stdout
    assert '"ConnectionResetError", "BrokenPipeError"' in errors[0]
    assert gate_module.judge_server_log(done.stdout)[0] is passed


FAKE_PLAYWRIGHT = '''
export const chromium = {
  name() { return 'chromium'; },
  async launch(options) {
    const routes = [], contexts = [], sent = [];
    return {routes, contexts, sent, options,
      async newContext(o) {
        const request = {async fetch(target, opts) { sent.push([String(target), opts]); return 'sent'; },
          get(target, opts) { return this.fetch(target, {...opts, method: 'GET'}); }};
        const context = {o, request, async route(p, h) { routes.push([p, h]); },
          async newPage() { return {once() {}, request}; }, async close() {}};
        contexts.push(context);
        return context;
      },
      async newPage() { throw new Error('unguarded page'); }};
  },
};
'''
PROBE = '''
const {chromium} = await import(process.argv[1]);
const browser = await chromium.launch({args: ['--use-gl=angle']});
const page = await browser.newPage();
const refusedRequests = [];
for (const target of ['http://127.0.0.1:8791/config', '/relative', 'https://example.invalid/'])
  await page.request.get(target).catch(error => refusedRequests.push(error.message));
await page.request.get('http://127.0.0.1:5501/api', {maxRedirects: 5});
const [pattern, handler] = browser.routes[0];
const outside = ['http://127.0.0.1:8791/config', 'http://127.0.0.1:8785/', 'https://example.invalid/x',
  'ws://127.0.0.1:5500x/socket', 'http://127.0.0.1:55001/x', 'http://localhost:5500/x'];
const inside = ['http://127.0.0.1:5500/workbench-v2/', 'http://127.0.0.1:5501/api/q', 'data:image/png;base64,AA',
  'blob:http://127.0.0.1:5500/a'];
await handler({request: () => ({url: () => 'http://127.0.0.1:8791/config?x=1', method: () => 'GET'}), abort: () => {}});
let refused = false;
try { chromium.connectOverCDP('x'); } catch { refused = true; }
console.log(JSON.stringify({blocked: outside.filter(u => !pattern.test(u)), passed: inside.filter(u => pattern.test(u)),
  refused, name: chromium.name(), args: browser.options.args, refusedRequests, sent: browser.sent}));
'''


@pytest.mark.skipif(not shutil.which('node'), reason='node not installed')
def test_browser_guard_refuses_every_other_origin(tmp_path):
    fake, log = tmp_path / 'playwright.mjs', tmp_path / 'network.log'
    fake.write_text(FAKE_PLAYWRIGHT, encoding='utf-8')
    env = {**os.environ, 'DEMO_GATE_PLAYWRIGHT': str(fake), 'DEMO_GATE_NETWORK_LOG': str(log),
           'DEMO_GATE_ALLOWED_ORIGINS': 'http://127.0.0.1:5500,http://127.0.0.1:5501',
           'DEMO_GATE_PROTECTED_PORTS': '8785,8791'}
    guard = (REPO / 'scripts/demo_gate_playwright.mjs').as_uri()
    done = subprocess.run(['node', '--input-type=module', '-e', PROBE, guard], env=env, capture_output=True,
                          text=True, timeout=60, check=True)
    found = json.loads(done.stdout)
    rules = ', '.join(f'MAP {host}:{port} ~NOTFOUND' for port in (8785, 8791)
                      for host in ('127.0.0.1', 'localhost', '[::1]'))
    assert found == {'blocked': [], 'passed': [], 'refused': True, 'name': 'chromium',
                     'args': ['--use-gl=angle', f'--host-resolver-rules={rules}'],
                     'refusedRequests': ['DEMO_GATE_REFUSED_REQUEST'] * 3,
                     'sent': [['http://127.0.0.1:5501/api', {'maxRedirects': 0, 'method': 'GET'}]]}
    text = log.read_text(encoding='utf-8')
    assert text.splitlines() == [
        'GUARD_ACTIVE', 'BLOCKED GET http://127.0.0.1:8791 /config', 'BLOCKED GET relative-url /relative',
        'BLOCKED GET https://example.invalid /', 'BLOCKED GET http://127.0.0.1:8791 /config']
    assert gate_module.judge_network(text)[0]
