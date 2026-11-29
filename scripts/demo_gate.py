#!/usr/bin/env python3
"""8785 candidate gate (#849): run the checks in ``configs/demo_gate_v1.json`` on a candidate checkout.

    demo_gate.py run --candidate CLONE --base PIN_SHA --demo-checkout DIR --out NEW_DIR [--clone-deps]
    demo_gate.py seal --out DIR

``run`` needs a clean scratch checkout of the candidate commit, never the pinned demo checkout.
It starts its own servers on ephemeral loopback ports with state inside the candidate's
``local/evidence/``, drives headless browsers that may only reach those two servers, stops
everything it started and writes into ``--out``:

* ``logs/``, one folder per browser check, ``NOTES.md`` (record skeleton; run ``seal`` after editing)
  and ``SHA256SUMS``;
* ``RESULT.txt``, published last: one ``<check> <detail> PASS|FAIL`` line per check, the input of
  ``demo_pin.py approve --gate``. Every configured check gets a line; a check that did not run is FAIL.

A missing required environment variable fails the gate; nothing is silently skipped. The check
list is the candidate's committed configuration; there is no option to replace it.
The demo checkout is only read (HEAD, status, pin file, usage ledger, and with ``--clone-deps``
the dependency folders that get copy-on-write cloned into the candidate). The script never writes a
pin, never requests anything from the running demo ports and makes no paid call. Standard library only.
Procedure: ``docs/operations/DEMO_8785_PIN.md``.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

SCRIPT = Path(__file__).resolve()
REPO = SCRIPT.parents[1]
CONFIG_PATH = 'configs/demo_gate_v1.json'
PLAYWRIGHT = 'tests/browser/core-preview/node_modules/playwright-core/index.mjs'
GIB = 1024 ** 3
OVERALL = 'gate-overall'
FIXED_HEAD = ('target', 'preflight', 'changes-since-base', 'git-diff-check')
FIXED_SERVERS = ('candidate-server', 'b05-replay-server')
FIXED_TAIL = ('candidate-server-log', 'b05-replay-log', 'paid-calls', 'cleanup', 'source-unchanged',
              'demo-checkout-unchanged', 'ports-unchanged', 'disk')
RECEIPT_KINDS = ('real-e2e', 'check-list', 'check-count')
PLACEHOLDERS = ('server_origin', 'workbench_url', 'replay_url', 'out')
# Variables the operator's shell must not leak into the candidate (paid calls, pin URL, headful, proxies).
DROP_PREFIXES = ('AMIDST_', 'OPENAI_', 'UI_QA_', 'RECORDED_NL_', 'LIVE_AB_', 'DEMO_GATE_')
DROP_NAMES = frozenset({
    'G1_PIN_URL', 'CORE_BASE_URL', 'PLAYWRIGHT_CORE_MODULE', 'CHROME_BIN', 'CHROME_EXECUTABLE', 'HEADLESS',
    'PYTHONPATH', 'NODE_OPTIONS', 'PYTEST_ADDOPTS',
    'http_proxy', 'https_proxy', 'all_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY',
})
SERVER_ERROR_MARK = 'GATE_REQUEST_ERROR '      # written by scripts/demo_gate_serve.py
ALLOWED_SERVER_EXCEPTIONS = ('BrokenPipeError', 'ConnectionResetError')
READ_METHODS = ('GET', 'HEAD', 'OPTIONS')


class GateError(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # a redirect is an error: it could point at a protected port


# ---------------------------------------------------------------------------- configuration

def load_config(path):
    """Read and validate the gate configuration; unknown or missing keys are errors."""
    config = json.loads(Path(path).read_text(encoding='utf-8'))

    def need(condition, code):
        if not condition:
            raise GateError(f'CONFIG_INVALID:{code}')

    def keys(value, required, optional, where):
        need(isinstance(value, dict), f'{where}:object')
        need(not set(required) - set(value), f'{where}:missing:{sorted(set(required) - set(value))}')
        extra = set(value) - set(required) - set(optional)
        need(not extra, f'{where}:unknown:{sorted(extra)}')

    def strings(value, where, allow_empty=False):
        need(isinstance(value, list) and (allow_empty or value) and
             all(isinstance(item, str) and item for item in value), f'{where}:strings')

    def relative(value, where):
        need(isinstance(value, str) and value and not Path(value).is_absolute() and '..' not in Path(value).parts,
             f'{where}:relative-path')

    def positive(value, where):
        need(isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0, f'{where}:positive')

    def count(value, where):
        need(isinstance(value, int) and not isinstance(value, bool) and value >= 0, f'{where}:count')

    keys(config, ('version', 'required_env', 'dependency_clones', 'required_paths', 'chrome', 'min_free_gib',
                  'protected_ports', 'observed_ports', 'usage_ledger', 'node_suites', 'pytest',
                  'dependency_smoke', 'server', 'b05_replay', 'browser'), (), 'root')
    need(config['version'] == 1, 'version')
    strings(config['required_env'], 'required_env')
    need({'AMIDST_DEMO_HOME', 'AMIDST_ROOT_8CAM'} <= set(config['required_env']), 'required_env:demo-roots')
    for item in config['dependency_clones']:
        keys(item, ('path', 'source'), (), 'dependency_clones')
        relative(item['path'], 'dependency_clones.path')
        relative(item['source'], 'dependency_clones.source')
    strings(config['required_paths'], 'required_paths')
    for item in config['required_paths']:
        relative(item, 'required_paths')
    need(PLAYWRIGHT in config['required_paths'], 'required_paths:playwright')
    need(isinstance(config['chrome'], str) and config['chrome'], 'chrome')
    keys(config['min_free_gib'], ('start', 'run'), (), 'min_free_gib')
    positive(config['min_free_gib']['start'], 'min_free_gib.start')
    positive(config['min_free_gib']['run'], 'min_free_gib.run')
    for key in ('protected_ports', 'observed_ports'):
        need(isinstance(config[key], list) and all(isinstance(p, int) and 0 < p < 65536 for p in config[key]), key)
    need(8785 in config['protected_ports'], 'protected_ports:8785')
    relative(config['usage_ledger'], 'usage_ledger')
    need(config['node_suites'], 'node_suites:empty')
    for suite in config['node_suites']:
        keys(suite, ('name', 'glob', 'allowed_skips', 'timeout_s'), (), 'node_suites')
        relative(suite['glob'], 'node_suites.glob')
        strings(suite['allowed_skips'], 'node_suites.allowed_skips', allow_empty=True)
        positive(suite['timeout_s'], 'node_suites.timeout_s')
    tests = config['pytest']
    keys(tests, ('name', 'paths', 'add_changed_under', 'max_skipped', 'timeout_s'), (), 'pytest')
    strings(tests['paths'], 'pytest.paths')
    strings(tests['add_changed_under'], 'pytest.add_changed_under', allow_empty=True)
    for item in tests['paths'] + tests['add_changed_under']:
        relative(item, 'pytest.path')
    count(tests['max_skipped'], 'pytest.max_skipped')
    positive(tests['timeout_s'], 'pytest.timeout_s')
    keys(config['dependency_smoke'], ('name', 'timeout_s'), (), 'dependency_smoke')
    positive(config['dependency_smoke']['timeout_s'], 'dependency_smoke.timeout_s')
    keys(config['server'], ('expected_runs', 'start_timeout_s'), (), 'server')
    count(config['server']['expected_runs'], 'server.expected_runs')
    positive(config['server']['start_timeout_s'], 'server.start_timeout_s')
    keys(config['b05_replay'], ('bundle', 'manifest_sha256'), (), 'b05_replay')
    relative(config['b05_replay']['bundle'], 'b05_replay.bundle')
    need(re.fullmatch(r'[0-9a-f]{64}', config['b05_replay']['manifest_sha256']), 'b05_replay.manifest_sha256')
    need(config['browser'], 'browser:empty')
    for check in config['browser']:
        keys(check, ('name', 'script', 'receipt', 'kind', 'min_checks', 'timeout_s'),
             ('args', 'env', 'min_screenshots', 'request_mode'), 'browser')
        relative(check['script'], 'browser.script')
        relative(check['receipt'], 'browser.receipt')
        need(check['kind'] in RECEIPT_KINDS, f'browser.kind:{check["kind"]}')
        positive(check['min_checks'], 'browser.min_checks')
        positive(check['timeout_s'], 'browser.timeout_s')
        values = list(check.get('args', [])) + list(check.get('env', {}).values())
        need(all(isinstance(v, str) for v in values), 'browser.values')
        for value in values:
            need('://' not in value, 'browser.literal-url')
            for placeholder in re.findall(r'\{([^{}]*)\}', value):
                need(placeholder in PLACEHOLDERS, f'browser.placeholder:{placeholder}')
        need(not set(check.get('env', {})) & {'G1_PIN_URL', 'RECORDED_NL_VERIFY_API', 'AMIDST_HEADFUL'},
             'browser.env:forbidden')
    names = planned_checks(config) + [OVERALL]
    need(all(re.fullmatch(r'[a-z0-9][a-z0-9-]*', n) for n in names), 'names:format')
    need(len(names) == len(set(names)), 'names:duplicate')
    return config


def planned_checks(config):
    """Every check name, in RESULT.txt order (without the overall line)."""
    return [*FIXED_HEAD, *(s['name'] for s in config['node_suites']), config['pytest']['name'],
            config['dependency_smoke']['name'], *FIXED_SERVERS, *(b['name'] for b in config['browser']), *FIXED_TAIL]


# ---------------------------------------------------------------------------- pure helpers

def format_line(name, passed, detail):
    """``demo_pin.py approve`` rejects any line containing " FAIL": the detail therefore has no spaces."""
    compact = '-'.join(str(detail).split())[:600] or 'no-detail'
    return f'{name} {compact} {"PASS" if passed else "FAIL"}'


def required_evidence(config):
    """Files a complete passing gate folder always holds."""
    dependency = config['dependency_smoke']['name']
    logged = ['changes-since-base', 'git-diff-check', *(s['name'] for s in config['node_suites']),
              config['pytest']['name'], dependency, f'{dependency}.stderr', 'candidate-server', 'b05-replay-server',
              *(b['name'] for b in config['browser'])]
    browser = [f'{b["name"]}/{name}' for b in config['browser'] for name in (b['receipt'], 'browser-network.log')]
    return ['NOTES.md', 'RESULT.txt', *(f'logs/{name}.log' for name in logged), *browser]


def read_sums(out):
    """``{relative path: sha256}`` of the folder's SHA256SUMS; empty when there is none."""
    sums = Path(out) / 'SHA256SUMS'
    if not sums.is_file():
        return {}
    rows = (line.split('  ./', 1) for line in sums.read_text(encoding='utf-8').splitlines())
    return {row[1]: row[0] for row in rows if len(row) == 2}


