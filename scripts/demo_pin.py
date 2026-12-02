#!/usr/bin/env python3
"""Demo pin (D171): the commit the demo checkout is approved to serve.

    demo_pin.py check                       exit 0 only if HEAD == pin and the tree is clean
    demo_pin.py approve --approved-by NAME --gate RESULT.txt
    demo_pin.py verify --gate RESULT.txt --head SHA --demo-home DIR
        read only, before stopping the running demo: would approve accept the gate for SHA for at least
        another hour, and can 8785 restart (DIR = the AMIDST_DEMO_HOME it will start with is a canonical
        path, its state folder is writable with room on its disk, and uv is on PATH)?

The pin lives in ``<root>/local/demo-pin.json`` (git-ignored). ``approve`` records the
current HEAD only for a clean tree and a gate result (``RESULT.txt`` from
``scripts/demo_gate.py``) that is at most 24 hours old and has no FAIL line, lists every
check of ``configs/demo_gate_v1.json`` as PASS, names HEAD in its ``target`` line and is
sealed in the ``SHA256SUMS`` beside it (procedure: ``docs/operations/DEMO_8785_PIN.md``).
With no pin file ``check`` passes with a note: the pin applies once the owner has approved
a version.
``AMIDST_DEMO_ALLOW_UNPINNED=1`` skips the check (QA ports only). Standard library only.
"""
import argparse
import datetime
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get('AMIDST_ROOT') or REPO).expanduser().resolve()
PIN = ROOT / 'local/demo-pin.json'
GATE_MAX_AGE_S = 24 * 3600
RESTART_MIN_FREE = 8 * 1024 ** 3  # the 8785 server refuses to start below this (demo_dependency_config.MIN_FREE)
VERIFY_MARGIN_S = 3600  # the gate must stay fresh while the demo is stopped, fast-forwarded and approved


def git(*args):
    return subprocess.run(['git', '-C', str(REPO), *args], check=True, capture_output=True, text=True).stdout.strip()


def state():
    return git('rev-parse', 'HEAD'), git('status', '--porcelain')


def check():
    if os.environ.get('AMIDST_DEMO_ALLOW_UNPINNED') == '1':
        print('DEMO_PIN: skipped (AMIDST_DEMO_ALLOW_UNPINNED=1, QA only)', file=sys.stderr)
        return 0
    if not PIN.is_file():
        print(f'DEMO_PIN: no pin at {PIN}; running unpinned', file=sys.stderr)
        return 0
    pin = json.loads(PIN.read_text(encoding='utf-8'))
    head, dirty = state()
    if head != pin.get('commit'):
        print(f"DEMO_PIN_MISMATCH: HEAD {head[:12]} != pin {str(pin.get('commit'))[:12]}. "
              'Approve the new version with demo_pin.py approve, or set AMIDST_DEMO_ALLOW_UNPINNED=1 for a QA port.',
              file=sys.stderr)
        return 1
    if dirty:
        print('DEMO_PIN_DIRTY_TREE: the pinned checkout has uncommitted changes', file=sys.stderr)
        return 1
    return 0


def incomplete(gate, head):
    """Why this gate result cannot pin ``head``, judged against this checkout's gate configuration."""
    spec = importlib.util.spec_from_file_location('demo_gate', Path(__file__).resolve().with_name('demo_gate.py'))
    demo_gate = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True  # the pinned checkout stays untouched
    spec.loader.exec_module(demo_gate)
    config = demo_gate.load_config(Path(__file__).resolve().parents[1] / demo_gate.CONFIG_PATH)
    return demo_gate.verify_result(config, gate, head)


def require_passing(gate):
    if not gate.is_file() or time.time() - gate.stat().st_mtime > GATE_MAX_AGE_S:
        raise SystemExit('GATE_RESULT_MISSING_OR_OLDER_THAN_24H')
    lines = [line for line in gate.read_text(encoding='utf-8').splitlines() if line.strip()]
    if any(' FAIL' in line or line.endswith('FAIL') for line in lines) or not any(line.endswith('PASS') for line in lines):
        raise SystemExit('GATE_NOT_PASSING')


