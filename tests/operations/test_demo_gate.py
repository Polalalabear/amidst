"""Gate configuration, RESULT.txt format and fail-closed behaviour of scripts/demo_gate.py (#849).

No server, browser, node or lsof is started: these run in CI on Linux.
"""
import copy
import importlib.util
import json
import os
import re
import subprocess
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


def make_gate(tmp_path, config, *, environ=None, candidate=None, demo=None, base='HEAD', link_deps=False):
    candidate = candidate or repository(tmp_path / 'candidate', {'a.txt': 'a\n'})
    demo = demo or repository(tmp_path / 'demo', {'b.txt': 'b\n'})
    return gate_module.Gate(config, CONFIG_PATH, candidate, base, demo, tmp_path / 'out',
                            environ=environ if environ is not None else {'PATH': os.environ.get('PATH', '')},
                            link_deps=link_deps)


def result_lines(gate):
    return (gate.out / 'RESULT.txt').read_text(encoding='utf-8').splitlines()


# -- committed configuration

def test_committed_config_points_at_files_in_the_repository(config):
    for path in config['pytest']['paths']:
        assert (REPO / path).exists(), path
    for check in config['browser']:
        assert (REPO / check['script']).is_file(), check['script']
    for suite in config['node_suites']:
        assert list(REPO.glob(suite['glob'])), suite['glob']
    assert (REPO / 'scripts/qa_demo_update.py').is_file()
    assert (REPO / 'scripts/start_q1q5_demo.py').is_file()


def test_committed_config_covers_the_last_gate(config):
    names = gate_module.planned_checks(config)
    for name in ('unit-node-workbench-v2', 'unit-node-live', 'unit-pytest', 'dependency-smoke', 'rule-real-e2e-900',
                 'rule-real-e2e-1300', 'recorded-full-flow', 'red-b1-demo', 'recorded-query-followups',
                 'b05-replay-server', 'paid-calls', 'source-unchanged'):
        assert name in names
    for test in ('test_service_core_track', 'test_api', 'test_cross_camera_demo', 'test_demo_track_boxes',
                 'test_nl_query_parse', 'test_clock_mapping'):
        assert f'tests/q1q5/{test}.py' in config['pytest']['paths']
    assert {'AMIDST_DEMO_HOME', 'AMIDST_ROOT_8CAM'} <= set(config['required_env'])
    real = [c for c in config['browser'] if c['kind'] == 'real-e2e']
    assert sorted(c['env']['UI_QA_HEIGHT'] for c in real) == ['1300', '900']
    assert all(c['env']['UI_QA_REQUIRE_8CAM'] == '1' for c in real)
    assert {8785, 8791} <= set(config['protected_ports'])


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
    (lambda c: c['browser'][0].update(kind='exit-code-only'), 'browser.kind'),
    (lambda c: c['browser'][1].update(name=c['browser'][0]['name']), 'duplicate'),
    (lambda c: c['browser'][0].update(name='two words'), 'names:format'),
    (lambda c: c['browser'][0]['env'].update(UI_QA_BASE_URL='{pin_url}'), 'placeholder'),
    (lambda c: c['browser'][0]['env'].update(G1_PIN_URL='http://127.0.0.1:8785'), 'forbidden'),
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


# -- RESULT.txt and demo_pin.py approve

def approve(monkeypatch, tmp_path, result):
    monkeypatch.setattr(demo_pin, 'state', lambda: ('c' * 40, ''))
    monkeypatch.setattr(demo_pin, 'PIN', tmp_path / 'pin/demo-pin.json')
    return demo_pin.approve('tester', result)


def finished_gate(tmp_path, config, failing=()):
    gate = make_gate(tmp_path, config)
    gate.out.mkdir()
    gate.head, gate.base = 'c' * 40, 'b' * 40
    gate.facts['started'] = '2026-11-30T00:00:00+08:00'
    for name in gate_module.planned_checks(config):
        gate.record(name, name not in failing, 'detail with FAIL inside a PASS line')
    return gate