def changed_evidence(out, listed, ignore=()):
    return sorted(name for name, digest in listed.items()
                  if name not in ignore and sha256_file(Path(out) / name) != digest)


def verify_result(config, result, head):
    """Why ``result`` is not a complete, sealed, passing gate of commit ``head``; empty when it is."""
    result = Path(result)
    rows = [line.split(' ') for line in result.read_text(encoding='utf-8').splitlines() if line.strip()]
    problems = []
    if [row[0] for row in rows] != planned_checks(config) + [OVERALL]:
        problems.append('CHECK_LIST_DIFFERS_FROM_CONFIG')
    if any(len(row) != 3 or row[2] != 'PASS' for row in rows):
        problems.append('NOT_EVERY_LINE_PASSES')
    targets = [row[1] for row in rows if len(row) == 3 and row[0] == 'target']
    if len(targets) != 1 or not targets[0].startswith(f'{head}-'):
        problems.append('GATE_TARGET_IS_NOT_HEAD')
    listed = read_sums(result.parent)
    if result.name != 'RESULT.txt' or listed.get('RESULT.txt') != sha256_file(result):
        problems.append('RESULT_NOT_SEALED_IN_SHA256SUMS')
    missing = [name for name in required_evidence(config) if name not in listed]
    if missing:
        problems.append(f'EVIDENCE_NOT_LISTED:{len(missing)}:{missing[0]}')
    changed = changed_evidence(result.parent, listed, ignore=('RESULT.txt',))
    if changed:
        problems.append(f'EVIDENCE_MISSING_OR_CHANGED:{len(changed)}:{changed[0]}')
    return problems


def sanitized_env(environ, extra=None):
    env = {k: v for k, v in environ.items() if k not in DROP_NAMES and not k.startswith(DROP_PREFIXES)}
    env['NO_PROXY'] = env['no_proxy'] = '127.0.0.1,localhost'
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    env.update(extra or {})
    return env


def parse_node_summary(text):
    """Counts of a ``--test-reporter=spec`` run plus the names of the skipped tests."""
    found = {}
    for key in ('tests', 'pass', 'fail', 'cancelled', 'skipped', 'todo'):
        values = re.findall(rf'^ℹ {key} (\d+)\s*$', text, re.M)
        if not values:
            raise GateError(f'NODE_SUMMARY_MISSING:{key}')
        found[key] = int(values[-1])
    found['skipped_names'] = re.findall(r'^\s*﹣ (.+?) \([\d.]+ms\) # .*$', text, re.M)
    return found


def judge_node(found, allowed_skips):
    unknown = sorted(set(found['skipped_names']) - set(allowed_skips))
    named = len(found['skipped_names']) == found['skipped']
    passed = (found['pass'] > 0 and not found['fail'] and not found['cancelled'] and not found['todo']
              and named and not unknown)
    return passed, (f'{found["pass"]}-passed-{found["fail"]}-failed-{found["skipped"]}-skipped-{found["todo"]}-todo-'
                    f'of-{found["tests"]}-unexpected-skips-{len(unknown) if named else "UNNAMED"}')


def parse_pytest_summary(text):
    lines = [line for line in text.splitlines()
             if re.search(r'\b\d+ (passed|failed|skipped|errors?|deselected)\b.* in [\d.]+s', line)]
    if not lines:
        raise GateError('PYTEST_SUMMARY_MISSING')

    def number(word):
        match = re.search(rf'\b(\d+) {word}\b', lines[-1])
        return int(match.group(1)) if match else 0

    return {'passed': number('passed'), 'failed': number('failed'), 'errors': number('errors?'),
            'skipped': number('skipped'), 'deselected': number('deselected'),
            'xfailed': number('xfailed'), 'xpassed': number('xpassed')}