def require_complete(gate, head):
    problems = incomplete(gate, head)
    if problems:
        raise SystemExit('GATE_INCOMPLETE: ' + ' '.join(problems))


def state_folder(demo_home):
    """The state folder the 8785 server creates its run in; its disk is what the server checks at startup.

    Judged like ``demo_dependency_config``: the owned root and the folder must be canonical absolute paths.
    """
    config = json.loads((Path(__file__).resolve().parents[1] / 'configs/demo_integration_local.json').read_text(
        encoding='utf-8'))
    home = Path(demo_home).expanduser()
    folder = home / config['state_root']
    if not folder.is_dir():
        raise SystemExit(f'DEMO_STATE_FOLDER_MISSING: {folder}')
    if home != home.resolve() or folder != folder.resolve():
        raise SystemExit(f'DEMO_HOME_NOT_CANONICAL_ABSOLUTE_PATH: {home} (the server would refuse to start)')
    if not os.access(folder, os.W_OK | os.X_OK):
        raise SystemExit(f'DEMO_STATE_FOLDER_NOT_WRITABLE: {folder}')
    return folder


def verify(gate, head, demo_home):
    """Everything ``approve`` checks about the gate itself, before the running demo is touched.

    Also the free space of the disk holding the demo's state folder: a gate may pass below the
    amount the server needs to start again.
    """
    gate = Path(gate)
    require_passing(gate)
    require_complete(gate, head)
    if time.time() - gate.stat().st_mtime > GATE_MAX_AGE_S - VERIFY_MARGIN_S:
        raise SystemExit('GATE_EXPIRES_WITHIN_1H: run the gate again before touching the running demo')
    if not shutil.which('uv'):
        raise SystemExit('UV_NOT_ON_PATH: launchers/start_445_demo.command could not start the demo from this shell')
    free = shutil.disk_usage(state_folder(demo_home)).free
    if free < RESTART_MIN_FREE:
        raise SystemExit(f'DISK_BELOW_8_GIB: {free / 1024 ** 3:.2f} GiB free; keep the running demo, it could not restart')
    print(f'DEMO_PIN gate would be accepted for {head}; {free / 1024 ** 3:.2f} GiB free')
    return 0


def approve(approved_by, gate):
    gate = Path(gate)
    if not approved_by.strip():
        raise SystemExit('APPROVED_BY_REQUIRED')
    require_passing(gate)
    head, dirty = state()
    if dirty:
        raise SystemExit('CLEAN_TREE_REQUIRED')
    require_complete(gate, head)
    PIN.parent.mkdir(parents=True, exist_ok=True)
    record = {'commit': head, 'approved_by': approved_by, 'date': datetime.date.today().isoformat(), 'gate': str(gate)}
    temporary = PIN.with_suffix('.tmp')
    temporary.write_text(json.dumps(record, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    temporary.replace(PIN)
    print(f'DEMO_PIN approved {head}')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('check')
    ap = sub.add_parser('approve')
    ap.add_argument('--approved-by', required=True)
    ap.add_argument('--gate', required=True)
    vp = sub.add_parser('verify')
    vp.add_argument('--gate', required=True)
    vp.add_argument('--head', required=True, help='full commit SHA the gate must have tested')
    vp.add_argument('--demo-home', required=True, help='AMIDST_DEMO_HOME the running demo will restart with')
    args = parser.parse_args(argv)
    if args.command == 'check':
        return check()
    if args.command == 'verify':
        if not re.fullmatch(r'[0-9a-f]{40}', args.head):
            raise SystemExit('FULL_HEAD_SHA_REQUIRED')
        return verify(args.gate, args.head, args.demo_home)
    return approve(args.approved_by, args.gate)


if __name__ == '__main__':
    raise SystemExit(main())