def test_all_pass_result_is_accepted_by_demo_pin(tmp_path, config, monkeypatch):
    gate = finished_gate(tmp_path, config)
    assert gate.finalize() is True
    lines = result_lines(gate)
    assert [line.split(' ')[0] for line in lines] == gate_module.planned_checks(config) + ['gate-overall']
    assert all(re.fullmatch(r'[a-z0-9-]+ \S+ PASS', line) for line in lines)
    assert lines[-1].startswith('gate-overall READY-candidate-cccccccc-')
    assert approve(monkeypatch, tmp_path, gate.out / 'RESULT.txt') == 0
    assert (tmp_path / 'pin/demo-pin.json').is_file()


def test_one_failed_check_blocks_approval(tmp_path, config, monkeypatch):
    gate = finished_gate(tmp_path, config, failing={'red-b1-demo'})
    assert gate.finalize() is False
    lines = result_lines(gate)
    assert [line for line in lines if line.endswith(' FAIL')] == [
        line for line in lines if line.split(' ')[0] in ('red-b1-demo', 'gate-overall')]
    assert 'failed-red-b1-demo' in lines[-1]
    with pytest.raises(SystemExit, match='GATE_NOT_PASSING'):
        approve(monkeypatch, tmp_path, gate.out / 'RESULT.txt')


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
    lines = result_lines(gate)
    preflight = next(line for line in lines if line.startswith('preflight '))
    assert preflight.endswith(' FAIL')
    assert 'MISSING_ENV:AMIDST_DEMO_HOME' in preflight and 'MISSING_ENV:AMIDST_ROOT_8CAM' in preflight
    assert 'unit-pytest not-run FAIL' in lines
    assert all(line.endswith(' FAIL') for line in lines if not line.startswith('target '))
    assert (gate.out / 'NOTES.md').is_file() and (gate.out / 'SHA256SUMS').is_file()
    assert not (gate.candidate / 'local').exists()


def test_environment_pointing_nowhere_fails(tmp_path, config, monkeypatch):
    forbid_processes(monkeypatch)
    (tmp_path / 'bundle').mkdir()
    gate = make_gate(tmp_path, config, environ={'PATH': os.environ.get('PATH', ''),
                                                'AMIDST_DEMO_HOME': str(tmp_path / 'absent'),
                                                'AMIDST_ROOT_8CAM': str(tmp_path / 'bundle')})
    assert gate.run() == 1
    assert any('ENV_NOT_DIRECTORY:AMIDST_DEMO_HOME' in line for line in result_lines(gate))


@pytest.mark.parametrize('where', ['same', 'inside'])
def test_demo_checkout_is_never_used_as_candidate_nor_written(tmp_path, config, monkeypatch, where):
    forbid_processes(monkeypatch)
    demo = repository(tmp_path / 'demo', {'.gitignore': 'local/\n'})
    candidate = demo if where == 'same' else repository(demo / 'local/clone', {'a.txt': 'a\n'})

    def no_link(*args):
        raise AssertionError('no dependency link may be written')
    monkeypatch.setattr(gate_module, 'hardlink_dependencies', no_link)
    gate = make_gate(tmp_path, config, candidate=candidate, demo=demo, link_deps=True)
    assert gate.run() == 1
    assert any('CANDIDATE_OVERLAPS_DEMO_CHECKOUT' in line for line in result_lines(gate))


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


@pytest.mark.parametrize('where, code', [('demo/docs/gate', 'OUT_IN_DEMO_WORKTREE'),
                                         ('demo', 'OUT_IN_DEMO_WORKTREE'),
                                         ('owned/evidence', 'OUT_INSIDE_SOURCE_DATA')])
def test_out_may_not_touch_the_demo_worktree_or_source_data(tmp_path, config, where, code):
    (tmp_path / 'owned').mkdir()
    gate = make_gate(tmp_path, config, environ={'PATH': os.environ.get('PATH', ''),
                                                'AMIDST_DEMO_HOME': str(tmp_path / 'owned')})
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


# -- helpers