def judge_pytest(found, max_skipped):
    not_run = found['skipped'] + found['deselected'] + found['xfailed'] + found['xpassed']
    passed = found['passed'] > 0 and not found['failed'] and not found['errors'] and not_run <= max_skipped
    return passed, '-'.join(f'{found[key]}-{key}' for key in found)


def judge_server_log(text):
    """(passed, detail) for a log written through ``demo_gate_serve.py``.

    Allowed: the one startup JSON line, and request errors whose whole exception chain is a
    connection closed by the browser. Any other output, including a stray traceback, fails.
    """
    started, closed, other = 0, 0, []
    for line in filter(str.strip, text.splitlines()):
        if line.startswith(SERVER_ERROR_MARK):
            try:
                names = json.loads(line[len(SERVER_ERROR_MARK):])['exceptions']
            except (ValueError, KeyError, TypeError):
                names = []
            if names and all(name in ALLOWED_SERVER_EXCEPTIONS for name in names):
                closed += 1
            else:
                other.append('request-error-' + ','.join(map(str, names or ['UNREADABLE'])))
        elif line.startswith('{') and '"url"' in line:
            started += 1
        else:
            other.append(line[:120])
    passed = started == 1 and not other
    return passed, (f'{started}-startup-lines-{closed}-closed-connections-{len(other)}-unexpected-lines'
                    + (f'-first-{tilde(other[0])}' if other else ''))


def judge_receipt(spec, document):
    """(passed, detail) for a browser test receipt; the exit code is checked separately."""
    kind, least = spec['kind'], spec['min_checks']
    errors = document.get('errors')
    if kind == 'real-e2e':
        checks, http, shots = document.get('checks'), document.get('http'), len(document.get('results') or [])
        passed = (isinstance(checks, int) and checks >= least and errors == [] and http == []
                  and shots >= spec.get('min_screenshots', 0))
        detail = (f'{checks}-checks-{shots}-screenshots-page-errors-{_size(errors)}-api-failures-{_size(http)}'
                  f'-observer-errors-not-judged-{_size(document.get("observerErrors", []))}')
    elif kind == 'check-list':
        checks = document.get('checks')
        good = [c for c in checks or [] if isinstance(c, dict) and c.get('passed') is True]
        passed = isinstance(checks, list) and len(good) == len(checks) >= least and errors == []
        detail = f'{len(good)}-of-{_size(checks)}-checks-errors-{_size(errors)}'
    elif kind == 'check-count':
        checks = document.get('checks')
        passed = (isinstance(checks, int) and checks >= least and errors == []
                  and document.get('realAPI') is False)
        detail = f'{checks}-checks-errors-{_size(errors)}-realAPI-{document.get("realAPI")}'
    else:
        raise GateError(f'UNKNOWN_RECEIPT_KIND:{kind}')
    if 'request_mode' in spec:
        requests = document.get('requests') or []
        right = [r for r in requests if r.get('mode') == spec['request_mode'] and r.get('status') == 200]
        passed = passed and bool(requests) and len(right) == len(requests)
        detail += f'-{len(right)}-of-{len(requests)}-requests-{spec["request_mode"]}-200'
    return passed, f'{detail}-minimum-{least}'


def judge_network(text):
    """(passed, detail) for the browser guard log: it must have been active and refused reads only."""
    lines = text.splitlines()
    blocked = [line.split(' ') for line in lines if line.startswith('BLOCKED ')]
    writes = [row for row in blocked if len(row) < 3 or row[1] not in READ_METHODS]
    origins = sorted({row[2] for row in blocked if len(row) > 2})
    passed = 'GUARD_ACTIVE' in lines and not writes
    return passed, (f'network-guard-{"active" if "GUARD_ACTIVE" in lines else "NOT-ACTIVE"}-refused-{len(blocked)}'
                    f'-requests-{",".join(origins) or "none"}-write-attempts-{len(writes)}')


def _size(value):
    return len(value) if isinstance(value, list) else 'UNKNOWN'


def sha256_file(path):
    path = Path(path)
    if not path.is_file():
        return 'MISSING'
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def write_sums(out, pending=None):
    """Checksum every file of the evidence folder; ``pending`` is listed under the name RESULT.txt."""
    out = Path(out)
    rows = {path.relative_to(out).as_posix(): sha256_file(path)
            for path in out.rglob('*') if path.is_file() and path not in (out / 'SHA256SUMS', pending)}
    if pending:
        rows['RESULT.txt'] = sha256_file(pending)
    text = ''.join(f'{rows[name]}  ./{name}\n' for name in sorted(rows))
    (out / 'SHA256SUMS').write_text(text, encoding='utf-8')
    return len(rows)


def seal(out):
    """Rewrite SHA256SUMS after NOTES.md was edited or files were added.

    Every other file that was already sealed, RESULT.txt included, must still be unchanged.
    """
    listed = read_sums(out)
    if 'RESULT.txt' not in listed:
        raise GateError('NOT_A_GATE_FOLDER')
    changed = changed_evidence(out, listed, ignore=('NOTES.md',))
    if changed:
        raise GateError(f'EVIDENCE_CHANGED_AFTER_GATE:{changed[0]}')
    return write_sums(out)


def clone_dependencies(candidate, source_root, items):
    """Copy-on-write clone missing dependency folders into the candidate.

    The clone has its own inodes, so nothing the candidate does can change the source.
    """
    flags = ['-c', '-R'] if sys.platform == 'darwin' else ['-a', '--reflink=auto']
    made = []
    for item in items:
        target, source = Path(candidate) / item['path'], Path(source_root) / item['source']
        if target.exists() or target.is_symlink():
            continue
        if not source.is_dir():
            raise GateError(f'DEPENDENCY_SOURCE_MISSING:{item["source"]}')
        target.parent.mkdir(parents=True, exist_ok=True)
        done = subprocess.run(['cp', *flags, str(source), str(target)], capture_output=True, text=True)
        if done.returncode:
            raise GateError(f'DEPENDENCY_CLONE_FAILED:{item["path"]}:{done.stderr.strip()[:200]}')
        made.append(item['path'])
    return made


def shared_dependencies(candidate, source_root, items):
    """Dependency folders of the candidate that hold the very same files as the source (hard links)."""
    shared = []
    for item in items:
        target, source = Path(candidate) / item['path'], Path(source_root) / item['source']
        for folder, _, files in os.walk(target):
            pairs = ((Path(folder) / name, source / (Path(folder) / name).relative_to(target)) for name in files)
            if any(not mine.is_symlink() and theirs.is_file() and os.path.samefile(mine, theirs)
                   for mine, theirs in pairs):
                shared.append(item['path'])
                break
    return shared


def is_within(path, folder):
    return path == folder or folder in path.parents


def symlinked_folders(candidate, relatives):
    """Folders the gate writes into or clones into that are, or sit below, a symbolic link."""
    found = []
    for relative in relatives:
        current = Path(candidate)
        for part in Path(relative).parts:
            current = current / part
            if current.is_symlink():
                found.append(current.relative_to(candidate).as_posix())
                break
    return sorted(set(found))


