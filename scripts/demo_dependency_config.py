"""Owned demo paths and runtime boundary. Manifests are versioned in the repository."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from amidst.paths import demo_owned_root  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
MIN_FREE = 8 * 1024**3
DEMO_PORT = 8785


class _ServeArgumentParser(argparse.ArgumentParser):
    def parse_args(self, args=None, namespace=None):
        parsed = super().parse_args(args, namespace)
        if parsed.research_evidence is not None and parsed.root_8cam is None:
            self.error('research replay requires the explicit A4/B4 source')
        return parsed


def serve_argument_parser(*, prog=None, description=None):
    parser = _ServeArgumentParser(prog=prog, description=description)
    parser.add_argument('--config', type=Path)
    parser.add_argument('--port', type=int, default=DEMO_PORT)
    parser.add_argument('--root-8cam', type=Path, help='Existing #529 safe bundle for A4-1/B4-1-8CAM')
    parser.add_argument('--auto-root-8cam', type=Path, help='Optional launcher-discovered A4-1/B4-1-8CAM bundle')
    parser.add_argument('--research-evidence', type=Path, help='Opt-in E6-S03 recorded replay evidence root')
    return parser


def dependency_argument_parser(*, prog=None, description=None):
    parser = argparse.ArgumentParser(prog=prog, description=description)
    parser.add_argument('--config', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--root-8cam', type=Path)
    return parser


def owned_path(root, relative):
    path = Path(relative)
    if path.is_absolute() or not path.parts or '..' in path.parts:
        raise ValueError('OWNED_RELATIVE_PATH_REQUIRED')
    result = root / path
    if result.resolve() != result or not result.resolve().is_relative_to(root):
        raise ValueError('OWNED_PATH_ESCAPE_OR_SYMLINK')
    return result


def configuration(path=None):
    path = Path(path or REPO/'configs/demo_integration_local.json')
    config = json.loads(path.read_bytes())
    if config['version'] != 1:
        raise ValueError('OWNED_CONFIG_VERSION')
    # Relative owned_root is repo-relative; a missing root raises OWNED_ROOT_NOT_FOUND.
    root = demo_owned_root(config['owned_root'])
    if not root.is_absolute() or root.resolve() != root or not root.is_dir():
        raise ValueError('CANONICAL_OWNED_ROOT_REQUIRED: set AMIDST_DEMO_HOME to the transferred owned package')
    manifest = owned_path(REPO, config['dependency_manifest']).read_bytes()
    if hashlib.sha256(manifest).hexdigest() != config['dependency_manifest_sha256']:
        raise ValueError('REPOSITORY_DEPENDENCY_MANIFEST_PIN_MISMATCH')
    return config, root


def resolve_job(job, root):
    # Original frozen input bytes/pins are unchanged; only the new job's locators resolve.
    for reference in [job['graph'], *(ref for run in job['runs'] for ref in run['inputs'].values())]:
        reference['path'] = str(owned_path(root, reference['path']))
    return job


def install_owned_io_guard(root, *, approved_read_files=(), approved_reads_active=None):
    """Fail if runtime opens home/TMP inputs outside this checkout and owned package.

    A caller can grant read access to exact files from a source receipt. Unrelated
    files at the same root remain forbidden. The optional caller predicate can
    revoke the approved reads after startup validation. Old asset paths in provenance cannot
    become filesystem inputs. OS resources remain available; no model process
    or outbound connection is part of the recorded-data demo.
    """
    if Path(sys.prefix).resolve() != (REPO/'.venv').resolve():
        raise ValueError('CHECKOUT_VENV_REQUIRED')
    if not Path(sys.base_prefix).resolve().is_relative_to(root/'runtime'):
        raise ValueError('OWNED_PYTHON_BASE_REQUIRED')
    seen = set()
    approved = frozenset(approved_read_files)
    home = Path.home().resolve()

    def audit(event, args):
        if event in {'subprocess.Popen', 'socket.connect'}:
            raise ValueError('RECORDED_DEMO_NO_EXTERNAL_PROCESS_OR_CONNECTION')
        if event not in {'open', 'os.listdir', 'os.scandir'} or not args or isinstance(args[0], int):
            return
        value = args[0]
        if not isinstance(value, (str, bytes, os.PathLike)):
            return
        path = Path(os.fsdecode(value)).resolve()
        if path in approved:
            if approved_reads_active is not None and not approved_reads_active():
                raise ValueError('EXTERNAL_LOCAL_INPUT_DENIED')
            write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
            if event != 'open' or args[2] & write_flags:
                raise ValueError('EXTERNAL_PINNED_INPUT_READ_ONLY')
            seen.add('8cam/'+path.name)
            return
        if path.is_relative_to(root):
            seen.add('owned/'+str(path.relative_to(root)))
            return
        if path.is_relative_to(REPO):
            seen.add('repo/'+str(path.relative_to(REPO)))
            return
        if path.is_relative_to(home) or path.is_relative_to('/Users/Shared') or path.is_relative_to('/private/tmp'):
            raise ValueError('EXTERNAL_LOCAL_INPUT_DENIED')
    sys.addaudithook(audit)
    return seen