def test_candidate_environment_drops_paid_pin_and_headful_variables():
    shell = {'PATH': '/bin', 'HOME': '/h', 'OPENAI_API_KEY': 'k', 'AMIDST_API_ENABLED': '1',
             'AMIDST_API_MAX_USD_TOTAL': '9', 'AMIDST_RECORDED_AGENT': 'openai', 'AMIDST_HEADFUL': '1',
             'AMIDST_ROOT': '/x', 'G1_PIN_URL': 'u', 'RECORDED_NL_VERIFY_API': '1', 'UI_QA_BASE_URL': 'u',
             'http_proxy': 'p', 'HTTPS_PROXY': 'p', 'PYTHONPATH': '/other'}
    env = gate_module.sanitized_env(shell, {'AMIDST_DEMO_HOME': '/d'})
    assert env == {'PATH': '/bin', 'HOME': '/h', 'AMIDST_DEMO_HOME': '/d', 'NO_PROXY': '127.0.0.1,localhost',
                   'no_proxy': '127.0.0.1,localhost', 'PYTHONDONTWRITEBYTECODE': '1'}


def test_node_summary():
    text = '✔ a (1ms)\nℹ tests 159\nℹ suites 0\nℹ pass 157\nℹ fail 0\nℹ cancelled 0\nℹ skipped 2\nℹ todo 0\n'
    assert gate_module.parse_node_summary(text) == {'tests': 159, 'pass': 157, 'fail': 0, 'cancelled': 0,
                                                    'skipped': 2}
    with pytest.raises(gate_module.GateError, match='NODE_SUMMARY_MISSING'):
        gate_module.parse_node_summary('crashed before the summary\n')


def test_pytest_summary():
    parse = gate_module.parse_pytest_summary
    assert parse('....\n697 passed in 13.99s\n') == {'passed': 697, 'failed': 0, 'skipped': 0, 'errors': 0}
    assert parse('SKIPPED [1] x\n685 passed, 12 skipped in 20.01s\n')['skipped'] == 12
    mixed = parse('== 1 failed, 288 passed, 1 skipped, 2 errors in 90.00s (0:01:30) ==\n')
    assert mixed == {'passed': 288, 'failed': 1, 'skipped': 1, 'errors': 2}
    with pytest.raises(gate_module.GateError, match='PYTEST_SUMMARY_MISSING'):
        parse('INTERNALERROR\n')


HEADER = 'Traceback (most recent call last):\n'
PIPE = 'BrokenPipeError: [Errno 32] Broken pipe\n'
RESET = 'ConnectionResetError: [Errno 54] Connection reset by peer\n'
FRAME = ('  File "p1_workbench.py", line 257, in do_POST\n'
         '    except (ValueError,KeyError,TypeError,OSError):return self.reply(403,b)\n    ^^^^\n')


def test_server_log_accepts_interleaved_closed_connection_tracebacks():
    # Shape seen in a real candidate log: two threads splice separators and print() fragments into lines.
    log = ('{"url": "http://127.0.0.1:60948/workbench-v2/"}\n' + '-' * 40 + '\n'
           "Exception occurred during processing of request from ('127.0.0.1', 61362)\n"
           + HEADER + FRAME + PIPE + '\nDuring handling of the above exception, another exception occurred:\n\n'
           + 'Exception occurred during processing of request from ' + HEADER + FRAME
           + '-' * 40 + FRAME + "('127.0.0.1', 62506)\n" + RESET + '-' * 40 + HEADER + FRAME
           + 'Exception occurred during processing of request from ' + PIPE)
    passed, detail = gate_module.judge_server_log(log)
    assert passed, detail
    assert detail.startswith('3-tracebacks-3-exceptions-BrokenPipeError-2-ConnectionResetError-1-')
    assert gate_module.judge_server_log('{"url": "x"}\n')[0]