def git(repo, *args):
    env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
    done = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, env=env)
    if done.returncode:
        raise GateError(f'GIT_FAILED:{args[0]}:{done.stderr.strip()[:200]}')
    return done.stdout.strip()


def changed_tests(candidate, base, folders):
    if not folders:
        return []
    names = git(candidate, 'diff', '--name-only', '--no-renames', '--diff-filter=AM', base, 'HEAD', '--', *folders)
    return [n for n in names.splitlines() if Path(n).name.startswith('test_') and n.endswith('.py')]


def listeners(port):
    done = subprocess.run(['lsof', '-nP', f'-iTCP:{port}', '-sTCP:LISTEN', '-t'], capture_output=True, text=True)
    return sorted({int(pid) for pid in done.stdout.split()})


def port_open(port):
    with socket.socket() as probe:
        probe.settimeout(2)
        return probe.connect_ex(('127.0.0.1', port)) == 0


def processes_mentioning(text):
    """PIDs (other than this one) whose command line contains ``text``."""
    done = subprocess.run(['ps', '-axww', '-o', 'pid=,command='], capture_output=True, text=True, errors='replace')
    rows = (line.split(None, 1) for line in done.stdout.splitlines())
    return sorted(int(row[0]) for row in rows if len(row) == 2 and text in row[1] and int(row[0]) != os.getpid())


def tilde(value):
    return str(value).replace(str(Path.home()), '~')


def group_alive(pgid):
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def kill_group(process, grace_s=20):
    """Stop a child started in its own session and wait until its whole process group is gone."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sig)
        except (ProcessLookupError, PermissionError):
            pass
        deadline = time.monotonic() + grace_s
        while True:
            if process.poll() is not None and not group_alive(process.pid):
                return True
            if time.monotonic() >= deadline:
                break
            time.sleep(0.1)
    return False


# ---------------------------------------------------------------------------- gate

class Gate:
    def __init__(self, config, config_path, candidate, base, demo_checkout, out, environ=None, clone_deps=False):
        self.config, self.config_path = config, Path(config_path).resolve()
        self.candidate = Path(candidate).expanduser().resolve()
        self.demo = Path(demo_checkout).expanduser().resolve()
        self.out = Path(out).expanduser().resolve()
        self.base_ref, self.base, self.head = base, None, None
        self.environ = dict(os.environ if environ is None else environ)
        self.clone_deps = clone_deps
        self.results = {}
        self.before = None
        self.facts = {}
        self.servers = {}
        self.server_doc = self.replay_doc = None
        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        self.run_root = self.candidate / 'local/evidence/demo-gate' / f'{stamp}-{os.getpid()}'
        self.state = self.run_root / 'state'
        self.tmp = self.browser_tmp = None  # short system temp folder of this run (tests, servers, browsers)
        self.temp_base = None
        self.owns_run_root = False
        self.chrome = self.environ.get('CHROME_EXECUTABLE') or config['chrome']
        self.disk_min = None
        self._stop_disk = threading.Event()

    # -- plumbing

    def record(self, name, passed, detail):
        if name not in planned_checks(self.config):
            raise GateError(f'UNPLANNED_CHECK:{name}')
        self.results[name] = (bool(passed), detail)
        print(format_line(name, passed, detail), flush=True)

    def step(self, name, function):
        print(f'... {name}', flush=True)
        try:
            passed, detail = function()
        except Exception as exc:  # a broken check is a FAIL, the remaining checks still run
            passed, detail = False, f'{type(exc).__name__}:{tilde(exc)}'
        self.record(name, passed, detail)
        return passed

    def guarded(self, name, function):
        """A check that is not started when the disk is already below the session stop line."""
        limit, free = self.config['min_free_gib']['run'], self.free_gib()
        if free < limit:
            self.record(name, False, f'not-run-disk-{free:.2f}-GiB-below-{limit}')
            return False
        return self.step(name, function)

    def log(self, name):
        path = self.out / 'logs' / f'{name}.log'
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def python(self):
        return str(self.candidate / '.venv/bin/python')

    def unit_env(self, **extra):
        roots = {k: str(Path(self.environ[k]).expanduser().resolve()) for k in self.config['required_env']}
        path = os.pathsep.join([str(self.candidate / 'src'), str(self.candidate / 'scripts')])
        temporary = {'TMPDIR': str(self.tmp / 'work')} if self.tmp else {}
        return sanitized_env(self.environ, {**roots, **temporary, 'PYTHONPATH': path, **extra})

    def protected_folders(self):
        sources = (self.environ.get(name) for name in self.config['required_env'])
        return [self.demo, *(Path(value).expanduser().resolve() for value in sources if value)]

    def temporary_folder_is_protected(self):
        def protected(value):
            return any(is_within(Path(value).resolve(), folder) for folder in self.protected_folders())

        # The variables are judged first: gettempdir() writes a probe file into the folder it picks.
        if any(protected(os.environ[name]) for name in ('TMPDIR', 'TEMP', 'TMP') if os.environ.get(name)):
            return True
        folder = tempfile.gettempdir()
        if protected(folder):
            return True
        self.temp_base = Path(folder)
        return False

    def server_env(self):
        return self.unit_env(AMIDST_API_USAGE_DIR=str(self.run_root / 'api-usage'), PYTHONUNBUFFERED='1')

    def execute(self, argv, log, env, timeout, stderr_log=None):
        with Path(log).open('wb') as out:
            err = Path(stderr_log).open('wb') if stderr_log else None
            try:
                process = subprocess.Popen(argv, cwd=self.candidate, env=env, stdout=out,
                                           stderr=err or subprocess.STDOUT, start_new_session=True)
                try:
                    code = process.wait(timeout)
                except subprocess.TimeoutExpired:
                    code = 'timeout'
                finally:
                    stopped = kill_group(process)
                if not stopped:
                    raise GateError('PROCESS_GROUP_SURVIVED')
                return code
            finally:
                if err:
                    err.close()

    # -- preflight

    def preflight(self):
        problems = []
        try:
            top = Path(git(self.candidate, 'rev-parse', '--show-toplevel')).resolve()
            if top != self.candidate:
                problems.append('CANDIDATE_NOT_CHECKOUT_ROOT')
            self.head = git(self.candidate, 'rev-parse', 'HEAD')
            dirty = git(self.candidate, 'status', '--porcelain')
            if dirty:
                problems.append('CANDIDATE_DIRTY')
            self.record('target', not dirty, f'{self.head}-{"dirty" if dirty else "clean"}-checkout')
        except (GateError, OSError) as exc:
            problems.append('CANDIDATE_NOT_GIT')
            self.record('target', False, tilde(exc))
        overlap = (self.candidate == self.demo or self.demo in self.candidate.parents
                   or self.candidate in self.demo.parents)
        if overlap:
            problems.append('CANDIDATE_OVERLAPS_DEMO_CHECKOUT')
        if (self.candidate / 'local/demo-pin.json').exists():
            problems.append('CANDIDATE_HAS_DEMO_PIN')
        writable = ['local/evidence/demo-gate', 'local/data', *(i['path'] for i in self.config['dependency_clones'])]
        problems += [f'CANDIDATE_PATH_IS_SYMLINK:{p}' for p in symlinked_folders(self.candidate, writable)]
        try:
            git(self.demo, 'rev-parse', 'HEAD')
        except (GateError, OSError):
            problems.append('DEMO_CHECKOUT_NOT_GIT')
        if self.head:
            try:
                self.base = git(self.candidate, 'rev-parse', '--verify', f'{self.base_ref}^{{commit}}')
            except GateError:
                problems.append('BASE_COMMIT_UNKNOWN')
        try:
            pinned = json.loads((self.demo / 'local/demo-pin.json').read_text(encoding='utf-8'))['commit']
        except (OSError, ValueError, KeyError, TypeError):
            pinned = None
        if not (isinstance(pinned, str) and re.fullmatch(r'[0-9a-f]{40}', pinned)):
            problems.append('NO_CURRENT_PIN_IN_DEMO_CHECKOUT')
        elif self.base and pinned != self.base:
            problems.append(f'BASE_IS_NOT_THE_CURRENT_PIN:{pinned[:12]}')
        if self.temporary_folder_is_protected():
            problems.append('TEMP_FOLDER_INSIDE_PROTECTED_FOLDER')
        for name in self.config['required_env']:
            value = self.environ.get(name, '')
            if not value:
                problems.append(f'MISSING_ENV:{name}')
            elif not Path(value).expanduser().is_dir():
                problems.append(f'ENV_NOT_DIRECTORY:{name}')
            elif Path(value).expanduser() != Path(value).expanduser().resolve():
                # the server refuses a relative or symlinked owned root, so the gate may not accept one
                problems.append(f'ENV_NOT_CANONICAL_ABSOLUTE_PATH:{name}')
        cloned = []
        if self.clone_deps and not problems:  # never write into a checkout that failed the identity checks
            try:
                cloned = clone_dependencies(self.candidate, self.demo, self.config['dependency_clones'])
            except (GateError, OSError) as exc:
                problems.append(f'CLONE_FAILED:{tilde(exc)[:200]}')
        if not overlap:
            problems += [f'DEPENDENCY_SHARES_FILES_WITH_SOURCE:{p}' for p in shared_dependencies(
                self.candidate, self.demo, self.config['dependency_clones'])]
        problems += [f'MISSING_PATH:{p}' for p in self.config['required_paths'] if not (self.candidate / p).exists()]
        if not Path(self.chrome).is_file():
            problems.append('CHROME_MISSING')
        for tool in ('node', 'lsof', 'ps'):
            if not shutil.which(tool, path=self.environ.get('PATH')):
                problems.append(f'TOOL_MISSING:{tool}')
        node = 'UNKNOWN'
        if shutil.which('node', path=self.environ.get('PATH')):
            node = subprocess.run(['node', '--version'], capture_output=True, text=True,
                                  env=sanitized_env(self.environ)).stdout.strip()
            version = self.candidate / '.node-version'
            if not version.is_file() or node != 'v' + version.read_text().strip():
                problems.append(f'NODE_VERSION:{node}')
        self.facts['node'] = node
        if not (self.demo / self.config['usage_ledger']).is_file():
            problems.append('USAGE_LEDGER_MISSING')
        free = self.free_gib()
        self.facts['disk_start'] = free
        if free < self.config['min_free_gib']['start']:
            problems.append(f'DISK_BELOW_{self.config["min_free_gib"]["start"]}_GIB:{free:.2f}')
        if not problems:
            self.run_root.mkdir(parents=True, exist_ok=False)
            self.owns_run_root = True
            self.tmp = Path(tempfile.mkdtemp(prefix='demo-gate-')).resolve()
            self.browser_tmp = self.tmp / 'browser'
            self.browser_tmp.mkdir()
            (self.tmp / 'work').mkdir()
        detail = ';'.join(problems) if problems else (
            f'env-{"+".join(self.config["required_env"])}-set-node-{node}-disk-{free:.2f}-GiB'
            f'-cloned-{len(cloned)}-dependency-folders')
        self.record('preflight', not problems, detail)
        return not problems

    def free_gib(self):
        """The least free space of every disk the gate writes to or the demo restarts from."""
        home = self.environ.get('AMIDST_DEMO_HOME')
        paths = [self.candidate, self.out, self.temp_base, self.tmp, Path(home).expanduser() if home else None]
        return min(shutil.disk_usage(p).free for p in paths if p is not None and p.is_dir()) / GIB

    def watch_disk(self):
        def sample():
            while True:
                free = self.free_gib()
                self.disk_min = free if self.disk_min is None else min(self.disk_min, free)
                if self._stop_disk.wait(5):
                    return
        thread = threading.Thread(target=sample, daemon=True)
        thread.start()
        return thread

    def snapshot(self):
        ports = self.config['protected_ports'] + self.config['observed_ports']
        return {'demo_head': git(self.demo, 'rev-parse', 'HEAD'),
                'demo_status': git(self.demo, 'status', '--porcelain'),
                'pin_sha256': sha256_file(self.demo / 'local/demo-pin.json'),
                'ledger_sha256': sha256_file(self.demo / self.config['usage_ledger']),
                'ports': {port: listeners(port) for port in ports}}

    # -- checks

    def check_changes(self):
        commits = git(self.candidate, 'log', '--oneline', f'{self.base}..{self.head}')
        files = git(self.candidate, 'diff', '--name-only', self.base, self.head)
        self.log('changes-since-base').write_text(commits + '\n\n' + files + '\n', encoding='utf-8')
        return True, (f'{self.base[:8]}..{self.head[:8]}-{len(commits.splitlines())}-commits-'
                      f'{len(files.splitlines())}-files')

    def check_diff(self):
        code = self.execute(['git', 'diff', '--check', self.base, self.head], self.log('git-diff-check'),
                            self.unit_env(), 300)
        return code == 0, f'{self.base[:8]}..{self.head[:8]}-exit-{code}'

    def check_node(self, suite):
        files = sorted(str(p.relative_to(self.candidate)) for p in self.candidate.glob(suite['glob']))
        if not files:
            return False, f'no-files-for-{suite["glob"]}'
        log = self.log(suite['name'])
        code = self.execute(['node', '--test', '--test-reporter=spec', *files], log,
                            self.unit_env(AMIDST_REQUIRE_IMPL='1'), suite['timeout_s'])
        passed, detail = judge_node(parse_node_summary(log.read_text(encoding='utf-8', errors='replace')),
                                    suite['allowed_skips'])
        return passed and code == 0, f'{detail}-in-{len(files)}-files-exit-{code}'

    def check_pytest(self):
        spec = self.config['pytest']
        missing = [p for p in spec['paths'] if not (self.candidate / p).exists()]
        if missing:
            return False, f'configured-tests-missing:{",".join(missing)}'
        added = [p for p in changed_tests(self.candidate, self.base, spec['add_changed_under'])
                 if not any(p == c or p.startswith(c + '/') for c in spec['paths'])]
        self.facts['pytest_added'] = added
        log = self.log(spec['name'])
        code = self.execute([self.python(), '-B', '-m', 'pytest', *spec['paths'], *added, '-o', 'addopts=', '-q',
                             '-rs', '-p', 'no:cacheprovider', f'--basetemp={self.tmp / "work/pytest"}'],
                            log, self.unit_env(), spec['timeout_s'])
        passed, detail = judge_pytest(parse_pytest_summary(log.read_text(encoding='utf-8', errors='replace')),
                                      spec['max_skipped'])
        return passed and code == 0, (f'{detail}-{len(spec["paths"])}-configured-paths-plus-{len(added)}'
                                      f'-test-files-changed-since-base-exit-{code}')

    def qa_command(self, state_name, *forwarded):
        return [str(self.candidate / 'scripts/qa_demo_update.py'),
                '--state-parent', str(self.state / state_name), *forwarded]

    def root_8cam(self):
        return str(Path(self.environ['AMIDST_ROOT_8CAM']).expanduser().resolve())

    def check_dependency(self):
        spec = self.config['dependency_smoke']
        log, errors = self.log(spec['name']), self.log(spec['name'] + '.stderr')
        code = self.execute([self.python(), '-B', *self.qa_command(
            'dependency', 'dependency', '--smoke', '--root-8cam', self.root_8cam())],
            log, self.server_env(), spec['timeout_s'], stderr_log=errors)
        if code != 0:
            tail = errors.read_text(encoding='utf-8', errors='replace').strip().splitlines()[-1:]
            return False, f'exit-{code}-{tilde("".join(tail))[:300]}'
        text = log.read_text(encoding='utf-8')
        report = json.JSONDecoder().raw_decode(text[text.index('{'):])[0]
        eightcam = (report.get('eightcam') or {}).get('status')
        passed = (report.get('status') == 'PASS' and eightcam == 'READY'
                  and all(report.get(k) is False for k in ('models_executed', 'renders', 'source_mutations')))
        return passed, (f'{report.get("status")}-entries-{report.get("entries")}-verified-'
                        f'{report.get("entries_verified")}-ollama-{(report.get("ollama") or {}).get("status")}-8cam-'
                        f'{eightcam}-models-executed-{report.get("models_executed")}-renders-{report.get("renders")}'
                        f'-source-mutations-{report.get("source_mutations")}')

    def start_server(self, name, script_and_args):
        """Start a candidate server script through the error-logging wrapper and wait for its URL line."""
        log = self.log(name)
        stream = log.open('wb')
        process = subprocess.Popen(
            [self.python(), '-B', str(self.candidate / 'scripts/demo_gate_serve.py'), *script_and_args],
            cwd=self.candidate, env=self.server_env(), stdout=stream, stderr=subprocess.STDOUT,
            start_new_session=True)
        self.servers[name] = (process, stream)
        deadline = time.monotonic() + self.config['server']['start_timeout_s']
        while True:
            exited = process.poll()
            text = log.read_text(encoding='utf-8', errors='replace')
            for line in text.splitlines(keepends=True):
                if line.startswith('{') and line.endswith('\n'):
                    document = json.loads(line)
                    if 'url' in document:
                        return document
                    raise GateError(f'SERVER_REFUSED:{line.strip()[:300]}')
            if exited is not None:
                raise GateError(f'SERVER_EXITED:{exited}:{tilde("".join(text.strip().splitlines()[-1:]))[:300]}')
            if time.monotonic() > deadline:
                raise GateError('SERVER_START_TIMEOUT')
            time.sleep(1)

    def probe(self, url):
        """Port of a candidate URL after confirming it is loopback, not a reserved port, and answers 200."""
        parts = urlsplit(url)
        reserved = self.config['protected_ports'] + self.config['observed_ports']
        if parts.hostname != '127.0.0.1' or parts.port in reserved:
            raise GateError(f'RESERVED_OR_REMOTE_URL:{url}')
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
        with opener.open(url, timeout=60) as response:
            if response.status != 200:
                raise GateError(f'HTTP_{response.status}')
        return parts.port

    def check_server(self):
        document = self.start_server('candidate-server', self.qa_command(
            'server', 'serve', '--port', '0', '--root-8cam', self.root_8cam()))
        port = self.facts['server_port'] = self.probe(document['url'])
        runs, eightcam = len(document.get('runs') or []), (document.get('eightcam') or {}).get('status')
        passed = runs == self.config['server']['expected_runs'] and eightcam == 'READY'
        if passed:
            self.server_doc = document
        return passed, f'port-{port}-workbench-v2-http-200-{runs}-runs-8cam-{eightcam}'

    def check_replay(self):
        spec = self.config['b05_replay']
        bundle = Path(self.environ['AMIDST_DEMO_HOME']).expanduser().resolve() / spec['bundle']
        self.state.mkdir(parents=True, exist_ok=True)
        document = self.start_server('b05-replay-server', [
            str(self.candidate / 'scripts/start_q1q5_demo.py'), '--bundle', str(bundle),
            '--manifest-sha256', spec['manifest_sha256'], '--state-root', str(self.state / 'b05-replay'),
            '--port', '0', '--no-open'])
        port = self.facts['replay_port'] = self.probe(document['url'])
        passed = (document.get('model_calls') == 0 and document.get('gt_read') is False
                  and document.get('mode') == 'RECORDED')
        if passed:
            self.replay_doc = document
        return passed, (f'port-{port}-mode-{document.get("mode")}-recording-{document.get("recording_id")}-model-calls-'
                        f'{document.get("model_calls")}-gt-read-{document.get("gt_read")}')

    def allowed_origins(self):
        origins = []
        for document in (self.server_doc, self.replay_doc):
            if document:
                parts = urlsplit(document['url'])
                origins.append(f'{parts.scheme}://{parts.netloc}')
        return origins

    def check_browser(self, spec):
        values = list(spec.get('args', [])) + list(spec.get('env', {}).values())
        if self.server_doc is None:
            return False, 'not-run-no-candidate-server'
        if self.replay_doc is None and any('{replay_url}' in v for v in values):
            return False, 'not-run-no-replay-server'
        output = self.out / spec['name']
        output.mkdir(parents=True, exist_ok=True)
        url = self.server_doc['url']
        fill = {'server_origin': self.allowed_origins()[0], 'workbench_url': url,
                'replay_url': (self.replay_doc or {}).get('url', ''), 'out': str(output)}
        network = output / 'browser-network.log'
        extra = {k: v.format(**fill) for k, v in spec.get('env', {}).items()}
        extra.update(  # fixed after the configured values: always headless (D334), always guarded
            HEADLESS='1', CHROME_BIN=self.chrome, CHROME_EXECUTABLE=self.chrome, TMPDIR=str(self.browser_tmp),
            PLAYWRIGHT_CORE_MODULE=str(self.candidate / 'scripts/demo_gate_playwright.mjs'),
            DEMO_GATE_PLAYWRIGHT=str(self.candidate / PLAYWRIGHT),
            DEMO_GATE_ALLOWED_ORIGINS=','.join(self.allowed_origins()), DEMO_GATE_NETWORK_LOG=str(network),
            DEMO_GATE_PROTECTED_PORTS=','.join(map(str, self.config['protected_ports'] + self.config['observed_ports'])))
        seen, done = [0], threading.Event()

        def watch():  # proves the leftover check below can actually see this run's browser processes
            while not done.wait(0.5):
                seen[0] = max(seen[0], len(processes_mentioning(str(self.browser_tmp))))

        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
        try:
            code = self.execute(['node', str(self.candidate / spec['script']),
                                 *(a.format(**fill) for a in spec.get('args', []))],
                                self.log(spec['name']), self.unit_env(**extra), spec['timeout_s'])
        finally:
            done.set()
            watcher.join(10)
            left = self.stop_browsers()
        receipt = output / spec['receipt']
        if not receipt.is_file():
            return False, f'receipt-{spec["receipt"]}-missing-exit-{code}'
        passed, detail = judge_receipt(spec, json.loads(receipt.read_text(encoding='utf-8')))
        guarded, network_detail = judge_network(
            network.read_text(encoding='utf-8') if network.is_file() else '')
        passed = passed and guarded and code == 0 and not left and seen[0] > 0
        return passed, (f'{detail}-{network_detail}-browser-processes-seen-{seen[0]}-left-running-{len(left)}'
                        f'-exit-{code}')

    def stop_browsers(self, grace_s=10):
        """Browsers run in their own process groups: wait for them, kill leftovers and report them."""
        if self.browser_tmp is None:
            return []
        deadline = time.monotonic() + grace_s
        left = processes_mentioning(str(self.browser_tmp))
        while left and time.monotonic() < deadline:
            time.sleep(0.5)
            left = processes_mentioning(str(self.browser_tmp))
        for pid in left:
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        return left

    def check_server_log(self, name):
        """Judge one server log after the server has been stopped, so the log is complete."""
        if name not in self.servers:
            return False, f'not-run-{name}-not-started'
        alive = self.facts.get('alive_before_stop', {}).get(name, False)
        passed, detail = judge_server_log((self.out / 'logs' / f'{name}.log').read_text(
            encoding='utf-8', errors='replace'))
        return alive and passed, f'server-{"alive-until-stopped" if alive else "EXITED-EARLY"}-{detail}'

    def check_paid(self):
        after = sha256_file(self.demo / self.config['usage_ledger'])
        own = [p for p in (self.run_root / 'api-usage/usage.jsonl', self.candidate / self.config['usage_ledger'])
               if p.is_file() and p.stat().st_size]
        same = after == self.before['ledger_sha256']
        return same and not own, (f'shared-ledger-sha256-{self.before["ledger_sha256"][:12]}-after-{after[:12]}-'
                                  f'{"unchanged" if same else "CHANGED"}-candidate-ledger-rows-files-{len(own)}'
                                  '-OPENAI-and-AMIDST-api-variables-removed')

    def check_source(self):
        head, dirty = git(self.candidate, 'rev-parse', 'HEAD'), git(self.candidate, 'status', '--porcelain')
        return head == self.head and not dirty, f'HEAD-{head[:12]}-{"dirty" if dirty else "clean"}'

    def check_demo_unchanged(self, after):
        keys = ('demo_head', 'demo_status', 'pin_sha256')
        changed = [k for k in keys if after[k] != self.before[k]]
        return not changed, (f'HEAD-{after["demo_head"][:12]}-pin-sha256-{after["pin_sha256"][:12]}-changed-'
                             f'{",".join(changed) or "none"}')

    def check_ports(self, after):
        changed = [p for p in self.config['protected_ports'] if after['ports'][p] != self.before['ports'][p]]
        state = '-'.join(f'{p}-pid-{",".join(map(str, after["ports"][p])) or "none"}'
                         for p in self.config['protected_ports'])
        return not changed, f'{state}-changed-{",".join(map(str, changed)) or "none"}'

    def check_disk(self):
        self.facts['disk_end'] = end = self.free_gib()
        lowest = min(end, self.disk_min if self.disk_min is not None else end)
        self.facts['disk_min'] = lowest
        limit = self.config['min_free_gib']['run']
        return lowest >= limit, f'start-{self.facts["disk_start"]:.2f}-min-{lowest:.2f}-end-{end:.2f}-GiB-limit-{limit}'

    def stop_servers(self):
        alive = self.facts.setdefault('alive_before_stop', {})
        stopped = True
        for name, (process, stream) in self.servers.items():
            alive.setdefault(name, process.poll() is None)
            stopped = kill_group(process) and stopped
            stream.close()
        return stopped

    def cleanup(self):
        stopped = self.stop_servers()
        browsers = self.stop_browsers()
        ports = [p for p in (self.facts.get('server_port'), self.facts.get('replay_port')) if p and port_open(p)]
        others = processes_mentioning(str(self.candidate / 'local/evidence/demo-gate'))
        own = [f for f in (self.run_root if self.owns_run_root else None, self.tmp) if f is not None]
        if stopped and not browsers and not ports and not others:  # a survivor may still be writing
            for folder in own:
                if folder.exists():
                    shutil.rmtree(folder, ignore_errors=True)
        left = [f for f in own if f.exists()]
        passed = stopped and not browsers and not ports and not others and not left
        return passed, (f'{len(self.servers)}-own-servers-{"stopped" if stopped else "still-running"}-'
                        f'ports-still-open-{len(ports)}-leftover-processes-{len(browsers) + len(others)}-'
                        f'own-folders-left-{len(left)}')

    # -- run

    def checks(self):
        self.guarded('changes-since-base', self.check_changes)
        self.guarded('git-diff-check', self.check_diff)
        for suite in self.config['node_suites']:
            self.guarded(suite['name'], lambda suite=suite: self.check_node(suite))
        self.guarded(self.config['pytest']['name'], self.check_pytest)
        self.guarded(self.config['dependency_smoke']['name'], self.check_dependency)
        self.guarded('candidate-server', self.check_server)
        self.guarded('b05-replay-server', self.check_replay)
        for spec in self.config['browser']:
            self.guarded(spec['name'], lambda spec=spec: self.check_browser(spec))

    def check_out(self):
        """Refuse, before writing anything, an --out that would overwrite evidence or touch protected folders."""
        if is_within(self.out, self.demo) and not (self.out.parent == self.demo / 'local/evidence'
                                                   and self.out.name.startswith('gate-')):
            raise GateError(f'OUT_IN_DEMO_CHECKOUT_MUST_BE_local/evidence/gate-*:{self.out}')
        if any(is_within(self.out, folder) for folder in self.protected_folders()[1:]):
            raise GateError(f'OUT_INSIDE_SOURCE_DATA:{self.out}')
        if self.out.exists() and (not self.out.is_dir() or any(self.out.iterdir())):
            raise GateError(f'OUT_MUST_BE_NEW_OR_EMPTY:{self.out}')

    def run(self):
        self.check_out()
        self.out.mkdir(parents=True, exist_ok=True)
        self.facts['started'] = _now()
        interrupted, watcher, ready, passed = False, None, False, False
        try:
            ready = self.preflight()
            if ready:
                self.before = self.snapshot()
                watcher = self.watch_disk()
                self.checks()
        except KeyboardInterrupt:
            interrupted = True
        finally:
            try:
                if ready and self.before is not None:
                    self.finish_checks()
            finally:
                self.stop_servers()
                self.stop_browsers()
                self._stop_disk.set()
                if watcher:
                    watcher.join(10)
                passed = self.finalize(interrupted)
        return 0 if passed else 1

    def finish_checks(self):
        self.stop_servers()  # logs are judged only when nothing can be appended any more
        self.step('candidate-server-log', lambda: self.check_server_log('candidate-server'))
        self.step('b05-replay-log', lambda: self.check_server_log('b05-replay-server'))
        self.step('paid-calls', self.check_paid)
        self.step('cleanup', self.cleanup)
        self.step('source-unchanged', self.check_source)
        try:
            after = self.snapshot()
        except Exception as exc:
            self.record('demo-checkout-unchanged', False, f'snapshot-failed-{tilde(exc)}')
            self.record('ports-unchanged', False, f'snapshot-failed-{tilde(exc)}')
        else:
            self.facts['after'] = after
            self.step('demo-checkout-unchanged', lambda: self.check_demo_unchanged(after))
            self.step('ports-unchanged', lambda: self.check_ports(after))
        self.step('disk', self.check_disk)

    def finalize(self, interrupted=False):
        """Write NOTES.md and SHA256SUMS first; RESULT.txt appears only after both succeeded."""
        names = planned_checks(self.config)
        for name in names:
            self.results.setdefault(name, (False, 'not-run'))
        failed = [name for name in names if not self.results[name][0]]
        passed = not failed and not interrupted
        short = (self.head or 'UNKNOWN')[:8]
        overall = (f'READY-candidate-{short}-requires-user-approval-to-switch-pin' if passed else
                   f'NOT-READY-candidate-{short}{"-interrupted" if interrupted else ""}-failed-{",".join(failed)}')
        lines = [format_line(name, *self.results[name]) for name in names] + [format_line(OVERALL, passed, overall)]
        self.write_notes(names, passed)
        result = self.out / 'RESULT.txt'
        temporary = result.with_suffix('.tmp')
        temporary.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        write_sums(self.out, pending=temporary)
        temporary.replace(result)
        print(lines[-1])
        print(f'RESULT {result} sha256 {sha256_file(result)}', flush=True)
        return passed

    def write_notes(self, names, passed):
        before, after = self.before or {}, self.facts.get('after') or {}

        def gib(key):
            return f'{self.facts[key]:.2f} GiB' if key in self.facts else 'UNKNOWN'

        def pair(key):
            return f'{before.get(key, "UNKNOWN")} → {after.get(key, "UNKNOWN")}'

        rows = [f'| `{name}` | {"PASS" if self.results[name][0] else "FAIL"} | '
                f'{"-".join(str(self.results[name][1]).split())[:600].replace("|", "/")} |' for name in names]
        text = [
            f'# 8785 換 pin gate：候選 `{(self.head or "UNKNOWN")[:8]}`（{self.facts["started"][:10]}）', '',
            f'被測 commit `{self.head}`，基準（目前 pin）`{self.base}`。判定：**{"PASS" if passed else "FAIL"}**。'
            '本檔由 `scripts/demo_gate.py` 產生骨架；「執行者補充」由執行者填寫，改完後跑 `demo_gate.py seal`。'
            '`RESULT.txt` 不要手改。', '',
            '## 檢查', '', '| 檢查 | 結果 | 摘要 |', '| --- | --- | --- |', *rows, '',
            '## 環境', '',
            f'- 時間：{self.facts["started"]} 至 {_now()}',
            f'- 腳本 SHA-256 `{sha256_file(SCRIPT)}`；設定檔 `{tilde(self.config_path)}` SHA-256 '
            f'`{sha256_file(self.config_path)}`',
            f'- 候選 checkout `{tilde(self.candidate)}`；demo checkout（唯讀）`{tilde(self.demo)}`',
            f'- {platform.platform()}；node {self.facts.get("node", "UNKNOWN")}；Chrome `{self.chrome}`（無頭）',
            f'- 候選 server port {self.facts.get("server_port", "UNKNOWN")}；B-05 唯讀播放器 port '
            f'{self.facts.get("replay_port", "UNKNOWN")}；執行狀態在候選 checkout 的 `local/evidence/demo-gate/`，結束後刪除',
            '- 瀏覽器只能連到上面兩個服務；被拒絕的請求記在各檢查資料夾的 `browser-network.log`',
            f'- 必需環境變數：{", ".join(self.config["required_env"])}',
            f'- pytest 依基準自動加入的測試檔：{", ".join(self.facts.get("pytest_added") or []) or "無"}',
            f'- 磁碟：開始 {gib("disk_start")}，最低 {gib("disk_min")}，結束 {gib("disk_end")}', '',
            '## 付費、來源與 port', '',
            f'- 共用帳本 `{self.config["usage_ledger"]}` SHA-256：{pair("ledger_sha256")}',
            f'- demo checkout HEAD：{pair("demo_head")}',
            f'- `local/demo-pin.json` SHA-256：{pair("pin_sha256")}',
            f'- 監聽中的 PID（前）：{before.get("ports", "UNKNOWN")}',
            f'- 監聽中的 PID（後）：{after.get("ports", "UNKNOWN")}',
            f'- 只供查閱、不參與判定：埠 {self.config["observed_ports"]} 的監聽 PID', '',
            '## 執行者補充', '',
            '- 執行者／模型／effort：UNKNOWN',
            '- 本次改動專屬的檢查（只寫在這裡，不寫進 `RESULT.txt`，gate 不代為判定）：NONE', '',
            '## 未驗證', '',
            '- 從 demo checkout 實際以候選 commit 啟動 8785（換 pin 之後另外驗）。',
            '- `red-b1-demo.mjs` 的 G1：它會打運行中的 8785，本腳本一律移除 `G1_PIN_URL`。',
            '- 針對單一改動的回歸比對（例如逐筆換鏡）；身分維持 UNCONFIRMED；3D 畫面的像素級正確性；Agent 付費路徑。', '',
        ]
        (self.out / 'NOTES.md').write_text('\n'.join(text), encoding='utf-8')


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


# ---------------------------------------------------------------------------- command line

def main(argv=None, environ=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    run = sub.add_parser('run', help='run every configured check and write RESULT.txt')
    run.add_argument('--candidate', type=Path, default=REPO, help='clean scratch checkout of the commit to test')
    run.add_argument('--base', required=True, help='currently pinned commit; must equal the demo pin file')
    run.add_argument('--demo-checkout', type=Path, required=True, help='pinned demo folder, read only')
    run.add_argument('--out', type=Path, required=True, help='new evidence folder')
    run.add_argument('--clone-deps', action='store_true',
                     help='copy-on-write clone missing dependency folders from the demo checkout into the candidate')
    sealing = sub.add_parser('seal', help='rewrite SHA256SUMS after editing NOTES.md')
    sealing.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'seal':
            print(f'SHA256SUMS {seal(args.out)} files')
            return 0
        config_path = args.candidate / CONFIG_PATH
        gate = Gate(load_config(config_path), config_path, args.candidate, args.base, args.demo_checkout,
                    args.out, environ=environ, clone_deps=args.clone_deps)
        return gate.run()
    except (GateError, OSError, ValueError) as exc:
        print(f'DEMO_GATE_ERROR: {exc}', file=sys.stderr)
        return 2


def _terminate(signum, frame):
    raise KeyboardInterrupt


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, _terminate)
    signal.signal(signal.SIGHUP, _terminate)
    raise SystemExit(main())