@pytest.mark.parametrize('log', [
    HEADER + FRAME + 'ValueError: EXTERNAL_LOCAL_INPUT_DENIED\n',
    HEADER + FRAME + PIPE + HEADER + FRAME + 'amidst.q1q5.api.APIError: FORBIDDEN\n',
    HEADER + FRAME + 'KeyboardInterrupt\n',
    HEADER + FRAME + 'StopIteration\n',          # unrecognised class: traceback without a counted exception
    HEADER + FRAME,                               # unterminated
    'ValueError: logged without a traceback\n',
    PIPE,                                         # allowed class but the counts disagree
])
def test_server_log_fails_on_anything_else(log):
    assert not gate_module.judge_server_log(log)[0]


@pytest.mark.parametrize('kind, document, passed', [
    ('real-e2e', {'checks': 363, 'errors': [], 'http': [], 'results': [{}]}, True),
    ('real-e2e', {'checks': 363, 'errors': ['x'], 'http': []}, False),
    ('real-e2e', {'checks': 363, 'errors': [], 'http': [500]}, False),
    ('real-e2e', {'checks': 0, 'errors': [], 'http': []}, False),
    ('real-e2e', {}, False),
    ('check-list', {'checks': [{'passed': True}], 'errors': []}, True),
    ('check-list', {'checks': [{'passed': True}, {'passed': False}], 'errors': []}, False),
    ('check-list', {'checks': [], 'errors': []}, False),
    ('check-list', {'checks': [{'passed': True}]}, False),
    ('check-count', {'checks': 24, 'errors': [], 'realAPI': False}, True),
    ('check-count', {'checks': 24, 'errors': [], 'realAPI': True}, False),
    ('check-count', {'checks': 24, 'errors': []}, False),
])
def test_browser_receipts(kind, document, passed):
    assert gate_module.judge_receipt(kind, document)[0] is passed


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


def test_dependency_links_are_hard_links_and_keep_symlinks(tmp_path):
    source, candidate = tmp_path / 'source', tmp_path / 'candidate'
    (source / '.venv/bin').mkdir(parents=True)
    (source / '.venv/pyvenv.cfg').write_text('home = x\n', encoding='utf-8')
    (source / '.venv/bin/python').symlink_to('/nonexistent/python3.12')
    (source / 'deps/pkg').mkdir(parents=True)
    (source / 'deps/pkg/a.js').write_text('a\n', encoding='utf-8')
    candidate.mkdir()
    links = [{'path': '.venv', 'source': '.venv'}, {'path': 'frontend/node_modules', 'source': 'deps'}]
    assert gate_module.hardlink_dependencies(candidate, source, links) == ['.venv', 'frontend/node_modules']
    assert (candidate / '.venv/bin/python').is_symlink()
    assert os.readlink(candidate / '.venv/bin/python') == '/nonexistent/python3.12'
    assert (candidate / '.venv/pyvenv.cfg').stat().st_ino == (source / '.venv/pyvenv.cfg').stat().st_ino
    assert (candidate / 'frontend/node_modules/pkg/a.js').read_text(encoding='utf-8') == 'a\n'
    assert gate_module.hardlink_dependencies(candidate, source, links) == []
    with pytest.raises(gate_module.GateError, match='DEPENDENCY_SOURCE_MISSING'):
        gate_module.hardlink_dependencies(candidate, source, [{'path': 'new', 'source': 'absent'}])


def test_seal_rewrites_checksums_after_notes_are_edited(tmp_path, config):
    gate = finished_gate(tmp_path, config)
    gate.finalize()
    result = (gate.out / 'RESULT.txt').read_bytes()
    before = (gate.out / 'SHA256SUMS').read_text(encoding='utf-8')
    (gate.out / 'NOTES.md').write_text('edited\n', encoding='utf-8')
    assert gate_module.main(['seal', '--out', str(gate.out)]) == 0
    after = (gate.out / 'SHA256SUMS').read_text(encoding='utf-8')
    assert before != after and 'SHA256SUMS' not in after
    assert f'{gate_module.sha256_file(gate.out / "NOTES.md")}  ./NOTES.md' in after
    assert (gate.out / 'RESULT.txt').read_bytes() == result
    assert gate_module.main(['seal', '--out', str(tmp_path / 'nothing')]) == 2
